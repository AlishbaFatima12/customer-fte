"""Sentiment service for message analysis and tracking.

T073: Analyze messages, update conversation sentiment, track trends.
"""

import logging
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

from src.agent.skills.sentiment_analysis import SentimentAnalysisSkill
from src.database import queries
from src.kafka.producer import KafkaProducer
from src.kafka.topics import METRICS

logger = logging.getLogger(__name__)

sentiment_skill = SentimentAnalysisSkill()


async def analyze_message(message: str) -> Tuple[str, float, str]:
    """
    Analyze sentiment of a customer message.

    Returns:
        Tuple of (sentiment, score, explanation)
    """
    return await sentiment_skill.analyze(message)


async def update_conversation_sentiment(
    conversation_id: UUID,
    sentiment_score: float,
) -> None:
    """
    Update conversation's running sentiment average.

    Per FR-019: Track sentiment trend (improving/stable/declining).
    """
    # Get current trend
    trend = await get_sentiment_trend(conversation_id)

    await queries.update_conversation_sentiment(
        conversation_id=conversation_id,
        sentiment_score=sentiment_score,
        sentiment_trend=trend,
    )


async def get_sentiment_trend(
    conversation_id: UUID,
) -> str:
    """
    Get sentiment trend for a conversation.

    Returns: "improving", "stable", or "declining"
    """
    history = await queries.get_conversation_sentiment_history(conversation_id)

    if len(history) < 2:
        return "stable"

    recent = sum(h["sentiment_score"] for h in history[:3]) / min(3, len(history))
    older = sum(h["sentiment_score"] for h in history[3:6]) / min(3, len(history) - 3) if len(history) > 3 else recent

    diff = recent - older
    if diff > 0.1:
        return "improving"
    elif diff < -0.1:
        return "declining"
    return "stable"


async def produce_sentiment_metric(
    ticket_id: UUID,
    customer_id: UUID,
    sentiment_score: float,
    channel: str,
) -> None:
    """Produce sentiment metric to Kafka for aggregation."""
    try:
        producer = KafkaProducer()
        await producer.send_and_wait(
            METRICS,
            {
                "type": "sentiment",
                "ticket_id": str(ticket_id),
                "customer_id": str(customer_id),
                "sentiment_score": sentiment_score,
                "channel": channel,
            },
        )
    except Exception as e:
        logger.warning(f"Failed to produce sentiment metric: {e}")


def should_escalate_sentiment(score: float, threshold: float = 0.3) -> bool:
    """Check if sentiment warrants escalation per FR-020."""
    return score < threshold
