"""E2E tests for Web Form channel.

T094: Full web form submission flow with ticket creation and response.
"""

import pytest
from httpx import AsyncClient
from unittest.mock import AsyncMock, patch
from uuid import uuid4


class TestWebFormE2E:
    """End-to-end tests for web form submissions."""

    @pytest.mark.asyncio
    @patch("src.api.routes.support.create_ticket")
    @patch("src.api.routes.support.find_or_create_by_email")
    async def test_full_submission_flow(self, mock_customer, mock_ticket, client: AsyncClient):
        """Test complete web form submission creates ticket."""
        customer_id = uuid4()
        ticket_id = uuid4()

        mock_customer.return_value = AsyncMock(id=customer_id, email="test@example.com")
        mock_ticket.return_value = AsyncMock(
            id=ticket_id,
            status="open",
            subject="Test Issue",
        )

        response = await client.post(
            "/api/support/submit",
            json={
                "email": "test@example.com",
                "name": "Test User",
                "subject": "Test Issue",
                "message": "I need help with my account",
                "category": "account",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert "ticket_id" in data
        assert data["status"] == "open"

    @pytest.mark.asyncio
    @patch("src.api.routes.support.get_ticket_by_id")
    async def test_ticket_status_retrieval(self, mock_get, client: AsyncClient):
        """Test ticket status endpoint returns correct data."""
        ticket_id = uuid4()
        mock_get.return_value = AsyncMock(
            id=ticket_id,
            status="in_progress",
            subject="Test Issue",
            created_at="2024-01-01T00:00:00Z",
        )

        response = await client.get(f"/api/support/ticket/{ticket_id}")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "in_progress"

    @pytest.mark.asyncio
    async def test_invalid_email_rejected(self, client: AsyncClient):
        """Test invalid email format is rejected."""
        response = await client.post(
            "/api/support/submit",
            json={
                "email": "not-an-email",
                "name": "Test",
                "subject": "Test",
                "message": "Test message",
            },
        )

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_missing_required_fields(self, client: AsyncClient):
        """Test missing required fields return 422."""
        response = await client.post(
            "/api/support/submit",
            json={
                "email": "test@example.com",
                # Missing name, subject, message
            },
        )

        assert response.status_code == 422
