import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from http import HTTPStatus
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi_mcp import FastApiMCP
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError
from app.db.postgres import close_postgres, init_postgres
from app.schemas.common import ApiResponse, ErrorDetail, ErrorResponse, Meta

logger = logging.getLogger(__name__)




def _get_or_create_request_id(request: Request) -> str:
    request_id = getattr(request.state, "request_id", None)
    if not request_id:
        request_id = str(uuid4())
        request.state.request_id = request_id
    return request_id


def _error_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    message: str,
    details: Any = None,
) -> JSONResponse:
    request_id = _get_or_create_request_id(request)
    payload = ErrorResponse(
        error=ErrorDetail(code=code, message=message, details=details),
        meta=Meta(request_id=request_id),
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(),
        headers={"X-Request-ID": request_id},
    )


def _register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return _error_response(
            request,
            status_code=exc.status_code,
            code=exc.code,
            message=exc.message,
            details=exc.details,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "loc": [str(part) for part in err.get("loc", ())],
                "message": err.get("msg", "Invalid value."),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return _error_response(
            request,
            status_code=422,
            code="VALIDATION_ERROR",
            message="Request validation failed.",
            details=details,
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        try:
            code = HTTPStatus(exc.status_code).name
        except ValueError:
            code = "HTTP_ERROR"
        if exc.status_code >= 500:
            message = "An unexpected error occurred."
        elif isinstance(exc.detail, str):
            message = exc.detail
        else:
            message = "Request failed."
        return _error_response(
            request,
            status_code=exc.status_code,
            code=code,
            message=message,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = _get_or_create_request_id(request)
        logger.exception("Unhandled error for request_id=%s", request_id)
        return _error_response(
            request,
            status_code=500,
            code="INTERNAL_ERROR",
            message="An unexpected error occurred.",
        )


def _mount_mcp(app: FastAPI) -> None:
    mcp = FastApiMCP(
        app,
        name="BackendMCPServer",
        description="MCP server exposing the FastAPI endpoints and database operations.",
    )
    # FastAPI-MCP 0.4.0 passes description as the MCP SDK's positional version argument.
    mcp.server.version = app.version
    mcp.server.instructions = mcp.description
    mcp.mount_http()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application."""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        init_postgres(app, resolved_settings)
        try:
            yield
        finally:
            await close_postgres(app)

    app = FastAPI(
        title=resolved_settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings
    app.state.db_engine = None
    app.state.db_session_factory = None

    @app.middleware("http")
    async def attach_request_id(request: Request, call_next) -> Response:
        request_id = _get_or_create_request_id(request)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.get("/", tags=["root"])
    async def root(request: Request) -> ApiResponse[dict[str, str]]:
        return ApiResponse(
            data={"message": "Welcome to the home page"},
            meta=Meta(request_id=request.state.request_id),
        )

    _register_exception_handlers(app)
    app.include_router(api_router)

    if resolved_settings.mcp_enabled:
        _mount_mcp(app)

    return app


app = create_app()
