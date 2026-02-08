"""Knowledge base seeder script.

Parses product documentation, generates embeddings via OpenAI ada-002,
and seeds the knowledge_base table along with channel configs and sample data.
"""

import asyncio
import json
import logging
import re
from pathlib import Path
from typing import List, Optional, Tuple
from uuid import uuid4

import httpx

from src.config import settings
from src.database.connection import DatabasePool

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# OpenAI embedding configuration
EMBEDDING_MODEL = "text-embedding-ada-002"
EMBEDDING_DIMENSION = 1536


async def generate_embedding(text: str) -> List[float]:
    """Generate embedding using OpenAI ada-002 model."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            "https://api.openai.com/v1/embeddings",
            headers={
                "Authorization": f"Bearer {settings.openai_api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": EMBEDDING_MODEL,
                "input": text[:8000],  # Truncate to avoid token limits
            },
            timeout=30.0,
        )
        response.raise_for_status()
        data = response.json()
        return data["data"][0]["embedding"]


def parse_markdown_sections(content: str) -> List[Tuple[str, str, str, Optional[str]]]:
    """
    Parse markdown content into sections.

    Returns list of (title, content, category, subcategory) tuples.
    """
    sections = []

    # Split by main headers (##)
    main_parts = re.split(r'\n## ', content)

    for part in main_parts[1:]:  # Skip the first part (before first ##)
        lines = part.strip().split('\n')
        if not lines:
            continue

        main_title = lines[0].strip()
        main_content_lines = lines[1:]

        # Determine category from title
        category = categorize_title(main_title)

        # Split by subheaders (###)
        subsections = re.split(r'\n### ', '\n'.join(main_content_lines))

        if len(subsections) == 1:
            # No subsections, use entire content
            content_text = subsections[0].strip()
            if content_text:
                sections.append((main_title, content_text, category, None))
        else:
            # Has subsections
            # First part before any ### is intro content for main section
            intro = subsections[0].strip()
            if intro:
                sections.append((main_title, intro, category, None))

            # Process each subsection
            for subsection in subsections[1:]:
                sub_lines = subsection.strip().split('\n')
                if not sub_lines:
                    continue
                sub_title = sub_lines[0].strip()
                sub_content = '\n'.join(sub_lines[1:]).strip()
                if sub_content:
                    full_title = f"{main_title} - {sub_title}"
                    sections.append((full_title, sub_content, category, sub_title))

    return sections


def categorize_title(title: str) -> str:
    """Determine category based on section title."""
    title_lower = title.lower()

    if any(word in title_lower for word in ['api', 'integration', 'webhook', 'endpoint']):
        return 'technical'
    elif any(word in title_lower for word in ['billing', 'subscription', 'payment', 'pricing', 'invoice']):
        return 'billing'
    elif any(word in title_lower for word in ['getting started', 'setup', 'account', 'install']):
        return 'getting_started'
    elif any(word in title_lower for word in ['dashboard', 'widget', 'report', 'export']):
        return 'features'
    elif any(word in title_lower for word in ['troubleshoot', 'error', 'issue', 'problem', 'help']):
        return 'troubleshooting'
    elif any(word in title_lower for word in ['security', 'compliance', 'privacy', '2fa', 'audit']):
        return 'security'
    elif any(word in title_lower for word in ['data source', 'connect', 'database']):
        return 'data_sources'
    elif any(word in title_lower for word in ['user', 'team', 'member', 'role', 'permission']):
        return 'user_management'
    elif any(word in title_lower for word in ['mobile', 'app', 'ios', 'android']):
        return 'mobile'
    else:
        return 'general'


def extract_tags(title: str, content: str) -> List[str]:
    """Extract relevant tags from title and content."""
    tags = set()
    combined = (title + ' ' + content).lower()

    # Product features
    if 'dashboard' in combined:
        tags.add('dashboard')
    if 'widget' in combined:
        tags.add('widget')
    if 'chart' in combined:
        tags.add('chart')
    if 'report' in combined:
        tags.add('report')
    if 'export' in combined:
        tags.add('export')
    if 'api' in combined:
        tags.add('api')
    if 'webhook' in combined:
        tags.add('webhook')

    # Actions
    if any(word in combined for word in ['create', 'add', 'new']):
        tags.add('how-to')
    if any(word in combined for word in ['error', 'fail', 'issue', 'problem']):
        tags.add('troubleshooting')
    if any(word in combined for word in ['connect', 'integration']):
        tags.add('integration')
    if 'password' in combined:
        tags.add('password')
    if 'login' in combined or 'sign in' in combined:
        tags.add('login')
    if 'billing' in combined or 'payment' in combined:
        tags.add('billing')
    if 'team' in combined or 'member' in combined:
        tags.add('team')
    if 'mobile' in combined or 'app' in combined:
        tags.add('mobile-app')

    return list(tags)[:10]  # Limit to 10 tags


async def seed_knowledge_base(docs_path: str) -> int:
    """
    Seed knowledge base from product documentation.

    Returns count of entries created.
    """
    logger.info(f"Reading documentation from {docs_path}")

    with open(docs_path, 'r', encoding='utf-8') as f:
        content = f.read()

    sections = parse_markdown_sections(content)
    logger.info(f"Parsed {len(sections)} sections from documentation")

    count = 0
    for title, section_content, category, subcategory in sections:
        # Generate embedding
        embedding_text = f"{title}\n\n{section_content}"
        try:
            embedding = await generate_embedding(embedding_text)
        except Exception as e:
            logger.error(f"Failed to generate embedding for '{title}': {e}")
            continue

        # Extract tags
        tags = extract_tags(title, section_content)

        # Insert into database
        await DatabasePool.execute(
            """
            INSERT INTO knowledge_base (
                id, title, content, category, subcategory, tags,
                embedding, is_active, usage_count, helpfulness_score
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, TRUE, 0, NULL)
            ON CONFLICT (title) DO UPDATE SET
                content = EXCLUDED.content,
                category = EXCLUDED.category,
                subcategory = EXCLUDED.subcategory,
                tags = EXCLUDED.tags,
                embedding = EXCLUDED.embedding,
                updated_at = NOW()
            """,
            uuid4(),
            title,
            section_content,
            category,
            subcategory,
            tags,
            embedding,
        )
        count += 1
        logger.info(f"Seeded: {title} [{category}]")

    logger.info(f"Successfully seeded {count} knowledge base entries")
    return count


async def seed_channel_configs() -> int:
    """Seed channel configuration for Gmail, WhatsApp, and Web Form."""
    channels = [
        {
            "channel_name": "gmail",
            "channel_type": "email",
            "config": {
                "oauth_enabled": True,
                "polling_interval_seconds": 60,
                "max_attachment_size_mb": 25,
                "supported_mime_types": ["text/plain", "text/html"],
            },
            "is_active": True,
            "rate_limit_per_minute": 100,
        },
        {
            "channel_name": "whatsapp",
            "channel_type": "messaging",
            "config": {
                "webhook_enabled": True,
                "media_supported": True,
                "max_message_length": 4096,
                "template_messaging": True,
            },
            "is_active": True,
            "rate_limit_per_minute": 80,
        },
        {
            "channel_name": "web_form",
            "channel_type": "web",
            "config": {
                "captcha_enabled": True,
                "file_upload_enabled": False,
                "max_message_length": 5000,
                "required_fields": ["email", "message"],
            },
            "is_active": True,
            "rate_limit_per_minute": 120,
        },
    ]

    count = 0
    for channel in channels:
        await DatabasePool.execute(
            """
            INSERT INTO channel_configs (
                id, channel_name, channel_type, config,
                is_active, rate_limit_per_minute
            )
            VALUES ($1, $2, $3, $4, $5, $6)
            ON CONFLICT (channel_name) DO UPDATE SET
                channel_type = EXCLUDED.channel_type,
                config = EXCLUDED.config,
                is_active = EXCLUDED.is_active,
                rate_limit_per_minute = EXCLUDED.rate_limit_per_minute,
                updated_at = NOW()
            """,
            uuid4(),
            channel["channel_name"],
            channel["channel_type"],
            json.dumps(channel["config"]),
            channel["is_active"],
            channel["rate_limit_per_minute"],
        )
        count += 1
        logger.info(f"Seeded channel config: {channel['channel_name']}")

    return count


async def seed_sample_customers() -> List[str]:
    """Seed sample customers for testing."""
    customers = [
        {
            "email": "alice@example.com",
            "phone": "+15551234567",
            "name": "Alice Johnson",
            "metadata": {"plan": "professional", "company": "TechCorp"},
        },
        {
            "email": "bob@example.com",
            "phone": "+15559876543",
            "name": "Bob Smith",
            "metadata": {"plan": "starter", "company": "StartupXYZ"},
        },
        {
            "email": "carol@example.com",
            "phone": None,
            "name": "Carol Williams",
            "metadata": {"plan": "business", "company": "Enterprise Inc"},
        },
    ]

    customer_ids = []
    for customer in customers:
        customer_id = uuid4()
        await DatabasePool.execute(
            """
            INSERT INTO customers (id, email, phone, name, metadata)
            VALUES ($1, $2, $3, $4, $5)
            ON CONFLICT (email) DO UPDATE SET
                phone = COALESCE(EXCLUDED.phone, customers.phone),
                name = COALESCE(EXCLUDED.name, customers.name),
                metadata = EXCLUDED.metadata,
                updated_at = NOW()
            RETURNING id
            """,
            customer_id,
            customer["email"],
            customer["phone"],
            customer["name"],
            json.dumps(customer["metadata"]),
        )
        customer_ids.append(str(customer_id))
        logger.info(f"Seeded customer: {customer['email']}")

    return customer_ids


async def seed_sample_tickets(docs_path: str) -> int:
    """Seed sample tickets from sample-tickets.json if available."""
    tickets_path = Path(docs_path).parent / "sample-tickets.json"

    if not tickets_path.exists():
        logger.info("No sample-tickets.json found, skipping ticket seeding")
        return 0

    with open(tickets_path, 'r', encoding='utf-8') as f:
        tickets_data = json.load(f)

    # Get a sample customer for tickets
    customer = await DatabasePool.fetchrow(
        "SELECT id FROM customers LIMIT 1"
    )

    if not customer:
        logger.warning("No customers found, cannot seed tickets")
        return 0

    customer_id = customer["id"]
    count = 0

    for ticket in tickets_data.get("tickets", [])[:10]:  # Limit to 10 samples
        ticket_id = uuid4()
        conversation_id = uuid4()

        # Create conversation first
        await DatabasePool.execute(
            """
            INSERT INTO conversations (id, customer_id, channel, started_at)
            VALUES ($1, $2, $3, NOW())
            ON CONFLICT DO NOTHING
            """,
            conversation_id,
            customer_id,
            ticket.get("channel", "web_form"),
        )

        # Create ticket
        await DatabasePool.execute(
            """
            INSERT INTO tickets (
                id, conversation_id, customer_id, source_channel,
                subject, category, priority, status, tags
            )
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
            ON CONFLICT DO NOTHING
            """,
            ticket_id,
            conversation_id,
            customer_id,
            ticket.get("channel", "web_form"),
            ticket.get("subject", "Sample ticket"),
            ticket.get("category"),
            ticket.get("priority", "medium"),
            ticket.get("status", "open"),
            ticket.get("tags", []),
        )

        # Add initial message if provided
        if ticket.get("initial_message"):
            await DatabasePool.execute(
                """
                INSERT INTO messages (
                    id, conversation_id, role, content, channel
                )
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT DO NOTHING
                """,
                uuid4(),
                conversation_id,
                "user",
                ticket["initial_message"],
                ticket.get("channel", "web_form"),
            )

        count += 1
        logger.info(f"Seeded ticket: {ticket.get('subject', 'Sample ticket')}")

    return count


async def run_seeder():
    """Main seeder function."""
    logger.info("Starting knowledge base seeder...")

    # Initialize database pool
    await DatabasePool.create_pool()

    try:
        # Determine docs path
        base_path = Path(__file__).parent.parent.parent
        docs_path = base_path / "context" / "product-docs.md"

        if not docs_path.exists():
            logger.error(f"Product documentation not found at {docs_path}")
            return

        # Seed knowledge base
        kb_count = await seed_knowledge_base(str(docs_path))
        logger.info(f"Seeded {kb_count} knowledge base entries")

        # Seed channel configs
        channel_count = await seed_channel_configs()
        logger.info(f"Seeded {channel_count} channel configurations")

        # Seed sample customers
        customer_ids = await seed_sample_customers()
        logger.info(f"Seeded {len(customer_ids)} sample customers")

        # Seed sample tickets
        ticket_count = await seed_sample_tickets(str(docs_path))
        logger.info(f"Seeded {ticket_count} sample tickets")

        logger.info("Knowledge base seeding complete!")
        logger.info(f"Summary: {kb_count} KB entries, {channel_count} channels, "
                   f"{len(customer_ids)} customers, {ticket_count} tickets")

    finally:
        await DatabasePool.close_pool()


if __name__ == "__main__":
    asyncio.run(run_seeder())
