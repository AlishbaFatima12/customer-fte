"""Knowledge retrieval skill for vector search.

T038: Search knowledge base using pgvector similarity.
"""

import logging
from typing import Any, Dict, List, Optional

from src.services import knowledge_service

logger = logging.getLogger(__name__)


class KnowledgeRetrievalSkill:
    """
    Skill for retrieving relevant knowledge from the vector database.

    Per FR-014: Search product documentation for relevant information.
    Per FR-031: Include learned patterns in search results.
    Per FR-032: Track knowledge base entry effectiveness.
    """

    def __init__(self, top_k: int = 5, similarity_threshold: float = 0.7):
        """
        Initialize knowledge retrieval skill.

        Args:
            top_k: Number of results to return
            similarity_threshold: Minimum similarity score to include
        """
        self.top_k = top_k
        self.similarity_threshold = similarity_threshold

    async def search(
        self,
        query: str,
        category: Optional[str] = None,
        include_learnings: bool = True,
    ) -> List[Dict[str, Any]]:
        """
        Search knowledge base for relevant information.

        Args:
            query: Search query text
            category: Optional category filter
            include_learnings: Whether to include learned patterns

        Returns:
            List of relevant knowledge entries with similarity scores
        """
        results = await knowledge_service.search_knowledge_base(
            query=query,
            limit=self.top_k,
            category=category,
            include_learnings=include_learnings,
        )

        # Filter by threshold
        filtered = [
            r for r in results
            if r.get("similarity", 0) >= self.similarity_threshold
        ]

        logger.info(
            f"Knowledge search for '{query[:50]}...' returned {len(filtered)} results"
        )

        return filtered

    async def get_context_for_response(
        self,
        query: str,
        category: Optional[str] = None,
    ) -> str:
        """
        Get formatted context string for agent response generation.

        Returns a formatted string with relevant knowledge base content
        that can be included in the agent's context.
        """
        results = await self.search(query, category)

        if not results:
            return "No relevant documentation found. Please provide general guidance."

        context_parts = ["Relevant documentation:"]

        for i, result in enumerate(results, 1):
            source = result.get("source", "knowledge_base")
            title = result.get("title", "Untitled")
            content = result.get("content", "")
            similarity = result.get("similarity", 0)

            # Truncate long content
            if len(content) > 500:
                content = content[:500] + "..."

            context_parts.append(
                f"\n[{i}] {title} (relevance: {similarity:.0%})\n{content}"
            )

            if source == "learned":
                context_parts.append("(From previous successful resolution)")

        return "\n".join(context_parts)

    async def find_similar_resolved_tickets(
        self,
        query: str,
        limit: int = 3,
    ) -> List[Dict[str, Any]]:
        """
        Find similar tickets that were successfully resolved.

        Per FR-031: Use learned patterns from highly-rated resolutions.
        """
        results = await knowledge_service.search_knowledge_base(
            query=query,
            limit=limit,
            include_learnings=True,
        )

        # Filter to only learned patterns
        return [r for r in results if r.get("source") == "learned"]


class KnowledgeRetriever:
    """Alias for KnowledgeRetrievalSkill for compatibility."""

    def __init__(self, top_k: int = 5, similarity_threshold: float = 0.7):
        self._skill = KnowledgeRetrievalSkill(top_k, similarity_threshold)

    async def search(
        self,
        query: str,
        category: Optional[str] = None,
        include_learnings: bool = True,
    ) -> List[Dict[str, Any]]:
        return await self._skill.search(query, category, include_learnings)

    async def get_context_for_response(
        self,
        query: str,
        category: Optional[str] = None,
    ) -> str:
        return await self._skill.get_context_for_response(query, category)
