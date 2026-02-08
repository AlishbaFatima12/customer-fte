"""Customer service for identification and merging.

Implements cross-channel customer identification requirements.
"""

import json
import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from src.database import queries
from src.schemas.customer import (
    CustomerCreate,
    CustomerHistory,
    CustomerResponse,
    CustomerWithIdentifiers,
)

logger = logging.getLogger(__name__)


def _parse_metadata(metadata: Any) -> Dict[str, Any]:
    """Parse metadata from database (may be JSON string or dict)."""
    if metadata is None:
        return {}
    if isinstance(metadata, str):
        try:
            return json.loads(metadata)
        except json.JSONDecodeError:
            return {}
    return metadata


async def find_or_create_by_email(
    email: str,
    name: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> CustomerResponse:
    """
    Find customer by email or create new one.

    Per FR-006: Email is the primary identifier.
    """
    # Try to find existing customer
    record = await queries.get_customer_by_email(email)

    if record:
        return CustomerResponse(
            id=record["id"],
            email=record["email"],
            phone=record["phone"],
            name=record["name"],
            created_at=record["created_at"],
            updated_at=record["updated_at"],
            metadata=_parse_metadata(record["metadata"]),
        )

    # Also check customer_identifiers table
    record = await queries.find_customer_by_identifier(email)
    if record:
        return CustomerResponse(
            id=record["id"],
            email=record["email"],
            phone=record["phone"],
            name=record["name"],
            created_at=record["created_at"],
            updated_at=record["updated_at"],
            metadata=_parse_metadata(record["metadata"]),
        )

    # Create new customer
    record = await queries.create_customer(
        email=email,
        name=name,
        metadata=metadata,
    )

    # Add email as identifier
    await queries.add_customer_identifier(
        customer_id=record["id"],
        identifier_type="email",
        identifier_value=email,
        verified=True,  # Email is verified through usage
    )

    return CustomerResponse(
        id=record["id"],
        email=record["email"],
        phone=record["phone"],
        name=record["name"],
        created_at=record["created_at"],
        updated_at=record["updated_at"],
        metadata=_parse_metadata(record["metadata"]),
    )


async def find_or_create_by_phone(
    phone: str,
    name: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> CustomerResponse:
    """
    Find customer by phone or create new one.

    Per FR-007: Phone numbers are linked to customer records.
    """
    # Normalize phone format
    normalized_phone = normalize_phone(phone)

    # Try to find existing customer by phone
    record = await queries.get_customer_by_phone(normalized_phone)

    if record:
        return CustomerResponse(
            id=record["id"],
            email=record["email"],
            phone=record["phone"],
            name=record["name"],
            created_at=record["created_at"],
            updated_at=record["updated_at"],
            metadata=_parse_metadata(record["metadata"]),
        )

    # Check customer_identifiers table
    record = await queries.find_customer_by_identifier(normalized_phone)
    if record:
        return CustomerResponse(
            id=record["id"],
            email=record["email"],
            phone=record["phone"],
            name=record["name"],
            created_at=record["created_at"],
            updated_at=record["updated_at"],
            metadata=_parse_metadata(record["metadata"]),
        )

    # Create new customer
    record = await queries.create_customer(
        phone=normalized_phone,
        name=name,
        metadata=metadata,
    )

    # Add phone as identifier
    await queries.add_customer_identifier(
        customer_id=record["id"],
        identifier_type="phone",
        identifier_value=normalized_phone,
        verified=False,
    )

    return CustomerResponse(
        id=record["id"],
        email=record["email"],
        phone=record["phone"],
        name=record["name"],
        created_at=record["created_at"],
        updated_at=record["updated_at"],
        metadata=_parse_metadata(record["metadata"]),
    )


async def get_customer_by_id(customer_id: UUID) -> Optional[CustomerResponse]:
    """Get customer by ID."""
    record = await queries.get_customer_by_id(customer_id)
    if not record:
        return None

    return CustomerResponse(
        id=record["id"],
        email=record["email"],
        phone=record["phone"],
        name=record["name"],
        created_at=record["created_at"],
        updated_at=record["updated_at"],
        metadata=_parse_metadata(record["metadata"]),
    )


async def get_customer_history(customer_id: UUID) -> CustomerHistory:
    """
    Get customer interaction history across all channels.

    Per FR-008: System maintains unified customer history across channels.
    """
    customer = await get_customer_by_id(customer_id)
    if not customer:
        raise ValueError(f"Customer not found: {customer_id}")

    # Get all tickets for this customer
    tickets = await queries.get_tickets_by_customer(customer_id)

    # Extract unique channels used
    channels_used = list(set(t["source_channel"] for t in tickets))

    # Calculate total conversations (tickets)
    total_tickets = len(tickets)

    # Get last interaction
    last_interaction = None
    if tickets:
        last_interaction = max(t["updated_at"] for t in tickets)

    # Calculate average sentiment (would need to aggregate from conversations)
    # For now, return None - will be implemented with sentiment service
    avg_sentiment = None

    return CustomerHistory(
        customer=customer,
        total_conversations=total_tickets,  # Approximation
        total_tickets=total_tickets,
        channels_used=channels_used,
        last_interaction_at=last_interaction,
        average_sentiment=avg_sentiment,
    )


async def merge_customers(
    source_customer_id: UUID,
    target_customer_id: UUID,
    merge_reason: str = "explicit_identifier_mention",
) -> CustomerResponse:
    """
    Merge two customer records.

    Per FR-009: Merge only when customer explicitly provides their
    other identifier (e.g., states email in WhatsApp message).
    No automatic merging based on heuristics.
    """
    from src.database.connection import DatabasePool

    logger.info(
        f"Merging customer {source_customer_id} into {target_customer_id}: {merge_reason}"
    )

    async with DatabasePool.acquire() as conn:
        async with conn.transaction():
            # Get both customers
            source = await queries.get_customer_by_id(source_customer_id)
            target = await queries.get_customer_by_id(target_customer_id)

            if not source or not target:
                raise ValueError("One or both customers not found")

            # Update all conversations to target customer
            await conn.execute(
                "UPDATE conversations SET customer_id = $1 WHERE customer_id = $2",
                target_customer_id,
                source_customer_id,
            )

            # Update all tickets to target customer
            await conn.execute(
                "UPDATE tickets SET customer_id = $1 WHERE customer_id = $2",
                target_customer_id,
                source_customer_id,
            )

            # Move all identifiers to target customer
            await conn.execute(
                "UPDATE customer_identifiers SET customer_id = $1 WHERE customer_id = $2",
                target_customer_id,
                source_customer_id,
            )

            # Merge metadata
            merged_metadata = {
                **(target["metadata"] or {}),
                **(source["metadata"] or {}),
                "_merged_from": str(source_customer_id),
                "_merge_reason": merge_reason,
            }

            # Update target with any missing info from source
            await conn.execute(
                """
                UPDATE customers SET
                    email = COALESCE(email, $2),
                    phone = COALESCE(phone, $3),
                    name = COALESCE(name, $4),
                    metadata = $5
                WHERE id = $1
                """,
                target_customer_id,
                source["email"],
                source["phone"],
                source["name"],
                merged_metadata,
            )

            # Delete source customer (cascades to identifiers)
            await conn.execute(
                "DELETE FROM customers WHERE id = $1",
                source_customer_id,
            )

    # Return updated target customer
    return await get_customer_by_id(target_customer_id)


async def link_identifier(
    customer_id: UUID,
    identifier_type: str,
    identifier_value: str,
    verified: bool = False,
) -> bool:
    """
    Link a new identifier to a customer.

    Returns True if linked successfully, False if identifier already exists.
    """
    result = await queries.add_customer_identifier(
        customer_id=customer_id,
        identifier_type=identifier_type,
        identifier_value=identifier_value,
        verified=verified,
    )
    return result is not None


def normalize_phone(phone: str) -> str:
    """Normalize phone number to E.164 format."""
    # Remove common formatting
    cleaned = "".join(c for c in phone if c.isdigit() or c == "+")

    # Ensure starts with +
    if cleaned and not cleaned.startswith("+"):
        cleaned = "+" + cleaned

    return cleaned
