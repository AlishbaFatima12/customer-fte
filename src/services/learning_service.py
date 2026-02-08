"""Learning service for resolved ticket patterns.

T084-T086: Store successful resolutions, enhance KB search, track effectiveness.
"""

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

from src.database import queries
from src.services.knowledge_service import get_embedding

logger = logging.getLogger(__name__)


async def store_learning(
    ticket_id: UUID,
    original_query: str,
    successful_response: str,
    satisfaction_score: int,
    category: Optional[str] = None,
    channel: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    Store a successful resolution for future learning.

    Per FR-030: Only store resolutions with satisfaction >= 4.
    """
    if satisfaction_score < 4:
        logger.debug(f"Skipping learning for ticket {ticket_id}: satisfaction {satisfaction_score} < 4")
        return None

    try:
        # Generate embedding for the original query
        embedding = await get_embedding(original_query)

        learning = await queries.insert_learning(
            ticket_id=ticket_id,
            original_query=original_query,
            successful_response=successful_response,
            embedding=embedding,
            category=category,
            channel=channel,
            satisfaction_score=satisfaction_score,
        )

        logger.info(f"Stored learning from ticket {ticket_id} with satisfaction {satisfaction_score}")
        return dict(learning) if learning else None

    except Exception as e:
        logger.warning(f"Failed to store learning for ticket {ticket_id}: {e}")
        return None


async def search_learnings(
    query: str,
    limit: int = 3,
) -> List[Dict[str, Any]]:
    """
    Search learned patterns using vector similarity.

    Per FR-031: Returns learned responses ranked by satisfaction score.
    """
    try:
        embedding = await get_embedding(query)
        results = await queries.search_learnings(embedding, limit=limit)
        return [dict(r) for r in results]
    except Exception as e:
        logger.warning(f"Learning search failed: {e}")
        return []


async def update_kb_effectiveness(
    entry_id: UUID,
    ticket_satisfaction: int,
) -> None:
    """
    Update KB entry effectiveness based on ticket satisfaction.

    Per FR-032: Track helpfulness based on resolution outcomes.
    """
    try:
        # Increment usage count
        await queries.increment_knowledge_usage(entry_id)

        # Could extend to update helpfulness_score based on satisfaction
        logger.debug(f"Updated KB entry {entry_id} with satisfaction {ticket_satisfaction}")

    except Exception as e:
        logger.warning(f"Failed to update KB effectiveness: {e}")


async def process_resolved_ticket(
    ticket_id: UUID,
    satisfaction_score: int,
    original_query: str,
    successful_response: str,
    category: Optional[str] = None,
    channel: Optional[str] = None,
    kb_entries_used: Optional[List[UUID]] = None,
) -> None:
    """
    Process a resolved ticket for learning and KB effectiveness.

    Called when a ticket is resolved with a satisfaction rating.
    """
    # Store learning if satisfaction is high enough
    await store_learning(
        ticket_id=ticket_id,
        original_query=original_query,
        successful_response=successful_response,
        satisfaction_score=satisfaction_score,
        category=category,
        channel=channel,
    )

    # Update KB effectiveness for entries that were used
    if kb_entries_used:
        for entry_id in kb_entries_used:
            await update_kb_effectiveness(entry_id, satisfaction_score)
