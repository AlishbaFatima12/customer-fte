"""Webhook routes for Gmail and Twilio.

T052: POST /webhooks/whatsapp - Twilio WhatsApp webhook handler
T058: POST /webhooks/gmail - Gmail Pub/Sub push notification handler
"""

import base64
import json
import logging
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Request, Response, status

from src.channels.whatsapp_handler import WhatsAppHandler, validate_twilio_signature
from src.channels.gmail_handler import GmailHandler
from src.config import settings
from src.kafka.producer import KafkaProducer
from src.kafka.topics import WHATSAPP_INBOUND, EMAIL_INBOUND
from src.services import customer_service, ticket_service
from src.database import queries
from src.schemas.ticket import TicketCreate, TicketPriority

logger = logging.getLogger(__name__)
router = APIRouter()

whatsapp_handler = WhatsAppHandler()
gmail_handler = GmailHandler()


@router.post(
    "/whatsapp",
    status_code=status.HTTP_200_OK,
    summary="Twilio WhatsApp webhook handler",
    responses={
        200: {"description": "Webhook processed successfully"},
        401: {"description": "Invalid Twilio signature"},
    },
)
async def whatsapp_webhook(request: Request):
    """
    Handle Twilio WhatsApp webhooks with AI agent integration.

    IMPORTANT: WhatsApp Sandbox does NOT support TwiML responses.
    We must use the Twilio API to send messages back.
    """
    logger.info("=== WhatsApp webhook received ===")

    try:
        # Parse form data
        form_data = await request.form()

        # Extract info
        from_number = str(form_data.get("From", ""))
        body_text = str(form_data.get("Body", ""))
        profile_name = str(form_data.get("ProfileName", "")) or None

        # Clean phone number
        phone = from_number.replace("whatsapp:", "")

        logger.info(f"From: {phone}")
        logger.info(f"Name: {profile_name}")
        logger.info(f"Body: {body_text[:100] if body_text else 'empty'}")

        if not from_number or not body_text:
            return Response(status_code=200)

        # Step 1: Find or create customer by phone
        customer = await customer_service.find_or_create_by_phone(
            phone=phone,
            name=profile_name,
            metadata={"source": "whatsapp"},
        )
        logger.info(f"Customer: {customer.id}")

        # Step 2: Create conversation
        conversation = await queries.create_conversation(
            customer_id=customer.id,
            channel="whatsapp",
        )

        # Step 3: Create ticket
        ticket_data = TicketCreate(
            customer_id=customer.id,
            conversation_id=conversation["id"],
            source_channel="whatsapp",
            subject=f"WhatsApp: {body_text[:50]}...",
            priority=TicketPriority.MEDIUM,
        )
        ticket = await ticket_service.create_ticket(ticket_data)
        logger.info(f"Ticket: {ticket.id}")

        # Step 4: Store customer message
        await queries.create_message(
            conversation_id=conversation["id"],
            role="user",
            content=body_text,
            channel="whatsapp",
            direction="inbound",
        )

        # Step 5: Generate AI response
        try:
            from src.agent.customer_success_agent import CustomerSuccessAgent

            agent = CustomerSuccessAgent()
            # Use skip_send_response=True - webhook handles sending via Twilio
            ai_response = await agent.run(
                message=body_text,
                customer_id=str(customer.id),
                ticket_id=str(ticket.id),
                channel="whatsapp",
                customer_name=profile_name,
                skip_send_response=True,
            )
            logger.info(f"AI Response: {ai_response[:100]}...")
        except Exception as e:
            logger.error(f"AI agent failed: {e}")
            ai_response = (
                "Thanks for contacting CloudFlow Support! "
                "I've received your message and will get back to you shortly. "
                "Ticket ID: " + str(ticket.id)[:8]
            )

        # Step 6: Store AI response
        await queries.create_message(
            conversation_id=conversation["id"],
            role="assistant",
            content=ai_response,
            channel="whatsapp",
            direction="outbound",
        )

        # Step 7: Send reply via Twilio API
        try:
            from twilio.rest import Client

            client = Client(
                settings.twilio_account_sid,
                settings.twilio_auth_token,
            )

            to_number = from_number if from_number.startswith("whatsapp:") else f"whatsapp:{from_number}"
            from_wa = settings.twilio_whatsapp_number
            if not from_wa.startswith("whatsapp:"):
                from_wa = f"whatsapp:{from_wa}"

            # Add ticket ID and tracking info to response
            short_id = str(ticket.id)[:8].upper()
            ticket_info = f"\n\n📋 *Ticket:* CF-{short_id}\n🔗 *Track:* cloudflow.io/track/{ticket.id}"

            # Combine response with ticket info (max 1600 chars for WhatsApp)
            full_response = ai_response + ticket_info
            reply_text = full_response[:1500] if len(full_response) > 1500 else full_response

            message = client.messages.create(
                body=reply_text,
                from_=from_wa,
                to=to_number,
            )

            logger.info(f"=== Reply sent! SID: {message.sid} ===")

        except Exception as e:
            logger.error(f"Failed to send reply: {type(e).__name__}: {e}")

        # Return 200 to acknowledge webhook
        return Response(status_code=200)

    except Exception as e:
        logger.error(f"WhatsApp webhook error: {type(e).__name__}: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return Response(status_code=200)


@router.post(
    "/gmail",
    status_code=status.HTTP_200_OK,
    summary="Gmail Pub/Sub push notification handler",
    responses={
        200: {"description": "Notification acknowledged"},
    },
)
async def gmail_webhook(request: Request):
    """
    Handle Gmail Pub/Sub push notifications.

    Per T058: Decode Pub/Sub notification, fetch email, produce to Kafka.
    Returns 200 immediately to acknowledge (Pub/Sub requirement).
    """
    try:
        # Parse Pub/Sub message
        body = await request.json()

        if "message" not in body:
            logger.warning("Invalid Pub/Sub notification format")
            return Response(status_code=200)

        # Decode the data
        message_data = body["message"].get("data", "")
        if message_data:
            decoded = base64.b64decode(message_data).decode("utf-8")
            notification = json.loads(decoded)
        else:
            notification = {}

        email_address = notification.get("emailAddress")
        history_id = notification.get("historyId")

        logger.info(f"Gmail notification for {email_address}, historyId: {history_id}")

        if not email_address or not history_id:
            logger.warning("Missing email or historyId in notification")
            return Response(status_code=200)

        # Fetch new messages from Gmail
        try:
            messages = await gmail_handler.poll_inbox(max_results=5)

            for msg in messages:
                email = msg.get("email")
                content = msg.get("content", "")
                subject = msg.get("subject", "")
                name = msg.get("name")
                thread_id = msg.get("thread_id")
                message_id = msg.get("message_id")

                if not email or not content:
                    continue

                logger.info(f"Gmail message from {email}: {subject}")

                # Find or create customer
                customer = await customer_service.find_or_create_by_email(
                    email=email,
                    name=name,
                    metadata={"source": "gmail"},
                )

                # Create conversation
                conversation = await queries.create_conversation(
                    customer_id=customer.id,
                    channel="email",
                )

                # Create ticket
                ticket_data = TicketCreate(
                    customer_id=customer.id,
                    conversation_id=conversation["id"],
                    source_channel="email",
                    subject=subject[:500] if subject else "Email Support Request",
                    priority=TicketPriority.MEDIUM,
                )
                ticket = await ticket_service.create_ticket(ticket_data)

                # Store message
                await queries.create_message(
                    conversation_id=conversation["id"],
                    role="user",
                    content=content,
                    channel="email",
                    direction="inbound",
                )

                # Produce to Kafka
                try:
                    producer = KafkaProducer()
                    await producer.send_and_wait(
                        EMAIL_INBOUND,
                        {
                            "ticket_id": str(ticket.id),
                            "customer_id": str(customer.id),
                            "email": email,
                            "name": name,
                            "content": content,
                            "subject": subject,
                            "channel": "email",
                            "thread_id": thread_id,
                            "message_id": message_id,
                        },
                    )
                except Exception as e:
                    logger.warning(f"Failed to produce to Kafka: {e}")

                logger.info(f"Gmail ticket created: {ticket.id}")

        except Exception as e:
            logger.error(f"Failed to fetch Gmail messages: {e}")

        return Response(status_code=200)

    except Exception as e:
        logger.error(f"Gmail webhook error: {e}")
        # Always return 200 to acknowledge
        return Response(status_code=200)


@router.get(
    "/whatsapp",
    status_code=status.HTTP_200_OK,
    summary="Twilio webhook verification",
)
async def whatsapp_verify():
    """Handle Twilio webhook verification (if needed)."""
    return Response(status_code=200)
