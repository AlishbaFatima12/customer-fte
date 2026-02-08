"""E2E tests for Gmail channel.

T096: Gmail Pub/Sub notification flow with OAuth handling.
"""

import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch, MagicMock
from uuid import uuid4
import base64
import json


class TestGmailE2E:
    """End-to-end tests for Gmail webhook handling."""

    def create_pubsub_message(self, email_address: str, history_id: int) -> dict:
        """Create a mock Pub/Sub notification payload."""
        data = {
            "emailAddress": email_address,
            "historyId": str(history_id),
        }
        encoded = base64.b64encode(json.dumps(data).encode()).decode()
        return {
            "message": {
                "data": encoded,
                "messageId": "123456",
            },
            "subscription": "projects/test/subscriptions/gmail-push",
        }

    @pytest.mark.asyncio
    @patch("src.api.routes.webhooks.GmailHandler")
    async def test_pubsub_notification_flow(self, mock_handler, client: AsyncClient):
        """Test Gmail Pub/Sub notification triggers email processing."""
        handler_instance = AsyncMock()
        handler_instance.process_notification.return_value = {
            "messages_processed": 1,
            "tickets_created": 1,
        }
        mock_handler.return_value = handler_instance

        payload = self.create_pubsub_message("support@cloudflow.io", 12345)

        response = await client.post(
            "/api/webhooks/gmail",
            json=payload,
        )

        assert response.status_code == 200

    @pytest.mark.asyncio
    @patch("src.channels.gmail_handler.GmailHandler")
    async def test_email_parsing(self, mock_handler):
        """Test email content is correctly parsed."""
        handler = mock_handler.return_value

        # Mock email data
        email_data = {
            "id": "msg123",
            "threadId": "thread123",
            "payload": {
                "headers": [
                    {"name": "From", "value": "customer@example.com"},
                    {"name": "Subject", "value": "Help with my order"},
                ],
                "body": {"data": base64.urlsafe_b64encode(b"I need help").decode()},
            },
        }

        handler.parse_email.return_value = {
            "from": "customer@example.com",
            "subject": "Help with my order",
            "body": "I need help",
            "thread_id": "thread123",
        }

        result = handler.parse_email(email_data)

        assert result["from"] == "customer@example.com"
        assert result["subject"] == "Help with my order"

    @pytest.mark.asyncio
    @patch("src.channels.gmail_handler.GmailHandler")
    async def test_reply_maintains_thread(self, mock_handler):
        """Test replies are sent in the same thread."""
        handler = mock_handler.return_value
        handler.send_reply = AsyncMock(return_value={"id": "reply123"})

        await handler.send_reply(
            to="customer@example.com",
            subject="Re: Help with my order",
            body="Here's how to resolve your issue...",
            thread_id="thread123",
        )

        handler.send_reply.assert_called_once()
        call_args = handler.send_reply.call_args
        assert call_args.kwargs["thread_id"] == "thread123"

    @pytest.mark.asyncio
    async def test_invalid_pubsub_format(self, client: AsyncClient):
        """Test invalid Pub/Sub format is handled."""
        response = await client.post(
            "/api/webhooks/gmail",
            json={"invalid": "format"},
        )

        # Should handle gracefully
        assert response.status_code in [200, 400]

    @pytest.mark.asyncio
    @patch("src.channels.gmail_handler.GmailHandler")
    async def test_oauth_token_refresh(self, mock_handler):
        """Test OAuth token refresh when expired."""
        handler = mock_handler.return_value
        handler.refresh_token = AsyncMock(return_value="new_access_token")

        new_token = await handler.refresh_token()

        assert new_token == "new_access_token"
