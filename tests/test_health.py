"""Tests for the health check and documentation endpoints."""

import pytest
from httpx import AsyncClient

from app.config import get_settings


@pytest.mark.asyncio
async def test_health_endpoint_success(async_client: AsyncClient) -> None:
    """Verify GET /health returns 200 with ok status and matching version."""
    settings = get_settings()
    response = await async_client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["version"] == settings.app_version


@pytest.mark.asyncio
async def test_health_method_not_allowed(async_client: AsyncClient) -> None:
    """Verify POST /health returns 405 Method Not Allowed formatted as ErrorResponse."""
    response = await async_client.post("/health")

    assert response.status_code == 405
    data = response.json()
    assert data["error_code"] == "METHOD_NOT_ALLOWED"
    assert "Method Not Allowed" in data["detail"]


@pytest.mark.asyncio
async def test_openapi_schema_endpoint(async_client: AsyncClient) -> None:
    """Verify OpenAPI JSON schema is accessible and includes ticket endpoints."""
    response = await async_client.get("/openapi.json")

    assert response.status_code == 200
    schema = response.json()
    assert "/v1/tickets/analyze" in schema["paths"]
    assert "/health" in schema["paths"]


@pytest.mark.asyncio
async def test_application_lifespan() -> None:
    """Verify application lifespan startup and shutdown cycle."""
    from app.main import app, lifespan

    async with lifespan(app):
        pass
