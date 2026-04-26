from __future__ import annotations

from fastapi import APIRouter

from backend.api import schemas
from backend.logging_utils import get_component_logger
from backend.rag.chat_agent import ask

router = APIRouter()
logger = get_component_logger("api.routes.chat")


@router.post("", response_model=schemas.ChatResponse)
def chat(body: schemas.ChatRequest):
    logger.debug("POST /chat question_len=%s", len(body.question))
    answer, context_used = ask(body.question, body.user_timezone)
    return schemas.ChatResponse(answer=answer, context_used=context_used)
