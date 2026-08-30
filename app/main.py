"""Main FastAPI application entrypoint."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.health import router as health_router
from app.api.tickets import router as tickets_router
from app.config import get_settings
from app.schemas.ticket import ErrorResponse
from app.services.ai_service import AIServiceUnavailableException

STATUS_422 = getattr(
    status, "HTTP_422_UNPROCESSABLE_CONTENT", 422
)

# Configure logging
logging.basicConfig(
    level=get_settings().log_level.upper(),
    format="%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d - %(message)s",
)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Lifespan context manager for application startup and shutdown."""
    settings = get_settings()
    logger.info(
        "Starting %s v%s in %s mode",
        settings.app_name,
        settings.app_version,
        settings.app_env,
    )
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Production-ready microservice for automated support ticket triage and analysis "
            "powered by OpenAI Native Structured Outputs."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    # Cross-Origin Resource Sharing (CORS) Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Register routers
    app.include_router(health_router)
    app.include_router(tickets_router)

    # Exception Handlers
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        error_msgs = []
        is_schema_mismatch = False

        for err in errors:
            loc = " -> ".join(str(item) for item in err.get("loc", []) if item != "body")
            msg = err.get("msg", "Invalid input")
            err_type = err.get("type", "")
            if err_type in ("missing", "extra_forbidden"):
                is_schema_mismatch = True
            error_msgs.append(f"{loc}: {msg}" if loc else msg)

        detail_text = "; ".join(error_msgs) if error_msgs else "Validation error"

        if is_schema_mismatch:
            status_code = STATUS_422
            error_code = "SCHEMA_VALIDATION_ERROR"
        else:
            status_code = status.HTTP_400_BAD_REQUEST
            error_code = "VALIDATION_ERROR"

        logger.warning("Request validation failed (%d): %s", status_code, detail_text)
        return JSONResponse(
            status_code=status_code,
            content=ErrorResponse(detail=detail_text, error_code=error_code).model_dump(),
        )

    @app.exception_handler(AIServiceUnavailableException)
    async def ai_service_unavailable_handler(
        _request: Request, exc: AIServiceUnavailableException
    ) -> JSONResponse:
        logger.error("AI service unavailable: %s", exc.message)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=ErrorResponse(
                detail=exc.message,
                error_code=exc.error_code,
            ).model_dump(),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        error_code_map = {
            400: "BAD_REQUEST",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            422: "UNPROCESSABLE_ENTITY",
            503: "SERVICE_UNAVAILABLE",
        }
        error_code = error_code_map.get(exc.status_code, f"HTTP_{exc.status_code}")
        detail = str(exc.detail) if exc.detail else "An HTTP error occurred"
        return JSONResponse(
            status_code=exc.status_code,
            content=ErrorResponse(detail=detail, error_code=error_code).model_dump(),
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErrorResponse(
                detail="An unexpected internal server error occurred.",
                error_code="INTERNAL_SERVER_ERROR",
            ).model_dump(),
        )

    return app


app = create_app()
