"""Metrics collector worker.

T077: Kafka consumer for fte.metrics, aggregate to agent_metrics table.
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict

from src.config import settings
from src.database import queries
from src.database.connection import DatabasePool
from src.kafka.consumer import BaseConsumer
from src.kafka.topics import METRICS

logger = logging.getLogger(__name__)


class MetricsCollector:
    """Collects and aggregates metrics from Kafka."""

    def __init__(self):
        self.buffer: Dict[str, list] = {}
        self.flush_interval = 60  # Flush every minute

    async def process_metric(self, metric: Dict[str, Any]) -> None:
        """Process a single metric event."""
        metric_type = metric.get("type")
        channel = metric.get("channel", "unknown")
        hour_key = datetime.utcnow().strftime("%Y-%m-%d-%H")

        key = f"{hour_key}:{channel}"
        if key not in self.buffer:
            self.buffer[key] = []

        self.buffer[key].append(metric)

    async def flush_metrics(self) -> None:
        """Flush buffered metrics to database."""
        for key, metrics in list(self.buffer.items()):
            if not metrics:
                continue

            hour_str, channel = key.rsplit(":", 1)
            hour = datetime.strptime(hour_str, "%Y-%m-%d-%H")

            # Aggregate metrics
            aggregated = self._aggregate_metrics(metrics, channel, hour)

            # Upsert to agent_metrics
            await queries.upsert_agent_metrics(aggregated)

            # Clear buffer
            del self.buffer[key]

        logger.info(f"Flushed {len(self.buffer)} metric batches")

    def _aggregate_metrics(
        self, metrics: list, channel: str, hour: datetime
    ) -> Dict[str, Any]:
        """Aggregate metrics for a channel/hour."""
        sentiment_scores = [m["sentiment_score"] for m in metrics if m.get("type") == "sentiment"]
        response_times = [m["response_time_ms"] for m in metrics if m.get("type") == "response_time"]
        kb_latencies = [m["latency_ms"] for m in metrics if m.get("type") == "kb_search"]

        tickets_created = sum(1 for m in metrics if m.get("type") == "ticket_created")
        tickets_resolved = sum(1 for m in metrics if m.get("type") == "ticket_resolved")
        escalations = sum(1 for m in metrics if m.get("type") == "escalation")
        messages = sum(1 for m in metrics if m.get("type") in ("sentiment", "message"))

        return {
            "hour": hour,
            "channel": channel,
            "messages_processed": messages,
            "tickets_created": tickets_created,
            "tickets_resolved": tickets_resolved,
            "escalations": escalations,
            "avg_sentiment": sum(sentiment_scores) / len(sentiment_scores) if sentiment_scores else None,
            "avg_response_time_ms": sum(response_times) / len(response_times) if response_times else None,
            "avg_kb_latency_ms": sum(kb_latencies) / len(kb_latencies) if kb_latencies else None,
        }


class MetricsConsumer(BaseConsumer):
    """Kafka consumer for metrics topic."""

    def __init__(self):
        super().__init__(topics=[METRICS], group_id="metrics-collector")
        self.collector = MetricsCollector()

    async def handle_message(self, message: Dict[str, Any]) -> None:
        await self.collector.process_metric(message)

    async def periodic_flush(self) -> None:
        """Periodically flush metrics to DB."""
        while True:
            await asyncio.sleep(60)
            await self.collector.flush_metrics()


async def run_worker():
    """Run the metrics collector worker."""
    logger.info("Starting metrics collector worker...")

    await DatabasePool.create_pool()

    try:
        consumer = MetricsConsumer()
        await consumer.start()

        # Run consumer and periodic flush concurrently
        await asyncio.gather(
            consumer.consume(),
            consumer.periodic_flush(),
        )
    finally:
        await DatabasePool.close_pool()


if __name__ == "__main__":
    asyncio.run(run_worker())
