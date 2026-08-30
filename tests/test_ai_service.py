"""Tests for the AIService layer, structured output extraction, and tenacity retries."""

from unittest.mock import AsyncMock, MagicMock

import openai
import pytest

from app.schemas.ticket import TicketAnalysis
from app.services.ai_service import AIService, AIServiceUnavailableException


@pytest.mark.asyncio
async def test_ai_service_parse_success(
    mock_openai_client: MagicMock,
    mock_ticket_analysis: TicketAnalysis,
) -> None:
    """Verify AIService successfully parses structured response via beta.chat.completions.parse."""
    service = AIService(
        client=mock_openai_client,
        model="gpt-4o-mini",
        timeout=5.0,
        max_retries=2,
    )

    result = await service.analyze_ticket(
        subject="Payment issue",
        message="Unable to process payment for invoice INV-1002.",
    )

    assert result == mock_ticket_analysis
    mock_openai_client.beta.chat.completions.parse.assert_awaited_once()
    call_kwargs = mock_openai_client.beta.chat.completions.parse.await_args.kwargs
    assert call_kwargs["model"] == "gpt-4o-mini"
    assert call_kwargs["response_format"] == TicketAnalysis
    assert call_kwargs["timeout"] == 5.0


@pytest.mark.asyncio
async def test_ai_service_model_refusal(mock_openai_client: MagicMock) -> None:
    """Verify AIService raises AIServiceUnavailableException when model refuses request."""
    refusal_choice = MagicMock()
    refusal_choice.message.refusal = "Safety policy forbids analyzing this text."
    refusal_choice.message.parsed = None
    mock_openai_client.beta.chat.completions.parse.return_value.choices = [refusal_choice]

    service = AIService(client=mock_openai_client, max_retries=1)

    with pytest.raises(AIServiceUnavailableException) as exc_info:
        await service.analyze_ticket(subject="Test Subject", message="Test Message Body")

    assert "refused" in exc_info.value.message.lower()
    assert exc_info.value.error_code == "AI_SERVICE_UNAVAILABLE"


@pytest.mark.asyncio
async def test_ai_service_parsed_none(mock_openai_client: MagicMock) -> None:
    """Verify AIService raises AIServiceUnavailableException when parsed output is None."""
    empty_choice = MagicMock()
    empty_choice.message.refusal = None
    empty_choice.message.parsed = None
    mock_openai_client.beta.chat.completions.parse.return_value.choices = [empty_choice]

    service = AIService(client=mock_openai_client, max_retries=1)

    with pytest.raises(AIServiceUnavailableException) as exc_info:
        await service.analyze_ticket(subject="Test Subject", message="Test Message Body")

    assert "parsing failed" in exc_info.value.message.lower()


@pytest.mark.asyncio
async def test_ai_service_retry_transient_and_recover(
    mock_openai_client: MagicMock,
    mock_openai_response: MagicMock,
    mock_ticket_analysis: TicketAnalysis,
) -> None:
    """Verify AIService retries after transient failure and recovers on subsequent attempt."""
    dummy_request = MagicMock()
    transient_error = openai.APITimeoutError(request=dummy_request)

    # Fail once, then succeed on attempt 2
    mock_openai_client.beta.chat.completions.parse = AsyncMock(
        side_effect=[transient_error, mock_openai_response]
    )

    service = AIService(client=mock_openai_client, max_retries=3)

    result = await service.analyze_ticket(
        subject="Temporary issue",
        message="This is a test message to trigger retry recovery.",
    )

    assert result == mock_ticket_analysis
    assert mock_openai_client.beta.chat.completions.parse.await_count == 2


@pytest.mark.asyncio
async def test_ai_service_retry_exhausted_timeout(mock_openai_client: MagicMock) -> None:
    """Verify AIService exhausts retries on continuous APITimeoutError."""
    dummy_request = MagicMock()
    mock_openai_client.beta.chat.completions.parse.side_effect = openai.APITimeoutError(
        request=dummy_request
    )

    service = AIService(client=mock_openai_client, max_retries=3)

    with pytest.raises(AIServiceUnavailableException) as exc_info:
        await service.analyze_ticket(subject="Timeout test", message="Testing timeout retries.")

    assert "timed out" in exc_info.value.message.lower()
    assert mock_openai_client.beta.chat.completions.parse.await_count == 3


@pytest.mark.asyncio
async def test_ai_service_retry_exhausted_rate_limit(mock_openai_client: MagicMock) -> None:
    """Verify AIService retries on RateLimitError before raising AIServiceUnavailableException."""
    dummy_response = MagicMock(status_code=429)
    mock_openai_client.beta.chat.completions.parse.side_effect = openai.RateLimitError(
        message="Rate limit exceeded",
        response=dummy_response,
        body=None,
    )

    service = AIService(client=mock_openai_client, max_retries=2)

    with pytest.raises(AIServiceUnavailableException) as exc_info:
        await service.analyze_ticket(subject="Rate limit test", message="Testing rate limit.")

    assert "rate limit" in exc_info.value.message.lower()
    assert mock_openai_client.beta.chat.completions.parse.await_count == 2


@pytest.mark.asyncio
async def test_ai_service_retry_exhausted_500_error(mock_openai_client: MagicMock) -> None:
    """Verify AIService retries on InternalServerError before raising exception."""
    dummy_response = MagicMock(status_code=500)
    mock_openai_client.beta.chat.completions.parse.side_effect = openai.InternalServerError(
        message="Internal server error",
        response=dummy_response,
        body=None,
    )

    service = AIService(client=mock_openai_client, max_retries=2)

    with pytest.raises(AIServiceUnavailableException) as exc_info:
        await service.analyze_ticket(subject="500 test", message="Testing internal server error.")

    assert "internal server error" in exc_info.value.message.lower()
    assert mock_openai_client.beta.chat.completions.parse.await_count == 2


@pytest.mark.asyncio
async def test_ai_service_retry_exhausted_connection_error(
    mock_openai_client: MagicMock,
) -> None:
    """Verify AIService retries on APIConnectionError before raising exception."""
    dummy_request = MagicMock()
    mock_openai_client.beta.chat.completions.parse.side_effect = openai.APIConnectionError(
        request=dummy_request
    )

    service = AIService(client=mock_openai_client, max_retries=2)

    with pytest.raises(AIServiceUnavailableException) as exc_info:
        await service.analyze_ticket(
            subject="Connection test", message="Testing connection retries."
        )

    assert "unreachable" in exc_info.value.message.lower()
    assert mock_openai_client.beta.chat.completions.parse.await_count == 2


@pytest.mark.asyncio
async def test_ai_service_non_retryable_authentication_error(
    mock_openai_client: MagicMock,
) -> None:
    """Verify AIService fails immediately on AuthenticationError without retrying."""
    dummy_response = MagicMock(status_code=401)
    mock_openai_client.beta.chat.completions.parse.side_effect = openai.AuthenticationError(
        message="Incorrect API key provided",
        response=dummy_response,
        body=None,
    )

    service = AIService(client=mock_openai_client, max_retries=3)

    with pytest.raises(AIServiceUnavailableException) as exc_info:
        await service.analyze_ticket(subject="Auth test", message="Testing auth failure.")

    assert "authentication failure" in exc_info.value.message.lower()
    # Non-retryable: exactly 1 attempt
    assert mock_openai_client.beta.chat.completions.parse.await_count == 1


@pytest.mark.asyncio
async def test_ai_service_generic_openai_error(mock_openai_client: MagicMock) -> None:
    """Verify AIService handles generic OpenAIError gracefully."""
    mock_openai_client.beta.chat.completions.parse.side_effect = openai.OpenAIError(
        "Generic OpenAI error occurred"
    )

    service = AIService(client=mock_openai_client, max_retries=1)

    with pytest.raises(AIServiceUnavailableException) as exc_info:
        await service.analyze_ticket(subject="Test Subject", message="Test Message Body")

    assert "ai service error" in exc_info.value.message.lower()


@pytest.mark.asyncio
async def test_ai_service_unexpected_exception(mock_openai_client: MagicMock) -> None:
    """Verify AIService catches unexpected exceptions and wraps in domain exception."""
    mock_openai_client.beta.chat.completions.parse.side_effect = RuntimeError(
        "Unexpected crash inside OpenAI client"
    )

    service = AIService(client=mock_openai_client, max_retries=1)

    with pytest.raises(AIServiceUnavailableException) as exc_info:
        await service.analyze_ticket(subject="Test Subject", message="Test Message Body")

    assert "unexpected error" in exc_info.value.message.lower()
