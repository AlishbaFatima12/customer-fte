"""Report generator worker.

T078: Scheduled at midnight UTC, generate daily reports per FR-027/028/029.
"""

import asyncio
import logging
from datetime import datetime, timedelta, date
from typing import Any, Dict, List, Optional

from src.config import settings
from src.database import queries
from src.database.connection import DatabasePool

logger = logging.getLogger(__name__)


class ReportGenerator:
    """Generates daily sentiment and performance reports."""

    async def generate_daily_report(
        self, report_date: Optional[date] = None
    ) -> Dict[str, Any]:
        """
        Generate daily report for a specific date.

        Per FR-027: Total conversations, avg sentiment, escalation rate
        Per FR-028: Channel breakdown
        Per FR-029: Top topics, sentiment trend
        """
        if report_date is None:
            report_date = (datetime.utcnow() - timedelta(days=1)).date()

        # Get metrics for the day
        metrics = await queries.get_daily_metrics(report_date)

        # Calculate aggregates
        total_conversations = sum(m["messages_processed"] for m in metrics)
        total_escalations = sum(m["escalations"] for m in metrics)
        total_resolved = sum(m["tickets_resolved"] for m in metrics)

        sentiment_values = [m["avg_sentiment"] for m in metrics if m.get("avg_sentiment")]
        avg_sentiment = sum(sentiment_values) / len(sentiment_values) if sentiment_values else 0.5

        response_times = [m["avg_response_time_ms"] for m in metrics if m.get("avg_response_time_ms")]
        avg_response_time = sum(response_times) / len(response_times) if response_times else 0

        # Channel breakdown
        channel_breakdown = {}
        for m in metrics:
            channel = m.get("channel", "unknown")
            if channel not in channel_breakdown:
                channel_breakdown[channel] = {"messages": 0, "escalations": 0}
            channel_breakdown[channel]["messages"] += m["messages_processed"]
            channel_breakdown[channel]["escalations"] += m["escalations"]

        # Calculate rates
        escalation_rate = total_escalations / total_conversations if total_conversations > 0 else 0
        resolution_rate = total_resolved / total_conversations if total_conversations > 0 else 0

        # Get top topics (from ticket categories)
        top_topics = await queries.get_top_topics(report_date)

        # Sentiment trend
        yesterday_sentiment = avg_sentiment
        prev_metrics = await queries.get_daily_metrics(report_date - timedelta(days=1))
        prev_sentiment_values = [m["avg_sentiment"] for m in prev_metrics if m.get("avg_sentiment")]
        prev_sentiment = sum(prev_sentiment_values) / len(prev_sentiment_values) if prev_sentiment_values else 0.5

        if yesterday_sentiment > prev_sentiment + 0.05:
            sentiment_trend = "improving"
        elif yesterday_sentiment < prev_sentiment - 0.05:
            sentiment_trend = "declining"
        else:
            sentiment_trend = "stable"

        # Build report
        report = {
            "report_date": report_date.isoformat(),
            "total_conversations": total_conversations,
            "average_sentiment": round(avg_sentiment, 3),
            "escalation_count": total_escalations,
            "escalation_rate": round(escalation_rate, 3),
            "resolution_count": total_resolved,
            "resolution_rate": round(resolution_rate, 3),
            "average_response_time_ms": round(avg_response_time, 0),
            "channel_breakdown": channel_breakdown,
            "top_topics": top_topics[:10],
            "sentiment_trend": sentiment_trend,
        }

        # Store report
        await queries.create_daily_report(report)

        logger.info(f"Generated daily report for {report_date}")
        return report


async def scheduled_report_generation():
    """Run report generation at configured hour (default: midnight UTC)."""
    report_hour = settings.daily_report_hour
    generator = ReportGenerator()

    while True:
        now = datetime.utcnow()
        next_run = now.replace(hour=report_hour, minute=0, second=0, microsecond=0)

        if now >= next_run:
            next_run += timedelta(days=1)

        wait_seconds = (next_run - now).total_seconds()
        logger.info(f"Next report generation in {wait_seconds / 3600:.1f} hours")

        await asyncio.sleep(wait_seconds)

        try:
            await generator.generate_daily_report()
        except Exception as e:
            logger.error(f"Report generation failed: {e}")


async def run_worker():
    """Run the report generator worker."""
    logger.info("Starting report generator worker...")

    await DatabasePool.create_pool()

    try:
        await scheduled_report_generation()
    finally:
        await DatabasePool.close_pool()


if __name__ == "__main__":
    asyncio.run(run_worker())
