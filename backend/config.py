from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root (no-op if file absent; real env vars take precedence)
_root = Path(__file__).resolve().parent.parent
load_dotenv(_root / ".env", override=False)

GEMINI_API_KEY: str = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL: str = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_FALLBACK_MODEL: str = os.environ.get("GEMINI_FALLBACK_MODEL", "gemini-2.5-flash")

GOOGLE_CALENDAR_CLIENT_ID: str = os.environ.get("GOOGLE_CALENDAR_CLIENT_ID", "")
GOOGLE_CALENDAR_CLIENT_SECRET: str = os.environ.get("GOOGLE_CALENDAR_CLIENT_SECRET", "")
GOOGLE_CALENDAR_REDIRECT_URI: str = os.environ.get(
    "GOOGLE_CALENDAR_REDIRECT_URI", "http://localhost:8501/oauth2callback"
)
GOOGLE_CALENDAR_TOKEN_PATH: str = os.environ.get(
    "GOOGLE_CALENDAR_TOKEN_PATH", ".google_token.json"
)

DEFAULT_TIMEZONE: str = os.environ.get("DEFAULT_TIMEZONE", "America/Los_Angeles")

DEV_COMPONENT_LOGGING: bool = os.environ.get("DEV_COMPONENT_LOGGING", "false").strip().lower() in {
    "1",
    "true",
    "yes",
    "on",
}
