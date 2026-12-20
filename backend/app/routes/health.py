from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.common import ComponentStatus, HealthResponse
from app.utils.timeutil import to_iso, utcnow

router = APIRouter(tags=["health"])


@router.get("/api/health", response_model=HealthResponse)
async def health(request: Request, db: Session = Depends(get_db)):
    """Backend, database and AI engine status.

    Returns HTTP 503 when the database or the AI engine is not usable, so the
    frontend's Settings page never shows "Connected" for a broken setup.
    """
    try:
        db.execute(text("SELECT 1"))
        database = ComponentStatus(status="ok")
    except SQLAlchemyError:
        database = ComponentStatus(status="error", message="The database is not reachable.")

    ai = await request.app.state.ai_engine.health()
    healthy = database.status == "ok" and ai.status in ("ok", "mock")

    if healthy:
        message = ai.message if ai.status == "mock" else "Backend, database and AI engine are available."
    elif database.status != "ok":
        message = database.message or "Database error."
    else:
        message = f"AI engine not available: {ai.message}"

    body = HealthResponse(
        status="ok" if healthy else "degraded",
        message=message,
        backend=ComponentStatus(status="ok"),
        database=database,
        aiEngine=ai,
        checkedAt=to_iso(utcnow()),
    )
    return JSONResponse(status_code=200 if healthy else 503, content=body.model_dump(mode="json"))
