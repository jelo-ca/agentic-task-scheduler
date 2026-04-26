from __future__ import annotations

from fastapi import APIRouter

from backend.api import schemas
from backend.rag.chat_agent import ask

router = APIRouter()


@router.post("", response_model=schemas.ChatResponse)
def chat(body: schemas.ChatRequest):
    answer, context_used = ask(body.question, body.user_timezone)
    return schemas.ChatResponse(answer=answer, context_used=context_used)
