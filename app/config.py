"""Application configuration using Pydantic Settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application Information
    app_name: str = Field(
        default="AI Support Ticket Triage API",
        description="Name of the API application",
    )
    app_version: str = Field(
        default="1.0.0",
        description="Application semantic version",
    )
    app_env: Literal["development", "staging", "production", "test"] = Field(
        default="development",
        description="Runtime deployment environment",
    )
    log_level: str = Field(
        default="INFO",
        description="Standard logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)",
    )

    # Server Configuration
    host: str = Field(
        default="0.0.0.0",
        description="Host interface to bind server to",
    )
    port: int = Field(
        default=8000,
        description="TCP port to bind server to",
    )

    # OpenAI API Configuration
    openai_api_key: str = Field(
        default="",
        description="API key for OpenAI authentication",
    )
    openai_model: str = Field(
        default="gpt-4o-mini",
        description="OpenAI model name with Native Structured Output support",
    )
    openai_timeout_seconds: float = Field(
        default=10.0,
        gt=0.0,
        description="Timeout in seconds for upstream OpenAI requests",
    )
    openai_max_retries: int = Field(
        default=3,
        ge=0,
        le=10,
        description="Maximum exponential backoff retries for transient upstream errors",
    )


@lru_cache
def get_settings() -> Settings:
    """Provide cached instance of application settings."""
    return Settings()
