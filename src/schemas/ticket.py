"""Ticket Pydantic schemas.

Models for support ticket data validation and serialization.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from .message import MessageSummary


class TicketStatus(str, Enum):
    """Valid ticket statuses."""

    OPEN = "open"
    IN_PROGRESS = "in_progress"
    PENDING = "pending"
    RESOLVED = "resolved"
    ESCALATED = "escalated"
    CLOSED = "closed"


class TicketPriority(str, Enum):
    """Valid ticket priorities."""

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class TicketCategory(str, Enum):
    """Valid ticket categories."""

    GENERAL = "general"
    TECHNICAL = "technical"
    BILLING = "billing"
    FEEDBACK = "feedback"
    BUG_REPORT = "bug_report"


class TicketCreate(BaseModel):
    """Schema for creating a new ticket."""

    customer_id: UUID = Field(..., description="Associated customer")
    conversation_id: Optional[UUID] = Field(None, description="Associated conversation")
    source_channel: str = Field(..., description="Channel ticket was created from")
    subject: Optional[str] = Field(None, max_length=500, description="Ticket subject")
    category: Optional[TicketCategory] = Field(None, description="Ticket category")
    priority: TicketPriority = Field(
        default=TicketPriority.MEDIUM, description="Ticket priority"
    )
    tags: List[str] = Field(default_factory=list, description="Ticket tags")

    @field_validator("source_channel")
    @classmethod
    def validate_source_channel(cls, v: str) -> str:
        """Ensure source channel is valid."""
        valid_channels = {"email", "whatsapp", "web_form"}
        if v.lower() not in valid_channels:
            raise ValueError(f"source_channel must be one of: {valid_channels}")
        return v.lower()


class TicketResponse(BaseModel):
    """Schema for ticket response."""

    id: UUID
    conversation_id: Optional[UUID] = None
    customer_id: UUID
    source_channel: str
    subject: Optional[str] = None
    category: Optional[str] = None
    priority: str
    status: str
    created_at: datetime
    updated_at: datetime
    first_response_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    satisfaction_score: Optional[int] = None
    tags: List[str] = Field(default_factory=list)

    class Config:
        from_attributes = True


class TicketDetail(TicketResponse):
    """Detailed ticket view with conversation history."""

    resolution_notes: Optional[str] = None
    messages: List[MessageSummary] = Field(default_factory=list)


class TicketStatusUpdate(BaseModel):
    """Schema for updating ticket status."""

    status: TicketStatus = Field(..., description="New ticket status")
    resolution_notes: Optional[str] = Field(None, description="Resolution details")
    satisfaction_score: Optional[int] = Field(
        None, ge=1, le=5, description="Customer satisfaction rating (1-5)"
    )


class TicketCreatedResponse(BaseModel):
    """Response after creating a ticket via web form."""

    success: bool = True
    ticket_id: UUID
    status: str = "open"
    message: str = Field(
        ...,
        description="Confirmation message with ticket ID",
        examples=["Your support request has been received. Ticket ID: abc-123"],
    )


class SupportFormSubmission(BaseModel):
    """Schema for web form support request submission."""

    email: str = Field(..., description="Customer email address")
    message: str = Field(..., min_length=10, max_length=10000, description="Support request message")
    name: Optional[str] = Field(None, max_length=200, description="Customer name")
    subject: Optional[str] = Field(None, max_length=500, description="Request subject")
    category: Optional[str] = Field(None, description="Issue category")
    priority: Optional[str] = Field(None, description="Request priority")

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        """Validate email format."""
        import re
        email_regex = re.compile(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$")
        if not email_regex.match(v.strip()):
            raise ValueError("Invalid email format")
        return v.strip().lower()

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: Optional[str]) -> Optional[str]:
        """Validate category if provided."""
        if v is None:
            return None
        valid = [c.value for c in TicketCategory]
        if v.lower() not in valid:
            return None  # Ignore invalid, don't fail
        return v.lower()

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: Optional[str]) -> Optional[str]:
        """Validate priority if provided."""
        if v is None:
            return "medium"
        valid = [p.value for p in TicketPriority]
        if v.lower() not in valid:
            return "medium"
        return v.lower()
