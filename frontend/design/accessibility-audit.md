# Accessibility Audit — UI Rebuild

Scope: frontend shell, primitives, dashboard, pipeline, job workspace, docs, agents,
ingest, performance, exports, users, login. Standard: WCAG 2.2 AA.

## READ receipts

- `INDEX.md` — Section: Intopia Accessibility — Resource Index — Criterion: "Index of Intopia accessibility resources — acceptance criteria by component, code examples, colour contrast reference, and workflow mapping."
- `references/acceptance-criteria/Acceptance Criteria - Button.md` — Section: For a button with a visible text label — Criterion: "The button has a visible label that describes the action it performs."
- `references/acceptance-criteria/Acceptance Criteria - Heading.md` — Section: Labels and messaging — Criterion: "H1 describes the overall topic of the page."
- `references/acceptance-criteria/Acceptance Criteria - Landmark.md` — Section: Semantic markup — Criterion: "`<header>` → `banner`, `<nav>` → `navigation`, `<main>` → `main`"
- `references/acceptance-criteria/Acceptance Criteria - Link.md` — Section: Labels and messaging — Criterion: "Link informs users where it goes."
- `references/acceptance-criteria/Acceptance Criteria - Modal Dialog.md` — Section: Keyboard — Criterion: "Focus is trapped inside modal while open."
- `references/acceptance-criteria/Acceptance Criteria - Text Field.md` — Section: Labels and messaging — Criterion: "Permanent visible label — NOT placeholder text only."
- `references/colour-contrast/Colour Contrast Reference.md` — Section: Mandatory process — Criterion: "Fix failures and re-run until zero failures"

`INDEX.md` lists Table, Tabs, Page Language and Page Title criteria files that are not
present in the installed skill directory. The core skill rules (semantic tables with
caption/scope, ARIA tablist with roving tabindex and arrow keys, `<html lang="en">`,
unique descriptive page titles) were applied instead.

## Colour contrast validation

Command (run from the worktree root):

```
node /home/roberto/.claude/skills/synced/286bb582-c20c-40cc-87ea-17e038eeddae_8a696da1-3586-4423-ad95-f606e2660c8c/intopia-web-accessibility/scripts/check-colour-contrast.js frontend/design/palette.json
```

Final output after the yellow-green / dim-grey / white palette change. `#BAFF39` is
the exact fill accent in both themes; light-theme text and focus rings use `#557000`
because `#BAFF39` on white is only 1.20:1.

```
Colour contrast results:
-----------------------
PASS dark-ink-on-canvas [default]: 18.88:1 (required 4.5:1) - Primary text — white
PASS dark-muted-on-canvas [default]: 9.52:1 (required 4.5:1) - Secondary text derived from dim grey
PASS dark-accent-on-canvas [default]: 15.69:1 (required 4.5:1) - Yellow-green accent text
PASS dark-ink-on-surface [default]: 15.52:1 (required 4.5:1) - Card body
PASS dark-muted-on-surface [default]: 7.83:1 (required 4.5:1) - Card metadata
PASS dark-accent-on-surface [default]: 12.90:1 (required 4.5:1) - Accent links in cards
PASS dark-info-on-surface [default]: 6.45:1 (required 4.5:1) - Running status
PASS dark-success-on-surface [default]: 7.27:1 (required 4.5:1) - Approved status
PASS dark-warning-on-surface [default]: 8.34:1 (required 4.5:1) - Awaiting review
PASS dark-danger-on-surface [default]: 6.89:1 (required 4.5:1) - Failed status
PASS dark-ink-on-raised [default]: 11.37:1 (required 4.5:1) - Inset blocks
PASS dark-muted-on-raised [default]: 5.73:1 (required 4.5:1) - Inset metadata
PASS dark-accent-on-raised [default]: 9.45:1 (required 4.5:1) - Accent on chips
PASS dark-info-on-raised [default]: 4.73:1 (required 4.5:1) - Info chip
PASS dark-success-on-raised [default]: 5.33:1 (required 4.5:1) - Success chip
PASS dark-warning-on-raised [default]: 6.11:1 (required 4.5:1) - Warning chip
PASS dark-danger-on-raised [default]: 5.05:1 (required 4.5:1) - Danger chip
PASS dark-fill-ink-on-accent [default]: 15.69:1 (required 4.5:1) - Primary button label on yellow-green
PASS dark-border-on-canvas [default]: 5.47:1 (required 3:1) - Border vs canvas
PASS dark-border-on-surface [default]: 4.50:1 (required 3:1) - Border vs surface
PASS dark-border-on-raised [default]: 3.29:1 (required 3:1) - Border vs inset
PASS dark-focus-on-canvas [focus]: 15.69:1 (required 3:1) - Focus ring
PASS dark-focus-on-surface [focus]: 12.90:1 (required 3:1) - Focus ring on cards
PASS dark-focus-on-raised [focus]: 9.45:1 (required 3:1) - Focus ring on inset
PASS light-ink-on-canvas [default]: 14.35:1 (required 4.5:1) - Primary text — white canvas
PASS light-muted-on-canvas [default]: 5.10:1 (required 4.5:1) - Dim grey secondary text
PASS light-accent-on-canvas [default]: 5.67:1 (required 4.5:1) - Darkened yellow-green for readable links
PASS light-info-on-canvas [default]: 6.70:1 (required 4.5:1) - Running status
PASS light-success-on-canvas [default]: 5.37:1 (required 4.5:1) - Approved status
PASS light-warning-on-canvas [default]: 5.93:1 (required 4.5:1) - Awaiting review
PASS light-danger-on-canvas [default]: 6.50:1 (required 4.5:1) - Failed status
PASS light-ink-on-surface [default]: 13.52:1 (required 4.5:1) - Card body
PASS light-muted-on-surface [default]: 4.80:1 (required 4.5:1) - Card metadata
PASS light-accent-on-surface [default]: 5.34:1 (required 4.5:1) - Accent links
PASS light-ink-on-raised [default]: 12.82:1 (required 4.5:1) - Inset blocks
PASS light-muted-on-raised [default]: 4.55:1 (required 4.5:1) - Inset metadata
PASS light-accent-on-raised [default]: 5.06:1 (required 4.5:1) - Accent on chips
PASS light-fill-ink-on-accent [default]: 15.69:1 (required 4.5:1) - Primary button stays yellow-green with dark label
PASS light-border-on-canvas [default]: 5.10:1 (required 3:1) - Border vs canvas
PASS light-border-on-surface [default]: 4.80:1 (required 3:1) - Border vs surface
PASS light-border-on-raised [default]: 4.55:1 (required 3:1) - Border vs inset
PASS light-focus-on-canvas [focus]: 5.67:1 (required 3:1) - Focus ring
PASS light-focus-on-surface [focus]: 5.34:1 (required 3:1) - Focus ring on cards
PASS light-focus-on-raised [focus]: 5.06:1 (required 3:1) - Focus ring on inset
-----------------------
Total: 44, Passed: 44, Failed: 0
```

## Implementation checklist

- [x] `<html lang="en">` + descriptive title/template in `layout.tsx`
- [x] One `<h1>` per page, rendered by `AppShell`; sections use `h2`/`h3` in order
- [x] Landmarks: single `<header>`, `<nav aria-label>`, `<main id="main-content">`, `<aside>`; mobile drawer nav is separately named
- [x] Every input/select/textarea has a visible `<label>`; errors name the field, set `aria-invalid`, and are wired with `aria-describedby`
- [x] `StatusChip` pairs every status with an icon and text; no colour-only meaning
- [x] Focus: global `:focus-visible` ring at 15.69:1 on dark canvas, 12.90:1 on dark surface, 5.67:1 on light canvas; no `outline: none` without replacement
- [x] Interactive controls have a 44px minimum hit area; no `tabindex > 0`
- [x] Modal portals to `document.body`, moves focus inside, traps Tab/Shift+Tab, closes on Escape and backdrop, restores outside `inert` and trigger focus
- [x] Mobile navigation drawer traps focus, closes on Escape/backdrop, and is labelled as a dialog
- [x] Tabs: ARIA tablist, roving tabindex, Arrow/Home/End, labelled tabpanel
- [x] Dynamic updates use `role="status"` (loading, filter counts, success) or `role="alert"` (errors) without stealing focus; error summaries take focus on submit failure
- [x] Scrollable JSON/markdown regions are focusable (`tabIndex={0}`) with accessible names
- [x] Tables use `<caption>` and `scope` on header cells
- [x] All ARIA reference IDs are generated with `useId()` or derived from stable record IDs
- [x] `prefers-reduced-motion` disables animation/transition/scroll behaviour
- [x] Decorative SVG icons are `aria-hidden="true"`; icon-only buttons have `aria-label`
- [x] SPA route changes move focus to the new page heading

## Menu + Doctrine workspace additions (§8)

- [x] `NavGroup` is a real `<button>` disclosure: Enter/Space toggles, `aria-expanded` and
  `aria-controls` point at the panel, and collapsed child links get `tabIndex={-1}` plus
  `aria-hidden` on the panel. Active group gets an accent rail (decorative, `aria-hidden`).
- [x] Accordion height/chevron and hover/focus/active-rail transitions all carry
  `motion-reduce:transition-none`; the global reduced-motion block in `globals.css` covers
  any animation added later.
- [x] The full-bleed Doctrine library keeps a semantic `<section aria-label="Doctrine library">`
  and a real `<ul>`/`<li>` list; the wider table rows are plain `<div>`s inside each `<li>`.
  Each row has a title control plus three 44px icon-only buttons with `aria-label`s naming the
  document ("View / Read: <title>", "Modify: <title>", "Delete: <title>"), so the icon+label
  pairing survives screen-reader navigation and there are no nested interactive elements.
  Column headings (`Document`, `Classification`, etc.) are visual-only on `lg` and do not
  duplicate information for assistive tech.
- [x] `DocEditor` is a full-viewport `role="dialog" aria-modal="true"` that portals to
  `document.body`, traps Tab/Shift+Tab among its own controls, marks the rest of the app
  `inert`, and restores trigger focus on exit. The gutter is `aria-hidden` (decorative line
  numbers); the textarea has a visually hidden permanent label plus an `sr-only` hint.
- [x] Unsaved state uses a `role="status"` wrapper around `StatusChip` so it is announced once
  per change without chattering. The bottom Ln/Col/word-count bar is deliberately **not** a
  live region — announcing on every keystroke would flood a screen reader. Save errors are
  `role="alert"` and take focus; success uses `StatusChip` (icon + text).
- [x] Close is intercepted with a focusable "Discard changes?" confirmation (Escape runs the
  same guard). Tab is intentionally **not** hijacked for indentation — keyboard users must be
  able to leave the editor; Ctrl/⌘+S is the editor-style save shortcut.
- [x] `DocDeleteDialog` is a destructive confirmation whose message names the document; Keep
  document is the default safe action. Delete errors use `role="alert"` and take focus.
- [x] `DocReader` is a full-viewport `role="dialog" aria-modal="true"` portalled to
  `document.body`, with the same Tab/Shift+Tab trap, `inert` background, Escape handling and
  trigger-focus return as the editor. The Close button is labelled and receives initial focus;
  loading/errors use `role="status"`/`role="alert"`. On `xl` the table-of-contents rail is a
  complementary navigation block; below `xl` it is hidden to leave the article full width.
- [x] Writer "ReWrite" buttons name the target job title and expose a `role="alert"` error on
  failure; the `@next/next/no-img-element` exception in `Sidebar` is for the local decorative
  logo only (`alt=""`, `aria-hidden`).

## Verification

- `npx tsc --noEmit` — clean.
- `npm run lint` — no ESLint warnings or errors.
- `npm run build` — compiled successfully, type checking passed, 14/14 pages generated.
- Contrast script — 44/44 checks pass in both themes.
- No `tabindex > 0`, no unpaired `outline: none`, no hardcoded `gray-*`/`brand-*` colour
  utilities remain in `frontend/src`.
