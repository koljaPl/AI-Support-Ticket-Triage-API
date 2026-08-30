"""Shared pytest fixtures and test utilities."""

from collections.abc import AsyncIterator
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.schemas.ticket import TicketAnalysis, TicketRequest
from app.services.ai_service import AIService


@pytest.fixture
def sample_ticket_payload() -> dict[str, str]:
    """Provide a standard valid ticket payload."""
    return {
        "subject": "Payment failed for monthly subscription",
        "message": (
            "Hi team, our company credit card was charged twice for the team plan today. "
            "Could you please review transaction TX-9821 and refund the duplicate payment?"
        ),
    }


@pytest.fixture
def sample_ticket_request(sample_ticket_payload: dict[str, str]) -> TicketRequest:
    """Provide a validated TicketRequest model instance."""
    return TicketRequest(**sample_ticket_payload)


@pytest.fixture
def mock_ticket_analysis() -> TicketAnalysis:
    """Provide a sample TicketAnalysis result matching domain expectations."""
    return TicketAnalysis(
        category="billing",
        priority="high",
        summary="Customer reports duplicate charges for team plan under transaction TX-9821.",
        requires_human=True,
        confidence=0.96,
        suggested_reply=(
            "Hello,\n\n"
            "Thank you for contacting us. We have received your report regarding the duplicate "
            "charge for transaction TX-9821. Our finance team is reviewing this right away to "
            "issue a refund for the duplicate transaction.\n\n"
            "Best regards,\nSupport Team"
        ),
    )


@pytest.fixture
def mock_parsed_choice(mock_ticket_analysis: TicketAnalysis) -> MagicMock:
    """Provide a mock OpenAI response choice object with parsed structured output."""
    message = MagicMock()
    message.parsed = mock_ticket_analysis
    message.refusal = None

    choice = MagicMock()
    choice.message = message
    return choice


@pytest.fixture
def mock_openai_response(mock_parsed_choice: MagicMock) -> MagicMock:
    """Provide a mock response object as returned by client.beta.chat.completions.parse."""
    response = MagicMock()
    response.choices = [mock_parsed_choice]
    return response


@pytest.fixture
def mock_openai_client(mock_openai_response: MagicMock) -> MagicMock:
    """Provide an AsyncMock OpenAI client returning mock_openai_response."""
    client = MagicMock()
    client.beta = MagicMock()
    client.beta.chat = MagicMock()
    client.beta.chat.completions = MagicMock()
    client.beta.chat.completions.parse = AsyncMock(return_value=mock_openai_response)
    return client


@pytest.fixture
def mock_ai_service(mock_ticket_analysis: TicketAnalysis) -> MagicMock:
    """Provide a mocked AIService instance."""
    service = MagicMock(spec=AIService)
    service.analyze_ticket = AsyncMock(return_value=mock_ticket_analysis)
    return service


@pytest.fixture
async def async_client() -> AsyncIterator[AsyncClient]:
    """Provide an asynchronous HTTP client wired to the FastAPI application."""
    async with AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://testserver",
    ) as client:
        yield client
