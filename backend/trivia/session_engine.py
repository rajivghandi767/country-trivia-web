from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from django.core.cache import cache

from . import ai_service
from .constants import (
    AI_KNOWLEDGE_CUTOFF,
    DEFAULT_QUIZ_TOPIC,
    GameMode,
    MAX_ANSWER_LENGTH,
    QUIZ_QUESTION_COUNT,
    QUIZ_TOPIC_OPTIONS,
    ResultType,
    SESSION_STATE_CACHE_KEY_PREFIX,
    SESSION_STATE_TTL,
    SHUFFLE_COUNTRY_LIMIT,
    SessionStatus,
)
from .models import Country, QuizQuestion


def _default_high_scores() -> dict[str, int]:
    return {
        GameMode.CAPITAL.value: 0,
        GameMode.COUNTRY.value: 0,
    }


@dataclass
class TurnResult:
    result_type: str | None
    message: str
    fun_fact: str | None
    country_name: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "type": self.result_type,
            "message": self.message,
            "fun_fact": self.fun_fact,
            "country_name": self.country_name,
        }


@dataclass
class TriviaSessionState:
    game_mode: str | None = None
    topic: str | None = None
    question_ids: list[int] = field(default_factory=list)
    current_index: int = 0
    score: int = 0
    answered_count: int = 0
    is_answered: bool = False
    last_result: TurnResult | None = None
    high_scores: dict[str, int] = field(default_factory=_default_high_scores)


class TriviaSessionEngine:
    """Server-authoritative game state manager persisted in Django cache/Redis."""

    @staticmethod
    def cache_key(session_key: str) -> str:
        return f"{SESSION_STATE_CACHE_KEY_PREFIX}{session_key}"

    @classmethod
    def load(cls, session_key: str) -> TriviaSessionState:
        raw = cache.get(cls.cache_key(session_key))
        if isinstance(raw, TriviaSessionState):
            return raw
        return TriviaSessionState()

    @classmethod
    def save(cls, session_key: str, state: TriviaSessionState) -> None:
        cache.set(cls.cache_key(session_key), state, timeout=SESSION_STATE_TTL)

    @staticmethod
    def start_game(
        state: TriviaSessionState,
        mode: str,
        topic: str | None = None,
    ) -> TriviaSessionState:
        if mode not in (
            GameMode.CAPITAL.value,
            GameMode.COUNTRY.value,
            GameMode.AI_QUIZ.value,
        ):
            raise ValueError("Invalid game mode.")

        preserved_high_scores = dict(state.high_scores)

        if mode == GameMode.AI_QUIZ.value:
            selected_topic = (topic or DEFAULT_QUIZ_TOPIC).strip()
            question_ids = list(
                QuizQuestion.objects.filter(topic__name__iexact=selected_topic)
                .order_by("?")
                .values_list("id", flat=True)[:QUIZ_QUESTION_COUNT]
            )
            if len(question_ids) < QUIZ_QUESTION_COUNT:
                raise ValueError(
                    f"Not enough pre-generated questions available for topic '{selected_topic}'."
                )
            return TriviaSessionState(
                game_mode=mode,
                topic=selected_topic,
                question_ids=question_ids,
                high_scores=preserved_high_scores,
            )

        country_ids = list(
            Country.objects.order_by("?").values_list("id", flat=True)[
                :SHUFFLE_COUNTRY_LIMIT
            ]
        )
        if not country_ids:
            raise ValueError("No countries available to start a trivia session.")

        return TriviaSessionState(
            game_mode=mode,
            topic=None,
            question_ids=country_ids,
            high_scores=preserved_high_scores,
        )

    @staticmethod
    def submit_answer(
        state: TriviaSessionState,
        user_answer: str,
        *,
        is_skipped: bool = False,
    ) -> TriviaSessionState:
        if not state.game_mode or state.current_index >= len(state.question_ids):
            raise ValueError("No active question to answer.")
        if state.is_answered:
            raise ValueError("Current question has already been answered.")

        cleaned_answer = user_answer.strip()
        if len(cleaned_answer) > MAX_ANSWER_LENGTH:
            raise ValueError(
                f"Answer exceeds maximum length of {MAX_ANSWER_LENGTH} characters."
            )

        current_id = state.question_ids[state.current_index]

        if state.game_mode == GameMode.AI_QUIZ.value:
            if not cleaned_answer:
                raise ValueError("No answer provided.")
            question = QuizQuestion.objects.filter(pk=current_id).first()
            if question is None:
                raise ValueError("Question is no longer available.")

            is_correct = cleaned_answer.lower() == question.correct_answer.strip().lower()
            state.answered_count += 1
            if is_correct:
                state.score += 1
                result_type = ResultType.CORRECT.value
                message = "Correct!"
            else:
                result_type = ResultType.INCORRECT.value
                message = f"Incorrect 😔, the correct answer was {question.correct_answer}"

            state.last_result = TurnResult(
                result_type=result_type,
                message=message,
                fun_fact=question.fun_fact or None,
            )
            state.is_answered = True
            return state

        country = Country.objects.filter(pk=current_id).first()
        if country is None:
            raise ValueError("Country question is no longer available.")

        if is_skipped:
            primary_capital = country.capital.split("|")[0]
            feedback_message = (
                f"The capital of {country.name} is {primary_capital}"
                if state.game_mode == GameMode.CAPITAL.value
                else f"{primary_capital} is the capital of {country.name}"
            )
            state.answered_count += 1
            state.last_result = TurnResult(
                result_type=None,
                message=feedback_message,
                fun_fact=ai_service.get_fun_fact(country.name),
                country_name=country.name,
            )
            state.is_answered = True
            return state

        if not cleaned_answer:
            raise ValueError("No answer provided.")

        grade_result: ai_service.CapitalGradeResult | ai_service.CountryGradeResult
        if state.game_mode == GameMode.CAPITAL.value:
            grade_result = ai_service.grade_capital_answer(
                country.name, country.capital, cleaned_answer
            )
        else:
            grade_result = ai_service.grade_country_answer(
                country.name, country.capital, cleaned_answer
            )

        state.answered_count += 1
        is_correct = bool(grade_result.get("is_correct", False))
        if is_correct:
            raw_points = grade_result.get("points_awarded", 1)
            points_awarded = raw_points if isinstance(raw_points, int) else 1
            state.score += max(points_awarded, 1)
            result_type = ResultType.CORRECT.value
        else:
            result_type = ResultType.INCORRECT.value

        feedback_message = str(
            grade_result.get("feedback_message") or "Incorrect 😔"
        )
        state.last_result = TurnResult(
            result_type=result_type,
            message=feedback_message,
            fun_fact=ai_service.get_fun_fact(country.name),
            country_name=country.name,
        )
        state.is_answered = True
        return state

    @staticmethod
    def advance_question(state: TriviaSessionState) -> TriviaSessionState:
        if not state.game_mode or state.current_index >= len(state.question_ids):
            raise ValueError("No active game to advance.")
        if not state.is_answered:
            raise ValueError("Answer or skip the current question before continuing.")

        state.current_index += 1
        state.is_answered = False
        state.last_result = None

        if state.current_index >= len(state.question_ids):
            if state.game_mode in (GameMode.CAPITAL.value, GameMode.COUNTRY.value):
                prev_best = state.high_scores.get(state.game_mode, 0)
                if state.score > prev_best:
                    state.high_scores[state.game_mode] = state.score

        return state

    @staticmethod
    def return_to_menu(state: TriviaSessionState) -> TriviaSessionState:
        return TriviaSessionState(high_scores=dict(state.high_scores))

    @staticmethod
    def _serialize_current_question(
        state: TriviaSessionState,
    ) -> dict[str, Any] | None:
        if not state.game_mode or state.current_index >= len(state.question_ids):
            return None

        current_id = state.question_ids[state.current_index]

        if state.game_mode == GameMode.AI_QUIZ.value:
            question = QuizQuestion.objects.filter(pk=current_id).first()
            if question is None:
                return None
            return {
                "prompt": question.question_text,
                "input_type": "multiple_choice",
                "options": list(question.options),
                "report_country_name": None,
                "report_question_id": question.id,
            }

        country = Country.objects.filter(pk=current_id).first()
        if country is None:
            return None

        if state.game_mode == GameMode.CAPITAL.value:
            return {
                "prompt": f"What is the capital of {country.name}?",
                "input_type": "text",
                "options": [],
                "report_country_name": country.name,
                "report_question_id": None,
            }

        primary_capital = country.capital.split("|")[0]
        revealed_name = (
            state.last_result.country_name
            if state.is_answered and state.last_result
            else None
        )
        return {
            "prompt": f"{primary_capital} is the capital of which country?",
            "input_type": "text",
            "options": [],
            "report_country_name": revealed_name,
            "report_question_id": None,
        }

    @classmethod
    def serialize_for_api(
        cls,
        state: TriviaSessionState,
        *,
        csrf_token: str | None = None,
    ) -> dict[str, Any]:
        total_count = len(state.question_ids)
        if not state.game_mode:
            status_state = SessionStatus.MENU
            is_game_over = False
            current_question_number = 0
        elif state.current_index >= total_count:
            status_state = SessionStatus.GAME_OVER
            is_game_over = True
            current_question_number = total_count
        else:
            status_state = SessionStatus.PLAYING
            is_game_over = False
            current_question_number = state.current_index + 1

        accuracy_percentage = (
            round((state.score / state.answered_count) * 100)
            if state.answered_count > 0
            else 0
        )

        payload: dict[str, Any] = {
            "status_state": status_state.value,
            "game_mode": state.game_mode,
            "topic": state.topic,
            "score": state.score,
            "current_question_number": current_question_number,
            "total_count": total_count,
            "answered_count": state.answered_count,
            "accuracy_percentage": accuracy_percentage,
            "is_answered": state.is_answered,
            "is_game_over": is_game_over,
            "current_question": (
                cls._serialize_current_question(state)
                if status_state == SessionStatus.PLAYING
                else None
            ),
            "last_result": state.last_result.to_dict() if state.last_result else None,
            "high_scores": {
                GameMode.CAPITAL.value: state.high_scores.get(
                    GameMode.CAPITAL.value, 0
                ),
                GameMode.COUNTRY.value: state.high_scores.get(
                    GameMode.COUNTRY.value, 0
                ),
            },
            "available_topics": list(QUIZ_TOPIC_OPTIONS),
            "knowledge_cutoff": AI_KNOWLEDGE_CUTOFF,
        }
        if csrf_token is not None:
            payload["csrf_token"] = csrf_token
        return payload
