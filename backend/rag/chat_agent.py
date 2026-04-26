from __future__ import annotations

import os
from datetime import datetime
from typing import List, Tuple

import pytz

from backend.rag.context_builder import build_context

_SYSTEM = (
    "You are a personal scheduling assistant. "
    "Answer using ONLY the calendar context provided. "
    "If the answer is not in the context, say so clearly."
)


def ask(question: str, user_timezone: str) -> Tuple[str, List[str]]:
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

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return "GEMINI_API_KEY not configured.", []

    import google.generativeai as genai

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(
        model_name="gemini-2.0-flash",
        generation_config={"temperature": 0.3},
    )
    response = model.generate_content(prompt)
    return response.text, [c.text for c in chunks]
