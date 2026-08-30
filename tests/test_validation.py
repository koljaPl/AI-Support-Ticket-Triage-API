"""Comprehensive validation tests for requests and domain schemas."""

import pytest
from httpx import AsyncClient
from pydantic import ValidationError

from app.schemas.ticket import TicketAnalysis, TicketRequest


@pytest.mark.asyncio
async def test_validation_empty_subject(async_client: AsyncClient) -> None:
    """Verify empty subject returns HTTP 400 Bad Request with VALIDATION_ERROR."""
    response = await async_client.post(
        "/v1/tickets/analyze",
        json={"subject": "", "message": "This is a valid long message for ticket analysis."},
    )
    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "VALIDATION_ERROR"
    assert "subject" in data["detail"].lower()


@pytest.mark.asyncio
async def test_validation_whitespace_subject(async_client: AsyncClient) -> None:
    """Verify whitespace-only subject returns HTTP 400 Bad Request."""
    response = await async_client.post(
        "/v1/tickets/analyze",
        json={"subject": "    ", "message": "This is a valid long message for ticket analysis."},
    )
    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_validation_subject_too_short(async_client: AsyncClient) -> None:
    """Verify subject with < 3 characters returns HTTP 400 Bad Request."""
    response = await async_client.post(
        "/v1/tickets/analyze",
        json={"subject": "ab", "message": "This is a valid long message for ticket analysis."},
    )
    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_validation_subject_too_long(async_client: AsyncClient) -> None:
    """Verify subject exceeding 200 characters returns HTTP 400 Bad Request."""
    response = await async_client.post(
        "/v1/tickets/analyze",
        json={
            "subject": "A" * 201,
            "message": "This is a valid long message for ticket analysis.",
        },
    )
    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_validation_empty_message(async_client: AsyncClient) -> None:
    """Verify empty message returns HTTP 400 Bad Request."""
    response = await async_client.post(
        "/v1/tickets/analyze",
        json={"subject": "Valid Subject", "message": ""},
    )
    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "VALIDATION_ERROR"
    assert "message" in data["detail"].lower()


@pytest.mark.asyncio
async def test_validation_whitespace_message(async_client: AsyncClient) -> None:
    """Verify whitespace-only message returns HTTP 400 Bad Request."""
    response = await async_client.post(
        "/v1/tickets/analyze",
        json={"subject": "Valid Subject", "message": "          "},
    )
    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_validation_message_too_short(async_client: AsyncClient) -> None:
    """Verify message shorter than 10 characters returns HTTP 400 Bad Request."""
    response = await async_client.post(
        "/v1/tickets/analyze",
        json={"subject": "Valid Subject", "message": "Short"},
    )
    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_validation_message_too_long(async_client: AsyncClient) -> None:
    """Verify message exceeding 5000 characters returns HTTP 400 Bad Request."""
    response = await async_client.post(
        "/v1/tickets/analyze",
        json={"subject": "Valid Subject", "message": "A" * 5001},
    )
    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "VALIDATION_ERROR"


@pytest.mark.asyncio
async def test_validation_missing_subject(async_client: AsyncClient) -> None:
    """Verify payload missing required subject returns HTTP 422 Unprocessable Content."""
    response = await async_client.post(
        "/v1/tickets/analyze",
        json={"message": "This message is valid but subject is omitted completely."},
    )
    assert response.status_code == 422
    data = response.json()
    assert data["error_code"] == "SCHEMA_VALIDATION_ERROR"
    assert "subject" in data["detail"].lower()


@pytest.mark.asyncio
async def test_validation_missing_message(async_client: AsyncClient) -> None:
    """Verify payload missing required message returns HTTP 422 Unprocessable Content."""
    response = await async_client.post(
        "/v1/tickets/analyze",
        json={"subject": "Valid Subject Only"},
    )
    assert response.status_code == 422
    data = response.json()
    assert data["error_code"] == "SCHEMA_VALIDATION_ERROR"
    assert "message" in data["detail"].lower()


@pytest.mark.asyncio
async def test_validation_malformed_json_payload(async_client: AsyncClient) -> None:
    """Verify completely malformed JSON returns HTTP 400 Bad Request."""
    response = await async_client.post(
        "/v1/tickets/analyze",
        content=b'{"subject": "Incomplete json string...',
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400
    data = response.json()
    assert data["error_code"] == "VALIDATION_ERROR"


def test_schema_ticket_request_direct() -> None:
    """Verify TicketRequest Pydantic constraints directly."""
    req = TicketRequest(
        subject="  Valid Subject  ",
        message="  This is a valid ticket message body.  ",
    )
    assert req.subject == "Valid Subject"
    assert req.message == "This is a valid ticket message body."

    with pytest.raises(ValidationError):
        TicketRequest(subject="hi", message="Valid message body")

    with pytest.raises(ValidationError):
        TicketRequest(subject="Valid", message="short")


def test_schema_ticket_analysis_direct() -> None:
    """Verify TicketAnalysis Pydantic constraints directly."""
    analysis = TicketAnalysis(
        category="technical",
        priority="urgent",
        summary="Server cluster is down.",
        requires_human=True,
        confidence=0.99,
        suggested_reply="We are investigating the outage immediately.",
    )
    assert analysis.category == "technical"
    assert analysis.priority == "urgent"
    assert analysis.confidence == 0.99

    # Confidence out of bounds (> 1.0)
    with pytest.raises(ValidationError):
        TicketAnalysis(
            category="technical",
            priority="urgent",
            summary="Server cluster is down.",
            requires_human=True,
            confidence=1.5,
            suggested_reply="...",
        )

    # Confidence out of bounds (< 0.0)
    with pytest.raises(ValidationError):
        TicketAnalysis(
            category="technical",
            priority="urgent",
            summary="Server cluster is down.",
            requires_human=True,
            confidence=-0.1,
            suggested_reply="...",
        )

    # Invalid category
    with pytest.raises(ValidationError):
        TicketAnalysis(
            category="invalid_category",  # type: ignore[arg-type]
            priority="urgent",
            summary="...",
            requires_human=True,
            confidence=0.9,
            suggested_reply="...",
        )

    # Invalid priority
    with pytest.raises(ValidationError):
        TicketAnalysis(
            category="technical",
            priority="critical",  # type: ignore[arg-type]
            summary="...",
            requires_human=True,
            confidence=0.9,
            suggested_reply="...",
        )


def test_field_validators_direct() -> None:
    """Verify validate_subject_content and validate_message_content class methods directly."""
    assert TicketRequest.validate_subject_content("Valid") == "Valid"
    assert TicketRequest.validate_message_content("Valid message here") == "Valid message here"

    with pytest.raises(ValueError, match="at least 3 non-whitespace"):
        TicketRequest.validate_subject_content("  a  ")

    with pytest.raises(ValueError, match="at least 10 non-whitespace"):
        TicketRequest.validate_message_content("  short  ")
