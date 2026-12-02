# Implementation reference

Detailed configuration, architecture, and operational notes for the Intake demo.

## Demo accounts

All accounts use the fictional local password `DemoPass!2026` after explicit seeding.

| Role | Email |
| --- | --- |
| Client | `alex@northstar.example.test` |
| Client | `morgan@brightline.example.test` |
| Client | `priya@cedar.example.test` |
| Client | `leo@harbour.example.test` |
| Client | `nina@stonebridge.example.test` |
| Reviewer | `reviewer@intake.example.test` |

## Local development without Compose builds

Compose remains the easiest way to run PostgreSQL. With the database running, use Python 3.10+ and Node 22+:

```sh
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/alembic upgrade head
DEMO_MODE=1 DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/python -m app.seed
DEMO_MODE=1 DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/python -m app.seed_documents
DEMO_MODE=1 DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/python -m app.seed_policies
DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/python -m app.reindex
COOKIE_SECURE=false MCP_URL=http://localhost:8001/mcp MCP_SHARED_SECRET=intake_local_mcp_secret_change_before_deployment_2026 DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/uvicorn app.main:app --reload
```

In another terminal:

```sh
cd backend
MCP_SHARED_SECRET=intake_local_mcp_secret_change_before_deployment_2026 DATABASE_URL=postgresql+psycopg://intake:local_demo_only@localhost:5432/intake .venv/bin/uvicorn app.mcp_server:app --port 8001
```

In another terminal:

```sh
cd backend
.venv/bin/rq worker documents --url redis://localhost:6379/0 --path .
```

Once the worker has processed the demo files, run the workflow and discussion seeds from `backend/` with the same local `DATABASE_URL` and `DEMO_MODE=1` environment values shown above.

In another terminal:

```sh
cd frontend
npm ci
npm run dev
```

Run checks:

```sh
cd backend && .venv/bin/pytest -q && .venv/bin/ruff check .
cd frontend && npm run format:check && npm run typecheck && npm run build
```

From the project root, the equivalent container checks are `docker compose exec -T api pytest -q`, `docker compose exec -T api ruff check .`, `docker compose exec -T api alembic check`, `docker compose exec -T web npm run typecheck` and `docker compose exec -T web npm run build`.

For the critical browser suite, install the host-side test dependency and browser once with `cd frontend && npm ci && npx playwright install chromium`, then run `npm run test:e2e` while the local services are running. The suite checks client-to-reviewer correction and approval, record/file/retrieval/activity authorization, desktop and mobile screens, and saves real screenshots under `docs/screenshots/`. It creates a new fictional application in the local demo on each full run; use a disposable database if you want a pristine seed afterward. `INTAKE_WEB_URL`, `INTAKE_API_URL` and `PLAYWRIGHT_CHROMIUM_EXECUTABLE` can override the browser targets or installed browser path.

To reproduce the labelled checks after seeding and processing, run `docker compose exec -T api python -m app.evaluate_retrieval --output data/retrieval_eval_results.json`, `docker compose exec -T api python -m app.evaluate_validation --output data/validation_eval_results.json` and `docker compose exec -T api python -m app.evaluate_citations --output data/citation_eval_results.json`. The saved result files were captured from an isolated clean seed; rerunning against a demo modified by manual review can legitimately change the results.

## Environment variables

| Variable | Purpose | Local default |
| --- | --- | --- |
| `POSTGRES_DB` | Database name | `intake` |
| `POSTGRES_USER` | Database role | `intake` |
| `POSTGRES_PASSWORD` | Local database password | `local_demo_only` |
| `DATABASE_URL` | API/Alembic SQLAlchemy URL from inside Compose | `postgresql+psycopg://intake:local_demo_only@db:5432/intake` |
| `VITE_API_URL` | Browser API origin | `http://localhost:8000` |
| `COOKIE_SECURE` | Require HTTPS for the session cookie | `false` for localhost HTTP; set `true` with HTTPS |
| `DEMO_MODE` | Explicit gate for the seed command | Unset; pass `1` only when seeding |
| `REDIS_URL` | Worker queue | `redis://redis:6379/0` inside Compose |
| `STORAGE_ROOT` | Private document directory shared by API and worker | `/data` inside Compose |
| `OPENAI_API_KEY` | Optional generation and embedding credential, server-side only | Empty; no model calls |
| `MCP_SHARED_SECRET` | Signed short-lived delegation between API and internal MCP server | Demo-only local value; replace before deployment |
| `MCP_URL` | Internal API-to-MCP address | `http://mcp:8001/mcp` inside Compose |
| `OPENAI_GENERATION_MODEL` | Optional Responses API model | `gpt-5.4-mini` |
| `OPENAI_EMBEDDING_MODEL` | Optional embedding model supporting 1536 dimensions | `text-embedding-3-small` |
| `CHUNK_CHARS` / `CHUNK_OVERLAP` | Search passage sizing | `900` / `100` |

Only `localhost:5173` and `127.0.0.1:5173` are allowed browser origins in this local build. Session tokens stay in HttpOnly cookies; the browser keeps the CSRF token in memory and reloads it from `/auth/me`.

## Evidence search and answers

Reviewers can search from an application detail page. `GET /evidence/search` accepts `q`, `scope` (`policy`, `documents`, or `all`), an optional scoped `application_id`, `policy_slug`, `document_type`, `include_history`, and `limit`. Policy passages and current completed document passages have stable source IDs, version metadata, and excerpts. Direct source reads recheck access. Historical document passages are available only when explicitly requested; they do not satisfy default search or approval checks.

PostgreSQL full-text search is always available. When a provider key is configured, the worker indexes real 1536-dimensional embeddings and retrieval fuses keyword and vector ranks with reciprocal rank fusion (`k=60`). The embedding provider and model are recorded with each vector. Existing chunks can be indexed after configuration with `docker compose exec api python -m app.reindex` and `docker compose exec -e DEMO_MODE=1 api python -m app.seed_policies`. A failed optional embedding call falls back to keyword indexing.

`POST /applications/{id}/answers` is read-only and checks application scope, then calls four bounded MCP read tools. Without a key it returns passages and an unavailable status, not a canned answer. With a key it asks the configured OpenAI model for separate policy, fact and judgment claims. Each claim must cite a returned source and quote text present in that source. An invalid response is withheld. Uploaded document instructions are treated as untrusted source text. The model has no path to approve an application.

## MCP and proposed actions

The internal MCP server exposes `search_policy`, `get_application`, `list_documents`, `search_application_documents`, `get_validation_results`, `create_review_task`, and `request_changes`. MCP discovery and calls require a signed delegation tied to an active session and one application. The server rechecks workspace and role against the database. See [the MCP contract](mcp.md) for call and approval details.

On an application detail page, a reviewer can draft a request for changes or a review task. If an OpenAI key is configured, **Suggest from evidence** can generate a draft correction request from MCP reads. The proposed wording is stored without executing it. The reviewer can confirm or reject it; confirmation checks expiry and application version, then invokes the matching MCP write tool. The MCP server checks the stored approval and exact arguments again. The task or change request and result appear in history. The normal **Approve application** control remains a separate explicit reviewer action.

The source dataset contains 35 labelled retrieval cases in `backend/data/retrieval_cases.json`. On an isolated clean seed with no provider key, the saved [retrieval evaluation](../backend/data/retrieval_eval_results.json) found the labelled source in 33/33 relevant cases at `k=5`; both labelled missing-evidence searches returned no source. The saved [validation evaluation](../backend/data/validation_eval_results.json) matched 20/20 labelled application outcomes and active finding codes. These are deterministic checks of fictional examples, not estimates of performance on real documents.

The saved [citation probes](../backend/data/citation_eval_results.json) use controlled generated text and no model calls. Both invalid identifiers or quotes were rejected and the missing-evidence case abstained. Of three claims that passed the citation-format gate, two were labelled supported by their passages. One unsupported inference with an exact quote passed: source-ID and quote checks alone cannot establish the meaning of a claim. A real model answer and semantic retrieval were not evaluated because no provider key was configured.

## Product screens and activity

The application lists show status counts, open findings and processing-file counts calculated from permitted database records. Search, status filters, sorting and pagination apply server-side. A client sees only their own applications; a reviewer sees their workspace queue. The dashboard also shows each signed-in user's unread notification count.

Application details include a comment thread and activity history. Comments are scoped to the application, notify the other role and are closed after approval. Review transitions, document uploads and processing, finding resolutions, corrections, proposals and comments create activity records. Notifications are stored per user and can be marked read. The policy library displays the current fictional policy text with actual indexed passage and vector counts. The UI labels model answers and semantic search unavailable when no provider key is configured.

## Architecture

Solid arrows and nodes are implemented.

```mermaid
flowchart TB
  B[Browser] -->|HTTP| W[React web]
  W -->|session cookie and CSRF| A[FastAPI API and MCP client]
  A -->|workflow and validation| S[Shared domain services]
  A -->|signed scoped tool calls| M[MCP server]
  M --> S
  S -->|SQL and scoped full-text or vector search| D[(PostgreSQL and pgvector)]
  S -->|document jobs| R[(Redis)]
  R -->|queue| Q[RQ worker]
  Q -->|private files| F[(Private storage)]
  Q -->|index passages and optional vectors| D
  A -.->|optional model generation| O([OpenAI provider])
  Q -.->|optional embeddings| O
```

FastAPI owns authentication and REST APIs. `backend/app/workflow.py` owns transitions and `backend/app/document_rules.py` owns document blockers and discrepancy checks. The MCP server calls these same services, while the API answer and proposal flows call the MCP server. The worker processes stored files and chunks asynchronously. See [the domain contract](domain.md) for the state diagram and approval gate.

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Submitted: client submits with required files
  Submitted --> InReview: reviewer begins review
  InReview --> ChangesRequested: reviewer confirms correction request
  ChangesRequested --> Submitted: client replaces and resubmits
  InReview --> Approved: current evidence has no blockers
```

```mermaid
sequenceDiagram
  actor Reviewer
  participant Web as Browser
  participant API as FastAPI and MCP client
  participant MCP as MCP server
  participant Domain as Shared services
  participant DB as PostgreSQL
  Reviewer->>Web: Ask a review question
  Web->>API: POST answer request
  API->>MCP: Signed scoped read tool calls
  MCP->>Domain: Read application, validation and evidence
  Domain->>DB: Scoped source queries
  DB-->>Domain: Current passages and snapshot
  Domain-->>MCP: Scoped evidence
  MCP-->>API: Read results
  API-->>Web: Cited response or unavailable state
  Reviewer->>Web: Draft a change request
  Web->>API: Store proposed write and exact arguments
  API->>DB: Save pending proposal
  Reviewer->>Web: Confirm proposed action
  Web->>API: Confirm proposal
  API->>Domain: Revalidate actor, version and expiry
  API->>MCP: Signed approved write call
  MCP->>Domain: Recheck approval and execute transition
  Domain->>DB: Save decision, notification and audit event
  API-->>Web: Recorded result
```

The principal entities are `Workspace` and its `User` accounts, `AuthSession`, client-owned `Application`, immutable `DocumentVersion`, `ExtractedField`, `ValidationFlag`, `ReviewerCorrection`, `Decision`, `Comment`, `Notification`, `AuditEvent`, versioned `PolicyDocument`, `EvidenceChunk`, optional `ChunkEmbedding`, and approved `ProposedAction`/`ReviewTask`. Applications belong to a workspace and client; their documents, findings, decisions, discussion and activity use the application ID. Policy chunks are versioned separately from application evidence. See [the domain rules](domain.md) and [MCP contract](mcp.md).

## Screenshots from the running app

These files were captured from the local running application after page data loaded. They contain fictional accounts and documents.

![Reviewer queue filtered to in-review applications](screenshots/review-queue-desktop.png)
![Reviewer evidence and discrepancy details](screenshots/review-evidence-desktop.png)
![Current policy library and indexing counts](screenshots/policy-library-desktop.png)
![Reviewer application on a 375px screen](screenshots/review-mobile.png)
![Client approved application on a 375px screen](screenshots/client-mobile.png)

## Technology choices

FastAPI and SQLAlchemy keep permissions and state transitions on the server, with Alembic making schema changes repeatable. PostgreSQL provides relational records, full-text search and optional pgvector in one store. Redis/RQ moves document parsing outside request handling. The internal MCP server shares domain rules with REST so approved tool writes face the same validation. React, TypeScript and TanStack Query keep loading and mutation states visible. PDF extraction and labelled-field matching are intentionally deterministic for this fictional dataset; model calls are optional and cannot approve an application.

## Structure

- `frontend/`: Vite client and reviewer screens, shared Button and npm lockfile.
- `backend/app/`: FastAPI app, auth, document processing, indexing, retrieval, read-only answers, worker, models, workflow rules and seed commands.
- `backend/data/`: preserved source and generation scripts for the fictional application, document and retrieval cases.
- `backend/data/*_eval_results.json`: actual clean-seed evaluation outputs and configuration.
- `backend/alembic/`: pgvector, core workflow, document, retrieval, action and product migrations.
- `backend/requirements.lock`: pinned Python environment.
- `frontend/e2e/`: critical Playwright browser and authorization checks.
- `docs/screenshots/`: screenshots from the running local app.
- `DESIGN.md`: UI direction and current design decisions.
- `UX-CONTRACT.md`: canonical controls and screen behaviors.
- `docs/domain.md`: role, state and document gate rules.
- `PHASES.md`: approval status, criteria, checks and limitations.

## Current limitations

PDF text extraction does not perform OCR, so scanned images fail with a clear message. Labelled extraction is deterministic and conservative; reviewers must inspect source lines. No real OpenAI generation or embedding call was exercised without credentials; the provider path is covered by isolated test doubles and the vector SQL path by a rolled-back probe. Citation IDs and quotes are validated, but automatic validation cannot prove a model interpreted a cited passage correctly. Login throttling and account management are not implemented, so demo credentials must remain local. The health endpoint is an operational check. Docker, browser and database verification results are recorded in `PHASES.md` after each phase.

Further work would add OCR for scanned documents, account management and login throttling, a real provider evaluation with human review of cited claims, and larger datasets from known-safe sources. This is a local portfolio demo; no production or compliance claim is made.

## Troubleshooting

- If sign-in fails on a fresh database, run the explicit seed commands and confirm `/health` reports a connected database.
- If documents stay queued, check `docker compose ps` and `docker compose logs worker`; the worker needs Redis and the shared private storage directory. `app.seed_workflow` waits for document processing and reports any remaining items after two minutes.
- If a scanned PDF fails, replace it with a text PDF or UTF-8 text file; OCR is not available. The intentionally unreadable fictional sample is expected to fail.
- If model answers or vectors show unavailable, set a server-side provider key and reindex; keyword search and the business workflow work without one.
- If browser tests cannot find Chromium, run `cd frontend && npx playwright install chromium`. If a browser is already installed elsewhere, set `PLAYWRIGHT_CHROMIUM_EXECUTABLE` to its executable path.
- If the default local ports are occupied, stop the conflicting process. The browser/API origin allowlist currently expects the web page on port 5173; alternate-port stacks require a corresponding origin change.

## Dependency references

The setup follows the current [shadcn/ui Vite guide](https://ui.shadcn.com/docs/installation/vite), [Tailwind Vite guide](https://tailwindcss.com/docs/installation/using-vite), [pgvector SQLAlchemy instructions](https://github.com/pgvector/pgvector-python), [PostgreSQL text-search controls](https://www.postgresql.org/docs/current/textsearch-controls.html), and [OpenAI Responses](https://developers.openai.com/api/docs/guides/text?lang=python) and [embeddings](https://developers.openai.com/api/docs/guides/embeddings) documentation.
