"""Kafka topic definitions.

All 9 topics from kafka-events.yaml (8 required + DLQ).
"""

from dataclasses import dataclass
from typing import List


@dataclass(frozen=True)
class TopicConfig:
    """Kafka topic configuration."""

    name: str
    partitions: int
    consumer_group: str
    description: str


class Topics:
    """Kafka topic constants."""

    # Unified incoming ticket events
    TICKETS_INCOMING = TopicConfig(
        name="fte.tickets.incoming",
        partitions=6,
        consumer_group="message-processor",
        description="Unified incoming ticket events from all channels",
    )

    # Channel-specific inbound
    EMAIL_INBOUND = TopicConfig(
        name="fte.channels.email.inbound",
        partitions=3,
        consumer_group="message-processor",
        description="Incoming email messages from Gmail",
    )

    WHATSAPP_INBOUND = TopicConfig(
        name="fte.channels.whatsapp.inbound",
        partitions=3,
        consumer_group="message-processor",
        description="Incoming WhatsApp messages from Twilio",
    )

    WEBFORM_INBOUND = TopicConfig(
        name="fte.channels.webform.inbound",
        partitions=3,
        consumer_group="message-processor",
        description="Incoming web form submissions",
    )

    # Channel-specific outbound
    EMAIL_OUTBOUND = TopicConfig(
        name="fte.channels.email.outbound",
        partitions=3,
        consumer_group="email-sender",
        description="Outgoing email responses to send via Gmail",
    )

    WHATSAPP_OUTBOUND = TopicConfig(
        name="fte.channels.whatsapp.outbound",
        partitions=3,
        consumer_group="whatsapp-sender",
        description="Outgoing WhatsApp messages to send via Twilio",
    )

    # Operations
    ESCALATIONS = TopicConfig(
        name="fte.escalations",
        partitions=3,
        consumer_group="escalation-handler",
        description="Escalation events for human support routing",
    )

    METRICS = TopicConfig(
        name="fte.metrics",
        partitions=3,
        consumer_group="metrics-collector",
        description="Agent performance metrics events",
    )

    # Dead Letter Queue
    DLQ = TopicConfig(
        name="fte.dlq",
        partitions=1,
        consumer_group="dlq-monitor",
        description="Failed messages for manual retry",
    )

    @classmethod
    def all_topics(cls) -> List[TopicConfig]:
        """Get all topic configurations."""
        return [
            cls.TICKETS_INCOMING,
            cls.EMAIL_INBOUND,
            cls.WHATSAPP_INBOUND,
            cls.WEBFORM_INBOUND,
            cls.EMAIL_OUTBOUND,
            cls.WHATSAPP_OUTBOUND,
            cls.ESCALATIONS,
            cls.METRICS,
            cls.DLQ,
        ]

    @classmethod
    def inbound_topics(cls) -> List[TopicConfig]:
        """Get all inbound topic configurations."""
        return [
            cls.EMAIL_INBOUND,
            cls.WHATSAPP_INBOUND,
            cls.WEBFORM_INBOUND,
        ]

    @classmethod
    def outbound_topics(cls) -> List[TopicConfig]:
        """Get all outbound topic configurations."""
        return [
            cls.EMAIL_OUTBOUND,
            cls.WHATSAPP_OUTBOUND,
        ]


# Convenience exports
TICKETS_INCOMING = Topics.TICKETS_INCOMING.name
EMAIL_INBOUND = Topics.EMAIL_INBOUND.name
WHATSAPP_INBOUND = Topics.WHATSAPP_INBOUND.name
WEBFORM_INBOUND = Topics.WEBFORM_INBOUND.name
EMAIL_OUTBOUND = Topics.EMAIL_OUTBOUND.name
WHATSAPP_OUTBOUND = Topics.WHATSAPP_OUTBOUND.name
ESCALATIONS = Topics.ESCALATIONS.name
METRICS = Topics.METRICS.name
DLQ = Topics.DLQ.name
