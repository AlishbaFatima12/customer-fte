# Quickstart: Customer Success Digital FTE

## Prerequisites

- Python 3.11+
- Node.js 18+ (for React web form)
- Docker & Docker Compose
- Gmail API credentials (OAuth 2.0)
- Twilio account with WhatsApp Sandbox
- OpenAI API key

## 1. Clone and Setup

```bash
cd customer-fte
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# .venv\Scripts\activate   # Windows
pip install -r requirements.txt
```

## 2. Environment Variables

```bash
cp .env.example .env
# Edit .env with your credentials:
```

Required variables:
```env
# OpenAI
OPENAI_API_KEY=sk-...

# PostgreSQL
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/customer_fte
POSTGRES_HOST=localhost
POSTGRES_DB=customer_fte
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres

# Kafka
KAFKA_BOOTSTRAP_SERVERS=localhost:9092

# Gmail
GMAIL_CLIENT_ID=...
GMAIL_CLIENT_SECRET=...
GMAIL_CREDENTIALS_JSON=path/to/credentials.json

# Twilio
TWILIO_ACCOUNT_SID=AC...
TWILIO_AUTH_TOKEN=...
TWILIO_WHATSAPP_NUMBER=whatsapp:+14155238886
```

## 3. Start Infrastructure (Docker Compose)

```bash
docker-compose up -d
```

This starts:
- **PostgreSQL 16** with pgvector extension (port 5432)
- **Kafka** + Zookeeper (port 9092)
- Creates all 8 Kafka topics automatically

## 4. Initialize Database

```bash
# Apply schema
psql $DATABASE_URL -f src/database/schema.sql

# Or use Alembic migrations
alembic upgrade head

# Seed knowledge base from product docs
python -m src.database.seed_knowledge_base
```

## 5. Start the API Server

```bash
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
```

API docs available at: http://localhost:8000/docs

## 6. Start Workers

```bash
# Message processor (main worker)
python -m src.workers.message_processor

# Metrics collector
python -m src.workers.metrics_collector

# Report generator
python -m src.workers.report_generator
```

## 7. Start Web Form (Development)

```bash
cd src/web-form
npm install
npm start
```

Web form available at: http://localhost:3000

## 8. Setup Webhooks (Development)

```bash
# Install ngrok for webhook tunneling
ngrok http 8000

# Use the ngrok URL for:
# - Twilio WhatsApp webhook: https://xxxx.ngrok.io/webhooks/whatsapp
# - Gmail push notifications: https://xxxx.ngrok.io/webhooks/gmail
```

### Configure Twilio WhatsApp Sandbox:
1. Go to Twilio Console > WhatsApp Sandbox
2. Set webhook URL: `https://xxxx.ngrok.io/webhooks/whatsapp`
3. Join sandbox by sending "join <sandbox-code>" from WhatsApp

### Configure Gmail Pub/Sub:
1. Create Pub/Sub topic in Google Cloud Console
2. Set push endpoint: `https://xxxx.ngrok.io/webhooks/gmail`
3. Watch mailbox: `python -m src.channels.gmail_handler --setup-watch`

## 9. Test

```bash
# Run all tests
pytest

# Run specific test suites
pytest tests/unit/          # Unit tests
pytest tests/integration/   # Integration tests (requires Docker)
pytest tests/e2e/           # End-to-end tests

# Load test
locust -f tests/load/locustfile.py --host=http://localhost:8000
```

## 10. Quick Smoke Test

### Web Form:
```bash
curl -X POST http://localhost:8000/api/support/submit \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test User",
    "email": "test@example.com",
    "subject": "Password Reset Help",
    "category": "technical",
    "priority": "medium",
    "message": "How do I reset my password? I forgot it and cannot log in."
  }'
```

Expected response:
```json
{
  "success": true,
  "ticket_id": "uuid-here",
  "message": "Your support request has been received. Ticket ID: uuid-here"
}
```

### Check Ticket Status:
```bash
curl http://localhost:8000/api/support/ticket/{ticket_id}
```

### Health Check:
```bash
curl http://localhost:8000/health
```

## Kubernetes Deployment

```bash
# Create namespace
kubectl apply -f k8s/namespace.yaml

# Apply configs and secrets
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secrets.yaml

# Deploy services
kubectl apply -f k8s/deployment-api.yaml
kubectl apply -f k8s/deployment-worker.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/ingress.yaml

# Enable autoscaling
kubectl apply -f k8s/hpa-api.yaml
kubectl apply -f k8s/hpa-worker.yaml

# Verify
kubectl get pods -n customer-fte
kubectl logs -f deployment/api -n customer-fte
```

## Key URLs

| Service | URL |
|---------|-----|
| FastAPI Docs | http://localhost:8000/docs |
| Health Check | http://localhost:8000/health |
| Web Form | http://localhost:3000 |
| Kafka UI (if added) | http://localhost:8080 |
