"""Pydantic schemas for ticket requests, analyses, and error responses."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class TicketRequest(BaseModel):
    """Input payload representing an incoming customer support ticket."""

    model_config = ConfigDict(
        str_strip_whitespace=True,
        json_schema_extra={
            "example": {
                "subject": "Unable to access billing invoices for Q3",
                "message": (
                    "Hello support, I am trying to download our Q3 invoices from the dashboard "
                    "but getting a 403 Forbidden error. We need these for accounting by Friday."
                ),
            }
        },
    )

    subject: str = Field(
        ...,
        min_length=3,
        max_length=200,
        description="The subject line or title of the customer support ticket",
    )
    message: str = Field(
        ...,
        min_length=10,
        max_length=5000,
        description="The full content of the customer's support request message",
    )

    @field_validator("subject")
    @classmethod
    def validate_subject_content(cls, v: str) -> str:
        """Ensure subject is not blank or solely whitespace."""
        stripped = v.strip()
        if len(stripped) < 3:
            raise ValueError("Subject must contain at least 3 non-whitespace characters")
        return stripped

    @field_validator("message")
    @classmethod
    def validate_message_content(cls, v: str) -> str:
        """Ensure message is not blank or solely whitespace."""
        stripped = v.strip()
        if len(stripped) < 10:
            raise ValueError("Message must contain at least 10 non-whitespace characters")
        return stripped


class TicketAnalysis(BaseModel):
    """Structured AI triage analysis returned for a support ticket."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "category": "billing",
                "priority": "medium",
                "summary": (
                    "Customer is receiving a 403 Forbidden error when attempting to download "
                    "Q3 invoices needed by Friday."
                ),
                "requires_human": True,
                "confidence": 0.95,
                "suggested_reply": (
                    "Hi there,\n\n"
                    "Thank you for reaching out. We apologize for the trouble with downloading "
                    "your Q3 invoices. I am escalating this to our billing systems team right away "
                    "to verify your account permissions and generate those invoices for you.\n\n"
                    "Best regards,\nSupport Team"
                ),
            }
        }
    )

    category: Literal["billing", "technical", "account", "sales", "other"] = Field(
        ...,
        description="Classification category of the support ticket",
    )
    priority: Literal["low", "medium", "high", "urgent"] = Field(
        ...,
        description="Assessed urgency level for ticket resolution",
    )
    summary: str = Field(
        ...,
        description="Concise 1-2 sentence summary of the core issue",
    )
    requires_human: bool = Field(
        ...,
        description="Whether this issue requires manual human intervention or escalation",
    )
    confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Model confidence score between 0.0 and 1.0 for the classification",
    )
    suggested_reply: str = Field(
        ...,
        description="Context-aware, empathetic, and professional first response template",
    )


class ErrorResponse(BaseModel):
    """Standardized error response payload across the API."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "detail": "The AI triage service is temporarily unavailable. Please retry shortly.",
                "error_code": "AI_SERVICE_UNAVAILABLE",
            }
        }
    )

    detail: str = Field(
        ...,
        description="Human-readable explanation of the error",
    )
    error_code: str = Field(
        ...,
        description="Machine-readable error identifier code",
    )


class HealthResponse(BaseModel):
    """Health check response schema."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "ok",
                "version": "1.0.0",
            }
        }
    )

    status: str = Field(
        default="ok",
        description="Operational status of the service",
    )
    version: str = Field(
        ...,
        description="Deployed service version",
    )
