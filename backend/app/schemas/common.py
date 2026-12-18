from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class Meta(BaseModel):
    """Metadata attached to every API response."""

    request_id: str


class ApiResponse(BaseModel, Generic[T]):
    """Standard success response envelope."""

    data: T
    meta: Meta


class ErrorDetail(BaseModel):
    """Structured error payload exposed to API clients."""

    code: str
    message: str
    details: Any = None


class ErrorResponse(BaseModel):
    """Standard error response envelope."""

    error: ErrorDetail
    meta: Meta


class HealthStatus(BaseModel):
    """Health check payload."""

    status: Literal["ok"] = "ok"


class ReadinessStatus(BaseModel):
    """Readiness check payload."""

    status: Literal["ready"] = "ready"
    database: Literal["ok"] = "ok"
