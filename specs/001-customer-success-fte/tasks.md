# Tasks: Customer Success Digital FTE

**Input**: Design documents from `/specs/001-customer-success-fte/`
**Prerequisites**: plan.md (loaded), spec.md (loaded), research.md (loaded), data-model.md (loaded), contracts/ (loaded)

**Organization**: Tasks grouped by user story for independent implementation and testing. 7 user stories: 3×P1, 2×P2, 2×P3.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story (US1-US7) or INFRA for shared infrastructure
- Include exact file paths in descriptions

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization, dependencies, Docker infrastructure

- [x] T001 [INFRA] Create project directory structure per plan.md (src/agent/, src/api/, src/channels/, src/database/, src/workers/, src/services/, src/schemas/, src/kafka/, src/config/, src/web-form/, tests/, k8s/)
- [x] T002 [INFRA] Create `requirements.txt` with all Python dependencies: fastapi, uvicorn, asyncpg, aiokafka, openai, openai-agents, pydantic, pydantic-settings, google-api-python-client, google-auth-oauthlib, twilio, pgvector, alembic, httpx, python-multipart, pytest, pytest-asyncio, locust
- [x] T003 [P] [INFRA] Create `.env.example` with all required environment variables (OPENAI_API_KEY, DATABASE_URL, KAFKA_BOOTSTRAP_SERVERS, GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_NUMBER)
- [x] T004 [P] [INFRA] Create `docker-compose.yml` with PostgreSQL 16 (pgvector extension), Kafka + Zookeeper, and topic auto-creation for all 9 topics (8 required + DLQ)
- [x] T005 [P] [INFRA] Create `Dockerfile` for API service (Python 3.11, FastAPI, uvicorn)
- [x] T006 [P] [INFRA] Create `Dockerfile.worker` for worker services (Python 3.11, Kafka consumers)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**CRITICAL**: No user story work can begin until this phase is complete

### Configuration & Database

- [x] T007 [INFRA] Implement settings module in `src/config/settings.py` using Pydantic BaseSettings (all env vars, defaults, validation)
- [x] T008 [INFRA] Implement database connection pool in `src/database/connection.py` using asyncpg (create_pool, min_size=5, max_size=20, startup/shutdown lifecycle)
- [x] T009 [INFRA] Create full database schema in `src/database/schema.sql` — all 11 tables from data-model.md: customers, customer_identifiers, conversations, messages, tickets, escalations, knowledge_base, resolved_ticket_learnings, channel_configs, agent_metrics, daily_reports. Include pgvector extension, all indexes, constraints, and IVFFlat vector indexes
- [x] T010 [INFRA] Set up Alembic migrations framework in `alembic.ini` and `src/database/migrations/env.py` with initial migration from schema.sql

### Pydantic Schemas (shared models)

- [x] T011 [P] [INFRA] Create customer schemas in `src/schemas/customer.py` — CustomerCreate, CustomerResponse, CustomerIdentifier, CustomerMergeRequest
- [x] T012 [P] [INFRA] Create ticket schemas in `src/schemas/ticket.py` — TicketCreate, TicketResponse, TicketDetail, TicketStatusUpdate
- [x] T013 [P] [INFRA] Create message schemas in `src/schemas/message.py` — MessageCreate, MessageResponse, MessageSummary
- [x] T014 [P] [INFRA] Create escalation schemas in `src/schemas/escalation.py` — EscalationCreate, EscalationResponse, EscalationContext
- [x] T015 [P] [INFRA] Create report schemas in `src/schemas/report.py` — DailyReport, ChannelMetrics, SentimentTrend

### Database Queries

- [x] T016 [INFRA] Implement database query functions in `src/database/queries.py` — CRUD for customers, tickets, conversations, messages, escalations, knowledge_base. Include vector similarity search query for knowledge_base and resolved_ticket_learnings

### Kafka Infrastructure

- [x] T017 [INFRA] Define Kafka topics constants in `src/kafka/topics.py` — all 9 topics from kafka-events.yaml (fte.tickets.incoming, fte.channels.email.inbound, fte.channels.whatsapp.inbound, fte.channels.webform.inbound, fte.channels.email.outbound, fte.channels.whatsapp.outbound, fte.escalations, fte.metrics, fte.dlq)
- [x] T018 [INFRA] Implement Kafka producer in `src/kafka/producer.py` — AIOKafkaProducer with JSON serialization, send_and_wait helper, connection lifecycle
- [x] T019 [INFRA] Implement Kafka consumer base in `src/kafka/consumer.py` — AIOKafkaConsumer with manual offset commits, DLQ routing on failure, consumer group support, graceful shutdown

### FastAPI Application Shell

- [x] T020 [INFRA] Create FastAPI app factory in `src/api/main.py` — CORS middleware, startup/shutdown events (DB pool, Kafka producer), error handlers, OpenAPI metadata
- [x] T021 [P] [INFRA] Create health check routes in `src/api/routes/health.py` — GET /health (basic), GET /health/ready (checks DB, Kafka, OpenAI connectivity)
- [x] T022 [P] [INFRA] Create rate limiter middleware in `src/api/middleware/rate_limiter.py` — in-memory token bucket, configurable per-endpoint limits

### Core Services

- [x] T023 [INFRA] Implement ticket service in `src/services/ticket_service.py` — create_ticket, update_status, get_by_id, get_by_customer, close_abandoned (24h inactivity per FR-013a)
- [x] T024 [INFRA] Implement customer service in `src/services/customer_service.py` — find_or_create_by_email, find_or_create_by_phone, get_customer_history, merge_customers (explicit identifier mention per FR-009)
- [x] T025 [INFRA] Implement knowledge service in `src/services/knowledge_service.py` — search (pgvector cosine similarity), get_by_category, update_usage_count, seed_from_docs, generate_embedding (OpenAI ada-002)

### Data Seeding

- [x] T026 [INFRA] Create product documentation file at `context/product-docs.md` — CloudFlow SaaS product docs (~50 entries covering features, pricing FAQ redirects, troubleshooting, API docs, getting started)
- [x] T027 [INFRA] Create sample tickets file at `context/sample-tickets.json` — 55 sample tickets across all categories and channels with customer data
- [x] T028 [INFRA] Create brand voice file at `context/brand-voice.md` — channel response templates (email formal with greeting/signature, WhatsApp concise/conversational, web semi-formal), company name, support email
- [x] T029 [INFRA] Implement knowledge base seeder in `src/database/seed_knowledge_base.py` — parse product-docs.md, generate embeddings via OpenAI ada-002, insert into knowledge_base table, seed channel_configs (3 rows), seed sample customers and tickets

**Checkpoint**: Foundation ready — DB, Kafka, API shell, core services, schemas all operational. User story implementation can begin.

---

## Phase 3: User Story 1 — Web Form Submission (Priority: P1) MVP

**Goal**: Customer submits web form, receives ticket ID immediately, gets email response within 5 minutes

**Independent Test**: POST to /api/support/submit with product question, verify ticket created and email response sent

### Tests for User Story 1

- [x] T030 [P] [US1] Unit test for web form handler in `tests/unit/test_webform_handler.py` — validate form parsing, ticket creation, Kafka produce
- [x] T031 [P] [US1] Unit test for channel formatting (web/email) in `tests/unit/test_channel_formatting.py` — email format with greeting/signature, word limit compliance (500 words max)
- [x] T032 [P] [US1] Integration test for web form flow in `tests/integration/test_ticket_workflow.py` — submit form → ticket created → message processed → response generated

### Implementation for User Story 1

- [x] T033 [US1] Implement web form handler in `src/channels/webform_handler.py` — parse SupportFormSubmission, produce to fte.channels.webform.inbound topic
- [x] T034 [US1] Implement support form API route in `src/api/routes/support.py` — POST /api/support/submit (validate, create ticket per FR-010/FR-037, produce to Kafka, return TicketCreatedResponse with ticket_id)
- [x] T035 [US1] Implement ticket status API route in `src/api/routes/support.py` — GET /api/support/ticket/{ticket_id} (return TicketDetail with conversation history per FR-013)
- [x] T036 [US1] Implement abstract channel handler base in `src/channels/base.py` — BaseChannelHandler with abstract methods: parse_message, format_response, send_response, validate_webhook
- [x] T037 [US1] Implement channel adaptation skill in `src/agent/skills/channel_adaptation.py` — format response for target channel (email formal with greeting/signature per FR-017, WhatsApp concise <160 chars per FR-016, web semi-formal <300 words)
- [x] T038 [US1] Implement knowledge retrieval skill in `src/agent/skills/knowledge_retrieval.py` — pgvector similarity search, return top-K results, track usage_count per FR-032
- [x] T039 [US1] Implement agent system prompt in `src/agent/prompts.py` — constraints from FR-033 to FR-036 (no competitors, no feature promises, no refunds, no legal/medical/financial advice), channel-aware formatting instructions
- [x] T040 [US1] Implement agent tools in `src/agent/tools.py` — @function_tool decorators for: search_knowledge_base, create_ticket, get_customer_history, analyze_sentiment, escalate_to_human, send_response (6 tools per plan)
- [x] T041 [US1] Implement main Customer Success agent in `src/agent/customer_success_agent.py` — Agent class with system prompt, all tools, gpt-4o-mini model, run() method for processing messages
- [x] T042 [US1] Implement message processor worker in `src/workers/message_processor.py` — Kafka consumer for fte.channels.*.inbound topics, 12-step ticket-first workflow (identify customer → create ticket → search KB → sentiment → escalation check → generate response → format → send → log → update)
- [x] T043 [US1] Implement email sending for web form responses in `src/channels/gmail_handler.py` — send_email method (for web form responses delivered via email per FR-005 exception). OAuth 2.0 setup, proper greeting/signature per FR-017

### React Web Form

- [x] T044 [P] [US1] Initialize React project in `src/web-form/` — Create React App with TypeScript, package.json, tsconfig.json
- [x] T045 [US1] Implement SupportForm component in `src/web-form/src/components/SupportForm.tsx` — fields: name, email, subject, category (dropdown), priority (dropdown), message (with counter). Validation, loading/success/error states
- [x] T046 [US1] Implement TicketStatus component in `src/web-form/src/components/TicketStatus.tsx` — ticket ID lookup, display status and conversation history
- [x] T047 [US1] Implement API service in `src/web-form/src/services/api.ts` — submitForm(), getTicketStatus() calling FastAPI endpoints
- [x] T048 [US1] Implement App component in `src/web-form/src/App.tsx` — route between SupportForm and TicketStatus views

**Checkpoint**: Web form submission works end-to-end. Customer submits form → gets ticket ID → receives email response. This is the MVP.

---

## Phase 4: User Story 2 — WhatsApp Support (Priority: P1)

**Goal**: Customer sends WhatsApp message, receives concise response within 30 seconds

**Independent Test**: Send WhatsApp message "How do I reset my password?", verify response received within 30 seconds

### Tests for User Story 2

- [x] T049 [P] [US2] Unit test for WhatsApp handler in `tests/unit/test_whatsapp_handler.py` — Twilio signature validation, message parsing, response formatting (<160 chars)
- [x] T050 [P] [US2] Integration test for WhatsApp flow in `tests/integration/test_channels.py` — simulate Twilio webhook → ticket created → response sent

### Implementation for User Story 2

- [x] T051 [US2] Implement WhatsApp handler in `src/channels/whatsapp_handler.py` — Twilio signature validation (HMAC-SHA1), parse form data (From, Body, MessageSid), format concise responses (<160 chars preferred per FR-016), send via twilio.messages.create()
- [x] T052 [US2] Implement WhatsApp webhook route in `src/api/routes/webhooks.py` — POST /webhooks/whatsapp (validate X-Twilio-Signature, parse form, produce to fte.channels.whatsapp.inbound, return 200 immediately)
- [x] T053 [US2] Add WhatsApp outbound consumer to message processor — consume from fte.channels.whatsapp.outbound, send via Twilio API, update message delivery_status
- [x] T054 [US2] Handle "human" and "agent" keywords for escalation per acceptance scenario 3 — detect in message processor, trigger escalation with reason "human_requested" per FR-023

**Checkpoint**: WhatsApp support works end-to-end. Customer sends WhatsApp → gets ticket + concise response.

---

## Phase 5: User Story 3 — Email Support via Gmail (Priority: P1)

**Goal**: Customer sends email, receives formal threaded response with greeting and signature

**Independent Test**: Send email about API usage, verify formal threaded response received

### Tests for User Story 3

- [x] T055 [P] [US3] Unit test for Gmail handler in `tests/unit/test_gmail_handler.py` — OAuth token validation, email parsing, thread management, formal formatting
- [x] T056 [P] [US3] Integration test for email flow in `tests/integration/test_channels.py` — simulate Gmail Pub/Sub notification → email fetched → ticket created → threaded response sent

### Implementation for User Story 3

- [x] T057 [US3] Implement Gmail handler in `src/channels/gmail_handler.py` — OAuth 2.0 token management, Pub/Sub push notification handling, fetch message via users.messages.get(), parse sender/subject/body, reply in same thread (threadId), proper greeting and signature per FR-017
- [x] T058 [US3] Implement Gmail webhook route in `src/api/routes/webhooks.py` — POST /webhooks/gmail (validate OAuth token, decode Pub/Sub notification, produce to fte.channels.email.inbound, return 200)
- [x] T059 [US3] Add email outbound consumer to message processor — consume from fte.channels.email.outbound, send via Gmail API in same thread, update delivery_status
- [x] T060 [US3] Implement Gmail Pub/Sub watch setup script — `python -m scripts.setup_gmail_watch --setup` command to configure Gmail mailbox watch with Pub/Sub topic

**Checkpoint**: All 3 P1 channels (Web Form, WhatsApp, Email) working independently. Core MVP complete.

---

## Phase 6: User Story 4 — Cross-Channel Conversation Continuity (Priority: P2)

**Goal**: Customer recognized across channels with unified history accessible to agent

**Independent Test**: Contact via email, then WhatsApp from linked phone — verify system references prior interaction

### Tests for User Story 4

- [x] T061 [P] [US4] Unit test for customer identification in `tests/unit/test_customer_identification.py` — email lookup, phone lookup, customer merging on explicit mention (FR-009)
- [x] T062 [P] [US4] E2E test for cross-channel flow in `tests/e2e/test_cross_channel.py` — email contact → WhatsApp contact with email mention → verify unified history

### Implementation for User Story 4

- [x] T063 [US4] Implement customer identification skill in `src/agent/skills/customer_identification.py` — lookup by email (primary), lookup by phone, create new customer, link identifiers via customer_identifiers table (FR-006, FR-007)
- [x] T064 [US4] Implement customer record merging in `src/services/customer_service.py` — merge when customer explicitly provides other identifier (e.g., states email in WhatsApp message per FR-009). Update all related conversations, tickets, identifiers to point to merged record
- [x] T065 [US4] Update message processor to use customer identification — call customer_identification skill before ticket creation (step 4 in 12-step workflow), pass unified history to agent context (FR-008)
- [x] T066 [US4] Add cross-channel context to agent prompt — include previous channel interactions in system prompt context so agent can reference "your earlier email" naturally

**Checkpoint**: Cross-channel recognition working. Customer contacts via multiple channels and system maintains unified view.

---

## Phase 7: User Story 5 — Automatic Escalation (Priority: P2)

**Goal**: System detects escalation triggers and hands off to human support with full context

**Independent Test**: Send "I want a refund" — verify escalation occurs with customer acknowledgment

### Tests for User Story 5

- [x] T067 [P] [US5] Unit test for sentiment analysis in `tests/unit/test_sentiment.py` — score calculation (0.0-1.0), trend tracking (improving/stable/declining), negative threshold detection (<0.3)
- [x] T068 [P] [US5] Unit test for escalation decision in `tests/unit/test_escalation.py` — all 8 trigger types (pricing, refund, legal, sentiment, human request, info unavailable, recurring, inappropriate)
- [x] T069 [P] [US5] E2E test for escalation flow in `tests/e2e/test_escalation.py` — send escalation-triggering message → verify ticket status=escalated, customer receives acknowledgment, escalation record created with context

### Implementation for User Story 5

- [x] T070 [US5] Implement sentiment analysis skill in `src/agent/skills/sentiment_analysis.py` — score 0.0-1.0 via OpenAI, track conversation trend (improving/stable/declining per FR-019), trigger escalation when <0.3 (FR-020)
- [x] T071 [US5] Implement escalation decision skill in `src/agent/skills/escalation_decision.py` — check all 8 triggers: pricing keywords (FR-021), refund/cancellation (FR-021), legal terms (FR-022), human request (FR-023), info unavailable after 2 searches (FR-024), negative sentiment (FR-020)
- [x] T072 [US5] Implement escalation service in `src/services/escalation_service.py` — create_escalation (full context snapshot per FR-025), send_customer_acknowledgment (FR-026), produce to fte.escalations topic, update ticket status to "escalated"
- [x] T073 [US5] Implement sentiment service in `src/services/sentiment_service.py` — analyze_message (OpenAI sentiment), update_conversation_sentiment, get_sentiment_trend, produce sentiment metrics to fte.metrics
- [x] T074 [US5] Integrate escalation into message processor workflow — after sentiment analysis (step 8) and escalation check (step 9), branch to escalation flow if triggered. Skip response generation, send acknowledgment instead

**Checkpoint**: Escalation triggers working across all channels. Pricing, refund, legal, sentiment, and human-request escalations all functional.

---

## Phase 8: User Story 6 — Daily Sentiment Reporting (Priority: P3)

**Goal**: Automated daily report at midnight UTC with sentiment metrics, escalation rates, channel breakdown

**Independent Test**: Process 50+ messages, trigger report generation, verify accurate metrics

### Tests for User Story 6

- [x] T075 [P] [US6] Unit test for report generation in `tests/unit/test_report.py` — metric aggregation, channel breakdown calculation, top topics extraction
- [x] T076 [P] [US6] Integration test for reporting pipeline in `tests/integration/test_reporting.py` — produce metrics events → metrics collector aggregates → report generator creates daily_reports row

### Implementation for User Story 6

- [x] T077 [US6] Implement metrics collector worker in `src/workers/metrics_collector.py` — Kafka consumer for fte.metrics topic, aggregate metrics to agent_metrics table (hourly granularity), track: response_time_ms, sentiment_score, escalation_event, ticket_created, ticket_resolved, knowledge_search_latency_ms, channel_message_processed
- [x] T078 [US6] Implement report generator worker in `src/workers/report_generator.py` — scheduled at midnight UTC, query agent_metrics for past 24h, compute: total_conversations, avg_sentiment, escalation_count/rate, resolution_rate, avg_response_time, channel_breakdown, top_topics, sentiment_trend. Insert into daily_reports table (FR-027, FR-028, FR-029)
- [x] T079 [US6] Implement report API routes in `src/api/routes/reports.py` — GET /api/reports/daily?date=YYYY-MM-DD (fetch from daily_reports), POST /api/reports/daily/generate (manual trigger)
- [x] T080 [US6] Add metrics production to message processor — produce to fte.metrics topic at each processing step (ticket creation, sentiment score, response time, escalation events, KB search latency)

**Checkpoint**: Automated daily reports generating with accurate metrics. Manual report generation also available via API.

---

## Phase 9: User Story 7 — Learning from Resolved Tickets (Priority: P3)

**Goal**: System stores successful resolutions and uses them to enhance future responses

**Independent Test**: Resolve tickets with 4+ satisfaction, verify similar future queries reference learned patterns

### Tests for User Story 7

- [x] T081 [P] [US7] Unit test for learning pipeline in `tests/unit/test_learning.py` — extract query-response pairs, embed queries, store in resolved_ticket_learnings, satisfaction threshold (4+)
- [x] T082 [P] [US7] Integration test for learning retrieval in `tests/integration/test_learning.py` — store learned pattern → query similar question → verify learned response appears in search results

### Implementation for User Story 7

- [x] T083 [US7] Implement satisfaction rating collection — after ticket resolution, send inline follow-up message "Rate your experience 1-5" in same channel (FR-032a). Update ticket satisfaction_score on response
- [x] T084 [US7] Implement learning pipeline in `src/services/learning_service.py` — on ticket resolution with satisfaction >= 4: extract original query + successful response, generate embedding, store in resolved_ticket_learnings table (FR-030)
- [x] T085 [US7] Enhance knowledge search with learned patterns — include resolved_ticket_learnings in vector similarity search, rank by satisfaction_score (FR-031), merge results with knowledge_base entries
- [x] T086 [US7] Implement KB effectiveness tracking in `src/services/knowledge_service.py` — increment usage_count when KB entry retrieved, update helpfulness_score based on ticket satisfaction (FR-032)

**Checkpoint**: Learning loop complete. High-satisfaction resolutions feed back into knowledge search.

---

## Phase 10: Polish & Cross-Cutting Concerns

**Purpose**: Infrastructure hardening, testing, deployment

### Kubernetes Deployment

- [ ] T087 [P] [INFRA] Create K8s namespace in `k8s/namespace.yaml` — customer-fte namespace
- [ ] T088 [P] [INFRA] Create K8s configmap in `k8s/configmap.yaml` — non-secret configuration
- [ ] T089 [P] [INFRA] Create K8s secrets in `k8s/secrets.yaml` — template for API keys and credentials
- [ ] T090 [P] [INFRA] Create API deployment in `k8s/deployment-api.yaml` — 3+ replicas, resource limits, health/readiness probes pointing to /health and /health/ready
- [ ] T091 [P] [INFRA] Create worker deployment in `k8s/deployment-worker.yaml` — message-processor (3+ pods), metrics-collector (1 pod), report-generator (1 pod)
- [ ] T092 [P] [INFRA] Create K8s service and ingress in `k8s/service.yaml` and `k8s/ingress.yaml` — TLS termination, path routing
- [ ] T093 [P] [INFRA] Create HPA configs in `k8s/hpa-api.yaml` and `k8s/hpa-worker.yaml` — CPU/memory-based autoscaling

### End-to-End Tests

- [ ] T094 [P] [US1] E2E test for web form flow in `tests/e2e/test_web_form_flow.py` — submit form → verify ticket → verify email response within 5 min
- [ ] T095 [P] [US3] E2E test for email flow in `tests/e2e/test_email_flow.py` — send email → verify ticket → verify threaded response
- [ ] T096 [P] [US2] E2E test for WhatsApp flow in `tests/e2e/test_whatsapp_flow.py` — send WhatsApp → verify ticket → verify response within 30s

### Load Testing

- [ ] T097 [INFRA] Create Locust load test in `tests/load/locustfile.py` — simulate 200+ messages/day across 3 channels, verify <3s p95 processing, no message loss (SC-005, SC-008)

### Test Configuration

- [ ] T098 [INFRA] Create test fixtures in `tests/conftest.py` — async DB pool fixture, Kafka producer/consumer mocks, sample customer/ticket data, FastAPI test client

### Conversation Abandonment

- [ ] T099 [INFRA] Implement abandoned conversation cleanup — scheduled task to close tickets with 24h inactivity (FR-013a), set resolution_type to "abandoned", can run as periodic task in report_generator worker

### Documentation

- [ ] T100 [INFRA] Create README.md — project overview, quick setup instructions, architecture diagram, link to quickstart.md for detailed setup

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 (Setup)**: No dependencies — start immediately
- **Phase 2 (Foundational)**: Depends on Phase 1 — BLOCKS all user stories
- **Phase 3 (US1 Web Form)**: Depends on Phase 2 — MVP delivery target
- **Phase 4 (US2 WhatsApp)**: Depends on Phase 2; shares base handler from T036 (US1)
- **Phase 5 (US3 Email)**: Depends on Phase 2; Gmail handler partially built in US1 (T043)
- **Phase 6 (US4 Cross-Channel)**: Depends on Phases 3-5 (needs all channels active)
- **Phase 7 (US5 Escalation)**: Depends on Phase 2; can parallel with US1-US3
- **Phase 8 (US6 Reporting)**: Depends on Phase 2; can parallel with US1-US5
- **Phase 9 (US7 Learning)**: Depends on Phase 2; needs ticket resolution flow from US1
- **Phase 10 (Polish)**: Depends on all prior phases

### Critical Path

```
Phase 1 → Phase 2 → Phase 3 (US1/MVP) → Phase 4 (US2) → Phase 5 (US3) → Phase 6 (US4)
                  ↘ Phase 7 (US5 - can parallel with US1-US3)
                  ↘ Phase 8 (US6 - can parallel with US1-US5)
                  ↘ Phase 9 (US7 - needs US1 ticket flow)
```

### Within Each User Story

1. Tests written first (RED phase)
2. Models/schemas before services
3. Services before API routes
4. Channel handler before webhook route
5. Agent integration before E2E verification

### Task Dependencies (Key)

| Task | Depends On | Reason |
|------|-----------|--------|
| T007-T029 | T001-T006 | Foundation needs project structure |
| T033-T048 | T007-T029 | US1 needs all foundation services |
| T051-T054 | T036 | WhatsApp handler extends base handler |
| T057-T060 | T043 | Email handler extends Gmail setup from US1 |
| T063-T066 | T033-T060 | Cross-channel needs all channels |
| T070-T074 | T023-T025 | Escalation needs ticket + knowledge services |
| T077-T080 | T017-T019 | Reporting needs Kafka infrastructure |
| T083-T086 | T023, T025 | Learning needs ticket + knowledge services |

### Parallel Opportunities

```bash
# Phase 1 — all can run in parallel:
T003, T004, T005, T006

# Phase 2 — schemas can run in parallel:
T011, T012, T013, T014, T015

# Phase 2 — infrastructure can parallel:
T017, T021, T022

# Phase 3 (US1) — tests can run in parallel:
T030, T031, T032

# Phase 3 (US1) — React components can parallel with backend:
T044, T045, T046, T047, T048

# Phase 7 (US5) — can run in parallel with Phases 3-5:
T067-T074

# Phase 8 (US6) — can run in parallel with Phases 3-7:
T075-T080

# Phase 10 — K8s manifests all parallel:
T087, T088, T089, T090, T091, T092, T093
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete Phase 1: Setup
2. Complete Phase 2: Foundational (CRITICAL — blocks all stories)
3. Complete Phase 3: User Story 1 (Web Form)
4. **STOP and VALIDATE**: Submit web form, verify ticket created, verify email response
5. Demo-ready MVP

### P1 Channel Completion

6. Complete Phase 4: User Story 2 (WhatsApp)
7. Complete Phase 5: User Story 3 (Email)
8. **VALIDATE**: All 3 channels independently functional

### P2 Enhancement

9. Complete Phase 7: User Story 5 (Escalation) — can interleave with channels
10. Complete Phase 6: User Story 4 (Cross-Channel)
11. **VALIDATE**: Escalation triggers and cross-channel recognition working

### P3 Intelligence

12. Complete Phase 8: User Story 6 (Reporting)
13. Complete Phase 9: User Story 7 (Learning)
14. **VALIDATE**: Daily reports accurate, learning loop functional

### Production Hardening

15. Complete Phase 10: K8s, load tests, E2E tests, documentation

---

## Task Count Summary

| Phase | Story | Task Count |
|-------|-------|-----------|
| Phase 1 | Setup | 6 |
| Phase 2 | Foundation | 23 |
| Phase 3 | US1 Web Form (P1) | 19 |
| Phase 4 | US2 WhatsApp (P1) | 6 |
| Phase 5 | US3 Email (P1) | 6 |
| Phase 6 | US4 Cross-Channel (P2) | 6 |
| Phase 7 | US5 Escalation (P2) | 8 |
| Phase 8 | US6 Reporting (P3) | 6 |
| Phase 9 | US7 Learning (P3) | 6 |
| Phase 10 | Polish | 14 |
| **Total** | | **100** |

---

## Notes

- [P] tasks = different files, no dependencies — safe to parallelize
- [Story] label maps task to specific user story for traceability
- Each user story should be independently completable and testable
- Commit after each task or logical group
- Stop at any checkpoint to validate story independently
- FR references map to spec.md functional requirements
- All 14 constitution gates verified in plan.md (PASS)
