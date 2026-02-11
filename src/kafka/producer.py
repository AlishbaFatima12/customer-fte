"""Kafka producer with JSON serialization.

Provides async producer with connection lifecycle management.
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional
from uuid import UUID

from aiokafka import AIOKafkaProducer

from src.config import settings

logger = logging.getLogger(__name__)


class JSONEncoder(json.JSONEncoder):
    """Custom JSON encoder for UUID and datetime."""

    def default(self, obj):
        if isinstance(obj, UUID):
            return str(obj)
        if isinstance(obj, datetime):
            return obj.isoformat()
        return super().default(obj)


def serialize_message(value: Dict[str, Any]) -> bytes:
    """Serialize message to JSON bytes."""
    return json.dumps(value, cls=JSONEncoder).encode("utf-8")


class KafkaProducer:
    """Manages Kafka producer lifecycle."""

    _producer: Optional[AIOKafkaProducer] = None
    _lock: asyncio.Lock = asyncio.Lock()

    @classmethod
    async def create_producer(cls) -> AIOKafkaProducer:
        """Create and start the Kafka producer."""
        if cls._producer is not None:
            return cls._producer

        async with cls._lock:
            if cls._producer is not None:
                return cls._producer

            # Base configuration
            config = {
                "bootstrap_servers": settings.kafka_bootstrap_servers,
                "value_serializer": serialize_message,
                "key_serializer": lambda k: k.encode("utf-8") if k else None,
                "acks": "all",
                "compression_type": "gzip",
                "max_request_size": 1048576,
                "request_timeout_ms": 30000,
            }

            # Add SASL authentication for Upstash Kafka
            if settings.kafka_security_protocol == "SASL_SSL":
                config.update({
                    "security_protocol": settings.kafka_security_protocol,
                    "sasl_mechanism": settings.kafka_sasl_mechanism,
                    "sasl_plain_username": settings.kafka_sasl_username,
                    "sasl_plain_password": settings.kafka_sasl_password,
                })
            else:
                # Local Kafka with idempotence
                config["enable_idempotence"] = True

            cls._producer = AIOKafkaProducer(**config)
            await cls._producer.start()
            logger.info("Kafka producer started")
            return cls._producer

    @classmethod
    async def close_producer(cls) -> None:
        """Stop and close the producer."""
        if cls._producer is not None:
            await cls._producer.stop()
            cls._producer = None
            logger.info("Kafka producer stopped")

    @classmethod
    async def get_producer(cls) -> AIOKafkaProducer:
        """Get existing producer or create one."""
        if cls._producer is None:
            return await cls.create_producer()
        return cls._producer

    @classmethod
    async def send(
        cls,
        topic: str,
        value: Dict[str, Any],
        key: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        """Send a message to a topic (fire and forget)."""
        producer = await cls.get_producer()
        kafka_headers = (
            [(k, v.encode("utf-8")) for k, v in headers.items()] if headers else None
        )
        await producer.send(topic, value=value, key=key, headers=kafka_headers)

    @classmethod
    async def send_and_wait(
        cls,
        topic: str,
        value: Dict[str, Any],
        key: Optional[str] = None,
        headers: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """Send a message and wait for acknowledgment."""
        producer = await cls.get_producer()
        kafka_headers = (
            [(k, v.encode("utf-8")) for k, v in headers.items()] if headers else None
        )
        result = await producer.send_and_wait(
            topic, value=value, key=key, headers=kafka_headers
        )
        return {
            "topic": result.topic,
            "partition": result.partition,
            "offset": result.offset,
            "timestamp": result.timestamp,
        }

    @classmethod
    async def health_check(cls) -> bool:
        """Check Kafka connectivity."""
        try:
            producer = await cls.get_producer()
            # Check if producer is connected
            return producer._sender.sender_task is not None
        except Exception:
            return False


# Convenience functions
async def startup() -> None:
    """Initialize Kafka producer on application startup."""
    await KafkaProducer.create_producer()


async def shutdown() -> None:
    """Close Kafka producer on application shutdown."""
    await KafkaProducer.close_producer()


async def send_message(
    topic: str,
    value: Dict[str, Any],
    key: Optional[str] = None,
) -> None:
    """Send a message to a Kafka topic."""
    await KafkaProducer.send(topic, value, key)


async def send_and_wait(
    topic: str,
    value: Dict[str, Any],
    key: Optional[str] = None,
) -> Dict[str, Any]:
    """Send a message and wait for acknowledgment."""
    return await KafkaProducer.send_and_wait(topic, value, key)
