"""Tickets triage API endpoints."""

from fastapi import APIRouter, Depends, status

from app.schemas.ticket import ErrorResponse, TicketAnalysis, TicketRequest
from app.services.ai_service import AIService, get_ai_service

router = APIRouter(prefix="/v1/tickets", tags=["Tickets"])

STATUS_422 = getattr(
    status, "HTTP_422_UNPROCESSABLE_CONTENT", 422
)


@router.post(
    "/analyze",
    response_model=TicketAnalysis,
    status_code=status.HTTP_200_OK,
    summary="Analyze Support Ticket",
    description=(
        "Analyzes an incoming support ticket using OpenAI native structured outputs. "
        "Returns categorized metadata, assessed priority, human-escalation need, "
        "confidence score, and a context-aware suggested reply."
    ),
    responses={
        status.HTTP_200_OK: {
            "model": TicketAnalysis,
            "description": "Ticket successfully triaged and structured",
        },
        status.HTTP_400_BAD_REQUEST: {
            "model": ErrorResponse,
            "description": "Validation error (e.g. empty string, too long, malformed payload)",
        },
        STATUS_422: {
            "model": ErrorResponse,
            "description": "Schema mismatch (e.g. missing required fields or invalid structure)",
        },
        status.HTTP_503_SERVICE_UNAVAILABLE: {
            "model": ErrorResponse,
            "description": "Upstream AI provider unavailable after retries or timeout",
        },
    },
)
async def analyze_ticket(
    request: TicketRequest,
    ai_service: AIService = Depends(get_ai_service),
) -> TicketAnalysis:
    """Analyze and triage incoming customer support ticket."""
    return await ai_service.analyze_ticket(
        subject=request.subject,
        message=request.message,
    )
