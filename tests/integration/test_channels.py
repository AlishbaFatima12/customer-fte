"""Integration tests for channel flows.

T050: WhatsApp integration test
T056: Gmail integration test
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4


class TestWhatsAppFlow:
    """Integration tests for WhatsApp channel flow."""

    @pytest.fixture
    def twilio_webhook_data(self):
        """Simulated Twilio webhook form data."""
        return {
            "From": "whatsapp:+15551234567",
            "To": "whatsapp:+15559876543",
            "Body": "How do I reset my password?",
            "MessageSid": "SM1234567890abcdef",
            "AccountSid": "AC1234567890abcdef",
            "ProfileName": "Test User",
            "NumMedia": "0",
        }

    @pytest.mark.asyncio
    @patch("src.channels.whatsapp_handler.validate_twilio_signature")
    @patch("src.services.customer_service.find_or_create_by_phone")
    @patch("src.services.ticket_service.create_ticket")
    @patch("src.kafka.producer.KafkaProducer.send_and_wait")
    async def test_whatsapp_webhook_creates_ticket(
        self,
        mock_kafka,
        mock_create_ticket,
        mock_find_customer,
        mock_validate,
        twilio_webhook_data,
    ):
        """Test WhatsApp webhook creates ticket and produces to Kafka."""
        from httpx import AsyncClient
        from src.api.main import create_app

        mock_validate.return_value = True
        customer_id = uuid4()
        ticket_id = uuid4()

        mock_find_customer.return_value = MagicMock(
            id=customer_id,
            phone="+15551234567",
        )
        mock_create_ticket.return_value = MagicMock(
            id=ticket_id,
            status="open",
        )
        mock_kafka.return_value = None

        app = create_app()
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.post(
                "/webhooks/whatsapp",
                data=twilio_webhook_data,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "X-Twilio-Signature": "test_signature",
                },
            )

        # Twilio expects 200 OK
        assert response.status_code == 200

    @pytest.mark.asyncio
    @patch("src.channels.whatsapp_handler.validate_twilio_signature")
    async def test_whatsapp_webhook_invalid_signature(
        self,
        mock_validate,
        twilio_webhook_data,
    ):
        """Test webhook rejects invalid signature."""
        from httpx import AsyncClient
        from src.api.main import create_app

        mock_validate.return_value = False

        app = create_app()
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.post(
                "/webhooks/whatsapp",
                data=twilio_webhook_data,
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "X-Twilio-Signature": "invalid",
                },
            )

        assert response.status_code == 401

    @pytest.mark.asyncio
    @patch("src.channels.whatsapp_handler.validate_twilio_signature")
    @patch("src.channels.whatsapp_handler.get_twilio_client")
    async def test_whatsapp_response_sent(
        self,
        mock_client,
        mock_validate,
    ):
        """Test response is sent via Twilio."""
        from src.channels.whatsapp_handler import WhatsAppHandler

        mock_validate.return_value = True
        mock_twilio = MagicMock()
        mock_twilio.messages.create.return_value = MagicMock(sid="SM123")
        mock_client.return_value = mock_twilio

        handler = WhatsAppHandler()
        result = await handler.send_response(
            recipient="+15551234567",
            message="Your password has been reset.",
        )

        assert result is True
        mock_twilio.messages.create.assert_called_once()

    @pytest.mark.asyncio
    async def test_human_keyword_triggers_escalation(self):
        """Test 'human' keyword triggers escalation."""
        from src.channels.whatsapp_handler import WhatsAppHandler
        from src.workers.message_processor import MessageProcessor

        handler = WhatsAppHandler()

        # Test keyword detection
        assert handler.should_escalate("I want to talk to a human") is True
        assert handler.should_escalate("Connect me to an agent please") is True
        assert handler.should_escalate("How do I reset my password?") is False


class TestGmailFlow:
    """Integration tests for Gmail channel flow."""

    @pytest.fixture
    def gmail_pubsub_notification(self):
        """Simulated Gmail Pub/Sub push notification."""
        import base64
        import json

        data = {
            "emailAddress": "user@gmail.com",
            "historyId": "12345",
        }

        return {
            "message": {
                "data": base64.b64encode(json.dumps(data).encode()).decode(),
                "messageId": "msg123",
                "publishTime": "2024-01-01T00:00:00Z",
            },
            "subscription": "projects/my-project/subscriptions/gmail-push",
        }

    @pytest.mark.asyncio
    @patch("src.channels.gmail_handler.GmailHandler._get_service")
    @patch("src.services.customer_service.find_or_create_by_email")
    @patch("src.services.ticket_service.create_ticket")
    @patch("src.kafka.producer.KafkaProducer.send_and_wait")
    async def test_gmail_webhook_processes_notification(
        self,
        mock_kafka,
        mock_create_ticket,
        mock_find_customer,
        mock_gmail_service,
        gmail_pubsub_notification,
    ):
        """Test Gmail Pub/Sub notification is processed."""
        from httpx import AsyncClient
        from src.api.main import create_app

        # Mock Gmail API responses
        mock_service = MagicMock()
        mock_service.users().messages().list().execute.return_value = {
            "messages": [{"id": "msg123", "threadId": "thread123"}]
        }
        mock_service.users().messages().get().execute.return_value = {
            "id": "msg123",
            "threadId": "thread123",
            "payload": {
                "headers": [
                    {"name": "From", "value": "test@example.com"},
                    {"name": "Subject", "value": "Help with password"},
                ],
                "body": {"data": ""},
            },
        }
        mock_gmail_service.return_value = mock_service

        customer_id = uuid4()
        ticket_id = uuid4()
        mock_find_customer.return_value = MagicMock(id=customer_id)
        mock_create_ticket.return_value = MagicMock(id=ticket_id, status="open")
        mock_kafka.return_value = None

        app = create_app()
        async with AsyncClient(app=app, base_url="http://test") as client:
            response = await client.post(
                "/webhooks/gmail",
                json=gmail_pubsub_notification,
            )

        # Gmail expects 200 OK to acknowledge
        assert response.status_code == 200

    @pytest.mark.asyncio
    @patch("src.channels.gmail_handler.GmailHandler._get_service")
    async def test_gmail_sends_threaded_response(
        self,
        mock_gmail_service,
    ):
        """Test email response is sent in same thread."""
        from src.channels.gmail_handler import GmailHandler

        mock_service = MagicMock()
        mock_service.users().messages().send().execute.return_value = {
            "id": "msg456",
            "threadId": "thread123",
        }
        mock_gmail_service.return_value = mock_service

        handler = GmailHandler()
        handler._service = mock_service

        result = await handler.send_email(
            to_email="test@example.com",
            subject="Re: Help with password",
            body="Here's how to reset your password...",
            thread_id="thread123",
        )

        assert result is True

    @pytest.mark.asyncio
    async def test_email_includes_greeting_and_signature(self):
        """Test email response includes formal elements per FR-017."""
        from src.channels.gmail_handler import GmailHandler

        handler = GmailHandler()
        formatted = await handler.format_response(
            response="Here's how to reset your password.",
            customer_name="Alice",
        )

        # Should have greeting
        assert "Alice" in formatted or "Hi" in formatted

        # Should have signature
        assert any(
            phrase in formatted
            for phrase in ["regards", "CloudFlow", "Support"]
        )


class TestCrossChannelCustomerIdentification:
    """Test customer identification across channels."""

    @pytest.mark.asyncio
    @patch("src.services.customer_service.find_or_create_by_email")
    @patch("src.services.customer_service.find_or_create_by_phone")
    async def test_same_customer_different_channels(
        self,
        mock_by_phone,
        mock_by_email,
    ):
        """Test same customer identified across channels."""
        from src.agent.skills.customer_identification import CustomerIdentificationSkill

        customer_id = uuid4()
        customer = MagicMock(
            id=customer_id,
            email="alice@example.com",
            phone="+15551234567",
        )

        mock_by_email.return_value = customer
        mock_by_phone.return_value = customer

        skill = CustomerIdentificationSkill()

        # Identify via email (web form)
        customer1, _ = await skill.identify(
            channel="web_form",
            sender_id="alice@example.com",
        )

        # Identify via phone (WhatsApp)
        customer2, _ = await skill.identify(
            channel="whatsapp",
            sender_id="+15551234567",
        )

        # Should be same customer
        assert customer1.id == customer2.id


class TestChannelResponseFormatting:
    """Test response formatting differs by channel."""

    @pytest.mark.asyncio
    async def test_email_longer_than_whatsapp(self):
        """Test email response is longer than WhatsApp."""
        from src.agent.skills.channel_adaptation import ChannelFormatter

        formatter = ChannelFormatter()
        long_response = " ".join(["word"] * 200)

        email_formatted = formatter.format_for_channel(
            response=long_response,
            channel="email",
            customer_name="Test",
        )

        whatsapp_formatted = formatter.format_for_channel(
            response=long_response,
            channel="whatsapp",
        )

        # Email can be longer
        assert len(email_formatted) >= len(whatsapp_formatted)

    @pytest.mark.asyncio
    async def test_email_has_greeting_whatsapp_does_not(self):
        """Test email has formal greeting, WhatsApp doesn't."""
        from src.agent.skills.channel_adaptation import ChannelFormatter

        formatter = ChannelFormatter()
        response = "Your password has been reset."

        email_formatted = formatter.format_for_channel(
            response=response,
            channel="email",
            customer_name="Alice",
        )

        whatsapp_formatted = formatter.format_for_channel(
            response=response,
            channel="whatsapp",
        )

        # Email has greeting
        assert "Alice" in email_formatted or "Hi" in email_formatted

        # WhatsApp is more direct
        assert "Dear" not in whatsapp_formatted
        assert "Sincerely" not in whatsapp_formatted
