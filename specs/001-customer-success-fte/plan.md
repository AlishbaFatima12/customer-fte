# Implementation Plan: Customer Success Digital FTE

**Branch**: `001-customer-success-fte` | **Date**: 2026-02-03 | **Spec**: [spec.md](./spec.md)
**Input**: Feature specification from `/specs/001-customer-success-fte/spec.md`

## Summary

Build a 24/7 AI Customer Success agent handling Gmail, WhatsApp, and Web Form channels using OpenAI Agents SDK, FastAPI, PostgreSQL+pgvector, Kafka, and Kubernetes. The system replaces a $75K/year human FTE with an automated solution under $1K/year, implementing ticket-first workflow, cross-channel customer identification, sentiment analysis, escalation handling, and daily reporting.

## Technical Context

**Language/Version**: Python 3.11 (backend), TypeScript/React (web form)
**Primary Dependencies**: OpenAI Agents SDK (`openai-agents`), FastAPI, asyncpg, aiokafka, pydantic, pgvector, google-api-python-client, twilio, alembic
**Storage**: PostgreSQL 16 with pgvector extension (11 tables, IVFFlat vector indexes)
**Testing**: pytest (unit, integration, E2E), Locust (load testing), chaos testing (pod kills)
**Target Platform**: Linux server (Kubernetes cluster), Docker containers
**Project Type**: Web application (FastAPI backend + React frontend)
**Performance Goals**: <3s agent processing (p95), <500ms KB search, <100ms DB queries, 99.9% uptime
**Constraints**: <$1K/year operational cost, 48-72 hour dev window, 3 channels mandatory, English only
**Scale/Scope**: 200+ messages/day across 3 channels, 10+ cross-channel customers, 24-hour continuous test

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Gate | Principle | Status | Notes |
|------|-----------|--------|-------|
| G1 | I. Agent Factory Paradigm | PASS | Two-phase maturity model (Incubation -> Specialization) |
| G2 | II. Multi-Channel First | PASS | Gmail, WhatsApp, Web Form with correct identifiers |
| G3 | III. Five Formal Agent Skills | PASS | Knowledge Retrieval, Sentiment, Escalation, Channel Adaptation, Customer ID |
| G4 | IV. Ticket-First Interaction | PASS | 12-step workflow enforced, hooks validate ticket existence |
| G5 | V. Explicit Escalation Rules | PASS | 8 triggers defined with reason codes |
| G6 | VI. Production Tech Stack | PASS | OpenAI Agents SDK, FastAPI, PostgreSQL+pgvector, Kafka, K8s |
| G7 | VII. Database Schema | PASS | 11 tables with pgvector, all indexes defined |
| G8 | VIII. Tool Design Standards | PASS | 6+ tools with Pydantic schemas, @function_tool decorators |
| G9 | IX. Security and Compliance | PASS | No hardcoded secrets, webhook validation, rate limiting |
| G10 | X. Performance Standards | PASS | All targets specified with measurement methods |
| G11 | XI. Daily Reporting | PASS | Automated midnight UTC via Kafka metrics consumer |
| G12 | XII. Learning from Tickets | PASS | resolved_ticket_learnings table with embeddings |
| G13 | XIII. Common Mistakes Avoided | PASS | Config-first, error handling, channel-specific tests |
| G14 | XIV. Simplicity/YAGNI | PASS | Docker Compose fallback, SQLite for testing, ngrok for dev |

**Pre-Phase 0 Gate: ALL PASSED**

## Project Structure

### Documentation (this feature)

```text
specs/001-customer-success-fte/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
│   ├── openapi.yaml     # REST API contract
│   └── kafka-events.yaml # Event schemas
└── tasks.md             # Phase 2 output (via /sp.tasks)
```

### Source Code (repository root)

```text
src/
├── agent/                          # OpenAI Agents SDK implementation
│   ├── __init__.py
│   ├── customer_success_agent.py   # Main agent with system prompt
│   ├── tools.py                    # @function_tool definitions (6+ tools)
│   ├── prompts.py                  # System prompts with constraints
│   └── skills/                     # Formalized skill implementations
│       ├── __init__.py
│       ├── knowledge_retrieval.py
│       ├── sentiment_analysis.py
│       ├── escalation_decision.py
│       ├── channel_adaptation.py
│       └── customer_identification.py
├── api/                            # FastAPI application
│   ├── __init__.py
│   ├── main.py                     # App factory, middleware, CORS
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── webhooks.py             # Gmail + Twilio webhook endpoints
│   │   ├── support.py              # Web form submission + ticket status
│   │   ├── health.py               # Health checks + readiness probes
│   │   └── reports.py              # Daily report endpoints
│   └── middleware/
│       ├── __init__.py
│       ├── rate_limiter.py
│       └── auth.py
├── channels/                       # Channel handler implementations
│   ├── __init__.py
│   ├── base.py                     # Abstract channel handler
│   ├── gmail_handler.py            # Gmail API + OAuth 2.0
│   ├── whatsapp_handler.py         # Twilio WhatsApp API
│   └── webform_handler.py          # Web form processing
├── database/                       # PostgreSQL + pgvector
│   ├── __init__.py
│   ├── connection.py               # asyncpg connection pool
│   ├── models.py                   # Pydantic models
│   ├── queries.py                  # Query functions
│   ├── schema.sql                  # Full DDL from constitution
│   └── migrations/                 # Alembic migrations
│       ├── env.py
│       └── versions/
├── workers/                        # Kafka consumers
│   ├── __init__.py
│   ├── message_processor.py        # Main message processing worker
│   ├── metrics_collector.py        # Metrics aggregation worker
│   └── report_generator.py         # Daily report generation
├── services/                       # Business logic layer
│   ├── __init__.py
│   ├── ticket_service.py           # Ticket CRUD
│   ├── customer_service.py         # Customer identification + merging
│   ├── knowledge_service.py        # Vector search + learning
│   ├── sentiment_service.py        # Sentiment analysis
│   └── escalation_service.py       # Escalation workflow
├── schemas/                        # Pydantic models (shared)
│   ├── __init__.py
│   ├── customer.py
│   ├── ticket.py
│   ├── message.py
│   ├── escalation.py
│   └── report.py
├── kafka/                          # Kafka client
│   ├── __init__.py
│   ├── producer.py
│   ├── consumer.py
│   └── topics.py                   # 8 topic definitions
├── config/
│   ├── __init__.py
│   └── settings.py                 # Pydantic BaseSettings
├── mcp_server.py                   # MCP server (incubation)
└── web-form/                       # React support form
    ├── package.json
    ├── tsconfig.json
    ├── src/
    │   ├── App.tsx
    │   ├── components/
    │   │   ├── SupportForm.tsx
    │   │   ├── TicketStatus.tsx
    │   │   └── FormField.tsx
    │   └── services/
    │       └── api.ts
    └── public/
        └── index.html

tests/
├── conftest.py
├── unit/
│   ├── test_agent.py
│   ├── test_tools.py
│   ├── test_skills.py
│   ├── test_sentiment.py
│   └── test_channel_formatting.py
├── integration/
│   ├── test_database.py
│   ├── test_kafka.py
│   ├── test_channels.py
│   └── test_ticket_workflow.py
├── e2e/
│   ├── test_web_form_flow.py
│   ├── test_email_flow.py
│   ├── test_whatsapp_flow.py
│   └── test_cross_channel.py
└── load/
    └── locustfile.py

k8s/
├── namespace.yaml
├── configmap.yaml
├── secrets.yaml
├── deployment-api.yaml
├── deployment-worker.yaml
├── service.yaml
├── ingress.yaml
├── hpa-api.yaml
└── hpa-worker.yaml

Dockerfile
Dockerfile.worker
docker-compose.yml
requirements.txt
alembic.ini
.env.example
README.md
```

**Structure Decision**: Web application pattern. FastAPI backend serves REST API with webhook handlers for Gmail/Twilio, processes messages asynchronously via Kafka workers. React frontend is a standalone support form component. Separate API and worker K8s deployments enable independent scaling via HPA.

## Complexity Tracking

> No constitution violations detected.

| Decision | Justification | Simplification Applied |
|----------|--------------|----------------------|
| Separate API + Worker deployments | Constitution mandates 8 Kafka topics | Could combine but Kafka requires dedicated consumers |
| React web form (separate build) | Constitution requires "Complete React/Next.js form" | Standalone CRA, not full Next.js app |
| 11 database tables | All mandated by constitution schema | No tables beyond required |

## Architecture Overview

### System Architecture

```
                    ┌──────────────────────────────────────────┐
                    │              INGRESS (TLS)                │
                    └──────────┬──────────┬────────────────────┘
                               │          │
                    ┌──────────▼──┐  ┌────▼──────────────┐
                    │ Web Form    │  │ FastAPI API        │
                    │ (React)     │  │ (3+ replicas)      │
                    │             │  │                    │
                    │ - Submit    │  │ /api/support/*     │
                    │ - Status    │──│ /webhooks/gmail    │
                    │             │  │ /webhooks/whatsapp │
                    └─────────────┘  │ /health            │
                                     └────────┬───────────┘
                                              │
                                     ┌────────▼───────────┐
                                     │    Kafka Broker     │
                                     │ 8 Topics:          │
                                     │ - tickets.incoming │
                                     │ - email.inbound    │
                                     │ - whatsapp.inbound │
                                     │ - webform.inbound  │
                                     │ - email.outbound   │
                                     │ - whatsapp.outbound│
                                     │ - escalations      │
                                     │ - metrics          │
                                     └────────┬───────────┘
                                              │
                              ┌───────────────┼───────────────┐
                              │               │               │
                    ┌─────────▼──┐  ┌─────────▼──┐  ┌────────▼───┐
                    │ Message    │  │ Metrics    │  │ Report    │
                    │ Processor  │  │ Collector  │  │ Generator │
                    │ (3+ pods)  │  │ (1 pod)    │  │ (1 pod)   │
                    └─────────┬──┘  └────────────┘  └────────────┘
                              │
                    ┌─────────▼──────────────────┐
                    │    OpenAI Agents SDK        │
                    │ Tools:                     │
                    │ - search_knowledge_base    │
                    │ - create_ticket            │
                    │ - get_customer_history     │
                    │ - analyze_sentiment        │
                    │ - escalate_to_human        │
                    │ - send_response            │
                    └─────────┬──────────────────┘
                              │
                    ┌─────────▼──────────────────┐
                    │ PostgreSQL 16 + pgvector    │
                    │ (11 tables, IVFFlat index)  │
                    └────────────────────────────┘
```

### Message Flow (12-Step Ticket-First Workflow)

```
Incoming Message (any channel)
    │
    ▼
[1] API receives webhook/form -> validates signature/token
    │
    ▼
[2] Produce to channel-specific Kafka inbound topic
    │
    ▼
[3] Message Processor consumes from topic
    │
    ├──> [4] Customer Identification Skill -> find/create customer
    ├──> [5] Create/Update Ticket -> PostgreSQL (BEFORE response)
    ├──> [6] Get Customer History -> cross-channel context
    ├──> [7] Knowledge Retrieval Skill -> pgvector similarity search
    ├──> [8] Sentiment Analysis Skill -> score 0.0-1.0
    ├──> [9] Escalation Decision Skill -> check 8 triggers
    │     ├── YES -> escalations topic -> notify human + ack customer
    │     └── NO -> continue
    ├──> [10] Generate Response -> OpenAI Agents SDK
    ├──> [11] Channel Adaptation Skill -> format for target channel
    ├──> [12] Produce to outbound topic -> send via channel API
    └──> [13] Update ticket + produce to metrics topic
```

## Key Design Decisions

### D1: Async-First Architecture
- **Decision**: All I/O uses async/await (asyncpg, aiokafka, httpx)
- **Rationale**: Constitution requires <3s processing; async prevents blocking
- **Alternative rejected**: Synchronous with threading - harder to scale

### D2: Service Layer Pattern
- **Decision**: Business logic in `services/` layer, separate from API routes and agent tools
- **Rationale**: Tools and API routes both call services - no duplication; testable
- **Alternative rejected**: Logic directly in tools - untestable, duplicated

### D3: Kafka for Channel Decoupling
- **Decision**: API produces to Kafka, workers consume - no sync processing in API
- **Rationale**: Constitution mandates 8 Kafka topics; keeps API responsive
- **Alternative rejected**: Direct processing in API - blocks webhook responses

### D4: pgvector with IVFFlat Index
- **Decision**: 1536-dim OpenAI ada-002 embeddings with IVFFlat indexing
- **Rationale**: Constitution specifies pgvector; IVFFlat = fast approximate NN
- **Alternative rejected**: HNSW - higher memory, unnecessary at this scale

### D5: Docker Compose Fallback
- **Decision**: Full docker-compose.yml for local dev; K8s for production
- **Rationale**: Constitution XIV pragmatism; fallback if K8s issues arise
- **Alternative rejected**: K8s only - too risky for 48-hour hackathon

### D6: Standalone React Form
- **Decision**: React form as standalone embeddable component
- **Rationale**: Constitution requires "Complete React/Next.js form"; faster to build
- **Alternative rejected**: Full Next.js SSR - over-engineered for a support form

## Implementation Phases

### Phase 1: Foundation (Incubation)
1. Set up PostgreSQL + pgvector with full schema (11 tables)
2. Implement database connection pool and query layer
3. Build knowledge base seeding from `context/product-docs.md`
4. Create sentiment analysis using OpenAI
5. Build MCP server with all 6+ tools (prototype mode)

### Phase 2: Channel Handlers
1. Implement abstract channel handler base class
2. Build Gmail handler (OAuth 2.0 + Pub/Sub webhooks)
3. Build WhatsApp handler (Twilio + signature validation)
4. Build Web Form handler (FastAPI endpoint)
5. Build React support form component

### Phase 3: Agent Core (Specialization)
1. Implement OpenAI Agents SDK agent with system prompt
2. Convert tools to @function_tool with Pydantic schemas
3. Implement all 5 formal skills
4. Build message processor Kafka worker
5. Implement ticket-first 12-step workflow

### Phase 4: Infrastructure
1. Set up Kafka with 8 topics
2. Build metrics collector and report generator workers
3. Create Kubernetes manifests
4. Create Docker Compose for local development
5. Configure HPA autoscaling

### Phase 5: Testing and Hardening
1. Unit tests for all skills and tools
2. Integration tests for database, Kafka, channels
3. E2E tests for all 3 channel flows + cross-channel
4. Load tests with Locust
5. 24-hour multi-channel test

## Risk Mitigation

| Risk | Mitigation | Fallback |
|------|-----------|----------|
| Gmail OAuth complexity | Service account for dev | IMAP polling |
| Twilio sandbox limits | Test within rate limits | Mock Twilio |
| Kafka setup complexity | Docker Compose pre-configured | asyncio.Queue |
| K8s deployment issues | Docker Compose as fallback | Constitution XIV |
| pgvector index build | Seed <1000 entries | Exact search |
| OpenAI rate limits | Exponential backoff | Cache responses |

## Post-Design Constitution Re-Check

| Gate | Principle | Status |
|------|-----------|--------|
| G1 | Agent Factory Paradigm | PASS |
| G2 | Multi-Channel First | PASS |
| G3 | Five Formal Skills | PASS |
| G4 | Ticket-First | PASS |
| G5 | Escalation Rules | PASS |
| G6 | Tech Stack | PASS |
| G7 | Database Schema | PASS |
| G8 | Tool Design | PASS |
| G9 | Security | PASS |
| G10 | Performance | PASS |
| G11 | Daily Reporting | PASS |
| G12 | Learning | PASS |
| G13 | Mistakes Avoided | PASS |
| G14 | Simplicity | PASS |

**Post-Design Gate: ALL PASSED**
