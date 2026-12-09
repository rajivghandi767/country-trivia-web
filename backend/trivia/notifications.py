from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any

from .constants import DISCORD_TIMEOUT_SECONDS

logger = logging.getLogger(__name__)


def post_discord_webhook(
    webhook_url: str | None,
    payload: dict[str, Any],
    *,
    user_agent: str,
    context_label: str,
) -> bool:
    """POST a JSON payload to a Discord webhook with mention suppression and bounded timeout."""
    if not webhook_url:
        logger.info("%s webhook URL is not configured; skipping Discord post.", context_label)
        return False

    safe_payload: dict[str, Any] = {
        "allowed_mentions": {"parse": []},
        **payload,
    }
    req = urllib.request.Request(
        url=str(webhook_url),
        data=json.dumps(safe_payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "User-Agent": user_agent,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=DISCORD_TIMEOUT_SECONDS):
            return True
    except (urllib.error.URLError, OSError) as exc:
        logger.warning("Failed to post %s Discord notification: %s", context_label, exc)
        return False
