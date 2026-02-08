"""Pytest configuration and fixtures.

T098-T100: Shared fixtures for all test types.
"""

import asyncio
import pytest
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest_asyncio
from httpx import AsyncClient, ASGITransport


@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Create async HTTP client for API testing."""
    from src.api.main import app

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


@pytest.fixture
def mock_db_pool():
    """Mock database pool."""
    with patch("src.database.connection.DatabasePool") as mock:
        pool = AsyncMock()
        mock.get_pool.return_value = pool
        yield pool


@pytest.fixture
def mock_kafka_producer():
    """Mock Kafka producer."""
    with patch("src.kafka.producer.KafkaProducer") as mock:
        producer = AsyncMock()
        mock.return_value = producer
        yield producer


@pytest.fixture
def mock_openai():
    """Mock OpenAI client."""
    with patch("openai.AsyncOpenAI") as mock:
        client = AsyncMock()

        # Mock chat completion
        completion = MagicMock()
        completion.choices = [MagicMock(message=MagicMock(content="Test response"))]
        client.chat.completions.create = AsyncMock(return_value=completion)

        # Mock embeddings
        embedding_response = MagicMock()
        embedding_response.data = [MagicMock(embedding=[0.1] * 1536)]
        client.embeddings.create = AsyncMock(return_value=embedding_response)

        mock.return_value = client
        yield client


@pytest.fixture
def sample_customer():
    """Create sample customer for testing."""
    return MagicMock(
        id=uuid4(),
        email="customer@example.com",
        phone="+15551234567",
        name="Test Customer",
        created_at="2024-01-01T00:00:00Z",
    )


@pytest.fixture
def sample_ticket(sample_customer):
    """Create sample ticket for testing."""
    return MagicMock(
        id=uuid4(),
        customer_id=sample_customer.id,
        subject="Test Issue",
        status="open",
        priority="medium",
        channel="web",
        created_at="2024-01-01T00:00:00Z",
    )


@pytest.fixture
def sample_conversation(sample_customer, sample_ticket):
    """Create sample conversation for testing."""
    return MagicMock(
        id=uuid4(),
        customer_id=sample_customer.id,
        ticket_id=sample_ticket.id,
        channel="web",
        sentiment_score=0.7,
        sentiment_trend="stable",
    )


@pytest.fixture
def sample_message(sample_conversation):
    """Create sample message for testing."""
    return MagicMock(
        id=uuid4(),
        conversation_id=sample_conversation.id,
        role="customer",
        content="I need help with my account",
        channel="web",
        sentiment_score=0.6,
    )


@pytest.fixture
def mock_gmail_service():
    """Mock Gmail API service."""
    with patch("googleapiclient.discovery.build") as mock:
        service = MagicMock()
        mock.return_value = service
        yield service


@pytest.fixture
def mock_twilio_client():
    """Mock Twilio client."""
    with patch("twilio.rest.Client") as mock:
        client = MagicMock()
        mock.return_value = client
        yield client


@pytest.fixture
def mock_vector_search():
    """Mock pgvector similarity search."""

    async def search(embedding, limit=5):
        return [
            {
                "id": uuid4(),
                "content": "Sample knowledge base content",
                "similarity": 0.85,
            }
            for _ in range(limit)
        ]

    with patch("src.database.queries.vector_similarity_search", new=search):
        yield search


# Environment setup
@pytest.fixture(autouse=True)
def mock_settings():
    """Mock application settings for tests."""
    with patch("src.config.settings") as mock:
        mock.database_url = "postgresql://test:test@localhost/test"
        mock.openai_api_key = "test-key"
        mock.twilio_account_sid = "test-sid"
        mock.twilio_auth_token = "test-token"
        mock.gmail_client_id = "test-client-id"
        mock.gmail_client_secret = "test-secret"
        mock.webhook_base_url = "http://localhost:8000"
        mock.support_email = "support@test.com"
        mock.daily_report_hour = 0
        yield mock
