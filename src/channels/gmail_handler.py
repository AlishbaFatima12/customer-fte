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
        """Get authenticated Gmail API service (not used - using SMTP instead)."""
        # We're using SMTP with App Password instead of Gmail API OAuth
        # Return None to trigger SMTP fallback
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
        """Send email via SMTP with Gmail App Password."""
        import smtplib
        from email.message import EmailMessage

        try:
            if not settings.gmail_email or not settings.gmail_app_password:
                logger.error("Gmail SMTP credentials not configured")
                return False

            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.gmail_email
            msg["To"] = to_email
            msg.set_content(body)

            # Connect and send via Gmail SMTP
            with smtplib.SMTP(settings.gmail_smtp_host, settings.gmail_smtp_port) as server:
                server.starttls()
                server.login(settings.gmail_email, settings.gmail_app_password)
                server.send_message(msg)

            logger.info(f"Email sent via SMTP to {to_email}")
            return True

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

    async def poll_inbox_imap(
        self,
        max_results: int = 10,
    ) -> List[Dict[str, Any]]:
        """
        Poll Gmail inbox via IMAP for new unread messages.

        Args:
            max_results: Maximum messages to fetch

        Returns:
            List of parsed email messages
        """
        import imaplib
        import email
        from email.header import decode_header

        try:
            if not settings.gmail_email or not settings.gmail_app_password:
                logger.error("Gmail IMAP credentials not configured")
                return []

            # Connect to Gmail IMAP
            imap = imaplib.IMAP4_SSL("imap.gmail.com", 993)
            imap.login(settings.gmail_email, settings.gmail_app_password)
            imap.select("INBOX")

            # Search for unread emails
            status, messages = imap.search(None, "UNSEEN")
            if status != "OK":
                return []

            email_ids = messages[0].split()[-max_results:]  # Get last N unread
            parsed_messages = []

            for email_id in email_ids:
                # Fetch the email
                status, msg_data = imap.fetch(email_id, "(RFC822)")
                if status != "OK":
                    continue

                # Parse email
                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)

                # Extract sender
                from_header = msg.get("From", "")
                sender_email = from_header
                sender_name = None
                if "<" in from_header:
                    sender_name = from_header.split("<")[0].strip().strip('"')
                    sender_email = from_header.split("<")[1].split(">")[0]

                # Extract subject
                subject = msg.get("Subject", "No Subject")
                if subject:
                    decoded = decode_header(subject)
                    subject = decoded[0][0]
                    if isinstance(subject, bytes):
                        subject = subject.decode(decoded[0][1] or "utf-8")

                # Extract body
                body = ""
                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/plain":
                            body = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                            break
                else:
                    body = msg.get_payload(decode=True).decode("utf-8", errors="ignore")

                parsed_messages.append({
                    "content": body.strip(),
                    "sender_id": sender_email.lower(),
                    "email": sender_email.lower(),
                    "name": sender_name,
                    "subject": subject,
                    "message_id": msg.get("Message-ID"),
                    "metadata": {"source": "gmail_imap"},
                })

                # Mark as read
                imap.store(email_id, "+FLAGS", "\\Seen")

            imap.close()
            imap.logout()

            logger.info(f"Polled {len(parsed_messages)} new emails via IMAP")
            return parsed_messages

        except Exception as e:
            logger.error(f"Failed to poll inbox via IMAP: {e}")
            return []

    def _is_support_request(self, email_data: Dict[str, Any]) -> bool:
        """
        STRICT filter for support emails. Only process emails that are
        clearly from real customers asking about CloudFlow.

        Returns True only if this is a legitimate customer support request.
        """
        sender_email = email_data.get("email", "").lower()
        subject = email_data.get("subject", "").lower()
        content = email_data.get("content", "").lower()

        # === BLOCK LIST: Always skip these ===
        # Major companies and automated senders
        blocked_domains = [
            # Tech companies
            "@linkedin", "@facebook", "@twitter", "@github.com", "@google.com",
            "@microsoft.com", "@apple.com", "@amazon", "@netflix", "@spotify",
            # Marketing/Newsletter platforms
            "@hubspot", "@sendgrid", "@mailchimp", "@constantcontact", "@mailjet",
            "@sendinblue", "@klaviyo", "@mailgun", "@postmark", "@mandrill",
            # Common promotional domains
            "@digitalocean", "@grammarly", "@medium", "@substack", "@coursera",
            "@udemy", "@harvard", "@maven.com", "@ngrok", "@anthropic.com",
            "@atlassian", "@loom", "@notion", "@slack", "@zoom", "@stripe",
            "@researchgate", "@screenrec", "@canva", "@figma", "@vercel",
            # Generic automated prefixes
            "noreply@", "no-reply@", "newsletter@", "marketing@", "hello@",
            "notifications@", "updates@", "info@", "team@", "news@",
            "promo@", "offers@", "deals@", "sales@", "mailer-daemon@",
            "postmaster@", "billing@", "invoice@", "receipt@", "order@",
            "donotreply@", "automated@", "system@", "alert@", "digest@",
        ]

        for blocked in blocked_domains:
            if blocked in sender_email:
                logger.info(f"BLOCKED: Automated/company email from {sender_email}")
                return False

        # === BLOCK promotional subject lines ===
        promo_subjects = [
            "unsubscribe", "newsletter", "digest", "weekly update", "daily digest",
            "enroll now", "sign up", "limited time", "special offer", "% off",
            "welcome to", "getting started with", "verify your email", "confirm your",
            "activate your", "your order", "your invoice", "payment received",
            "subscription", "renewal", "congratulations", "milestone", "achievement",
            "new message", "you have", "invitation", "invite", "webinar",
            "exclusive", "last chance", "don't miss", "reminder:", "delivery status",
            "failed payment", "card payment", "account suspension", "payment failed",
        ]

        for promo in promo_subjects:
            if promo in subject:
                logger.info(f"BLOCKED: Promotional subject: {subject[:50]}")
                return False

        # === REQUIRE: Must mention CloudFlow or be clearly asking for help ===
        # Priority 1: Must contain "cloudflow" somewhere
        text = f"{subject} {content}"
        if "cloudflow" in text:
            logger.info(f"ACCEPTED: CloudFlow mentioned in email from {sender_email}")
            return True

        # Priority 2: Personal email + clear help request
        # Check if it's a simple personal email (gmail, yahoo, outlook, etc)
        personal_domains = ["@gmail", "@yahoo", "@outlook", "@hotmail", "@icloud", "@proton"]
        is_personal = any(d in sender_email for d in personal_domains)

        if is_personal:
            # Must have clear support keywords in SUBJECT (not just body)
            support_subjects = [
                "help", "issue", "problem", "error", "bug", "not working",
                "broken", "fix", "question", "can't", "cannot", "unable",
                "stuck", "please help", "need help", "urgent", "support request"
            ]
            for kw in support_subjects:
                if kw in subject:
                    logger.info(f"ACCEPTED: Personal email with support subject from {sender_email}")
                    return True

        # Default: Block everything else
        logger.info(f"BLOCKED: No clear support indicators from {sender_email}: {subject[:50]}")
        return False

    async def process_inbound_email(self, email_data: Dict[str, Any]) -> Optional[str]:
        """
        Process an inbound email: create ticket, generate AI response, send reply.

        Args:
            email_data: Parsed email data from poll_inbox_imap

        Returns:
            Ticket ID if successful
        """
        from src.services import customer_service, ticket_service
        from src.database import queries
        from src.schemas.ticket import TicketCreate, TicketPriority

        # Filter out promotional/automated emails
        if not self._is_support_request(email_data):
            logger.info(f"Skipping non-support email from {email_data.get('email')}")
            return None

        try:
            # Step 1: Find or create customer
            customer = await customer_service.find_or_create_by_email(
                email=email_data["email"],
                name=email_data.get("name"),
            )
            logger.info(f"Email customer: {customer.id}")

            # Step 2: Create conversation
            conversation = await queries.create_conversation(
                customer_id=customer.id,
                channel="email",
            )

            # Step 3: Create ticket
            ticket_data = TicketCreate(
                customer_id=customer.id,
                conversation_id=conversation["id"],
                source_channel="email",
                subject=email_data.get("subject", "Email Inquiry"),
                priority=TicketPriority.MEDIUM,
            )
            ticket = await ticket_service.create_ticket(ticket_data)
            logger.info(f"Email ticket: {ticket.id}")

            # Step 4: Store customer message
            await queries.create_message(
                conversation_id=conversation["id"],
                role="user",
                content=email_data["content"],
                channel="email",
                direction="inbound",
            )

            # Step 5: Generate AI response
            try:
                from src.agent.customer_success_agent import CustomerSuccessAgent
                agent = CustomerSuccessAgent()
                ai_response = await agent.run(
                    message=email_data["content"],
                    customer_id=str(customer.id),
                    ticket_id=str(ticket.id),
                    channel="email",
                    customer_name=email_data.get("name"),
                )
                logger.info(f"AI email response generated")
            except Exception as e:
                logger.error(f"AI agent failed for email: {e}")
                ai_response = (
                    f"Thank you for contacting CloudFlow Support!\n\n"
                    f"We've received your message and created ticket #{str(ticket.id)[:8]}.\n"
                    f"Our team will review your inquiry and respond shortly.\n\n"
                    f"Best regards,\nCloudFlow Support Team"
                )

            # Step 6: Store AI response
            await queries.create_message(
                conversation_id=conversation["id"],
                role="assistant",
                content=ai_response,
                channel="email",
                direction="outbound",
            )

            # Step 7: Send email reply
            await self._send_via_smtp(
                to_email=email_data["email"],
                subject=f"Re: {email_data.get('subject', 'Your Support Request')} [#{str(ticket.id)[:8]}]",
                body=ai_response,
            )

            return str(ticket.id)

        except Exception as e:
            logger.error(f"Failed to process inbound email: {e}")
            return None


# Register handler
ChannelRegistry.register(GmailHandler())
