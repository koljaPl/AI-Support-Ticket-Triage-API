"""API routing package."""

from app.api.health import router as health_router
from app.api.tickets import router as tickets_router

__all__ = ["health_router", "tickets_router"]
