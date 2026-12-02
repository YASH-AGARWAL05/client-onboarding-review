# Intake

A full-stack client onboarding and document review demo for a fictional consultancy. Clients submit records and replace documents; reviewers inspect evidence, request corrections, and approve applications when the current documents pass validation.

![Reviewer queue filtered to applications in review](docs/screenshots/review-queue-desktop.png)

## What it demonstrates

- **Controlled workflow:** client and reviewer roles, server-side permissions, versioned records, approval blockers, comments, notifications, and activity history.
- **Document evidence:** private PDF/text files, immutable replacements, background parsing, extracted fields, discrepancy flags, and recorded reviewer corrections.
- **Search and AI boundaries:** policy and document search works without credentials. Optional model answers use scoped sources and citation checks; an assistant cannot approve an application.
- **Approved tool actions:** an internal MCP server performs scoped reads. Writes require a reviewer to inspect and confirm a stored proposal, followed by server-side revalidation.

The interface and seeded data are fictional. The source dataset contains 20 applications, 45 documents, and 35 labelled retrieval cases. Browser tests create extra fictional records when run.

## Setup and startup

Install Docker Desktop with Compose. From a fresh checkout, run these commands in order from the repository root. The `.env` file is local configuration; copy the example only when creating it for the first time.

```sh
cp .env.example .env
docker compose up --build -d
docker compose exec api alembic upgrade head
docker compose exec -e DEMO_MODE=1 api python -m app.seed
docker compose exec -e DEMO_MODE=1 api python -m app.seed_documents
docker compose exec -e DEMO_MODE=1 api python -m app.seed_policies
docker compose exec -e DEMO_MODE=1 api python -m app.seed_workflow
docker compose exec -e DEMO_MODE=1 api python -m app.seed_discussion
docker compose exec api python -m app.reindex
docker compose ps
curl http://localhost:8000/health
```

Compose starts six services: the web app, API, internal MCP server, PostgreSQL, Redis, and document worker. The migration creates the schema. The explicit seed commands add fictional users, records, documents, policies, workflow states, and comments. The document worker may take a short time; `app.seed_workflow` waits for it and reports any files still processing after two minutes. The intentionally unreadable sample PDF remains failed so its error state can be reviewed. The seeds are repeatable and do not reset records already changed in the app.

Open [Intake](http://localhost:5173) and the [API documentation](http://localhost:8000/docs). A healthy API returns `{"status":"ok","database":"connected"}` at [http://localhost:8000/health](http://localhost:8000/health). The API, web, database, and Redis host ports bind to localhost; MCP has no host port.

On later starts, run `docker compose up -d` from the repository root; migrations and seeds do not need to run again. Use `docker compose logs -f api worker` to inspect processing, and `docker compose down` to stop the services while keeping the database and private files. Do not expose the demo credentials or default local secrets on a public server.

| Demo role | Email | Password |
| --- | --- | --- |
| Reviewer | `reviewer@intake.example.test` | `DemoPass!2026` |
| Client | `morgan@brightline.example.test` | `DemoPass!2026` |

The other fictional accounts are listed in the [implementation reference](docs/implementation-reference.md#demo-accounts). Demo credentials are for localhost only.

### Run the app processes locally

For code changes without rebuilding the API and web containers, run only PostgreSQL and Redis in Compose:

```sh
docker compose stop api mcp worker web
docker compose up -d db redis
```

This mode needs Python 3.10+ and Node 22+. In the first terminal, install the backend and apply migrations:

```sh
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
.venv/bin/alembic upgrade head
COOKIE_SECURE=false MCP_URL=http://localhost:8001/mcp MCP_SHARED_SECRET=intake_local_mcp_secret_change_before_deployment_2026 .venv/bin/uvicorn app.main:app --reload
```

In a second terminal, from `backend/`, start MCP:

```sh
MCP_SHARED_SECRET=intake_local_mcp_secret_change_before_deployment_2026 .venv/bin/uvicorn app.mcp_server:app --port 8001
```

In a third terminal, from `backend/`, start the document worker:

```sh
.venv/bin/rq worker documents --url redis://localhost:6379/0 --path .
```

In a fourth terminal, start the frontend:

```sh
cd frontend
npm ci
npm run dev
```

From another `backend/` terminal, seed a fresh local database after the API, MCP, and worker are running:

```sh
DEMO_MODE=1 .venv/bin/python -m app.seed
DEMO_MODE=1 .venv/bin/python -m app.seed_documents
DEMO_MODE=1 .venv/bin/python -m app.seed_policies
DEMO_MODE=1 .venv/bin/python -m app.seed_workflow
DEMO_MODE=1 .venv/bin/python -m app.seed_discussion
.venv/bin/python -m app.reindex
```

The local backend defaults to PostgreSQL at `localhost:5432`, Redis at `localhost:6379`, and a private storage directory beside `backend/`. Set `DATABASE_URL`, `REDIS_URL`, or `STORAGE_ROOT` if those defaults differ. API and MCP must use the same `MCP_SHARED_SECRET`. See the [full environment-variable reference](docs/implementation-reference.md#environment-variables).

### Configuration

The Docker setup reads `.env` through Compose. The example values are only for a local demo.

| Variable | Use | Local default |
| --- | --- | --- |
| `DATABASE_URL` | PostgreSQL connection inside Compose | `postgresql+psycopg://intake:local_demo_only@db:5432/intake` |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Database creation | `intake`, `intake`, `local_demo_only` |
| `VITE_API_URL` | Browser-to-API address | `http://localhost:8000` |
| `COOKIE_SECURE` | Require HTTPS session cookies | `false` for localhost HTTP |
| `REDIS_URL` | Document job queue | `redis://redis:6379/0` in Compose |
| `STORAGE_ROOT` | Private uploaded files | `/data` in Compose |
| `MCP_SHARED_SECRET` | Signed API-to-MCP delegation | Demo-only example; replace outside localhost |
| `OPENAI_API_KEY` | Optional embeddings and answer generation | Empty; keyword search still works |
| `DEMO_MODE` | Gate for explicit seed commands | Set to `1` only when seeding |

The API accepts browser requests from `localhost:5173` and `127.0.0.1:5173` in this local build. The [implementation reference](docs/implementation-reference.md#environment-variables) lists model, passage-sizing, and MCP URL settings.

## Try the correction flow

1. Sign in as the reviewer and open a submitted application with an evidence conflict.
2. Inspect the current document versions and the discrepancy flags. Draft and confirm a request for changes.
3. Sign in as that application's client, replace the incorrect document, and resubmit.
4. Return as the reviewer, inspect the new version, then approve when the blockers are clear.

The [reviewer evidence screenshot](docs/screenshots/review-evidence-desktop.png) and [client mobile screenshot](docs/screenshots/client-mobile.png) show real local app views after their data loaded.

## Architecture

```mermaid
flowchart TB
  Browser --> Web[React and TypeScript]
  Web --> API[FastAPI]
  API --> Domain[Shared workflow and validation rules]
  API --> MCP[Internal MCP server]
  MCP --> Domain
  Domain --> DB[(PostgreSQL and pgvector)]
  Domain --> Redis[(Redis)]
  Redis --> Worker[RQ document worker]
  Worker --> Storage[(Private files)]
  Worker --> DB
  API -. optional generation .-> Provider[Model provider]
```

The browser sends session-cookie and CSRF-protected requests to FastAPI. FastAPI owns authentication and invokes shared workflow, document, and retrieval services. PostgreSQL stores application records, policy passages, audit history, full-text search data, and optional pgvector embeddings. Redis queues document jobs; the worker reads private files, extracts evidence, records discrepancies, and indexes completed documents. The internal MCP server calls the same domain services as the API. Optional model generation can read scoped evidence but cannot approve an application.

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Submitted: client submits with required documents
  Submitted --> InReview: reviewer begins review
  InReview --> ChangesRequested: reviewer records a reason
  ChangesRequested --> Submitted: client replaces evidence and resubmits
  InReview --> Approved: current evidence has no blockers
```

Submission requires company details and an invoice. Approval additionally requires successfully processed current versions, required extracted fields, and no open active discrepancy. Replacements preserve prior versions; reviewer corrections and finding resolutions do not rewrite the source file. The [domain rules](docs/domain.md) describe the exact checks.

```mermaid
sequenceDiagram
  actor Reviewer
  participant Web as Browser
  participant API as FastAPI and MCP client
  participant MCP as MCP server
  participant Domain as Shared services
  participant DB as PostgreSQL
  Reviewer->>Web: Ask a review question
  Web->>API: Submit question
  API->>MCP: Signed, scoped read calls
  MCP->>Domain: Read application, validation, and sources
  Domain->>DB: Fetch current permitted evidence
  DB-->>Domain: Application and passages
  Domain-->>MCP: Scoped results
  MCP-->>API: Read results
  API-->>Web: Cited response or unavailable state
  Reviewer->>Web: Draft a correction request
  Web->>API: Save proposal and exact arguments
  API->>DB: Store pending proposal
  Reviewer->>Web: Confirm proposed action
  Web->>API: Confirm proposal
  API->>Domain: Recheck actor, version, and expiry
  API->>MCP: Signed approved write call
  MCP->>Domain: Recheck approval and execute transition
  Domain->>DB: Save decision, notification, and audit event
  API-->>Web: Recorded result
```

The main relationships are: a `Workspace` has `User` accounts; a client owns an `Application`; an application has immutable `DocumentVersion` records, extracted fields, validation flags, reviewer corrections, decisions, comments, notifications, and audit events. Versioned `PolicyDocument` records and application documents contribute `EvidenceChunk` passages; `ChunkEmbedding` is populated only when a provider is configured. `ProposedAction` records tie an approved MCP write to one actor, application version, expiry, and exact arguments. See the [MCP contract](docs/mcp.md) for the tool permissions.

FastAPI and SQLAlchemy keep permissions and transitions on the server. PostgreSQL provides relational data, keyword search, and optional vector search in one store. Redis/RQ keeps parsing outside user requests. React, TypeScript, and TanStack Query show loading and mutation states in the browser. The deterministic extractor is deliberately narrow for the labelled fictional documents; it is not a general document-understanding system.

## Verification

The last full local run passed **22 backend tests**, **2 critical browser tests**, linting, type checks, migration checks, and a frontend production build. An isolated clean setup completed the documented seed and processing steps. Results are recorded in the [phase log](PHASES.md).

| Clean-seed evaluation | Result | What it measures |
| --- | --- | --- |
| [Retrieval](backend/data/retrieval_eval_results.json) | 33/33 relevant sources at top 5; 2/2 missing-evidence cases empty | Keyword source lookup on fictional labels |
| [Document validation](backend/data/validation_eval_results.json) | 20/20 outcomes and finding-code sets | Deterministic checks on fictional documents |
| [Citation probes](backend/data/citation_eval_results.json) | 2/2 invalid IDs or quotes rejected; 1/1 missing-evidence abstention | Controlled responses, no model calls |

**Citation limit:** two of three released probe claims were labelled supported by their passages. One unsupported inference passed despite a valid source ID and exact quote. Reviewers must inspect source meaning themselves. No real model answer or semantic retrieval was evaluated without a provider key.

Run the main checks from the repository root:

```sh
docker compose exec -T api pytest -q
docker compose exec -T api ruff check .
docker compose exec -T api alembic check
docker compose exec -T web npm run format:check
docker compose exec -T web npm run typecheck
docker compose exec -T web npm run build
```

For browser tests, run `cd frontend && npm ci && npx playwright install chromium`, then `npm run test:e2e` while the app is running. The suite creates an additional fictional application and saves real screenshots under `docs/screenshots/`. The [implementation reference](docs/implementation-reference.md#local-development-without-compose-builds) has the exact evaluation commands and local test options.

## Limits

This is a local portfolio demo. Scanned PDFs need OCR, extraction targets labelled sample files, and login throttling and account management are not implemented. A model provider key is optional and was not used in the saved evaluations. See [known limitations and next steps](docs/implementation-reference.md#current-limitations).

If sign-in fails on a fresh database, rerun the explicit seed commands and check `/health`. If documents stay queued, run `docker compose ps` and `docker compose logs worker`; the worker needs Redis and the shared private storage directory. The local browser origin expects port 5173, so alternate host ports need a matching API origin change. Additional troubleshooting is in the [implementation reference](docs/implementation-reference.md#troubleshooting).
