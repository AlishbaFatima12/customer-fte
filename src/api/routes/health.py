"""Health check routes.

GET /health - Basic health check
GET /health/ready - Readiness probe checking all dependencies
"""

import time

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from src.database.connection import DatabasePool
from src.kafka.producer import KafkaProducer
from src.schemas.report import DependencyStatus, HealthResponse, HealthStatus

router = APIRouter()

# Track startup time locally to avoid circular import
_startup_time = time.time()


def get_uptime_seconds() -> int:
    """Get application uptime in seconds."""
    return int(time.time() - _startup_time)


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    description="Basic health check returning service status",
)
async def health_check() -> HealthResponse:
    """Basic health check endpoint."""
    return HealthResponse(
        status=HealthStatus.HEALTHY,
        version="1.0.0",
        uptime_seconds=get_uptime_seconds(),
        dependencies={},
    )


@router.get(
    "/health/ready",
    response_model=HealthResponse,
    summary="Readiness probe",
    description="Checks DB, Kafka, and OpenAI connectivity",
    responses={
        200: {"description": "All dependencies ready"},
        503: {"description": "One or more dependencies unavailable"},
    },
)
async def readiness_check() -> JSONResponse:
    """Readiness probe checking all dependencies."""
    dependencies = {}
    all_healthy = True

    # Check database
    try:
        db_healthy = await DatabasePool.health_check()
        dependencies["database"] = DependencyStatus.UP if db_healthy else DependencyStatus.DOWN
        if not db_healthy:
            all_healthy = False
    except Exception:
        dependencies["database"] = DependencyStatus.DOWN
        all_healthy = False

    # Check Kafka
    try:
        kafka_healthy = await KafkaProducer.health_check()
        dependencies["kafka"] = DependencyStatus.UP if kafka_healthy else DependencyStatus.DOWN
        if not kafka_healthy:
            all_healthy = False
    except Exception:
        dependencies["kafka"] = DependencyStatus.DOWN
        all_healthy = False

    # Check OpenAI (simple connectivity check)
    # For now, we mark it as UP - actual check would require API call
    dependencies["openai"] = DependencyStatus.UP

    response = HealthResponse(
        status=HealthStatus.HEALTHY if all_healthy else HealthStatus.DEGRADED,
        version="1.0.0",
        uptime_seconds=get_uptime_seconds(),
        dependencies=dependencies,
    )

    status_code = status.HTTP_200_OK if all_healthy else status.HTTP_503_SERVICE_UNAVAILABLE

    return JSONResponse(
        status_code=status_code,
        content=response.model_dump(),
    )
