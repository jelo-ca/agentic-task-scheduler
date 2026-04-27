"""Streamlit UI for PlanPal using the in-process local demo (no FastAPI, no Gemini).

Run from repo root:

    streamlit run demo_local_frontend.py
"""
from __future__ import annotations

from typing import Any

import streamlit as st

import demo_local_system as local
import frontend.streamlit_app as app


def _local_api_request(method: str, path: str, **kwargs: Any) -> tuple[bool, Any]:
    try:
        if method == "GET" and path == "/tasks":
            return True, local.list_tasks()
        if method == "POST" and path == "/tasks":
            body = kwargs.get("json") or {}
            return True, local.create_task(
                body.get("raw_text", ""),
                body.get("user_timezone") or app.DEFAULT_TIMEZONE,
            )
        if method == "POST" and "/tasks/" in path and path.endswith("/confirm"):
            task_id = path.split("/")[2]
            return local.confirm_task(task_id)
        if method == "POST" and "/tasks/" in path and path.endswith("/sync"):
            task_id = path.split("/")[2]
            return local.sync_task(task_id)
        if method == "DELETE" and path.startswith("/tasks/"):
            task_id = path.split("/")[2]
            return local.delete_task(task_id)
        if method == "POST" and path == "/chat":
            body = kwargs.get("json") or {}
            answer, ctx = local.chat_answer(
                body.get("question", ""),
                body.get("user_timezone") or app.DEFAULT_TIMEZONE,
            )
            return True, {"answer": answer, "context_used": ctx}
        return False, f"Unsupported route for local demo: {method} {path}"
    except Exception as exc:
        return False, str(exc)


def _inject_theme_local_demo() -> None:
    st.info(
        "**Local demo (no FastAPI)** — tasks use the Gemini parser/orchestrator; "
        "chat uses Gemini over your confirmed schedule. Set **GEMINI_API_KEY** "
        "(see `backend.config`)."
    )
    app._planpal_base_inject_theme()


def main() -> None:
    app._api_request = _local_api_request
    if not hasattr(app, "_planpal_base_inject_theme"):
        app._planpal_base_inject_theme = app._inject_theme
    app._inject_theme = _inject_theme_local_demo
    app.main()


if __name__ == "__main__":
    main()
