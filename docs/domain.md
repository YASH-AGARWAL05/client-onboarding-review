# Core workflow rules

This is the current implementation contract for the fictional consultancy.

## Roles and scope

- A client can list, read, create and edit only applications they own.
- A reviewer can list and read applications in the consultancy workspace, begin a submitted review and request changes with a reason.
- Every request derives user and workspace identity from the authenticated session. Client-supplied IDs or roles are never accepted as authority.
- The API returns 404 for an application outside the actor's scope. Role-inappropriate actions return 403.

## States

```mermaid
stateDiagram-v2
  [*] --> Draft
  Draft --> Submitted: submit, when required documents exist
  Submitted --> InReview: reviewer begins review
  InReview --> ChangesRequested: reviewer gives reason
  ChangesRequested --> Submitted: client replaces documents and resubmits
  InReview --> Approved: all blockers resolved
```

The allowed transition map lives in `backend/app/workflow.py`. Drafts and changes-requested applications can have their entered fields edited by the owning client. Approved records are read-only. Every transition stores actor, timestamp, old and new state, and a reason where required. A version check and row lock reject stale writes.

## Document gate and evidence

Submission and resubmission require a company details document and an invoice plus the required application fields. The latest version of each document type drives validation. Approval additionally requires both latest versions to process successfully, company name and registration number from company details, company name and invoice number from the invoice, and no open active discrepancy flag. A reviewer can resolve or dismiss a discrepancy with a recorded reason. Reviewer corrections are separate records and never rewrite the source document or extracted fields.

Client uploads are permitted only in draft and changes-requested states. Files are private, scoped on every read, capped at 8 MB and limited to PDF or UTF-8 text. Each replacement creates a new immutable version. The Redis/RQ worker extracts text and labelled fields, then records discrepancies against entered facts and across documents. A failed or scanned PDF stays visible with a reason and can be retried by a reviewer. Earlier versions, flags and decisions remain in history. OCR is outside this phase.

## Session security

Passwords are hashed with Argon2 through `pwdlib`. Each successful login creates a random session token; only its SHA-256 hash is stored in PostgreSQL. The browser receives an HttpOnly, SameSite=Lax cookie. State-changing requests require a per-session CSRF token in the `X-CSRF-Token` header. Sessions expire after eight hours and logout deletes the server-side record. `COOKIE_SECURE=false` is limited to the localhost HTTP demo; HTTPS deployments must set it to `true` and review the origin allowlist.

## Read-only evidence access

Eight fictional policies are versioned and indexed by section. Completed document versions are indexed by page and chunk. Default retrieval uses current policy versions and the latest completed document version of each type; historical document chunks require an explicit search option. The search service checks application ownership or reviewer workspace scope before any document candidates are returned. The same rule applies to direct source views and answer requests.

Keyword search uses PostgreSQL full-text ranking. When a configured provider supplies real embeddings, vector and keyword results are combined with reciprocal rank fusion. Without credentials, no embedding or model output is invented. Answer generation is read-only, validates citation IDs and exact source quotes, and returns a clear unavailable or missing-evidence state where appropriate. Source text is untrusted data; it cannot change permissions or workflow rules. Reviewer decisions still use the ordinary REST workflow.

## Product activity and visibility

Dashboard counts are calculated from records visible to the signed-in user. Clients see only their applications; reviewers see their workspace queue. Comments and the recorded activity history are scoped to each application. A comment notifies the other role, and approved applications no longer accept new comments. Workflow and document processing events are recorded alongside comments and proposal decisions. Notifications belong to individual users and can be marked read without changing application state. The policy library shows current policy versions and their actual indexed passage and vector counts.
