"""AI service integrating with OpenAI using Native Structured Outputs and retry logic."""

import logging
from functools import lru_cache
from typing import Any

import openai
from openai import AsyncOpenAI
from tenacity import (
    AsyncRetrying,
    RetryCallState,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings
from app.prompts.ticket_triage import build_triage_messages
from app.schemas.ticket import TicketAnalysis

logger = logging.getLogger(__name__)

RETRYABLE_EXCEPTIONS: tuple[type[Exception], ...] = (
    openai.APIConnectionError,
    openai.APITimeoutError,
    openai.RateLimitError,
    openai.InternalServerError,
)


class AIServiceException(Exception):
    """Base domain exception for AI service operations."""

    def __init__(self, message: str, error_code: str = "AI_SERVICE_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.error_code = error_code


class AIServiceUnavailableException(AIServiceException):
    """Raised when upstream LLM service is unreachable, timed out, or unavailable."""

    def __init__(
        self,
        message: str = "The AI triage service is temporarily unavailable. Please retry shortly.",
        error_code: str = "AI_SERVICE_UNAVAILABLE",
    ) -> None:
        super().__init__(message=message, error_code=error_code)


class AIService:
    """Service encapsulating OpenAI interactions with structured output parsing and retries."""

    def __init__(
        self,
        client: AsyncOpenAI | None = None,
        model: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
    ) -> None:
        settings = get_settings()
        self.model = model or settings.openai_model
        self.timeout = timeout or settings.openai_timeout_seconds
        self.max_retries = max_retries if max_retries is not None else settings.openai_max_retries

        if client is not None:
            self.client = client
        else:
            api_key = settings.openai_api_key or "sk-dummy-key-for-initialization"
            self.client = AsyncOpenAI(
                api_key=api_key,
                timeout=self.timeout,
            )

    def _log_retry(self, retry_state: RetryCallState) -> None:
        """Log retry attempts for transient upstream failures."""
        exception = retry_state.outcome.exception() if retry_state.outcome else None
        sleep_time = retry_state.next_action.sleep if retry_state.next_action else 0.0
        logger.warning(
            "Transient failure contacting OpenAI (attempt %d/%d): %s: %s. Retrying in %.2fs...",
            retry_state.attempt_number,
            self.max_retries,
            type(exception).__name__ if exception else "Unknown",
            str(exception),
            sleep_time,
        )

    async def analyze_ticket(self, subject: str, message: str) -> TicketAnalysis:
        """Analyze a ticket and return structured triage data using native structured outputs.

        Args:
            subject: Customer support ticket subject.
            message: Customer support ticket message body.

        Returns:
            TicketAnalysis: Parsed and validated structured triage response.

        Raises:
            AIServiceUnavailableException: When upstream service fails or limits are exceeded.
        """
        messages = build_triage_messages(subject=subject, message=message)

        try:
            async for attempt in AsyncRetrying(
                stop=stop_after_attempt(max(1, self.max_retries)),
                wait=wait_exponential(multiplier=0.5, min=0.5, max=2.0),
                retry=retry_if_exception_type(RETRYABLE_EXCEPTIONS),
                reraise=True,
                before_sleep=self._log_retry,
            ):
                with attempt:
                    response: Any = await self.client.beta.chat.completions.parse(
                        model=self.model,
                        messages=messages,
                        response_format=TicketAnalysis,
                        timeout=self.timeout,
                    )

            choice = response.choices[0]
            if getattr(choice.message, "refusal", None):
                logger.error("OpenAI model refused request: %s", choice.message.refusal)
                raise AIServiceUnavailableException(
                    message=f"Model refused to analyze ticket: {choice.message.refusal}",
                    error_code="AI_SERVICE_UNAVAILABLE",
                )

            parsed: TicketAnalysis | None = getattr(choice.message, "parsed", None)
            if parsed is None:
                logger.error("No parsed structured output returned in response: %s", response)
                raise AIServiceUnavailableException(
                    message="Structured output parsing failed from upstream model response.",
                    error_code="AI_SERVICE_UNAVAILABLE",
                )

            return parsed

        except (openai.APIConnectionError, openai.APITimeoutError) as exc:
            logger.error("OpenAI connection or timeout failure after retries: %s", exc)
            raise AIServiceUnavailableException(
                message="Upstream AI service timed out or was unreachable.",
                error_code="AI_SERVICE_UNAVAILABLE",
            ) from exc
        except openai.RateLimitError as exc:
            logger.error("OpenAI rate limit error after retries: %s", exc)
            raise AIServiceUnavailableException(
                message="AI triage rate limit exceeded. Please retry shortly.",
                error_code="AI_SERVICE_UNAVAILABLE",
            ) from exc
        except openai.InternalServerError as exc:
            logger.error("OpenAI 5xx internal server error: %s", exc)
            raise AIServiceUnavailableException(
                message="Upstream AI service encountered an internal server error.",
                error_code="AI_SERVICE_UNAVAILABLE",
            ) from exc
        except openai.AuthenticationError as exc:
            logger.critical("OpenAI authentication error: %s", exc)
            raise AIServiceUnavailableException(
                message="AI triage service configuration or authentication failure.",
                error_code="AI_SERVICE_UNAVAILABLE",
            ) from exc
        except openai.OpenAIError as exc:
            logger.error("OpenAI API error occurred: %s", exc)
            raise AIServiceUnavailableException(
                message=f"AI service error: {exc}",
                error_code="AI_SERVICE_UNAVAILABLE",
            ) from exc
        except AIServiceUnavailableException:
            raise
        except Exception as exc:
            logger.exception("Unexpected error during ticket analysis: %s", exc)
            raise AIServiceUnavailableException(
                message="Unexpected error occurred during AI analysis.",
                error_code="AI_SERVICE_UNAVAILABLE",
            ) from exc


@lru_cache
def get_ai_service() -> AIService:
    """Provide a singleton instance of the AI Service."""
    return AIService()
