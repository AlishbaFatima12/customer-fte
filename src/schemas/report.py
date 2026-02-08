"""Report Pydantic schemas.

Models for daily reports and metrics.
"""

from datetime import date, datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class SentimentTrend(str, Enum):
    """Sentiment trend direction."""

    IMPROVING = "improving"
    STABLE = "stable"
    DECLINING = "declining"


class ChannelMetrics(BaseModel):
    """Metrics for a single channel."""

    count: int = Field(default=0, description="Message/conversation count")
    avg_sentiment: Optional[float] = Field(None, ge=0.0, le=1.0, description="Average sentiment")
    escalation_count: int = Field(default=0, description="Number of escalations")
    avg_response_time_ms: Optional[int] = Field(None, description="Average response time")


class DailyReport(BaseModel):
    """Daily aggregate report."""

    id: Optional[UUID] = None
    report_date: date = Field(..., description="Report date")
    total_conversations: int = Field(default=0, description="Daily conversation count")
    total_messages: int = Field(default=0, description="Daily message count")
    avg_sentiment_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Average sentiment")
    escalation_count: int = Field(default=0, description="Number of escalations")
    escalation_rate: Optional[float] = Field(None, ge=0.0, le=1.0, description="Escalation rate")
    resolution_rate: Optional[float] = Field(None, ge=0.0, le=1.0, description="Resolution rate")
    avg_response_time_ms: Optional[int] = Field(None, description="Average response latency")
    channel_breakdown: Dict[str, ChannelMetrics] = Field(
        default_factory=dict,
        description="Per-channel metrics"
    )
    top_topics: List[str] = Field(default_factory=list, description="Most discussed topics")
    sentiment_trend: Optional[SentimentTrend] = Field(None, description="Overall trend")
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    class Config:
        from_attributes = True


class MetricRecord(BaseModel):
    """Individual metric record."""

    metric_name: str = Field(..., description="Metric identifier")
    metric_value: float = Field(..., description="Metric value")
    channel: Optional[str] = Field(None, description="Channel filter")
    dimensions: Dict[str, Any] = Field(default_factory=dict, description="Additional dimensions")
    recorded_at: datetime = Field(default_factory=datetime.utcnow)


class ReportGenerateRequest(BaseModel):
    """Request to generate a daily report."""

    report_date: Optional[date] = Field(None, description="Report date (defaults to yesterday)")


class ReportQuery(BaseModel):
    """Query parameters for fetching reports."""

    start_date: Optional[date] = Field(None, description="Start date for range query")
    end_date: Optional[date] = Field(None, description="End date for range query")
    include_channel_breakdown: bool = Field(default=True, description="Include per-channel metrics")


class MetricNames:
    """Standard metric names for consistency."""

    RESPONSE_TIME_MS = "response_time_ms"
    SENTIMENT_SCORE = "sentiment_score"
    ESCALATION_EVENT = "escalation_event"
    TICKET_CREATED = "ticket_created"
    TICKET_RESOLVED = "ticket_resolved"
    KNOWLEDGE_SEARCH_LATENCY_MS = "knowledge_search_latency_ms"
    CHANNEL_MESSAGE_PROCESSED = "channel_message_processed"


class HealthStatus(str, Enum):
    """Service health status."""

    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"


class DependencyStatus(str, Enum):
    """Dependency health status."""

    UP = "up"
    DOWN = "down"


class HealthResponse(BaseModel):
    """Health check response."""

    status: HealthStatus = Field(..., description="Overall service status")
    version: str = Field(default="1.0.0", description="Application version")
    uptime_seconds: int = Field(default=0, description="Service uptime")
    dependencies: Dict[str, DependencyStatus] = Field(
        default_factory=dict,
        description="Dependency health status"
    )
