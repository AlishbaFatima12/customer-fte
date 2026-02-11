"""Support form API routes.

T034: POST /api/support/submit - Submit support form
T035: GET /api/support/ticket/{ticket_id} - Get ticket status

Implements FR-010 (ticket-first workflow) and FR-013 (ticket status checking).
"""

import asyncio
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


async def process_ticket_with_agent(
    ticket_id: str,
    customer_id: str,
    customer_email: str,
    customer_name: str,
    message: str,
    subject: str,
    priority: str,
    conversation_id: str,
):
    """
    Background task: Run AI agent to generate response and send email.

    This is triggered after ticket creation to provide immediate AI assistance.
    """
    from src.agent.customer_success_agent import CustomerSuccessAgent
    from src.database import queries

    # Admin email for internal notifications
    ADMIN_EMAIL = "alishbafatima25@gmail.com"

    try:
        logger.info(f"Agent processing ticket {ticket_id}")

        # Build context message including priority
        full_message = f"""Subject: {subject}
Priority: {priority}

Customer Message:
{message}

IMPORTANT: Generate ONLY the customer-facing response. Do NOT use the send_response tool -
the system will handle delivery. Just provide your helpful response directly."""

        # Run the AI agent - skip_send_response=True since we handle email separately
        agent = CustomerSuccessAgent()
        ai_response = await agent.run(
            message=full_message,
            customer_id=customer_id,
            ticket_id=ticket_id,
            channel="web_form",
            customer_name=customer_name,
            customer_email=customer_email,
            context={"priority": priority},
            skip_send_response=True,
        )

        logger.info(f"Agent generated response for ticket {ticket_id}")

        # Filter out agent summary messages (starts with "I've sent" or similar)
        # Only keep the actual customer response
        customer_response = ai_response
        admin_summary = None

        # Check if response contains both customer message and agent summary
        summary_markers = ["I've sent", "I have sent", "I've notified", "I've escalated", "If there are any other"]
        for marker in summary_markers:
            if marker in ai_response:
                # Split at the summary part
                parts = ai_response.split(marker)
                if len(parts) > 1:
                    customer_response = parts[0].strip()
                    admin_summary = marker + parts[1]
                break

        # Only save customer-facing response to conversation (skip if empty or just summary)
        if customer_response and len(customer_response) > 50:
            await queries.create_message(
                conversation_id=UUID(conversation_id),
                role="assistant",
                content=customer_response,
                channel="web_form",
                direction="outbound",
            )

        # Send response email to customer
        short_id = ticket_id[:8].upper()
        email_body = f"""Hi {customer_name or 'Valued Customer'},

Thank you for contacting CloudFlow Support!

TICKET ID: CF-{short_id}
Subject: {subject}
Priority: {priority.upper()}

---

{customer_response}

---

Track your ticket: Use ticket ID CF-{short_id}
Reply to this email for follow-up questions.

Best regards,
CloudFlow AI Support
"""

        await queue_email(
            to_email=customer_email,
            subject=f"[CF-{short_id}] {subject} - CloudFlow Support",
            body=email_body,
            ticket_id=ticket_id,
        )

        logger.info(f"Response email queued for customer {customer_email}")

        # Send admin notification email (internal tracking)
        admin_body = f"""TICKET HANDLED BY AI AGENT

Ticket ID: CF-{short_id}
Customer: {customer_name} ({customer_email})
Subject: {subject}
Priority: {priority.upper()}

---
CUSTOMER INQUIRY:
{message}

---
AI RESPONSE SENT:
{customer_response}

---
AGENT NOTES:
{admin_summary or 'Response sent successfully.'}

---
Dashboard: Check admin panel for full conversation history.
"""

        await queue_email(
            to_email=ADMIN_EMAIL,
            subject=f"[ADMIN] AI Handled: CF-{short_id} - {subject}",
            body=admin_body,
            ticket_id=ticket_id,
        )

        logger.info(f"Admin notification sent to {ADMIN_EMAIL}")

    except Exception as e:
        logger.error(f"Agent processing failed for ticket {ticket_id}: {e}")
        # Send fallback email
        try:
            short_id = ticket_id[:8].upper()
            fallback_body = f"""Hi {customer_name or 'Valued Customer'},

Thank you for contacting CloudFlow Support!

TICKET ID: CF-{short_id}
Subject: {subject}

Your request has been received and is being reviewed by our team.
We'll get back to you shortly.

Track your ticket: Use ticket ID CF-{short_id}

Best regards,
CloudFlow Support Team
"""
            await queue_email(
                to_email=customer_email,
                subject=f"[CF-{short_id}] {subject} - Ticket Received",
                body=fallback_body,
                ticket_id=ticket_id,
            )
        except Exception as email_error:
            logger.error(f"Fallback email also failed: {email_error}")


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

        # Trigger AI agent in background to process and respond
        # This runs async so form returns immediately (~2-3s)
        # Agent will: analyze issue, generate response, save to conversation, send email
        background_tasks.add_task(
            process_ticket_with_agent,
            ticket_id=str(ticket.id),
            customer_id=str(ticket.customer_id),
            customer_email=submission.email,
            customer_name=submission.name or "Valued Customer",
            message=submission.message,
            subject=submission.subject or "Support Request",
            priority=submission.priority or "medium",
            conversation_id=str(ticket.conversation_id),
        )

        # Return response immediately (agent runs in background)
        short_id = str(ticket.id)[:8].upper()
        return TicketCreatedResponse(
            success=True,
            ticket_id=ticket.id,
            status=ticket.status,
            message=(
                f"Thank you for contacting CloudFlow Support! "
                f"Your request has been received and assigned ticket ID: CF-{short_id}. "
                f"Our AI assistant is analyzing your issue and will respond shortly to {submission.email}."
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
                skip_send_response=True,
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
