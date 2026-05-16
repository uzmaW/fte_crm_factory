# Customer Success Digital FTE

A production-ready 24/7 AI-powered customer support system (Digital Full-Time Equivalent) built with OpenAI GPT-4o, FastAPI, PostgreSQL (pgvector), and Apache Kafka.

---

## Architecture

```
┌─────────────────────────────────────────────────┐
│          CHANNEL INTAKE LAYER                   │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐     │
│  │  Gmail   │  │ WhatsApp │  │ Web Form │     │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘     │
└───────┼──────────────┼──────────────┼───────────┘
        └──────────────┴──────────────┘
                       ▼
┌─────────────────────────────────────────────────┐
│      EVENT STREAMING LAYER (Kafka)              │
│  Topics: incoming, escalations, metrics, dlq    │
└──────────────────┬──────────────────────────────┘
                   ▼
┌─────────────────────────────────────────────────┐
│      AGENT PROCESSING LAYER                     │
│  OpenAI GPT-4o + 11 Function Tools/Skills       │
└──────────────────┬──────────────────────────────┘
                   ▼
┌─────────────────────────────────────────────────┐
│   DATA PERSISTENCE LAYER (PostgreSQL+pgvector)  │
│   customers, conversations, messages,           │
│   tickets, knowledge_base, metrics              │
└─────────────────────────────────────────────────┘
```

## Project Structure

```
.
├── production/
│   ├── agent/
│   │   ├── customer_success_agent.py  # Core agent + OpenAI tool-calling loop
│   │   ├── tools.py                   # All 11 skills as async function tools
│   │   ├── prompts.py                 # System prompt templates
│   │   └── formatters.py             # Channel-aware response formatting
│   ├── channels/
│   │   ├── normalizer.py             # Unified message format (all channels)
│   │   ├── gmail_handler.py          # Gmail API polling + reply
│   │   └── whatsapp_handler.py       # Twilio WhatsApp send/receive
│   ├── api/
│   │   ├── main.py                   # FastAPI app (webhooks, web form, metrics)
│   │   └── templates.py             # Web form HTML UI
│   ├── workers/
│   │   └── message_processor.py     # Kafka consumer worker
│   ├── database/
│   │   ├── schema.sql                # PostgreSQL schema + seed data
│   │   └── queries.py               # Async database access functions
│   └── config.py                    # Pydantic settings
├── tests/
│   ├── test_normalizer.py
│   ├── test_formatters.py
│   ├── test_tools.py
│   ├── test_api.py
│   └── test_e2e.py
├── k8s/                             # Kubernetes manifests
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

## Quick Start

### 1. Clone & Configure

```bash
cp .env.example .env
# Edit .env and add your API keys:
#   OPENAI_API_KEY=sk-...
#   TWILIO_ACCOUNT_SID=...
#   TWILIO_AUTH_TOKEN=...
```

### 2. Start with Docker Compose

```bash
docker-compose up -d
```

This starts:
- PostgreSQL (with pgvector + schema auto-applied)
- Zookeeper + Kafka (topics auto-created)
- FastAPI API server → http://localhost:8000
- Kafka worker (message processor)

### 3. Open the Web Form

Visit **http://localhost:8000** in your browser.

### 4. Configure WhatsApp (Twilio)

Set your Twilio webhook URL to:
```
https://your-domain.com/webhook/whatsapp
```

### 5. Configure Gmail

Place `credentials/gmail_credentials.json` (from Google Cloud Console) in the `credentials/` directory. On first run, the OAuth flow will generate `credentials/gmail_token.json`.

---

## 11 Agent Skills

| # | Skill | Category |
|---|-------|----------|
| 1 | Knowledge Base Search (vector) | Knowledge Management |
| 2 | Document Summarization | Knowledge Management |
| 3 | Customer Identification (cross-channel) | Customer Management |
| 4 | Customer History Retrieval | Customer Management |
| 5 | Ticket Creation (auto-classify) | Conversation Management |
| 6 | Sentiment Analysis | Conversation Management |
| 7 | Escalation Management | Conversation Management |
| 8 | Channel-Aware Response Formatting | Channel Adaptation |
| 9 | Multi-Channel Message Delivery | Channel Adaptation |
| 10 | Metrics Collection | Analytics & Reporting |
| 11 | Performance Tracking (via DB) | Analytics & Reporting |

## Escalation Rules

The agent escalates **immediately** when:
- Customer asks about pricing, refunds, or billing disputes
- Legal keywords detected ("lawyer", "sue", "legal action")
- Sentiment score < 0.3 (negative)
- Customer explicitly requests a human agent
- No relevant knowledge base results found

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/` | Web Form UI |
| `GET` | `/health` | Health check (K8s probe) |
| `POST` | `/api/web-form` | Submit support request |
| `GET` | `/api/ticket/{id}` | Ticket status + messages |
| `GET` | `/api/metrics` | Live metrics (24h summary) |
| `POST` | `/webhook/whatsapp` | Twilio inbound webhook |
| `POST` | `/api/gmail/poll` | Manual Gmail poll trigger |

## Running Tests

```bash
pip install -r requirements.txt
pytest tests/ -v
```

## Kubernetes Deployment

```bash
# Build and push image
docker build -t your-registry/customer-success-fte:latest .
docker push your-registry/customer-success-fte:latest

# Deploy
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/configmap.yaml
kubectl apply -f k8s/secrets.yaml       # Fill in real values first!
kubectl apply -f k8s/deployment-api.yaml
kubectl apply -f k8s/deployment-worker.yaml
kubectl apply -f k8s/service.yaml
kubectl apply -f k8s/ingress.yaml
kubectl apply -f k8s/hpa.yaml

# Verify
kubectl get pods -n customer-success-fte
kubectl logs -f deployment/fte-api -n customer-success-fte
```

## Performance Targets

| Metric | Target |
|--------|--------|
| P95 Processing Latency | < 3 seconds |
| End-to-End Delivery | < 30 seconds |
| Escalation Rate | < 20% |
| Sentiment Positive | > 80% |
| Cross-Channel ID Accuracy | > 95% |
| System Uptime | > 99.9% |

## Cost Comparison

| | Human FTE | Digital FTE |
|-|-----------|-------------|
| Annual Cost | $75,000 | ~$2,700 |
| Availability | 40 hrs/week | 168 hrs/week |
| Response Time | 5–60 min | < 30 sec |

---

**Version:** 1.0.0 | **License:** Internal Use Only
