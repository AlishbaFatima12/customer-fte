"""Database query functions.

CRUD operations for all entities with vector similarity search.
"""

import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from uuid import UUID

from asyncpg import Record

from .connection import DatabasePool


def _json_encode(data: Optional[Dict[str, Any]]) -> Optional[str]:
    """Encode dict to JSON string for JSONB columns."""
    if data is None:
        return None
    return json.dumps(data)


# =============================================================================
# Customers
# =============================================================================

async def create_customer(
    email: Optional[str] = None,
    phone: Optional[str] = None,
    name: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> Record:
    """Create a new customer."""
    return await DatabasePool.fetchrow(
        """
        INSERT INTO customers (email, phone, name, metadata)
        VALUES ($1, $2, $3, $4::jsonb)
        RETURNING *
        """,
        email,
        phone,
        name,
        _json_encode(metadata or {}),
    )


async def get_customer_by_id(customer_id: UUID) -> Optional[Record]:
    """Get customer by ID."""
    return await DatabasePool.fetchrow(
        "SELECT * FROM customers WHERE id = $1",
        customer_id,
    )


async def get_customer_by_email(email: str) -> Optional[Record]:
    """Get customer by email."""
    return await DatabasePool.fetchrow(
        "SELECT * FROM customers WHERE email = $1",
        email,
    )


async def get_customer_by_phone(phone: str) -> Optional[Record]:
    """Get customer by phone."""
    return await DatabasePool.fetchrow(
        "SELECT * FROM customers WHERE phone = $1",
        phone,
    )


async def find_customer_by_identifier(identifier_value: str) -> Optional[Record]:
    """Find customer by any identifier (email, phone, whatsapp)."""
    return await DatabasePool.fetchrow(
        """
        SELECT c.* FROM customers c
        JOIN customer_identifiers ci ON c.id = ci.customer_id
        WHERE ci.identifier_value = $1
        """,
        identifier_value,
    )


async def add_customer_identifier(
    customer_id: UUID,
    identifier_type: str,
    identifier_value: str,
    verified: bool = False,
) -> Record:
    """Add an identifier to a customer."""
    return await DatabasePool.fetchrow(
        """
        INSERT INTO customer_identifiers (customer_id, identifier_type, identifier_value, verified)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (identifier_type, identifier_value) DO NOTHING
        RETURNING *
        """,
        customer_id,
        identifier_type,
        identifier_value,
        verified,
    )


# =============================================================================
# Tickets
# =============================================================================

async def create_ticket(
    customer_id: UUID,
    source_channel: str,
    conversation_id: Optional[UUID] = None,
    subject: Optional[str] = None,
    category: Optional[str] = None,
    priority: str = "medium",
    tags: Optional[List[str]] = None,
) -> Record:
    """Create a new ticket."""
    return await DatabasePool.fetchrow(
        """
        INSERT INTO tickets (customer_id, conversation_id, source_channel, subject, category, priority, tags)
        VALUES ($1, $2, $3, $4, $5, $6, $7)
        RETURNING *
        """,
        customer_id,
        conversation_id,
        source_channel,
        subject,
        category,
        priority,
        tags or [],
    )


async def get_ticket_by_id(ticket_id: UUID) -> Optional[Record]:
    """Get ticket by ID."""
    return await DatabasePool.fetchrow(
        "SELECT * FROM tickets WHERE id = $1",
        ticket_id,
    )


async def update_ticket_status(
    ticket_id: UUID,
    status: str,
    resolution_notes: Optional[str] = None,
    satisfaction_score: Optional[int] = None,
) -> Optional[Record]:
    """Update ticket status."""
    updates = ["status = $2", "updated_at = NOW()"]
    params: List[Any] = [ticket_id, status]
    param_idx = 3

    if resolution_notes:
        updates.append(f"resolution_notes = ${param_idx}")
        params.append(resolution_notes)
        param_idx += 1

    if satisfaction_score:
        updates.append(f"satisfaction_score = ${param_idx}")
        params.append(satisfaction_score)
        param_idx += 1

    if status == "resolved":
        updates.append("resolved_at = NOW()")

    query = f"UPDATE tickets SET {', '.join(updates)} WHERE id = $1 RETURNING *"
    return await DatabasePool.fetchrow(query, *params)


async def get_tickets_by_customer(customer_id: UUID, limit: int = 50) -> List[Record]:
    """Get tickets for a customer."""
    return await DatabasePool.fetch(
        "SELECT * FROM tickets WHERE customer_id = $1 ORDER BY created_at DESC LIMIT $2",
        customer_id,
        limit,
    )


async def close_abandoned_tickets(inactivity_hours: int = 24) -> int:
    """Close tickets with no activity for specified hours (FR-013a)."""
    cutoff = datetime.utcnow() - timedelta(hours=inactivity_hours)
    result = await DatabasePool.execute(
        """
        UPDATE tickets
        SET status = 'closed', resolution_notes = 'Closed due to inactivity', updated_at = NOW()
        WHERE status IN ('open', 'in_progress', 'pending')
        AND updated_at < $1
        """,
        cutoff,
    )
    # Extract count from result like "UPDATE 5"
    return int(result.split()[-1]) if result else 0


# =============================================================================
# Conversations
# =============================================================================

async def create_conversation(
    customer_id: UUID,
    channel: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> Record:
    """Create a new conversation."""
    return await DatabasePool.fetchrow(
        """
        INSERT INTO conversations (customer_id, initial_channel, current_channel, metadata)
        VALUES ($1, $2, $2, $3::jsonb)
        RETURNING *
        """,
        customer_id,
        channel,
        _json_encode(metadata or {}),
    )


async def get_conversation_by_id(conversation_id: UUID) -> Optional[Record]:
    """Get conversation by ID."""
    return await DatabasePool.fetchrow(
        "SELECT * FROM conversations WHERE id = $1",
        conversation_id,
    )


async def update_conversation_sentiment(
    conversation_id: UUID,
    sentiment_score: float,
    sentiment_trend: str,
) -> Optional[Record]:
    """Update conversation sentiment."""
    return await DatabasePool.fetchrow(
        """
        UPDATE conversations
        SET sentiment_score = $2, sentiment_trend = $3
        WHERE id = $1
        RETURNING *
        """,
        conversation_id,
        sentiment_score,
        sentiment_trend,
    )


# =============================================================================
# Messages
# =============================================================================

async def create_message(
    conversation_id: UUID,
    channel: str,
    direction: str,
    role: str,
    content: str,
    content_formatted: Optional[str] = None,
    sentiment_score: Optional[float] = None,
    channel_message_id: Optional[str] = None,
    tool_calls: Optional[List[Dict[str, Any]]] = None,
) -> Record:
    """Create a new message."""
    return await DatabasePool.fetchrow(
        """
        INSERT INTO messages (
            conversation_id, channel, direction, role, content,
            content_formatted, sentiment_score, channel_message_id, tool_calls
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb)
        RETURNING *
        """,
        conversation_id,
        channel,
        direction,
        role,
        content,
        content_formatted,
        sentiment_score,
        channel_message_id,
        _json_encode(tool_calls or []),
    )


async def get_messages_by_conversation(
    conversation_id: UUID,
    limit: int = 100,
) -> List[Record]:
    """Get messages for a conversation."""
    return await DatabasePool.fetch(
        """
        SELECT * FROM messages
        WHERE conversation_id = $1
        ORDER BY created_at ASC
        LIMIT $2
        """,
        conversation_id,
        limit,
    )


async def update_message_delivery_status(
    message_id: UUID,
    status: str,
    error_message: Optional[str] = None,
) -> Optional[Record]:
    """Update message delivery status."""
    return await DatabasePool.fetchrow(
        """
        UPDATE messages
        SET delivery_status = $2, error_message = $3
        WHERE id = $1
        RETURNING *
        """,
        message_id,
        status,
        error_message,
    )


# =============================================================================
# Escalations
# =============================================================================

async def create_escalation(
    ticket_id: UUID,
    reason: str,
    context: Dict[str, Any],
    conversation_id: Optional[UUID] = None,
    urgency: str = "normal",
) -> Record:
    """Create an escalation record."""
    return await DatabasePool.fetchrow(
        """
        INSERT INTO escalations (ticket_id, conversation_id, reason, urgency, context)
        VALUES ($1, $2, $3, $4, $5)
        RETURNING *
        """,
        ticket_id,
        conversation_id,
        reason,
        urgency,
        context,
    )


# =============================================================================
# Knowledge Base
# =============================================================================

async def search_knowledge_base(
    query_embedding: List[float],
    limit: int = 5,
    category: Optional[str] = None,
) -> List[Record]:
    """Search knowledge base using vector similarity."""
    # Convert embedding list to PostgreSQL vector string format
    embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"

    if category:
        return await DatabasePool.fetch(
            """
            SELECT *, 1 - (embedding <=> $1::vector) as similarity
            FROM knowledge_base
            WHERE is_active = TRUE AND category = $2
            ORDER BY embedding <=> $1::vector
            LIMIT $3
            """,
            embedding_str,
            category,
            limit,
        )
    else:
        return await DatabasePool.fetch(
            """
            SELECT *, 1 - (embedding <=> $1::vector) as similarity
            FROM knowledge_base
            WHERE is_active = TRUE
            ORDER BY embedding <=> $1::vector
            LIMIT $2
            """,
            embedding_str,
            limit,
        )


async def increment_knowledge_usage(entry_id: UUID) -> None:
    """Increment usage count for a knowledge base entry."""
    await DatabasePool.execute(
        "UPDATE knowledge_base SET usage_count = usage_count + 1 WHERE id = $1",
        entry_id,
    )


async def insert_knowledge_entry(
    title: str,
    content: str,
    category: Optional[str] = None,
    subcategory: Optional[str] = None,
    tags: Optional[List[str]] = None,
    embedding: Optional[List[float]] = None,
) -> Record:
    """Insert a new knowledge base entry."""
    # Convert embedding list to PostgreSQL vector string format
    embedding_str = None
    if embedding:
        embedding_str = "[" + ",".join(str(x) for x in embedding) + "]"

    return await DatabasePool.fetchrow(
        """
        INSERT INTO knowledge_base (title, content, category, subcategory, tags, embedding)
        VALUES ($1, $2, $3, $4, $5, $6::vector)
        RETURNING *
        """,
        title,
        content,
        category,
        subcategory,
        tags or [],
        embedding_str,
    )


# =============================================================================
# Resolved Ticket Learnings
# =============================================================================

async def search_learnings(
    query_embedding: List[float],
    limit: int = 3,
) -> List[Record]:
    """Search learned patterns using vector similarity."""
    # Convert embedding list to PostgreSQL vector string format
    embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"

    return await DatabasePool.fetch(
        """
        SELECT *, 1 - (embedding <=> $1::vector) as similarity
        FROM resolved_ticket_learnings
        ORDER BY embedding <=> $1::vector
        LIMIT $2
        """,
        embedding_str,
        limit,
    )


async def insert_learning(
    ticket_id: UUID,
    original_query: str,
    successful_response: str,
    embedding: List[float],
    category: Optional[str] = None,
    channel: Optional[str] = None,
    satisfaction_score: Optional[int] = None,
) -> Record:
    """Store a successful resolution for learning."""
    # Convert embedding list to PostgreSQL vector string format
    embedding_str = "[" + ",".join(str(x) for x in embedding) + "]"

    return await DatabasePool.fetchrow(
        """
        INSERT INTO resolved_ticket_learnings (
            ticket_id, original_query, successful_response, embedding,
            category, channel, satisfaction_score
        )
        VALUES ($1, $2, $3, $4::vector, $5, $6, $7)
        RETURNING *
        """,
        ticket_id,
        original_query,
        successful_response,
        embedding_str,
        category,
        channel,
        satisfaction_score,
    )


# =============================================================================
# Metrics and Reports
# =============================================================================

async def insert_metric(
    date: datetime,
    metric_name: str,
    metric_value: float,
    channel: Optional[str] = None,
    hour: Optional[int] = None,
    dimensions: Optional[Dict[str, Any]] = None,
) -> Record:
    """Insert a metric record."""
    return await DatabasePool.fetchrow(
        """
        INSERT INTO agent_metrics (date, hour, metric_name, metric_value, channel, dimensions)
        VALUES ($1, $2, $3, $4, $5, $6::jsonb)
        RETURNING *
        """,
        date.date() if isinstance(date, datetime) else date,
        hour,
        metric_name,
        metric_value,
        channel,
        _json_encode(dimensions or {}),
    )


async def get_daily_report(report_date) -> Optional[Record]:
    """Get daily report for a specific date."""
    return await DatabasePool.fetchrow(
        "SELECT * FROM daily_reports WHERE report_date = $1",
        report_date,
    )


async def insert_daily_report(
    report_date,
    total_conversations: int,
    total_messages: int,
    avg_sentiment_score: Optional[float],
    escalation_count: int,
    escalation_rate: Optional[float],
    resolution_rate: Optional[float],
    avg_response_time_ms: Optional[int],
    channel_breakdown: Dict[str, Any],
    top_topics: List[str],
    sentiment_trend: Optional[str],
) -> Record:
    """Insert or update a daily report."""
    return await DatabasePool.fetchrow(
        """
        INSERT INTO daily_reports (
            report_date, total_conversations, total_messages, avg_sentiment_score,
            escalation_count, escalation_rate, resolution_rate, avg_response_time_ms,
            channel_breakdown, top_topics, sentiment_trend
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9::jsonb, $10::jsonb, $11)
        ON CONFLICT (report_date) DO UPDATE SET
            total_conversations = EXCLUDED.total_conversations,
            total_messages = EXCLUDED.total_messages,
            avg_sentiment_score = EXCLUDED.avg_sentiment_score,
            escalation_count = EXCLUDED.escalation_count,
            escalation_rate = EXCLUDED.escalation_rate,
            resolution_rate = EXCLUDED.resolution_rate,
            avg_response_time_ms = EXCLUDED.avg_response_time_ms,
            channel_breakdown = EXCLUDED.channel_breakdown,
            top_topics = EXCLUDED.top_topics,
            sentiment_trend = EXCLUDED.sentiment_trend,
            generated_at = NOW()
        RETURNING *
        """,
        report_date,
        total_conversations,
        total_messages,
        avg_sentiment_score,
        escalation_count,
        escalation_rate,
        resolution_rate,
        avg_response_time_ms,
        _json_encode(channel_breakdown),
        _json_encode(top_topics),
        sentiment_trend,
    )


# =============================================================================
# Channel Configs
# =============================================================================

# =============================================================================
# Escalation Queries (additional)
# =============================================================================

async def resolve_escalation(
    escalation_id: UUID,
    resolved_by: str,
    resolution_notes: str,
) -> Optional[Record]:
    """Mark escalation as resolved."""
    return await DatabasePool.fetchrow(
        """
        UPDATE escalations
        SET status = 'resolved', resolved_at = NOW(), resolved_by = $2, resolution_notes = $3
        WHERE id = $1
        RETURNING *
        """,
        escalation_id,
        resolved_by,
        resolution_notes,
    )


async def get_pending_escalations(limit: int = 50) -> List[Record]:
    """Get pending escalations for human agent dashboard."""
    return await DatabasePool.fetch(
        """
        SELECT e.*, t.subject, t.customer_id, c.email, c.phone
        FROM escalations e
        JOIN tickets t ON e.ticket_id = t.id
        JOIN customers c ON t.customer_id = c.id
        WHERE e.status = 'pending'
        ORDER BY
            CASE e.urgency
                WHEN 'critical' THEN 1
                WHEN 'high' THEN 2
                WHEN 'normal' THEN 3
                ELSE 4
            END,
            e.created_at ASC
        LIMIT $1
        """,
        limit,
    )


# =============================================================================
# Sentiment Queries
# =============================================================================

async def get_conversation_sentiment_history(
    conversation_id: UUID,
    limit: int = 10,
) -> List[Record]:
    """Get sentiment history for a conversation."""
    return await DatabasePool.fetch(
        """
        SELECT sentiment_score, created_at
        FROM messages
        WHERE conversation_id = $1 AND sentiment_score IS NOT NULL
        ORDER BY created_at DESC
        LIMIT $2
        """,
        conversation_id,
        limit,
    )


# =============================================================================
# Metrics Aggregation Queries
# =============================================================================

async def upsert_agent_metrics(metrics: Dict[str, Any]) -> Record:
    """Upsert hourly aggregated metrics."""
    return await DatabasePool.fetchrow(
        """
        INSERT INTO agent_metrics (
            date, hour, channel, messages_processed, tickets_created,
            tickets_resolved, escalations, avg_sentiment, avg_response_time_ms, avg_kb_latency_ms
        )
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
        ON CONFLICT (date, hour, channel) DO UPDATE SET
            messages_processed = agent_metrics.messages_processed + EXCLUDED.messages_processed,
            tickets_created = agent_metrics.tickets_created + EXCLUDED.tickets_created,
            tickets_resolved = agent_metrics.tickets_resolved + EXCLUDED.tickets_resolved,
            escalations = agent_metrics.escalations + EXCLUDED.escalations,
            avg_sentiment = COALESCE(
                (agent_metrics.avg_sentiment * agent_metrics.messages_processed +
                 EXCLUDED.avg_sentiment * EXCLUDED.messages_processed) /
                NULLIF(agent_metrics.messages_processed + EXCLUDED.messages_processed, 0),
                EXCLUDED.avg_sentiment
            ),
            avg_response_time_ms = COALESCE(
                (agent_metrics.avg_response_time_ms + EXCLUDED.avg_response_time_ms) / 2,
                EXCLUDED.avg_response_time_ms
            ),
            avg_kb_latency_ms = COALESCE(
                (agent_metrics.avg_kb_latency_ms + EXCLUDED.avg_kb_latency_ms) / 2,
                EXCLUDED.avg_kb_latency_ms
            )
        RETURNING *
        """,
        metrics["hour"].date(),
        metrics["hour"].hour,
        metrics["channel"],
        metrics.get("messages_processed", 0),
        metrics.get("tickets_created", 0),
        metrics.get("tickets_resolved", 0),
        metrics.get("escalations", 0),
        metrics.get("avg_sentiment"),
        metrics.get("avg_response_time_ms"),
        metrics.get("avg_kb_latency_ms"),
    )


async def get_daily_metrics(report_date) -> List[Record]:
    """Get all hourly metrics for a date."""
    return await DatabasePool.fetch(
        """
        SELECT * FROM agent_metrics
        WHERE date = $1
        ORDER BY hour, channel
        """,
        report_date,
    )


async def get_top_topics(report_date, limit: int = 10) -> List[str]:
    """Get top ticket categories for a date."""
    rows = await DatabasePool.fetch(
        """
        SELECT category, COUNT(*) as count
        FROM tickets
        WHERE DATE(created_at) = $1 AND category IS NOT NULL
        GROUP BY category
        ORDER BY count DESC
        LIMIT $2
        """,
        report_date,
        limit,
    )
    return [r["category"] for r in rows]


async def create_daily_report(report: Dict[str, Any]) -> Record:
    """Create daily report from computed metrics."""
    return await insert_daily_report(
        report_date=report["report_date"],
        total_conversations=report["total_conversations"],
        total_messages=report.get("total_messages", report["total_conversations"]),
        avg_sentiment_score=report["average_sentiment"],
        escalation_count=report["escalation_count"],
        escalation_rate=report["escalation_rate"],
        resolution_rate=report["resolution_rate"],
        avg_response_time_ms=int(report["average_response_time_ms"]),
        channel_breakdown=report["channel_breakdown"],
        top_topics=report["top_topics"],
        sentiment_trend=report["sentiment_trend"],
    )


# =============================================================================
# Admin Dashboard Queries
# =============================================================================

async def count_tickets_since(since: datetime) -> int:
    """Count tickets created since a datetime."""
    result = await DatabasePool.fetchrow(
        "SELECT COUNT(*) as count FROM tickets WHERE created_at >= $1",
        since,
    )
    return result["count"] if result else 0


async def count_tickets_by_status(statuses: List[str]) -> int:
    """Count tickets with specific statuses."""
    result = await DatabasePool.fetchrow(
        "SELECT COUNT(*) as count FROM tickets WHERE status = ANY($1)",
        statuses,
    )
    return result["count"] if result else 0


async def get_average_sentiment_today() -> Optional[float]:
    """Get average sentiment score for today's messages."""
    result = await DatabasePool.fetchrow(
        """
        SELECT AVG(sentiment_score) as avg_sentiment
        FROM messages
        WHERE DATE(created_at) = CURRENT_DATE AND sentiment_score IS NOT NULL
        """
    )
    return result["avg_sentiment"] if result else None


async def get_channel_breakdown_today() -> Dict[str, int]:
    """Get ticket count breakdown by channel for today."""
    rows = await DatabasePool.fetch(
        """
        SELECT source_channel, COUNT(*) as count
        FROM tickets
        WHERE DATE(created_at) = CURRENT_DATE
        GROUP BY source_channel
        """
    )
    total = sum(r["count"] for r in rows) or 1
    return {
        r["source_channel"]: round((r["count"] / total) * 100)
        for r in rows
    } if rows else {"web_form": 60, "whatsapp": 25, "email": 15}


async def count_all_tickets() -> int:
    """Count ALL tickets (all time)."""
    result = await DatabasePool.fetchrow(
        "SELECT COUNT(*) as count FROM tickets"
    )
    return result["count"] if result else 0


async def get_channel_breakdown() -> Dict[str, int]:
    """Get ticket count breakdown by channel (all time, as percentages)."""
    rows = await DatabasePool.fetch(
        """
        SELECT source_channel, COUNT(*) as count
        FROM tickets
        GROUP BY source_channel
        """
    )
    total = sum(r["count"] for r in rows) or 1
    return {
        r["source_channel"]: round((r["count"] / total) * 100)
        for r in rows
    } if rows else {"web_form": 60, "whatsapp": 25, "email": 15}


async def get_recent_tickets(
    limit: int = 20,
    status_filter: Optional[str] = None,
    channel_filter: Optional[str] = None,
) -> List[Record]:
    """Get recent tickets with optional filters."""
    conditions = ["1=1"]
    params: List[Any] = []
    param_idx = 1

    if status_filter:
        conditions.append(f"status = ${param_idx}")
        params.append(status_filter)
        param_idx += 1

    if channel_filter:
        conditions.append(f"source_channel = ${param_idx}")
        params.append(channel_filter)
        param_idx += 1

    params.append(limit)

    query = f"""
        SELECT * FROM tickets
        WHERE {' AND '.join(conditions)}
        ORDER BY created_at DESC
        LIMIT ${param_idx}
    """

    return await DatabasePool.fetch(query, *params)


async def get_customer(customer_id: UUID) -> Optional[Record]:
    """Get customer by ID (alias for get_customer_by_id)."""
    return await get_customer_by_id(customer_id)


async def search_tickets_by_short_id(short_id: str) -> List[Record]:
    """Search tickets by short ID pattern (CF-XXXX)."""
    # Extract the hex part from CF-XXXX-XX format
    clean_id = short_id.replace("CF-", "").replace("-", "").lower()
    return await DatabasePool.fetch(
        """
        SELECT * FROM tickets
        WHERE LOWER(LEFT(id::text, 8)) LIKE $1
        ORDER BY created_at DESC
        LIMIT 10
        """,
        f"{clean_id}%",
    )


# =============================================================================
# Channel Configs
# =============================================================================

async def get_channel_config(channel: str) -> Optional[Record]:
    """Get configuration for a channel."""
    return await DatabasePool.fetchrow(
        "SELECT * FROM channel_configs WHERE channel = $1 AND enabled = TRUE",
        channel,
    )


async def insert_channel_config(
    channel: str,
    config: Dict[str, Any],
    response_template: Optional[str] = None,
    greeting_template: Optional[str] = None,
    signature_template: Optional[str] = None,
    max_response_length: Optional[int] = None,
) -> Record:
    """Insert or update channel configuration."""
    return await DatabasePool.fetchrow(
        """
        INSERT INTO channel_configs (
            channel, config, response_template, greeting_template,
            signature_template, max_response_length
        )
        VALUES ($1, $2, $3, $4, $5, $6)
        ON CONFLICT (channel) DO UPDATE SET
            config = EXCLUDED.config,
            response_template = EXCLUDED.response_template,
            greeting_template = EXCLUDED.greeting_template,
            signature_template = EXCLUDED.signature_template,
            max_response_length = EXCLUDED.max_response_length,
            updated_at = NOW()
        RETURNING *
        """,
        channel,
        config,
        response_template,
        greeting_template,
        signature_template,
        max_response_length,
    )


# =============================================================================
# Ticket Management
# =============================================================================

async def delete_ticket(ticket_id: str) -> bool:
    """Delete a ticket and all related data (messages, conversations)."""
    try:
        ticket_uuid = UUID(ticket_id)
    except ValueError:
        return False

    # First get the ticket to find its conversation_id
    ticket = await DatabasePool.fetchrow(
        "SELECT conversation_id FROM tickets WHERE id = $1",
        ticket_uuid,
    )

    if not ticket:
        return False

    convo_id = ticket["conversation_id"]

    # Delete in order: messages -> ticket -> conversation
    if convo_id:
        await DatabasePool.execute(
            "DELETE FROM messages WHERE conversation_id = $1",
            convo_id,
        )

    # Delete the ticket first (it references conversation)
    result = await DatabasePool.execute(
        "DELETE FROM tickets WHERE id = $1",
        ticket_uuid,
    )

    # Then delete the conversation
    if convo_id:
        await DatabasePool.execute(
            "DELETE FROM conversations WHERE id = $1",
            convo_id,
        )

    return "DELETE 1" in result


async def update_ticket_status(ticket_id: str, status: str) -> Optional[Record]:
    """Update ticket status."""
    try:
        ticket_uuid = UUID(ticket_id)
    except ValueError:
        return None

    return await DatabasePool.fetchrow(
        """
        UPDATE tickets
        SET status = $2, updated_at = NOW()
        WHERE id = $1
        RETURNING *
        """,
        ticket_uuid,
        status,
    )
