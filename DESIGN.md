# Intake visual direction

## Purpose

A calm, evidence-first workspace for clients submitting company information and reviewers checking it. The Phase 6 interface adds record-based dashboards, notifications, a policy library, comments and activity to the review record.

## North star

The interface should feel like an orderly review desk. Status, source, and next action should be easy to locate without decorative charts or marketing claims.

## Palette and typography

| Token | Value | Use |
| --- | --- | --- |
| Canvas | `#f7f6f2` | Warm neutral page background |
| Surface | `#ffffff` | Panels and future forms |
| Ink | `#202623` | Main text |
| Muted | `#5d6862` | Supporting text |
| Accent | `#174f3d` | Focus and primary identity |
| Border | `#dfe4dd` | Quiet panel boundaries |

Use a compact sans-serif system stack with measured tracking and clear type hierarchy. A single green accent identifies actionable controls and current navigation. Status uses text as well as color; no fake metrics are shown.

## Layout and behavior

- The header establishes product identity and signed-in role.
- A navigation rail separates client applications from the reviewer queue and links to notifications and the policy library.
- Application lists use table rows with company, service, status and update time.
- A split detail view keeps entered facts distinct from readiness blockers and reviewer actions.
- A document panel below the details groups current evidence by type. Earlier versions remain available in a disclosure, while active discrepancies and correction history remain visible to reviewers.
- The evidence desk shows model availability before input, a shared search/question field, source cards with version and page, and an inline source viewer. A generated claim displays its cited source and exact supporting quote.
- Dashboard counts come from permitted records. Status cards act as filters; sorting remains server-side.
- Comments and activity sit after evidence and proposed actions. Notifications have explicit unread and read states. The policy library uses disclosures for current text and shows actual index counts.
- The generated shadcn/ui Button is the shared action primitive. Input, textarea, status and notice styles are defined in `frontend/src/index.css`.
- Tailwind theme colors map to the palette in `frontend/src/index.css`.

## Responsive and accessibility baseline

The detail view collapses to one column at 1000px and navigation becomes horizontally scrollable at 780px. Document cards collapse to one column at 780px; upload and correction forms use one column at 560px. Tables scroll within their card. Scrollbars remain visible, including in forced-colors mode. Controls use native semantics, visible focus, explicit labels and inline errors.
