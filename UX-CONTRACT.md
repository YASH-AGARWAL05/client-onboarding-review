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

Clients see their own applications and creation links. Reviewers see the queue and review actions. Direct role-inappropriate navigation shows an access-denied page; API authorization is authoritative. The native status select uses the operating system's popup and keyboard model. No modal or toast is needed in Phase 2.
