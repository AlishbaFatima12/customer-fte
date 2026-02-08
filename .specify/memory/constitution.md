# Customer Success Digital FTE Constitution

<!--
SYNC IMPACT REPORT
==================
Version change: 1.0.0 → 2.0.0
Changes in this version:
  - Added 5 Formal Agent Skills definitions
  - Added Daily Reporting requirements
  - Added Learning from Resolved Tickets feature
  - Added Complete Scoring Rubric (100 points)
  - Added 24-Hour Multi-Channel Test requirements
  - Added Detailed Exercise Hour Allocations
  - Added Common Transition Mistakes to avoid
  - Added Complete PostgreSQL Schema with pgvector
  - Added Web Form React Component requirements
  - Added Load Testing (Locust) requirements
  - Added Chaos Testing requirements
  - Added All 8 Kafka Topics
  - Added HPA Autoscaling configuration
  - Enhanced channel response length limits
  - Added Transition Test Suite requirements
Templates requiring updates:
  - /.specify/templates/plan-template.md: pending
  - /.specify/templates/spec-template.md: pending
  - /.specify/templates/tasks-template.md: pending
Follow-up TODOs: None
-->

## Project Overview

**Project Name**: Customer Success Digital FTE (Full-Time Equivalent)
**Hackathon**: The CRM Digital FTE Factory Final Hackathon 5
**Business Goal**: Build a 24/7 AI Customer Support Employee that handles customer inquiries across multiple channels at <$1,000/year vs $75,000/year for human FTE
**Duration**: 48-72 Development Hours
**Team Size**: 1 Student
**Difficulty**: Advanced
**Paradigm**: Agent Factory - General Agents (Claude Code) build Custom Agents (OpenAI Agents SDK)

**Reference**: [Agent Maturity Model](https://agentfactory.panaversity.org/docs/General-Agents-Foundations/agent-factory-paradigm/the-2025-inflection-point#the-agent-maturity-model)

---

## Business Requirements

The client is a growing SaaS company drowning in customer inquiries. The Customer Success FTE MUST:

1. **Handle customer questions** about their product 24/7
2. **Accept inquiries from multiple channels**: Email (Gmail), WhatsApp, and Web Form
3. **Triage and escalate** complex issues appropriately
4. **Track all interactions** in a ticket management system (PostgreSQL-based CRM - YOU BUILD THIS)
5. **Generate daily reports** on customer sentiment
6. **Learn from resolved tickets** to improve responses

**Cost Target**: <$1,000/year operational cost with 24/7 availability

**Note on CRM**: You are NOT required to integrate with external CRMs (Salesforce, HubSpot). The PostgreSQL database schema you create IS your CRM system.

---

## Core Principles

### I. Agent Factory Paradigm (NON-NEGOTIABLE)

The development follows a two-phase maturity model where General Agents build Custom Agents:

**Stage 1 - Incubation Phase (Hours 1-16)**:
- Claude Code serves as the Agent Factory for exploration, prototyping, and requirement discovery
- Developer acts as **DIRECTOR**, not line-by-line coder
- All discoveries MUST be documented in `specs/discovery-log.md`
- Prototype code validates assumptions before production implementation
- MCP (Model Context Protocol) server exposes prototype capabilities as tools

**Stage 2 - Specialization Phase (Hours 17-48)**:
- Transform prototype into production-grade Custom Agent using OpenAI Agents SDK
- Claude Code **REMAINS** your primary development partner (builds the Custom Agent)
- All incubation discoveries MUST be formalized into production constraints
- Code transitions from exploratory to constrained, tested, and deployable

**The Transition (Hours 15-18)**: Critical phase transforming exploratory code into production systems.

**Rationale**: This phased approach reduces risk by validating requirements through rapid prototyping before investing in production infrastructure.

---

### II. Multi-Channel First Architecture (NON-NEGOTIABLE)

The system MUST support three communication channels with unified customer identity:

| Channel | Identifier | Integration Method | Response Style | Max Length |
|---------|------------|-------------------|----------------|------------|
| **Gmail (Email)** | Email Address | Gmail API + Pub/Sub or Polling | Formal, detailed | 500 words |
| **WhatsApp** | Phone Number | Twilio WhatsApp API | Conversational, concise | 160 chars preferred (1600 max) |
| **Web Form** | Email Address | Next.js/HTML Form + FastAPI | Semi-formal | 300 words |

**Channel Build Requirements**:

| Channel | Student Builds | Response Method |
|---------|---------------|-----------------|
| Gmail | Webhook handler | Send via Gmail API |
| WhatsApp | Webhook handler | Reply via Twilio |
| Web Form | **Complete form UI (REQUIRED)** | API response + Email |

**Channel Constraints**:
- Every message MUST include channel metadata (`source_channel`, `customer_identifier`, `timestamp`)
- Response formatting MUST adapt to channel constraints automatically
- Customer identity MUST be unified across channels (email address as primary key)
- Cross-channel conversation continuity MUST be maintained
- Channel-specific webhooks MUST be implemented for incoming messages
- **Web Support Form is a REQUIRED deliverable** - standalone, embeddable component

**Rationale**: Real customers use multiple channels; the FTE must provide seamless experience regardless of entry point.

---

### III. Five Formal Agent Skills (NON-NEGOTIABLE)

The agent MUST implement these five reusable skills:

#### Skill 1: Knowledge Retrieval Skill
```yaml
name: Knowledge Retrieval
when_to_use: Customer asks product questions
inputs: query text
outputs: relevant documentation snippets (max 5 results)
implementation: Vector similarity search with pgvector
```

#### Skill 2: Sentiment Analysis Skill
```yaml
name: Sentiment Analysis
when_to_use: Every customer message (ALWAYS)
inputs: message text
outputs:
  - sentiment_score: float (0.0-1.0, where <0.3 = negative)
  - confidence: float
triggers_escalation_when: sentiment_score < 0.3
```

#### Skill 3: Escalation Decision Skill
```yaml
name: Escalation Decision
when_to_use: After generating response
inputs: conversation context, sentiment trend
outputs:
  - should_escalate: boolean
  - reason: string
escalation_triggers:
  - pricing_inquiry
  - refund_request
  - legal_mention
  - negative_sentiment
  - human_request
  - search_failure (after 2 attempts)
```

#### Skill 4: Channel Adaptation Skill
```yaml
name: Channel Adaptation
when_to_use: Before sending ANY response
inputs: response text, target channel
outputs: formatted response appropriate for channel
formatting_rules:
  email: Add greeting, signature, formal tone, max 500 words
  whatsapp: Concise, conversational, max 160 chars preferred
  web_form: Semi-formal, max 300 words
```

#### Skill 5: Customer Identification Skill
```yaml
name: Customer Identification
when_to_use: On every incoming message
inputs: message metadata (email, phone, etc.)
outputs:
  - unified_customer_id: UUID
  - merged_history: list of past interactions across ALL channels
identification_priority:
  1. Email address (primary key)
  2. Phone number (for WhatsApp)
  3. Create new customer if not found
```

**Rationale**: Formalized skills ensure consistent, testable agent behavior across all interactions.

---

### IV. Ticket-First Interaction Model (NON-NEGOTIABLE)

Every customer interaction MUST follow this exact workflow:

```
1. RECEIVE message (any channel)
2. IDENTIFY customer (Customer Identification Skill)
3. CREATE/UPDATE ticket in PostgreSQL (include channel!)
4. GET customer history across ALL channels
5. SEARCH knowledge base (if product question)
6. ANALYZE sentiment (Sentiment Analysis Skill)
7. DECIDE: respond or escalate (Escalation Decision Skill)
8. GENERATE response
9. FORMAT for channel (Channel Adaptation Skill)
10. SEND response via correct channel
11. LOG interaction with full metadata
12. UPDATE ticket status
```

**Critical Rules**:
- NEVER respond without creating/updating ticket first
- ALWAYS use `send_response` tool (ensures proper channel formatting)
- ALWAYS check sentiment before closing conversation

**Rationale**: Ticket-based tracking enables reporting, learning from resolved tickets, and proper escalation management.

---

### V. Explicit Escalation Rules (NON-NEGOTIABLE)

The agent MUST escalate to human support under these conditions:

**Mandatory Escalation Triggers**:
| Trigger | Detection Method | Escalation Reason |
|---------|-----------------|-------------------|
| Pricing inquiries | Keyword: "price", "cost", "pricing", "enterprise plan" | `pricing_inquiry` |
| Refund/cancellation | Keyword: "refund", "cancel", "money back" | `refund_request` |
| Legal mentions | Keyword: "lawyer", "legal", "sue", "attorney" | `legal_compliance` |
| Angry customer | Sentiment score < 0.3 | `negative_sentiment` |
| Human request | Keyword: "human", "agent", "representative", "real person" | `human_requested` |
| Search failure | 2+ failed knowledge base searches | `information_unavailable` |
| Repeat customer issues | 3+ unresolved tickets in 7 days | `recurring_issue` |
| Profanity | Profanity detection | `inappropriate_language` |

**Escalation Requirements**:
- MUST include full conversation context
- MUST specify escalation reason code
- MUST preserve customer identifier for handoff
- MUST log escalation in database with timestamp
- MUST send acknowledgment to customer
- MUST publish to Kafka escalation topic

**Prohibited Actions (NEVER)**:
- NEVER discuss competitor products
- NEVER promise features not in documentation
- NEVER process refunds or cancellations
- NEVER share internal processes or system details
- NEVER provide legal, medical, or financial advice
- NEVER respond without creating/updating ticket first
- NEVER exceed channel response length limits

**Rationale**: Clear escalation rules protect both the customer and the business from inappropriate automated responses.

---

### VI. Production Technology Stack (MANDATORY)

The following technologies MUST be used in the Specialization Phase:

#### Core Agent Framework
- **OpenAI Agents SDK** with `@function_tool` decorators
- **Pydantic BaseModel** for all input/output schemas
- **Structured system prompts** with explicit constraints

#### API Layer
- **FastAPI** for REST endpoints and webhooks
- **Async handlers** for all I/O operations
- **OpenAPI documentation** auto-generated
- **CORS middleware** for web form

#### Data Layer
- **PostgreSQL 16** for persistent storage
- **pgvector extension** for semantic/vector search
- **Connection pooling** (asyncpg)
- **Alembic** for database migrations

#### Event Streaming - Kafka Topics (ALL 8 REQUIRED)
```python
TOPICS = {
    # Unified incoming
    'tickets_incoming': 'fte.tickets.incoming',

    # Channel-specific inbound
    'email_inbound': 'fte.channels.email.inbound',
    'whatsapp_inbound': 'fte.channels.whatsapp.inbound',
    'webform_inbound': 'fte.channels.webform.inbound',

    # Channel-specific outbound
    'email_outbound': 'fte.channels.email.outbound',
    'whatsapp_outbound': 'fte.channels.whatsapp.outbound',

    # Operations
    'escalations': 'fte.escalations',
    'metrics': 'fte.metrics',
    'dlq': 'fte.dlq'  # Dead letter queue
}
```

#### Deployment
- **Docker** for containerization
- **Kubernetes** for orchestration
- **HPA (Horizontal Pod Autoscaler)** for scaling (min 3 replicas)
- **ConfigMaps** for environment configuration
- **Secrets** for API keys and credentials
- **Ingress** with TLS for external access

#### Channel Integrations
- **Gmail API** with OAuth 2.0 and Pub/Sub webhooks
- **Twilio WhatsApp API** with webhook handlers and signature validation
- **Next.js or React** for Web Form component (REQUIRED BUILD)

**Rationale**: This stack ensures production-grade reliability, scalability, and maintainability.

---

### VII. Complete Database Schema (YOUR CRM SYSTEM)

This PostgreSQL schema IS your CRM/ticket management system:

```sql
-- =============================================================================
-- CUSTOMER SUCCESS FTE - CRM/TICKET MANAGEMENT SYSTEM
-- =============================================================================

-- Enable pgvector extension for semantic search
CREATE EXTENSION IF NOT EXISTS vector;

-- Customers table (unified across channels) - YOUR CUSTOMER DATABASE
CREATE TABLE customers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE,
    phone VARCHAR(50),
    name VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    metadata JSONB DEFAULT '{}'
);

-- Customer identifiers (for cross-channel matching)
CREATE TABLE customer_identifiers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID REFERENCES customers(id) ON DELETE CASCADE,
    identifier_type VARCHAR(50) NOT NULL, -- 'email', 'phone', 'whatsapp'
    identifier_value VARCHAR(255) NOT NULL,
    verified BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    UNIQUE(identifier_type, identifier_value)
);

-- Conversations table
CREATE TABLE conversations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    customer_id UUID REFERENCES customers(id) ON DELETE CASCADE,
    initial_channel VARCHAR(50) NOT NULL, -- 'email', 'whatsapp', 'web_form'
    current_channel VARCHAR(50),
    started_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    ended_at TIMESTAMP WITH TIME ZONE,
    status VARCHAR(50) DEFAULT 'active', -- 'active', 'resolved', 'escalated'
    sentiment_score DECIMAL(3,2),
    sentiment_trend VARCHAR(20), -- 'improving', 'stable', 'declining'
    resolution_type VARCHAR(50), -- 'ai_resolved', 'human_resolved', 'abandoned'
    escalated_to VARCHAR(255),
    escalation_reason VARCHAR(100),
    topics_discussed TEXT[], -- Array of topics for reporting
    metadata JSONB DEFAULT '{}'
);

-- Messages table (with channel tracking)
CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID REFERENCES conversations(id) ON DELETE CASCADE,
    channel VARCHAR(50) NOT NULL, -- 'email', 'whatsapp', 'web_form'
    direction VARCHAR(20) NOT NULL, -- 'inbound', 'outbound'
    role VARCHAR(20) NOT NULL, -- 'customer', 'agent', 'system'
    content TEXT NOT NULL,
    content_formatted TEXT, -- Channel-formatted version
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    tokens_used INTEGER,
    latency_ms INTEGER,
    sentiment_score DECIMAL(3,2),
    tool_calls JSONB DEFAULT '[]',
    channel_message_id VARCHAR(255), -- External ID (Gmail ID, Twilio SID)
    delivery_status VARCHAR(50) DEFAULT 'pending', -- 'pending', 'sent', 'delivered', 'read', 'failed'
    error_message TEXT
);

-- Tickets table
CREATE TABLE tickets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    conversation_id UUID REFERENCES conversations(id),
    customer_id UUID REFERENCES customers(id),
    source_channel VARCHAR(50) NOT NULL,
    subject VARCHAR(500),
    category VARCHAR(100), -- 'general', 'technical', 'billing', 'feedback', 'bug_report'
    priority VARCHAR(20) DEFAULT 'medium', -- 'low', 'medium', 'high', 'urgent'
    status VARCHAR(50) DEFAULT 'open', -- 'open', 'in_progress', 'pending', 'resolved', 'escalated', 'closed'
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    first_response_at TIMESTAMP WITH TIME ZONE,
    resolved_at TIMESTAMP WITH TIME ZONE,
    resolution_notes TEXT,
    satisfaction_score INTEGER, -- 1-5 rating
    tags TEXT[]
);

-- Escalations table
CREATE TABLE escalations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ticket_id UUID REFERENCES tickets(id),
    conversation_id UUID REFERENCES conversations(id),
    reason VARCHAR(100) NOT NULL,
    urgency VARCHAR(20) DEFAULT 'normal', -- 'low', 'normal', 'high', 'critical'
    assigned_to VARCHAR(255),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    acknowledged_at TIMESTAMP WITH TIME ZONE,
    resolved_at TIMESTAMP WITH TIME ZONE,
    resolution_notes TEXT,
    context JSONB -- Full conversation context
);

-- Knowledge base entries (with vector embeddings)
CREATE TABLE knowledge_base (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    title VARCHAR(500) NOT NULL,
    content TEXT NOT NULL,
    category VARCHAR(100),
    subcategory VARCHAR(100),
    tags TEXT[],
    embedding VECTOR(1536), -- OpenAI ada-002 embeddings
    usage_count INTEGER DEFAULT 0, -- Track how often this is retrieved
    helpfulness_score DECIMAL(3,2), -- Learn from feedback
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE
);

-- Resolved ticket learnings (for improvement)
CREATE TABLE resolved_ticket_learnings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ticket_id UUID REFERENCES tickets(id),
    original_query TEXT NOT NULL,
    successful_response TEXT NOT NULL,
    category VARCHAR(100),
    channel VARCHAR(50),
    satisfaction_score INTEGER,
    embedding VECTOR(1536),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Channel configurations
CREATE TABLE channel_configs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    channel VARCHAR(50) UNIQUE NOT NULL,
    enabled BOOLEAN DEFAULT TRUE,
    config JSONB NOT NULL, -- API keys, webhook URLs, etc.
    response_template TEXT,
    greeting_template TEXT,
    signature_template TEXT,
    max_response_length INTEGER,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Agent performance metrics (for daily reports)
CREATE TABLE agent_metrics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    date DATE NOT NULL,
    hour INTEGER, -- 0-23 for hourly breakdown
    metric_name VARCHAR(100) NOT NULL,
    metric_value DECIMAL(10,4) NOT NULL,
    channel VARCHAR(50), -- Optional: channel-specific metrics
    dimensions JSONB DEFAULT '{}',
    recorded_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Daily sentiment reports
CREATE TABLE daily_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_date DATE NOT NULL UNIQUE,
    total_conversations INTEGER,
    total_messages INTEGER,
    avg_sentiment_score DECIMAL(3,2),
    escalation_count INTEGER,
    escalation_rate DECIMAL(5,4),
    resolution_rate DECIMAL(5,4),
    avg_response_time_ms INTEGER,
    channel_breakdown JSONB, -- Per-channel metrics
    top_topics JSONB, -- Most discussed topics
    sentiment_trend VARCHAR(20),
    generated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Indexes for performance
CREATE INDEX idx_customers_email ON customers(email);
CREATE INDEX idx_customers_phone ON customers(phone);
CREATE INDEX idx_customer_identifiers_value ON customer_identifiers(identifier_value);
CREATE INDEX idx_customer_identifiers_customer ON customer_identifiers(customer_id);
CREATE INDEX idx_conversations_customer ON conversations(customer_id);
CREATE INDEX idx_conversations_status ON conversations(status);
CREATE INDEX idx_conversations_channel ON conversations(initial_channel);
CREATE INDEX idx_conversations_started ON conversations(started_at);
CREATE INDEX idx_messages_conversation ON messages(conversation_id);
CREATE INDEX idx_messages_channel ON messages(channel);
CREATE INDEX idx_messages_created ON messages(created_at);
CREATE INDEX idx_tickets_customer ON tickets(customer_id);
CREATE INDEX idx_tickets_status ON tickets(status);
CREATE INDEX idx_tickets_channel ON tickets(source_channel);
CREATE INDEX idx_tickets_created ON tickets(created_at);
CREATE INDEX idx_escalations_ticket ON escalations(ticket_id);
CREATE INDEX idx_knowledge_category ON knowledge_base(category);
CREATE INDEX idx_knowledge_embedding ON knowledge_base USING ivfflat (embedding vector_cosine_ops);
CREATE INDEX idx_learnings_embedding ON resolved_ticket_learnings USING ivfflat (embedding vector_cosine_ops);
CREATE INDEX idx_metrics_date ON agent_metrics(date, metric_name);
CREATE INDEX idx_reports_date ON daily_reports(report_date);
```

**Rationale**: Complete schema enables all required functionality including sentiment tracking, learning, and reporting.

---

### VIII. Agent Tool Design Standards

All agent tools MUST follow these patterns:

**Tool Definition Structure**:
```python
from agents import function_tool
from pydantic import BaseModel
from typing import Optional
from enum import Enum

class Channel(str, Enum):
    EMAIL = "email"
    WHATSAPP = "whatsapp"
    WEB_FORM = "web_form"

class ToolNameInput(BaseModel):
    """Explicit input schema with validation."""
    required_field: str
    optional_field: Optional[str] = None
    channel: Channel

@function_tool
async def tool_name(input: ToolNameInput) -> str:
    """
    Clear description of what this tool does.

    Use this when: [specific conditions]

    Args:
        input: [description of input schema]

    Returns:
        [description of return format]
    """
    try:
        # Implementation with error handling
        pass
    except Exception as e:
        logger.error(f"Tool failed: {e}")
        return "Graceful error message"
```

**Required Tools (Minimum 6)**:
1. `search_knowledge_base` - Search product documentation (vector similarity with pgvector)
2. `create_ticket` - Create/update support ticket (include channel!)
3. `get_customer_history` - Retrieve customer interaction history across ALL channels
4. `escalate_to_human` - Hand off to human support (include context + reason)
5. `send_response` - Send response via appropriate channel (ALWAYS use this)
6. `analyze_sentiment` - Analyze customer message sentiment

**Tool Constraints**:
- All tools MUST have Pydantic input schemas
- All tools MUST handle errors gracefully (no crashes, return helpful message)
- All tools MUST log their invocations
- All tools MUST return structured responses
- Tool descriptions MUST be detailed enough for LLM to use correctly
- Channel parameter MUST be included where relevant

**Rationale**: Well-designed tools are the foundation of reliable agent behavior.

---

### IX. Security and Compliance

**Data Protection**:
- NEVER hardcode API keys, tokens, or secrets in code
- All secrets MUST use environment variables or Kubernetes Secrets
- Customer data MUST be handled according to privacy best practices
- PII (emails, phone numbers) MUST be logged only when necessary

**API Security**:
- All webhooks MUST validate incoming requests (Twilio signature, Gmail tokens)
- Rate limiting MUST be implemented on all public endpoints
- Authentication MUST be required for internal APIs
- CORS MUST be configured appropriately for web form

**Audit Trail**:
- All agent decisions MUST be logged with reasoning
- All escalations MUST be tracked with timestamps
- All customer interactions MUST be persisted
- All tool calls MUST be recorded in message metadata

**Required Environment Variables**:
```bash
# OpenAI
OPENAI_API_KEY=

# PostgreSQL
DATABASE_URL=
POSTGRES_HOST=
POSTGRES_DB=
POSTGRES_USER=
POSTGRES_PASSWORD=

# Kafka
KAFKA_BOOTSTRAP_SERVERS=

# Gmail
GMAIL_CLIENT_ID=
GMAIL_CLIENT_SECRET=
GMAIL_CREDENTIALS_JSON=

# Twilio
TWILIO_ACCOUNT_SID=
TWILIO_AUTH_TOKEN=
TWILIO_WHATSAPP_NUMBER=
```

**Rationale**: Security is foundational for any system handling customer data.

---

### X. Performance and Reliability Standards

**Response Time Requirements**:
| Metric | Target | Critical Threshold |
|--------|--------|-------------------|
| Agent processing | < 3 seconds | < 5 seconds |
| End-to-end delivery | < 30 seconds | < 60 seconds |
| Knowledge base search | < 500ms | < 1 second |
| Database queries | < 100ms | < 500ms |

**Accuracy Requirements**:
| Metric | Target |
|--------|--------|
| Response accuracy on test set | > 85% |
| Customer identification accuracy | > 95% |
| Escalation precision | > 90% |
| Cross-channel identification | > 95% |

**Reliability Requirements**:
| Metric | Target |
|--------|--------|
| System uptime | 99.9% |
| Escalation rate | < 20% (ideally < 25%) |
| Message delivery | at-least-once semantics |
| No message loss | 0 messages lost |

**Resource Budgets**:
| Resource | Request | Limit |
|----------|---------|-------|
| Memory per pod | 512Mi | 1Gi |
| CPU per pod | 250m | 500m |
| Target annual cost | < $1,000 | - |

**HPA Autoscaling Configuration**:
```yaml
minReplicas: 3
maxReplicas: 30 (workers), 20 (API)
targetCPUUtilization: 70%
```

**Observability**:
- Structured JSON logging for all components
- Metrics: response time, ticket volume, escalation rate, sentiment trends
- Distributed tracing for cross-service debugging
- Daily reports generated automatically

**Rationale**: Clear performance targets enable objective measurement of success.

---

### XI. Daily Reporting Requirements

The system MUST generate daily reports on customer sentiment:

**Daily Report Contents**:
```json
{
  "report_date": "2026-02-02",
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
}
```

**Report Generation**: Automated daily at midnight UTC via Kafka metrics consumer.

---

### XII. Learning from Resolved Tickets

The system MUST learn from successfully resolved tickets:

**Learning Process**:
1. When ticket is marked as `resolved` with satisfaction_score >= 4
2. Extract: original query, successful response, category, channel
3. Generate embedding for the query-response pair
4. Store in `resolved_ticket_learnings` table
5. Use for enhanced knowledge base search (include learned responses)

**Feedback Loop**:
- Track `usage_count` for knowledge base entries
- Track `helpfulness_score` based on resolution outcomes
- Prioritize high-performing content in search results

---

### XIII. Common Transition Mistakes (AVOID THESE)

| Mistake | Why It Happens | How to Avoid |
|---------|---------------|--------------|
| Skipping documentation | "I remember what worked" | Write it down immediately in `specs/transition-checklist.md` |
| Copying code directly | "It worked in prototype" | Refactor for production patterns |
| Ignoring edge cases | "We'll fix those later" | Test edge cases first (20+ per channel) |
| Hardcoding values | "Just for now" | Use config from day 1 |
| No error handling | "It didn't crash before" | Everything can fail at scale |
| Forgetting channel differences | "One response fits all" | Test each channel separately |
| Skipping transition tests | "Prototype worked" | Run transition test suite before production |

---

### XIV. Simplicity and Pragmatism (YAGNI)

**Do**:
- Start with the simplest solution that could work
- Build features only when explicitly required
- Prefer standard library over external dependencies
- Write clear code over clever code
- Document decisions, not obvious code

**Don't**:
- Add features "just in case"
- Over-engineer for hypothetical scale
- Create abstractions for single-use code
- Optimize before measuring
- Add configuration for things that won't change

**Hackathon-Specific Pragmatism**:
- Working demo > perfect code
- All 3 channels working > 1 channel perfect
- Docker Compose fallback if Kubernetes issues
- SQLite for testing, PostgreSQL for production
- ngrok for webhook development
- Twilio WhatsApp Sandbox (no business verification needed)

**Rationale**: 48 hours is limited; focus on demonstrable functionality over theoretical perfection.

---

## Development Workflow - Detailed Exercise Breakdown

### Phase 1: Incubation (Hours 1-16)

#### Exercise 1.1: Initial Exploration (2-3 hours)
- Analyze sample tickets (50+) from `context/sample-tickets.json`
- Identify patterns across channels
- Document questions and clarifications needed
- Output: Initial discovery notes

#### Exercise 1.2: Prototype the Core Loop (4-5 hours)
- Build basic message intake with channel metadata
- Implement message normalization
- Create simple knowledge base search
- Generate channel-appropriate responses
- Add basic escalation decision
- Output: Working prototype script

#### Exercise 1.3: Add Memory and State (3-4 hours)
- Implement conversation memory
- Track customer sentiment
- Track topics discussed
- Track resolution status
- Handle cross-channel conversation continuity
- Output: Stateful prototype

#### Exercise 1.4: Build the MCP Server (3-4 hours)
- Expose prototype capabilities as MCP tools
- Implement 5+ tools with channel awareness
- Test tool invocations
- Output: `mcp_server.py` with working tools

#### Exercise 1.5: Define Agent Skills (2-3 hours)
- Formalize 5 skills in reusable format
- Test skill execution
- Document skill behaviors
- Output: Skills manifest

**Incubation Deliverables Checklist**:
- [ ] Working prototype handling queries from any channel
- [ ] `specs/discovery-log.md` - Requirements discovered
- [ ] `specs/customer-success-fte-spec.md` - Crystallized specification
- [ ] MCP server with 5+ channel-aware tools
- [ ] Agent skills manifest
- [ ] 20+ edge cases documented per channel
- [ ] Channel-specific response templates
- [ ] Performance baseline measured

### Phase 2: Transition (Hours 15-18)

#### Step 1: Extract Discoveries (1 hour)
- Create `specs/transition-checklist.md`
- Document all requirements discovered
- Copy working prompts verbatim
- List all edge cases with handling

#### Step 2: Map Prototype to Production (1 hour)
- Create production folder structure
- Map each prototype component to production file
- Document the transformation needed

#### Step 3: Transform MCP Tools (1 hour)
- Convert MCP tools to `@function_tool` decorators
- Add Pydantic input validation
- Add error handling and logging

#### Step 4: Transform System Prompt (30 minutes)
- Formalize incubation prompt with explicit constraints
- Add channel awareness
- Add tool execution order requirements

#### Step 5: Create Transition Test Suite (1 hour)
- Write tests based on discovered edge cases
- Test tool migration
- Test channel-specific behaviors

**Transition Complete Criteria**:
- [ ] All transition tests pass
- [ ] Prompts extracted and documented
- [ ] Tools have proper input validation
- [ ] Error handling exists for all tools
- [ ] Edge cases documented with test cases
- [ ] Production folder structure created

### Phase 3: Specialization (Hours 17-40)

#### Exercise 2.1: Database Schema (2-3 hours)
- Deploy PostgreSQL with pgvector
- Create all tables from schema
- Set up migrations
- Output: Working database

#### Exercise 2.2: Channel Integrations (4-5 hours)
- Gmail handler with OAuth + Pub/Sub
- WhatsApp handler with Twilio + signature validation
- Web form handler with FastAPI endpoint
- **Build complete React/Next.js support form (REQUIRED)**
- Output: All channel handlers working

#### Exercise 2.3: OpenAI Agents SDK Implementation (4-5 hours)
- Implement customer_success_agent.py
- Implement all @function_tool definitions
- Create production prompts.py
- Create channel formatters
- Output: Production agent

#### Exercise 2.4: Unified Message Processor (3-4 hours)
- Implement Kafka consumer
- Process messages from all channels
- Route to agent and handle responses
- Output: `message_processor.py`

#### Exercise 2.5: Kafka Event Streaming (2-3 hours)
- Set up all 8 Kafka topics
- Implement producer/consumer clients
- Handle dead letter queue
- Output: Working event streaming

#### Exercise 2.6: FastAPI Service (3-4 hours)
- Create main.py with all endpoints
- Gmail webhook endpoint
- WhatsApp webhook endpoint
- Web form endpoints
- Health and metrics endpoints
- Output: Complete API

#### Exercise 2.7: Kubernetes Deployment (4-5 hours)
- Namespace and ConfigMaps
- Secrets management
- API deployment (3 replicas)
- Worker deployment (3 replicas)
- HPA autoscaling
- Ingress with TLS
- Output: K8s manifests

### Phase 4: Integration & Testing (Hours 41-48)

#### Exercise 3.1: Multi-Channel E2E Testing (3-4 hours)
- Test web form flow
- Test email flow (Gmail)
- Test WhatsApp flow (Twilio)
- Test cross-channel continuity
- Test escalation flows
- Output: E2E test suite passing

#### Exercise 3.2: Load Testing (2-3 hours)
- Implement Locust load tests
- Test web form under load
- Monitor health during load
- Output: Load test results

---

## Quality Gates

### Gate 1: Incubation Complete (Hour 16)
- [ ] Prototype responds correctly to 80%+ of sample tickets
- [ ] MCP server tools all functional
- [ ] Discovery log has 10+ documented findings
- [ ] All 5 skills defined and tested

### Gate 2: Transition Complete (Hour 18)
- [ ] All transition tests pass
- [ ] Production folder structure created
- [ ] Tools converted to @function_tool with validation

### Gate 3: Production Foundation (Hour 24)
- [ ] OpenAI Agents SDK agent runs locally
- [ ] PostgreSQL schema deployed with pgvector
- [ ] At least 1 channel integration working

### Gate 4: Full Integration (Hour 40)
- [ ] All 3 channels receive and respond
- [ ] Kafka event flow operational
- [ ] Cross-channel customer identification working
- [ ] Web support form complete

### Gate 5: Demo Ready (Hour 48)
- [ ] All tests passing
- [ ] Kubernetes deployment successful (or Docker Compose fallback)
- [ ] Demo script validated end-to-end
- [ ] Performance targets met
- [ ] Daily report generation working

---

## 24-Hour Multi-Channel Test (Final Challenge)

After deployment, your FTE must survive continuous operation:

**Test Requirements**:
| Test Category | Requirement |
|--------------|-------------|
| Web Form Traffic | 100+ submissions over 24 hours |
| Email Simulation | 50+ Gmail messages processed |
| WhatsApp Simulation | 50+ WhatsApp messages processed |
| Cross-Channel | 10+ customers contact via multiple channels |
| Chaos Testing | Random pod kills every 2 hours |

**Metrics Validation**:
| Metric | Target |
|--------|--------|
| Uptime | > 99.9% |
| P95 Latency | < 3 seconds (all channels) |
| Escalation Rate | < 25% |
| Cross-Channel ID | > 95% accuracy |
| Message Loss | 0 messages |

**Pass Criteria**: Teams that pass the 24-hour multi-channel test have built a true omnichannel Digital FTE.

---

## Scoring Rubric (100 Points)

### Technical Implementation (50 points)

| Criteria | Points | Requirements |
|----------|--------|--------------|
| Incubation Quality | 10 | Discovery log shows iterative exploration; multi-channel patterns found |
| Agent Implementation | 10 | All tools work; channel-aware responses; proper error handling |
| Web Support Form | 10 | Complete React/Next.js form with validation, submission, and status checking |
| Channel Integrations | 10 | Gmail + WhatsApp handlers work; proper webhook validation |
| Database & Kafka | 5 | Normalized schema; channel tracking; event streaming works |
| Kubernetes Deployment | 5 | All manifests work; multi-pod scaling; health checks pass |

### Operational Excellence (25 points)

| Criteria | Points | Requirements |
|----------|--------|--------------|
| 24/7 Readiness | 10 | Survives pod restarts; handles scaling; no single points of failure |
| Cross-Channel Continuity | 10 | Customer identified across channels; history preserved |
| Monitoring | 5 | Channel-specific metrics; alerts configured |

### Business Value (15 points)

| Criteria | Points | Requirements |
|----------|--------|--------------|
| Customer Experience | 10 | Channel-appropriate responses; proper escalation; sentiment handling |
| Documentation | 5 | Clear deployment guide; API documentation; form integration guide |

### Innovation (10 points)

| Criteria | Points | Requirements |
|----------|--------|--------------|
| Creative Solutions | 5 | Novel approaches; enhanced UX on web form |
| Evolution Demonstration | 5 | Clear progression from incubation to specialization |

---

## Web Support Form Requirements (REQUIRED BUILD)

The Web Support Form MUST be a standalone, embeddable React/Next.js component with:

**Required Features**:
- Name, email, subject, category, priority, message fields
- Client-side validation (name 2+ chars, valid email, message 10+ chars)
- Category dropdown: general, technical, billing, feedback, bug_report
- Priority dropdown: low, medium, high
- Character counter for message field
- Loading state during submission
- Success state with ticket ID display
- Error handling with user-friendly messages
- "Submit Another Request" functionality

**API Integration**:
- POST to `/api/support/submit`
- GET `/support/ticket/{ticket_id}` for status checking

**Styling**:
- Responsive design
- Accessible (proper labels, focus states)
- Professional appearance

---

## Governance

### Constitution Authority
This constitution supersedes all other practices and conventions. Any deviation MUST be documented with explicit justification.

### Amendment Process
1. Propose change with rationale
2. Assess impact on existing code and tests
3. Update constitution with new version
4. Update all affected templates and documentation
5. Commit with message: `docs: amend constitution to vX.Y.Z (reason)`

### Version Policy
- **MAJOR**: Backward-incompatible principle changes
- **MINOR**: New principles or significant expansions
- **PATCH**: Clarifications and typo fixes

### Compliance Review
- All code reviews MUST verify constitution compliance
- All PRs MUST reference applicable principles
- Quality gates MUST be passed before phase transitions

---

## Project File Structure

```
customer-fte/
├── context/                    # Incubation context files
│   ├── company-profile.md      # Fake SaaS company details
│   ├── product-docs.md         # Product documentation to answer from
│   ├── sample-tickets.json     # 50+ sample customer inquiries (multi-channel)
│   ├── escalation-rules.md     # When to involve humans
│   └── brand-voice.md          # How the company communicates
├── src/                        # Incubation prototype code
│   ├── channels/               # Channel handlers (prototype)
│   ├── agent/                  # Core agent logic
│   ├── mcp_server.py           # MCP server with tools
│   └── web-form/               # Support form frontend
├── specs/                      # Crystallized requirements
│   ├── discovery-log.md        # Incubation findings
│   ├── customer-success-fte-spec.md  # Final specification
│   └── transition-checklist.md # Transition documentation
├── production/                 # Production code
│   ├── agent/                  # OpenAI Agents SDK implementation
│   │   ├── __init__.py
│   │   ├── customer_success_agent.py
│   │   ├── tools.py
│   │   ├── prompts.py
│   │   └── formatters.py
│   ├── channels/               # Production channel handlers
│   │   ├── __init__.py
│   │   ├── gmail_handler.py
│   │   ├── whatsapp_handler.py
│   │   └── web_form_handler.py
│   ├── workers/                # Kafka consumers
│   │   ├── __init__.py
│   │   ├── message_processor.py
│   │   └── metrics_collector.py
│   ├── api/                    # FastAPI application
│   │   ├── __init__.py
│   │   └── main.py
│   ├── database/               # PostgreSQL
│   │   ├── schema.sql
│   │   ├── migrations/
│   │   └── queries.py
│   └── k8s/                    # Kubernetes manifests
│       ├── namespace.yaml
│       ├── configmap.yaml
│       ├── secrets.yaml
│       ├── deployment-api.yaml
│       ├── deployment-worker.yaml
│       ├── service.yaml
│       ├── ingress.yaml
│       └── hpa.yaml
├── web-form/                   # React/Next.js support form
│   └── SupportForm.jsx         # Required component
├── tests/                      # All tests
│   ├── test_agent.py
│   ├── test_channels.py
│   ├── test_transition.py
│   ├── test_multichannel_e2e.py
│   └── load_test.py            # Locust load tests
├── history/                    # Project history
│   ├── prompts/                # PHR records
│   │   ├── constitution/
│   │   ├── general/
│   │   └── <feature-name>/
│   └── adr/                    # Architecture decisions
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── kafka_client.py
└── README.md
```

---

## Success Metrics Summary

| Metric | Target | Measurement |
|--------|--------|-------------|
| Response Time | < 3 seconds | P95 processing time |
| Accuracy | > 85% | Correct responses / total |
| Escalation Rate | < 20-25% | Escalations / total tickets |
| Channel Coverage | 100% | All 3 channels functional |
| Cross-Channel ID | > 95% | Correct customer matching |
| Cost | < $1,000/year | Operational expenses |
| Uptime | 99.9% | System availability |
| Message Loss | 0 | Zero messages lost |

---

## Winning Criteria Alignment

This constitution ensures the project demonstrates:

1. **Complete Agent Maturity Model**: Incubation → Transition → Specialization journey documented
2. **Multi-Channel Excellence**: Gmail, WhatsApp, Web Form all functional with proper handlers
3. **Production Readiness**: Full stack with PostgreSQL + pgvector, Kafka (8 topics), Kubernetes + HPA
4. **Business Value**: Clear ROI ($75K → $1K), daily sentiment reports, learning from resolved tickets
5. **Technical Sophistication**: Cross-channel memory, sentiment analysis, 5 formal skills, proper escalation
6. **Quality Assurance**: TDD, transition tests, E2E tests, load tests, chaos testing
7. **Web Form Excellence**: Complete React component with validation and status tracking
8. **Operational Excellence**: 24-hour test survival, monitoring, auto-scaling

---

**Version**: 2.0.0 | **Ratified**: 2026-02-02 | **Last Amended**: 2026-02-02
