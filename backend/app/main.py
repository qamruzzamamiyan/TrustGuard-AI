"""FastAPI application factory. Run with:  uvicorn app.main:app --reload"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings
from app.core.exceptions import register_exception_handlers
from app.database import init_db, make_engine, make_session_factory
from app.routes import cases, health, reports, fixtures
from app.services.ai_engine_client import AIEngine, build_ai_engine

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(settings: Settings | None = None, ai_engine: AIEngine | None = None) -> FastAPI:
    settings = settings or Settings()
    engine = make_engine(settings.database_url)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        settings.upload_dir.mkdir(parents=True, exist_ok=True)
        init_db(engine)
        if settings.ai_engine_mode == "local_fixture":
            from app.services.expogen_service import seed
            with app.state.session_factory() as db:
                seed(db)
        if settings.ai_engine_mode == "mock":
            logging.getLogger("trustguard").warning("AI_ENGINE_MODE=mock: results are DEMO output, not real AI analysis.")
        yield
        engine.dispose()

    app = FastAPI(
        title="TrustGuard AI Backend",
        version="1.0.0",
        description="Case intake, document processing and report storage for TrustGuard AI.",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.session_factory = make_session_factory(engine)
    app.state.ai_engine = ai_engine or build_ai_engine(settings)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(cases.router)
    app.include_router(fixtures.router)
    app.include_router(reports.router)
    return app


app = create_app()
