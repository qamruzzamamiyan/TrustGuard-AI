"""Stateless cloud API: service-token gateway and durable PostgreSQL state."""
import hmac
import logging
import os
from threading import Lock

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.config import Settings
from app.core.exceptions import register_exception_handlers
from app.database import Base, make_engine, make_session_factory
from app.routes import cases, health, reports, fixtures
from app.services.ai_engine_client import build_ai_engine

logger = logging.getLogger("trustguard.cloud")

def create_app(settings: Settings | None = None, token: str | None = None) -> FastAPI:
    app = FastAPI(title="TrustGuard AI — hosted simulation", docs_url=None,
                  redoc_url=None, openapi_url=None)
    token = token if token is not None else os.getenv("TRUSTGUARD_SERVICE_TOKEN", "")
    engine = None
    try:
        if settings is None:
            url = os.environ["DATABASE_URL"]
            for prefix in ("postgres://", "postgresql://"):
                if url.startswith(prefix):
                    url = "postgresql+psycopg://" + url[len(prefix):]
                    break
            if not url.startswith("postgresql+psycopg://"):
                raise ValueError("Hosted deployment requires PostgreSQL")
            settings = Settings(_env_file=None, database_url=url,
                                ai_engine_mode="local_fixture", app_env="development",
                                max_file_bytes=3*1024*1024, max_request_bytes=4*1024*1024)
        if len(token) < 32 or settings.ai_engine_mode != "local_fixture":
            raise ValueError("Hosted configuration incomplete")
        engine = make_engine(settings.database_url)
        app.state.settings = settings
        app.state.session_factory = make_session_factory(engine)
        app.state.ai_engine = build_ai_engine(settings)
    except Exception:
        logger.error("Hosted configuration incomplete; check database and service-token settings.")
        engine = None

    lock = Lock()
    initialized = False

    def initialize():
        nonlocal initialized
        with lock:
            if initialized:
                return
            from app import models
            from app.services.expogen_service import seed
            with engine.begin() as conn:
                if conn.dialect.name == "postgresql":
                    conn.execute(text("SELECT pg_advisory_xact_lock(74106210)"))
                Base.metadata.create_all(conn)
                with Session(bind=conn, expire_on_commit=False, autoflush=False) as db:
                    seed(db)
            initialized = True

    @app.middleware("http")
    async def authenticated(request: Request, call_next):
        if engine is None:
            return JSONResponse({"message": "Hosted API is not configured."}, status_code=503)
        supplied = request.headers.get("authorization", "")
        if not hmac.compare_digest(supplied.encode(), ("Bearer " + token).encode()):
            return JSONResponse({"message": "Unauthorized."}, status_code=401)
        try:
            await run_in_threadpool(initialize)
        except Exception:
            logger.error("Database initialization failed; inspect database configuration.")
            return JSONResponse({"message": "Database is unavailable."}, status_code=503)
        response = await call_next(request)
        response.headers["Cache-Control"] = "private, no-store"
        return response

    register_exception_handlers(app)
    for router in (health.router, cases.router, fixtures.router, reports.router):
        app.include_router(router)
    return app

app = create_app()
