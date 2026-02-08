"""Escalation decision skill for determining when to escalate.

Part of T040: Agent tools for escalation handling.
"""

import logging
import re
from typing import Any, Dict, List, Optional, Tuple

from src.schemas.escalation import EscalationReason

logger = logging.getLogger(__name__)


class EscalationDecisionSkill:
    """
    Skill for determining when and how to escalate to human support.

    Per FR-023: 8 escalation trigger types:
    1. Explicit request for human
    2. Pricing/billing questions
    3. Refund requests
    4. Legal/compliance concerns
    5. Negative sentiment
    6. Account security issues
    7. Complex technical issues
    8. Repeated contact (3+ times same issue)
    """

    # Keywords for each escalation type
    HUMAN_REQUEST_KEYWORDS = [
        "human", "agent", "real person", "speak to someone",
        "talk to someone", "representative", "supervisor", "manager",
        "transfer me", "connect me", "live support", "live chat",
    ]

    PRICING_KEYWORDS = [
        "pricing", "price", "cost", "how much", "quote", "discount",
        "enterprise", "custom plan", "negotiate", "contract",
    ]

    BILLING_KEYWORDS = [
        "billing", "invoice", "charge", "charged", "payment",
        "subscription", "cancel", "downgrade", "upgrade",
    ]

    REFUND_KEYWORDS = [
        "refund", "money back", "reimburse", "credit",
        "charged incorrectly", "wrong charge", "dispute",
    ]

    LEGAL_KEYWORDS = [
        "legal", "lawyer", "attorney", "sue", "lawsuit",
        "gdpr", "hipaa", "compliance", "regulation", "privacy",
        "data protection", "subpoena", "court",
    ]

    SECURITY_KEYWORDS = [
        "hacked", "compromised", "unauthorized", "breach",
        "someone accessed", "suspicious activity", "fraud",
        "stolen", "password stolen", "account takeover",
    ]

    def __init__(self, sentiment_threshold: float = 0.3):
        """
        Initialize escalation decision skill.

        Args:
            sentiment_threshold: Sentiment score below which to escalate
        """
        self.sentiment_threshold = sentiment_threshold

    def analyze(
        self,
        message: str,
        sentiment_score: Optional[float] = None,
        ticket_history: Optional[List[Dict[str, Any]]] = None,
    ) -> Tuple[bool, Optional[EscalationReason], str]:
        """
        Analyze message for escalation triggers.

        Args:
            message: Customer message text
            sentiment_score: Optional pre-computed sentiment score
            ticket_history: Optional list of previous tickets for this customer

        Returns:
            Tuple of (should_escalate, reason, explanation)
        """
        message_lower = message.lower()

        # Check each trigger type in order of priority

        # 1. Explicit human request
        if self._check_keywords(message_lower, self.HUMAN_REQUEST_KEYWORDS):
            return (
                True,
                EscalationReason.HUMAN_REQUESTED,
                "Customer explicitly requested human assistance"
            )

        # 2. Account security
        if self._check_keywords(message_lower, self.SECURITY_KEYWORDS):
            return (
                True,
                EscalationReason.ACCOUNT_SECURITY,
                "Potential security concern detected"
            )

        # 3. Legal/compliance
        if self._check_keywords(message_lower, self.LEGAL_KEYWORDS):
            return (
                True,
                EscalationReason.LEGAL_COMPLIANCE,
                "Legal or compliance matter detected"
            )

        # 4. Refund request
        if self._check_keywords(message_lower, self.REFUND_KEYWORDS):
            return (
                True,
                EscalationReason.REFUND_REQUEST,
                "Refund request detected"
            )

        # 5. Pricing/billing (high priority)
        if self._check_keywords(message_lower, self.PRICING_KEYWORDS):
            return (
                True,
                EscalationReason.PRICING_BILLING,
                "Pricing inquiry requires specialist"
            )

        if self._check_keywords(message_lower, self.BILLING_KEYWORDS):
            return (
                True,
                EscalationReason.PRICING_BILLING,
                "Billing concern detected"
            )

        # 6. Negative sentiment
        if sentiment_score is not None and sentiment_score < self.sentiment_threshold:
            return (
                True,
                EscalationReason.NEGATIVE_SENTIMENT,
                f"Customer sentiment score ({sentiment_score:.2f}) indicates frustration"
            )

        # 7. Repeated contact (same issue 3+ times)
        if ticket_history and self._check_repeated_contact(message, ticket_history):
            return (
                True,
                EscalationReason.REPEATED_CONTACT,
                "Customer has contacted multiple times about similar issue"
            )

        # No escalation needed
        return (False, None, "No escalation triggers detected")

    def _check_keywords(self, message: str, keywords: List[str]) -> bool:
        """Check if message contains any of the keywords."""
        return any(kw in message for kw in keywords)

    def _check_repeated_contact(
        self,
        current_message: str,
        ticket_history: List[Dict[str, Any]],
    ) -> bool:
        """
        Check if customer has contacted about similar issue repeatedly.

        Per FR-023: Escalate after 3+ contacts about same issue.
        """
        if len(ticket_history) < 2:
            return False

        # Simple check: look for similar subject/category
        current_words = set(current_message.lower().split())

        similar_count = 0
        for ticket in ticket_history[-5:]:  # Check last 5 tickets
            ticket_subject = ticket.get("subject", "").lower()
            ticket_words = set(ticket_subject.split())

            # If 50% word overlap, consider similar
            overlap = len(current_words & ticket_words)
            if overlap >= len(current_words) * 0.3:
                similar_count += 1

        return similar_count >= 2  # Current + 2 previous = 3+ total

    def get_escalation_context(
        self,
        message: str,
        reason: EscalationReason,
        customer_id: str,
        ticket_id: str,
        sentiment_score: Optional[float] = None,
        ticket_history: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """
        Build escalation context for human agent.

        Per FR-024: Escalations include full conversation context and summary.
        """
        context = {
            "customer_id": customer_id,
            "ticket_id": ticket_id,
            "reason": reason.value,
            "trigger_message": message,
            "sentiment_score": sentiment_score,
        }

        if ticket_history:
            context["previous_tickets"] = len(ticket_history)
            context["ticket_summary"] = [
                {
                    "id": t.get("id"),
                    "subject": t.get("subject"),
                    "status": t.get("status"),
                    "created_at": str(t.get("created_at")),
                }
                for t in ticket_history[-5:]
            ]

        return context
