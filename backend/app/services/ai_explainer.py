"""Turn cost evidence into a short explanation with the Claude API.

The model only receives the evidence and can only write text. It cannot
call tools or change anything in AWS. The API key comes from the
ANTHROPIC_API_KEY environment variable and is never logged.
"""
import json
import logging
import os
import threading

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"
DEFAULT_MODEL = "claude-haiku-5-5"
MAX_TOKENS = 400
TIMEOUT_SECONDS = 30

SYSTEM_PROMPT = (
    "You are a cloud cost analyst for AETHER-X. Use ONLY the evidence JSON "
    "provided by the user message. In 3 to 5 short sentences, explain which "
    "service and region explain the cost increase and by how much. Then list "
    "up to 3 things a human could review. You cannot take actions. Do not "
    "invent numbers. If the evidence does not show why the cost changed, say "
    "so. Reply in plain text."
)


class AiNotConfigured(Exception):
    """ANTHROPIC_API_KEY is missing."""


class AiUnavailable(Exception):
    """The AI service failed or returned something unusable."""


_cache: dict[str, dict] = {}
_lock = threading.Lock()


def clear_explanation_cache() -> None:
    with _lock:
        _cache.clear()


def explain_evidence(evidence: dict) -> dict:
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if not api_key:
        raise AiNotConfigured()

    model = os.getenv("ANTHROPIC_MODEL", DEFAULT_MODEL)
    payload_evidence = {k: v for k, v in evidence.items() if k != "cached"}
    cache_key = json.dumps(payload_evidence, sort_keys=True) + model

    with _lock:
        if cache_key in _cache:
            return {**_cache[cache_key], "cached": True}

        try:
            response = httpx.post(
                API_URL,
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": API_VERSION,
                    "content-type": "application/json",
                },
                json={
                    "model": model,
                    "max_tokens": MAX_TOKENS,
                    "system": SYSTEM_PROMPT,
                    "messages": [
                        {
                            "role": "user",
                            "content": "Evidence (JSON):\n"
                            + json.dumps(payload_evidence),
                        }
                    ],
                },
                timeout=TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as exc:
            logger.error("AI request failed: %s", type(exc).__name__)
            raise AiUnavailable() from exc

        if response.status_code != 200:
            logger.error("AI request returned status %s", response.status_code)
            raise AiUnavailable()

        try:
            blocks = response.json()["content"]
            text = "".join(b["text"] for b in blocks if b.get("type") == "text").strip()
        except (KeyError, TypeError, ValueError) as exc:
            logger.error("AI response could not be read")
            raise AiUnavailable() from exc

        if not text:
            raise AiUnavailable()

        result = {"summary": text, "model": model, "ai_generated": True}
        _cache[cache_key] = result

    return {**result, "cached": False}
