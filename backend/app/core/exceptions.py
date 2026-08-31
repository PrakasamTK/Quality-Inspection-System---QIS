"""Domain exceptions and the handlers that turn them into clean JSON."""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger

log = get_logger(__name__)


class QISError(Exception):
    """Base class for all QIS domain errors."""

    status_code = status.HTTP_400_BAD_REQUEST
    code = "qis_error"

    def __init__(self, message: str, detail: dict | None = None):
        super().__init__(message)
        self.message = message
        self.detail = detail or {}


class NotFoundError(QISError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ValidationError(QISError):
    status_code = status.HTTP_422_UNPROCESSABLE_ENTITY
    code = "validation_error"


class ModelNotLoadedError(QISError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "model_not_loaded"


class ArtifactMissingError(QISError):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    code = "artifact_missing"


def _payload(code: str, message: str, detail: dict | None = None) -> dict:
    return {"error": {"code": code, "message": message, "detail": detail or {}}}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(QISError)
    async def _qis(_: Request, exc: QISError):
        return JSONResponse(
            status_code=exc.status_code,
            content=_payload(exc.code, exc.message, exc.detail),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_payload(
                "request_validation_error",
                "One or more fields failed validation.",
                {"errors": jsonable_encoder(exc.errors())},
            ),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        log.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_payload("internal_error", "An unexpected error occurred."),
        )
