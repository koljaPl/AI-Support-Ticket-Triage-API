"""Tests for the /v1/tickets/analyze endpoint."""

import json
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from httpx import AsyncClient

from app.main import app
from app.schemas.ticket import TicketAnalysis
from app.services.ai_service import AIServiceUnavailableException, get_ai_service


@pytest.mark.asyncio
async def test_analyze_ticket_success(
    async_client: AsyncClient,
    sample_ticket_payload: dict[str, str],
    mock_ai_service: MagicMock,
) -> None:
    """Verify POST /v1/tickets/analyze returns 200 and valid TicketAnalysis schema."""
    app.dependency_overrides[get_ai_service] = lambda: mock_ai_service

    try:
        response = await async_client.post(
            "/v1/tickets/analyze",
            json=sample_ticket_payload,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["category"] == "billing"
        assert data["priority"] == "high"
        assert "duplicate charges" in data["summary"]
        assert data["requires_human"] is True
        assert 0.0 <= data["confidence"] <= 1.0
        assert "suggested_reply" in data
        mock_ai_service.analyze_ticket.assert_awaited_once_with(
            subject=sample_ticket_payload["subject"],
            message=sample_ticket_payload["message"],
        )
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_analyze_ticket_upstream_failure(
    async_client: AsyncClient,
    sample_ticket_payload: dict[str, str],
    mock_ai_service: MagicMock,
) -> None:
    """Verify POST /v1/tickets/analyze returns 503 when AI service is unavailable."""
    mock_ai_service.analyze_ticket.side_effect = AIServiceUnavailableException(
        message="Upstream AI service timed out or was unreachable.",
        error_code="AI_SERVICE_UNAVAILABLE",
    )
    app.dependency_overrides[get_ai_service] = lambda: mock_ai_service

    try:
        response = await async_client.post(
            "/v1/tickets/analyze",
            json=sample_ticket_payload,
        )

        assert response.status_code == 503
        data = response.json()
        assert data["error_code"] == "AI_SERVICE_UNAVAILABLE"
        assert "Upstream AI service timed out" in data["detail"]
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_analyze_ticket_unexpected_failure(
    async_client: AsyncClient,
    sample_ticket_payload: dict[str, str],
    mock_ai_service: MagicMock,
) -> None:
    """Verify POST /v1/tickets/analyze returns 500 when an unhandled exception occurs."""
    mock_ai_service.analyze_ticket.side_effect = RuntimeError("Unexpected internal crash")
    app.dependency_overrides[get_ai_service] = lambda: mock_ai_service

    try:
        response = await async_client.post(
            "/v1/tickets/analyze",
            json=sample_ticket_payload,
        )

        assert response.status_code == 500
        data = response.json()
        assert data["error_code"] == "INTERNAL_SERVER_ERROR"
        assert "unexpected internal server error" in data["detail"]
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
@pytest.mark.parametrize("example_file", ["billing.json", "technical.json", "urgent.json"])
async def test_analyze_examples_payloads(
    async_client: AsyncClient,
    mock_ai_service: MagicMock,
    example_file: str,
) -> None:
    """Verify all example JSON files pass API validation and succeed."""
    example_path = Path("examples") / example_file
    with example_path.open("r", encoding="utf-8") as f:
        payload = json.load(f)

    app.dependency_overrides[get_ai_service] = lambda: mock_ai_service

    try:
        response = await async_client.post(
            "/v1/tickets/analyze",
            json=payload,
        )
        assert response.status_code == 200
        TicketAnalysis(**response.json())
    finally:
        app.dependency_overrides.clear()
