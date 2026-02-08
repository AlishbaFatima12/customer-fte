"""Unit tests for web form handler.

T030: Tests for form parsing, ticket creation, Kafka produce.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from src.channels.webform_handler import (
    WebFormHandler,
    parse_support_form,
    validate_form_data,
)
from src.schemas.ticket import TicketCreate, TicketPriority, TicketCategory


class TestWebFormHandler:
    """Test suite for WebFormHandler class."""

    @pytest.fixture
    def handler(self):
        """Create a WebFormHandler instance."""
        return WebFormHandler()

    @pytest.fixture
    def valid_form_data(self):
        """Valid form submission data."""
        return {
            "name": "Alice Johnson",
            "email": "alice@example.com",
            "subject": "Password reset not working",
            "category": "technical",
            "priority": "medium",
            "message": "I tried to reset my password but the link expired.",
        }

    @pytest.mark.asyncio
    async def test_parse_valid_form(self, handler, valid_form_data):
        """Test parsing valid form data."""
        result = await handler.parse_message(valid_form_data)

        assert result is not None
        assert result["email"] == "alice@example.com"
        assert result["name"] == "Alice Johnson"
        assert result["subject"] == "Password reset not working"
        assert result["message"] == "I tried to reset my password but the link expired."

    @pytest.mark.asyncio
    async def test_parse_form_missing_email(self, handler):
        """Test parsing form with missing email."""
        invalid_data = {
            "name": "Bob",
            "subject": "Help",
            "message": "Need help",
        }

        with pytest.raises(ValueError, match="email"):
            await handler.parse_message(invalid_data)

    @pytest.mark.asyncio
    async def test_parse_form_missing_message(self, handler):
        """Test parsing form with missing message."""
        invalid_data = {
            "name": "Bob",
            "email": "bob@example.com",
            "subject": "Help",
        }

        with pytest.raises(ValueError, match="message"):
            await handler.parse_message(invalid_data)

    @pytest.mark.asyncio
    async def test_validate_email_format(self, handler):
        """Test email format validation."""
        invalid_data = {
            "name": "Bob",
            "email": "not-an-email",
            "subject": "Help",
            "message": "Need help",
        }

        with pytest.raises(ValueError, match="email"):
            await handler.parse_message(invalid_data)

    @pytest.mark.asyncio
    async def test_format_response_web(self, handler):
        """Test response formatting for web channel."""
        response = "Here's how to reset your password:\n1. Go to login page\n2. Click forgot password"

        formatted = await handler.format_response(response)

        assert formatted is not None
        assert len(formatted) <= 1500  # Web form response limit

    @pytest.mark.asyncio
    @patch("src.channels.webform_handler.KafkaProducer")
    async def test_produce_to_kafka(self, mock_kafka, handler, valid_form_data):
        """Test that parsed form is produced to Kafka."""
        mock_producer = AsyncMock()
        mock_kafka.return_value = mock_producer

        await handler.process_and_queue(valid_form_data)

        mock_producer.send_and_wait.assert_called_once()
        call_args = mock_producer.send_and_wait.call_args
        assert "fte.channels.webform.inbound" in str(call_args)


class TestFormParsing:
    """Test standalone form parsing functions."""

    def test_parse_support_form_valid(self):
        """Test parsing complete form data."""
        data = {
            "name": "Test User",
            "email": "test@example.com",
            "subject": "Test Subject",
            "category": "billing",
            "priority": "high",
            "message": "Test message content",
        }

        result = parse_support_form(data)

        assert result.email == "test@example.com"
        assert result.name == "Test User"
        assert result.category == TicketCategory.BILLING
        assert result.priority == TicketPriority.HIGH

    def test_parse_support_form_defaults(self):
        """Test parsing form with default values."""
        data = {
            "email": "test@example.com",
            "message": "Test message",
        }

        result = parse_support_form(data)

        assert result.priority == TicketPriority.MEDIUM
        assert result.category is None

    def test_validate_form_data_valid(self):
        """Test validation of valid form data."""
        data = {
            "email": "valid@example.com",
            "message": "Valid message content",
        }

        errors = validate_form_data(data)
        assert len(errors) == 0

    def test_validate_form_data_invalid_email(self):
        """Test validation catches invalid email."""
        data = {
            "email": "invalid-email",
            "message": "Valid message",
        }

        errors = validate_form_data(data)
        assert any("email" in e.lower() for e in errors)

    def test_validate_form_data_empty_message(self):
        """Test validation catches empty message."""
        data = {
            "email": "valid@example.com",
            "message": "",
        }

        errors = validate_form_data(data)
        assert any("message" in e.lower() for e in errors)

    def test_validate_form_data_message_too_long(self):
        """Test validation catches message exceeding limit."""
        data = {
            "email": "valid@example.com",
            "message": "x" * 10001,  # Over 10000 char limit
        }

        errors = validate_form_data(data)
        assert any("message" in e.lower() or "long" in e.lower() for e in errors)


class TestTicketCreation:
    """Test ticket creation from form data."""

    @pytest.mark.asyncio
    @patch("src.services.ticket_service.create_ticket")
    @patch("src.services.customer_service.find_or_create_by_email")
    async def test_create_ticket_from_form(
        self, mock_customer, mock_ticket, valid_form_data
    ):
        """Test ticket creation from form submission."""
        from src.channels.webform_handler import create_ticket_from_form

        customer_id = uuid4()
        ticket_id = uuid4()

        mock_customer.return_value = MagicMock(id=customer_id)
        mock_ticket.return_value = MagicMock(id=ticket_id)

        result = await create_ticket_from_form(valid_form_data)

        assert result.id == ticket_id
        mock_customer.assert_called_once()
        mock_ticket.assert_called_once()


# Test fixtures
@pytest.fixture
def valid_form_data():
    """Provide valid form data for tests."""
    return {
        "name": "Alice Johnson",
        "email": "alice@example.com",
        "subject": "Password reset not working",
        "category": "technical",
        "priority": "medium",
        "message": "I tried to reset my password but the link expired.",
    }
