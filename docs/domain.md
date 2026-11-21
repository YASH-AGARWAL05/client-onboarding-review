# Core workflow rules

This is the Phase 2 implementation contract for the fictional consultancy. It follows the user brief; document evidence rules will be extended in Phase 3.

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

## Phase 2 document gate

The final workflow requires a company details document and an invoice. Phase 2 has no upload or document record implementation. Validation therefore always reports both documents missing, blocks new submission and resubmission, and blocks approval. Two seeded submitted records are clearly marked as synthetic scenario placeholders so reviewers can exercise begin-review and request-changes; they are not evidence of verified documents. Phase 3 will replace this temporary gate with actual document/version/processing checks.

## Session security

Passwords are hashed with Argon2 through `pwdlib`. Each successful login creates a random session token; only its SHA-256 hash is stored in PostgreSQL. The browser receives an HttpOnly, SameSite=Lax cookie. State-changing requests require a per-session CSRF token in the `X-CSRF-Token` header. Sessions expire after eight hours and logout deletes the server-side record. `COOKIE_SECURE=false` is limited to the localhost HTTP demo; HTTPS deployments must set it to `true` and review the origin allowlist.
