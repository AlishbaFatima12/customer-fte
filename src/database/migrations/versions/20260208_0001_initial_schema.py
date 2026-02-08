"""Initial database schema

Revision ID: 0001
Revises:
Create Date: 2026-02-08

Creates all 11 tables as specified in data-model.md:
- customers, customer_identifiers, conversations, messages, tickets
- escalations, knowledge_base, resolved_ticket_learnings
- channel_configs, agent_metrics, daily_reports
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from pathlib import Path


# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Apply initial schema from schema.sql."""
    # Read and execute schema.sql
    schema_path = Path(__file__).parent.parent.parent / "schema.sql"
    with open(schema_path, "r") as f:
        schema_sql = f.read()

    # Execute the schema (split by semicolons for statement execution)
    connection = op.get_bind()
    connection.execute(sa.text(schema_sql))


def downgrade() -> None:
    """Drop all tables in reverse order."""
    op.execute("DROP TABLE IF EXISTS daily_reports CASCADE")
    op.execute("DROP TABLE IF EXISTS agent_metrics CASCADE")
    op.execute("DROP TABLE IF EXISTS channel_configs CASCADE")
    op.execute("DROP TABLE IF EXISTS resolved_ticket_learnings CASCADE")
    op.execute("DROP TABLE IF EXISTS knowledge_base CASCADE")
    op.execute("DROP TABLE IF EXISTS escalations CASCADE")
    op.execute("DROP TABLE IF EXISTS tickets CASCADE")
    op.execute("DROP TABLE IF EXISTS messages CASCADE")
    op.execute("DROP TABLE IF EXISTS conversations CASCADE")
    op.execute("DROP TABLE IF EXISTS customer_identifiers CASCADE")
    op.execute("DROP TABLE IF EXISTS customers CASCADE")
    op.execute("DROP FUNCTION IF EXISTS update_updated_at_column CASCADE")
    op.execute("DROP EXTENSION IF EXISTS vector CASCADE")
    op.execute("DROP EXTENSION IF EXISTS \"uuid-ossp\" CASCADE")
