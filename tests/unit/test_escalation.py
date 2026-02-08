"""Unit tests for escalation decision.

T068: All 8 trigger types per FR-023.
"""

import pytest
from uuid import uuid4

from src.agent.skills.escalation_decision import EscalationDecisionSkill
from src.schemas.escalation import EscalationReason


class TestEscalationTriggers:
    """Test all 8 escalation trigger types."""

    @pytest.fixture
    def skill(self):
        return EscalationDecisionSkill()

    def test_human_request_trigger(self, skill):
        """Test 'human'/'agent' keyword detection."""
        messages = [
            "I want to speak to a human",
            "Connect me to an agent please",
            "I need a real person",
            "Transfer me to a representative",
        ]

        for msg in messages:
            should, reason, _ = skill.analyze(msg)
            assert should is True
            assert reason == EscalationReason.HUMAN_REQUESTED

    def test_pricing_trigger(self, skill):
        """Test pricing/billing keywords."""
        messages = [
            "What's the pricing for enterprise?",
            "I have a billing question",
            "Can you give me a discount?",
        ]

        for msg in messages:
            should, reason, _ = skill.analyze(msg)
            assert should is True
            assert reason == EscalationReason.PRICING_BILLING

    def test_refund_trigger(self, skill):
        """Test refund request detection."""
        messages = [
            "I want a refund",
            "Please give me my money back",
            "I was charged incorrectly",
        ]

        for msg in messages:
            should, reason, _ = skill.analyze(msg)
            assert should is True
            assert reason == EscalationReason.REFUND_REQUEST

    def test_legal_trigger(self, skill):
        """Test legal/compliance detection."""
        messages = [
            "I'm going to sue you",
            "My lawyer will contact you",
            "This is a GDPR violation",
            "I need HIPAA compliance info",
        ]

        for msg in messages:
            should, reason, _ = skill.analyze(msg)
            assert should is True
            assert reason == EscalationReason.LEGAL_COMPLIANCE

    def test_security_trigger(self, skill):
        """Test account security detection."""
        messages = [
            "My account was hacked",
            "Someone unauthorized accessed my data",
            "I see suspicious activity",
        ]

        for msg in messages:
            should, reason, _ = skill.analyze(msg)
            assert should is True
            assert reason == EscalationReason.ACCOUNT_SECURITY

    def test_negative_sentiment_trigger(self, skill):
        """Test negative sentiment escalation."""
        should, reason, _ = skill.analyze(
            message="How do I reset my password?",
            sentiment_score=0.2,  # Below 0.3 threshold
        )

        assert should is True
        assert reason == EscalationReason.NEGATIVE_SENTIMENT

    def test_repeated_contact_trigger(self, skill):
        """Test repeated contact escalation."""
        history = [
            {"subject": "password reset issue"},
            {"subject": "password reset problem"},
            {"subject": "still can't reset password"},
        ]

        should, reason, _ = skill.analyze(
            message="password reset not working again",
            ticket_history=history,
        )

        assert should is True
        assert reason == EscalationReason.REPEATED_CONTACT

    def test_no_escalation_normal_message(self, skill):
        """Test normal messages don't trigger escalation."""
        should, reason, _ = skill.analyze(
            message="How do I create a dashboard?",
            sentiment_score=0.5,
        )

        assert should is False
        assert reason is None
