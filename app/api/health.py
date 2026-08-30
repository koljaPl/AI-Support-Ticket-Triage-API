"""Health check API endpoint."""

from fastapi import APIRouter, status

from app.config import get_settings
from app.schemas.ticket import HealthResponse

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Service Health Check",
    description="Returns current health status and deployed application version.",
)
async def get_health() -> HealthResponse:
    """Check service health and version."""
    settings = get_settings()
    return HealthResponse(status="ok", version=settings.app_version)
