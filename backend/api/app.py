from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.logging_utils import get_component_logger
from backend.api.routes import calendar, chat, tasks

logger = get_component_logger("api.app")

app = FastAPI(
    title="Agentic Task Scheduler API",
    version="0.1.0",
    description="REST API for the multiagent personal task scheduler.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # local Streamlit frontend only
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tasks.router, prefix="/tasks", tags=["tasks"])
app.include_router(calendar.router, prefix="/calendar", tags=["calendar"])
app.include_router(chat.router, prefix="/chat", tags=["chat"])
logger.debug("API routers registered: tasks, calendar, chat.")


@app.get("/health", tags=["meta"])
def health():
    logger.debug("Health endpoint called.")
    return {"status": "ok", "version": "0.1.0"}
