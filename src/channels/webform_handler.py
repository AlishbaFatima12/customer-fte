"""Web form channel handler.

T033: Handles web form submissions - parsing, validation, and queuing.
"""

import logging
import re
from typing import Any, Dict, List, Optional
from uuid import UUID, uuid4

from src.channels.base import BaseChannelHandler, ChannelRegistry
from src.schemas.ticket import TicketCategory, TicketCreate, TicketPriority

logger = logging.getLogger(__name__)

# Validation constants
MAX_MESSAGE_LENGTH = 10000
MAX_SUBJECT_LENGTH = 200
EMAIL_REGEX = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")


class WebFormHandler(BaseChannelHandler):
    """Handler for web form submissions."""

    channel_name = "web_form"

    async def parse_message(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse web form submission data.

        Expected fields:
        - email (required): Customer email
        - message (required): Message content
        - name (optional): Customer name
        - subject (optional): Ticket subject
        - category (optional): Issue category
        - priority (optional): Request priority
        """
        errors = validate_form_data(raw_data)
        if errors:
            raise ValueError(f"Form validation failed: {'; '.join(errors)}")

        return {
            "content": raw_data["message"].strip(),
            "sender_id": raw_data["email"].lower().strip(),
            "email": raw_data["email"].lower().strip(),
            "phone": None,
            "name": raw_data.get("name", "").strip() or None,
            "subject": raw_data.get("subject", "").strip() or None,
            "category": raw_data.get("category"),
            "priority": raw_data.get("priority", "medium"),
            "metadata": {
                "source": "web_form",
                "user_agent": raw_data.get("user_agent"),
                "ip_address": raw_data.get("ip_address"),
            },
        }

    async def format_response(
        self,
        response: str,
        customer_name: Optional[str] = None,
        ticket_id: Optional[UUID] = None,
    ) -> str:
        """
        Format response for web form display.

        Web form uses semi-formal tone, max 300 words.
        Response will be displayed on confirmation page and sent via email.
        """
        from src.agent.skills.channel_adaptation import format_for_web

        formatted = format_for_web(response)

        # Add ticket reference if available
        if ticket_id:
            formatted += f"\n\nYour ticket ID: {ticket_id}"

        return formatted

    async def send_response(
        self,
        recipient: str,
        message: str,
        ticket_id: Optional[UUID] = None,
        **kwargs,
    ) -> bool:
        """
        Send response via email (web form responses are emailed).

        Per FR-005: Web form responses are delivered via email.
        """
        from src.channels.gmail_handler import GmailHandler

        gmail = GmailHandler()
        subject = kwargs.get("subject", "Re: Your CloudFlow Support Request")

        if ticket_id:
            subject = f"Re: Your CloudFlow Support Request [#{str(ticket_id)[:8]}]"

        return await gmail.send_email(
            to_email=recipient,
            subject=subject,
            body=message,
            ticket_id=ticket_id,
        )

    async def validate_webhook(
        self,
        headers: Dict[str, str],
        body: bytes,
    ) -> bool:
        """
        Validate web form submission.

        For web forms, we rely on:
        - CORS protection (configured in FastAPI)
        - Rate limiting
        - CAPTCHA (if enabled)
        """
        # Web form doesn't use webhook signatures
        # Validation is done through other means (CORS, rate limiting, captcha)
        return True


def validate_form_data(data: Dict[str, Any]) -> List[str]:
    """
    Validate form submission data.

    Returns list of validation error messages.
    """
    errors = []

    # Required fields
    if not data.get("email"):
        errors.append("Email is required")
    elif not EMAIL_REGEX.match(data["email"].strip()):
        errors.append("Invalid email format")

    if not data.get("message"):
        errors.append("Message is required")
    elif len(data["message"]) > MAX_MESSAGE_LENGTH:
        errors.append(f"Message too long (max {MAX_MESSAGE_LENGTH} characters)")
    elif len(data["message"].strip()) < 10:
        errors.append("Message too short (min 10 characters)")

    # Optional field validation
    if data.get("subject") and len(data["subject"]) > MAX_SUBJECT_LENGTH:
        errors.append(f"Subject too long (max {MAX_SUBJECT_LENGTH} characters)")

    if data.get("category"):
        valid_categories = [c.value for c in TicketCategory]
        if data["category"] not in valid_categories:
            errors.append(f"Invalid category. Must be one of: {', '.join(valid_categories)}")

    if data.get("priority"):
        valid_priorities = [p.value for p in TicketPriority]
        if data["priority"] not in valid_priorities:
            errors.append(f"Invalid priority. Must be one of: {', '.join(valid_priorities)}")

    return errors


def parse_support_form(data: Dict[str, Any]) -> TicketCreate:
    """
    Parse form data into TicketCreate schema.

    Used after customer identification to create the ticket.
    """
    category = None
    if data.get("category"):
        try:
            category = TicketCategory(data["category"])
        except ValueError:
            pass

    priority = TicketPriority.MEDIUM
    if data.get("priority"):
        try:
            priority = TicketPriority(data["priority"])
        except ValueError:
            pass

    return TicketCreate(
        customer_id=data.get("customer_id"),  # Set after customer identification
        conversation_id=data.get("conversation_id"),
        source_channel="web_form",
        subject=data.get("subject") or "Support Request",
        category=category,
        priority=priority,
        tags=data.get("tags", []),
    )


async def create_ticket_from_form(
    form_data: Dict[str, Any],
) -> Any:
    """
    Create a ticket from web form submission.

    Implements the ticket-first workflow:
    1. Find or create customer
    2. Create conversation
    3. Create ticket
    4. Store initial message
    """
    from src.database import queries
    from src.services.customer_service import find_or_create_by_email
    from src.services.ticket_service import create_ticket

    # Step 1: Find or create customer
    customer = await find_or_create_by_email(
        email=form_data["email"],
        name=form_data.get("name"),
        metadata={"source": "web_form"},
    )

    # Step 2: Create conversation
    conversation = await queries.create_conversation(
        customer_id=customer.id,
        channel="web_form",
    )

    # Step 3: Create ticket
    ticket_data = parse_support_form({
        **form_data,
        "customer_id": customer.id,
        "conversation_id": conversation["id"],
    })

    ticket = await create_ticket(ticket_data)

    # Step 4: Store initial message
    await queries.create_message(
        conversation_id=conversation["id"],
        role="user",
        content=form_data["message"],
        channel="web_form",
        direction="inbound",
    )

    logger.info(f"Created ticket {ticket.id} for customer {customer.email}")

    # Note: Confirmation email is sent via BackgroundTasks in the API route
    return ticket


async def send_ticket_confirmation_email(
    customer_email: str,
    customer_name: Optional[str],
    ticket_id: str,
    subject: str,
) -> bool:
    """
    Send confirmation email to customer after ticket submission.

    Confirms ticket was received and provides ticket ID for tracking.
    """
    from src.channels.gmail_handler import GmailHandler

    name = customer_name or "Valued Customer"
    short_id = ticket_id[:8].upper()

    confirmation_body = f"""Hi {name},

Thank you for contacting CloudFlow Support!

We have received your support request and created a ticket for you.

📋 TICKET DETAILS:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Ticket ID: CF-{short_id}
Subject: {subject}
Status: Open
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

What happens next:
1. Our AI assistant is analyzing your request
2. You'll receive a detailed response shortly
3. You can track your ticket using ID: CF-{short_id}

If you need to add more information, simply reply to this email.

For urgent issues, please include "URGENT" in your subject line.

Best regards,
CloudFlow Support Team

---
This is an automated confirmation. Your ticket is being processed.
"""

    try:
        gmail = GmailHandler()
        success = await gmail.send_email(
            to_email=customer_email,
            subject=f"✅ Ticket Received - CF-{short_id}: {subject}",
            body=confirmation_body,
        )
        if success:
            logger.info(f"Confirmation email sent to {customer_email} for ticket {ticket_id}")
        return success
    except Exception as e:
        logger.error(f"Failed to send confirmation email: {e}")
        return False


# Register handler
ChannelRegistry.register(WebFormHandler())
