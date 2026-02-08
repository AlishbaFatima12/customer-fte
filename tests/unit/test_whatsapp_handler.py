"""Unit tests for WhatsApp handler.

T049: Tests for Twilio signature validation, message parsing, response formatting.
"""

import hashlib
import hmac
import base64
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from src.channels.whatsapp_handler import (
    WhatsAppHandler,
    validate_twilio_signature,
    parse_twilio_message,
    format_whatsapp_response,
)


class TestWhatsAppHandler:
    """Test suite for WhatsAppHandler class."""

    @pytest.fixture
    def handler(self):
        """Create a WhatsAppHandler instance."""
        return WhatsAppHandler()

    @pytest.fixture
    def valid_twilio_data(self):
        """Valid Twilio webhook data."""
        return {
            "From": "whatsapp:+15551234567",
            "To": "whatsapp:+15559876543",
            "Body": "How do I reset my password?",
            "MessageSid": "SM1234567890abcdef",
            "AccountSid": "AC1234567890abcdef",
            "NumMedia": "0",
        }

    @pytest.mark.asyncio
    async def test_parse_valid_message(self, handler, valid_twilio_data):
        """Test parsing valid Twilio message."""
        result = await handler.parse_message(valid_twilio_data)

        assert result is not None
        assert result["content"] == "How do I reset my password?"
        assert result["phone"] == "+15551234567"
        assert result["sender_id"] == "+15551234567"

    @pytest.mark.asyncio
    async def test_parse_message_strips_whatsapp_prefix(self, handler, valid_twilio_data):
        """Test that whatsapp: prefix is stripped from phone number."""
        result = await handler.parse_message(valid_twilio_data)
        assert not result["phone"].startswith("whatsapp:")

    @pytest.mark.asyncio
    async def test_parse_message_missing_body(self, handler):
        """Test parsing message with missing body."""
        invalid_data = {
            "From": "whatsapp:+15551234567",
            "MessageSid": "SM123",
        }

        with pytest.raises(ValueError, match="Body"):
            await handler.parse_message(invalid_data)

    @pytest.mark.asyncio
    async def test_parse_message_missing_from(self, handler):
        """Test parsing message with missing From field."""
        invalid_data = {
            "Body": "Hello",
            "MessageSid": "SM123",
        }

        with pytest.raises(ValueError, match="From"):
            await handler.parse_message(invalid_data)

    @pytest.mark.asyncio
    async def test_format_response_short(self, handler):
        """Test response formatting for short messages."""
        response = "Your password has been reset successfully."

        formatted = await handler.format_response(response)

        assert len(formatted) <= 160
        assert formatted == response

    @pytest.mark.asyncio
    async def test_format_response_truncates_long(self, handler):
        """Test response formatting truncates long messages."""
        long_response = "x" * 5000

        formatted = await handler.format_response(long_response)

        assert len(formatted) <= 4096  # WhatsApp limit

    @pytest.mark.asyncio
    async def test_format_response_no_formal_elements(self, handler):
        """Test WhatsApp response has no formal email elements."""
        response = "Here's how to reset your password."

        formatted = await handler.format_response(response)

        assert "Dear" not in formatted
        assert "Sincerely" not in formatted
        assert "Best regards" not in formatted

    @pytest.mark.asyncio
    @patch("src.channels.whatsapp_handler.twilio_client")
    async def test_send_response(self, mock_client, handler):
        """Test sending response via Twilio."""
        mock_client.messages.create = MagicMock(
            return_value=MagicMock(sid="SM123", status="sent")
        )

        result = await handler.send_response(
            recipient="+15551234567",
            message="Your password has been reset.",
        )

        assert result is True
        mock_client.messages.create.assert_called_once()


class TestTwilioSignatureValidation:
    """Test Twilio signature validation."""

    @pytest.fixture
    def auth_token(self):
        """Test auth token."""
        return "test_auth_token_12345"

    def compute_signature(self, auth_token: str, url: str, params: dict) -> str:
        """Compute expected Twilio signature."""
        # Sort params and create string
        s = url
        for key in sorted(params.keys()):
            s += key + params[key]

        # Compute HMAC-SHA1
        signature = hmac.new(
            auth_token.encode("utf-8"),
            s.encode("utf-8"),
            hashlib.sha1,
        )
        return base64.b64encode(signature.digest()).decode("utf-8")

    def test_valid_signature(self, auth_token):
        """Test valid signature passes validation."""
        url = "https://example.com/webhooks/whatsapp"
        params = {
            "From": "whatsapp:+15551234567",
            "Body": "Hello",
            "MessageSid": "SM123",
        }
        signature = self.compute_signature(auth_token, url, params)

        result = validate_twilio_signature(
            signature=signature,
            url=url,
            params=params,
            auth_token=auth_token,
        )

        assert result is True

    def test_invalid_signature(self, auth_token):
        """Test invalid signature fails validation."""
        url = "https://example.com/webhooks/whatsapp"
        params = {"From": "+15551234567", "Body": "Hello"}

        result = validate_twilio_signature(
            signature="invalid_signature",
            url=url,
            params=params,
            auth_token=auth_token,
        )

        assert result is False

    def test_missing_signature(self, auth_token):
        """Test missing signature fails validation."""
        result = validate_twilio_signature(
            signature=None,
            url="https://example.com",
            params={},
            auth_token=auth_token,
        )

        assert result is False


class TestMessageParsing:
    """Test standalone message parsing functions."""

    def test_parse_twilio_message_complete(self):
        """Test parsing complete Twilio message."""
        data = {
            "From": "whatsapp:+15551234567",
            "To": "whatsapp:+15559876543",
            "Body": "Need help with billing",
            "MessageSid": "SM123",
            "ProfileName": "John Doe",
        }

        result = parse_twilio_message(data)

        assert result["phone"] == "+15551234567"
        assert result["content"] == "Need help with billing"
        assert result["name"] == "John Doe"
        assert result["message_sid"] == "SM123"

    def test_parse_twilio_message_without_profile(self):
        """Test parsing message without profile name."""
        data = {
            "From": "whatsapp:+15551234567",
            "Body": "Hello",
            "MessageSid": "SM123",
        }

        result = parse_twilio_message(data)

        assert result["name"] is None


class TestResponseFormatting:
    """Test WhatsApp-specific response formatting."""

    def test_format_short_response(self):
        """Test short response stays as-is."""
        response = "Password reset link sent!"
        formatted = format_whatsapp_response(response)
        assert formatted == response

    def test_format_respects_160_char_preference(self):
        """Test formatting prefers under 160 chars."""
        response = "Your password has been reset. Please check your email for the new credentials."
        formatted = format_whatsapp_response(response)
        # Should be kept as-is since under reasonable length
        assert len(formatted) < 200

    def test_format_removes_markdown(self):
        """Test markdown is removed."""
        response = "**Bold** and *italic* text with [link](http://example.com)"
        formatted = format_whatsapp_response(response)

        assert "**" not in formatted
        assert "*italic*" not in formatted
        assert "[link]" not in formatted

    def test_format_preserves_numbered_list(self):
        """Test numbered lists are preserved."""
        response = "Steps:\n1. First\n2. Second\n3. Third"
        formatted = format_whatsapp_response(response)

        assert "1." in formatted or "1)" in formatted


class TestEscalationKeywords:
    """Test detection of escalation keywords."""

    @pytest.fixture
    def handler(self):
        return WhatsAppHandler()

    def test_detect_human_keyword(self, handler):
        """Test detection of 'human' keyword."""
        assert handler.should_escalate("I want to talk to a human") is True

    def test_detect_agent_keyword(self, handler):
        """Test detection of 'agent' keyword."""
        assert handler.should_escalate("Connect me to an agent") is True

    def test_detect_real_person(self, handler):
        """Test detection of 'real person'."""
        assert handler.should_escalate("I need a real person") is True

    def test_no_escalation_normal_message(self, handler):
        """Test normal message doesn't trigger escalation."""
        assert handler.should_escalate("How do I reset my password?") is False

    def test_case_insensitive(self, handler):
        """Test keyword detection is case insensitive."""
        assert handler.should_escalate("HUMAN please") is True
        assert handler.should_escalate("Agent NOW") is True
