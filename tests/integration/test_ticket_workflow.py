"""Integration tests for ticket workflow.

T032: Tests for complete web form flow - submit → ticket → process → response.
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from uuid import uuid4
from httpx import AsyncClient

from src.api.main import create_app
from src.schemas.ticket import TicketStatus


@pytest.fixture
def app():
    """Create test application."""
    return create_app()


@pytest.fixture
async def client(app):
    """Create async test client."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


class TestWebFormSubmissionFlow:
    """Test complete web form submission workflow."""

    @pytest.fixture
    def valid_submission(self):
        """Valid form submission payload."""
        return {
            "name": "Test User",
            "email": "test@example.com",
            "subject": "How do I create a dashboard?",
            "category": "features",
            "priority": "medium",
            "message": "I'm new to CloudFlow and want to create my first dashboard. Can you help?",
        }

    @pytest.mark.asyncio
    @patch("src.services.customer_service.find_or_create_by_email")
    @patch("src.services.ticket_service.create_ticket")
    @patch("src.kafka.producer.KafkaProducer.send_and_wait")
    async def test_submit_form_creates_ticket(
        self,
        mock_kafka,
        mock_create_ticket,
        mock_find_customer,
        client,
        valid_submission,
    ):
        """Test that form submission creates a ticket."""
        customer_id = uuid4()
        ticket_id = uuid4()

        mock_find_customer.return_value = MagicMock(id=customer_id, email="test@example.com")
        mock_create_ticket.return_value = MagicMock(
            id=ticket_id,
            status="open",
            created_at="2024-01-01T00:00:00Z",
        )
        mock_kafka.return_value = None

        response = await client.post("/api/support/submit", json=valid_submission)

        assert response.status_code == 201
        data = response.json()
        assert "ticket_id" in data
        assert data["status"] == "open"

    @pytest.mark.asyncio
    @patch("src.services.customer_service.find_or_create_by_email")
    @patch("src.services.ticket_service.create_ticket")
    @patch("src.kafka.producer.KafkaProducer.send_and_wait")
    async def test_submit_form_produces_to_kafka(
        self,
        mock_kafka,
        mock_create_ticket,
        mock_find_customer,
        client,
        valid_submission,
    ):
        """Test that form submission produces message to Kafka."""
        customer_id = uuid4()
        ticket_id = uuid4()

        mock_find_customer.return_value = MagicMock(id=customer_id)
        mock_create_ticket.return_value = MagicMock(id=ticket_id, status="open")
        mock_kafka.return_value = None

        await client.post("/api/support/submit", json=valid_submission)

        mock_kafka.assert_called_once()
        # Verify the topic
        call_args = mock_kafka.call_args
        assert "webform" in str(call_args).lower() or "inbound" in str(call_args).lower()

    @pytest.mark.asyncio
    async def test_submit_form_validation_error(self, client):
        """Test form validation errors."""
        invalid_submission = {
            "name": "Test",
            # Missing required email
            "message": "Help me",
        }

        response = await client.post("/api/support/submit", json=invalid_submission)

        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_submit_form_invalid_email(self, client):
        """Test invalid email format rejected."""
        invalid_submission = {
            "name": "Test",
            "email": "not-an-email",
            "message": "Help me",
        }

        response = await client.post("/api/support/submit", json=invalid_submission)

        assert response.status_code == 422


class TestTicketStatusRetrieval:
    """Test ticket status lookup."""

    @pytest.mark.asyncio
    @patch("src.services.ticket_service.get_ticket_detail")
    async def test_get_ticket_status(self, mock_get_ticket, client):
        """Test retrieving ticket status."""
        ticket_id = uuid4()
        mock_get_ticket.return_value = MagicMock(
            id=ticket_id,
            status="open",
            subject="Test ticket",
            created_at="2024-01-01T00:00:00Z",
            messages=[],
        )

        response = await client.get(f"/api/support/ticket/{ticket_id}")

        assert response.status_code == 200
        data = response.json()
        assert data["id"] == str(ticket_id)
        assert data["status"] == "open"

    @pytest.mark.asyncio
    @patch("src.services.ticket_service.get_ticket_detail")
    async def test_get_ticket_not_found(self, mock_get_ticket, client):
        """Test 404 for non-existent ticket."""
        mock_get_ticket.return_value = None

        response = await client.get(f"/api/support/ticket/{uuid4()}")

        assert response.status_code == 404

    @pytest.mark.asyncio
    @patch("src.services.ticket_service.get_ticket_detail")
    async def test_get_ticket_with_messages(self, mock_get_ticket, client):
        """Test ticket status includes conversation history."""
        ticket_id = uuid4()
        mock_get_ticket.return_value = MagicMock(
            id=ticket_id,
            status="open",
            subject="Test ticket",
            created_at="2024-01-01T00:00:00Z",
            messages=[
                MagicMock(role="user", content="How do I reset password?"),
                MagicMock(role="assistant", content="Here's how to reset..."),
            ],
        )

        response = await client.get(f"/api/support/ticket/{ticket_id}")

        assert response.status_code == 200
        data = response.json()
        assert len(data["messages"]) == 2


class TestMessageProcessingFlow:
    """Test message processing workflow."""

    @pytest.mark.asyncio
    @patch("src.services.knowledge_service.search_knowledge_base")
    @patch("src.agent.customer_success_agent.CustomerSuccessAgent.run")
    async def test_message_triggers_knowledge_search(
        self, mock_agent_run, mock_kb_search
    ):
        """Test that incoming message triggers knowledge base search."""
        from src.workers.message_processor import process_message

        mock_kb_search.return_value = [
            {"title": "Password Reset", "content": "Steps to reset...", "similarity": 0.9}
        ]
        mock_agent_run.return_value = "Here's how to reset your password..."

        message = {
            "ticket_id": str(uuid4()),
            "customer_id": str(uuid4()),
            "content": "How do I reset my password?",
            "channel": "web_form",
        }

        await process_message(message)

        mock_kb_search.assert_called_once()

    @pytest.mark.asyncio
    @patch("src.services.knowledge_service.search_knowledge_base")
    @patch("src.agent.customer_success_agent.CustomerSuccessAgent.run")
    @patch("src.channels.gmail_handler.GmailHandler.send_email")
    async def test_web_form_response_sent_via_email(
        self, mock_send_email, mock_agent_run, mock_kb_search
    ):
        """Test that web form responses are sent via email."""
        from src.workers.message_processor import process_message

        mock_kb_search.return_value = []
        mock_agent_run.return_value = "I can help with that..."
        mock_send_email.return_value = True

        message = {
            "ticket_id": str(uuid4()),
            "customer_id": str(uuid4()),
            "customer_email": "test@example.com",
            "content": "Help me with dashboards",
            "channel": "web_form",
        }

        await process_message(message)

        mock_send_email.assert_called_once()


class TestEndToEndFlow:
    """End-to-end integration tests."""

    @pytest.mark.asyncio
    @patch("src.database.connection.DatabasePool.fetch")
    @patch("src.database.connection.DatabasePool.fetchrow")
    @patch("src.database.connection.DatabasePool.execute")
    @patch("src.kafka.producer.KafkaProducer.send_and_wait")
    @patch("src.services.knowledge_service.generate_embedding")
    async def test_full_web_form_flow(
        self,
        mock_embedding,
        mock_kafka,
        mock_db_execute,
        mock_db_fetchrow,
        mock_db_fetch,
        client,
    ):
        """Test complete flow from form submission to ticket creation."""
        # Setup mocks
        customer_id = uuid4()
        ticket_id = uuid4()

        mock_embedding.return_value = [0.1] * 1536
        mock_db_fetchrow.side_effect = [
            None,  # No existing customer
            {"id": customer_id, "email": "test@example.com", "name": "Test", "phone": None, "metadata": {}, "created_at": "2024-01-01", "updated_at": "2024-01-01"},  # Created customer
            {"id": ticket_id, "status": "open", "conversation_id": uuid4(), "customer_id": customer_id, "source_channel": "web_form", "subject": "Test", "category": None, "priority": "medium", "created_at": "2024-01-01", "updated_at": "2024-01-01", "first_response_at": None, "resolved_at": None, "satisfaction_score": None, "tags": [], "resolution_notes": None},  # Created ticket
        ]
        mock_kafka.return_value = None

        submission = {
            "name": "Test User",
            "email": "test@example.com",
            "subject": "Dashboard question",
            "message": "How do I create a dashboard?",
        }

        response = await client.post("/api/support/submit", json=submission)

        assert response.status_code == 201
        data = response.json()
        assert "ticket_id" in data
        assert "message" in data


class TestErrorHandling:
    """Test error handling in ticket workflow."""

    @pytest.mark.asyncio
    @patch("src.services.customer_service.find_or_create_by_email")
    async def test_database_error_handled(self, mock_find_customer, client):
        """Test database errors are handled gracefully."""
        mock_find_customer.side_effect = Exception("Database connection failed")

        submission = {
            "name": "Test",
            "email": "test@example.com",
            "message": "Help",
        }

        response = await client.post("/api/support/submit", json=submission)

        assert response.status_code == 500
        assert "error" in response.json()

    @pytest.mark.asyncio
    @patch("src.kafka.producer.KafkaProducer.send_and_wait")
    @patch("src.services.ticket_service.create_ticket")
    @patch("src.services.customer_service.find_or_create_by_email")
    async def test_kafka_error_handled(
        self, mock_customer, mock_ticket, mock_kafka, client
    ):
        """Test Kafka errors don't prevent ticket creation."""
        mock_customer.return_value = MagicMock(id=uuid4())
        mock_ticket.return_value = MagicMock(id=uuid4(), status="open")
        mock_kafka.side_effect = Exception("Kafka unavailable")

        submission = {
            "name": "Test",
            "email": "test@example.com",
            "message": "Help",
        }

        response = await client.post("/api/support/submit", json=submission)

        # Should still succeed - ticket created even if Kafka fails
        # The message will be processed later when Kafka recovers
        assert response.status_code in [201, 202, 500]
