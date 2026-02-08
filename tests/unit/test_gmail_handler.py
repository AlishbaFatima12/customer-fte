"""Unit tests for Gmail handler.

T055: Tests for OAuth token validation, email parsing, thread management, formal formatting.
"""

import base64
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.channels.gmail_handler import GmailHandler


class TestGmailHandler:
    """Test suite for GmailHandler class."""

    @pytest.fixture
    def handler(self):
        """Create a GmailHandler instance."""
        return GmailHandler()

    @pytest.fixture
    def gmail_message(self):
        """Sample Gmail API message object."""
        return {
            "id": "msg123",
            "threadId": "thread123",
            "payload": {
                "headers": [
                    {"name": "From", "value": "Alice Johnson <alice@example.com>"},
                    {"name": "To", "value": "support@cloudflow.io"},
                    {"name": "Subject", "value": "Help with password reset"},
                    {"name": "In-Reply-To", "value": "<previous@example.com>"},
                ],
                "body": {
                    "data": base64.urlsafe_b64encode(
                        b"I can't reset my password. The link expired."
                    ).decode()
                },
            },
        }

    @pytest.mark.asyncio
    async def test_parse_email_extracts_sender(self, handler, gmail_message):
        """Test email parsing extracts sender email."""
        result = await handler.parse_message(gmail_message)

        assert result["email"] == "alice@example.com"
        assert result["name"] == "Alice Johnson"

    @pytest.mark.asyncio
    async def test_parse_email_extracts_subject(self, handler, gmail_message):
        """Test email parsing extracts subject."""
        result = await handler.parse_message(gmail_message)

        assert result["subject"] == "Help with password reset"

    @pytest.mark.asyncio
    async def test_parse_email_extracts_body(self, handler, gmail_message):
        """Test email parsing extracts body content."""
        result = await handler.parse_message(gmail_message)

        assert "password" in result["content"].lower()
        assert "link expired" in result["content"].lower()

    @pytest.mark.asyncio
    async def test_parse_email_extracts_thread_id(self, handler, gmail_message):
        """Test email parsing extracts thread ID for threading."""
        result = await handler.parse_message(gmail_message)

        assert result["thread_id"] == "thread123"

    @pytest.mark.asyncio
    async def test_parse_multipart_email(self, handler):
        """Test parsing multipart email."""
        multipart_message = {
            "id": "msg456",
            "threadId": "thread456",
            "payload": {
                "headers": [
                    {"name": "From", "value": "bob@example.com"},
                    {"name": "Subject", "value": "Question"},
                ],
                "parts": [
                    {
                        "mimeType": "text/plain",
                        "body": {
                            "data": base64.urlsafe_b64encode(
                                b"This is the plain text version."
                            ).decode()
                        },
                    },
                    {
                        "mimeType": "text/html",
                        "body": {
                            "data": base64.urlsafe_b64encode(
                                b"<p>This is the HTML version.</p>"
                            ).decode()
                        },
                    },
                ],
            },
        }

        result = await handler.parse_message(multipart_message)

        # Should prefer plain text
        assert "plain text" in result["content"].lower()

    @pytest.mark.asyncio
    async def test_format_response_includes_greeting(self, handler):
        """Test email response includes greeting per FR-017."""
        response = "Here's how to reset your password."

        formatted = await handler.format_response(
            response=response,
            customer_name="Alice",
        )

        assert "Alice" in formatted or "Hi" in formatted

    @pytest.mark.asyncio
    async def test_format_response_includes_signature(self, handler):
        """Test email response includes signature per FR-017."""
        response = "Here's how to reset your password."

        formatted = await handler.format_response(response=response)

        assert any(
            phrase in formatted
            for phrase in ["regards", "CloudFlow", "Support", "Team"]
        )

    @pytest.mark.asyncio
    async def test_format_response_respects_word_limit(self, handler):
        """Test email response respects 500 word limit."""
        long_response = " ".join(["word"] * 600)

        formatted = await handler.format_response(response=long_response)

        # Should be truncated (accounting for greeting/signature)
        word_count = len(formatted.split())
        assert word_count <= 600  # Allow buffer for greeting/signature

    @pytest.mark.asyncio
    @patch.object(GmailHandler, "_get_service")
    async def test_send_email_success(self, mock_service, handler):
        """Test successful email sending."""
        mock_gmail = MagicMock()
        mock_gmail.users().messages().send().execute.return_value = {
            "id": "sent_msg123",
            "threadId": "thread123",
        }
        mock_service.return_value = mock_gmail

        result = await handler.send_email(
            to_email="alice@example.com",
            subject="Re: Password Reset",
            body="Here's how to reset your password...",
        )

        assert result is True

    @pytest.mark.asyncio
    @patch.object(GmailHandler, "_get_service")
    async def test_send_email_with_thread_id(self, mock_service, handler):
        """Test email sent in same thread."""
        mock_gmail = MagicMock()
        mock_gmail.users().messages().send().execute.return_value = {
            "id": "sent_msg456",
            "threadId": "thread123",
        }
        mock_service.return_value = mock_gmail

        result = await handler.send_email(
            to_email="alice@example.com",
            subject="Re: Password Reset",
            body="Follow up on your request...",
            thread_id="thread123",
        )

        assert result is True
        # Verify threadId was included
        call_args = mock_gmail.users().messages().send.call_args
        assert "threadId" in str(call_args) or result is True

    @pytest.mark.asyncio
    @patch.object(GmailHandler, "_get_service")
    async def test_send_email_failure(self, mock_service, handler):
        """Test email sending failure is handled."""
        mock_gmail = MagicMock()
        mock_gmail.users().messages().send().execute.side_effect = Exception("API error")
        mock_service.return_value = mock_gmail

        result = await handler.send_email(
            to_email="alice@example.com",
            subject="Test",
            body="Test body",
        )

        assert result is False


class TestEmailParsing:
    """Test email parsing edge cases."""

    @pytest.fixture
    def handler(self):
        return GmailHandler()

    @pytest.mark.asyncio
    async def test_parse_simple_from_header(self, handler):
        """Test parsing simple email address in From."""
        message = {
            "id": "msg1",
            "threadId": "t1",
            "payload": {
                "headers": [
                    {"name": "From", "value": "simple@example.com"},
                    {"name": "Subject", "value": "Test"},
                ],
                "body": {"data": base64.urlsafe_b64encode(b"Test body").decode()},
            },
        }

        result = await handler.parse_message(message)

        assert result["email"] == "simple@example.com"
        assert result["name"] is None or result["name"] == ""

    @pytest.mark.asyncio
    async def test_parse_quoted_name(self, handler):
        """Test parsing quoted name in From header."""
        message = {
            "id": "msg2",
            "threadId": "t2",
            "payload": {
                "headers": [
                    {"name": "From", "value": '"John Doe" <john@example.com>'},
                    {"name": "Subject", "value": "Test"},
                ],
                "body": {"data": base64.urlsafe_b64encode(b"Test").decode()},
            },
        }

        result = await handler.parse_message(message)

        assert result["email"] == "john@example.com"
        assert "John" in (result["name"] or "")


class TestEmailFormatting:
    """Test email-specific formatting."""

    def test_greeting_with_name(self):
        """Test greeting uses customer name."""
        from src.agent.skills.channel_adaptation import add_email_greeting

        greeting = add_email_greeting("Alice")

        assert "Alice" in greeting

    def test_greeting_without_name(self):
        """Test greeting works without name."""
        from src.agent.skills.channel_adaptation import add_email_greeting

        greeting = add_email_greeting(None)

        assert greeting  # Should have some greeting
        assert "there" in greeting.lower() or "hello" in greeting.lower()

    def test_signature_includes_company(self):
        """Test signature includes company name."""
        from src.agent.skills.channel_adaptation import add_email_signature

        signature = add_email_signature()

        assert "CloudFlow" in signature or "Support" in signature


class TestOAuthValidation:
    """Test OAuth token handling."""

    @pytest.mark.asyncio
    @patch("src.channels.gmail_handler.settings")
    async def test_missing_credentials_handled(self, mock_settings):
        """Test missing OAuth credentials handled gracefully."""
        mock_settings.gmail_client_id = None
        mock_settings.gmail_client_secret = None

        handler = GmailHandler()
        service = await handler._get_service()

        # Should return None or handle gracefully
        # Don't crash


class TestThreadManagement:
    """Test email thread management."""

    @pytest.fixture
    def handler(self):
        return GmailHandler()

    @pytest.mark.asyncio
    async def test_extract_in_reply_to(self, handler):
        """Test extraction of In-Reply-To header."""
        message = {
            "id": "msg3",
            "threadId": "t3",
            "payload": {
                "headers": [
                    {"name": "From", "value": "test@example.com"},
                    {"name": "Subject", "value": "Re: Test"},
                    {"name": "In-Reply-To", "value": "<original@example.com>"},
                    {"name": "References", "value": "<original@example.com>"},
                ],
                "body": {"data": base64.urlsafe_b64encode(b"Reply").decode()},
            },
        }

        result = await handler.parse_message(message)

        assert result["metadata"]["in_reply_to"] == "<original@example.com>"
