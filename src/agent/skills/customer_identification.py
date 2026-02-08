"""Customer identification skill for cross-channel recognition.

Part of T040: Agent tools for customer identification.
"""

import logging
import re
from typing import Any, Dict, Optional, Tuple
from uuid import UUID

from src.services import customer_service
from src.schemas.customer import CustomerResponse

logger = logging.getLogger(__name__)


class CustomerIdentificationSkill:
    """
    Skill for identifying and unifying customers across channels.

    Per FR-006: Email is primary identifier
    Per FR-007: Phone numbers linked to records
    Per FR-008: Unified history across channels
    Per FR-009: Merge only on explicit identifier mention
    """

    # Patterns for extracting identifiers from messages
    EMAIL_PATTERN = re.compile(
        r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    )
    PHONE_PATTERN = re.compile(
        r'(?:\+?1[-.\s]?)?\(?[0-9]{3}\)?[-.\s]?[0-9]{3}[-.\s]?[0-9]{4}'
    )

    async def identify(
        self,
        channel: str,
        sender_id: str,
        message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Tuple[CustomerResponse, bool]:
        """
        Identify customer from channel-specific identifier.

        Args:
            channel: Source channel (email, whatsapp, web_form)
            sender_id: Channel-specific identifier (email or phone)
            message: Optional message content for identifier extraction
            metadata: Optional additional metadata

        Returns:
            Tuple of (CustomerResponse, is_new_customer)
        """
        is_new = False

        if channel == "email" or channel == "web_form":
            # Email-based identification
            customer = await customer_service.find_or_create_by_email(
                email=sender_id,
                metadata=metadata,
            )
        elif channel == "whatsapp":
            # Phone-based identification
            customer = await customer_service.find_or_create_by_phone(
                phone=sender_id,
                metadata=metadata,
            )
        else:
            # Default to email
            customer = await customer_service.find_or_create_by_email(
                email=sender_id,
                metadata=metadata,
            )

        logger.info(f"Identified customer {customer.id} from {channel}")

        return customer, is_new

    async def check_for_merge_opportunity(
        self,
        customer: CustomerResponse,
        message: str,
        current_channel: str,
    ) -> Optional[Tuple[UUID, str]]:
        """
        Check if customer mentions another identifier that should be linked.

        Per FR-009: Only merge when customer explicitly provides identifier.

        Args:
            customer: Current customer record
            message: Message content to scan
            current_channel: Current channel type

        Returns:
            Tuple of (other_customer_id, identifier) if merge candidate found
        """
        # Look for email mentions in non-email channels
        if current_channel == "whatsapp":
            emails = self.EMAIL_PATTERN.findall(message)
            for email in emails:
                email = email.lower()
                # Check if this email belongs to a different customer
                other = await customer_service.find_or_create_by_email(email)
                if other and other.id != customer.id:
                    logger.info(
                        f"Merge opportunity: Customer {customer.id} mentioned "
                        f"email {email} belonging to {other.id}"
                    )
                    return (other.id, email)

        # Look for phone mentions in email channels
        elif current_channel in ("email", "web_form"):
            phones = self.PHONE_PATTERN.findall(message)
            for phone in phones:
                # Normalize and check
                normalized = customer_service.normalize_phone(phone)
                other = await customer_service.find_or_create_by_phone(normalized)
                if other and other.id != customer.id:
                    logger.info(
                        f"Merge opportunity: Customer {customer.id} mentioned "
                        f"phone {normalized} belonging to {other.id}"
                    )
                    return (other.id, normalized)

        return None

    async def merge_if_confirmed(
        self,
        source_id: UUID,
        target_id: UUID,
        reason: str = "explicit_identifier_mention",
    ) -> Optional[CustomerResponse]:
        """
        Merge two customer records after confirmation.

        Per FR-009: Merge preserves all history from both records.

        Args:
            source_id: Customer to merge from (will be deleted)
            target_id: Customer to merge into (will be preserved)
            reason: Reason for the merge

        Returns:
            Merged customer record
        """
        try:
            merged = await customer_service.merge_customers(
                source_customer_id=source_id,
                target_customer_id=target_id,
                merge_reason=reason,
            )
            logger.info(f"Merged customer {source_id} into {target_id}")
            return merged
        except Exception as e:
            logger.error(f"Failed to merge customers: {e}")
            return None

    async def get_customer_context(
        self,
        customer_id: UUID,
    ) -> Dict[str, Any]:
        """
        Get full customer context for agent.

        Per FR-008: Include unified history across all channels.
        """
        history = await customer_service.get_customer_history(customer_id)

        return {
            "customer_id": str(customer_id),
            "email": history.customer.email,
            "phone": history.customer.phone,
            "name": history.customer.name,
            "total_conversations": history.total_conversations,
            "total_tickets": history.total_tickets,
            "channels_used": history.channels_used,
            "last_interaction": str(history.last_interaction_at) if history.last_interaction_at else None,
            "average_sentiment": history.average_sentiment,
        }
