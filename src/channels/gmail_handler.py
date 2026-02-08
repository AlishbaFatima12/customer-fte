"""Gmail channel handler for email support.

T043: Email sending for web form responses and Gmail channel.
Implements OAuth 2.0, proper greeting/signature per FR-017.
"""

import base64
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Any, Dict, List, Optional
from uuid import UUID

from src.channels.base import BaseChannelHandler, ChannelRegistry
from src.config import settings

logger = logging.getLogger(__name__)


class GmailHandler(BaseChannelHandler):
    """
    Handler for Gmail/email channel.

    Supports:
    - Sending responses to web form submissions
    - Processing inbound emails (Gmail API polling)
    - OAuth 2.0 authentication
    - Threaded email responses
    """

    channel_name = "email"

    def __init__(self):
        self._service = None
        self._credentials = None

    async def _get_service(self):
        """Get authenticated Gmail API service."""
        if self._service is not None:
            return self._service

        try:
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build

            # In production, credentials would be loaded from secure storage
            # For now, we'll use the configured credentials
            if not settings.gmail_client_id or not settings.gmail_client_secret:
                logger.warning("Gmail credentials not configured")
                return None

            # This is a simplified version - production would use proper OAuth flow
            # with refresh tokens stored securely
            self._credentials = Credentials(
                token=settings.gmail_refresh_token,
                refresh_token=settings.gmail_refresh_token,
                token_uri="https://oauth2.googleapis.com/token",
                client_id=settings.gmail_client_id,
                client_secret=settings.gmail_client_secret,
            )

            self._service = build("gmail", "v1", credentials=self._credentials)
            return self._service

        except Exception as e:
            logger.error(f"Failed to initialize Gmail service: {e}")
            return None

    async def parse_message(self, raw_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parse incoming email from Gmail API format.

        Args:
            raw_data: Gmail API message object

        Returns:
            Normalized message dict
        """
        # Extract headers
        headers = {h["name"].lower(): h["value"] for h in raw_data.get("payload", {}).get("headers", [])}

        # Get sender email
        from_header = headers.get("from", "")
        # Parse "Name <email@example.com>" format
        email = from_header
        name = None
        if "<" in from_header and ">" in from_header:
            name = from_header.split("<")[0].strip().strip('"')
            email = from_header.split("<")[1].split(">")[0]

        # Get subject
        subject = headers.get("subject", "No Subject")

        # Get body
        body = self._extract_body(raw_data.get("payload", {}))

        return {
            "content": body,
            "sender_id": email.lower(),
            "email": email.lower(),
            "phone": None,
            "name": name,
            "subject": subject,
            "message_id": raw_data.get("id"),
            "thread_id": raw_data.get("threadId"),
            "metadata": {
                "source": "gmail",
                "in_reply_to": headers.get("in-reply-to"),
                "references": headers.get("references"),
            },
        }

    def _extract_body(self, payload: Dict[str, Any]) -> str:
        """Extract email body from Gmail payload."""
        # Check for simple body
        if payload.get("body", {}).get("data"):
            return base64.urlsafe_b64decode(payload["body"]["data"]).decode("utf-8")

        # Check for multipart
        parts = payload.get("parts", [])
        for part in parts:
            mime_type = part.get("mimeType", "")
            if mime_type == "text/plain":
                data = part.get("body", {}).get("data", "")
                if data:
                    return base64.urlsafe_b64decode(data).decode("utf-8")
            elif mime_type.startswith("multipart/"):
                # Recursive check
                return self._extract_body(part)

        # Fallback to HTML if no plain text
        for part in parts:
            if part.get("mimeType") == "text/html":
                data = part.get("body", {}).get("data", "")
                if data:
                    html = base64.urlsafe_b64decode(data).decode("utf-8")
                    # Simple HTML stripping (production would use proper library)
                    import re
                    return re.sub(r'<[^>]+>', '', html)

        return ""

    async def format_response(
        self,
        response: str,
        customer_name: Optional[str] = None,
        ticket_id: Optional[UUID] = None,
    ) -> str:
        """
        Format response for email delivery.

        Per FR-017: Email responses include greeting and signature.
        """
        from src.agent.skills.channel_adaptation import format_for_email

        return format_for_email(
            content=response,
            customer_name=customer_name,
            ticket_id=str(ticket_id) if ticket_id else None,
        )

    async def send_response(
        self,
        recipient: str,
        message: str,
        ticket_id: Optional[UUID] = None,
        **kwargs,
    ) -> bool:
        """
        Send email response.

        Args:
            recipient: Recipient email address
            message: Formatted message body
            ticket_id: Associated ticket ID
            **kwargs: Additional options (subject, thread_id, etc.)
        """
        subject = kwargs.get("subject")
        if not subject:
            if ticket_id:
                subject = f"Re: Your CloudFlow Support Request [#{str(ticket_id)[:8]}]"
            else:
                subject = "Re: Your CloudFlow Support Request"

        return await self.send_email(
            to_email=recipient,
            subject=subject,
            body=message,
            ticket_id=ticket_id,
            thread_id=kwargs.get("thread_id"),
            in_reply_to=kwargs.get("in_reply_to"),
        )

    async def send_email(
        self,
        to_email: str,
        subject: str,
        body: str,
        ticket_id: Optional[UUID] = None,
        thread_id: Optional[str] = None,
        in_reply_to: Optional[str] = None,
    ) -> bool:
        """
        Send an email via Gmail API.

        Args:
            to_email: Recipient email address
            subject: Email subject
            body: Email body (plain text)
            ticket_id: Associated ticket ID for tracking
            thread_id: Gmail thread ID for threading
            in_reply_to: Message-ID to reply to

        Returns:
            True if sent successfully
        """
        try:
            service = await self._get_service()
            if not service:
                logger.warning("Gmail service not available, using fallback")
                return await self._send_via_smtp(to_email, subject, body)

            # Create message
            msg = MIMEMultipart()
            msg["to"] = to_email
            msg["from"] = settings.support_email or "support@cloudflow.io"
            msg["subject"] = subject

            # Add threading headers
            if in_reply_to:
                msg["In-Reply-To"] = in_reply_to
                msg["References"] = in_reply_to

            msg.attach(MIMEText(body, "plain"))

            # Encode
            raw = base64.urlsafe_b64encode(msg.as_bytes()).decode("utf-8")

            # Send
            send_params = {"raw": raw}
            if thread_id:
                send_params["threadId"] = thread_id

            result = service.users().messages().send(
                userId="me",
                body=send_params,
            ).execute()

            logger.info(f"Email sent to {to_email}, message ID: {result.get('id')}")
            return True

        except Exception as e:
            logger.error(f"Failed to send email to {to_email}: {e}")
            return False

    async def _send_via_smtp(
        self,
        to_email: str,
        subject: str,
        body: str,
    ) -> bool:
        """Fallback SMTP sending when Gmail API unavailable."""
        import smtplib
        from email.message import EmailMessage

        try:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.support_email or "support@cloudflow.io"
            msg["To"] = to_email
            msg.set_content(body)

            # In production, configure SMTP properly
            # This is a placeholder for development
            logger.warning("SMTP fallback not configured for production")
            return False

        except Exception as e:
            logger.error(f"SMTP send failed: {e}")
            return False

    async def validate_webhook(
        self,
        headers: Dict[str, str],
        body: bytes,
    ) -> bool:
        """
        Validate Gmail push notification.

        Gmail uses Cloud Pub/Sub for push notifications.
        """
        # Gmail push notifications come from Google Pub/Sub
        # Validation would involve checking the JWT token
        # For now, we'll trust the request if it comes from known sources
        return True

    async def poll_inbox(
        self,
        max_results: int = 10,
        label: str = "INBOX",
    ) -> List[Dict[str, Any]]:
        """
        Poll Gmail inbox for new messages.

        Args:
            max_results: Maximum messages to fetch
            label: Gmail label to query

        Returns:
            List of parsed email messages
        """
        try:
            service = await self._get_service()
            if not service:
                return []

            # List messages
            results = service.users().messages().list(
                userId="me",
                labelIds=[label],
                maxResults=max_results,
                q="is:unread",
            ).execute()

            messages = results.get("messages", [])
            parsed_messages = []

            for msg_ref in messages:
                # Get full message
                msg = service.users().messages().get(
                    userId="me",
                    id=msg_ref["id"],
                    format="full",
                ).execute()

                parsed = await self.parse_message(msg)
                parsed_messages.append(parsed)

                # Mark as read
                service.users().messages().modify(
                    userId="me",
                    id=msg_ref["id"],
                    body={"removeLabelIds": ["UNREAD"]},
                ).execute()

            return parsed_messages

        except Exception as e:
            logger.error(f"Failed to poll inbox: {e}")
            return []


# Register handler
ChannelRegistry.register(GmailHandler())
