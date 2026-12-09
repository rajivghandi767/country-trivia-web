from __future__ import annotations

from typing import Any

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from trivia.ai_service import BATCH_RETRY_OPTIONS, _generate_ai_json
from trivia.constants import (
    AI_FUN_FACT_TEMPERATURE,
    AI_KNOWLEDGE_CUTOFF,
    AI_QUIZ_BATCH_MAX_TOKENS,
    CORE_QUIZ_TOPICS,
    QUIZ_BATCH_SIZE,
    QUIZ_STOCK_LIMIT,
)
from trivia.models import QuizQuestion, QuizTopic

REQUIRED_QUESTION_KEYS = ("question", "options", "correctAnswer", "funFact")


class Command(BaseCommand):
    help = "Generates AI quiz questions for the frontend topics."

    def handle(self, *args: Any, **kwargs: Any) -> None:
        errors: list[str] = []
        for topic_name in CORE_QUIZ_TOPICS:
            topic, _ = QuizTopic.objects.get_or_create(
                name__iexact=topic_name, defaults={"name": topic_name}
            )

            current_count = topic.questions.count()

            if current_count >= QUIZ_STOCK_LIMIT:
                self.stdout.write(
                    f"♻️ Stock limit reached ({current_count}/{QUIZ_STOCK_LIMIT}) for {topic_name}. Generating replacement batch..."
                )
            else:
                self.stdout.write(
                    f"📈 {topic_name} stock at {current_count}/{QUIZ_STOCK_LIMIT}. Generating more..."
                )

            self.stdout.write(f"🚀 Generating batch of {QUIZ_BATCH_SIZE} for: {topic_name}")

            prompt = f"""
            Generate a JSON list of EXACTLY {QUIZ_BATCH_SIZE} unique multiple-choice trivia questions for {topic_name}.
            STRICT QUALITY REQUIREMENTS:
            1. DIVERSITY: Mix easy, medium, and challenging questions. 
            2. FACT CHECK: Use historical/static data (Knowledge Cutoff {AI_KNOWLEDGE_CUTOFF}).
            3. FORMAT: [{{"question": "...", "options": ["A", "B", "C", "D"], "correctAnswer": "...", "funFact": "..."}}]
            
            CRITICAL: Ensure the JSON is perfectly formatted. Do not include stray characters or markdown blocks. 
            Ensure every opening quote has a matching closing quote.
            """

            try:
                quiz_data = _generate_ai_json(
                    prompt,
                    temperature=AI_FUN_FACT_TEMPERATURE,
                    max_tokens=AI_QUIZ_BATCH_MAX_TOKENS,
                    retry_options=BATCH_RETRY_OPTIONS,
                )
                if not isinstance(quiz_data, list):
                    raise ValueError(
                        f"Expected a JSON list of quiz questions, got {type(quiz_data).__name__}"
                    )

                candidate_items: list[dict[str, Any]] = []
                seen_questions: set[str] = set()
                for item in quiz_data:
                    if not isinstance(item, dict):
                        continue
                    if not all(key in item for key in REQUIRED_QUESTION_KEYS):
                        continue
                    question_text = item["question"]
                    options = item["options"]
                    correct_answer = item["correctAnswer"]
                    fun_fact = item["funFact"]
                    if (
                        not isinstance(question_text, str)
                        or not question_text.strip()
                        or question_text in seen_questions
                        or not isinstance(options, list)
                        or not options
                        or not all(isinstance(opt, str) and opt.strip() for opt in options)
                        or not isinstance(correct_answer, str)
                        or not correct_answer.strip()
                        or not isinstance(fun_fact, str)
                        or not fun_fact.strip()
                    ):
                        continue
                    seen_questions.add(question_text)
                    candidate_items.append(item)

                # Rotate oldest questions only after generation succeeds, keeping DB pool intact on errors
                with transaction.atomic():
                    existing_texts = set(
                        topic.questions.filter(
                            question_text__in=seen_questions
                        ).values_list("question_text", flat=True)
                    )
                    new_items = [
                        item
                        for item in candidate_items
                        if item["question"] not in existing_texts
                    ][:QUIZ_STOCK_LIMIT]

                    if new_items:
                        live_count = topic.questions.count()
                        overflow = max(0, live_count + len(new_items) - QUIZ_STOCK_LIMIT)
                        if overflow > 0:
                            self.stdout.write(
                                f"♻️ Rotating oldest {overflow} questions for {topic_name}..."
                            )
                            oldest_ids = list(
                                topic.questions.order_by("created_at", "id").values_list(
                                    "id", flat=True
                                )[:overflow]
                            )
                            QuizQuestion.objects.filter(id__in=oldest_ids).delete()

                        for item in new_items:
                            QuizQuestion.objects.create(
                                topic=topic,
                                question_text=item["question"],
                                options=item["options"],
                                correct_answer=item["correctAnswer"],
                                fun_fact=item["funFact"],
                            )

                saved = len(new_items)
                self.stdout.write(
                    self.style.SUCCESS(
                        f"✅ Saved {saved} new questions for {topic_name}"
                    )
                )

            except Exception as e:
                msg = f"{topic_name}: {e}"
                errors.append(msg)
                self.stderr.write(
                    self.style.ERROR(
                        f"❌ Error generating questions for {topic_name}: {e}"
                    )
                )

        if errors:
            raise CommandError(
                f"Failed to generate quiz questions: {'; '.join(errors)}"
            )

