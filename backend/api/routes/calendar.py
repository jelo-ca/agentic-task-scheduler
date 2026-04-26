from __future__ import annotations

from fastapi import APIRouter

from backend.api import schemas
from backend.logging_utils import get_component_logger

router = APIRouter()
logger = get_component_logger("api.routes.calendar")


@router.get("/freebusy", response_model=schemas.FreeBusyResponse)
def get_freebusy(start: str, end: str):
    logger.debug("GET /calendar/freebusy start=%s end=%s", start, end)
    # TODO: wire Google Calendar freebusy API (Phase 5)
    # start/end expected as RFC3339 strings, e.g. "2026-04-25T09:00:00-07:00"
    return schemas.FreeBusyResponse(busy=[])
