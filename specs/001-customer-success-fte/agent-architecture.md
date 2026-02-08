# Agent Architecture Strategy: Customer Success Digital FTE

**Purpose**: Define how to use Skills, Hooks, Subagents, MCP Compilation, and Ralph Wiggum Loop for optimal development
**Created**: 2026-02-02
**Related**: [spec.md](./spec.md), [constitution.md](../../.specify/memory/constitution.md)

---

## Executive Summary

By applying Agent Factory patterns, we can:
- **Reduce token usage by 85-98%** through MCP-to-Skills compilation
- **Automate repetitive tasks** with hooks
- **Parallelize development** with specialized subagents
- **Enable autonomous iteration** with Ralph Wiggum Loop

---

## 1. Skills Architecture for Digital FTE

### What Are Skills?

Skills are encoded procedures in markdown files that Claude activates based on context. They're reusable expertise modules that:
- Load only when needed (~150 tokens vs ~5,000+ for raw MCP tools)
- Execute operations locally (0 context tokens)
- Return only filtered results

### Skills We Need for This Project

| Skill Name | Activation Trigger | Purpose | Token Savings |
|------------|-------------------|---------|---------------|
| `knowledge-search` | "search documentation", "find info about" | Vector search product docs | ~97% |
| `ticket-manager` | "create ticket", "update ticket" | CRUD operations on tickets | ~90% |
| `sentiment-analyzer` | "analyze sentiment", incoming message | Score customer sentiment | ~85% |
| `channel-formatter` | "format for email/whatsapp/web" | Adapt response to channel | ~80% |
| `customer-identifier` | "identify customer", "find customer" | Cross-channel customer lookup | ~90% |
| `escalation-handler` | "escalate to human", escalation trigger | Handle human handoff | ~85% |
| `report-generator` | "generate report", "daily metrics" | Create sentiment reports | ~92% |

### Skill File Structure

```
.claude/skills/
├── knowledge-search/
│   └── SKILL.md
├── ticket-manager/
│   └── SKILL.md
├── sentiment-analyzer/
│   └── SKILL.md
├── channel-formatter/
│   └── SKILL.md
├── customer-identifier/
│   └── SKILL.md
├── escalation-handler/
│   └── SKILL.md
└── report-generator/
    └── SKILL.md
```

### Example Skill: Knowledge Search

```markdown
---
name: "knowledge-search"
description: "Search product documentation using vector similarity to find relevant information for customer queries. Use when customer asks product questions or needs help with features."
---

## When to Use
- Customer asks about product features
- Customer needs help with how-to questions
- Agent needs documentation context for response

## Procedure
1. Extract key terms from customer query
2. Call local script: `./scripts/search-kb.py --query "{query}" --limit 5`
3. Filter results with relevance score > 0.7
4. Return top 3 most relevant snippets

## Output Format
```json
{
  "results": [
    {"title": "...", "content": "...", "relevance": 0.92}
  ],
  "query": "original query",
  "total_found": 5
}
```

## Quality Criteria
- Never return more than 3 snippets
- Always include relevance scores
- Filter out results below 0.7 threshold
```

---

## 2. Compiling MCP to Skills (Token Optimization)

### Why Compile MCP Tools to Skills?

**Direct MCP Approach (Expensive)**:
```
Load MCP tools: ~5,000-8,000 tokens
Each tool call: ~500-1,000 tokens overhead
10 tool calls: ~10,000+ tokens
```

**Compiled Skill Approach (Efficient)**:
```
Load SKILL.md: ~150 tokens
Execute locally: 0 tokens
Return filtered results: ~100-200 tokens
10 operations: ~350 tokens total
```

**Savings: 97% token reduction!**

### MCP Tools to Compile for This Project

| MCP Tool | Compile to Skill | Reason |
|----------|-----------------|--------|
| PostgreSQL queries | `ticket-manager` | High volume (every message) |
| Vector search (pgvector) | `knowledge-search` | Large result sets need filtering |
| Gmail API | `email-handler` | Complex OAuth + threading |
| Twilio API | `whatsapp-handler` | Webhook validation overhead |
| Sentiment analysis | `sentiment-analyzer` | Called on every message |

### Compilation Architecture

```
┌─────────────────────────────────────────────────────┐
│                   CLAUDE CODE                        │
│  ┌─────────────────────────────────────────────┐    │
│  │  SKILL.md (~150 tokens loaded once)         │    │
│  │  - Procedures                                │    │
│  │  - When to use                               │    │
│  │  - Output format                             │    │
│  └─────────────────┬───────────────────────────┘    │
│                    │ Calls                           │
│  ┌─────────────────▼───────────────────────────┐    │
│  │  Local Script (0 tokens in context)         │    │
│  │  ./scripts/search-kb.py                     │    │
│  └─────────────────┬───────────────────────────┘    │
└────────────────────┼────────────────────────────────┘
                     │ HTTP/Subprocess
┌────────────────────▼────────────────────────────────┐
│              MCP SERVER (Local)                      │
│  - PostgreSQL connections                            │
│  - Vector search operations                          │
│  - API integrations                                  │
│  Runs outside Claude's context window               │
└─────────────────────────────────────────────────────┘
```

### Progressive Disclosure (3-Stage Loading)

1. **Discovery** (~30 tokens): Only skill description loaded
2. **Activation** (~150 tokens): Full SKILL.md when context matches
3. **Execution** (0 tokens): Scripts run locally, only results returned

---

## 3. Hooks for Automation

### What Are Hooks?

Hooks are automated scripts that execute when specific events occur, guaranteeing consistent behavior without relying on Claude to remember instructions.

### Hooks We Need

| Hook Event | Purpose | Implementation |
|------------|---------|----------------|
| `PreToolUse` | Validate channel before sending | Block if channel mismatch |
| `PostToolUse` | Log all tool calls for audit | Write to `agent_metrics` table |
| `UserPromptSubmit` | Inject customer context | Load customer history automatically |
| `SessionStart` | Load environment, initialize DB | Set up connections |
| `SessionEnd` | Generate session metrics | Update daily reports |

### Hook Configuration

```json
// .claude/settings.json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "send_response",
        "command": [".claude/hooks/validate-channel.sh"]
      }
    ],
    "PostToolUse": [
      {
        "matcher": ".*",
        "command": [".claude/hooks/log-tool-call.sh"]
      }
    ],
    "UserPromptSubmit": [
      {
        "command": [".claude/hooks/inject-context.sh"]
      }
    ]
  }
}
```

### Example Hook: Inject Customer Context

```bash
#!/bin/bash
# .claude/hooks/inject-context.sh
# Automatically loads customer history when message received

# Read input from stdin
INPUT=$(cat)
MESSAGE=$(echo "$INPUT" | jq -r '.message // empty')

# Extract customer identifier (email or phone)
EMAIL=$(echo "$MESSAGE" | grep -oE '[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}')
PHONE=$(echo "$MESSAGE" | grep -oE '\+?[0-9]{10,15}')

if [ -n "$EMAIL" ]; then
  # Fetch customer history
  HISTORY=$(./scripts/get-customer-history.py --email "$EMAIL" --limit 5)
  echo "Customer Context: $HISTORY"
elif [ -n "$PHONE" ]; then
  HISTORY=$(./scripts/get-customer-history.py --phone "$PHONE" --limit 5)
  echo "Customer Context: $HISTORY"
fi
```

### Hook Benefits for Digital FTE

1. **Audit Trail**: Every tool call logged automatically
2. **Context Injection**: Customer history loaded without explicit request
3. **Validation**: Channel formatting enforced before sending
4. **Metrics**: Session data captured for daily reports

---

## 4. Subagents and Orchestration

### What Are Subagents?

Specialized AI agents with distinct instructions and isolated context windows. Each focuses on a single task type, preventing context contamination.

### Subagents for Digital FTE Development

| Subagent | Specialty | Model | Use Case |
|----------|-----------|-------|----------|
| `channel-explorer` | Find channel integration patterns | Haiku | Discover Gmail/Twilio code patterns |
| `schema-designer` | Database schema optimization | Sonnet | Design PostgreSQL tables |
| `test-generator` | Create test cases | Sonnet | Generate E2E tests |
| `prompt-refiner` | Optimize agent prompts | Opus | Improve response quality |
| `error-fixer` | Debug and fix errors | Sonnet | Resolve runtime issues |

### Creating Custom Subagent

```markdown
# .claude/agents/channel-explorer.md
---
name: "channel-explorer"
description: "Explore and analyze channel integration patterns. Use when researching Gmail API, Twilio WhatsApp, or webhook implementations."
model: "haiku"
---

## Capabilities
- Search codebase for channel handlers
- Analyze API integration patterns
- Document webhook configurations
- Identify authentication flows

## Instructions
1. Focus only on channel-related code
2. Document all discovered patterns
3. Note any security considerations
4. Return structured analysis

## Output Format
Provide findings as:
- File paths and line numbers
- Code snippets with explanations
- Integration diagrams (ASCII)
- Recommendations
```

### Orchestration Pattern for Development

```
┌─────────────────────────────────────────────────────┐
│              MAIN CLAUDE CODE (Orchestrator)         │
│                                                      │
│  Receives: "Build email channel handler"            │
│                                                      │
│  ┌──────────────┬──────────────┬──────────────┐    │
│  │              │              │              │    │
│  ▼              ▼              ▼              │    │
│  channel-      schema-        test-          │    │
│  explorer      designer       generator      │    │
│  (Haiku)       (Sonnet)       (Sonnet)       │    │
│  [Research]    [Design]       [Tests]        │    │
│  │              │              │              │    │
│  └──────────────┴──────────────┴──────────────┘    │
│                         │                           │
│                         ▼                           │
│              Synthesize results                     │
│              Generate implementation                │
└─────────────────────────────────────────────────────┘
```

### Parallel Execution Benefits

Run multiple subagents simultaneously:
- **Research** while **designing** while **test planning**
- Isolated contexts prevent information contamination
- Faster development through parallelization

---

## 5. Ralph Wiggum Loop (Autonomous Iteration)

### What Is It?

An autonomous iteration workflow that:
1. Runs a task
2. Checks the result
3. Identifies what needs fixing
4. Makes corrections
5. Repeats until completion condition met

**Named after Ralph Wiggum for "cheerful persistence despite mistakes"**

### When to Use Ralph Loop in This Project

| Task | Suitable? | Why |
|------|-----------|-----|
| Fix all type errors | YES | Objective, verifiable success |
| Resolve all test failures | YES | Clear pass/fail criteria |
| Deploy to Kubernetes | YES | Health checks verify success |
| Write channel handlers | PARTIAL | Need clear acceptance tests |
| Design database schema | NO | Requires human judgment |
| Improve response quality | NO | Subjective assessment |

### Ralph Loop Commands for Digital FTE

**Fix All Type Errors**:
```bash
/ralph-loop "Run type checker, fix all type errors.
Output <promise>ALL_TYPES_PASS</promise> when `npm run typecheck` shows 0 errors." \
--max-iterations 20 \
--completion-promise "ALL_TYPES_PASS"
```

**Pass All Tests**:
```bash
/ralph-loop "Run test suite, fix failing tests.
Output <promise>ALL_TESTS_GREEN</promise> when `pytest` shows all tests pass." \
--max-iterations 30 \
--completion-promise "ALL_TESTS_GREEN"
```

**Deploy to Kubernetes**:
```bash
/ralph-loop "Deploy to Kubernetes, ensure all pods healthy.
Output <promise>K8S_HEALTHY</promise> when all pods show Ready status." \
--max-iterations 15 \
--completion-promise "K8S_HEALTHY"
```

### Ralph Loop Architecture

```
┌─────────────────────────────────────────────────────┐
│                  /ralph-loop                         │
│                                                      │
│  ┌─────────────────────────────────────────────┐    │
│  │  1. Claude works on task                    │    │
│  └─────────────────┬───────────────────────────┘    │
│                    │                                 │
│  ┌─────────────────▼───────────────────────────┐    │
│  │  2. Claude attempts to exit                 │    │
│  └─────────────────┬───────────────────────────┘    │
│                    │                                 │
│  ┌─────────────────▼───────────────────────────┐    │
│  │  3. Stop hook intercepts                    │    │
│  │     - Check for completion promise          │    │
│  │     - If found → permit exit                │    │
│  │     - If absent → reinject prompt           │    │
│  └─────────────────┬───────────────────────────┘    │
│                    │                                 │
│  ┌─────────────────▼───────────────────────────┐    │
│  │  4. "Task not complete. Review and fix."    │    │
│  └─────────────────┬───────────────────────────┘    │
│                    │                                 │
│                    └──────────► Loop back to 1      │
│                                                      │
│  Max iterations: Safety limit                        │
│  Cost: $10-150 depending on complexity              │
└─────────────────────────────────────────────────────┘
```

---

## 6. Integrated Architecture for Digital FTE

### Complete Development Stack

```
┌─────────────────────────────────────────────────────────────────┐
│                    DEVELOPMENT ORCHESTRATION                     │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐   │
│  │                    RALPH WIGGUM LOOP                      │   │
│  │  Autonomous iteration for:                                │   │
│  │  - Type error fixes                                       │   │
│  │  - Test failures                                          │   │
│  │  - Deployment verification                                │   │
│  └──────────────────────────────────────────────────────────┘   │
│                              │                                   │
│  ┌──────────────────────────▼───────────────────────────────┐   │
│  │                    MAIN CLAUDE CODE                       │   │
│  │  Orchestrates subagents and skills                        │   │
│  └──────────────────────────────────────────────────────────┘   │
│         │                    │                    │              │
│  ┌──────▼──────┐     ┌──────▼──────┐     ┌──────▼──────┐       │
│  │  SUBAGENTS  │     │   SKILLS    │     │   HOOKS     │       │
│  │  (Parallel) │     │  (Compiled) │     │  (Auto)     │       │
│  │             │     │             │     │             │       │
│  │ - explorer  │     │ - kb-search │     │ - pre-tool  │       │
│  │ - schema    │     │ - tickets   │     │ - post-tool │       │
│  │ - tests     │     │ - sentiment │     │ - context   │       │
│  │ - prompts   │     │ - channel   │     │ - metrics   │       │
│  └─────────────┘     └─────────────┘     └─────────────┘       │
│                              │                                   │
│  ┌──────────────────────────▼───────────────────────────────┐   │
│  │                    MCP SERVERS                            │   │
│  │  Run locally, outside context window                      │   │
│  │  - PostgreSQL (pgvector)                                  │   │
│  │  - Gmail API                                              │   │
│  │  - Twilio API                                             │   │
│  │  - Sentiment model                                        │   │
│  └──────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
```

### Token Savings Summary

| Component | Without Optimization | With Optimization | Savings |
|-----------|---------------------|-------------------|---------|
| Knowledge search | ~5,000 tokens/call | ~150 tokens/call | 97% |
| Ticket operations | ~3,000 tokens/call | ~100 tokens/call | 97% |
| Sentiment analysis | ~2,000 tokens/call | ~80 tokens/call | 96% |
| Channel formatting | ~1,500 tokens/call | ~50 tokens/call | 97% |
| Customer lookup | ~2,500 tokens/call | ~100 tokens/call | 96% |
| **Total per message** | ~14,000 tokens | ~480 tokens | **97%** |

**For 200 messages/day**: 2.8M tokens → 96K tokens = **$28 → $0.96 savings per day**

---

## 7. Implementation Roadmap

### Phase 1: Setup Skills (Hour 1-2)

1. Create `.claude/skills/` directory structure
2. Write SKILL.md for each of the 7 skills
3. Create local scripts for MCP execution
4. Test skill activation

### Phase 2: Configure Hooks (Hour 2-3)

1. Create `.claude/hooks/` directory
2. Write hook scripts for each event
3. Configure `.claude/settings.json`
4. Test hook execution

### Phase 3: Create Subagents (Hour 3-4)

1. Create `.claude/agents/` directory
2. Define 5 specialized subagents
3. Test parallel execution
4. Document orchestration patterns

### Phase 4: Setup Ralph Loop (Hour 4-5)

1. Install ralph-wiggum plugin
2. Define completion promises for each task type
3. Test with simple iteration task
4. Document cost expectations

---

## 8. Quick Start Commands

```bash
# Create skill directories
mkdir -p .claude/skills/{knowledge-search,ticket-manager,sentiment-analyzer,channel-formatter,customer-identifier,escalation-handler,report-generator}

# Create hook directories
mkdir -p .claude/hooks

# Create agent directories
mkdir -p .claude/agents

# Install Ralph Wiggum Loop
claude plugin marketplace add anthropics/plugins
/plugin install ralph-wiggum@anthropic-plugins

# Test Ralph Loop
/ralph-loop --help
```

---

## Conclusion

Using these Agent Factory patterns transforms our Digital FTE development:

| Aspect | Without Patterns | With Patterns |
|--------|-----------------|---------------|
| Token usage | High (~14K/message) | Low (~480/message) |
| Manual steps | Many | Automated via hooks |
| Development speed | Sequential | Parallel via subagents |
| Error fixing | Manual | Autonomous via Ralph Loop |
| Context pollution | Frequent | Isolated via subagents |

**Recommendation**: Implement skills and hooks during Incubation Phase to maximize efficiency in Specialization Phase.
