"""Ticket service for CRUD operations.

Implements ticket-first workflow requirements.
"""

from datetime import datetime, timedelta
from typing import List, Optional
from uuid import UUID

from src.database import queries
from src.schemas.ticket import (
    TicketCreate,
    TicketDetail,
    TicketResponse,
    TicketStatus,
)
from src.schemas.message import MessageSummary


async def create_ticket(ticket_data: TicketCreate) -> TicketResponse:
    """
    Create a new support ticket.

    Per FR-010: Every customer interaction MUST create a ticket before responding.
    """
    record = await queries.create_ticket(
        customer_id=ticket_data.customer_id,
        source_channel=ticket_data.source_channel,
        conversation_id=ticket_data.conversation_id,
        subject=ticket_data.subject,
        category=ticket_data.category.value if ticket_data.category else None,
        priority=ticket_data.priority.value,
        tags=ticket_data.tags,
    )

    return TicketResponse(
        id=record["id"],
        conversation_id=record["conversation_id"],
        customer_id=record["customer_id"],
        source_channel=record["source_channel"],
        subject=record["subject"],
        category=record["category"],
        priority=record["priority"],
        status=record["status"],
        created_at=record["created_at"],
        updated_at=record["updated_at"],
        first_response_at=record["first_response_at"],
        resolved_at=record["resolved_at"],
        satisfaction_score=record["satisfaction_score"],
        tags=record["tags"] or [],
    )


async def get_ticket_by_id(ticket_id: UUID) -> Optional[TicketResponse]:
    """Get ticket by ID."""
    record = await queries.get_ticket_by_id(ticket_id)
    if not record:
        return None

    return TicketResponse(
        id=record["id"],
        conversation_id=record["conversation_id"],
        customer_id=record["customer_id"],
        source_channel=record["source_channel"],
        subject=record["subject"],
        category=record["category"],
        priority=record["priority"],
        status=record["status"],
        created_at=record["created_at"],
        updated_at=record["updated_at"],
        first_response_at=record["first_response_at"],
        resolved_at=record["resolved_at"],
        satisfaction_score=record["satisfaction_score"],
        tags=record["tags"] or [],
    )


async def get_ticket_detail(ticket_id: UUID) -> Optional[TicketDetail]:
    """
    Get ticket with full conversation history.

    Per FR-013: Customers can check ticket status and see conversation history.
    """
    record = await queries.get_ticket_by_id(ticket_id)
    if not record:
        return None

    # Get messages if conversation exists
    messages: List[MessageSummary] = []
    if record["conversation_id"]:
        message_records = await queries.get_messages_by_conversation(
            record["conversation_id"]
        )
        messages = [
            MessageSummary(
                role=msg["role"],
                content=msg["content"],
                channel=msg["channel"],
                created_at=msg["created_at"],
            )
            for msg in message_records
        ]

    return TicketDetail(
        id=record["id"],
        conversation_id=record["conversation_id"],
        customer_id=record["customer_id"],
        source_channel=record["source_channel"],
        subject=record["subject"],
        category=record["category"],
        priority=record["priority"],
        status=record["status"],
        created_at=record["created_at"],
        updated_at=record["updated_at"],
        first_response_at=record["first_response_at"],
        resolved_at=record["resolved_at"],
        resolution_notes=record["resolution_notes"],
        satisfaction_score=record["satisfaction_score"],
        tags=record["tags"] or [],
        messages=messages,
    )


async def update_ticket_status(
    ticket_id: UUID,
    status: TicketStatus,
    resolution_notes: Optional[str] = None,
    satisfaction_score: Optional[int] = None,
) -> Optional[TicketResponse]:
    """Update ticket status."""
    record = await queries.update_ticket_status(
        ticket_id=ticket_id,
        status=status.value,
        resolution_notes=resolution_notes,
        satisfaction_score=satisfaction_score,
    )

    if not record:
        return None

    return TicketResponse(
        id=record["id"],
        conversation_id=record["conversation_id"],
        customer_id=record["customer_id"],
        source_channel=record["source_channel"],
        subject=record["subject"],
        category=record["category"],
        priority=record["priority"],
        status=record["status"],
        created_at=record["created_at"],
        updated_at=record["updated_at"],
        first_response_at=record["first_response_at"],
        resolved_at=record["resolved_at"],
        satisfaction_score=record["satisfaction_score"],
        tags=record["tags"] or [],
    )


async def get_tickets_by_customer(
    customer_id: UUID,
    limit: int = 50,
) -> List[TicketResponse]:
    """Get all tickets for a customer."""
    records = await queries.get_tickets_by_customer(customer_id, limit)

    return [
        TicketResponse(
            id=record["id"],
            conversation_id=record["conversation_id"],
            customer_id=record["customer_id"],
            source_channel=record["source_channel"],
            subject=record["subject"],
            category=record["category"],
            priority=record["priority"],
            status=record["status"],
            created_at=record["created_at"],
            updated_at=record["updated_at"],
            first_response_at=record["first_response_at"],
            resolved_at=record["resolved_at"],
            satisfaction_score=record["satisfaction_score"],
            tags=record["tags"] or [],
        )
        for record in records
    ]


async def close_abandoned_tickets(inactivity_hours: int = 24) -> int:
    """
    Close tickets with no activity for specified hours.

    Per FR-013a: Conversations and tickets are closed as "abandoned"
    after 24 hours of customer inactivity.
    """
    return await queries.close_abandoned_tickets(inactivity_hours)


async def mark_first_response(ticket_id: UUID) -> None:
    """Mark the first response time for SLA tracking."""
    from src.database.connection import DatabasePool

    await DatabasePool.execute(
        """
        UPDATE tickets
        SET first_response_at = NOW()
        WHERE id = $1 AND first_response_at IS NULL
        """,
        ticket_id,
    )
