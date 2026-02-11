---
id: "0004"
title: "Fix dashboard notifications Kafka architecture"
stage: green
date: 2026-02-09
surface: agent
model: claude-opus-4-5-20251101
feature: 001-customer-success-fte
branch: 001-customer-success-fte
user: AlishbaFatima12
command: /sp.phr
labels: ["dashboard", "notifications", "kafka", "architecture", "upstash", "email", "whatsapp"]
links:
  spec: null
  ticket: null
  adr: null
  pr: null
files:
  - src/api/routes/support.py
  - src/api/routes/admin.py
  - src/channels/webform_handler.py
  - src/config/settings.py
  - src/kafka/producer.py
  - ui-final.html
tests:
  - none
---

## Prompt

User requested multiple fixes and analysis:
1. Staff dashboard shows fake data - needs to be live with real tickets
2. All charts must be live and updated
3. Notification panel is light/hard to see in light mode
4. Test all functionalities of customer and staff
5. Analyze email logic - when ticket submitted, who gets email? What's the role of connected email/WhatsApp?
6. Ticket submission is taking too much time - why?
7. How to connect Kafka for free (Upstash Kafka setup steps)

## Response snapshot

Comprehensive analysis and fixes were provided:
1. Confirmed dashboard IS live (not mock) - API returns real data from database
2. Fixed notification panel visibility in light mode by adding dedicated CSS styling
3. Explained email/WhatsApp architecture - user's Gmail/Twilio acts as "CloudFlow Support" contact points
4. Fixed slow ticket submission by skipping Kafka when unavailable (was retrying on each request)
5. Added Upstash Kafka authentication support to settings and producer
6. Provided step-by-step Upstash Kafka setup guide

## Outcome

- Impact: Fixed notification panel light mode visibility, optimized ticket submission performance by skipping Kafka retries, added Upstash Kafka SASL authentication support, provided complete architecture explanation
- Tests: Manual API testing via curl confirmed ticket creation and lookup working
- Files: Modified 6 files - support.py (Kafka skip), admin.py (datetime fix), webform_handler.py (direction param), settings.py (Kafka SASL settings), producer.py (SASL auth), ui-final.html (notification styling)
- Next prompts: Connect Upstash Kafka with credentials, test email sending functionality, optimize database query performance
- Reflection: The "slow ticket submission" was misdiagnosed initially - it was Kafka retry attempts, not database latency. Proper diagnosis requires checking logs carefully.

## Evaluation notes (flywheel)

- Failure modes observed: Initial assumption was database latency causing slowness, but actual cause was Kafka producer reconnection attempts on each request
- Graders run and results (PASS/FAIL): Manual testing PASS - ticket creation, lookup with short ID format working
- Prompt variant (if applicable): N/A
- Next experiment (smallest change to try): Add connection pooling or caching to reduce database round trips for frequently accessed data
