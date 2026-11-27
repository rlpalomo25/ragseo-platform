# UI Rebuild — Implementation Plan (Mode C)

_Status: AWAITING APPROVAL. Nothing below has been executed._
_Access declaration: filesystem read/write = yes; shell execution = yes (build/lint only)._

## Direction

Replace the generic Tailwind-default UI with a distinctive **"Control Room"** interface:
dense, precise, dark-first, high-contrast, editorial data presentation. Semantic status
chips with icon + text (never colour alone), monospaced numerics, real icon set (no emoji),
responsive shell with a mobile drawer, and a redesigned job workspace. Accessibility is a
gate, not a polish step: WCAG 2.2 AA, keyboard-complete, contrast-validated.

## Files to touch

### [NEW]
- `frontend/src/components/layout/AppShell.tsx` — single responsive shell: skip link,
  landmark structure, collapsible sidebar / mobile drawer with focus trap + Escape,
  sticky header slot, `<main id="main-content">`. Replaces per-page `ml-64` wrappers.
- `frontend/src/components/ui/Icon.tsx` — typed inline SVG icon set (nav + status +
  actions); decorative icons `aria-hidden`, icon-only buttons named by caller.
- `frontend/src/components/ui/StatusChip.tsx` — status/verdict/severity chip with icon +
  text, semantic variants, no colour-only meaning.
- `frontend/src/components/ui/Tabs.tsx` — accessible tabs (ARIA tablist, Left/Right/Home/End,
  roving tabindex, focus moves into panel).
- `frontend/src/components/ui/ProgressRail.tsx` — stage progress visualisation with
  accessible text equivalent.
- `frontend/design/palette.json` — contrast-test pair set (from Intopia template).
- `frontend/design/accessibility-audit.md` — READ receipts, contrast script output,
  keyboard/focus/landmark checklist.
- `system_architecture.md` — persistent design-pattern note (per protocol).
- `task.md` — execution checklist.

### [MODIFY]
- `frontend/tailwind.config.ts` — semantic tokens: surface/raised/line/ink/muted,
  status colours (success/warning/danger/info), accent (amber + indigo), `fontFamily`
  mono for data, radii/shadows.
- `frontend/src/app/globals.css` — dark-first base, 44px minimum touch targets for
  interactive controls, `:focus-visible` ring with 3:1 contrast, selection, scrollbar,
  reduced-motion preservation, print styles.
- `frontend/src/app/layout.tsx` — metadata polish, dark class default, `lang="en"`.
- `frontend/src/components/layout/Sidebar.tsx` — Icon set, `aria-current="page"`, active
  rail indicator, section labels, admin group, responsive collapse.
- `frontend/src/components/layout/Header.tsx` — breadcrumb/context slot, theme toggle,
  user affordance, consistent focus and target sizes.
- `frontend/src/components/ui/{Button,Badge,Card,Input,Modal,Spinner,SkipLink}.tsx` —
  token-aligned, error states with `aria-invalid`/`aria-describedby`, modal focus
  management and Escape/return focus, 44px targets.
- `frontend/src/app/page.tsx` + `frontend/src/components/dashboard/DashboardContent.tsx`
  — new dashboard: system-status hero, KPI grid (no gradient text), throughput/coverage
  visualisations with text equivalents, recent-jobs panel.
- `frontend/src/app/jobs/page.tsx` — pipeline workspace: filter bar with visible labels,
  rich job rows (stage rail + status chip + revision count + quick actions), create-job
  modal with labelled fields and inline validation.
- `frontend/src/app/jobs/[jobId]/page.tsx` — job workspace: sticky header/action bar,
  Tabs (Overview / Stages / Draft / Audit), rendered Markdown draft, audit findings as a
  semantic table with severity chips, publication panel, error/empty states.
- `frontend/src/app/docs/page.tsx`, `frontend/src/app/docs/[docId]/page.tsx`,
  `frontend/src/components/docs/*` — shell integration + tokens + dark mode + accessible
  table/list/search states.
- `frontend/src/app/{agents,ingest,learning,exports}/page.tsx`,
  `frontend/src/app/admin/users/page.tsx`, `frontend/src/app/login/page.tsx` —
  shell integration, token/dark-mode pass, form/error/focus fixes.
- `frontend/src/components/ingest/ExternalDataCard.tsx` — same pass.

### [DELETE]
- None. Existing components are refactored in place to preserve API contracts.

## Accessibility gates (before "done")

- Read Intopia `INDEX.md` (done) + component acceptance criteria for Button, Heading,
  Landmark, Link, Modal Dialog, Table, Tabs, Text Field, Page Language, Page Title.
- Print `READ:` receipts for every reference file opened.
- Run `node scripts/check-colour-contrast.js frontend/design/palette.json` from the
  Intopia skill directory; iterate until zero failures. Never claim a pass without output.
- Verify: landmarks, heading order, labels, `aria-invalid`/`aria-describedby`, no
  `tabindex > 0`, all ARIA IDs exist, focus return on modal close, live regions only
  where appropriate, reduced motion, 44px targets, no colour-only status.

## Verification

- `cd frontend && npm run build` must pass.
- `cd frontend && npm run lint` must pass (fix introduced warnings).

## Out of scope

Backend, API contracts, pipeline logic, doctrine content, WordPress publishing.
