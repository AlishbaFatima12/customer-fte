"""Message Pydantic schemas.

Models for message data validation and serialization.
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class MessageDirection(str, Enum):
    """Message direction."""

    INBOUND = "inbound"
    OUTBOUND = "outbound"


class MessageRole(str, Enum):
    """Message sender role."""

    CUSTOMER = "customer"
    AGENT = "agent"
    SYSTEM = "system"


class DeliveryStatus(str, Enum):
    """Message delivery status."""

    PENDING = "pending"
    SENT = "sent"
    DELIVERED = "delivered"
    READ = "read"
    FAILED = "failed"


class MessageCreate(BaseModel):
    """Schema for creating a new message."""

    conversation_id: UUID = Field(..., description="Parent conversation")
    channel: str = Field(..., description="Channel: email, whatsapp, web_form")
    direction: MessageDirection = Field(..., description="Inbound or outbound")
    role: MessageRole = Field(..., description="Sender role")
    content: str = Field(..., min_length=1, description="Message content")
    content_formatted: Optional[str] = Field(None, description="Channel-formatted version")
    sentiment_score: Optional[float] = Field(None, ge=0.0, le=1.0, description="Sentiment 0-1")
    channel_message_id: Optional[str] = Field(None, description="External ID (Gmail/Twilio)")
    tool_calls: List[Dict[str, Any]] = Field(default_factory=list, description="Agent tool calls")

    @field_validator("channel")
    @classmethod
    def validate_channel(cls, v: str) -> str:
        """Ensure channel is valid."""
        valid_channels = {"email", "whatsapp", "web_form"}
        if v.lower() not in valid_channels:
            raise ValueError(f"channel must be one of: {valid_channels}")
        return v.lower()


class MessageResponse(BaseModel):
    """Schema for message response."""

    id: UUID
    conversation_id: UUID
    channel: str
    direction: str
    role: str
    content: str
    content_formatted: Optional[str] = None
    created_at: datetime
    tokens_used: Optional[int] = None
    latency_ms: Optional[int] = None
    sentiment_score: Optional[float] = None
    delivery_status: str
    error_message: Optional[str] = None

    class Config:
        from_attributes = True


class MessageSummary(BaseModel):
    """Abbreviated message for ticket detail views."""

    role: str = Field(..., description="Sender role: customer, agent, system")
    content: str = Field(..., description="Message content")
    channel: str = Field(..., description="Channel used")
    created_at: datetime = Field(..., description="Message timestamp")

    class Config:
        from_attributes = True


class ConversationCreate(BaseModel):
    """Schema for creating a new conversation."""

    customer_id: UUID = Field(..., description="Owner customer")
    initial_channel: str = Field(..., description="First contact channel")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional data")

    @field_validator("initial_channel")
    @classmethod
    def validate_channel(cls, v: str) -> str:
        """Ensure channel is valid."""
        valid_channels = {"email", "whatsapp", "web_form"}
        if v.lower() not in valid_channels:
            raise ValueError(f"initial_channel must be one of: {valid_channels}")
        return v.lower()


class ConversationResponse(BaseModel):
    """Schema for conversation response."""

    id: UUID
    customer_id: UUID
    initial_channel: str
    current_channel: Optional[str] = None
    started_at: datetime
    ended_at: Optional[datetime] = None
    status: str
    sentiment_score: Optional[float] = None
    sentiment_trend: Optional[str] = None
    resolution_type: Optional[str] = None
    topics_discussed: List[str] = Field(default_factory=list)

    class Config:
        from_attributes = True
