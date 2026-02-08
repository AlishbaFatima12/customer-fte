"""Support form API routes.

T034: POST /api/support/submit - Submit support form
T035: GET /api/support/ticket/{ticket_id} - Get ticket status

Implements FR-010 (ticket-first workflow) and FR-013 (ticket status checking).
"""

import logging
from uuid import UUID

from fastapi import APIRouter, HTTPException, Request, status

from src.channels.webform_handler import create_ticket_from_form, validate_form_data
from src.kafka.producer import KafkaProducer
from src.kafka.topics import WEBFORM_INBOUND
from src.schemas.ticket import (
    SupportFormSubmission,
    TicketCreatedResponse,
    TicketDetail,
)
from src.services import ticket_service

logger = logging.getLogger(__name__)
router = APIRouter()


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

        # Queue for async processing (step 5)
        try:
            producer = KafkaProducer()
            await producer.send_and_wait(
                WEBFORM_INBOUND,
                {
                    "ticket_id": str(ticket.id),
                    "customer_id": str(ticket.customer_id),
                    "email": submission.email,
                    "name": submission.name,
                    "content": submission.message,
                    "subject": submission.subject,
                    "category": submission.category,
                    "priority": submission.priority or "medium",
                    "channel": "web_form",
                },
            )
        except Exception as e:
            # Log but don't fail - ticket is already created
            logger.warning(f"Failed to queue message for processing: {e}")

        logger.info(f"Support form submitted, ticket: {ticket.id}")

        # Return response (step 6)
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
async def get_ticket_status(ticket_id: UUID):
    """
    Get ticket status and conversation history.

    Per FR-013: Customers can check ticket status and see conversation history.

    Returns:
    - Current ticket status
    - Full conversation history
    - Resolution notes (if resolved)
    - Satisfaction score (if rated)
    """
    try:
        ticket = await ticket_service.get_ticket_detail(ticket_id)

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
