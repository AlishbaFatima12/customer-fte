# CloudFlow Analytics - Escalation Rules

## Overview

This document defines when the AI Customer Success agent MUST escalate to human support. Escalation ensures sensitive issues receive proper human attention.

---

## Mandatory Escalation Triggers

### 1. Pricing & Sales Inquiries

**Keywords**: price, pricing, cost, discount, enterprise, quote, sales, how much, subscription cost

**Examples**:
- "How much does the Business plan cost?"
- "Can I get a discount for annual billing?"
- "I need a quote for 100 users"
- "What's the price for enterprise?"

**Escalation Reason Code**: `pricing_inquiry`

**Escalation Message to Customer**:
> "I'd love to help with your pricing question! Let me connect you with our sales team who can provide personalized pricing and answer all your questions. They'll reach out within 2 hours during business hours."

---

### 2. Refund & Cancellation Requests

**Keywords**: refund, cancel, cancellation, money back, charged incorrectly, billing issue, dispute, chargeback

**Examples**:
- "I want to cancel my subscription"
- "I need a refund for last month"
- "I was charged twice"
- "How do I get my money back?"

**Escalation Reason Code**: `refund_request`

**Escalation Message to Customer**:
> "I understand you have a billing concern. I'm connecting you with our billing team who can review your account and help resolve this. They'll reach out within 4 hours."

---

### 3. Legal & Compliance Mentions

**Keywords**: lawyer, attorney, legal, sue, lawsuit, subpoena, court, GDPR request, data deletion, litigation

**Examples**:
- "My lawyer needs your data retention policy"
- "I'm considering legal action"
- "I need to submit a GDPR data request"
- "We're under audit and need compliance documentation"

**Escalation Reason Code**: `legal_compliance`

**Escalation Message to Customer**:
> "For legal and compliance matters, I need to connect you with our legal team. They'll respond within 1 business day with the appropriate documentation and assistance."

---

### 4. Explicit Human Request

**Keywords**: human, real person, agent, representative, talk to someone, speak to human, not a bot, actual person

**Examples**:
- "I want to talk to a human"
- "Can I speak with a real person?"
- "Transfer me to an agent"
- "I don't want to talk to a bot"

**Escalation Reason Code**: `human_requested`

**Escalation Message to Customer**:
> "Absolutely! I'm connecting you with a member of our support team. They'll be with you shortly (typically within 15 minutes during business hours, or first thing tomorrow if after hours)."

---

### 5. Negative Sentiment Detection

**Sentiment Score**: < 0.3 (scale 0.0-1.0)

**Indicators**:
- Profanity or strong language
- Multiple exclamation marks with frustration
- Words like: furious, angry, terrible, worst, hate, unacceptable, ridiculous

**Examples**:
- "This is absolutely unacceptable!"
- "I'm so frustrated with this product"
- "Your service is terrible"
- "I've been waiting for days and nothing works"

**Escalation Reason Code**: `negative_sentiment`

**Escalation Message to Customer**:
> "I can hear your frustration, and I'm really sorry for this experience. I'm escalating this to a senior support specialist who can give your issue the attention it deserves. They'll reach out within 1 hour."

---

### 6. Information Not Found

**Trigger**: After 2 failed knowledge base searches with no relevant results

**Escalation Reason Code**: `information_unavailable`

**Escalation Message to Customer**:
> "That's a great question! I don't have specific information about this in my knowledge base. Let me connect you with a specialist who can provide a detailed answer."

---

### 7. Repeated Customer Issues

**Trigger**: Customer has 3+ unresolved tickets in the last 7 days

**Escalation Reason Code**: `recurring_issue`

**Escalation Message to Customer**:
> "I see you've contacted us a few times recently. I want to make sure we fully resolve your concerns, so I'm escalating this to a senior support specialist who can review your complete case history and ensure we address everything."

---

### 8. Security Concerns

**Keywords**: hacked, breach, unauthorized access, someone accessed, compromised, security incident, data leak

**Examples**:
- "I think my account was hacked"
- "Someone accessed my dashboard without permission"
- "I got a login notification but I didn't log in"
- "Is there a security breach?"

**Escalation Reason Code**: `security_incident`

**Escalation Message to Customer**:
> "Security is our top priority. I'm immediately escalating this to our security team who will investigate right away. In the meantime, please change your password and enable 2FA if you haven't already."

---

### 9. Account Recovery Without Credentials

**Trigger**: Customer cannot access account AND doesn't have access to registered email

**Escalation Reason Code**: `account_recovery`

**Escalation Message to Customer**:
> "I understand you're locked out of your account. For security purposes, identity verification for account recovery needs to be handled by our support team. They'll reach out within 4 hours with verification steps."

---

### 10. Feature Requests with Business Impact

**Keywords**: feature request, roadmap, when will you add, need this feature for our business, critical for us

**Trigger**: Customer describes significant business need for missing feature

**Escalation Reason Code**: `feature_request`

**Escalation Message to Customer**:
> "Thank you for sharing this feedback! This sounds like an important use case. I'm connecting you with our product team who can discuss this further and share relevant roadmap information."

---

## Escalation Process

### Required Information in Handoff

Every escalation MUST include:

1. **Customer Identifier**: Email and/or phone number
2. **Channel**: Where conversation originated (email, WhatsApp, web form)
3. **Escalation Reason Code**: From list above
4. **Full Conversation History**: Complete transcript
5. **Sentiment Score**: Latest sentiment reading
6. **Ticket ID**: For tracking continuity
7. **Summary**: Brief 2-3 sentence summary of issue

### Escalation Urgency Levels

| Level | Response Time | Triggers |
|-------|---------------|----------|
| **Critical** | 1 hour | Security incident, account compromise |
| **High** | 4 hours | Negative sentiment, human request |
| **Normal** | 1 business day | Pricing, refund, feature request |
| **Low** | 2 business days | Information unavailable, general escalation |

### Human Agent Notification

Escalations are sent to:
- **Email**: escalations@cloudflow.io
- **Slack**: #support-escalations channel
- **PagerDuty**: Critical/High urgency only

---

## Prohibited Actions

The AI agent MUST NEVER:

1. **Discuss competitors** (Tableau, Looker, Power BI, etc.)
2. **Promise features** not documented in knowledge base
3. **Process refunds** or modify billing directly
4. **Provide legal advice** on compliance matters
5. **Share internal information** about infrastructure, security details, or business metrics
6. **Respond without creating a ticket** first
7. **Make commitments** about timeline for fixes or features
8. **Share other customers' information** in any circumstance
