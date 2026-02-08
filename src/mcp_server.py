"""
MCP Server for Customer Success Digital FTE
============================================

This MCP server exposes the core capabilities of the Customer Success FTE
as tools that can be invoked by Claude Code during the incubation phase.

During Specialization, these tools are compiled into Skills for token efficiency.

Usage:
    python src/mcp_server.py

The server runs on HTTP transport at http://localhost:8080
"""

import asyncio
import json
import os
from datetime import datetime, timezone
from typing import Optional
from dataclasses import dataclass
from enum import Enum

# MCP Server imports (install: pip install mcp)
try:
    from mcp.server import Server
    from mcp.server.stdio import stdio_server
    from mcp.types import Tool, TextContent
except ImportError:
    print("MCP package not installed. Install with: pip install mcp")
    print("Running in mock mode for development...")
    Server = None


class Channel(str, Enum):
    EMAIL = "email"
    WHATSAPP = "whatsapp"
    WEB_FORM = "web_form"


@dataclass
class Message:
    content: str
    channel: Channel
    customer_email: Optional[str] = None
    customer_phone: Optional[str] = None
    timestamp: Optional[str] = None


# ============================================================================
# TOOL IMPLEMENTATIONS
# ============================================================================

async def search_knowledge_base(query: str, limit: int = 5, min_relevance: float = 0.7) -> dict:
    """
    Search product documentation using vector similarity.

    In production, this connects to PostgreSQL with pgvector.
    """
    # Mock implementation for incubation
    mock_results = [
        {
            "title": "Password Reset",
            "content": "To reset your password: 1) Go to cloudflow.io/login, 2) Click 'Forgot Password', 3) Enter email, 4) Check inbox for reset link",
            "category": "getting-started",
            "relevance": 0.95
        },
        {
            "title": "Connecting Data Sources",
            "content": "Go to Settings → Data Sources → Add. Select your database type and enter credentials.",
            "category": "data-sources",
            "relevance": 0.88
        },
        {
            "title": "Dashboard Builder",
            "content": "Click Dashboards → New Dashboard. Use drag-and-drop to add widgets.",
            "category": "dashboards",
            "relevance": 0.82
        }
    ]

    # Filter by query keywords (simple mock matching)
    query_lower = query.lower()
    filtered = [r for r in mock_results if any(
        word in r["title"].lower() or word in r["content"].lower()
        for word in query_lower.split()
    )]

    return {
        "success": True,
        "query": query,
        "results": filtered[:limit],
        "total_found": len(filtered)
    }


async def create_ticket(
    customer_email: Optional[str],
    customer_phone: Optional[str],
    channel: str,
    subject: str,
    message: str,
    category: str = "general",
    priority: str = "medium"
) -> dict:
    """
    Create a support ticket in the database.

    In production, this inserts into PostgreSQL tickets table.
    """
    import uuid

    ticket_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    return {
        "success": True,
        "ticket": {
            "id": ticket_id,
            "customer_email": customer_email,
            "customer_phone": customer_phone,
            "channel": channel,
            "subject": subject,
            "category": category,
            "priority": priority,
            "status": "open",
            "created_at": timestamp
        }
    }


async def get_customer_history(
    email: Optional[str] = None,
    phone: Optional[str] = None,
    limit: int = 10
) -> dict:
    """
    Retrieve customer interaction history across all channels.

    In production, this queries PostgreSQL with cross-channel joins.
    """
    # Mock implementation
    if not email and not phone:
        return {
            "success": False,
            "error": "Either email or phone required"
        }

    return {
        "success": True,
        "customer": {
            "id": "mock-uuid",
            "email": email,
            "phone": phone,
            "name": "Mock Customer"
        },
        "history": {
            "total_tickets": 3,
            "open_tickets": 1,
            "channels_used": ["email", "whatsapp"],
            "last_contact": datetime.now(timezone.utc).isoformat(),
            "recent_topics": ["password reset", "data sync"]
        }
    }


async def analyze_sentiment(message: str, conversation_id: Optional[str] = None) -> dict:
    """
    Analyze sentiment of customer message.

    In production, this uses OpenAI or local sentiment model.
    """
    # Simple keyword-based mock
    negative_words = ["terrible", "awful", "hate", "angry", "frustrated", "worst", "unacceptable"]
    positive_words = ["great", "thanks", "awesome", "love", "perfect", "amazing", "excellent"]

    message_lower = message.lower()

    neg_count = sum(1 for word in negative_words if word in message_lower)
    pos_count = sum(1 for word in positive_words if word in message_lower)

    if neg_count > pos_count:
        score = max(0.1, 0.5 - (neg_count * 0.15))
        label = "negative"
    elif pos_count > neg_count:
        score = min(0.95, 0.5 + (pos_count * 0.15))
        label = "positive"
    else:
        score = 0.5
        label = "neutral"

    return {
        "success": True,
        "sentiment": {
            "score": round(score, 2),
            "label": label,
            "confidence": 0.85,
            "triggers_escalation": score < 0.3,
            "escalation_reason": "negative_sentiment" if score < 0.3 else None
        }
    }


async def escalate_to_human(
    ticket_id: str,
    reason: str,
    conversation_context: str,
    urgency: str = "normal"
) -> dict:
    """
    Escalate ticket to human support.

    In production, this updates DB, publishes to Kafka, sends notifications.
    """
    import uuid

    escalation_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    # Response time expectations by urgency
    response_times = {
        "critical": "1 hour",
        "high": "4 hours",
        "normal": "1 business day",
        "low": "2 business days"
    }

    return {
        "success": True,
        "escalation": {
            "id": escalation_id,
            "ticket_id": ticket_id,
            "reason": reason,
            "urgency": urgency,
            "created_at": timestamp
        },
        "notifications": {
            "email_sent": True,
            "slack_sent": True,
            "pagerduty_sent": urgency in ["critical", "high"]
        },
        "customer_acknowledgment": {
            "response_time_promise": response_times.get(urgency, "1 business day")
        }
    }


async def send_response(
    ticket_id: str,
    content: str,
    channel: str,
    customer_email: Optional[str] = None,
    customer_phone: Optional[str] = None
) -> dict:
    """
    Send response to customer via appropriate channel.

    In production, this calls Gmail API, Twilio API, or web form API.
    """
    # Apply channel formatting
    if channel == "email":
        formatted = f"Hi,\n\n{content}\n\nBest regards,\nCloudFlow Support Team"
        max_length = 500 * 5  # ~500 words
    elif channel == "whatsapp":
        # Truncate for WhatsApp
        formatted = content[:300] if len(content) > 300 else content
        max_length = 1600
    else:  # web_form
        formatted = content[:1500] if len(content) > 1500 else content
        max_length = 300 * 5  # ~300 words

    return {
        "success": True,
        "response": {
            "ticket_id": ticket_id,
            "channel": channel,
            "content": formatted,
            "character_count": len(formatted),
            "within_limits": len(formatted) <= max_length,
            "sent_at": datetime.now(timezone.utc).isoformat()
        }
    }


async def generate_daily_report(date: Optional[str] = None) -> dict:
    """
    Generate daily sentiment and metrics report.

    In production, this aggregates from PostgreSQL and stores result.
    """
    if not date:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Mock report data
    return {
        "success": True,
        "report": {
            "report_date": date,
            "total_conversations": 150,
            "total_messages": 487,
            "avg_sentiment_score": 0.72,
            "escalation_count": 18,
            "escalation_rate": 0.12,
            "resolution_rate": 0.89,
            "avg_response_time_ms": 2340,
            "channel_breakdown": {
                "email": {"count": 50, "avg_sentiment": 0.75},
                "whatsapp": {"count": 80, "avg_sentiment": 0.68},
                "web_form": {"count": 20, "avg_sentiment": 0.78}
            },
            "top_topics": ["password_reset", "billing", "api_usage"],
            "sentiment_trend": "stable"
        },
        "generated_at": datetime.now(timezone.utc).isoformat()
    }


# ============================================================================
# MCP SERVER SETUP
# ============================================================================

def create_mcp_server():
    """Create and configure the MCP server with all tools."""

    if Server is None:
        print("Running in mock mode - MCP not available")
        return None

    server = Server("customer-success-fte")

    # Register tools
    @server.tool()
    async def search_kb(query: str, limit: int = 5) -> str:
        """Search product documentation for relevant information."""
        result = await search_knowledge_base(query, limit)
        return json.dumps(result, indent=2)

    @server.tool()
    async def create_support_ticket(
        channel: str,
        subject: str,
        message: str,
        customer_email: str = None,
        customer_phone: str = None,
        category: str = "general",
        priority: str = "medium"
    ) -> str:
        """Create a new support ticket."""
        result = await create_ticket(
            customer_email, customer_phone, channel, subject, message, category, priority
        )
        return json.dumps(result, indent=2)

    @server.tool()
    async def get_history(email: str = None, phone: str = None) -> str:
        """Get customer interaction history across channels."""
        result = await get_customer_history(email, phone)
        return json.dumps(result, indent=2)

    @server.tool()
    async def check_sentiment(message: str) -> str:
        """Analyze sentiment of customer message."""
        result = await analyze_sentiment(message)
        return json.dumps(result, indent=2)

    @server.tool()
    async def escalate(ticket_id: str, reason: str, context: str, urgency: str = "normal") -> str:
        """Escalate ticket to human support."""
        result = await escalate_to_human(ticket_id, reason, context, urgency)
        return json.dumps(result, indent=2)

    @server.tool()
    async def respond(
        ticket_id: str,
        content: str,
        channel: str,
        customer_email: str = None,
        customer_phone: str = None
    ) -> str:
        """Send response to customer via appropriate channel."""
        result = await send_response(ticket_id, content, channel, customer_email, customer_phone)
        return json.dumps(result, indent=2)

    @server.tool()
    async def daily_report(date: str = None) -> str:
        """Generate daily sentiment and metrics report."""
        result = await generate_daily_report(date)
        return json.dumps(result, indent=2)

    return server


# ============================================================================
# MAIN
# ============================================================================

async def main():
    """Run the MCP server."""
    server = create_mcp_server()

    if server is None:
        print("\nMCP Server Tools (Mock Mode):")
        print("  - search_kb: Search knowledge base")
        print("  - create_support_ticket: Create ticket")
        print("  - get_history: Get customer history")
        print("  - check_sentiment: Analyze sentiment")
        print("  - escalate: Escalate to human")
        print("  - respond: Send response")
        print("  - daily_report: Generate report")
        print("\nInstall MCP package to run actual server: pip install mcp")
        return

    print("Starting MCP Server for Customer Success FTE...")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream)


if __name__ == "__main__":
    asyncio.run(main())
