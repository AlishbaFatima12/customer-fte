"""Escalation service for handling escalation to human support.

T072: Create escalation with full context, send acknowledgment, update ticket.
"""

import logging
from typing import Any, Dict, Optional
from uuid import UUID

from src.database import queries
from src.kafka.producer import KafkaProducer
from src.kafka.topics import ESCALATIONS
from src.schemas.escalation import EscalationCreate, EscalationReason

logger = logging.getLogger(__name__)


async def create_escalation(
    ticket_id: UUID,
    customer_id: UUID,
    reason: EscalationReason,
    context_summary: str,
    urgency: str = "normal",
    channel: str = "unknown",
    conversation_history: Optional[list] = None,
) -> Dict[str, Any]:
    """
    Create escalation with full context snapshot per FR-025.

    Args:
        ticket_id: Associated ticket
        customer_id: Customer being escalated
        reason: Escalation reason enum
        context_summary: Brief summary of the issue
        urgency: low, normal, high, critical
        channel: Source channel
        conversation_history: Full conversation for context

    Returns:
        Escalation record
    """
    # Build context dict for storage
    context = {
        "summary": context_summary,
        "channel": channel,
        "conversation_history": conversation_history or [],
    }

    # Create escalation record
    escalation = await queries.create_escalation(
        ticket_id=ticket_id,
        reason=reason.value,
        context=context,
        urgency=urgency,
    )

    # Update ticket status to escalated
    await queries.update_ticket_status(ticket_id, "escalated")

    # Produce to escalation topic for human agent notification
    try:
        producer = KafkaProducer()
        await producer.send_and_wait(
            ESCALATIONS,
            {
                "escalation_id": str(escalation["id"]),
                "ticket_id": str(ticket_id),
                "customer_id": str(customer_id),
                "reason": reason.value,
                "urgency": urgency,
                "context_summary": context_summary,
                "channel": channel,
                "conversation_history": conversation_history or [],
            },
        )
    except Exception as e:
        logger.warning(f"Failed to produce escalation event: {e}")

    logger.info(f"Created escalation {escalation['id']} for ticket {ticket_id}")
    return escalation


async def get_escalation_acknowledgment(reason: EscalationReason) -> str:
    """
    Get customer acknowledgment message per FR-026.

    Returns channel-appropriate message for the customer.
    """
    from src.agent.prompts import get_escalation_message
    return get_escalation_message(reason.value)


async def resolve_escalation(
    escalation_id: UUID,
    resolved_by: str,
    resolution_notes: str,
) -> Dict[str, Any]:
    """Mark escalation as resolved by human agent."""
    return await queries.resolve_escalation(
        escalation_id=escalation_id,
        resolved_by=resolved_by,
        resolution_notes=resolution_notes,
    )


async def get_pending_escalations(limit: int = 50) -> list:
    """Get pending escalations for human agent dashboard."""
    return await queries.get_pending_escalations(limit)
