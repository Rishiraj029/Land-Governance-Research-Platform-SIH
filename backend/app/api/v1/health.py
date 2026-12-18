from fastapi import APIRouter, Request

from app.core.config import get_settings
from app.db.postgres import check_postgres_ready
from app.schemas.common import ApiResponse, HealthStatus, Meta, ReadinessStatus

router = APIRouter(tags=["health"])


@router.get("/health")
async def get_health(request: Request) -> ApiResponse[HealthStatus]:
    """Return service liveness status and the current request ID."""
    return ApiResponse(
        data=HealthStatus(),
        meta=Meta(request_id=request.state.request_id),
    )


@router.get("/health/ready")
async def get_health_ready(request: Request) -> ApiResponse[ReadinessStatus]:
    """Verify PostgreSQL connectivity with a short timeout."""
    engine = getattr(request.app.state, "db_engine", None)
    settings = getattr(request.app.state, "settings", None) or get_settings()
    await check_postgres_ready(
        engine,
        timeout_seconds=settings.db_ping_timeout_seconds,
    )
    return ApiResponse(
        data=ReadinessStatus(),
        meta=Meta(request_id=request.state.request_id),
    )
