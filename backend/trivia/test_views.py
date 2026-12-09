from __future__ import annotations

from http import HTTPStatus
import json
import urllib.error
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from rest_framework.throttling import ScopedRateThrottle
from trivia.constants import (
    GradingMethod,
    MAX_ANSWER_LENGTH,
    MAX_ISSUE_NOTE_LENGTH,
)
from trivia.models import Country, CountryFunFact, QuizQuestion, QuizTopic, ReportedIssue


class AIQuizTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.client = APIClient()
        self.topic = QuizTopic.objects.create(name="World Geography")
        self.question = QuizQuestion.objects.create(
            topic=self.topic,
            question_text="What is the capital of France?",
            options=["Paris", "London", "Berlin", "Madrid"],
            correct_answer="Paris",
            fun_fact="Paris is known as the city of light.",
        )
        for i in range(9):
            QuizQuestion.objects.create(
                topic=self.topic,
                question_text=f"Question {i}",
                options=["A", "B", "C", "D"],
                correct_answer="A",
                fun_fact="Fact",
            )

    def test_generate_quiz(self) -> None:
        response = self.client.get("/api/ai-quiz/generate/?topic=World Geography")
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = response.json()
        self.assertEqual(len(data), 10)
        self.assertNotIn("correctAnswer", data[0])
        self.assertNotIn("funFact", data[0])
        self.assertIn("options", data[0])

    def test_check_answer_correct(self) -> None:
        response = self.client.post(
            f"/api/ai-quiz/{self.question.id}/check-answer/",
            {"user_answer": "Paris"},
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = response.json()
        self.assertTrue(data["is_correct"])
        self.assertEqual(data["correct_answer"], "Paris")
        self.assertEqual(data["fun_fact"], "Paris is known as the city of light.")

    def test_check_answer_incorrect(self) -> None:
        response = self.client.post(
            f"/api/ai-quiz/{self.question.id}/check-answer/",
            {"user_answer": "London"},
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = response.json()
        self.assertFalse(data["is_correct"])
        self.assertEqual(data["correct_answer"], "Paris")
        self.assertEqual(data["fun_fact"], "Paris is known as the city of light.")


class CountryTriviaTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.client = APIClient()
        self.country = Country.objects.create(
            name="South Africa",
            capital="Pretoria|Cape Town|Bloemfontein",
            continent="Africa",
        )
        self.uk = Country.objects.create(
            name="United Kingdom",
            capital="London",
            continent="Europe",
        )
        CountryFunFact.objects.create(
            country=self.country,
            fact_text="Did you know South Africa has three capital cities?",
            is_ai_generated=False,
        )

    def test_shuffled_countries_masks_capital_in_capital_mode(self) -> None:
        response = self.client.get("/api/trivia/?shuffle=true&mode=capital")
        self.assertEqual(response.status_code, HTTPStatus.OK)
        results = response.json()["results"]
        self.assertEqual(len(results), 2)
        for item in results:
            self.assertTrue(item["name"])
            self.assertEqual(item["capital"], "")

    def test_shuffled_countries_masks_name_and_normalizes_capital_in_country_mode(
        self,
    ) -> None:
        response = self.client.get("/api/trivia/?shuffle=true&mode=country")
        self.assertEqual(response.status_code, HTTPStatus.OK)
        results = response.json()["results"]
        sa_item = next(item for item in results if item["id"] == self.country.id)
        self.assertEqual(sa_item["name"], "")
        self.assertEqual(sa_item["capital"], "Pretoria")

    def test_check_answer_deterministic_and_fuzzy_with_fun_fact(self) -> None:
        response = self.client.post(
            f"/api/trivia/{self.country.id}/check-answer/",
            {"user_answer": "Pretoria", "game_mode": "capital"},
            format="json",
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = response.json()
        self.assertTrue(data["is_correct"])
        self.assertEqual(data["grading_method"], "deterministic")
        self.assertEqual(
            data["fun_fact"],
            "Did you know South Africa has three capital cities?",
        )
        self.assertEqual(data["country_name"], "South Africa")

    def test_check_answer_country_alias(self) -> None:
        response = self.client.post(
            f"/api/trivia/{self.uk.id}/check-answer/",
            {"user_answer": "UK", "game_mode": "country"},
            format="json",
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        data = response.json()
        self.assertTrue(data["is_correct"])
        self.assertEqual(data["grading_method"], "deterministic")

    def test_check_answer_skip_capital_and_country_modes(self) -> None:
        cap_skip = self.client.post(
            f"/api/trivia/{self.country.id}/check-answer/",
            {"user_answer": "", "game_mode": "capital", "is_skipped": True},
            format="json",
        )
        self.assertEqual(cap_skip.status_code, HTTPStatus.OK)
        cap_data = cap_skip.json()
        self.assertFalse(cap_data["is_correct"])
        self.assertTrue(cap_data["is_skipped"])
        self.assertEqual(
            cap_data["feedback_message"],
            "The capital of South Africa is Pretoria",
        )
        self.assertIn("fun_fact", cap_data)

        country_skip = self.client.post(
            f"/api/trivia/{self.country.id}/check-answer/",
            {"user_answer": "", "game_mode": "country", "is_skipped": True},
            format="json",
        )
        self.assertEqual(country_skip.status_code, HTTPStatus.OK)
        country_data = country_skip.json()
        self.assertEqual(
            country_data["feedback_message"],
            "Pretoria is the capital of South Africa",
        )

    def test_check_answer_missing_payload_returns_400(self) -> None:
        response = self.client.post(
            f"/api/trivia/{self.country.id}/check-answer/",
            {},
            format="json",
        )
        self.assertEqual(response.status_code, HTTPStatus.BAD_REQUEST)

    def test_unparameterized_countries_masks_capital_by_default(self) -> None:
        response = self.client.get("/api/trivia/?shuffle=true")
        self.assertEqual(response.status_code, HTTPStatus.OK)
        results = response.json()["results"]
        for item in results:
            self.assertEqual(item["capital"], "")

    def test_check_answer_rejects_oversized_answer(self) -> None:
        response = self.client.post(
            f"/api/trivia/{self.country.id}/check-answer/",
            {"user_answer": "a" * (MAX_ANSWER_LENGTH + 1), "game_mode": "capital"},
            format="json",
        )
        self.assertEqual(response.status_code, HTTPStatus.BAD_REQUEST)

    @patch("trivia.ai_service.ACTIVE_MODEL_NAME", "gemini-2.5-flash")
    @patch("trivia.ai_service.api_key", "test-key")
    @patch("trivia.ai_service._generate_ai_json")
    def test_check_answer_does_not_persist_live_ai_facts_or_cache_invalid_schema(
        self, mock_ai_json: MagicMock
    ) -> None:
        initial_fact_count = CountryFunFact.objects.count()
        mock_ai_json.return_value = {
            "is_correct": True,
            "all_capitals_guessed": False,
            "correct_guesses": ["Tshwane"],
            "incorrect_guesses": [],
            "missed_capitals": ["Cape Town"],
            "points_awarded": 1,
            "shared_capital_info": None,
            "feedback_message": "Injected fact attempt",
            "extra_facts": ["Injected extra fact"],
        }
        response = self.client.post(
            f"/api/trivia/{self.country.id}/check-answer/",
            {"user_answer": "Tshwane", "game_mode": "capital"},
            format="json",
        )
        self.assertEqual(response.status_code, HTTPStatus.OK)
        self.assertEqual(CountryFunFact.objects.count(), initial_fact_count)
        self.assertNotIn("extra_facts", response.json())

        # Malformed LLM payload falls back cleanly and is not cached
        mock_ai_json.return_value = {"is_correct": "not-a-bool"}
        bad_response = self.client.post(
            f"/api/trivia/{self.country.id}/check-answer/",
            {"user_answer": "totally wrong guess", "game_mode": "capital"},
            format="json",
        )
        self.assertEqual(bad_response.status_code, HTTPStatus.OK)
        self.assertEqual(bad_response.json()["grading_method"], GradingMethod.HARD_FALLBACK)

    def test_ai_scope_throttle_enforced(self) -> None:
        with patch.dict(ScopedRateThrottle.THROTTLE_RATES, {"ai": "1/minute"}):
            first = self.client.post(
                f"/api/trivia/{self.country.id}/check-answer/",
                {"user_answer": "Pretoria", "game_mode": "capital"},
                format="json",
            )
            self.assertEqual(first.status_code, HTTPStatus.OK)
            second = self.client.post(
                f"/api/trivia/{self.country.id}/check-answer/",
                {"user_answer": "Pretoria", "game_mode": "capital"},
                format="json",
            )
            self.assertEqual(second.status_code, HTTPStatus.TOO_MANY_REQUESTS)


class ReportedIssueSecurityTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.client = APIClient()

    def test_report_issue_post_ignores_readonly_fields(self) -> None:
        response = self.client.post(
            "/api/report-issue/",
            {
                "issue_type": "fact_error",
                "country_name": "France",
                "user_note": "Fact needs update",
                "resolved": True,
            },
            format="json",
        )
        self.assertEqual(response.status_code, HTTPStatus.CREATED)
        issue = ReportedIssue.objects.get()
        self.assertFalse(issue.resolved)

    def test_report_issue_get_not_allowed(self) -> None:
        response = self.client.get("/api/report-issue/")
        self.assertEqual(response.status_code, HTTPStatus.METHOD_NOT_ALLOWED)

    def test_report_issue_note_max_length(self) -> None:
        response = self.client.post(
            "/api/report-issue/",
            {
                "issue_type": "typo",
                "user_note": "x" * (MAX_ISSUE_NOTE_LENGTH + 1),
            },
            format="json",
        )
        self.assertEqual(response.status_code, HTTPStatus.BAD_REQUEST)

    @override_settings(DISCORD_BUG_WEBHOOK_URL="https://discord.example.com/bug-webhook")
    @patch("trivia.notifications.urllib.request.urlopen")
    def test_report_issue_dispatches_discord_bug_webhook(
        self, mock_urlopen: MagicMock
    ) -> None:
        mock_response = MagicMock()
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        response = self.client.post(
            "/api/report-issue/",
            {
                "issue_type": "fact_error",
                "country_name": "Brazil",
                "question_id": 42,
                "user_note": "Outdated @everyone note",
            },
            format="json",
        )
        self.assertEqual(response.status_code, HTTPStatus.CREATED)
        mock_urlopen.assert_called_once()
        req = mock_urlopen.call_args.args[0]
        self.assertEqual(req.full_url, "https://discord.example.com/bug-webhook")
        sent_payload = json.loads(req.data.decode("utf-8"))
        self.assertEqual(sent_payload["allowed_mentions"], {"parse": []})
        self.assertIn("Brazil", sent_payload["content"])
        self.assertIn("42", sent_payload["content"])
        self.assertIn("Outdated @everyone note", sent_payload["content"])

    @override_settings(DISCORD_BUG_WEBHOOK_URL="https://discord.example.com/bug-webhook")
    @patch("trivia.notifications.urllib.request.urlopen")
    def test_report_issue_still_returns_201_when_webhook_errors(
        self, mock_urlopen: MagicMock
    ) -> None:
        mock_urlopen.side_effect = urllib.error.URLError("timeout")
        response = self.client.post(
            "/api/report-issue/",
            {
                "issue_type": "ui_bug",
                "user_note": "Modal cut off on mobile",
            },
            format="json",
        )
        self.assertEqual(response.status_code, HTTPStatus.CREATED)
        self.assertEqual(ReportedIssue.objects.count(), 1)

