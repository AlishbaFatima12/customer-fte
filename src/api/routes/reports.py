"""Report API routes.

T079: GET /api/reports/daily, POST /api/reports/daily/generate
"""

from datetime import date, datetime, timedelta
from typing import Any, Dict, Optional

from fastapi import APIRouter, HTTPException, Query, status

from src.database import queries
from src.workers.report_generator import ReportGenerator

router = APIRouter()


@router.get(
    "/daily",
    summary="Get daily report for a specific date",
)
async def get_daily_report(
    report_date: Optional[date] = Query(
        None,
        description="Date for the report. Defaults to yesterday.",
    ),
) -> Dict[str, Any]:
    """
    Get daily report for a specific date.

    Per FR-027/028/029: Returns total conversations, avg sentiment,
    escalation rate, channel breakdown, top topics, sentiment trend.
    """
    target_date = report_date or (datetime.utcnow() - timedelta(days=1)).date()

    report = await queries.get_daily_report(target_date)
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No report found for {target_date}",
        )

    return {
        "report_date": str(report["report_date"]),
        "total_conversations": report["total_conversations"],
        "total_messages": report["total_messages"],
        "average_sentiment": report["avg_sentiment_score"],
        "escalation_count": report["escalation_count"],
        "escalation_rate": report["escalation_rate"],
        "resolution_rate": report["resolution_rate"],
        "average_response_time_ms": report["avg_response_time_ms"],
        "channel_breakdown": report["channel_breakdown"],
        "top_topics": report["top_topics"],
        "sentiment_trend": report["sentiment_trend"],
        "generated_at": str(report["generated_at"]),
    }


@router.post(
    "/daily/generate",
    status_code=status.HTTP_201_CREATED,
    summary="Manually trigger daily report generation",
)
async def generate_daily_report(
    report_date: Optional[date] = Query(
        None,
        description="Date for the report. Defaults to yesterday.",
    ),
) -> Dict[str, Any]:
    """
    Manually trigger daily report generation.

    Useful for backfilling reports or regenerating after data corrections.
    """
    generator = ReportGenerator()
    report = await generator.generate_daily_report(report_date)

    return {
        "status": "generated",
        "report": report,
    }


@router.get(
    "/metrics",
    summary="Get raw metrics for a date range",
)
async def get_metrics(
    start_date: date = Query(..., description="Start date"),
    end_date: Optional[date] = Query(None, description="End date"),
    channel: Optional[str] = Query(None, description="Filter by channel"),
) -> Dict[str, Any]:
    """
    Get raw metrics for a date range.

    Returns hourly granularity metrics for analysis.
    """
    end = end_date or start_date

    all_metrics = []
    current = start_date
    while current <= end:
        day_metrics = await queries.get_daily_metrics(current)
        for m in day_metrics:
            if channel and m.get("channel") != channel:
                continue
            all_metrics.append({
                "date": str(m["date"]),
                "hour": m["hour"],
                "channel": m["channel"],
                "messages_processed": m["messages_processed"],
                "tickets_created": m["tickets_created"],
                "tickets_resolved": m["tickets_resolved"],
                "escalations": m["escalations"],
                "avg_sentiment": m["avg_sentiment"],
                "avg_response_time_ms": m["avg_response_time_ms"],
            })
        current = current + timedelta(days=1)

    return {
        "start_date": str(start_date),
        "end_date": str(end),
        "channel_filter": channel,
        "metrics": all_metrics,
    }
