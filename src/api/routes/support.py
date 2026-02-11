"""Support form API routes.

T034: POST /api/support/submit - Submit support form
T035: GET /api/support/ticket/{ticket_id} - Get ticket status

Implements FR-010 (ticket-first workflow) and FR-013 (ticket status checking).
"""

import logging
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status
from pydantic import BaseModel

from src.channels.webform_handler import create_ticket_from_form, validate_form_data
from src.queue.email_queue import queue_email
from src.schemas.ticket import (
    SupportFormSubmission,
    TicketCreatedResponse,
    TicketDetail,
)
from src.services import ticket_service

logger = logging.getLogger(__name__)
router = APIRouter()


class ReplyRequest(BaseModel):
    """Request model for ticket reply."""
    message: str


@router.post(
    "/submit",
    response_model=TicketCreatedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a support request via web form",
    responses={
        201: {"description": "Support request submitted successfully"},
        422: {"description": "Validation error in form data"},
        500: {"description": "Internal server error"},
    },
)
async def submit_support_form(
    submission: SupportFormSubmission,
    request: Request,
    background_tasks: BackgroundTasks,
):
    """
    Submit a support request via web form.

    Per FR-010: Every customer interaction MUST create a ticket before responding.
    Per FR-037: Tickets are created immediately upon form submission.

    The workflow:
    1. Validate form data
    2. Find or create customer by email
    3. Create ticket
    4. Store initial message
    5. Queue for processing (Kafka)
    6. Return ticket ID immediately

    Response will be sent via email within 5 minutes (per FR-005).
    """
    try:
        # Additional validation
        form_data = {
            "email": submission.email,
            "message": submission.message,
            "name": submission.name,
            "subject": submission.subject,
            "category": submission.category,
            "priority": submission.priority,
        }

        errors = validate_form_data(form_data)
        if errors:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"errors": errors},
            )

        # Add request metadata
        form_data["user_agent"] = request.headers.get("user-agent")
        form_data["ip_address"] = request.client.host if request.client else None

        # Create ticket (steps 2-4)
        ticket = await create_ticket_from_form(form_data)

        logger.info(f"Support form submitted, ticket: {ticket.id}")

        # Queue confirmation email via Redis (non-blocking)
        short_id = str(ticket.id)[:8].upper()
        email_body = f"""Hi {submission.name or 'Valued Customer'},

Thank you for contacting CloudFlow Support!

Your ticket has been created successfully.

TICKET ID: CF-{short_id}
Subject: {submission.subject or 'Support Request'}
Status: Open

We'll respond to your inquiry shortly.

Best regards,
CloudFlow Support Team
"""
        try:
            await queue_email(
                to_email=submission.email,
                subject=f"Ticket Received - CF-{short_id}",
                body=email_body,
                ticket_id=str(ticket.id),
            )
        except Exception as e:
            # Redis not available - log but don't fail
            logger.warning(f"Could not queue email (Redis unavailable): {e}")

        # Return response immediately
        return TicketCreatedResponse(
            success=True,
            ticket_id=ticket.id,
            status=ticket.status,
            message=(
                f"Thank you for contacting CloudFlow Support! "
                f"Your request has been received and assigned ticket ID: {str(ticket.id)[:8]}. "
                f"We'll respond to {submission.email} shortly."
            ),
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Support form submission failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "Failed to process support request. Please try again."},
        )


@router.get(
    "/ticket/{ticket_id}",
    response_model=TicketDetail,
    summary="Get ticket status and conversation history",
    responses={
        200: {"description": "Ticket details retrieved"},
        404: {"description": "Ticket not found"},
    },
)
async def get_ticket_status(ticket_id: str):
    """
    Get ticket status and conversation history.

    Per FR-013: Customers can check ticket status and see conversation history.

    Accepts either:
    - Full UUID: "550e8400-e29b-41d4-a716-446655440000"
    - Short ID: "CF-5W28R8SQ" (first 8 chars of UUID)

    Returns:
    - Current ticket status
    - Full conversation history
    - Resolution notes (if resolved)
    - Satisfaction score (if rated)
    """
    from src.database import queries

    try:
        ticket = None

        # Try to parse as UUID first
        try:
            uuid_id = UUID(ticket_id)
            ticket = await ticket_service.get_ticket_detail(uuid_id)
        except ValueError:
            # Not a UUID, try short ID search (CF-XXXX format)
            if ticket_id.upper().startswith("CF-"):
                # Search by short ID pattern
                short_id = ticket_id.upper().replace("CF-", "")
                tickets = await queries.search_tickets_by_short_id(short_id)
                if tickets:
                    ticket = await ticket_service.get_ticket_detail(tickets[0]["id"])

        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ticket {ticket_id} not found",
            )

        return ticket

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get ticket {ticket_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve ticket details",
        )


@router.post(
    "/ticket/{ticket_id}/reply",
    summary="Send a follow-up message on a ticket",
    responses={
        200: {"description": "Reply sent successfully"},
        404: {"description": "Ticket not found"},
    },
)
async def reply_to_ticket(ticket_id: UUID, reply: ReplyRequest):
    """
    Send a follow-up message on an existing ticket.

    This allows customers to continue the conversation.
    """
    try:
        from src.database import queries

        # Get ticket
        ticket = await queries.get_ticket_by_id(ticket_id)
        if not ticket:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Ticket {ticket_id} not found",
            )

        # Get conversation
        conversation_id = ticket["conversation_id"]
        if not conversation_id:
            # Create conversation if missing
            conversation = await queries.create_conversation(
                customer_id=ticket["customer_id"],
                channel="web_form",
            )
            conversation_id = conversation["id"]

        # Store customer message
        await queries.create_message(
            conversation_id=conversation_id,
            role="user",
            content=reply.message,
            channel="web_form",
            direction="inbound",
        )

        # Generate AI response (simplified - would normally go through agent)
        try:
            from src.agent.customer_success_agent import CustomerSuccessAgent

            agent = CustomerSuccessAgent()
            ai_response = await agent.run(
                message=reply.message,
                customer_id=str(ticket["customer_id"]),
                ticket_id=str(ticket_id),
                channel="web_form",
            )
        except Exception as e:
            logger.error(f"AI agent failed: {e}")
            ai_response = "Thank you for your message. Our team is reviewing your request and will respond shortly."

        # Store AI response
        await queries.create_message(
            conversation_id=conversation_id,
            role="assistant",
            content=ai_response,
            channel="web_form",
            direction="outbound",
        )

        return {
            "success": True,
            "message": "Reply sent",
            "response": ai_response,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to reply to ticket {ticket_id}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to send reply",
        )


@router.get(
    "/tickets",
    response_model=list,
    summary="Get tickets by customer email",
    responses={
        200: {"description": "Customer tickets retrieved"},
    },
)
async def get_customer_tickets(email: str, limit: int = 20):
    """
    Get all tickets for a customer by email.

    This allows customers to see their full support history.
    """
    try:
        from src.services.customer_service import find_or_create_by_email

        # Find customer
        customer = await find_or_create_by_email(email)

        # Get their tickets
        tickets = await ticket_service.get_tickets_by_customer(
            customer_id=customer.id,
            limit=limit,
        )

        return tickets

    except Exception as e:
        logger.error(f"Failed to get tickets for {email}: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve tickets",
        )
