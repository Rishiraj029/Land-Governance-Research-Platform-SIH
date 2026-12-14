from fastapi import APIRouter, Request

from app.schemas.common import ApiResponse, HealthStatus, Meta

router = APIRouter(tags=["health"])


@router.get("/health")
async def get_health(request: Request) -> ApiResponse[HealthStatus]:
    """Return service liveness status and the current request ID."""
    return ApiResponse(
        data=HealthStatus(),
        meta=Meta(request_id=request.state.request_id),
    )
