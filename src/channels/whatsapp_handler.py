"""WhatsApp channel handler using Twilio.

T051: Twilio signature validation, message parsing, concise responses.
T054: Handle "human" and "agent" keywords for escalation.
"""

import base64
import hashlib
import hmac
import logging
import re
from typing import Any, Dict, List, Optional
from uuid import UUID

from src.channels.base import BaseChannelHandler, ChannelRegistry
from src.config import settings

logger = logging.getLogger(__name__)

# Initialize Twilio client lazily
twilio_client = None


def get_twilio_client():
    """Get or create Twilio client."""
    global twilio_client
    if twilio_client is None:
        from twilio.rest import Client
        twilio_client = Client(
            settings.twilio_account_sid,
            settings.twilio_auth_token,
        )
    return twilio_client


# Escalation keywords per FR-023
ESCALATION_KEYWORDS = [
    "human",
    "agent",
    "real person",
    "speak to someone",
    "talk to someone",
    "representative",
    "supervisor",
    "manager",
    "live support",
]


class WhatsAppHandler(BaseChannelHandler):
    """
    Handler for WhatsApp channel via Twilio.

    Per FR-016: WhatsApp responses are concise (<160 chars preferred).
    Per FR-023: Detect "human" and "agent" keywords for escalation.
    """

    channel_name = "whatsapp"

    async def parse_message(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse Twilio WhatsApp webhook data.

        Expected fields from Twilio:
        - From: whatsapp:+1234567890
        - Body: Message content
        - MessageSid: Unique message ID
        - ProfileName: Sender's WhatsApp profile name (optional)
        """
        parsed = parse_twilio_message(raw_data)

        if not parsed.get("content"):
            raise ValueError("Body is required")
        if not parsed.get("phone"):
            raise ValueError("From is required")

        return {
            "content": parsed["content"],
            "sender_id": parsed["phone"],
            "email": None,
            "phone": parsed["phone"],
            "name": parsed.get("name"),
            "metadata": {
                "source": "whatsapp",
                "message_sid": parsed.get("message_sid"),
                "num_media": parsed.get("num_media", 0),
            },
        }

    async def format_response(
        self,
        response: str,
        customer_name: Optional[str] = None,
        ticket_id: Optional[UUID] = None,
    ) -> str:
        """
        Format response for WhatsApp.

        Per FR-016: Responses are concise, <160 chars preferred.
        """
        return format_whatsapp_response(response)

    async def send_response(
        self,
        recipient: str,
        message: str,
        ticket_id: Optional[UUID] = None,
        **kwargs,
    ) -> bool:
        """
        Send WhatsApp message via Twilio.

        Args:
            recipient: Phone number in E.164 format
            message: Message to send
            ticket_id: Associated ticket ID
        """
        try:
            client = get_twilio_client()

            # Ensure phone has whatsapp: prefix
            to_number = recipient
            if not to_number.startswith("whatsapp:"):
                to_number = f"whatsapp:{recipient}"

            from_number = settings.twilio_whatsapp_number
            if not from_number.startswith("whatsapp:"):
                from_number = f"whatsapp:{from_number}"

            result = client.messages.create(
                body=message,
                from_=from_number,
                to=to_number,
            )

            logger.info(f"WhatsApp message sent: {result.sid}")
            return True

        except Exception as e:
            logger.error(f"Failed to send WhatsApp message: {e}")
            return False

    async def validate_webhook(
        self,
        headers: Dict[str, str],
        body: bytes,
    ) -> bool:
        """
        Validate Twilio webhook signature.

        Uses X-Twilio-Signature header with HMAC-SHA1.
        """
        signature = headers.get("x-twilio-signature") or headers.get("X-Twilio-Signature")

        if not signature:
            logger.warning("Missing Twilio signature")
            return False

        # Parse form data from body
        from urllib.parse import parse_qs
        params = {}
        try:
            decoded = body.decode("utf-8")
            parsed = parse_qs(decoded)
            params = {k: v[0] for k, v in parsed.items()}
        except Exception as e:
            logger.error(f"Failed to parse webhook body: {e}")
            return False

        # Get webhook URL from settings
        url = settings.webhook_base_url + "/webhooks/whatsapp"

        return validate_twilio_signature(
            signature=signature,
            url=url,
            params=params,
            auth_token=settings.twilio_auth_token,
        )

    def should_escalate(self, message: str) -> bool:
        """
        Check if message contains escalation keywords.

        Per FR-023: Detect "human" and "agent" keywords.
        """
        message_lower = message.lower()
        return any(kw in message_lower for kw in ESCALATION_KEYWORDS)


def validate_twilio_signature(
    signature: Optional[str],
    url: str,
    params: Dict[str, str],
    auth_token: str,
) -> bool:
    """
    Validate Twilio request signature.

    Twilio signs requests with HMAC-SHA1 using your auth token.
    """
    if not signature:
        return False

    try:
        # Build the signature base string
        s = url
        for key in sorted(params.keys()):
            s += key + params[key]

        # Compute expected signature
        expected = hmac.new(
            auth_token.encode("utf-8"),
            s.encode("utf-8"),
            hashlib.sha1,
        )
        expected_sig = base64.b64encode(expected.digest()).decode("utf-8")

        # Compare signatures (constant time)
        return hmac.compare_digest(signature, expected_sig)

    except Exception as e:
        logger.error(f"Signature validation error: {e}")
        return False


def parse_twilio_message(data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parse Twilio webhook form data into normalized format.

    Args:
        data: Form data from Twilio webhook

    Returns:
        Normalized message dict
    """
    # Extract phone from "whatsapp:+1234567890" format
    from_field = data.get("From", "")
    phone = from_field.replace("whatsapp:", "")

    return {
        "phone": phone,
        "content": data.get("Body", "").strip(),
        "name": data.get("ProfileName"),
        "message_sid": data.get("MessageSid"),
        "num_media": int(data.get("NumMedia", 0)),
        "account_sid": data.get("AccountSid"),
    }


def format_whatsapp_response(response: str) -> str:
    """
    Format response for WhatsApp delivery.

    Per FR-016: Prefer <160 chars, max 4096.
    """
    # Remove markdown formatting
    formatted = response

    # Remove bold/italic
    formatted = re.sub(r'\*\*(.+?)\*\*', r'\1', formatted)
    formatted = re.sub(r'\*(.+?)\*', r'\1', formatted)
    formatted = re.sub(r'__(.+?)__', r'\1', formatted)
    formatted = re.sub(r'_(.+?)_', r'\1', formatted)

    # Remove links but keep text
    formatted = re.sub(r'\[(.+?)\]\(.+?\)', r'\1', formatted)

    # Remove headers
    formatted = re.sub(r'^#+\s*', '', formatted, flags=re.MULTILINE)

    # Remove code blocks
    formatted = re.sub(r'```[\s\S]*?```', '', formatted)
    formatted = re.sub(r'`(.+?)`', r'\1', formatted)

    # Clean up whitespace
    formatted = re.sub(r'\n\s*\n\s*\n', '\n\n', formatted)
    formatted = formatted.strip()

    # Truncate if too long
    if len(formatted) > 4096:
        formatted = formatted[:4000] + "... (message truncated)"

    return formatted


# Register handler
ChannelRegistry.register(WhatsAppHandler())
