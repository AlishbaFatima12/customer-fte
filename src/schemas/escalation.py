"""Escalation Pydantic schemas.

Models for escalation data validation and serialization.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field


class EscalationReason(str, Enum):
    """Valid escalation reason codes."""

    PRICING_INQUIRY = "pricing_inquiry"
    REFUND_REQUEST = "refund_request"
    LEGAL_COMPLIANCE = "legal_compliance"
    NEGATIVE_SENTIMENT = "negative_sentiment"
    HUMAN_REQUESTED = "human_requested"
    INFORMATION_UNAVAILABLE = "information_unavailable"
    RECURRING_ISSUE = "recurring_issue"
    INAPPROPRIATE_LANGUAGE = "inappropriate_language"


class EscalationUrgency(str, Enum):
    """Escalation urgency levels."""

    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"
    CRITICAL = "critical"


class EscalationContext(BaseModel):
    """Full conversation context for escalation handoff."""

    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    customer_name: Optional[str] = None
    channel: str = Field(..., description="Current channel")
    message_count: int = Field(default=0, description="Messages in conversation")
    sentiment_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    sentiment_trend: Optional[str] = None
    recent_messages: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Recent message history for context"
    )
    topics_discussed: List[str] = Field(default_factory=list)
    ticket_subject: Optional[str] = None
    ticket_category: Optional[str] = None


class EscalationCreate(BaseModel):
    """Schema for creating an escalation."""

    ticket_id: UUID = Field(..., description="Associated ticket")
    conversation_id: Optional[UUID] = Field(None, description="Associated conversation")
    reason: EscalationReason = Field(..., description="Escalation reason code")
    urgency: EscalationUrgency = Field(
        default=EscalationUrgency.NORMAL,
        description="Urgency level"
    )
    context: EscalationContext = Field(..., description="Full conversation context")


class EscalationResponse(BaseModel):
    """Schema for escalation response."""

    id: UUID
    ticket_id: UUID
    conversation_id: Optional[UUID] = None
    reason: str
    urgency: str
    assigned_to: Optional[str] = None
    created_at: datetime
    acknowledged_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    context: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class EscalationAcknowledgment(BaseModel):
    """Acknowledgment message sent to customer on escalation."""

    message: str = Field(
        default="Your request has been escalated to our human support team. "
        "A team member will review your case and respond shortly. "
        "Thank you for your patience.",
        description="Customer acknowledgment message"
    )
    estimated_wait_time: Optional[str] = Field(
        default="within 24 hours",
        description="Estimated response time"
    )


class EscalationUpdate(BaseModel):
    """Schema for updating an escalation."""

    assigned_to: Optional[str] = Field(None, description="Human agent assigned")
    resolution_notes: Optional[str] = Field(None, description="Resolution details")
    resolved: bool = Field(default=False, description="Mark as resolved")
