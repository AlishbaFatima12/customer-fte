---
name: "customer-identifier"
description: "Identify and unify customers across channels using email as primary key and phone as secondary. Use on EVERY incoming message to ensure cross-channel conversation continuity."
---

## When to Use

**ALWAYS** activate this skill when:
- New message received from any channel
- Need to retrieve customer history
- Need to link phone number to email
- Need to merge customer records

## Identification Priority

1. **Email Address** (Primary Key)
   - Extract from message content or metadata
   - Lookup in `customers` table

2. **Phone Number** (Secondary)
   - For WhatsApp messages
   - Link to existing customer if email mentioned

3. **Create New** (Fallback)
   - If no match found
   - Capture available identifiers

## Procedure

1. **Extract Identifiers**
   ```bash
   python scripts/identify-customer.py \
     --channel "{channel}" \
     --email "{email}" \
     --phone "{phone}" \
     --message "{message}"
   ```

2. **Lookup Customer**
   - Query by email first
   - Query by phone if no email match
   - Check `customer_identifiers` table for cross-references

3. **Handle Results**
   - Found: Return customer ID and history
   - Not found: Create new customer record
   - Multiple matches: Flag for manual review

4. **Link Identifiers**
   - If new identifier discovered, link to customer
   - Example: WhatsApp user mentions email → link phone to email

## Input Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| channel | Yes | Source channel |
| email | Conditional | Required for email/web form |
| phone | Conditional | Required for WhatsApp |
| message | No | For identifier extraction |

## Output Format

```json
{
  "success": true,
  "customer": {
    "id": "uuid",
    "email": "sarah@example.com",
    "phone": "+1-555-0101",
    "name": "Sarah Chen",
    "created_at": "2026-01-15T10:00:00Z"
  },
  "identification": {
    "method": "email_match",
    "confidence": 1.0,
    "is_new_customer": false
  },
  "history": {
    "total_tickets": 5,
    "open_tickets": 1,
    "last_contact": "2026-02-01T14:30:00Z",
    "channels_used": ["email", "whatsapp"],
    "recent_topics": ["password reset", "dashboard help"]
  }
}
```

## Cross-Channel Linking

When customer mentions identifier from different channel:

1. **WhatsApp message mentions email**:
   ```
   "My email is john@example.com"
   ```
   → Link phone to existing email record

2. **Email mentions phone**:
   ```
   "You can also reach me at +1-555-0123"
   ```
   → Add phone to existing email record

3. **Web form with phone field**:
   → Link both identifiers to same customer

## Error Handling

- Multiple customers with same phone: Flag for review
- Invalid email format: Extract and validate
- No identifiers found: Create anonymous ticket, request info

## Token Savings

Compiles MCP tools:
- `postgresql_query` (multiple lookups)
- `postgresql_insert` (new customers)
- `postgresql_update` (linking)

Savings: ~90%
- Direct queries: ~2,500 tokens per identification
- Compiled skill: ~100 tokens loaded once
