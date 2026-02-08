"""Message processor worker for handling inbound messages.

T042: Kafka consumer implementing 12-step ticket-first workflow.
"""

import asyncio
import json
import logging
from typing import Any, Dict, Optional
from uuid import UUID

from src.agent.customer_success_agent import CustomerSuccessAgent
from src.agent.skills.sentiment_analysis import SentimentAnalysisSkill
from src.agent.skills.escalation_decision import EscalationDecisionSkill
from src.agent.skills.knowledge_retrieval import KnowledgeRetrievalSkill
from src.agent.skills.channel_adaptation import ChannelAdaptationSkill
from src.channels.base import ChannelRegistry
from src.config import settings
from src.database import queries
from src.kafka.consumer import BaseConsumer
from src.kafka.topics import (
    WEBFORM_INBOUND,
    WHATSAPP_INBOUND,
    EMAIL_INBOUND,
)
from src.services import customer_service, ticket_service

logger = logging.getLogger(__name__)


class MessageProcessor:
    """
    Processes inbound messages through the 12-step workflow.

    Workflow Steps:
    1. Receive message from Kafka
    2. Identify/create customer
    3. Create/retrieve ticket
    4. Search knowledge base
    5. Analyze sentiment
    6. Check escalation triggers
    7. Generate response (via agent or escalation)
    8. Format response for channel
    9. Send response
    10. Log conversation
    11. Update ticket/metrics
    12. Capture learnings
    """

    def __init__(self):
        self.agent = CustomerSuccessAgent()
        self.sentiment_skill = SentimentAnalysisSkill()
        self.escalation_skill = EscalationDecisionSkill()
        self.knowledge_skill = KnowledgeRetrievalSkill()
        self.channel_skill = ChannelAdaptationSkill()

    async def process(self, message: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process a single inbound message.

        Args:
            message: Parsed message from Kafka with keys:
                - content: Message text
                - email: Customer email
                - phone: Customer phone (optional)
                - name: Customer name (optional)
                - channel: Source channel
                - ticket_id: Existing ticket ID (optional)
                - customer_id: Existing customer ID (optional)

        Returns:
            Processing result with response details
        """
        try:
            channel = message.get("channel", "web_form")
            content = message.get("content", "")

            logger.info(f"Processing {channel} message: {content[:50]}...")

            # Step 1-2: Identify customer
            customer = await self._identify_customer(message)
            customer_id = str(customer.id)

            # Step 3: Create/get ticket
            ticket_id = message.get("ticket_id")
            if not ticket_id:
                ticket = await self._create_ticket(message, customer)
                ticket_id = str(ticket.id)

            # Step 4: Search knowledge base
            kb_context = await self.knowledge_skill.get_context_for_response(
                query=content,
                category=message.get("category"),
            )

            # Step 5: Analyze sentiment
            sentiment, score, explanation = await self.sentiment_skill.analyze(content)

            # Step 6: Check escalation
            should_escalate, reason, esc_explanation = self.escalation_skill.analyze(
                message=content,
                sentiment_score=score,
            )

            if should_escalate:
                # Step 7a: Handle escalation
                response = await self._handle_escalation(
                    ticket_id=ticket_id,
                    customer_id=customer_id,
                    reason=reason,
                    message=content,
                    channel=channel,
                )
            else:
                # Step 7b: Generate response via agent
                response = await self.agent.run(
                    message=content,
                    customer_id=customer_id,
                    ticket_id=ticket_id,
                    channel=channel,
                    customer_name=customer.name,
                    customer_email=customer.email,
                    context={
                        "knowledge_context": kb_context,
                        "sentiment": sentiment,
                        "sentiment_score": score,
                    },
                )

            # Step 8: Format response
            formatted_response = self.channel_skill.format_for_channel(
                response=response,
                channel=channel,
                customer_name=customer.name,
                ticket_id=ticket_id,
            )

            # Step 9: Send response
            await self._send_response(
                channel=channel,
                recipient=customer.email or customer.phone,
                message=formatted_response,
                ticket_id=ticket_id,
                customer_name=customer.name,
            )

            # Step 10: Log conversation
            ticket = await queries.get_ticket_by_id(UUID(ticket_id))
            if ticket and ticket.get("conversation_id"):
                await queries.create_message(
                    conversation_id=ticket["conversation_id"],
                    role="assistant",
                    content=response,
                    channel=channel,
                    sentiment_score=score,
                )

            # Step 11: Update ticket and mark first response
            await ticket_service.mark_first_response(UUID(ticket_id))

            # Step 12: Metrics will be captured by metrics worker

            logger.info(f"Processed message for ticket {ticket_id}")

            return {
                "success": True,
                "ticket_id": ticket_id,
                "customer_id": customer_id,
                "channel": channel,
                "escalated": should_escalate,
                "sentiment_score": score,
            }

        except Exception as e:
            logger.error(f"Message processing failed: {e}")
            return {
                "success": False,
                "error": str(e),
            }

    async def _identify_customer(self, message: Dict[str, Any]) -> Any:
        """Identify or create customer from message."""
        email = message.get("email")
        phone = message.get("phone")
        name = message.get("name")

        if email:
            return await customer_service.find_or_create_by_email(
                email=email,
                name=name,
                metadata={"source": message.get("channel", "unknown")},
            )
        elif phone:
            return await customer_service.find_or_create_by_phone(
                phone=phone,
                name=name,
                metadata={"source": message.get("channel", "unknown")},
            )
        else:
            raise ValueError("Message must contain email or phone")

    async def _create_ticket(self, message: Dict[str, Any], customer: Any) -> Any:
        """Create ticket for the message."""
        from src.schemas.ticket import TicketCreate, TicketCategory, TicketPriority

        category = None
        if message.get("category"):
            try:
                category = TicketCategory(message["category"])
            except ValueError:
                pass

        priority = TicketPriority.MEDIUM
        if message.get("priority"):
            try:
                priority = TicketPriority(message["priority"])
            except ValueError:
                pass

        # Create conversation first
        conversation = await queries.create_conversation(
            customer_id=customer.id,
            channel=message.get("channel", "web_form"),
        )

        # Create ticket
        ticket_data = TicketCreate(
            customer_id=customer.id,
            conversation_id=conversation["id"],
            source_channel=message.get("channel", "web_form"),
            subject=message.get("subject", "Support Request"),
            category=category,
            priority=priority,
        )

        ticket = await ticket_service.create_ticket(ticket_data)

        # Store initial message
        await queries.create_message(
            conversation_id=conversation["id"],
            role="user",
            content=message.get("content", ""),
            channel=message.get("channel", "web_form"),
        )

        return ticket

    async def _handle_escalation(
        self,
        ticket_id: str,
        customer_id: str,
        reason: Any,
        message: str,
        channel: str,
    ) -> str:
        """Handle escalation to human support."""
        from src.agent.prompts import get_escalation_message
        from src.kafka.producer import KafkaProducer
        from src.kafka.topics import ESCALATIONS

        # Create escalation record
        escalation = await queries.create_escalation(
            ticket_id=UUID(ticket_id),
            reason=reason.value if reason else "human_requested",
            context_summary=message[:500],
            urgency="normal",
        )

        # Produce to escalation topic
        producer = KafkaProducer()
        await producer.send_and_wait(
            ESCALATIONS,
            {
                "escalation_id": str(escalation["id"]),
                "ticket_id": ticket_id,
                "customer_id": customer_id,
                "reason": reason.value if reason else "human_requested",
                "message": message,
                "channel": channel,
            },
        )

        logger.info(f"Escalated ticket {ticket_id}: {reason}")

        # Return appropriate message for customer
        return get_escalation_message(reason.value if reason else "human_requested")

    async def _send_response(
        self,
        channel: str,
        recipient: str,
        message: str,
        ticket_id: str,
        customer_name: Optional[str] = None,
    ) -> bool:
        """Send response via appropriate channel."""
        handler = ChannelRegistry.get(channel)

        if handler:
            return await handler.send_response(
                recipient=recipient,
                message=message,
                ticket_id=UUID(ticket_id),
                customer_name=customer_name,
            )

        # Fallback: use email for web form
        if channel == "web_form":
            from src.channels.gmail_handler import GmailHandler
            gmail = GmailHandler()
            return await gmail.send_email(
                to_email=recipient,
                subject=f"Re: Your CloudFlow Support Request [#{ticket_id[:8]}]",
                body=message,
                ticket_id=UUID(ticket_id),
            )

        logger.warning(f"No handler for channel {channel}")
        return False


# Standalone function for direct message processing
async def process_message(message: Dict[str, Any]) -> Dict[str, Any]:
    """Process a single message (for testing and direct calls)."""
    processor = MessageProcessor()
    return await processor.process(message)


class MessageProcessorConsumer(BaseConsumer):
    """Kafka consumer for message processing."""

    def __init__(self):
        super().__init__(
            topics=[WEBFORM_INBOUND, WHATSAPP_INBOUND, EMAIL_INBOUND],
            group_id="message-processor",
        )
        self.processor = MessageProcessor()

    async def handle_message(self, message: Dict[str, Any]) -> None:
        """Handle a message from Kafka."""
        result = await self.processor.process(message)

        if not result.get("success"):
            # Re-raise to trigger DLQ routing
            raise Exception(f"Processing failed: {result.get('error')}")


async def run_worker():
    """Run the message processor worker."""
    from src.database.connection import DatabasePool
    from src.kafka.producer import KafkaProducer

    logger.info("Starting message processor worker...")

    # Initialize connections
    await DatabasePool.create_pool()
    producer = KafkaProducer()
    await producer.start()

    try:
        consumer = MessageProcessorConsumer()
        await consumer.start()
        await consumer.consume()
    finally:
        await producer.stop()
        await DatabasePool.close_pool()


if __name__ == "__main__":
    asyncio.run(run_worker())
