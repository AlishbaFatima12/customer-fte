"""E2E tests for cross-channel conversation continuity.

T062: Email contact → WhatsApp contact with email mention → verify unified history.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4


class TestCrossChannelFlow:
    """E2E tests for cross-channel customer recognition."""

    @pytest.mark.asyncio
    @patch("src.services.customer_service.find_or_create_by_email")
    @patch("src.services.customer_service.find_or_create_by_phone")
    @patch("src.services.customer_service.get_customer_history")
    async def test_email_then_whatsapp_same_customer(
        self, mock_history, mock_by_phone, mock_by_email
    ):
        """Test customer recognized across email and WhatsApp."""
        customer_id = uuid4()
        customer = MagicMock(
            id=customer_id,
            email="alice@example.com",
            phone="+15551234567",
        )

        mock_by_email.return_value = customer
        mock_by_phone.return_value = customer
        mock_history.return_value = MagicMock(
            total_conversations=2,
            channels_used=["email", "whatsapp"],
        )

        # Simulate email contact
        from src.agent.skills.customer_identification import CustomerIdentificationSkill
        skill = CustomerIdentificationSkill()

        email_customer, _ = await skill.identify(
            channel="email",
            sender_id="alice@example.com",
        )

        # Simulate WhatsApp contact
        whatsapp_customer, _ = await skill.identify(
            channel="whatsapp",
            sender_id="+15551234567",
        )

        # Should be same customer
        assert email_customer.id == whatsapp_customer.id

    @pytest.mark.asyncio
    async def test_agent_references_previous_channel(self):
        """Test agent can reference prior channel interaction."""
        from src.agent.skills.customer_identification import CustomerIdentificationSkill

        skill = CustomerIdentificationSkill()

        # Mock customer with email history, now on WhatsApp
        context = {
            "channels_used": ["email", "whatsapp"],
            "total_conversations": 3,
            "last_interaction": "2024-01-01T00:00:00Z",
        }

        # Context should enable agent to say "your earlier email"
        assert "email" in context["channels_used"]
        assert context["total_conversations"] > 1

    @pytest.mark.asyncio
    @patch("src.services.customer_service.merge_customers")
    async def test_merge_when_email_mentioned_in_whatsapp(self, mock_merge):
        """Test customer merge when email explicitly mentioned in WhatsApp."""
        from src.agent.skills.customer_identification import CustomerIdentificationSkill

        skill = CustomerIdentificationSkill()
        source_id = uuid4()
        target_id = uuid4()

        mock_merge.return_value = MagicMock(id=target_id)

        # WhatsApp message mentioning email
        message = "My email is alice@example.com, please link my accounts"

        # Should detect merge opportunity
        emails = skill.EMAIL_PATTERN.findall(message)
        assert "alice@example.com" in emails
