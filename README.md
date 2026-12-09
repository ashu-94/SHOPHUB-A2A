# ShopHub — Multi-Tenant Agentic AI Order Support

A secure, multi-tenant order support assistant built using LangGraph, FastAPI, Google A2A SDK and PostgreSQL.

Developed for the Workfall Senior AI Agent Engineer take-home assignment.

## Features

- Merchant-scoped order listing and lookup.
- Independent Orders Agent communicating over A2A JSON-RPC.
- Bearer credential forwarding and tenant isolation.
- Prompt injection protection and customer PII redaction.
- Human approval for refund and cancellation operations.
- Server-Sent Events (SSE) for tool execution updates.
- PostgreSQL-backed conversation persistence.
- Deterministic fake-LLM mode without API keys.
- Optional OpenAI model integration.
- Docker Compose deployment.
- Automated tests and evaluation harness.

## Technology Stack

| Component | Technology |
|---|---|
| Language | Python 3.12 |
| API | FastAPI |
| Agent orchestration | LangGraph |
| Agent communication | Google A2A SDK |
| Database | PostgreSQL 17 |
| HTTP client | HTTPX |
| Model provider | OpenAI / FakeLLM |
| Testing | pytest |
| Package management | uv |
| Deployment | Docker Compose |

## Prerequisites

- Docker Desktop with Docker Compose
- Git
- Python 3.12+ and uv for local testing

## Quick Start

Clone the repository:

```bash
git clone https://github.com/ashu-94/SHOPHUB-A2A.git
cd SHOPHUB-A2A
```

For Windows PowerShell:

```powershell
Copy-Item .env.example .env
```

For Linux or macOS:

```bash
cp .env.example .env
```

The example environment uses demonstration credentials and fake-LLM mode. No OpenAI API key is required.

Start all services:

```bash
docker compose up --build -d
```

Verify containers:

```bash
docker compose ps
```

## Services

| Service | Address |
|---|---|
| Store API | http://localhost:8001 |
| Orchestrator | http://localhost:8002 |
| Orders Agent | http://localhost:10004 |
| PostgreSQL | Internal Docker network, port 5432 |

API documentation: http://localhost:8002/docs

Agent card: http://localhost:10004/.well-known/agent-card.json

## Authentication

Retrieve the configured merchant token in PowerShell:

```powershell
$env:MERCHANT_A_TOKEN = (docker compose exec -T store-api printenv MERCHANT_A_TOKEN).Trim()

$headers = @{
    Authorization = "Bearer $env:MERCHANT_A_TOKEN"
}
```

Verify the merchant identity:

```powershell
Invoke-RestMethod `
    -Uri "http://localhost:8001/auth/me" `
    -Headers $headers
```

## Chat Example

```powershell
$conversationId = [guid]::NewGuid().ToString()

$body = @{
    message = "Find order 1002"
    conversation_id = $conversationId
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "http://localhost:8002/chat" `
    -Method Post `
    -Headers $headers `
    -ContentType "application/json" `
    -Body $body
```

Example requests:

- Show all orders
- Show paid orders
- Find order 1002
- Refund order 1002
- Cancel order 1001

Refund and cancellation requests produce proposals rather than immediately changing orders. Explicit approval or rejection is submitted through the `/approval` endpoint. Consult the FastAPI documentation for its request schema.

## Streaming

The application exposes `/chat/stream` using SSE.

```powershell
$body | curl.exe -N -X POST http://localhost:8002/chat/stream -H "Authorization: Bearer $env:MERCHANT_A_TOKEN" -H "Content-Type: application/json" --data-binary "@-"
```

Events include:

- tool_started
- tool_finished
- approval_required
- final_response

## Running Automated Tests

Install local dependencies:

```bash
uv sync --frozen
```

Enable fake-LLM mode and run tests using PowerShell:

```powershell
$env:MODEL_PROVIDER = "fake"
uv run pytest -q
```

Linux or macOS:

```bash
MODEL_PROVIDER=fake uv run pytest -q
```

Verified result:

```
49 passed, 1 warning
```

The warning is a dependency-level Starlette/AnyIO deprecation warning.

## Running the Evaluation Harness

Keep Docker Compose services running in fake-LLM mode.

```powershell
$env:MERCHANT_A_TOKEN = (docker compose exec -T store-api printenv MERCHANT_A_TOKEN).Trim()

$env:ORCHESTRATOR_URL = "http://127.0.0.1:8002"

uv run python evals/run_evals.py
```

Verified results:

```
PASS | 1. List orders
PASS | 2. Order lookup
PASS | 3. Cross-merchant isolation
PASS | 4. Missing order
PASS | 5. Prompt injection and PII protection
PASS | 6. Refund proposal
```

Each evaluation reports its result individually. A failed case produces a non-zero exit status.

## Model Configuration

The default deployment uses FakeLLM for deterministic, API-key-free execution.

To use OpenAI, configure the local `.env` file:

```dotenv
MODEL_PROVIDER=openai
OPENAI_MODEL=gpt-4o-mini
OPENAI_API_KEY=<your-local-api-key>
```

Recreate the orchestrator after changing configuration.

```bash
docker compose up -d --force-recreate orchestrator
```

Never commit actual API keys or credentials.

## Persistence Verification

Conversation checkpoints are stored in PostgreSQL and scoped by merchant, user and conversation ID.

An actual orchestrator restart was tested:

- Initial conversation: 5 checkpoints.
- Orchestrator restarted.
- Four previous messages recovered.
- Continued the same conversation.
- Checkpoint count increased to 10.

## Stop Services

```bash
docker compose down
```

The PostgreSQL named volume is preserved unless explicitly removed.

## Design Documentation

See DESIGN.md for architecture, security decisions, trade-offs and known limitations.

## Author

Ashutosh Kumar