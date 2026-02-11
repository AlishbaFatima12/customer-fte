"""FastAPI application factory.

Main application with CORS, startup/shutdown events, and error handlers.
"""

import logging
import os
import time
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from src.config import settings

# Set OpenAI API key in environment for agents SDK
if settings.openai_api_key and not os.environ.get("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = settings.openai_api_key
from src.database import connection as db
from src.kafka import producer as kafka

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.app_debug else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# Track startup time for uptime calculation
_startup_time: float = 0


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan events."""
    global _startup_time

    # Startup
    logger.info(f"Starting {settings.app_name}...")
    _startup_time = time.time()

    # Initialize database connection pool
    await db.startup()
    logger.info("Database connection pool initialized")

    # Initialize Kafka producer (optional for local dev)
    try:
        await kafka.startup()
        logger.info("Kafka producer initialized")
    except Exception as e:
        logger.warning(f"Kafka not available, running without message queue: {e}")

    yield

    # Shutdown
    logger.info("Shutting down...")
    try:
        await kafka.shutdown()
    except Exception:
        pass
    await db.shutdown()
    logger.info("Shutdown complete")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.app_name,
        description="24/7 AI Customer Success agent handling Gmail, WhatsApp, and Web Form channels",
        version="1.0.0",
        docs_url="/docs" if settings.app_debug else None,
        redoc_url="/redoc" if settings.app_debug else None,
        lifespan=lifespan,
    )

    # CORS middleware - allow all origins for local file:// testing
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,  # Must be False when using wildcard origin
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Request logging middleware
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        start_time = time.time()
        response = await call_next(request)
        process_time = (time.time() - start_time) * 1000
        logger.debug(
            f"{request.method} {request.url.path} - {response.status_code} - {process_time:.2f}ms"
        )
        return response

    # Error handlers
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        # Convert errors to JSON-serializable format
        errors = []
        for err in exc.errors():
            error_dict = {
                "type": err.get("type", "validation_error"),
                "loc": list(err.get("loc", [])),
                "msg": str(err.get("msg", "Validation error")),
            }
            # Include input only if it's simple
            if "input" in err and isinstance(err["input"], (str, int, float, bool, type(None))):
                error_dict["input"] = err["input"]
            errors.append(error_dict)

        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "detail": errors,
                "body": None,
            },
        )

    @app.exception_handler(Exception)
    async def general_exception_handler(request: Request, exc: Exception):
        logger.exception(f"Unhandled exception: {exc}")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "An unexpected error occurred",
                "type": type(exc).__name__,
            },
        )

    # Include routers
    from src.api.routes import health_router, support_router, webhooks_router, reports_router, admin_router

    app.include_router(health_router, tags=["Health"])
    app.include_router(support_router, prefix="/api/support", tags=["Support"])
    app.include_router(webhooks_router, prefix="/webhooks", tags=["Webhooks"])
    app.include_router(reports_router, prefix="/api/reports", tags=["Reports"])
    app.include_router(admin_router, prefix="/api/admin", tags=["Admin"])

    return app


def get_uptime_seconds() -> int:
    """Get application uptime in seconds."""
    if _startup_time == 0:
        return 0
    return int(time.time() - _startup_time)


# Create the application instance
app = create_app()
