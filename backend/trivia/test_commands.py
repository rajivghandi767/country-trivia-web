from __future__ import annotations

import json
import urllib.error
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from trivia.ai_service import (
    BATCH_RETRY_OPTIONS,
    WEB_RETRY_OPTIONS,
    _build_gemini_client,
    _generate_ai_json,
)
from trivia.constants import GEMINI_WEB_RETRY_ATTEMPTS
from trivia.management.commands.run_scheduler import (
    _USEasternTZ,
    close_idle_db_connections,
    compute_next_run,
    execute_pipeline_once,
    post_discord_alert,
)
from trivia.models import Country, CountryFunFact, QuizQuestion, QuizTopic


class DataCommandTests(TestCase):
    def setUp(self) -> None:
        self.country = Country.objects.create(
            name="Dominica", capital="Roseau", continent="North America"
        )

    @patch("trivia.management.commands.generate_fun_facts._generate_ai_json")
    def test_generate_fun_facts_raises_command_error_on_failure(
        self, mock_gen: MagicMock
    ) -> None:
        mock_gen.side_effect = RuntimeError("Gemini quota exhausted")
        with self.assertRaises(CommandError):
            call_command("generate_fun_facts")

    @patch("trivia.management.commands.generate_quiz_questions._generate_ai_json")
    def test_generate_quiz_questions_raises_command_error_on_topic_failure(
        self, mock_gen: MagicMock
    ) -> None:
        mock_gen.side_effect = [RuntimeError("topic 1 error"), [], []]
        with self.assertRaises(CommandError) as ctx:
            call_command("generate_quiz_questions")
        self.assertIn("Formula 1", str(ctx.exception))

    @patch("trivia.management.commands.generate_fun_facts._generate_ai_json")
    def test_generate_fun_facts_uses_batch_retry_options(
        self, mock_gen: MagicMock
    ) -> None:
        mock_gen.return_value = {
            "Dominica": "Did you know Dominica is known as the Nature Island?"
        }
        call_command("generate_fun_facts")
        self.assertEqual(
            mock_gen.call_args.kwargs["retry_options"], BATCH_RETRY_OPTIONS
        )
        self.assertEqual(CountryFunFact.objects.filter(country=self.country).count(), 1)

    @patch("trivia.management.commands.generate_quiz_questions._generate_ai_json")
    def test_generate_quiz_questions_uses_batch_retry_options(
        self, mock_gen: MagicMock
    ) -> None:
        mock_gen.return_value = []
        call_command("generate_quiz_questions")
        self.assertEqual(mock_gen.call_count, 3)
        for call in mock_gen.call_args_list:
            self.assertEqual(call.kwargs["retry_options"], BATCH_RETRY_OPTIONS)

    @patch("trivia.management.commands.generate_quiz_questions.QUIZ_STOCK_LIMIT", 3)
    @patch(
        "trivia.management.commands.generate_quiz_questions.CORE_QUIZ_TOPICS",
        ("Caribbean History",),
    )
    @patch("trivia.management.commands.generate_quiz_questions._generate_ai_json")
    def test_generate_quiz_questions_preserves_pool_on_api_failure_at_stock_limit(
        self, mock_gen: MagicMock
    ) -> None:
        topic = QuizTopic.objects.create(name="Caribbean History")
        for idx in range(1, 4):
            QuizQuestion.objects.create(
                topic=topic,
                question_text=f"Q{idx}",
                options=["A", "B", "C", "D"],
                correct_answer="A",
                fun_fact=f"Fact {idx}",
            )

        mock_gen.side_effect = RuntimeError("503 UNAVAILABLE")
        with self.assertRaises(CommandError):
            call_command("generate_quiz_questions")

        remaining = list(
            topic.questions.order_by("id").values_list("question_text", flat=True)
        )
        self.assertEqual(remaining, ["Q1", "Q2", "Q3"])

    @patch("trivia.management.commands.generate_quiz_questions.QUIZ_STOCK_LIMIT", 3)
    @patch(
        "trivia.management.commands.generate_quiz_questions.CORE_QUIZ_TOPICS",
        ("Caribbean History",),
    )
    @patch("trivia.management.commands.generate_quiz_questions._generate_ai_json")
    def test_generate_quiz_questions_rotates_exact_overflow_after_deduplication(
        self, mock_gen: MagicMock
    ) -> None:
        topic = QuizTopic.objects.create(name="Caribbean History")
        for idx in range(1, 4):
            QuizQuestion.objects.create(
                topic=topic,
                question_text=f"Q{idx}",
                options=["A", "B", "C", "D"],
                correct_answer="A",
                fun_fact=f"Fact {idx}",
            )

        mock_gen.return_value = [
            {
                "question": "Q3",  # existing duplicate in DB
                "options": ["A", "B", "C", "D"],
                "correctAnswer": "A",
                "funFact": "Fact 3",
            },
            {
                "question": "Q4",
                "options": ["A", "B", "C", "D"],
                "correctAnswer": "B",
                "funFact": "Fact 4",
            },
            {
                "question": "Q4",  # duplicate within same AI batch
                "options": ["A", "B", "C", "D"],
                "correctAnswer": "B",
                "funFact": "Fact 4",
            },
            {
                "question": "Q5",
                "options": ["A", "B", "C", "D"],
                "correctAnswer": "C",
                "funFact": "Fact 5",
            },
        ]

        call_command("generate_quiz_questions")

        remaining = list(
            topic.questions.order_by("id").values_list("question_text", flat=True)
        )
        self.assertEqual(remaining, ["Q3", "Q4", "Q5"])

    @patch("trivia.management.commands.generate_quiz_questions.QUIZ_STOCK_LIMIT", 2)
    @patch(
        "trivia.management.commands.generate_quiz_questions.CORE_QUIZ_TOPICS",
        ("Formula 1",),
    )
    @patch("trivia.management.commands.generate_quiz_questions._generate_ai_json")
    def test_generate_quiz_questions_rejects_non_list_json_without_mutating_pool(
        self, mock_gen: MagicMock
    ) -> None:
        topic = QuizTopic.objects.create(name="Formula 1")
        for idx in range(1, 3):
            QuizQuestion.objects.create(
                topic=topic,
                question_text=f"Q{idx}",
                options=["A", "B", "C", "D"],
                correct_answer="A",
                fun_fact=f"Fact {idx}",
            )

        mock_gen.return_value = {"unexpected": "dict"}
        with self.assertRaises(CommandError):
            call_command("generate_quiz_questions")

        self.assertEqual(topic.questions.count(), 2)


class AIServiceRetryTests(TestCase):
    def test_build_gemini_client_configures_bounded_web_retries(self) -> None:
        client = _build_gemini_client("test-api-key")
        self.assertEqual(
            client._api_client._http_options.retry_options, WEB_RETRY_OPTIONS
        )
        self.assertEqual(
            getattr(client._api_client._retry.stop, "max_attempt_number", None),
            GEMINI_WEB_RETRY_ATTEMPTS,
        )

    @patch("trivia.ai_service.ACTIVE_MODEL_NAME", "gemini-2.5-flash")
    @patch("trivia.ai_service.gemini_client")
    def test_generate_ai_json_forwards_per_request_retry_options(
        self, mock_client: MagicMock
    ) -> None:
        mock_response = MagicMock()
        mock_response.text = '[{"question": "Q1"}]'
        mock_client.models.generate_content.return_value = mock_response

        result = _generate_ai_json("prompt", retry_options=BATCH_RETRY_OPTIONS)

        self.assertEqual(result, [{"question": "Q1"}])
        config = mock_client.models.generate_content.call_args.kwargs["config"]
        self.assertIsNotNone(config.http_options)
        self.assertEqual(config.http_options.retry_options, BATCH_RETRY_OPTIONS)

    @patch("trivia.ai_service.ACTIVE_MODEL_NAME", "gemini-2.5-flash")
    @patch("trivia.ai_service.gemini_client")
    def test_generate_ai_json_uses_client_default_retries_when_not_overridden(
        self, mock_client: MagicMock
    ) -> None:
        mock_response = MagicMock()
        mock_response.text = '{"ok": true}'
        mock_client.models.generate_content.return_value = mock_response

        result = _generate_ai_json("prompt")

        self.assertEqual(result, {"ok": True})
        config = mock_client.models.generate_content.call_args.kwargs["config"]
        self.assertIsNone(config.http_options)

    @patch("trivia.ai_service.ACTIVE_MODEL_NAME", None)
    @patch("trivia.ai_service.gemini_client")
    def test_generate_ai_json_raises_when_model_unconfigured(
        self, _mock_client: MagicMock
    ) -> None:
        with self.assertRaises(RuntimeError):
            _generate_ai_json("prompt")


class SchedulerTests(TestCase):
    def test_compute_next_run_before_and_after_0230_est(self) -> None:
        # 2026-11-16 01:00 EST == 06:00 UTC
        before_utc = datetime(2026, 11, 16, 6, 0, tzinfo=timezone.utc)
        self.assertEqual(
            compute_next_run(before_utc),
            datetime(2026, 11, 16, 7, 30, tzinfo=timezone.utc),
        )

        # 2026-11-16 02:35 EST == 07:35 UTC -> next day 02:30 EST
        after_utc = datetime(2026, 11, 16, 7, 35, tzinfo=timezone.utc)
        self.assertEqual(
            compute_next_run(after_utc),
            datetime(2026, 11, 17, 7, 30, tzinfo=timezone.utc),
        )

    def test_compute_next_run_respects_edt_offset(self) -> None:
        # 2026-07-01 01:00 EDT == 05:00 UTC -> 02:30 EDT == 06:30 UTC
        edt_utc = datetime(2026, 7, 1, 5, 0, tzinfo=timezone.utc)
        self.assertEqual(
            compute_next_run(edt_utc),
            datetime(2026, 7, 1, 6, 30, tzinfo=timezone.utc),
        )

    def test_us_eastern_fallback_handles_dst_transitions(self) -> None:
        tz = _USEasternTZ()
        winter = datetime(2026, 1, 15, 12, 0, tzinfo=timezone.utc).astimezone(tz)
        summer = datetime(2026, 7, 15, 12, 0, tzinfo=timezone.utc).astimezone(tz)
        self.assertEqual(winter.tzname(), "EST")
        self.assertEqual(summer.tzname(), "EDT")

    @patch("trivia.notifications.urllib.request.urlopen")
    def test_execute_pipeline_once_posts_success_embed(
        self, mock_urlopen: MagicMock
    ) -> None:
        mock_response = MagicMock()
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response
        calls: list[str] = []

        times = iter(
            [
                datetime(2026, 11, 16, 7, 30, 1, tzinfo=timezone.utc),
                datetime(2026, 11, 16, 7, 31, 6, tzinfo=timezone.utc),
            ]
        )
        execute_pipeline_once(
            scheduled_utc=datetime(2026, 11, 16, 7, 30, 0, tzinfo=timezone.utc),
            runner=lambda name: calls.append(name),
            now_fn=lambda: next(times),
            webhook_url="https://discord.example.com/datapipes",
        )

        self.assertEqual(calls, ["generate_fun_facts", "generate_quiz_questions"])
        req = mock_urlopen.call_args.args[0]
        payload = json.loads(req.data.decode("utf-8"))
        embed = payload["embeds"][0]
        self.assertEqual(embed["title"], "✅ AI Data Generation Complete")
        self.assertEqual(embed["color"], 3066993)
        self.assertIn("1m 05s", embed["description"])

    @patch("trivia.notifications.urllib.request.urlopen")
    def test_execute_pipeline_once_posts_failure_embed_and_reraises(
        self, mock_urlopen: MagicMock
    ) -> None:
        mock_response = MagicMock()
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        def failing_runner(name: str) -> None:
            if name == "generate_quiz_questions":
                raise CommandError("API timeout")

        times = iter(
            [
                datetime(2026, 11, 16, 7, 30, 0, tzinfo=timezone.utc),
                datetime(2026, 11, 16, 7, 30, 12, tzinfo=timezone.utc),
            ]
        )
        with self.assertRaises(CommandError):
            execute_pipeline_once(
                scheduled_utc=datetime(2026, 11, 16, 7, 30, 0, tzinfo=timezone.utc),
                runner=failing_runner,
                now_fn=lambda: next(times),
                webhook_url="https://discord.example.com/datapipes",
            )

        req = mock_urlopen.call_args.args[0]
        payload = json.loads(req.data.decode("utf-8"))
        embed = payload["embeds"][0]
        self.assertEqual(embed["title"], "🚨 AI Data Generation Alert")
        self.assertEqual(embed["color"], 15158332)
        self.assertIn("generate_quiz_questions", embed["description"])
        self.assertIn("API timeout", embed["description"])

    @patch("trivia.notifications.urllib.request.urlopen")
    def test_post_discord_alert_swallows_network_error(
        self, mock_urlopen: MagicMock
    ) -> None:
        mock_urlopen.side_effect = urllib.error.URLError("down")
        ok = post_discord_alert(
            "https://discord.example.com/datapipes",
            title="test",
            description="desc",
            color=123,
            timestamp_iso="2026-11-16T07:30:00Z",
        )
        self.assertFalse(ok)

    @patch("trivia.management.commands.run_scheduler.connections")
    @patch("trivia.management.commands.run_scheduler.close_old_connections")
    def test_close_idle_db_connections_skips_atomic_blocks(
        self, mock_close_old: MagicMock, mock_connections: MagicMock
    ) -> None:
        idle_conn = MagicMock(in_atomic_block=False)
        atomic_conn = MagicMock(in_atomic_block=True)
        mock_connections.all.return_value = [idle_conn, atomic_conn]

        close_idle_db_connections()

        mock_close_old.assert_called_once_with()
        mock_connections.all.assert_called_once_with(initialized_only=True)
        idle_conn.close.assert_called_once_with()
        atomic_conn.close.assert_not_called()

    @patch("trivia.management.commands.run_scheduler.close_idle_db_connections")
    @patch("trivia.management.commands.run_scheduler.close_old_connections")
    @patch("trivia.notifications.urllib.request.urlopen")
    def test_execute_pipeline_once_refreshes_and_closes_db_connections(
        self,
        mock_urlopen: MagicMock,
        mock_close_old: MagicMock,
        mock_close_idle: MagicMock,
    ) -> None:
        mock_response = MagicMock()
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        times = iter(
            [
                datetime(2026, 11, 16, 7, 30, 0, tzinfo=timezone.utc),
                datetime(2026, 11, 16, 7, 31, 0, tzinfo=timezone.utc),
            ]
        )
        execute_pipeline_once(
            scheduled_utc=datetime(2026, 11, 16, 7, 30, 0, tzinfo=timezone.utc),
            runner=lambda _name: None,
            now_fn=lambda: next(times),
            webhook_url="https://discord.example.com/datapipes",
        )
        self.assertEqual(mock_close_old.call_count, 2)
        mock_close_idle.assert_called_once_with()

        mock_close_old.reset_mock()
        mock_close_idle.reset_mock()

        def fail_first(_name: str) -> None:
            raise RuntimeError("server closed the connection unexpectedly")

        fail_times = iter(
            [
                datetime(2026, 11, 16, 7, 30, 0, tzinfo=timezone.utc),
                datetime(2026, 11, 16, 7, 30, 1, tzinfo=timezone.utc),
            ]
        )
        with self.assertRaises(CommandError):
            execute_pipeline_once(
                scheduled_utc=datetime(2026, 11, 16, 7, 30, 0, tzinfo=timezone.utc),
                runner=fail_first,
                now_fn=lambda: next(fail_times),
                webhook_url="https://discord.example.com/datapipes",
            )
        mock_close_old.assert_called_once_with()
        mock_close_idle.assert_called_once_with()
