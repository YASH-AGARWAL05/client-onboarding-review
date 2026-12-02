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

**Status:** complete

**Completion criteria:** Matching, conflicting and missing-document cases behave correctly; replacements create versions; reprocessing preserves history; unreadable files fail clearly; ordinary correction and approval work without AI.

**Implementation:** Private PDF and UTF-8 text uploads are capped at 8 MB and stored outside the public web tree. Each replacement creates a version. Redis/RQ processes documents, extracts text and labelled fields with source lines/pages, and records company name and registration conflicts. Reviewer corrections, finding resolutions, retry and decisions have audit history. Submission requires both document types; approval requires completed current versions, key extracted evidence and no open active discrepancy. Sample documents are generated from preserved fictional source data.

**Checks performed:** `docker compose up --build -d` started web, API, PostgreSQL, Redis and worker on the Desktop. `alembic upgrade head` applied `0003_documents`; `alembic current` reported head and `alembic check` found no changes. The worker completed all five sample documents: application 101 matched, 102 produced two company-name findings, and 103 remained missing its invoice. `docker compose exec -T api pytest -q` passed 9 tests covering matching evidence and approval, conflict correction/resolution, replacement history, unreadable PDF failure, retry and client scope; `ruff check .` passed. The frontend typecheck and build passed. Compose config and the strict frontend audit passed with zero findings. API health and web returned success. Browser checks confirmed client evidence, the missing-document upload state, reviewer discrepancies, no page errors and no horizontal overflow at 375px; screenshots were inspected.

**Limitations:** PDF extraction requires embedded text; scanned images need OCR and fail clearly. Labelled field extraction supports the fictional demo format and reviewers must inspect source lines. Login throttling and account management remain unimplemented. Pytest emits one upstream Starlette deprecation warning about its `httpx` test client. No model provider was configured or tested.

## Phase 4 — RAG and Cited Answers

**Status:** complete

**Completion criteria:** Relevant policies and permitted evidence retrieved; valid citations; honest missing-evidence response; keyword search without credentials; cross-client retrieval tests pass.

**Implementation:** Eight fictional internal policies are versioned and indexed by section. The worker indexes completed PDF/text document passages with document ID, version, page, heading and content hash. Default search excludes superseded policy and document versions. PostgreSQL full-text search works without credentials; optional real 1536-dimensional embeddings and pgvector cosine search fuse with keyword ranks by reciprocal rank fusion (`k=60`). Read-only answer generation uses an optional OpenAI provider, current application/validation data and scoped passages. Every returned claim must cite a retrieved source and an exact quote; invalid outputs are withheld. The reviewer UI shows search, source excerpts, a source viewer, provider availability and answer states.

**Checks performed:** `docker compose up --build -d` started all five Desktop services. `0004_retrieval` is the Alembic head and `alembic check` found no pending schema changes. Eight fictional policies and five already processed document versions were indexed; rerunning both ingestion commands created no duplicate policies or chunks. PostgreSQL full-text searches returned policy and permitted document passages; a cross-client search was denied. A temporary synthetic vector in a rolled-back transaction exercised hybrid retrieval without leaving demo embeddings. Container `pytest -q` passed 13 tests for policy seed/versioning, source views, permission scope, latest versus historical versions, missing evidence, no-key behavior and valid/invalid citation quotes, alongside earlier workflow/document tests. The eight labelled keyword cases passed at `k=5` with their actual result saved in `backend/data/retrieval_eval_results.json`. The frontend typecheck and build passed. Browser checks covered reviewer search, source viewer, unavailable generation, no page errors and no horizontal overflow at 375px; desktop/mobile screenshots were inspected. Compose config, API health and web response passed.

**Limitations:** No OpenAI key was configured, so no real model answer or embedding request was made; generation and semantic search are visibly unavailable in this local run. The vector SQL path was exercised with a rolled-back test vector, and provider/citation behavior with test doubles. Exact quote validation does not prove the model interpreted a source correctly. The eight-case retrieval check is a smoke evaluation, not the 30–40-case final benchmark. Scanned PDFs still need OCR. The current frontend design plugin did not supply the previous strict static audit script; browser and build checks were used for this phase.

## Phase 5 — MCP and Approved Actions

**Status:** complete

**Completion criteria:** Assistant reads through MCP; reviewer approves/rejects proposed correction request; unapproved writes blocked; duplicate confirmation does not duplicate work; stale actions fail; MCP discovery and invocation tested.

**Implementation:** An internal official MCP Python SDK server exposes seven scoped tools over Streamable HTTP. The REST answer endpoint uses four fixed MCP read calls before optional generation. Short-lived signed delegations bind every HTTP request and tool call to a live sign-in and one application; domain services recheck role and workspace. Reviewers can draft a correction request or task, inspect exact arguments, and confirm or reject. If a model key is configured, the assistant can suggest a correction request from MCP evidence, but it only stores a proposal. The server executes a write only for an approved, unexpired, version-matched record with the same actor and exact arguments, then stores the result and audit event. Repeated confirmation returns the prior result. The existing direct reviewer workflow endpoint remains available as a deliberate reviewer action; it is not available to the assistant.

**Checks performed:** Built and started the API and internal MCP container in the Desktop project. Alembic upgraded to `0005_mcp_actions`; `alembic check` found no pending schema changes. A live SDK client discovered all seven tools and invoked `get_application`; the answer endpoint returned a no-provider state after its four MCP reads. Anonymous MCP discovery returned 401. Direct unapproved and pending MCP task writes failed. A confirmed task executed once, duplicate confirmation returned the same result, and a rejected proposal could not execute. A proposal failed with 409 after its application version changed. Frontend typecheck/build passed; the backend suite passed 18 tests, including correction-request confirmation/rejection and a model suggestion test double (after updating a pre-MCP unit test to keep its local fixture read). The running services and startup logs were checked.

**Limitations:** No model key was configured, so the model-generated suggestion and cited generation paths were not exercised against a provider. The reviewer can still author proposals manually. MCP is an internal Compose service and has no host port. The local default MCP secret is demo-only; set a unique secret before deployment. Browser visual checks for the new proposal screen remain for Phase 6 product pass.

## Phase 6 — Complete Product Experience

**Status:** complete

**Completion criteria:** Full client-to-approval demo works; visible controls function; desktop/mobile usable; metrics come from records; varied synthetic data is present.

**Implementation:** Application lists now use record-derived dashboard counts, server-side search, filters and sorting. Each detail page includes scoped comments and the recorded activity history. Per-user notifications cover workflow changes, comments and failed documents, with read controls. The policy library displays current policy text and actual indexing counts. The repeatable fictional source contains six users, 20 applications, 45 document files, eight policies and 35 labelled retrieval cases. Seeding advances varied cases through the real workflow checks. The UI includes clearer proposal approval and rejection controls, source/tool visibility and responsive layouts.

**Checks performed:** All six Desktop Compose services were running, with healthy PostgreSQL and Redis. Migration `0006_product_experience` applied and `alembic check` found no pending schema changes. The backend suite passed 22 tests; Ruff, frontend typecheck/build, Compose config and `git diff --check` passed. API health returned connected and the web page returned HTTP 200. Rerunning seeds created zero documents, policies, workflow steps or comments. The live database held 20 applications, eight policies and 46 document versions: 45 seeded files plus one correction uploaded during the walkthrough. The status mix covered draft, submitted, in review, changes requested and approved. A keyword source-lookup check found expected sources in all 35 cases at `k=5` after the walkthrough; this is a seeded-state smoke check, not a model evaluation.

**Live walkthrough:** A fictional conflicting case started with two blockers. The reviewer began review, inspected the assistant's four MCP reads and sources, drafted a change request and confirmed it through MCP. The client uploaded a corrected invoice version, waited for processing and resubmitted. The reviewer began review again and approved with zero blockers. The client saw the approval and updated documents. Browser checks also exercised queue filters and sorting, notification read state, comment posting, proposal rejection, policy library, and 320px/375px layouts with no page errors or horizontal overflow. Desktop and mobile screenshots were inspected during this phase.

**Limitations:** No model provider key was configured, so model-generated answers and real embedding calls were not exercised. OCR is not implemented; the intentionally unreadable demo PDF fails visibly. Login throttling and account management remain outside the local demo. Formal end-to-end automation, controlled broader evaluation, clean-start replay and final portfolio screenshots belong to Phase 7.

## Phase 7 — Verification and Portfolio Handoff

**Status:** complete

**Completion criteria:** Required checks pass or failures are documented; clean setup matches README; screenshots are real; limitations explicit; labelled evaluations record actual configuration and results.

**Implementation:** Added repeatable critical Playwright checks for the client correction-to-approval path, record/file/retrieval/activity authorization boundaries, and desktop/mobile screens. Added independently labelled clean-seed evaluation cases and saved actual retrieval, validation and controlled-citation results. Captured five real screenshots from the running Desktop app after page data loaded. The README now includes screenshots, technology choices, architecture, state and MCP sequence diagrams, entity relationships, exact setup and test commands, troubleshooting and limitations.

**Clean-start verification:** An isolated copy was started with a new Compose project, new volumes and alternate host ports, leaving the Desktop demo data intact. `cp .env.example .env`, `docker compose up --build -d`, `alembic upgrade head`, and all README seed and reindex commands succeeded. The clean copy queued 45 fictional documents, advanced 26 workflow steps, added eight policies and three comments, and indexed 44 completed document versions; the one intentionally unreadable PDF failed as designed. API health returned connected and the web page returned HTTP 200. Alternate ports were used only for the isolated setup check; browser tests ran against the normal Desktop ports and origin allowlist.

**Final checks:** The Desktop rebuild and all six services started. Backend tests passed 22/22; Ruff, Alembic schema check, frontend typecheck, frontend production build, Compose config and `git diff --check` passed. The critical browser suite passed 2/2 checks, including a complete new-application, document upload, review, confirmed change request, replacement, resubmission and approval. Browser authorization checks returned 404 for another client's application, document download, retrieval and activity. Desktop and 375px screenshots were visually inspected, with no page errors or horizontal overflow in the checked views.

**Saved evaluations:** On the isolated clean seed without a model key, keyword retrieval recall@5 was 33/33 labelled relevant cases and both missing-evidence cases returned no source. Deterministic document validation matched 20/20 labelled outcomes and active finding-code sets. Six controlled citation probes matched their expected statuses: two invalid IDs/quotes were rejected, one missing-evidence case abstained, and two of three released claims were labelled supported by their passages. The third released claim was an unsupported inference despite a valid ID and exact quote. Results, modes, timestamps and per-case outcomes are saved in `backend/data/*_eval_results.json`. These figures describe the fictional labelled cases, not general accuracy or real model quality.

**Remaining limitations:** No provider key was configured, so real model answers, embeddings and semantic retrieval were not evaluated. Exact quote validation does not prove semantic support, as the controlled probe demonstrates. Scanned PDFs need OCR; the deterministic extractor targets labelled sample files. Login throttling and account management are not implemented. The browser suite creates a fictional application each time it runs. This is a local portfolio demo, not a production or compliance assessment.
