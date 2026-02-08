---
name: "escalation-handler"
description: "Handle escalation to human support with full context, proper acknowledgment, and notification. Use when escalation triggers are detected (pricing, refund, legal, negative sentiment, human request)."
---

## When to Use

Activate this skill when any escalation trigger is detected:
- Pricing/sales inquiries
- Refund/cancellation requests
- Legal/compliance mentions
- Negative sentiment (score < 0.3)
- Explicit human request
- Information not found (after 2 attempts)
- Recurring customer issues
- Security concerns

## Escalation Reason Codes

| Code | Trigger | Urgency |
|------|---------|---------|
| `pricing_inquiry` | Pricing keywords | normal |
| `refund_request` | Refund/cancel keywords | normal |
| `legal_compliance` | Legal keywords | high |
| `human_requested` | "Talk to human" | high |
| `negative_sentiment` | Score < 0.3 | high |
| `information_unavailable` | 2+ failed searches | normal |
| `recurring_issue` | 3+ tickets in 7 days | high |
| `security_incident` | Security keywords | critical |
| `account_recovery` | Can't access account | normal |

## Procedure

1. **Gather Context**
   ```bash
   python scripts/handle-escalation.py \
     --ticket-id "{ticket_id}" \
     --reason "{reason_code}" \
     --conversation-id "{conversation_id}" \
     --urgency "{urgency}"
   ```

2. **Prepare Handoff Package**
   - Full conversation transcript
   - Customer details
   - Sentiment history
   - Escalation reason
   - Recommended actions

3. **Update Records**
   - Set ticket status to `escalated`
   - Log escalation with reason
   - Publish to Kafka escalation topic

4. **Notify Human Agent**
   - Email to escalations@cloudflow.io
   - Slack notification to #support-escalations
   - PagerDuty for critical urgency

5. **Acknowledge Customer**
   - Send channel-appropriate acknowledgment
   - Set expectations for response time

## Input Parameters

| Parameter | Required | Description |
|-----------|----------|-------------|
| ticket_id | Yes | Current ticket ID |
| reason | Yes | Escalation reason code |
| urgency | No | `low`, `normal`, `high`, `critical` |
| custom_message | No | Override default acknowledgment |

## Output Format

```json
{
  "success": true,
  "escalation": {
    "id": "uuid",
    "ticket_id": "uuid",
    "reason": "negative_sentiment",
    "urgency": "high",
    "created_at": "2026-02-02T10:30:00Z"
  },
  "handoff": {
    "conversation_summary": "Customer frustrated about...",
    "sentiment_history": [0.65, 0.45, 0.25],
    "recommended_actions": ["Apologize", "Offer compensation"]
  },
  "notifications": {
    "email_sent": true,
    "slack_sent": true,
    "pagerduty_sent": false
  },
  "customer_acknowledgment": {
    "message": "I understand your frustration...",
    "response_time_promise": "1 hour"
  }
}
```

## Acknowledgment Templates

### Pricing Inquiry
> "I'd love to help with your pricing question! Let me connect you with our sales team who can provide personalized pricing. They'll reach out within 2 hours during business hours."

### Negative Sentiment
> "I can hear your frustration, and I'm really sorry for this experience. I'm escalating this to a senior support specialist who can give your issue the attention it deserves. They'll reach out within 1 hour."

### Human Requested
> "Absolutely! I'm connecting you with a member of our support team. They'll be with you shortly (typically within 15 minutes during business hours)."

### Security Incident
> "Security is our top priority. I'm immediately escalating this to our security team who will investigate right away. Please change your password and enable 2FA if you haven't already."

## Token Savings

Compiles MCP tools:
- `postgresql_insert` (escalation record)
- `kafka_produce` (escalation topic)
- `email_send` (notifications)
- `slack_post` (team notification)

Savings: ~85%
