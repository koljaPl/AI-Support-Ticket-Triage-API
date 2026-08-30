# AI Support Ticket Triage API

[![Python 3.12+](https://img.shields.io/badge/python-3.12%20%7C%203.13-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2-e92063.svg)](https://docs.pydantic.dev/)
[![OpenAI Structured Outputs](https://img.shields.io/badge/OpenAI-Native%20Structured%20Outputs-412991.svg?logo=openai&logoColor=white)](https://platform.openai.com/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Tests Coverage](https://img.shields.io/badge/coverage-100%25-brightgreen.svg)](https://github.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> **Turn unstructured customer support tickets into validated, structured JSON actions in milliseconds.**

A production-grade, asynchronous microservice built with **FastAPI**, **Pydantic v2**, and **OpenAI Native Structured Outputs**. Designed specifically for enterprise support desk automation, CRM integration pipelines, and intelligent ticket routing.

---

## 🎯 Executive Overview & Value Proposition

Customer support teams drown in unstructured free-text tickets arriving via emails, web forms, and in-app chats. Manual classification creates response bottlenecks, delays critical SLA escalations, and costs support organizations millions annually.

This microservice provides a drop-in, highly resilient triage engine that instantly extracts:
- **Category Classification** (`billing`, `technical`, `account`, `sales`, `other`)
- **Actionable Priority & Urgency** (`low`, `medium`, `high`, `urgent`)
- **Concise 1–2 Sentence Executive Summary**
- **Escalation Indicator** (`requires_human: true/false` for automated vs. manual routing)
- **Model Confidence Score** (0.0 to 1.0 calibrated certainty)
- **Empathetic, Safe Suggested First Response** (ready to send or review)

---

## 🏗️ Architecture & Processing Flow

```text
                               ┌────────────────────────────────────────────────────────┐
                               │                    Incoming Client                     │
                               │           (Zendesk, Salesforce, Custom App)            │
                               └──────────────────────────┬─────────────────────────────┘
                                                          │  POST /v1/tickets/analyze
                                                          ▼
┌────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ FastAPI Application Gateway                                                                            │
│                                                                                                        │
│   1. HTTP Request Ingestion                                                                            │
│   2. Strict Pydantic v2 Validation (min/max lengths, whitespace sanitation, typing)                     │
│      ├── Invalid Syntax / Whitespace / Length Bounds  ──▶  HTTP 400 Bad Request                        │
│      └── Schema Structure Mismatch / Missing Fields   ──▶  HTTP 422 Unprocessable Content              │
└─────────────────────────────────────────┬──────────────────────────────────────────────────────────────┘
                                          │  Validated TicketRequest
                                          ▼
┌────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ Resilient AI Service Layer (app/services/ai_service.py)                                               │
│                                                                                                        │
│   • Tier-3 Dispatcher Prompt Construction (Deterministic System Rules)                                 │
│   • AsyncOpenAI client.beta.chat.completions.parse(response_format=TicketAnalysis)                     │
│   • Tenacity Exponential Backoff Retries (Max 3 attempts on 429, timeouts, connection drops, 5xx)      │
│   • Strict Client Timeout Guard (Default: 10.0s)                                                       │
│   • Fail-safe Exception Translation: Upstream failures  ──▶  HTTP 503 Service Unavailable              │
└─────────────────────────────────────────┬──────────────────────────────────────────────────────────────┘
                                          │  OpenAI API Structured Response
                                          ▼
┌────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│ Pydantic v2 Response Verification                                                                     │
│                                                                                                        │
│   • Guarantees 100% adherence to TicketAnalysis schema                                                 │
│   • Sanitizes against prompt injection or hallucinated keys                                            │
└─────────────────────────────────────────┬──────────────────────────────────────────────────────────────┘
                                          │  HTTP 200 OK
                                          ▼
                               ┌────────────────────────────────────────────────────────┐
                               │               Standardized JSON Response               │
                               │          (CRM Webhook, Slack bot, Dispatcher)          │
                               └────────────────────────────────────────────────────────┘
```

---

## ⚡ Live Example

### Request Payload (`POST /v1/tickets/analyze`)

```json
{
  "subject": "Unexpected $450 charge on corporate credit card ending 4821",
  "message": "Hi support team,\n\nWe noticed an unexpected charge of $450 on our corporate Visa ending in 4821 dated August 28th. According to our agreement, our monthly seat tier is $150. Could you please look into why we were charged 3x our contracted rate, provide an itemized receipt, and issue a refund for the overcharge?\n\nThank you,\nSarah Jenkins\nDirector of Finance, Acme Corp"
}
```

### Structured Output Response (`HTTP 200 OK`)

```json
{
  "category": "billing",
  "priority": "high",
  "summary": "Customer Sarah Jenkins reports an unexpected $450 charge on their corporate card versus their $150 contracted tier, requesting an itemized receipt and refund for the discrepancy.",
  "requires_human": true,
  "confidence": 0.98,
  "suggested_reply": "Hi Sarah,\n\nThank you for bringing this to our attention. I understand you were unexpectedly billed $450 instead of your contracted $150 monthly rate for card ending 4821. I have escalated this directly to our billing and finance team to review your contract terms and audit the recent charge. A billing specialist will follow up shortly with your itemized breakdown and next steps regarding the refund.\n\nBest regards,\nCustomer Support Team"
}
```

---

## 🛡️ Production Engineering Highlights

| Feature | Implementation | Business Benefit |
|---|---|---|
| **Zero-Drift Structured Outputs** | `client.beta.chat.completions.parse` with Pydantic v2 schema | Eliminates regex hacks and JSON decoding crashes; 100% type reliability. |
| **Resilient Retry Mechanism** | `tenacity.AsyncRetrying` with exponential backoff | Automatic recovery from network blips, OpenAI rate limits (429), and gateway timeouts. |
| **Fail-Safe Error Boundary** | Custom `AIServiceUnavailableException` & handlers | Upstream provider outages return clean HTTP 503 JSON; zero internal stack trace leaks. |
| **Strict Request Validation** | Pydantic v2 validators + whitespace stripping | Rejects blank or malformed input with informative HTTP 400/422 responses before LLM invocation. |
| **Microservice Simplicity** | No SQL, No Redis, No Celery, No Kafka | Self-contained, lightweight container footprint (<150MB), sub-millisecond local overhead, trivial horizontal scaling. |
| **Security Hardened** | Non-root container user (`appuser`), explicit timeouts | Complies with container security standards (CIS benchmarks, OWASP API Top 10). |
| **100% Offline Test Suite** | 35 pytest unit & integration tests with 100% coverage | Fully reproducible CI runs with zero live API dependencies or external costs. |

---

## 📂 Project Structure

```text
AI-Support-Ticket-Triage-API/
├── app/
│   ├── __init__.py               # Package metadata and version definition
│   ├── main.py                   # FastAPI initialization, CORS, exception handlers, and lifespan
│   ├── config.py                 # Pydantic Settings loaded from environment variables
│   ├── api/
│   │   ├── __init__.py           # Router aggregation
│   │   ├── health.py             # GET /health operational probe
│   │   └── tickets.py            # POST /v1/tickets/analyze endpoint
│   ├── schemas/
│   │   ├── __init__.py           # Schema exports
│   │   └── ticket.py             # TicketRequest, TicketAnalysis, and ErrorResponse models
│   ├── services/
│   │   ├── __init__.py           # Service exports
│   │   └── ai_service.py         # AsyncOpenAI integration with Tenacity exponential retries
│   └── prompts/
│       ├── __init__.py           # Prompt exports
│       └── ticket_triage.py      # Tier-3 Dispatcher system prompt and message builders
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py               # Asynchronous HTTP client, mocked LLM clients, and fixtures
│   ├── test_health.py            # Health check and OpenAPI documentation tests
│   ├── test_tickets_api.py       # End-to-end endpoint tests with mocked service
│   ├── test_validation.py        # Input boundaries, missing fields, and error format tests
│   └── test_ai_service.py        # Native parsing, retry backoff, and exception handling tests
│
├── examples/
│   ├── billing.json              # Realistic invoice / overcharge sample ticket
│   ├── technical.json            # Webhook 500 delivery error sample ticket
│   └── urgent.json               # Critical enterprise SSO outage sample ticket
│
├── .github/
│   └── workflows/
│       └── tests.yml             # GitHub Actions CI matrix (linting, formatting, coverage)
│
├── .dockerignore                 # Exclusions for clean container builds
├── .env.example                  # Template of required and optional environment variables
├── .gitignore                    # Git exclusions
├── Dockerfile                    # Multi-stage lightweight non-root production container
├── docker-compose.yml            # Container orchestration specification
├── pyproject.toml                # Project dependencies, ruff linter, and pytest configuration
└── README.md                     # Client-facing documentation
```

---

## 🚀 Quickstart Guide

### Option 1: Run via Docker (Recommended)

1. Clone the repository:
   ```bash
   git clone https://github.com/koljaPl/AI-Support-Ticket-Triage-API.git
   cd AI-Support-Ticket-Triage-API
   ```

2. Run with Docker in one command:
   ```bash
   docker run -d \
     --name ai-support-triage-api \
     -p 8000:8000 \
     -e OPENAI_API_KEY="your-openai-api-key-here" \
     $(docker build -q .)
   ```

3. Test the health endpoint:
   ```bash
   curl http://localhost:8000/health
   # {"status":"ok","version":"1.0.0"}
   ```

---

### Option 2: Run via Docker Compose

1. Copy `.env.example` to `.env` and provide your OpenAI API key:
   ```bash
   cp .env.example .env
   # Edit .env and set OPENAI_API_KEY
   ```

2. Start the service:
   ```bash
   docker compose up -d --build
   ```

3. View live logs:
   ```bash
   docker compose logs -f api
   ```

---

### Option 3: Local Development Setup (uv / venv)

#### Prerequisites
- Python 3.12 or 3.13
- [uv](https://github.com/astral-sh/uv) (recommended) or standard `venv` + `pip`

#### Setup Steps

1. Create a virtual environment and install dependencies:
   ```bash
   # Using uv:
   uv venv .venv
   uv pip install --python .venv/bin/python -e ".[dev]"

   # Or using standard python:
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -e ".[dev]"
   ```

2. Configure environment:
   ```bash
   cp .env.example .env
   # Edit .env with your favorite editor
   ```

3. Start the development server with auto-reload:
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

4. Open the interactive OpenAPI documentation in your browser:
   - **Swagger UI:** [http://localhost:8000/docs](http://localhost:8000/docs)
   - **ReDoc:** [http://localhost:8000/redoc](http://localhost:8000/redoc)

---

## 🧪 Testing & Code Quality

The test suite includes **35 tests** covering endpoint integration, input boundary validation, tenacity retry mechanics, and edge case error handling. All upstream LLM calls are mocked to ensure zero cost, deterministic behavior, and 100% offline capability.

### Run Test Suite with Coverage
```bash
pytest -v
```

**Coverage Report:**
```text
Name                           Stmts   Miss  Cover   Missing
------------------------------------------------------------
app/__init__.py                    1      0   100%
app/api/__init__.py                3      0   100%
app/api/health.py                  8      0   100%
app/api/tickets.py                 8      0   100%
app/config.py                     19      0   100%
app/main.py                       64      0   100%
app/prompts/__init__.py            2      0   100%
app/prompts/ticket_triage.py       4      0   100%
app/schemas/__init__.py            2      0   100%
app/schemas/ticket.py             36      0   100%
app/services/__init__.py           2      0   100%
app/services/ai_service.py        71      0   100%
------------------------------------------------------------
TOTAL                            220      0   100%
```

### Run Code Quality Checks (Ruff)
```bash
# Check code style and linting rules
ruff check app tests

# Check code formatting
ruff format --check app tests
```

---

## 📡 API Reference & Error Contracts

### Endpoints

| Method | Route | Description | Status Codes |
|---|---|---|---|
| `GET` | `/health` | Health probe & version check | `200 OK` |
| `POST` | `/v1/tickets/analyze` | Triage & analyze support ticket | `200 OK`, `400 Bad Request`, `422 Unprocessable Content`, `503 Service Unavailable` |

### Error Responses Contract

All API errors return a uniform `ErrorResponse` schema:

```json
{
  "detail": "Human-readable description of the error",
  "error_code": "MACHINE_READABLE_ERROR_CODE"
}
```

#### Standard Error Codes:
- `VALIDATION_ERROR` (HTTP 400): Subject/message too short, too long, empty string, or malformed JSON syntax.
- `SCHEMA_VALIDATION_ERROR` (HTTP 422): Missing required fields or payload structure mismatch.
- `AI_SERVICE_UNAVAILABLE` (HTTP 503): Upstream OpenAI connection failure, timeout, or rate limits exhausted after retries.
- `INTERNAL_SERVER_ERROR` (HTTP 500): Unhandled exception caught safely at the application boundary.

---

## 📄 License

This project is licensed under the [MIT License](LICENSE).
