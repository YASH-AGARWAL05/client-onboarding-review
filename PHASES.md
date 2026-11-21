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

**Status:** complete

**Completion criteria:** Clients create/edit drafts; submission validation; reviewers begin review/request changes; allowed transitions work and invalid ones fail; cross-client access blocked; approval cannot bypass unsupported document checks. Permission and transition tests pass.

**Important decisions:** Clients cannot submit or resubmit without real required documents, and approval remains blocked until Phase 3 checks exist. Two seeded submitted applications are explicitly synthetic scenario placeholders for reviewer testing. Sessions are revocable database records with Argon2 password hashes, HttpOnly cookies and CSRF tokens. Every write uses an application version check.

**Checks performed:** `docker compose up --build -d` rebuilt and started the Desktop services; `alembic upgrade head` applied `0002_core_workflow`; `alembic current` reported `0002_core_workflow (head)` and `alembic check` reported no new upgrade operations. The explicit demo seed ran twice without duplication, and the database contained the intended three initial applications after browser test data was removed. `docker compose exec -T api pytest -q` passed 6 tests covering login, CSRF, logout, client and workspace scope, draft editing, validation, stale versions and reviewer transitions; `ruff check .` passed. `docker compose exec -T web npm run typecheck` and `npm run build` passed. `docker compose config -q` passed, the strict frontend audit reported zero findings, and `/health` returned `{"status":"ok","database":"connected"}`. Browser checks covered client/reviewer sign-in, client draft creation and editing, submission blockers, reviewer queue filtering and detail, logout, primary-button contrast, and a 375px reviewer view with no horizontal overflow.

**Outstanding limitations:** Required document uploads and verification are Phase 3 work, so clients cannot complete submission or resubmission and reviewers cannot approve yet. Seeded submitted records are synthetic placeholders. Login throttling and account management are not implemented; demo accounts must remain local. Pytest emits one upstream Starlette deprecation warning about its `httpx` test client. No provider credentials are needed.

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
