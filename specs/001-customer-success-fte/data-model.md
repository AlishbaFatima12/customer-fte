# Data Model: Customer Success Digital FTE

**Phase**: 1 - Design & Contracts
**Date**: 2026-02-03
**Source**: Constitution Section VII (Complete Database Schema)

## Entity Relationship Diagram

```
┌──────────────┐     ┌───────────────────┐     ┌──────────────┐
│  customers   │────<│customer_identifiers│     │channel_configs│
│              │     └───────────────────┘     └──────────────┘
│ id (PK)      │
│ email (UQ)   │──┐
│ phone        │  │
│ name         │  │
│ metadata     │  │
└──────────────┘  │
       │          │
       │ 1:N      │ 1:N
       ▼          ▼
┌──────────────┐  ┌──────────────┐
│conversations │  │   tickets    │
│              │  │              │
│ id (PK)      │  │ id (PK)      │
│ customer_id  │──│ customer_id  │
│ initial_chan  │  │ conversation │
│ status       │  │ source_chan   │
│ sentiment    │  │ status       │
│ topics[]     │  │ category     │
└──────────────┘  │ priority     │
       │          │ satisfaction │
       │ 1:N      └──────────────┘
       ▼                 │
┌──────────────┐         │ 1:N
│  messages    │         ▼
│              │  ┌──────────────┐
│ id (PK)      │  │ escalations  │
│ conversation │  │              │
│ channel      │  │ id (PK)      │
│ direction    │  │ ticket_id    │
│ role         │  │ reason       │
│ content      │  │ urgency      │
│ sentiment    │  │ context      │
│ delivery_st  │  └──────────────┘
└──────────────┘
                  ┌──────────────────────┐
                  │   knowledge_base     │
                  │                      │
                  │ id (PK)              │
                  │ title                │
                  │ content              │
                  │ embedding VECTOR(1536│)
                  │ usage_count          │
                  │ helpfulness_score    │
                  └──────────────────────┘

                  ┌──────────────────────┐
                  │resolved_ticket_learn │
                  │                      │
                  │ id (PK)              │
                  │ ticket_id (FK)       │
                  │ original_query       │
                  │ successful_response  │
                  │ embedding VECTOR(1536│)
                  └──────────────────────┘

                  ┌──────────────┐  ┌──────────────┐
                  │agent_metrics │  │daily_reports  │
                  │              │  │              │
                  │ date         │  │ report_date  │
                  │ metric_name  │  │ total_convos │
                  │ metric_value │  │ avg_sentiment│
                  │ channel      │  │ escalation_rt│
                  └──────────────┘  └──────────────┘
```

## Entities

### 1. customers

Primary customer record, unified across all channels.

| Field | Type | Constraints | Description |
|-------|------|------------|-------------|
| id | UUID | PK, auto-generated | Unique customer identifier |
| email | VARCHAR(255) | UNIQUE, nullable | Primary identifier (email) |
| phone | VARCHAR(50) | nullable | Phone number (WhatsApp) |
| name | VARCHAR(255) | nullable | Customer display name |
| created_at | TIMESTAMPTZ | DEFAULT NOW() | Record creation time |
| updated_at | TIMESTAMPTZ | DEFAULT NOW() | Last update time |
| metadata | JSONB | DEFAULT '{}' | Flexible additional data |

**Indexes**: `idx_customers_email(email)`, `idx_customers_phone(phone)`
**Validation**: Email format validated at API layer; phone normalized to E.164

### 2. customer_identifiers

Links multiple identifiers (email, phone, whatsapp) to a single customer for cross-channel matching.

| Field | Type | Constraints | Description |
|-------|------|------------|-------------|
| id | UUID | PK | Identifier record ID |
| customer_id | UUID | FK -> customers(id) CASCADE | Parent customer |
| identifier_type | VARCHAR(50) | NOT NULL | Type: 'email', 'phone', 'whatsapp' |
| identifier_value | VARCHAR(255) | NOT NULL | The actual identifier value |
| verified | BOOLEAN | DEFAULT FALSE | Whether identity is confirmed |
| created_at | TIMESTAMPTZ | DEFAULT NOW() | When linked |

**Unique constraint**: `(identifier_type, identifier_value)` - no duplicate identifiers
**Indexes**: `idx_customer_identifiers_value(identifier_value)`, `idx_customer_identifiers_customer(customer_id)`

### 3. conversations

A thread of messages between customer and system, potentially spanning multiple channels.

| Field | Type | Constraints | Description |
|-------|------|------------|-------------|
| id | UUID | PK | Conversation ID |
| customer_id | UUID | FK -> customers(id) CASCADE | Owner customer |
| initial_channel | VARCHAR(50) | NOT NULL | First contact channel |
| current_channel | VARCHAR(50) | nullable | Active channel |
| started_at | TIMESTAMPTZ | DEFAULT NOW() | When conversation began |
| ended_at | TIMESTAMPTZ | nullable | When resolved/closed |
| status | VARCHAR(50) | DEFAULT 'active' | active, resolved, escalated |
| sentiment_score | DECIMAL(3,2) | nullable | Current sentiment (0.00-1.00) |
| sentiment_trend | VARCHAR(20) | nullable | improving, stable, declining |
| resolution_type | VARCHAR(50) | nullable | ai_resolved, human_resolved, abandoned |
| escalated_to | VARCHAR(255) | nullable | Human agent assigned |
| escalation_reason | VARCHAR(100) | nullable | Reason code |
| topics_discussed | TEXT[] | nullable | Array of topic tags |
| metadata | JSONB | DEFAULT '{}' | Additional data |

**State Transitions**:
```
active -> resolved (AI solved it)
active -> escalated (triggers hit)
escalated -> resolved (human solved it)
active -> abandoned (timeout, no response)
```

**Indexes**: `idx_conversations_customer`, `idx_conversations_status`, `idx_conversations_channel`, `idx_conversations_started`

### 4. messages

Individual messages within conversations, with channel metadata and sentiment tracking.

| Field | Type | Constraints | Description |
|-------|------|------------|-------------|
| id | UUID | PK | Message ID |
| conversation_id | UUID | FK -> conversations(id) CASCADE | Parent conversation |
| channel | VARCHAR(50) | NOT NULL | email, whatsapp, web_form |
| direction | VARCHAR(20) | NOT NULL | inbound, outbound |
| role | VARCHAR(20) | NOT NULL | customer, agent, system |
| content | TEXT | NOT NULL | Raw message text |
| content_formatted | TEXT | nullable | Channel-formatted version |
| created_at | TIMESTAMPTZ | DEFAULT NOW() | Message timestamp |
| tokens_used | INTEGER | nullable | OpenAI tokens consumed |
| latency_ms | INTEGER | nullable | Processing latency |
| sentiment_score | DECIMAL(3,2) | nullable | Message-level sentiment |
| tool_calls | JSONB | DEFAULT '[]' | Agent tool invocations |
| channel_message_id | VARCHAR(255) | nullable | External ID (Gmail/Twilio) |
| delivery_status | VARCHAR(50) | DEFAULT 'pending' | pending, sent, delivered, read, failed |
| error_message | TEXT | nullable | Delivery error details |

**Indexes**: `idx_messages_conversation`, `idx_messages_channel`, `idx_messages_created`

### 5. tickets

Support tickets linked to conversations and customers. Core of the ticket-first workflow.

| Field | Type | Constraints | Description |
|-------|------|------------|-------------|
| id | UUID | PK | Ticket ID (shown to customer) |
| conversation_id | UUID | FK -> conversations(id) | Associated conversation |
| customer_id | UUID | FK -> customers(id) | Associated customer |
| source_channel | VARCHAR(50) | NOT NULL | Channel ticket was created from |
| subject | VARCHAR(500) | nullable | Ticket subject |
| category | VARCHAR(100) | nullable | general, technical, billing, feedback, bug_report |
| priority | VARCHAR(20) | DEFAULT 'medium' | low, medium, high, urgent |
| status | VARCHAR(50) | DEFAULT 'open' | open, in_progress, pending, resolved, escalated, closed |
| created_at | TIMESTAMPTZ | DEFAULT NOW() | Ticket creation |
| updated_at | TIMESTAMPTZ | DEFAULT NOW() | Last update |
| first_response_at | TIMESTAMPTZ | nullable | First response time (SLA metric) |
| resolved_at | TIMESTAMPTZ | nullable | Resolution time |
| resolution_notes | TEXT | nullable | How it was resolved |
| satisfaction_score | INTEGER | nullable | 1-5 rating |
| tags | TEXT[] | nullable | Ticket tags |

**State Transitions**:
```
open -> in_progress (agent processing)
in_progress -> pending (waiting for customer)
in_progress -> resolved (answered successfully)
in_progress -> escalated (trigger hit)
escalated -> resolved (human resolved)
resolved -> closed (after satisfaction survey or timeout)
pending -> in_progress (customer responds)
```

**Indexes**: `idx_tickets_customer`, `idx_tickets_status`, `idx_tickets_channel`, `idx_tickets_created`

### 6. escalations

Records of escalations to human support with full context.

| Field | Type | Constraints | Description |
|-------|------|------------|-------------|
| id | UUID | PK | Escalation ID |
| ticket_id | UUID | FK -> tickets(id) | Associated ticket |
| conversation_id | UUID | FK -> conversations(id) | Associated conversation |
| reason | VARCHAR(100) | NOT NULL | Escalation reason code |
| urgency | VARCHAR(20) | DEFAULT 'normal' | low, normal, high, critical |
| assigned_to | VARCHAR(255) | nullable | Human agent |
| created_at | TIMESTAMPTZ | DEFAULT NOW() | Escalation time |
| acknowledged_at | TIMESTAMPTZ | nullable | Human acknowledged |
| resolved_at | TIMESTAMPTZ | nullable | Human resolved |
| resolution_notes | TEXT | nullable | Resolution details |
| context | JSONB | nullable | Full conversation context snapshot |

**Reason Codes**: pricing_inquiry, refund_request, legal_compliance, negative_sentiment, human_requested, information_unavailable, recurring_issue, inappropriate_language

**Indexes**: `idx_escalations_ticket`

### 7. knowledge_base

Product documentation with vector embeddings for semantic search.

| Field | Type | Constraints | Description |
|-------|------|------------|-------------|
| id | UUID | PK | Entry ID |
| title | VARCHAR(500) | NOT NULL | Entry title |
| content | TEXT | NOT NULL | Full documentation text |
| category | VARCHAR(100) | nullable | Topic category |
| subcategory | VARCHAR(100) | nullable | Sub-topic |
| tags | TEXT[] | nullable | Search tags |
| embedding | VECTOR(1536) | nullable | OpenAI ada-002 embedding |
| usage_count | INTEGER | DEFAULT 0 | Times retrieved |
| helpfulness_score | DECIMAL(3,2) | nullable | Learned effectiveness |
| created_at | TIMESTAMPTZ | DEFAULT NOW() | Created |
| updated_at | TIMESTAMPTZ | DEFAULT NOW() | Updated |
| is_active | BOOLEAN | DEFAULT TRUE | Soft delete flag |

**Indexes**: `idx_knowledge_category(category)`, `idx_knowledge_embedding USING ivfflat (embedding vector_cosine_ops)`

### 8. resolved_ticket_learnings

Stores successful query-response pairs from highly-rated resolutions for continuous learning.

| Field | Type | Constraints | Description |
|-------|------|------------|-------------|
| id | UUID | PK | Learning ID |
| ticket_id | UUID | FK -> tickets(id) | Source ticket |
| original_query | TEXT | NOT NULL | Customer's original question |
| successful_response | TEXT | NOT NULL | Response that worked |
| category | VARCHAR(100) | nullable | Query category |
| channel | VARCHAR(50) | nullable | Source channel |
| satisfaction_score | INTEGER | nullable | Customer rating (4+) |
| embedding | VECTOR(1536) | nullable | Query embedding for similarity |
| created_at | TIMESTAMPTZ | DEFAULT NOW() | When learned |

**Trigger**: Created when ticket resolved with satisfaction_score >= 4
**Indexes**: `idx_learnings_embedding USING ivfflat (embedding vector_cosine_ops)`

### 9. channel_configs

Runtime configuration for each communication channel.

| Field | Type | Constraints | Description |
|-------|------|------------|-------------|
| id | UUID | PK | Config ID |
| channel | VARCHAR(50) | UNIQUE, NOT NULL | email, whatsapp, web_form |
| enabled | BOOLEAN | DEFAULT TRUE | Channel active flag |
| config | JSONB | NOT NULL | API keys, webhook URLs |
| response_template | TEXT | nullable | Response template |
| greeting_template | TEXT | nullable | Channel greeting |
| signature_template | TEXT | nullable | Channel signature |
| max_response_length | INTEGER | nullable | Character/word limit |
| created_at | TIMESTAMPTZ | DEFAULT NOW() | Created |
| updated_at | TIMESTAMPTZ | DEFAULT NOW() | Updated |

### 10. agent_metrics

Granular performance metrics for daily/hourly reporting.

| Field | Type | Constraints | Description |
|-------|------|------------|-------------|
| id | UUID | PK | Metric ID |
| date | DATE | NOT NULL | Metric date |
| hour | INTEGER | nullable | 0-23 for hourly breakdown |
| metric_name | VARCHAR(100) | NOT NULL | Metric identifier |
| metric_value | DECIMAL(10,4) | NOT NULL | Numeric value |
| channel | VARCHAR(50) | nullable | Channel filter |
| dimensions | JSONB | DEFAULT '{}' | Additional dimensions |
| recorded_at | TIMESTAMPTZ | DEFAULT NOW() | When recorded |

**Indexes**: `idx_metrics_date(date, metric_name)`

### 11. daily_reports

Pre-computed daily aggregate reports.

| Field | Type | Constraints | Description |
|-------|------|------------|-------------|
| id | UUID | PK | Report ID |
| report_date | DATE | UNIQUE, NOT NULL | Report date |
| total_conversations | INTEGER | | Daily conversation count |
| total_messages | INTEGER | | Daily message count |
| avg_sentiment_score | DECIMAL(3,2) | | Average sentiment |
| escalation_count | INTEGER | | Number of escalations |
| escalation_rate | DECIMAL(5,4) | | Escalations / total |
| resolution_rate | DECIMAL(5,4) | | Resolved / total |
| avg_response_time_ms | INTEGER | | Average response latency |
| channel_breakdown | JSONB | | Per-channel metrics |
| top_topics | JSONB | | Most discussed topics |
| sentiment_trend | VARCHAR(20) | | improving, stable, declining |
| generated_at | TIMESTAMPTZ | DEFAULT NOW() | Generation timestamp |

**Indexes**: `idx_reports_date(report_date)`

## Relationships Summary

| Relationship | Type | Cascade |
|-------------|------|---------|
| customers -> customer_identifiers | 1:N | DELETE CASCADE |
| customers -> conversations | 1:N | DELETE CASCADE |
| customers -> tickets | 1:N | - |
| conversations -> messages | 1:N | DELETE CASCADE |
| conversations -> tickets | 1:1 | - |
| conversations -> escalations | 1:N | - |
| tickets -> escalations | 1:N | - |
| tickets -> resolved_ticket_learnings | 1:N | - |

## Seeding Strategy

1. **channel_configs**: Seed 3 rows (email, whatsapp, web_form) with templates from `context/brand-voice.md`
2. **knowledge_base**: Parse `context/product-docs.md` into ~50 entries, generate embeddings, seed with `usage_count=0`
3. **customers**: Seed from `context/sample-tickets.json` (extract unique customers)
4. **tickets**: Seed 55 sample tickets from `context/sample-tickets.json`
