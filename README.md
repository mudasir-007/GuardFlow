# GuardFlow

**A FastAPI-powered LLM application with LangGraph orchestration, input security controls, retrieval-augmented generation, response caching, and observability.**

[![Python](https://img.shields.io/badge/Python-3.12%2B-blue)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-API-009688)](https://fastapi.tiangolo.com/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Agent%20Orchestration-purple)](https://langchain-ai.github.io/langgraph/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

GuardFlow is a Python-based LLM application designed to provide a structured interface for interacting with language models while incorporating input validation, prompt-injection detection, personally identifiable information (PII) masking, response validation, and request observability.

The backend combines FastAPI with LangGraph to implement a retrieval-augmented generation (RAG) workflow. It also provides an in-memory response cache, a knowledge-management interface, and operational endpoints for monitoring application behavior.

A React frontend provides interfaces for chat, security inspection, application metrics, knowledge management, and settings.

---

## Table of Contents

- [1. Project Overview](#1-project-overview)
- [2. Key Features](#2-key-features)
- [3. System Architecture](#3-system-architecture)
- [4. Application Workflow](#4-application-workflow)
- [5. Technology Stack](#5-technology-stack)
- [6. Project Structure](#6-project-structure)
- [7. Prerequisites and Installation](#7-prerequisites-and-installation)
- [8. Environment Configuration](#8-environment-configuration)
- [9. API Reference](#9-api-reference)
- [10. Usage Examples](#10-usage-examples)
- [11. Internal Design and Implementation](#11-internal-design-and-implementation)
- [12. Security Considerations](#12-security-considerations)
- [13. Testing and Development](#13-testing-and-development)
- [14. Limitations and Future Improvements](#14-limitations-and-future-improvements)
- [15. Contributing](#15-contributing)
- [16. License](#16-license)

---

## 1. Project Overview

### What is GuardFlow?

GuardFlow is a full-stack LLM application that introduces a security and processing layer between incoming user requests and language-model inference.

Instead of forwarding every request directly to an LLM, the backend performs input inspection, sanitization, and PII masking before invoking its agent.

The application also validates generated responses before returning them to the caller.

### Problem Statement

Applications that integrate LLMs can encounter several challenges:

- Prompt-injection attempts embedded in user input.
- Accidental exposure of personal information.
- Sensitive credentials appearing in generated responses.
- Repeated model requests increasing inference costs.
- Irrelevant retrieved documents reducing answer quality.
- Limited visibility into application performance and failures.

GuardFlow addresses these concerns through a modular backend pipeline.

### Main Objectives

1. Inspect and normalize incoming user messages.
2. Detect known prompt-injection patterns.
3. Mask supported categories of personally identifiable information.
4. Provide retrieval-augmented question answering.
5. Improve retrieval relevance through grading and query rewriting.
6. Validate generated responses before returning them.
7. Reduce repeated inference through TTL-based caching.
8. Expose operational metrics and request information.
9. Support both an offline demonstration mode and an LLM-powered mode.

### Intended Use Cases

- Internal knowledge assistants.
- Document-based question-answering applications.
- LLM-powered developer tools.
- Experimental AI security demonstrations.
- Applications requiring input PII masking.
- RAG-based conversational interfaces.

---

## 2. Key Features

### 2.1 Prompt-Injection Detection

**Implementation:** `backend/security.py`

GuardFlow implements a regular-expression-based input inspection mechanism.

The sanitizer checks for known instruction-manipulation patterns, including:

- Attempts to ignore previous instructions.
- Attempts to disregard earlier prompts.
- Attempts to introduce new instructions.
- References to system prompts.
- Attempts to activate developer or jailbreak modes.
- Attempts to bypass safety restrictions.

The implementation also normalizes Unicode using NFKC and removes selected invisible Unicode characters before evaluating suspicious patterns.

Detected injection attempts are rejected before reaching the agent.

### 2.2 PII Detection and Masking

**Implementation:** `backend/security.py`

The `PIIDetector` class identifies supported sensitive information using regular expressions.

Supported categories include:

| Category | Replacement |
|---|---|
| Email addresses | `[EMAIL REDACTED]` |
| Phone numbers | `[PHONE REDACTED]` |
| Social Security numbers | `[SSN REDACTED]` |
| Credit-card-like numbers | `[CARD REDACTED]` |
| IP addresses | `[IP REDACTED]` |

Detected information is replaced before the request reaches the cache and agent.

The same PII detection mechanism is used when validating generated responses.

### 2.3 Input Sanitization

**Implementation:** `InputSanitizer`

Input sanitization performs several transformations:

- Unicode NFKC normalization.
- Removal of selected zero-width and invisible characters.
- Removal of disallowed control characters.
- Removal of repeated prompt delimiters.
- Neutralization of template-style double braces.
- Whitespace trimming.

The sanitizer checks suspicious patterns against the original input before applying the cleaning transformations.

### 2.4 LangGraph-Based RAG Agent

**Implementation:** `backend/agent.py`

The production agent implements a graph-based RAG workflow.

Its main processing nodes are:

1. Retrieve relevant documents.
2. Grade retrieved document relevance.
3. Rewrite the query when retrieval quality is insufficient.
4. Generate an answer using accepted document context.
5. Return a fallback response when no useful documents are available.

The implementation uses a relevance threshold of `0.5`, retrieves up to three documents per search, and allows up to two query rewrites by default.

### 2.5 Offline Demo Mode

**Implementation:** `backend/demo_agent.py`

GuardFlow includes an alternative agent that does not require an external LLM provider.

The demo agent:

- Loads the available knowledge documents.
- Tokenizes queries and document chunks.
- Calculates keyword overlap.
- Selects up to two matching chunks.
- Constructs a response from the selected content.

Enable it using:

```bash
DEMO_MODE=true
```

Demo mode is useful for testing the API and frontend without configuring an LLM provider.

It is not equivalent to production RAG inference.

### 2.6 TTL Response Caching

**Implementation:** `backend/cache.py`

GuardFlow implements an in-memory, thread-safe response cache.

Its characteristics include:

- SHA-256 cache keys.
- Lowercase query normalization.
- Whitespace normalization.
- Time-to-live expiration.
- Least-recently-used eviction.
- Cache hit and miss statistics.
- Manual cache invalidation.

Default configuration:

| Setting | Default |
|---|---:|
| Cache TTL | 3600 seconds |
| Maximum entries | 1000 |

The cache is process-local and is lost when the application restarts.

### 2.7 Output Validation

**Implementation:** `OutputValidator` in `backend/security.py`

Generated responses are inspected before being returned.

The validator checks for:

- Supported PII patterns.
- Recognized secret-like strings.
- Selected potentially harmful response patterns.

PII is masked. Responses matching configured secret or harmful-content patterns are replaced with:

```text
[CONTENT BLOCKED]
```

### 2.8 Monitoring and Observability

**Implementation:** `backend/monitoring.py`

The application provides:

- Structured JSON logging.
- Request latency measurements.
- Input and output token usage.
- Error counts.
- Blocked-request counts.
- Cache hit-rate statistics.
- Optional LangSmith tracing.

### 2.9 Knowledge Management

The application provides endpoints for inspecting indexed sources and adding documents.

Documents are split into chunks, processed for suspicious content and PII, and indexed into the agent's vector store.

Adding documents also clears the response cache to prevent previously cached answers from being reused against changed knowledge.

### 2.10 React Dashboard

**Implementation:** `frontend/src/App.jsx`

The React application exposes five main interfaces:

- Chat
- Security
- Dashboard
- Knowledge
- Settings

The application periodically polls the backend health endpoint and displays the current service state.

---

## 3. System Architecture

### High-Level Architecture

GuardFlow is organized into three primary layers:

**Frontend Layer**

Provides the browser-based user interface and communicates with the FastAPI backend.

**Application Layer**

Handles API routing, validation, security checks, caching, agent invocation, and response construction.

**Agent and Knowledge Layer**

Implements retrieval, relevance grading, query rewriting, generation, and knowledge management.

### Architecture Diagram

```mermaid
flowchart TB
    U[User] --> UI[React Frontend]

    UI --> API[FastAPI Application]

    API --> AUTH[Optional API Key Authentication]

    AUTH --> SEC[Security Layer]

    SEC --> SAN[Input Sanitizer]
    SEC --> PII[PII Detector]

    SAN --> CACHE[Response Cache]
    PII --> CACHE

    CACHE -->|Cache Hit| RESP[Response Construction]

    CACHE -->|Cache Miss| AGENT[Agent Interface]

    AGENT --> MODE{Execution Mode}

    MODE -->|Production| GRAPH[LangGraph RAG Agent]
    MODE -->|Demo| DEMO[Keyword-Based Demo Agent]

    GRAPH --> RET[Document Retrieval]
    RET --> GRADE[Relevance Grading]
    GRADE --> DEC{Relevant Documents?}

    DEC -->|No, retries remain| REWRITE[Query Rewriting]
    REWRITE --> RET

    DEC -->|Yes| GEN[LLM Generation]
    DEC -->|No, retries exhausted| FALLBACK[Fallback Response]

    DEMO --> KEYWORD[Keyword Overlap Retrieval]

    GEN --> OUT[Output Validation]
    FALLBACK --> OUT
    KEYWORD --> OUT

    OUT --> CACHESTORE[Cache Successful Result]
    CACHESTORE --> RESP

    RESP --> UI
    UI --> U

    API --> MON[Metrics and JSON Logging]
    GRAPH --> TRACE[Optional LangSmith Tracing]
```

### Component Responsibilities

| Component | Responsibility |
|---|---|
| `main.py` | FastAPI application, routing, authentication, and orchestration |
| `models.py` | Pydantic request and response schemas |
| `security.py` | Input sanitization, injection detection, PII masking, output validation |
| `cache.py` | In-memory TTL and LRU response caching |
| `agent.py` | LangGraph production RAG workflow |
| `demo_agent.py` | Offline keyword-based agent |
| `knowledge_base.py` | Document loading, chunking, embeddings, and vector storage |
| `providers.py` | LLM and embedding provider selection |
| `monitoring.py` | Metrics, logging, token usage, and LangSmith configuration |

---

## 4. Application Workflow

### Request Lifecycle

The main `/chat` endpoint implements the following execution sequence.

**Step 1: Request Reception**

The client submits a JSON request containing a message and an optional user identifier.

FastAPI validates the request using the `ChatRequest` Pydantic model.

**Step 2: Security Inspection**

The security layer:

- Checks input length.
- Detects configured prompt-injection patterns.
- Normalizes Unicode.
- Removes selected unsafe formatting characters.
- Detects and masks supported PII.

Blocked requests return an HTTP 400 response.

**Step 3: Cache Lookup**

The sanitized message is used as the cache lookup input.

The cache normalizes the query and calculates its SHA-256 key.

If a valid entry exists, the cached response is returned without invoking the agent.

**Step 4: Agent Invocation**

If the cache misses, the configured agent is invoked.

Production mode executes the LangGraph workflow.

Demo mode executes keyword-based retrieval.

**Step 5: Output Validation**

The generated answer is inspected for configured secret patterns, harmful-content patterns, and PII.

PII is masked, while matching secret or harmful patterns cause the answer to be blocked.

**Step 6: Cache Storage**

Eligible validated responses are stored in the cache.

Fully blocked answers are not cached.

**Step 7: Response Construction**

The API returns the answer along with:

- Cache status.
- Retrieved sources.
- Security notes.
- Pipeline execution details.
- Retry count.
- Relevance score.
- Request identifier.
- Total latency.

### Workflow Diagram

```mermaid
flowchart TD
    A[Incoming POST /chat] --> B[Pydantic Request Validation]

    B --> C[Generate Request ID]
    C --> D[SecurityLayer.validate]

    D --> E{Input Safe?}

    E -->|No| F[Record Blocked Request]
    F --> G[Return HTTP 400]

    E -->|Yes| H[Use Sanitized and Masked Input]

    H --> I[Cache Lookup]

    I --> J{Cache Hit?}

    J -->|Yes| K[Build Cached Response]
    J -->|No| L{Agent Available?}

    L -->|No| M[Return HTTP 503]

    L -->|Yes| N[Invoke Agent]

    N --> O{Agent Successful?}

    O -->|No| P[Record Internal Error]
    P --> Q[Return HTTP 500]

    O -->|Yes| R[Validate Generated Output]

    R --> S{Output Allowed?}

    S -->|No| T[Block or Mask Output]
    S -->|Yes| U[Prepare Validated Answer]

    T --> V{Fully Blocked?}
    V -->|Yes| W[Do Not Cache]
    V -->|No| X[Cache Cleaned Response]

    U --> X

    X --> Y[Record Metrics and Logs]
    W --> Y
    K --> Z[Return ChatResponse]
    Y --> Z
```

---

## 5. Technology Stack

| Technology | Purpose | Implementation |
|---|---|---|
| Python | Backend programming language | API, security, caching, and agent logic |
| FastAPI | Web framework | REST API and request handling |
| Uvicorn | ASGI server | Runs the backend application |
| Pydantic | Data validation | API request and response models |
| LangChain Core | LLM abstractions | Prompts, documents, callbacks, and model integration |
| LangGraph | Agent orchestration | Stateful RAG workflow |
| LangSmith | Observability | Optional agent execution tracing |
| Google Generative AI | Default LLM provider | Chat generation and embeddings |
| OpenAI integration | Alternative provider | Optional chat and embedding models |
| React | Frontend framework | User interface |
| Vite | Frontend build tool | Development server and production builds |
| Vitest | Frontend testing | JavaScript test runner |
| pytest | Backend testing | Python test suite |
| python-dotenv | Configuration | Loading environment variables |
| Render | Deployment platform | Infrastructure configuration |

---

## 6. Project Structure

The repository root exposes the following directories and files:

```text
GuardFlow/
│
├── backend/
│   ├── main.py
│   ├── models.py
│   ├── security.py
│   ├── cache.py
│   ├── agent.py
│   ├── demo_agent.py
│   ├── knowledge_base.py
│   ├── providers.py
│   ├── monitoring.py
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── .env.example
│   └── tests/
│
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── App.jsx
│       ├── api.js
│       ├── usePolling.js
│       └── components/
│
├── docs/
│
├── .gitignore
├── LICENSE
├── Makefile
├── README.md
└── render.yaml
```

**Note:** This is a verified overview of the principal paths inspected, not a guaranteed exhaustive recursive file listing. The repository's live directory listing and build configuration contain inconsistent frontend directory references, which should be reconciled before treating this as a complete deployment manifest.

### Backend

| File | Responsibility |
|---|---|
| `main.py` | API entry point and application factory |
| `models.py` | Pydantic data contracts |
| `security.py` | Security validation and PII handling |
| `cache.py` | TTL/LRU cache |
| `agent.py` | Production LangGraph agent |
| `demo_agent.py` | Offline demonstration agent |
| `knowledge_base.py` | Knowledge loading and vector indexing |
| `providers.py` | Provider configuration |
| `monitoring.py` | Logs, metrics, and tracing |
| `requirements.txt` | Runtime dependencies |
| `requirements-dev.txt` | Development dependencies |
| `.env.example` | Example environment configuration |
| `tests/` | Backend tests |

### Frontend

| File or directory | Responsibility |
|---|---|
| `index.html` | Browser entry document |
| `package.json` | NPM dependencies and scripts |
| `vite.config.js` | Vite configuration and development proxy |
| `src/App.jsx` | Main application and navigation |
| `src/api.js` | API client |
| `src/usePolling.js` | Periodic data polling |
| `src/components/` | UI components and feature pages |

---



### Step 1: Clone the Repository

```bash
git clone https://github.com/mudasir-007/GuardFlow.git

cd GuardFlow
```

### Step 2: Set Up the Backend

Create a Python virtual environment:

```bash
cd backend

python -m venv .venv
```

Activate it.

**Windows:**

```powershell
.venv\Scripts\activate
```

**Linux/macOS:**

```bash
source .venv/bin/activate
```

Install runtime dependencies:

```bash
python -m pip install --upgrade pip

pip install -r requirements.txt
```

Install development dependencies if you intend to run backend tests:

```bash
pip install -r requirements-dev.txt
```

### Step 3: Configure Environment Variables

Create a local environment file:

```bash
cp .env.example .env
```

For Windows:

```powershell
Copy-Item .env.example .env
```

Configure the desired LLM provider or enable demonstration mode.

### Step 4: Start the Backend in Demo Mode

To start the application without an external LLM API key:

```bash
DEMO_MODE=true uvicorn main:app --reload
```

The backend becomes available at:

```text
http://localhost:8000
```

Interactive API documentation:

```text
http://localhost:8000/docs
```



## 8. Environment Configuration

Environment variables are loaded by `python-dotenv` in the backend entry point before the application modules are imported.

The following table reflects the configuration variables identified in the backend source and deployment configuration.

| Variable | Description | Required | Example |
|---|---|---|---|
| `DEMO_MODE` | Enables offline demo agent | No | `true` |
| `LLM_PROVIDER` | Selects Google or OpenAI | No | `google` |
| `GOOGLE_API_KEY` | Google Generative AI credential | Production Google mode | `<YOUR_GOOGLE_API_KEY>` |
| `OPENAI_API_KEY` | OpenAI credential | Production OpenAI mode | `<YOUR_OPENAI_API_KEY>` |
| `GEMINI_MODEL` | Google chat model | No | `gemini-3.5-flash-lite` |
| `GEMINI_EMBEDDING_MODEL` | Google embedding model | No | `gemini-embedding-001` |
| `OPENAI_MODEL` | OpenAI chat model | No | Configured model name |
| `OPENAI_REASONING_EFFORT` | OpenAI reasoning effort | No | `none` |
| `API_KEY` | Optional API authentication key | No | `<YOUR_API_KEY>` |
| `CACHE_TTL_SECONDS` | Cache expiration time | No | `3600` |
| `CACHE_MAX_SIZE` | Maximum cache entries | No | `1000` |
| `MAX_INPUT_CHARS` | Maximum chat input length | No | `2000` |
| `LOG_LEVEL` | Logging verbosity | No | `INFO` |
| `ALLOWED_ORIGINS` | Comma-separated CORS origins | No | `https://example.com` |
| `KNOWLEDGE_DIR` | Additional Markdown/text documents | No | `./docs` |
| `PORT` | Backend listening port | No | `8000` |
| `LANGCHAIN_API_KEY` | LangSmith tracing credential | No | `<YOUR_LANGSMITH_KEY>` |
| `LANGCHAIN_PROJECT` | LangSmith project name | No | `production-llm-api` |
| `LANGSMITH_API_KEY` | Alternative LangSmith credential name | No | `<YOUR_LANGSMITH_KEY>` |
| `LANGSMITH_PROJECT` | Alternative tracing project name | No | `production-llm-api` |
| `LANGSMITH_TRACING` | Enables or disables tracing | No | `true` |
| `LANGCHAIN_TRACING_V2` | Legacy tracing configuration | No | `true` |

### Important Configuration Notes

- Google is the default provider when no provider is explicitly selected.
- If `LLM_PROVIDER` is omitted, provider selection is inferred from the configured API keys.
- The OpenAI integration requires installing `langchain-openai` separately.
- LangSmith tracing is automatically enabled when an appropriate API key exists and tracing is not explicitly disabled.
- CORS is not enabled unless `ALLOWED_ORIGINS` is configured.
- `API_KEY` is optional. If omitted, the API does not enforce API-key authentication.
- Never commit real credentials or `.env` files.

---

## 9. API Reference

Base URL:

```text
http://localhost:8000
```

Interactive documentation is generated by FastAPI:

```text
http://localhost:8000/docs
```

### Authentication

When `API_KEY` is configured, protected endpoints require:

```http
X-API-Key: YOUR_API_KEY
```

The following endpoints do not require this header:

- `GET /`
- `GET /health`

### 9.1 GET /

Returns basic service information.

**Request**

```http
GET /
```

**Successful response — HTTP 200**

```json
{
  "service": "Production LLM API",
  "version": "2.0.0",
  "docs": "/docs"
}
```

### 9.2 GET /health

Returns application health and runtime information.

**Request**

```http
GET /health
```

**Successful response — HTTP 200**

```json
{
  "status": "ok",
  "version": "2.0.0",
  "uptime_seconds": 125.4,
  "agent_ready": true,
  "cache_size": 5,
  "tracing_enabled": false,
  "mode": "demo",
  "auth_required": false,
  "max_input_chars": 2000,
  "cache_ttl_seconds": 3600
}
```

The values above illustrate the response schema; runtime values depend on the running instance.

Possible status values:

- `ok`: Agent is initialized.
- `degraded`: Agent is unavailable.

### 9.3 POST /chat

The primary endpoint for submitting user messages.

**Request**

```http
POST /chat
Content-Type: application/json
X-API-Key: YOUR_API_KEY
```

**Request body**

```json
{
  "message": "What is LangGraph?",
  "user_id": "user-001"
}
```

Field specifications:

| Field | Type | Required | Validation |
|---|---|---|---|
| `message` | String | Yes | 1 to `MAX_INPUT_CHARS`; cannot be blank |
| `user_id` | String or null | No | Maximum 64 characters |

**Successful response — HTTP 200**

```json
{
  "response": "LangGraph is a framework for building stateful applications with language models.",
  "cached": false,
  "sources": [
    "langgraph_docs.md"
  ],
  "security_notes": [],
  "pipeline": [
    {
      "name": "security",
      "status": "passed",
      "duration_ms": 1.2,
      "detail": "no injection or PII found"
    },
    {
      "name": "cache",
      "status": "miss",
      "duration_ms": 0.1,
      "detail": "not cached - calling the agent"
    }
  ],
  "retries": 0,
  "relevance_score": 0.9,
  "request_id": "a1b2c3d4e5f6",
  "latency_ms": 125.5
}
```

The response values are illustrative. Actual generated content, pipeline stages, and source names depend on the agent and knowledge base.

**Possible errors**

| HTTP Status | Error | Description |
|---|---|---|
| 400 | `request_blocked` | Input rejected by security inspection |
| 401 | Authentication error | Missing or invalid API key |
| 422 | Validation error | Invalid request body |
| 500 | `internal_error` | Agent execution failed |
| 503 | `agent_unavailable` | Agent was not initialized |

Example blocked request:

```json
{
  "error": "request_blocked",
  "detail": "Possible prompt-injection attempt detected",
  "request_id": "a1b2c3d4e5f6"
}
```

### 9.4 POST /security/check

Performs security inspection without invoking the chat agent.

The operation is intended for testing the security layer.

**Request**

```http
POST /security/check
Content-Type: application/json
```

**Request body**

```json
{
  "text": "My email is john@example.com",
  "kind": "input"
}
```

Supported `kind` values:

- `input`
- `output`

The text must contain between 1 and 20,000 characters.

**Successful response — HTTP 200**

```json
{
  "is_safe": true,
  "reason": null,
  "sanitized_text": "My email is [EMAIL REDACTED]",
  "pii_found": [
    "email"
  ],
  "notes": [
    "Input PII masked: ['email']"
  ]
}
```

The response illustrates the input inspection result. Actual output depends on the submitted text.

For output inspection:

```json
{
  "text": "Generated content to inspect",
  "kind": "output"
}
```

**Possible errors**

- HTTP 401 when authentication is enabled and the API key is missing or invalid.
- HTTP 422 when request validation fails.

### 9.5 GET /metrics

Returns aggregate application metrics.

**Request**

```http
GET /metrics
```

**Successful response — HTTP 200**

```json
{
  "total_requests": 100,
  "total_errors": 2,
  "blocked_requests": 3,
  "error_rate": 0.02,
  "avg_latency_ms": 125.5,
  "total_input_tokens": 5000,
  "total_output_tokens": 8500,
  "cache_hit_rate": 0.35,
  "cache_size": 12
}
```

Metrics are maintained in application memory.

### 9.6 GET /requests

Returns recent chat-request records.

**Request**

```http
GET /requests?limit=25
```

| Parameter | Type | Default | Constraints |
|---|---|---:|---|
| `limit` | Integer | 25 | 1–100 |

**Successful response — HTTP 200**

```json
[
  {
    "request_id": "a1b2c3d4e5f6",
    "timestamp": "2026-12-01T10:00:00+00:00",
    "status": "ok",
    "http_status": 200,
    "latency_ms": 125.5,
    "query_preview": "What is LangGraph?",
    "cached": false,
    "reason": null
  }
]
```

Request previews are based on the processed, PII-masked chat query.

### 9.7 GET /cache

Returns cache statistics.

**Request**

```http
GET /cache
```

**Successful response — HTTP 200**

```json
{
  "size": 12,
  "hits": 40,
  "misses": 60,
  "hit_rate": 0.4,
  "ttl_seconds": 3600,
  "max_size": 1000
}
```

### 9.8 DELETE /cache

Clears all cached responses.

**Request**

```http
DELETE /cache
```

**Successful response — HTTP 200**

```json
{
  "cleared": 12
}
```

The `cleared` value indicates the number of entries removed.

### 9.9 GET /knowledge

Returns indexed knowledge sources and their chunk counts.

**Request**

```http
GET /knowledge
```

**Successful response — HTTP 200**

```json
{
  "total_chunks": 15,
  "sources": [
    {
      "source": "langgraph_docs.md",
      "chunks": 3
    },
    {
      "source": "rag_basics.md",
      "chunks": 2
    }
  ]
}
```

An unavailable agent results in HTTP 503.

### 9.10 POST /knowledge/documents

Adds a text document to the knowledge base.

**Request**

```http
POST /knowledge/documents
Content-Type: application/json
```

**Request body**

```json
{
  "source": "project_notes.md",
  "text": "This document contains at least twenty characters of knowledge-base content."
}
```

Field specifications:

| Field | Type | Required | Validation |
|---|---|---|---|
| `source` | String | Yes | 1–100 characters; letters, digits, spaces, underscores, periods, and hyphens |
| `text` | String | Yes | 20–20,000 characters |

**Successful response — HTTP 201**

```json
{
  "source": "project_notes.md",
  "chunks_added": 1,
  "pii_masked": []
}
```

The backend performs suspicious-content inspection, sanitization, PII masking, document chunking, and indexing.

The response also reports detected PII categories when applicable.

**Possible errors**

| HTTP Status | Description |
|---|---|
| 400 | Document rejected by suspicious-content inspection |
| 401 | Authentication failure when enabled |
| 422 | Request validation failure |
| 503 | Agent unavailable |

---

## 10. Usage Examples

### cURL: Health Check

```bash
curl http://localhost:8000/health
```

### cURL: Chat Request

```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_API_KEY" \
  -d '{
    "message": "Explain retrieval augmented generation",
    "user_id": "developer-001"
  }'
```

If API authentication is not configured, the `X-API-Key` header is unnecessary.

### cURL: Security Inspection

```bash
curl -X POST http://localhost:8000/security/check \
  -H "Content-Type: application/json" \
  -d '{
    "text": "Contact me at john@example.com",
    "kind": "input"
  }'
```

### cURL: Add a Knowledge Document

```bash
curl -X POST http://localhost:8000/knowledge/documents \
  -H "Content-Type: application/json" \
  -H "X-API-Key: YOUR_API_KEY" \
  -d '{
    "source": "technical_notes.md",
    "text": "This document describes our application architecture and development workflow."
  }'
```

### Python: Send a Chat Request

```python
import requests

BASE_URL = "http://localhost:8000"

headers = {
    "Content-Type": "application/json",
}

# Add this header when API_KEY is configured.
headers["X-API-Key"] = "YOUR_API_KEY"

payload = {
    "message": "What is LangGraph?",
    "user_id": "python-client"
}

response = requests.post(
    f"{BASE_URL}/chat",
    headers=headers,
    json=payload,
    timeout=60
)

response.raise_for_status()

result = response.json()

print("Answer:", result["response"])
print("Cached:", result["cached"])
print("Sources:", result["sources"])
print("Latency:", result["latency_ms"], "ms")
```

---

## 11. Internal Design and Implementation

### 11.1 Request Processing

The FastAPI application is constructed using the `create_app()` factory in `main.py`.

The factory supports dependency injection for:

- Agent instances.
- Response cache instances.
- API authentication keys.
- Demo-mode configuration.

This makes it possible to supply fake dependencies during tests.

The application also initializes shared state for security, metrics, cache storage, and recent request information.

### 11.2 Agent Architecture

The production agent is implemented using LangGraph's `StateGraph`.

Its state includes:

- Original query.
- Rewritten query.
- Retrieved documents.
- Generated answer.
- Relevance score.
- Retry count.
- Maximum retries.

The workflow follows this structure:

```mermaid
flowchart TD
    A[Retrieve] --> B[Grade]
    B --> C{Relevant?}
    C -->|Yes| D[Generate]
    C -->|No, retries left| E[Rewrite]
    E --> A
    C -->|No, no retries and documents exist| D
    C -->|No documents| F[Fallback]
    D --> G[End]
    F --> G
```

The relevance grader evaluates retrieved documents using the configured LLM.

Documents with scores below the relevance threshold are discarded.

If retrieval quality is insufficient, the query is rewritten and retrieval is repeated.

### 11.3 Knowledge Base

The knowledge base uses LangChain's `InMemoryVectorStore`.

Its responsibilities include:

- Loading built-in sample documents.
- Loading additional `.md` and `.txt` files.
- Splitting documents into chunks.
- Generating embeddings.
- Storing documents in the in-memory vector store.

The default chunking mechanism groups paragraphs up to approximately 800 characters.

Additional documents can be loaded using `KNOWLEDGE_DIR`.

### 11.4 Provider Abstraction

Provider selection is centralized in `providers.py`.

Supported configurations:

| Provider | Chat Model | Embedding Model |
|---|---|---|
| Google | `GEMINI_MODEL` | `GEMINI_EMBEDDING_MODEL` |
| OpenAI | `OPENAI_MODEL` | `text-embedding-3-small` |

Google is the default provider.

Both provider implementations configure deterministic temperature, a 30-second timeout, and two retries.

### 11.5 Caching Strategy

Cache keys are generated by:

1. Converting queries to lowercase.
2. Collapsing repeated whitespace.
3. Encoding the normalized query.
4. Calculating its SHA-256 hash.

The cache uses an `OrderedDict` and a threading lock to coordinate operations.

Expired entries are removed during cache operations, and the least-recently-used entry is evicted when the maximum capacity is exceeded.

### 11.6 Error Handling

The API uses a common `ErrorResponse` model:

```json
{
  "error": "internal_error",
  "detail": "Something went wrong.",
  "request_id": "a1b2c3d4e5f6"
}
```

The application avoids returning internal exception details to clients when agent invocation fails.

Request identifiers are used to associate application events with individual requests.

### 11.7 Observability

The monitoring implementation provides three main mechanisms.

**Structured Logging**

JSON-formatted logs are written to standard output.

**Metrics Collection**

Metrics include:

- Total requests.
- Total errors.
- Blocked requests.
- Average latency.
- Input tokens.
- Output tokens.
- Cache hit rate.

**LangSmith Tracing**

Tracing is enabled through environment configuration.

The production agent's `invoke()` method is decorated with `@traceable`, allowing agent execution to be inspected through LangSmith.

### 11.8 Concurrency

The `/chat` endpoint uses a synchronous function definition.

FastAPI executes synchronous route handlers in a worker thread pool, avoiding direct blocking of the asynchronous event loop during synchronous agent execution.

The cache and metrics collector use threading locks for shared in-process state.

---

## 12. Security Considerations

GuardFlow provides several application-level security controls, but these controls should not be interpreted as comprehensive protection against every LLM attack.

### Implemented Protections

| Protection | Implementation |
|---|---|
| Input length validation | Pydantic and `SecurityLayer` |
| Prompt-injection pattern detection | Regular expressions |
| Unicode normalization | NFKC normalization |
| Invisible-character removal | Input sanitizer |
| PII masking | Regular-expression detector |
| Output PII validation | `OutputValidator` |
| Secret-pattern detection | Output validation |
| Optional API authentication | `X-API-Key` |
| CORS configuration | FastAPI CORSMiddleware |
| Error-detail protection | Generic internal-error responses |

### Security Limitations

1. Prompt-injection detection is pattern-based and cannot reliably recognize every semantic attack.
2. PII recognition depends on predefined regular expressions.
3. International phone numbers and other regional identifiers may not be recognized.
4. Secret detection covers selected patterns rather than every credential format.
5. Output filtering is not a substitute for comprehensive content-safety evaluation.
6. API-key authentication does not provide user-specific authorization or role-based access control.
7. The application does not establish a complete audit trail with durable storage.
8. In-memory operational information is lost when the process restarts.

### Production Recommendations

- Use strong, randomly generated API keys.
- Store credentials in a dedicated secrets manager.
- Restrict CORS origins.
- Deploy behind HTTPS.
- Add rate limiting.
- Implement persistent audit logging.
- Consider more advanced semantic prompt-injection detection.
- Add comprehensive authorization for administrative endpoints.
- Validate and monitor uploaded knowledge documents.
- Regularly evaluate false positives and false negatives.

GuardFlow should be treated as one layer in a broader application-security architecture.

---

## 13. Testing and Development

### Backend Tests

The backend development requirements include pytest and HTTPX.

Install development dependencies:

```bash
cd backend

pip install -r requirements-dev.txt
```

Run the backend test suite:

```bash
python -m pytest -q
```

Run tests with verbose output:

```bash
python -m pytest -v
```

The API tests cover areas including:

- Health endpoint behavior.
- Chat request handling.
- Cache hits.
- Prompt-injection blocking.
- PII masking.
- Output validation.
- Agent error handling.
- Request validation.
- Metrics aggregation.

### Frontend Tests

Install frontend dependencies:

```bash
cd frontend

npm install
```

Run frontend tests:

```bash
npm test
```

### Frontend Development

```bash
npm run dev
```

### Frontend Production Build

```bash
npm run build
```

### API Documentation

While the backend is running, access:

- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`
- OpenAPI schema: `http://localhost:8000/openapi.json`

These documentation endpoints are generated by FastAPI.

---

## 14. Limitations and Future Improvements

### Current Limitations

The following limitations are apparent from the inspected implementation:

**1. In-Memory Storage**

The response cache and vector store are process-local.

Restarting the application removes their stored state.

**2. Pattern-Based Security**

Prompt-injection detection and PII recognition depend on predefined regular expressions.

They cannot guarantee detection of every attack or sensitive identifier.

**3. Limited Authentication**

The API supports a shared optional API key rather than a complete identity and authorization system.

**4. Limited Observability Persistence**

Metrics and recent request records are maintained in application memory.

They are not backed by durable storage.

**5. Limited Token Estimation**

When actual token usage is unavailable, the monitoring implementation estimates token counts using whitespace-separated words.

This is not equivalent to model-specific tokenization.

**6. Frontend Deployment Configuration**

The root repository listing exposes `frontend/`, while the Makefile and Render configuration reference `frontend-react/` and `frontend-streamlit/`.

These references need reconciliation before relying on the documented deployment workflow.

**7. Provider Dependency Configuration**

The OpenAI integration is optional and requires an additional dependency that is not included in the default runtime requirements.

### Potential Improvements

The following are proposed improvements, not claims about existing functionality.

- Replace in-memory caching with Redis for distributed deployments.
- Introduce persistent vector storage.
- Add stronger semantic prompt-injection detection.
- Expand PII recognition using configurable recognizers.
- Introduce user authentication and role-based authorization.
- Add rate limiting and request quotas.
- Improve audit logging with durable storage.
- Introduce model-specific token counting.
- Add streaming responses.
- Add comprehensive integration tests for all API endpoints.
- Improve knowledge-document lifecycle management.
- Add deployment validation to CI/CD.
- Reconcile the frontend directory references.
- Add performance and security regression benchmarks.

---

