# Intake phase record

Status vocabulary: awaiting approval, approved, in progress, blocked, complete. Approval is limited to the named phase.

## Phase 1 — Project Foundation

**Status:** complete

**Completion criteria:** Frontend loads; backend health responds; PostgreSQL connection works; documented setup works from a clean environment; no provider credentials required.

**Planned implementation:** Desktop project folder and VS Code opening; local Git repository; frontend/backend structure; PostgreSQL/pgvector; Docker Compose for current components; dependency lockfiles; `.env.example`; backend health endpoint; frontend shell; Alembic baseline; README and architecture diagram.

**Checks performed:** `docker compose config -q` passed; `docker compose up --build -d` built and started web, API and database from a fresh local Compose project; database became healthy; `docker compose exec -T api alembic upgrade head` applied `0001_extensions`; PostgreSQL reported vector extension `0.8.7`; `curl http://localhost:8000/health` returned `{"status":"ok","database":"connected"}`; frontend returned HTTP 200 and rendered in the in-app browser at default and 320px widths; container `pytest -q` passed (1 test), `ruff check .` passed, frontend `npm run typecheck` and `npm run build` passed, and `alembic current` reported `0001_extensions (head)`. The frontend design skill's strict static audit reported zero findings on the same source before it was copied to the Desktop.

**Outstanding limitations:** The test run emits one upstream Starlette deprecation warning about its `httpx` test client. The current screen is a static foundation shell; authentication, records, uploads, worker, retrieval and MCP are later phases. No model provider was configured or tested.

**Decisions:** Modular monolith; only web, API and PostgreSQL run in Phase 1. Redis, worker and MCP are documented as planned. Synthetic data and provider credentials are not needed. The `code` CLI was unavailable, so the Desktop folder was opened with the macOS application launcher; the command succeeded and VS Code was observed running. The project is at `/Users/yashagarwal/Desktop/intake-portal`.

## Phase 2 — Core Onboarding Workflow

**Status:** awaiting approval

**Completion criteria:** Clients create/edit drafts; submission validation; reviewers begin review/request changes; allowed transitions work and invalid ones fail; cross-client access blocked; approval cannot bypass unsupported document checks. Permission and transition tests pass.

## Phase 3 — Document Processing and Validation

**Status:** awaiting approval

**Completion criteria:** Matching, conflicting and missing-document cases behave correctly; replacements create versions; reprocessing preserves history; unreadable files fail clearly; ordinary correction and approval work without AI.

## Phase 4 — RAG and Cited Answers

**Status:** awaiting approval

**Completion criteria:** Relevant policies and permitted evidence retrieved; valid citations; honest missing-evidence response; keyword search without credentials; cross-client retrieval tests pass.

## Phase 5 — MCP and Approved Actions

**Status:** awaiting approval

**Completion criteria:** Assistant reads through MCP; reviewer approves/rejects proposed correction request; unapproved writes blocked; duplicate confirmation does not duplicate work; stale actions fail; MCP discovery and invocation tested.

## Phase 6 — Complete Product Experience

**Status:** awaiting approval

**Completion criteria:** Full client-to-approval demo works; visible controls function; desktop/mobile usable; metrics come from records; varied synthetic data is present.

## Phase 7 — Verification and Portfolio Handoff

**Status:** awaiting approval

**Completion criteria:** Required checks pass or failures are documented; clean setup matches README; screenshots are real; limitations explicit; labelled evaluations record actual configuration and results.
