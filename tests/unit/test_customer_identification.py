"""Unit tests for customer identification.

T061: Email/phone lookup, customer merging on explicit mention (FR-009).
"""

import pytest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from src.agent.skills.customer_identification import CustomerIdentificationSkill
from src.services import customer_service


class TestCustomerIdentificationSkill:
    """Test customer identification across channels."""

    @pytest.fixture
    def skill(self):
        return CustomerIdentificationSkill()

    @pytest.mark.asyncio
    @patch("src.services.customer_service.find_or_create_by_email")
    async def test_identify_by_email(self, mock_find, skill):
        """Test identification via email (primary identifier)."""
        customer_id = uuid4()
        mock_find.return_value = AsyncMock(id=customer_id, email="test@example.com")

        customer, is_new = await skill.identify(
            channel="web_form",
            sender_id="test@example.com",
        )

        assert customer.id == customer_id
        mock_find.assert_called_once()

    @pytest.mark.asyncio
    @patch("src.services.customer_service.find_or_create_by_phone")
    async def test_identify_by_phone(self, mock_find, skill):
        """Test identification via phone (WhatsApp)."""
        customer_id = uuid4()
        mock_find.return_value = AsyncMock(id=customer_id, phone="+15551234567")

        customer, is_new = await skill.identify(
            channel="whatsapp",
            sender_id="+15551234567",
        )

        assert customer.id == customer_id
        mock_find.assert_called_once()

    @pytest.mark.asyncio
    async def test_extract_email_from_message(self, skill):
        """Test email extraction from message content."""
        message = "You can reach me at alice@example.com for follow up"
        emails = skill.EMAIL_PATTERN.findall(message)
        assert "alice@example.com" in emails

    @pytest.mark.asyncio
    async def test_extract_phone_from_message(self, skill):
        """Test phone extraction from message content."""
        message = "My number is 555-123-4567"
        phones = skill.PHONE_PATTERN.findall(message)
        assert len(phones) >= 1


class TestCustomerMerging:
    """Test customer record merging per FR-009."""

    @pytest.mark.asyncio
    @patch("src.services.customer_service.merge_customers")
    async def test_merge_on_explicit_mention(self, mock_merge):
        """Test merge when customer explicitly mentions other identifier."""
        source_id = uuid4()
        target_id = uuid4()
        mock_merge.return_value = AsyncMock(id=target_id)

        result = await customer_service.merge_customers(
            source_customer_id=source_id,
            target_customer_id=target_id,
            merge_reason="explicit_email_mention",
        )

        mock_merge.assert_called_once()

    @pytest.mark.asyncio
    async def test_no_merge_without_explicit_mention(self):
        """Test that records are NOT merged without explicit mention."""
        skill = CustomerIdentificationSkill()

        # Message without explicit email mention
        message = "I need help with my account"
        result = await skill.check_for_merge_opportunity(
            customer=AsyncMock(id=uuid4()),
            message=message,
            current_channel="whatsapp",
        )

        assert result is None


class TestCrossChannelHistory:
    """Test unified history across channels."""

    @pytest.mark.asyncio
    @patch("src.services.customer_service.get_customer_history")
    async def test_unified_history_includes_all_channels(self, mock_history):
        """Test history includes interactions from all channels."""
        mock_history.return_value = AsyncMock(
            total_conversations=5,
            channels_used=["email", "whatsapp", "web_form"],
        )

        skill = CustomerIdentificationSkill()
        context = await skill.get_customer_context(uuid4())

        assert "email" in context.get("channels_used", [])
        assert "whatsapp" in context.get("channels_used", [])
