---
name: "ticket-manager"
description: "Create, update, and query support tickets in the PostgreSQL database. Use for every customer interaction - tickets MUST be created before responding. Use when creating tickets, updating status, checking ticket history, or closing tickets."
---

## When to Use

Activate this skill when:
- New customer message received (create ticket FIRST)
- Need to update ticket status
- Need to check customer's ticket history
- Need to close/resolve a ticket
- Need to escalate a ticket

## CRITICAL RULE

**NEVER respond to a customer without creating or updating a ticket first!**

## Available Operations

### 1. Create Ticket
```bash
python scripts/ticket-manager.py create \
  --customer-email "{email}" \
  --customer-phone "{phone}" \
  --channel "{channel}" \
  --subject "{subject}" \
  --category "{category}" \
  --priority "{priority}" \
  --message "{message}"
```

### 2. Update Ticket
```bash
python scripts/ticket-manager.py update \
  --ticket-id "{ticket_id}" \
  --status "{status}" \
  --notes "{notes}"
```

### 3. Get Ticket
```bash
python scripts/ticket-manager.py get --ticket-id "{ticket_id}"
```

### 4. Get Customer Tickets
```bash
python scripts/ticket-manager.py list \
  --customer-email "{email}" \
  --limit {limit}
```

### 5. Add Message to Ticket
```bash
python scripts/ticket-manager.py add-message \
  --ticket-id "{ticket_id}" \
  --content "{content}" \
  --direction "{inbound|outbound}" \
  --channel "{channel}"
```

## Input Parameters

| Parameter | Required | Values |
|-----------|----------|--------|
| channel | Yes | `email`, `whatsapp`, `web_form` |
| status | No | `open`, `in_progress`, `pending`, `resolved`, `escalated`, `closed` |
| category | No | `general`, `technical`, `billing`, `feedback`, `bug_report` |
| priority | No | `low`, `medium`, `high`, `urgent` |

## Output Format

```json
{
  "success": true,
  "ticket": {
    "id": "uuid",
    "customer_id": "uuid",
    "status": "open",
    "channel": "whatsapp",
    "subject": "How to reset password",
    "created_at": "2026-02-02T10:30:00Z",
    "messages": []
  }
}
```

## Workflow Integration

1. **On message receive**: Create ticket → Process → Respond → Update ticket
2. **On escalation**: Update status to `escalated` → Add escalation reason
3. **On resolution**: Update status to `resolved` → Add resolution notes

## Error Handling

- If database unavailable: Queue operation for retry
- If customer not found: Create new customer record first
- If ticket not found: Return error, do not create duplicate

## Integration with MCP

Compiles these MCP tools:
- `postgresql_query`
- `postgresql_insert`
- `postgresql_update`

Token savings: ~90% compared to direct database queries
