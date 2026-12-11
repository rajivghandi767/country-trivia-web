from __future__ import annotations

from enum import StrEnum
from typing import Final


class GameMode(StrEnum):
    CAPITAL = "capital"
    COUNTRY = "country"
    AI_QUIZ = "ai-quiz"


class SessionStatus(StrEnum):
    MENU = "menu"
    PLAYING = "playing"
    GAME_OVER = "game_over"


class ResultType(StrEnum):
    CORRECT = "correct"
    INCORRECT = "incorrect"


class GradingMethod(StrEnum):
    DETERMINISTIC = "deterministic"
    FUZZY = "fuzzy"
    AI = "ai"
    HARD_FALLBACK = "hard_fallback"


# Grading & Gameplay Constants
FUZZY_MATCH_THRESHOLD: Final[int] = 85
QUIZ_QUESTION_COUNT: Final[int] = 10
SHUFFLE_COUNTRY_LIMIT: Final[int] = 20
MAX_ANSWER_LENGTH: Final[int] = 150

# Background AI Generation Pool Limits & Batch Sizes
FACT_STOCK_LIMIT: Final[int] = 25
FACT_BATCH_SIZE: Final[int] = 25
QUIZ_STOCK_LIMIT: Final[int] = 500
QUIZ_BATCH_SIZE: Final[int] = 15

# Cache Keys, TTLs (in seconds) & Validation Limits
ALL_CAPITALS_MAP_CACHE_KEY: Final[str] = "all_capitals_map"
AI_CAPITAL_CACHE_KEY_PREFIX: Final[str] = "ai_capital"
AI_COUNTRY_CACHE_KEY_PREFIX: Final[str] = "ai_country"
SESSION_STATE_CACHE_KEY_PREFIX: Final[str] = "trivia_session:"
CAPITAL_MAP_CACHE_TTL: Final[int] = 86400  # 24 hours
SESSION_STATE_TTL: Final[int] = 86400  # 24 hours
AI_GRADING_CACHE_TTL: Final[int] = 60 * 60 * 24 * 30  # 30 days
MAX_ISSUE_NOTE_LENGTH: Final[int] = 1000
DISCORD_TIMEOUT_SECONDS: Final[int] = 10
DISCORD_SUCCESS_COLOR: Final[int] = 0x2ECC71
DISCORD_FAIL_COLOR: Final[int] = 0xE74C3C

# LLM Generation Parameters
AI_KNOWLEDGE_CUTOFF: Final[str] = "January 2025"
AI_GRADING_TEMPERATURE: Final[float] = 0.0
AI_GRADING_MAX_TOKENS: Final[int] = 512
AI_DEFAULT_MAX_TOKENS: Final[int] = 4096
AI_FUN_FACT_TEMPERATURE: Final[float] = 0.7
AI_BATCH_FACT_TEMPERATURE: Final[float] = 0.8
AI_QUIZ_BATCH_MAX_TOKENS: Final[int] = 6000
AI_TOP_P: Final[float] = 1.0
AI_TOP_K: Final[float] = 1.0
JIT_FUN_FACT_COUNT: Final[int] = 3

# In-App Scheduler Schedule (America/New_York)
SCHEDULER_TARGET_HOUR: Final[int] = 2
SCHEDULER_TARGET_MINUTE: Final[int] = 30

# Gemini SDK HTTP Retry Policies (Web stays bounded inside Gunicorn's 30s timeout; Batch retries patiently)
GEMINI_WEB_RETRY_ATTEMPTS: Final[int] = 3
GEMINI_WEB_RETRY_INITIAL_DELAY: Final[float] = 0.5
GEMINI_WEB_RETRY_MAX_DELAY: Final[float] = 2.0
GEMINI_WEB_RETRY_EXP_BASE: Final[float] = 2.0
GEMINI_WEB_RETRY_JITTER: Final[float] = 0.5

GEMINI_BATCH_RETRY_ATTEMPTS: Final[int] = 5
GEMINI_BATCH_RETRY_INITIAL_DELAY: Final[float] = 2.0
GEMINI_BATCH_RETRY_MAX_DELAY: Final[float] = 30.0
GEMINI_BATCH_RETRY_EXP_BASE: Final[float] = 2.0
GEMINI_BATCH_RETRY_JITTER: Final[float] = 1.0

# Core AI Quiz Categories
QUIZ_TOPIC_OPTIONS: Final[tuple[dict[str, str], ...]] = (
    {"topic": "Formula 1", "label": "F1 🏎️"},
    {"topic": "English Premier League", "label": "English Premier League ⚽"},
    {"topic": "Caribbean History", "label": "Caribbean History 🏖️"},
)
CORE_QUIZ_TOPICS: Final[tuple[str, ...]] = tuple(
    item["topic"] for item in QUIZ_TOPIC_OPTIONS
)
DEFAULT_QUIZ_TOPIC: Final[str] = CORE_QUIZ_TOPICS[0]

# Canonical country aliases grouped by lowercase official database country name
COUNTRY_ALIASES_GROUPED: Final[dict[str, list[str]]] = {
    "united states": ["usa", "us", "america", "united states of america"],
    "united kingdom": ["uk", "great britain", "britain", "england"],
    "saint vincent and the grenadines": ["saint vincent", "st vincent", "svg"],
    "antigua and barbuda": ["antigua", "barbuda"],
    "the bahamas": ["bahamas"],
    "bosnia and herzegovina": ["bosnia", "herzegovina"],
    "democratic republic of the congo": [
        "drc",
        "dr congo",
        "congo-kinshasa",
        "congo kinshasa",
        "zaire",
    ],
    "republic of the congo": [
        "congo-brazzaville",
        "congo brazzaville",
        "congo republic",
        "congo",
    ],
    "dominican republic": ["dr"],
    "sao tome and principe": ["sao tome", "principe"],
    "trinidad and tobago": ["trinidad", "tobago", "t and t"],
    "united arab emirates": ["uae", "emirates"],
    "central african republic": ["car"],
    "the gambia": ["gambia"],
    "saint kitts and nevis": ["saint kitts", "st kitts", "nevis"],
    "cote d'ivoire": ["ivory coast", "cote divoire"],
    "north macedonia": ["macedonia"],
    "czechia": ["czech republic"],
    "eswatini": ["swaziland"],
    "east timor": ["timor-leste", "timor leste"],
    "cabo verde": ["cape verde"],
    "vatican city": ["holy see", "the vatican", "vatican"],
    "myanmar": ["burma"],
    "netherlands": ["holland", "the netherlands"],
    "philippines": ["the philippines"],
}

# Flattened O(1) lookup dictionary mapping alias -> canonical name
COMMON_COUNTRY_ALIASES: Final[dict[str, str]] = {
    alias: canonical_name
    for canonical_name, aliases in COUNTRY_ALIASES_GROUPED.items()
    for alias in aliases
}

