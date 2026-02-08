"""Base channel handler abstract class.

T036: Abstract base for all channel handlers with common interface.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
from uuid import UUID


class BaseChannelHandler(ABC):
    """
    Abstract base class for channel handlers.

    All channel handlers (web form, WhatsApp, Gmail) must implement
    this interface to ensure consistent message processing.
    """

    channel_name: str = "base"

    @abstractmethod
    async def parse_message(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse incoming message from channel-specific format.

        Args:
            raw_data: Raw message data from the channel

        Returns:
            Normalized message dict with keys:
            - content: str - The message text
            - sender_id: str - Channel-specific sender identifier
            - email: Optional[str] - Sender email if available
            - phone: Optional[str] - Sender phone if available
            - name: Optional[str] - Sender name if available
            - metadata: Dict - Any additional channel-specific data

        Raises:
            ValueError: If required fields are missing or invalid
        """
        pass

    @abstractmethod
    async def format_response(
        self,
        response: str,
        customer_name: Optional[str] = None,
        ticket_id: Optional[UUID] = None,
    ) -> str:
        """
        Format agent response for the specific channel.

        Args:
            response: Raw agent response text
            customer_name: Customer name for personalization
            ticket_id: Ticket ID for reference

        Returns:
            Formatted response string appropriate for the channel
        """
        pass

    @abstractmethod
    async def send_response(
        self,
        recipient: str,
        message: str,
        ticket_id: Optional[UUID] = None,
        **kwargs,
    ) -> bool:
        """
        Send response through the channel.

        Args:
            recipient: Channel-specific recipient identifier
            message: Formatted message to send
            ticket_id: Associated ticket ID
            **kwargs: Additional channel-specific parameters

        Returns:
            True if sent successfully, False otherwise
        """
        pass

    @abstractmethod
    async def validate_webhook(
        self,
        headers: Dict[str, str],
        body: bytes,
    ) -> bool:
        """
        Validate incoming webhook request authenticity.

        Args:
            headers: Request headers
            body: Raw request body

        Returns:
            True if valid, False otherwise
        """
        pass

    async def process_and_queue(
        self,
        raw_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Parse message and prepare for Kafka queue.

        Args:
            raw_data: Raw incoming message data

        Returns:
            Processed message ready for Kafka
        """
        from src.kafka.producer import KafkaProducer
        from src.kafka.topics import get_inbound_topic

        parsed = await self.parse_message(raw_data)

        # Add channel info
        parsed["channel"] = self.channel_name

        # Produce to appropriate inbound topic
        topic = get_inbound_topic(self.channel_name)
        producer = KafkaProducer()
        await producer.send_and_wait(topic, parsed)

        return parsed

    def get_word_limit(self) -> int:
        """Get word limit for responses on this channel."""
        limits = {
            "email": 500,
            "whatsapp": 50,  # Prefer concise
            "web_form": 300,
        }
        return limits.get(self.channel_name, 300)

    def get_char_limit(self) -> int:
        """Get character limit for responses on this channel."""
        limits = {
            "email": 5000,
            "whatsapp": 4096,  # WhatsApp API limit
            "web_form": 3000,
        }
        return limits.get(self.channel_name, 3000)


class ChannelRegistry:
    """Registry for channel handlers."""

    _handlers: Dict[str, BaseChannelHandler] = {}

    @classmethod
    def register(cls, handler: BaseChannelHandler) -> None:
        """Register a channel handler."""
        cls._handlers[handler.channel_name] = handler

    @classmethod
    def get(cls, channel_name: str) -> Optional[BaseChannelHandler]:
        """Get handler for a channel."""
        return cls._handlers.get(channel_name)

    @classmethod
    def all_channels(cls) -> list:
        """Get all registered channel names."""
        return list(cls._handlers.keys())
