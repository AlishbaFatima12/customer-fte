"""Customer Pydantic schemas.

Models for customer data validation and serialization.
"""

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator


class CustomerIdentifier(BaseModel):
    """Customer identifier for cross-channel linking."""

    identifier_type: str = Field(..., description="Type: email, phone, whatsapp")
    identifier_value: str = Field(..., description="The actual identifier value")
    verified: bool = Field(default=False, description="Whether identity is confirmed")

    @field_validator("identifier_type")
    @classmethod
    def validate_identifier_type(cls, v: str) -> str:
        """Ensure identifier type is valid."""
        valid_types = {"email", "phone", "whatsapp"}
        if v.lower() not in valid_types:
            raise ValueError(f"identifier_type must be one of: {valid_types}")
        return v.lower()


class CustomerCreate(BaseModel):
    """Schema for creating a new customer."""

    email: Optional[EmailStr] = Field(None, description="Customer email (primary ID)")
    phone: Optional[str] = Field(None, description="Phone number (E.164 format)")
    name: Optional[str] = Field(None, max_length=255, description="Customer name")
    metadata: Dict[str, Any] = Field(default_factory=dict, description="Additional data")

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: Optional[str]) -> Optional[str]:
        """Normalize phone to E.164 format."""
        if v is None:
            return v
        # Remove common formatting
        cleaned = "".join(c for c in v if c.isdigit() or c == "+")
        if cleaned and not cleaned.startswith("+"):
            cleaned = "+" + cleaned
        return cleaned


class CustomerResponse(BaseModel):
    """Schema for customer response."""

    id: UUID
    email: Optional[str] = None
    phone: Optional[str] = None
    name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        from_attributes = True


class CustomerWithIdentifiers(CustomerResponse):
    """Customer with all linked identifiers."""

    identifiers: List[CustomerIdentifier] = Field(default_factory=list)


class CustomerMergeRequest(BaseModel):
    """Request to merge two customer records.

    Used when customer explicitly provides their other identifier
    (e.g., states email in WhatsApp message per FR-009).
    """

    source_customer_id: UUID = Field(..., description="Customer to merge from")
    target_customer_id: UUID = Field(..., description="Customer to merge into")
    merge_reason: str = Field(
        default="explicit_identifier_mention",
        description="Reason for merge (e.g., explicit_identifier_mention)"
    )


class CustomerHistory(BaseModel):
    """Customer interaction history across all channels."""

    customer: CustomerResponse
    total_conversations: int = 0
    total_tickets: int = 0
    channels_used: List[str] = Field(default_factory=list)
    last_interaction_at: Optional[datetime] = None
    average_sentiment: Optional[float] = None
