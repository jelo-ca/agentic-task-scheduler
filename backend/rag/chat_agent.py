from __future__ import annotations

from datetime import datetime
from typing import List, Tuple

import pytz

from backend.rag.context_builder import build_context
from backend.logging_utils import get_component_logger

_SYSTEM = (
    "You are a personal scheduling assistant. "
    "Answer using ONLY the calendar context provided. "
    "If the answer is not in the context, say so clearly."
)

logger = get_component_logger("rag.chat_agent")


def ask(question: str, user_timezone: str) -> Tuple[str, List[str]]:
    logger.debug("[ChatAgent] ask started question=%r timezone=%s", question, user_timezone)
    chunks = build_context(question, user_timezone)

    context_text = (
        "\n".join(c.text for c in chunks)
        if chunks
        else "No scheduled tasks or calendar events found."
    )

    tz = pytz.timezone(user_timezone)
    today_str = datetime.now(tz).strftime("%A, %B %d %Y, %I:%M %p %Z")

    prompt = (
        f"{_SYSTEM}\n\n"
        f"Today: {today_str}\n\n"
        f"=== SCHEDULE CONTEXT ===\n{context_text}\n\n"
        f"=== QUESTION ===\n{question}"
    )

    from backend.config import GEMINI_API_KEY, GEMINI_FALLBACK_MODEL, GEMINI_MODEL  # noqa: PLC0415 — deferred to avoid circular at import time

    if not GEMINI_API_KEY:
        logger.debug("[ChatAgent] ask aborted: GEMINI_API_KEY not configured.")
        return "GEMINI_API_KEY not configured.", []

    from google import genai

    client = genai.Client(api_key=GEMINI_API_KEY)
    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt,
            config=genai.types.GenerateContentConfig(temperature=0.3),
        )
    except Exception as exc:
        error_text = str(exc).lower()
        can_retry = (
            "404" in error_text
            or "not_found" in error_text
            or "no longer available" in error_text
        )
        if can_retry and GEMINI_FALLBACK_MODEL and GEMINI_FALLBACK_MODEL != GEMINI_MODEL:
            logger.warning(
                "Primary model '%s' unavailable; retrying with fallback '%s'.",
                GEMINI_MODEL,
                GEMINI_FALLBACK_MODEL,
            )
            response = client.models.generate_content(
                model=GEMINI_FALLBACK_MODEL,
                contents=prompt,
                config=genai.types.GenerateContentConfig(temperature=0.3),
            )
        else:
            raise
    answer_text = response.text
    logger.debug(
        "[ChatAgent] return answer_preview=%r context_chunks=%s",
        (answer_text[:300] + "...") if len(answer_text) > 300 else answer_text,
        len(chunks),
    )
    return answer_text, [c.text for c in chunks]
