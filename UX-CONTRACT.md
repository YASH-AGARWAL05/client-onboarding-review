# Intake UI contract

The business source for role and application rules is [docs/domain.md](docs/domain.md). This file records their UI consequences.

## Canonical UI Map

| Capability | Canonical owner | Source of truth | Allowed variants | Verification |
| --- | --- | --- | --- | --- |
| Authentication | `App.tsx` protected layout and `lib/api.ts` | `docs/domain.md` | Client / reviewer | API permission tests and browser sign-in |
| Actions | `components/ui/button.tsx` | `DESIGN.md` | Solid / outline / ghost | Browser keyboard and focus check |
| Form | `ApplicationForm` and shared field styles in `index.css` | `docs/domain.md` | Create / edit | Draft and failure-path browser check |
| Select/Listbox | Native `<select>` in `ApplicationList` | `DESIGN.md` | Native | Browser keyboard and popup check |
| Status | `StatusBadge` | `docs/domain.md` | Each application state | Browser list/detail check |
| Notices | `ErrorNotice` | `docs/domain.md` | Inline error / blockers | API failure-path browser check |
| Lists | `ApplicationList` | `docs/domain.md` | Client / reviewer | Search/filter/page browser check |
| Scrollbar | Global `index.css` | `DESIGN.md` | None | Browser narrow viewport check |
| Document upload and evidence | `DocumentsPanel` | `docs/domain.md` | Client upload / reviewer read | File and processing API tests, responsive check |
| Discrepancy resolution | `DocumentsPanel` | `docs/domain.md` | Resolve / dismiss with reason | Reviewer permission and version tests |
| Correction history | `DocumentsPanel` | `docs/domain.md` | Separate append-only correction | API test |
| Evidence search | `EvidencePanel` and `lib/api.ts` | `docs/domain.md` | Policy / current documents / both | Scoped retrieval and browser tests |
| Answer state | `EvidencePanel` | `docs/domain.md` | Generated / unavailable / missing / invalid | Citation tests and browser no-key state |
| Source viewer | `EvidencePanel` | `docs/domain.md` | Policy / document / application snapshot | Browser open/close and API scope tests |
| Tool activity | `EvidencePanel` | `docs/mcp.md` | Bounded MCP reads | Live answer and browser checks |
| Proposed actions | `ProposedActionsPanel` | `docs/mcp.md` | Pending / rejected / stale / executed | Approval tests and browser controls |
| Comments and activity | `DiscussionPanel` | `docs/domain.md` | Client / reviewer; approved read-only | API scope and browser checks |
| Notifications | `NotificationsPage` | `docs/domain.md` | Unread / read, per user | API scope and browser checks |
| Policy library | `PolicyLibraryPage` | `backend/data/policies.json` | Current versions and real index counts | API and browser checks |
| Dashboard counts and sort | `ApplicationList` | Database records | Client / reviewer | API and browser filter/sort checks |

Clients see their own applications, creation links and upload controls on draft or changes-requested records. Reviewers see the queue, extracted evidence, retries, corrections and finding resolution during review. Direct role-inappropriate navigation shows an access-denied page; API authorization is authoritative. The native selects and file picker use the operating system's keyboard model. Upload and review errors stay inline; processing status polls while jobs are active.

The review evidence desk is read-only. It retains the question after a recoverable failure, shows keyword results without provider credentials, and opens source text inline. The source viewer and answer endpoint repeat server-side scope checks. Model claims and citations appear only after server validation; an invalid answer is withheld and its retrieved sources remain visible.
