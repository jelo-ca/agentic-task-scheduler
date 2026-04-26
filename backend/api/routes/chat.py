from __future__ import annotations

from fastapi import APIRouter

from backend.api import schemas

router = APIRouter()


@router.post("", response_model=schemas.ChatResponse)
def chat(body: schemas.ChatRequest):
    # TODO: wire RAG Chat Agent (Phase 5)
    return schemas.ChatResponse(
        answer="RAG pipeline not yet implemented.",
        context_used=[],
    )
