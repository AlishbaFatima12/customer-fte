"""Knowledge service for vector search and learning.

Implements knowledge retrieval and continuous learning requirements.
"""

import logging
from typing import Any, Dict, List, Optional
from uuid import UUID

import httpx

from src.config import settings
from src.database import queries

logger = logging.getLogger(__name__)

# OpenAI embedding model
EMBEDDING_MODEL = "text-embedding-ada-002"
EMBEDDING_DIMENSION = 1536


async def generate_embedding(text: str) -> List[float]:
    """
    Generate embedding using OpenAI ada-002 model.

    Returns 1536-dimensional vector.
    """
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.openai.com/v1/embeddings",
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": EMBEDDING_MODEL,
                "input": text,
            },
            timeout=30.0,
        )
        response.raise_for_status()
        data = response.json()
        return data["data"][0]["embedding"]


async def search_knowledge_base(
    query: str,
    limit: int = 5,
    category: Optional[str] = None,
    include_learnings: bool = True,
) -> List[Dict[str, Any]]:
    """
    Search knowledge base using vector similarity.

    Per FR-014: Search product documentation for relevant information.
    Per FR-031: Include learned patterns in search results.
    """
    # Generate query embedding
    query_embedding = await generate_embedding(query)

    # Search main knowledge base
    kb_results = await queries.search_knowledge_base(
        query_embedding=query_embedding,
        limit=limit,
        category=category,
    )

    results = []
    for record in kb_results:
        results.append({
            "id": record["id"],
            "title": record["title"],
            "content": record["content"],
            "category": record["category"],
            "similarity": record["similarity"],
            "source": "knowledge_base",
            "usage_count": record["usage_count"],
            "helpfulness_score": record["helpfulness_score"],
        })

        # Track usage (FR-032)
        await queries.increment_knowledge_usage(record["id"])

    # Also search learned patterns if enabled
    if include_learnings:
        learning_results = await queries.search_learnings(
            query_embedding=query_embedding,
            limit=3,
        )

        for record in learning_results:
            results.append({
                "id": record["id"],
                "title": f"Learned: {record['category'] or 'General'}",
                "content": record["successful_response"],
                "original_query": record["original_query"],
                "category": record["category"],
                "similarity": record["similarity"],
                "source": "learned",
                "satisfaction_score": record["satisfaction_score"],
            })

    # Sort by similarity and return
    results.sort(key=lambda x: x["similarity"], reverse=True)
    return results[:limit]


async def get_by_category(
    category: str,
    limit: int = 20,
) -> List[Dict[str, Any]]:
    """Get knowledge base entries by category."""
    from src.database.connection import DatabasePool

    records = await DatabasePool.fetch(
        """
        SELECT id, title, content, category, subcategory, tags,
               usage_count, helpfulness_score
        FROM knowledge_base
        WHERE category = $1 AND is_active = TRUE
        ORDER BY usage_count DESC
        LIMIT $2
        """,
        category,
        limit,
    )

    return [
        {
            "id": r["id"],
            "title": r["title"],
            "content": r["content"],
            "category": r["category"],
            "subcategory": r["subcategory"],
            "tags": r["tags"],
            "usage_count": r["usage_count"],
            "helpfulness_score": r["helpfulness_score"],
        }
        for r in records
    ]


async def insert_knowledge_entry(
    title: str,
    content: str,
    category: Optional[str] = None,
    subcategory: Optional[str] = None,
    tags: Optional[List[str]] = None,
    generate_embedding_flag: bool = True,
) -> UUID:
    """
    Insert a new knowledge base entry.

    Optionally generates embedding if flag is set.
    """
    embedding = None
    if generate_embedding_flag:
        # Generate embedding from title + content
        embedding_text = f"{title}\n\n{content}"
        embedding = await generate_embedding(embedding_text)

    record = await queries.insert_knowledge_entry(
        title=title,
        content=content,
        category=category,
        subcategory=subcategory,
        tags=tags,
        embedding=embedding,
    )

    return record["id"]


async def store_learning(
    ticket_id: UUID,
    original_query: str,
    successful_response: str,
    category: Optional[str] = None,
    channel: Optional[str] = None,
    satisfaction_score: int = 5,
) -> UUID:
    """
    Store a successful resolution for future learning.

    Per FR-030: Store successful query-response pairs from
    highly-rated resolutions (4+ satisfaction).
    """
    if satisfaction_score < 4:
        raise ValueError("Satisfaction score must be 4+ for learning storage")

    # Generate embedding from original query
    embedding = await generate_embedding(original_query)

    record = await queries.insert_learning(
        ticket_id=ticket_id,
        original_query=original_query,
        successful_response=successful_response,
        embedding=embedding,
        category=category,
        channel=channel,
        satisfaction_score=satisfaction_score,
    )

    logger.info(f"Stored learning from ticket {ticket_id}")
    return record["id"]


async def update_helpfulness_score(
    entry_id: UUID,
    satisfaction_score: int,
) -> None:
    """
    Update helpfulness score based on ticket satisfaction.

    Per FR-032: Track knowledge base entry effectiveness.
    """
    from src.database.connection import DatabasePool

    # Use exponential moving average for helpfulness score
    await DatabasePool.execute(
        """
        UPDATE knowledge_base
        SET helpfulness_score = COALESCE(
            helpfulness_score * 0.9 + $2::decimal * 0.1,
            $2::decimal / 5.0
        )
        WHERE id = $1
        """,
        entry_id,
        satisfaction_score,
    )


async def seed_from_docs(docs_content: str) -> int:
    """
    Seed knowledge base from product documentation.

    Parses markdown content into entries and generates embeddings.
    Returns count of entries created.
    """
    # Simple parsing: split by ## headers
    sections = docs_content.split("\n## ")
    count = 0

    for section in sections:
        if not section.strip():
            continue

        lines = section.strip().split("\n")
        title = lines[0].strip("# ")
        content = "\n".join(lines[1:]).strip()

        if not content:
            continue

        # Extract category from title or content
        category = "general"
        title_lower = title.lower()
        if "api" in title_lower:
            category = "technical"
        elif "pricing" in title_lower or "billing" in title_lower:
            category = "billing"
        elif "feature" in title_lower or "getting started" in title_lower:
            category = "features"
        elif "troubleshoot" in title_lower or "error" in title_lower:
            category = "troubleshooting"

        await insert_knowledge_entry(
            title=title,
            content=content,
            category=category,
            generate_embedding_flag=True,
        )
        count += 1

    logger.info(f"Seeded {count} knowledge base entries")
    return count
