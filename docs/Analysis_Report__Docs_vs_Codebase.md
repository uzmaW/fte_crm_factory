# CRM Digital FTE Factory — Analysis Report: Docs vs. Codebase

**Generated:** 2026-05-16
**Scope:** Comparison of 2 spec docs + 1 codebase implementation

---

## 1. Document Overview

### 1.1 `CRM_Digital_FTE_Factory_Analysis.docx` ("Analysis Doc")
- **Role:** High-level specification & requirements document
- **Scope:** Full-suite FTE factory covering 7+ agent types across Sales, Marketing, Service, Finance, Analytics, Customer Success
- **Key Claims:** 53 human FTEs → 7 digital, 46 freed, **$5.029M/yr net savings**

### 1.2 `The CRM Digital FTE Factory Final Hackathon 5.docx` ("Hackathon Doc")
- **Role:** Exercise guide / deliverable checklist for a hackathon
- **Scope:** Narrowed to **Customer Success Agent** with multi-channel support (Email, WhatsApp, Web Form)
- **Focus:** Implementation exercises (SDK agent, Kafka, K8s, testing)

---

## 2. Doc-to-Doc Comparison

| Aspect | Analysis Doc | Hackathon Doc | Alignment |
|--------|-------------|---------------|-----------|
| Agent scope | 7 agents (Lead, Sales Forecast, Recommendation, Financial, Service Routing, Report Gen, Analyst) | 1 agent (Customer Success only) | ⚠️ Narrowed scope |
| FTE savings | $5.029M/yr, 46 FTEs freed | Not quantified | ❌ Missing |
| Orchestration | LangChain / CrewAI / AutoGen | OpenAI Agents SDK | ⚠️ Different choice |
| CRM approach | Salesforce / HubSpot / Custom | PostgreSQL-only (no external CRM) | ✓ Aligned (FAQ clarifies) |
| Tech stack | GPT-4 / Claude / Gemini | GPT-4o | ✓ Compatible |
| Database | PostgreSQL / Supabase | PostgreSQL 16 + pgvector | ✓ Aligned |
| Streaming | Not mentioned | Kafka (aiokafka) | ✨ Added |
| Frontend | Next.js / Streamlit | Next.js (Support Form component only) | ✓ Aligned |
| Deployment | Docker / K8s / Vercel | Docker + K8s (minikube) | ✓ Aligned |
| Excel BI | 7 sheets, FTE dashboard | Not mentioned | ❌ Missing |
| Coding standards | Detailed (naming, pydantic, base class, project structure) | Referenced but not repeated | ✓ Assumed alignment |
| Agents implemented | Lead Scoring, Sales Forecast, Recommendation, Financial Analyst, Service Routing, Report Gen | Customer Success only (with multi-channel) | ❌ 6 agents missing |

### Key Gaps Between the Two Docs

1. **Scope Discrepancy:** Analysis doc describes a full-suite platform; Hackathon doc delivers only Customer Success. The other 6 agents have **zero implementation deliverables**.
2. **Financial Model Gap:** The $5.029M savings figure has no supporting deliverable in the Hackathon doc.
3. **Excel BI Gap:** 7-sheet Excel dashboard with FTE impact, agent performance, financial model, forecasting, recommendation analytics, trend analysis, and raw data — **not addressed** in Hackathon doc.
4. **Orchestration Framework Gap:** Analysis specifies LangChain/CrewAI/AutoGen; Hackathon uses OpenAI Agents SDK. These are architecturally different patterns.

---

## 3. Codebase Implementation Status

### 3.1 Overall Health

| Metric | Value |
|--------|-------|
| Source Python files | 20 |
| Test files | 5 (~700 lines) |
| K8s manifests | 8 |
| Docker compose services | 5 |
| Integration guides | 4 |
| `pyproject.toml` | ❌ MISSING |
| Runtime bugs found | 1 (likely 2) |

### 3.2 What's Implemented (Working Code)

| Component | Status | Details |
|-----------|--------|---------|
| **Pydantic Config** | ✅ Full | `production/config.py` — 30+ env vars with pydantic-settings |
| **Core Agent Loop** | ✅ Full | `customer_success_agent.py` — OpenAI tool-calling, 9 tools, 20-round limit, state tracking |
| **11 Agent Skills** | ✅ Full | `tools.py` — KB search, summarization, customer ID, history, ticket creation, sentiment, escalation, formatting, delivery, metrics |
| **System Prompts** | ✅ Full | `prompts.py` — channel-aware, escalation rules, tool-sequence enforcement |
| **Channel Formatters** | ✅ Full | `formatters.py` — EMAIL/WHATSAPP/WEB_FORM formatting with truncation |
| **Message Normalizer** | ✅ Full | `normalizer.py` — 6 channels (email, whatsapp, web_form, slack, teams, sms) |
| **Gmail Handler** | ✅ Full | `gmail_handler.py` — poll/send with OAuth2, retry, thread-aware |
| **WhatsApp Handler** | ✅ Full | `whatsapp_handler.py` — webhook parsing, send with retry |
| **Slack Handler** | ✅ Full | `slack_handler.py` — signature verification, events, threads, DMs |
| **Teams Handler** | ✅ Full | `teams_handler.py` — Bot Framework, OAuth2, activity parsing |
| **SMS Handler** | ✅ Full | `sms_handler.py` — Twilio signature validation, dual send methods |
| **PostgreSQL Schema** | ✅ Full | `schema.sql` — 6 tables + pgvector + 10 seed articles |
| **DB Queries** | ✅ Full | `queries.py` — asyncpg pool, full CRUD + vector search + keyword fallback |
| **FastAPI Server** | ✅ Full | `api/main.py` — 10 endpoints + webhook routing + dashboard + metrics |
| **HTML Templates** | ✅ Full | `templates.py` — Web Form UI + Ops Dashboard with auto-refresh |
| **Kafka Worker** | ✅ Full | `workers/message_processor.py` — consumer, DLQ, graceful shutdown |
| **KB Seeder** | ✅ Full | `seed_articles.py` — 18 articles, 5 categories |
| **Tests** | ✅ Good | 5 files, extensive mocking, unit + integration + E2E |
| **Docker** | ✅ Full | Dockerfile + docker-compose.yml (5 services) |
| **K8s Manifests** | ✅ Full | 8 manifests: namespace, configmap, secrets, deployments, service, ingress, HPA |

### 3.3 What's NOT Implemented / Broken

| Item | Status | Details |
|------|--------|---------|
| **Lead Scoring Agent** | ❌ Missing | Referenced in Analysis doc, zero code |
| **Sales Forecast Agent** | ❌ Missing | Referenced in Analysis doc, zero code |
| **Recommendation Agent** | ❌ Missing | Referenced in Analysis doc (2.5 FTE), zero code |
| **Financial Analyst Agent** | ❌ Missing | Referenced in Analysis doc (3.0 FTE, $720K), zero code |
| **Service Routing Agent** | ❌ Missing | Listed in architecture, zero code |
| **Report Generation Agent** | ❌ Missing | Listed in architecture, zero code |
| **Excel BI Dashboard** | ❌ Missing | 7-sheet design in Analysis doc, zero implementation |
| **FTE Financial Model** | ❌ Missing | $5.029M calculation not reflected in code |
| **`pyproject.toml`** | ❌ Missing | Referenced in docs but absent |
| **`webhook_router.py`** | 🐛 Bug | Calls `normalise()` (UK) but method is `normalize()` (US) — **AttributeError at runtime** |
| **`gmail_auth.py`** | 🐛 Tech Debt | Uses `pickle` serialization, incompatible with `gmail_handler.py`'s JSON approach |
| **`summarize_document` tool** | 🐛 Unreachable | Exists in `tools.py` and `ALL_TOOLS` but NOT registered in agent's `TOOL_MAP` or `OPENAI_TOOLS` — agent can never call it |
| **Slack/Teams/SMS tests** | ❌ Missing | No test coverage for these channel handlers |
| **Gmail handler tests** | ❌ Missing | No test coverage |
| **Worker tests** | ❌ Missing | `message_processor.py` untested |
| **Dashboard/Metrics endpoint tests** | ❌ Missing | `GET /dashboard`, `GET /api/metrics`, `GET /api/dashboard/live` untested |

---

## 4. Doc-to-Codebase Alignment Matrix

### 4.1 Against Analysis Doc

| Analysis Doc Requirement | Codebase Status | Gap |
|-------------------------|----------------|-----|
| Lead Scoring Agent | ❌ Not implemented | Major |
| Sales Forecast Agent | ❌ Not implemented | Major |
| Recommendation Agent (2.5 FTE) | ❌ Not implemented | Major |
| Financial Analyst Agent (3.0 FTE) | ❌ Not implemented | Major |
| Service Routing Agent | ❌ Not implemented | Major |
| Report Generation Agent | ❌ Not implemented | Major |
| Excel BI Dashboard (7 sheets) | ❌ Not implemented | Major |
| Python coding standards | ✅ Followed (PascalCase, snake_case, pydantic, typing) | None |
| Base agent design (BaseDigitalFTE) | ❌ Not directly followed; agent uses OpenAI SDK pattern instead | Moderate |
| FTE savings calculation ($5.029M) | ❌ Not in codebase | Major |
| Project structure | ⚠️ Partially matches; adds channels/, api/, workers/, k8s/ | Moderate |
| Testing standards (80% coverage, pytest) | ⚠️ Good but has coverage gaps | Minor |

### 4.2 Against Hackathon Doc

| Hackathon Doc Requirement | Codebase Status | Gap |
|--------------------------|----------------|-----|
| Python models (Pydantic schemas) | ✅ Implemented in tools.py + config.py | None |
| PostgreSQL schema | ✅ Implemented with extras (metrics, customer_identifiers) | None |
| Customer Success Agent | ✅ Fully implemented with OpenAI SDK | None |
| OpenAI Agents SDK agent | ✅ Implemented as custom tool-calling loop (not raw SDK Runner) | ⚠️ Different pattern |
| Support form endpoint (FastAPI) | ✅ POST /api/web-form | None |
| Web Support Form (React/Next.js) | ✅ Implemented as HTML template (not React component) | ⚠️ Different framework |
| Unified Message Processor | ✅ Implemented (workers/message_processor.py) | None |
| Kafka event streaming | ✅ Implemented with topic routing + DLQ | None |
| Gmail integration | ✅ Implemented (poll + send) | None |
| WhatsApp/Twilio integration | ✅ Implemented (webhook + send) | None |
| FastAPI service with channel endpoints | ✅ Implemented (10 endpoints) | None |
| Kubernetes deployment | ✅ Implemented (8 manifests) | None |
| Multi-channel E2E tests | ⚠️ Present but not exhaustive (Slack/Teams/SMS missing) | Minor |
| Load testing | ❌ Not implemented (locust file not present) | Moderate |
| Channel-specific response templates | ✅ Implemented (formatters.py) | None |
| Test dataset of 20+ edge cases | ⚠️ Partial coverage | Minor |

---

## 5. Critical Issues

### 5.1 Runtime Bugs

1. **`production/channels/webhook_router.py` — AttributeError**
   - Calls `normalizer.normalise()` (British spelling) but `MessageNormalizer` defines `normalize()` (US spelling)
   - **Impact:** Any webhook routed through this module will crash with `AttributeError: 'MessageNormalizer' object has no attribute 'normalise'`
   - **Location:** `production/channels/webhook_router.py` — the router delegates to normalizer which uses the wrong method name

2. **`production/agent/tools.py` `summarize_document` — Unreachable**
   - The `summarize_document` function is defined in `tools.py` and exported via `ALL_TOOLS`
   - **Not registered** in `customer_success_agent.py`'s `TOOL_MAP` or `OPENAI_TOOLS`
   - **Impact:** The LLM can never invoke document summarization. This skill is dead code.

3. **`production/channels/gmail_auth.py` — Pickle vs. JSON incompatibility**
   - `gmail_auth.py` serializes credentials using `pickle.dump()`
   - `gmail_handler.py` expects JSON credentials via `Credentials.from_json()` / `to_json()`
   - **Impact:** Token generated by the auth script cannot be read by the handler. A developer following the auth flow will get credential load errors at runtime.

### 5.2 Coverage Gaps

- **6 missing agents** from Analysis doc specification
- **Missing BI/Analytics layer** (Excel dashboard)
- **Missing load testing** (locust test file from Hackathon doc section 3.2)
- **Missing tests for 4 channel handlers** (Slack, Teams, SMS, Gmail)

---

## 6. Recommendations

| Priority | Action | Justification |
|----------|--------|---------------|
| P0 | Fix `webhook_router.py` method name | Runtime crash on any non-WhatsApp webhook |
| P0 | Register `summarize_document` in agent's `TOOL_MAP` | Dead code — skill exists but agent can't use it |
| P1 | Align `gmail_auth.py` to use JSON serialization | Incompatible token formats break Gmail integration |
| P1 | Add tests for Slack/Teams/SMS/Gmail handlers | Untested channel code = unknown reliability |
| P2 | Implement load testing (locust) | Required by Hackathon doc deliverable checklist |
| P2 | Add missing `pyproject.toml` | Referenced in docs but absent |
| P3 | Consider scope expansion for other agents | Analysis doc specifies 7 agents; only 1 built |

---

## 7. Summary

The codebase **strongly aligns with the Hackathon doc (Customer Success focus)** and delivers a production-ready multi-channel support agent with:
- 6 communication channels
- Kafka event streaming with DLQ
- Kubernetes deployment with auto-scaling
- 11 agent skills
- Operations dashboard
- 5 test files with good coverage

However, it **diverges significantly from the Analysis doc**, which describes a full-suite platform with 7 agents and $5.029M in FTE savings. Only the Customer Success Agent has been implemented. The financial model, Excel BI layer, and the other 6 agents (Lead Scoring, Sales Forecast, Recommendation, Financial Analyst, Service Routing, Report Generation) are **absent from both the Hackathon doc and the codebase**.

Additionally, **3 bugs/tech-debt items** were found that would cause runtime failures in specific paths.
