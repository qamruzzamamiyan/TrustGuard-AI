"""Adapter between this backend and the separately developed AI engine.

The rest of the backend only knows the ``AIEngine`` interface:

    await engine.analyze(request) -> AnalysisContent   (validated)
    await engine.health()         -> AIEngineHealth

To change how the real engine is called (URL, auth, request/response shape),
edit ``ExternalAIEngine`` below or the AI_ENGINE_* settings. Nothing else
needs to change.
"""
import logging
from typing import Protocol

import httpx
from pydantic import ValidationError

from app.config import Settings
from app.core.exceptions import AIEngineBadResponseError, AIEngineTimeoutError, AIEngineUnavailableError
from app.schemas.ai_engine import AIAnalyzeRequest
from app.schemas.common import AIEngineHealth
from app.schemas.report import AnalysisContent

logger = logging.getLogger("trustguard.ai")


class AIEngine(Protocol):
    mode: str

    async def analyze(self, request: AIAnalyzeRequest) -> AnalysisContent: ...

    async def health(self) -> AIEngineHealth: ...


def summarize_validation_error(exc: ValidationError) -> str:
    """Field paths + reasons only. Never echo values: they may be customer data."""
    parts = [f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors()[:8]]
    return "; ".join(parts)


def _dig(data: object, path: str) -> object:
    for key in [k for k in path.split(".") if k]:
        if not isinstance(data, dict) or key not in data:
            raise AIEngineBadResponseError(f"The AI engine response has no '{path}' field.")
        data = data[key]
    return data


class ExternalAIEngine:
    """Calls the teammate's engine over HTTP using HTTPX."""

    mode = "external"

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None):
        self._settings = settings
        self._transport = transport  # tests inject httpx.MockTransport here

    def _url(self, path: str) -> str:
        return self._settings.ai_engine_url.rstrip("/") + "/" + path.lstrip("/")

    def _headers(self) -> dict[str, str]:
        s = self._settings
        headers = {"Accept": "application/json"}
        if s.ai_engine_api_key:
            scheme = f"{s.ai_engine_auth_scheme} " if s.ai_engine_auth_scheme else ""
            headers[s.ai_engine_auth_header] = f"{scheme}{s.ai_engine_api_key}"
        return headers

    async def analyze(self, request: AIAnalyzeRequest) -> AnalysisContent:
        s = self._settings
        if not s.ai_engine_url:
            raise AIEngineUnavailableError("The AI engine is not configured (AI_ENGINE_URL is empty).")

        payload = request.model_dump(mode="json", exclude_none=True)
        try:
            async with httpx.AsyncClient(timeout=s.ai_engine_timeout, transport=self._transport) as client:
                response = await client.post(self._url(s.ai_engine_analyze_path), json=payload, headers=self._headers())
        except httpx.TimeoutException:
            logger.warning("AI engine timed out for case %s", request.caseId)
            raise AIEngineTimeoutError(
                f"The AI engine did not respond within {s.ai_engine_timeout:g} seconds."
            ) from None
        except httpx.HTTPError as exc:
            logger.warning("AI engine unreachable for case %s (%s)", request.caseId, type(exc).__name__)
            raise AIEngineUnavailableError("The AI engine could not be reached.") from None

        code = response.status_code
        if code in (401, 403):
            raise AIEngineUnavailableError(f"The AI engine rejected this backend's credentials (HTTP {code}).")
        if code == 429 or code >= 500:
            raise AIEngineUnavailableError(f"The AI engine is unavailable (HTTP {code}).")
        if code >= 400:
            raise AIEngineBadResponseError(f"The AI engine rejected the request (HTTP {code}).")

        try:
            body = response.json()
        except ValueError:
            raise AIEngineBadResponseError("The AI engine returned malformed JSON.") from None

        body = _dig(body, s.ai_engine_response_path)
        try:
            return AnalysisContent.model_validate(body)
        except ValidationError as exc:
            raise AIEngineBadResponseError(
                f"The AI engine response failed validation: {summarize_validation_error(exc)}"
            ) from None

    async def health(self) -> AIEngineHealth:
        s = self._settings
        if not s.ai_engine_url:
            return AIEngineHealth(mode=self.mode, status="not_configured", message="AI_ENGINE_URL is not set.")
        if not s.ai_engine_health_path:
            return AIEngineHealth(
                mode=self.mode, status="unknown", message="No AI engine health path is configured, so availability cannot be confirmed."
            )
        try:
            async with httpx.AsyncClient(timeout=s.ai_engine_health_timeout, transport=self._transport) as client:
                response = await client.get(self._url(s.ai_engine_health_path), headers=self._headers())
        except httpx.HTTPError:
            return AIEngineHealth(mode=self.mode, status="unavailable", message="The AI engine could not be reached.")
        if response.status_code >= 400:
            return AIEngineHealth(
                mode=self.mode, status="unavailable", message=f"The AI engine health check returned HTTP {response.status_code}."
            )
        return AIEngineHealth(mode=self.mode, status="ok", message="The AI engine responded to its health check.")


class DisabledAIEngine:
    mode = "disabled"

    async def analyze(self, request: AIAnalyzeRequest) -> AnalysisContent:
        raise AIEngineUnavailableError("The AI engine is disabled (AI_ENGINE_MODE=disabled), so no analysis can run.")

    async def health(self) -> AIEngineHealth:
        return AIEngineHealth(mode=self.mode, status="disabled", message="AI_ENGINE_MODE=disabled.")


def build_ai_engine(settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> AIEngine:
    if settings.ai_engine_mode == "local_fixture":
        from app.services.expogen_service import FixtureEngine
        return FixtureEngine()
    if settings.ai_engine_mode == "mock":
        from app.services.mock_ai_engine import MockAIEngine

        return MockAIEngine()
    if settings.ai_engine_mode == "disabled":
        return DisabledAIEngine()
    return ExternalAIEngine(settings, transport=transport)
