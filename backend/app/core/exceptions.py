"""Application errors and the handlers that turn them into JSON.

Every error response has this shape (the frontend reads ``message``):

    {"message": "Human readable text", "code": "MACHINE_CODE", "details": [...]}
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("trustguard")


class AppError(Exception):
    status_code = 500
    code = "INTERNAL_ERROR"
    default_message = "Something went wrong."

    def __init__(self, message: str | None = None, *, details: list[dict] | None = None):
        self.message = message or self.default_message
        self.details = details
        super().__init__(self.message)


class ValidationAppError(AppError):
    status_code = 422
    code = "VALIDATION_ERROR"
    default_message = "The submitted case is not valid."


class NotFoundError(AppError):
    status_code = 404
    code = "NOT_FOUND"
    default_message = "Resource not found."


class CaseNotFoundError(NotFoundError):
    code = "CASE_NOT_FOUND"


class ReportNotFoundError(NotFoundError):
    code = "REPORT_NOT_FOUND"


class ConflictError(AppError):
    status_code = 409
    code = "CASE_ALREADY_EXISTS"
    default_message = "This case already exists."


class PayloadTooLargeError(AppError):
    status_code = 413
    code = "PAYLOAD_TOO_LARGE"
    default_message = "The upload is too large."


class AIEngineUnavailableError(AppError):
    status_code = 503
    code = "AI_ENGINE_UNAVAILABLE"
    default_message = "The AI engine is unavailable."


class AIEngineTimeoutError(AppError):
    status_code = 504
    code = "AI_ENGINE_TIMEOUT"
    default_message = "The AI engine did not respond in time."


class AIEngineBadResponseError(AppError):
    status_code = 502
    code = "AI_ENGINE_INVALID_RESPONSE"
    default_message = "The AI engine returned an invalid response."


class DatabaseError(AppError):
    status_code = 500
    code = "DATABASE_ERROR"
    default_message = "A database error occurred. The request was not saved."


def _body(message: str, code: str, details: list[dict] | None = None) -> dict:
    body: dict = {"message": message, "code": code}
    if details:
        body["details"] = details
    return body


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content=_body(exc.message, exc.code, exc.details))

    @app.exception_handler(RequestValidationError)
    async def _request_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = [
            {"field": str(err["loc"][-1]) if err.get("loc") else "body", "message": err.get("msg", "Invalid value")}
            for err in exc.errors()
        ]
        summary = "; ".join(f"{d['field']}: {d['message']}" for d in details[:5]) or "Invalid request."
        return JSONResponse(status_code=422, content=_body(f"Request validation failed. {summary}", "VALIDATION_ERROR", details))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(status_code=exc.status_code, content=_body(message, f"HTTP_{exc.status_code}"))

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        # Log the exception type only: messages can contain customer data.
        logger.error("Unhandled error: %s", type(exc).__name__)
        return JSONResponse(status_code=500, content=_body("Internal server error.", "INTERNAL_ERROR"))
