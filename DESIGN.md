# Intake visual direction

## Purpose

A calm, evidence-first workspace for clients submitting company information and reviewers checking it. The Phase 1 screen is a truthful project shell; workflow controls arrive in later phases.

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

Use a compact sans-serif system stack with measured tracking and clear type hierarchy. The Phase 1 shell uses a single accent and a numbered build ledger because the phases have a real order. It uses no inactive navigation or fake metrics.

## Layout and behavior

- A narrow header establishes product identity and current build phase.
- A readable intro states the actual scope.
- The build ledger and current-scope panel communicate implemented versus planned work.
- Future workflows will use semantic controls, visible focus, and consistent status language.
- CSS variables and shared UI primitives will become canonical as interactive screens are introduced in Phase 2.

## Responsive and accessibility baseline

The shell collapses to one column below 800px and remains readable at 320px. Scrollbars remain visible, including in forced-colors mode. The page has semantic headings and an explicit main landmark. There are no interactive controls in this phase.
