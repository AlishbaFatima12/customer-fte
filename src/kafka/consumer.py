"""Kafka consumer with manual offset commits and DLQ routing.

Provides async consumer base with graceful shutdown.
"""

import asyncio
import json
import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional

from aiokafka import AIOKafkaConsumer
from aiokafka.errors import KafkaError

from src.config import settings
from .producer import KafkaProducer
from .topics import DLQ

logger = logging.getLogger(__name__)


def deserialize_message(value: bytes) -> Dict[str, Any]:
    """Deserialize message from JSON bytes."""
    return json.loads(value.decode("utf-8"))


class BaseConsumer(ABC):
    """Base Kafka consumer with DLQ support."""

    def __init__(
        self,
        topics: List[str],
        group_id: str,
        auto_commit: bool = False,
        max_retries: int = 3,
    ):
        self.topics = topics
        self.group_id = group_id
        self.auto_commit = auto_commit
        self.max_retries = max_retries
        self._consumer: Optional[AIOKafkaConsumer] = None
        self._running = False

    async def start(self) -> None:
        """Start the consumer."""
        self._consumer = AIOKafkaConsumer(
            *self.topics,
            bootstrap_servers=settings.kafka_bootstrap_servers,
            group_id=self.group_id,
            value_deserializer=deserialize_message,
            key_deserializer=lambda k: k.decode("utf-8") if k else None,
            enable_auto_commit=self.auto_commit,
            auto_offset_reset="earliest",
            max_poll_records=100,
            session_timeout_ms=30000,
            heartbeat_interval_ms=10000,
        )
        await self._consumer.start()
        self._running = True
        logger.info(f"Consumer started for topics: {self.topics}")

    async def stop(self) -> None:
        """Stop the consumer gracefully."""
        self._running = False
        if self._consumer is not None:
            await self._consumer.stop()
            self._consumer = None
        logger.info("Consumer stopped")

    async def run(self) -> None:
        """Main consumer loop."""
        await self.start()
        try:
            async for message in self._consumer:
                if not self._running:
                    break

                try:
                    await self.process_message(
                        topic=message.topic,
                        key=message.key,
                        value=message.value,
                        headers=dict(message.headers) if message.headers else {},
                        partition=message.partition,
                        offset=message.offset,
                        timestamp=message.timestamp,
                    )

                    # Manual commit after successful processing
                    if not self.auto_commit:
                        await self._consumer.commit()

                except Exception as e:
                    logger.error(f"Error processing message: {e}")
                    await self._send_to_dlq(
                        original_topic=message.topic,
                        payload=message.value,
                        error=str(e),
                        error_type=type(e).__name__,
                    )

                    # Commit to move past the failed message
                    if not self.auto_commit:
                        await self._consumer.commit()

        except KafkaError as e:
            logger.error(f"Kafka error: {e}")
        finally:
            await self.stop()

    @abstractmethod
    async def process_message(
        self,
        topic: str,
        key: Optional[str],
        value: Dict[str, Any],
        headers: Dict[str, Any],
        partition: int,
        offset: int,
        timestamp: int,
    ) -> None:
        """Process a single message. Override in subclass."""
        pass

    async def _send_to_dlq(
        self,
        original_topic: str,
        payload: Dict[str, Any],
        error: str,
        error_type: str,
        retry_count: int = 0,
    ) -> None:
        """Send failed message to Dead Letter Queue."""
        try:
            await KafkaProducer.send(
                topic=DLQ,
                value={
                    "original_topic": original_topic,
                    "error": error,
                    "error_type": error_type,
                    "retry_count": retry_count,
                    "payload": payload,
                    "failed_at": datetime.utcnow().isoformat(),
                },
            )
            logger.warning(f"Sent to DLQ from {original_topic}: {error}")
        except Exception as e:
            logger.error(f"Failed to send to DLQ: {e}")


class FunctionConsumer(BaseConsumer):
    """Consumer that calls a handler function for each message."""

    def __init__(
        self,
        topics: List[str],
        group_id: str,
        handler: Callable[[str, Optional[str], Dict[str, Any]], Any],
        **kwargs,
    ):
        super().__init__(topics, group_id, **kwargs)
        self.handler = handler

    async def process_message(
        self,
        topic: str,
        key: Optional[str],
        value: Dict[str, Any],
        headers: Dict[str, Any],
        partition: int,
        offset: int,
        timestamp: int,
    ) -> None:
        """Call the handler function."""
        await self.handler(topic, key, value)


async def create_consumer(
    topics: List[str],
    group_id: str,
    handler: Callable[[str, Optional[str], Dict[str, Any]], Any],
) -> FunctionConsumer:
    """Create and start a consumer with a handler function."""
    consumer = FunctionConsumer(topics, group_id, handler)
    return consumer


async def consume_forever(
    topics: List[str],
    group_id: str,
    handler: Callable[[str, Optional[str], Dict[str, Any]], Any],
) -> None:
    """Run a consumer forever (blocking)."""
    consumer = FunctionConsumer(topics, group_id, handler)
    await consumer.run()
