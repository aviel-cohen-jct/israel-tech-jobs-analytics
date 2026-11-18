"""One error format for every failure (SRS section 6):

    {"error": {"status": 404, "message": "job not found", "details": null}}

A client checks one shape, whether the problem is a bad parameter, a missing job or a database
that is down.
"""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import DBAPIError
from starlette.exceptions import HTTPException

log = logging.getLogger(__name__)


class ErrorBody(BaseModel):
    status: int
    message: str
    details: Any = None


class ErrorResponse(BaseModel):
    """Shown in Swagger as the shape of every error."""

    error: ErrorBody


class ApiError(Exception):
    """Raised by our own code: "job not found", "unknown city"... Becomes the error format."""

    def __init__(self, status: int, message: str, details: Any = None):
        super().__init__(message)
        self.status = status
        self.message = message
        self.details = details


def error_response(status: int, message: str, details: Any = None) -> JSONResponse:
    body = ErrorResponse(error=ErrorBody(status=status, message=message, details=details))
    return JSONResponse(status_code=status, content=body.model_dump())


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error(request: Request, exc: ApiError) -> JSONResponse:
        return error_response(exc.status, exc.message, exc.details)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        # Also covers routing errors, e.g. 404 for an unknown URL.
        return error_response(exc.status_code, str(exc.detail))

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # A bad parameter (e.g. limit=-5): say which one and why.
        details = [
            {"parameter": ".".join(str(p) for p in e["loc"][1:]), "problem": e["msg"]}
            for e in exc.errors()
        ]
        return error_response(422, "invalid request parameters", details)

    @app.exception_handler(DBAPIError)
    async def database_error(request: Request, exc: DBAPIError) -> JSONResponse:
        # Connection lost, server down... The client gets a clear 503, the log gets the cause.
        log.error("database error on %s: %s", request.url.path, exc)
        return error_response(503, "database unavailable")
