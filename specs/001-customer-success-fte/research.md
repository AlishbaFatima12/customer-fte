# Research: Customer Success Digital FTE

**Phase**: 0 - Outline & Research
**Date**: 2026-02-03
**Status**: Complete

## Research Tasks

### R1: OpenAI Agents SDK Implementation Pattern

**Decision**: Use `openai-agents` SDK with `Agent` class, `@function_tool` decorators, and structured system prompts.

**Rationale**: The SDK provides native tool orchestration with automatic Pydantic validation, structured output support, and built-in conversation management. The `@function_tool` decorator auto-generates JSON schemas from Python type hints.

**Alternatives Considered**:
- LangChain agents - heavier dependency, more abstraction layers, slower
- Raw OpenAI API with manual tool calling - more boilerplate, no built-in orchestration
- CrewAI - multi-agent framework, over-engineered for single-agent use case

**Implementation Pattern**:
```python
from agents import Agent, function_tool
from pydantic import BaseModel

class SearchInput(BaseModel):
    query: str
    limit: int = 5

@function_tool
async def search_knowledge_base(input: SearchInput) -> str:
    """Search product documentation using vector similarity."""
    # Implementation calls knowledge_service
    results = await knowledge_service.search(input.query, input.limit)
    return json.dumps(results)

agent = Agent(
    name="CustomerSuccessFTE",
    instructions=SYSTEM_PROMPT,  # From prompts.py
    tools=[search_knowledge_base, create_ticket, ...],
    model="gpt-4o-mini"  # Cost-effective for support
)
```

---

### R2: Gmail API Integration

**Decision**: Gmail API with Pub/Sub push notifications for real-time email reception, OAuth 2.0 for authentication.

**Rationale**: Pub/Sub provides real-time notifications (vs polling latency), reduces API calls (cost), and Google officially recommends this pattern for production. Polling is acceptable as a dev fallback.

**Alternatives Considered**:
- IMAP polling - simpler setup, higher latency, more API calls, legacy approach
- Gmail API with polling - works but adds 1-5 minute latency
- Microsoft Graph API - not Gmail

**Key Implementation Details**:
- Use `google-api-python-client` + `google-auth-oauthlib`
- Set up Pub/Sub topic for Gmail push notifications
- Watch endpoint: `POST /webhooks/gmail` receives push notification
- Use `users.messages.get()` to fetch full message content
- Reply in same thread using `threadId` parameter
- Service account for server-to-server (dev); OAuth consent screen for production

**Fallback**: IMAP polling via `imaplib` with 30-second intervals

---

### R3: Twilio WhatsApp API

**Decision**: Twilio WhatsApp Sandbox for development, webhook-based message reception with HMAC signature validation.

**Rationale**: Twilio provides the most straightforward WhatsApp Business API integration. Sandbox requires no business verification, perfect for hackathon demo.

**Alternatives Considered**:
- WhatsApp Business API directly - requires business verification (days/weeks)
- WhatsApp Cloud API (Meta) - more complex OAuth, no sandbox
- Vonage (Nexmo) - less documentation, smaller community

**Key Implementation Details**:
- Webhook URL: `POST /webhooks/whatsapp` receives incoming messages
- Validate `X-Twilio-Signature` header using HMAC-SHA1
- Extract: `From` (phone), `Body` (message), `MessageSid` (external ID)
- Reply via `client.messages.create(from_='whatsapp:+14155238886', to=sender, body=response)`
- Sandbox number: `whatsapp:+14155238886` (Twilio default)
- Rate limit: Sandbox allows ~1 message/second

---

### R4: aiokafka Async Producer/Consumer

**Decision**: Use `aiokafka` with consumer groups, manual offset commits, and a dead letter queue topic.

**Rationale**: `aiokafka` is the standard async Kafka client for Python, integrates natively with asyncio, and supports consumer group management for horizontal scaling.

**Alternatives Considered**:
- `confluent-kafka-python` - synchronous, requires C library (`librdkafka`)
- `kafka-python` - synchronous, no native async support
- Redis Streams - simpler but not Kafka (constitution mandates Kafka)
- `asyncio.Queue` - in-process only, no persistence (fallback only)

**Key Implementation Details**:
```python
# Producer pattern
producer = AIOKafkaProducer(
    bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
    value_serializer=lambda v: json.dumps(v).encode()
)
await producer.send_and_wait('fte.channels.email.inbound', message_data)

# Consumer pattern
consumer = AIOKafkaConsumer(
    'fte.tickets.incoming',
    bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
    group_id='message-processor',
    enable_auto_commit=False,  # Manual commit after processing
    value_deserializer=lambda v: json.loads(v.decode())
)

async for msg in consumer:
    try:
        await process_message(msg.value)
        await consumer.commit()
    except Exception as e:
        await producer.send('fte.dlq', {
            'original_topic': msg.topic,
            'error': str(e),
            'payload': msg.value
        })
```

**Dead Letter Queue**: Failed messages go to `fte.dlq` topic with original topic, error message, and payload for manual retry.

---

### R5: pgvector with asyncpg

**Decision**: Use `asyncpg` for connection pooling, `pgvector` extension with IVFFlat index, OpenAI `text-embedding-ada-002` for 1536-dim embeddings.

**Rationale**: `asyncpg` is the fastest async PostgreSQL driver for Python. IVFFlat provides good balance of speed and accuracy for <10K vectors. `ada-002` is cost-effective at $0.0001/1K tokens.

**Alternatives Considered**:
- `psycopg3` async - slower than asyncpg in benchmarks
- SQLAlchemy async - adds ORM overhead, unnecessary for direct queries
- HNSW index - better recall but 2-3x memory usage, overkill for <10K entries
- Pinecone/Weaviate - external service, unnecessary cost, constitution specifies pgvector

**Key Implementation Details**:
```python
# Connection pool
pool = await asyncpg.create_pool(
    dsn=settings.DATABASE_URL,
    min_size=5, max_size=20,
    command_timeout=60
)

# Vector search query
SELECT id, title, content, 1 - (embedding <=> $1::vector) as similarity
FROM knowledge_base
WHERE is_active = true
ORDER BY embedding <=> $1::vector
LIMIT $2

# IVFFlat index (create after seeding ~100+ rows)
CREATE INDEX idx_knowledge_embedding
ON knowledge_base USING ivfflat (embedding vector_cosine_ops)
WITH (lists = 100);
```

**Embedding Generation**: Use OpenAI `text-embedding-ada-002` via `openai.embeddings.create()`, batch embed during KB seeding, single embed for real-time queries.

---

### R6: FastAPI Webhook Handlers

**Decision**: Dedicated webhook routes with signature validation middleware, Kafka producer for async processing, immediate HTTP 200 responses.

**Rationale**: Webhooks must respond quickly (<5s for Twilio, <30s for Gmail). Producing to Kafka and returning immediately ensures webhook timeout compliance while enabling async processing.

**Alternatives Considered**:
- FastAPI BackgroundTasks - in-process, not persistent, lost on restart
- Celery - requires Redis/RabbitMQ broker, overkill when we have Kafka
- Synchronous processing - risks webhook timeouts

**Key Implementation Details**:
```python
@router.post("/webhooks/whatsapp")
async def whatsapp_webhook(request: Request):
    # 1. Validate Twilio signature
    signature = request.headers.get("X-Twilio-Signature", "")
    body = await request.body()
    if not validate_twilio_signature(signature, body):
        raise HTTPException(status_code=403, detail="Invalid signature")

    # 2. Parse message
    form = await request.form()
    message_data = {
        "channel": "whatsapp",
        "from": form.get("From"),
        "body": form.get("Body"),
        "external_id": form.get("MessageSid"),
        "timestamp": datetime.utcnow().isoformat()
    }

    # 3. Produce to Kafka (async, non-blocking)
    await kafka_producer.send("fte.channels.whatsapp.inbound", message_data)

    # 4. Return 200 immediately (Twilio requires <15s response)
    return Response(status_code=200)
```

---

### R7: React Support Form

**Decision**: Standalone React component using Create React App (TypeScript), with form validation, loading/success/error states, and ticket status lookup.

**Rationale**: CRA provides fast setup with TypeScript support. Standalone component can be embedded in any website. No need for SSR (form is client-side interactive).

**Alternatives Considered**:
- Next.js - SSR/SSG overkill for a form component
- Vue.js - team more familiar with React
- Plain HTML/JS - no component reusability, harder to maintain
- Web Components - browser compatibility concerns

**Key Implementation Details**:
- Form fields: name (2+ chars), email (regex validation), subject, category (dropdown), priority (dropdown), message (10+ chars with counter)
- States: idle -> submitting -> success (show ticket ID) / error (show message)
- POST to `${API_BASE}/api/support/submit`
- Ticket status: GET `${API_BASE}/api/support/ticket/{id}`
- CORS: FastAPI must allow the form's origin
- Responsive: CSS Grid/Flexbox, mobile-first

---

## Summary of Technology Decisions

| Component | Technology | Version | Justification |
|-----------|-----------|---------|---------------|
| Agent Framework | OpenAI Agents SDK | latest | Constitution mandates; native tool orchestration |
| API Framework | FastAPI | 0.100+ | Constitution mandates; async, auto-docs |
| Database | PostgreSQL + pgvector | 16 + 0.5+ | Constitution mandates; vector search |
| DB Driver | asyncpg | 0.29+ | Fastest async PostgreSQL driver |
| Event Streaming | Kafka via aiokafka | 0.9+ | Constitution mandates; async native |
| Gmail | google-api-python-client | 2.0+ | Official Google SDK |
| WhatsApp | twilio | 8.0+ | Official Twilio SDK |
| Web Form | React + TypeScript | 18+ | Constitution mandates React/Next.js |
| Embeddings | OpenAI ada-002 | - | 1536 dims, cost-effective |
| Agent Model | gpt-4o-mini | - | Balance of quality and cost |
| Testing | pytest + Locust | 7.0+ / 2.0+ | Industry standard for Python |
| Containerization | Docker | 24+ | Constitution mandates |
| Orchestration | Kubernetes | 1.28+ | Constitution mandates |

**All NEEDS CLARIFICATION items resolved. No unknowns remain.**
