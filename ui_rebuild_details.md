# UI Rebuild — Concrete Change Details

_Companion to `implementation_plan.md`. Design intent, file-by-file before/after, and gates._
_Candidate colours are proposals only; none are claimed accessible until the contrast script runs._

---

## 1. Visual language

**Today:** stock Tailwind grey/indigo, emoji nav (`📊 📖 📤 🔄 📈 🤖`), gradient-clipped
numbers (`bg-gradient-to-r from-brand-600 to-brand-400 bg-clip-text text-transparent`),
light-only classes on most pages, heavy use of `shadow-sm` + `rounded-lg`.

**After — "Control Room":**

| Role | Candidate token | Use |
|---|---|---|
| Canvas | `#0b1017` | page background (dark default) |
| Surface | `#111823` | cards, panels, sidebar |
| Raised | `#182231` | hover, inset code blocks |
| Hairline | `#223044` | 1px borders |
| Ink | `#e8edf5` | primary text |
| Muted | `#9aabc0` | secondary text |
| Accent | `#f0b355` | active rail, focus, CTA emphasis |
| Info | `#6aa9ff` | running / in-progress |
| Success | `#48c78e` | passed / approved |
| Warning | `#f0b355` | awaiting review |
| Danger | `#f4737f` | failed / critical |

- Solid ink numbers, `font-variant-numeric: tabular-nums`, monospace for IDs/counts/timestamps.
- Eyebrow labels: 11px, uppercase, `tracking-[0.12em]`, muted.
- 6px card radius, 4px chips, hairline borders, no decorative gradient text.
- Light theme stays available; tokens flip via `.dark` so every surface has both variants.

---

## 2. Shell — one layout, responsive

**Today:** every page repeats
`<div className="flex min-h-screen"><Sidebar/><div className="ml-64 flex-1"><Header/><main className="p-6">`.
`Sidebar` is `fixed ... w-64`, so on a phone the content is permanently offset 256px.

**After:** `[NEW] AppShell.tsx` owns that structure once:

```tsx
<AuthGuard>
  <SkipLink />
  <div className="min-h-screen lg:grid lg:grid-cols-[15rem_1fr]">
    <Sidebar />                       {/* sticky on lg; dialog drawer below lg */}
    <div className="min-w-0">
      <Header />                      {/* breadcrumb + theme + user */}
      <main id="main-content" tabIndex={-1}
            className="mx-auto max-w-[1400px] px-4 py-6 sm:px-6 lg:px-8">
        <PageHeading title={...} description={...} actions={...} />
        {children}
      </main>
    </div>
  </div>
</AuthGuard>
```

- Mobile hamburger opens a drawer with `role="dialog" aria-modal="true"` + labelledby,
  focus trap, Escape close, backdrop close, focus returned to the hamburger.
- Sidebar nav: inline SVG `Icon`, `aria-current="page"`, 2px accent rail on active item;
  emoji removed; Admin group gets a real separator and heading; `aria-label` on `<nav>`.
- Header: breadcrumb slot (replaces the empty `<div />` at `Header.tsx:13`), theme toggle
  renamed to plain-text label + icon, user name + role chip + sign-out.

---

## 3. Primitives

- **Button** — `min-h-11` (44px) hit area at all sizes, token variants, `aria-busy` +
  sr-only "Working" status while `loading`, focus ring using validated accent contrast.
- **StatusChip** `[NEW]` — icon + text + colour, e.g. `◌ Running`, `✓ Approved`,
  `! Awaiting review`, `× Failed`. Colour is never the only signal. Replaces the 30+ raw
  `Badge` usages that currently render bare words like `running`.
- **Icon** `[NEW]` — typed inline SVG map (nav, status, actions). Decorative SVGs get
  `aria-hidden="true"`; icon-only buttons receive `aria-label` from the caller.
- **Tabs** `[NEW]` — ARIA tablist, roving `tabindex`, Left/Right/Home/End, Tab enters
  labelled panel.
- **ProgressRail** `[NEW]` — Router → Writer → Auditor dots with a visible text equivalent
  ("Stage 2 of 3: Writer") so progress isn't position/colour-only.
- **Input** — keeps `aria-invalid`/`aria-describedby` but error text becomes
  "Content brief: at least 10 characters"; on failed submit focus moves to first invalid
  field. Callers that currently use raw `<textarea>` (jobs modal, agents modal) switch to it.
- **Modal** — currently Escape-only with a hard-coded `id="modal-title"` and no focus
  management. Add `useId()`, focus first field on open, Tab/Shift+Tab trap, Escape returns
  focus to trigger, restore `body.style.overflow`, labelled close button.
- **Card / SkipLink / Spinner** — token-aligned; all scrollable `<pre>` regions become
  focusable (`tabIndex={0}`) with a labelled region so keyboard users can scroll them.

---

## 4. Dashboard (`app/page.tsx`, `DashboardContent.tsx`)

- Replace gradient KPI numbers with solid ink + tiny inline trend bars; keep values as text.
- Add a "System status" hero band: health chip (icon+text), active users, queued jobs,
  degraded/coverage warnings as real `role="status"` text, not colour-only.
- Coverage bar gains a text label (`3,052 / 3,052 embedded — 100%`); bars are `aria-hidden`
  with the text carrying meaning.
- "Doctrine by series" bars become a `<dl>`; "Pipeline status" becomes a `<table>` with
  `<caption>`; both retain existing data exactly.
- Recent-jobs cards get a stage rail + StatusChip; retry error stays `role="alert"`.
- Every element gets a `dark:` counterpart (current dashboard is mostly dark-aware;
  jobs/agents/login are not).

---

## 5. Pipeline (`jobs/page.tsx`)

- Three selects currently have only `aria-label`, no visible label. Add visible `<label>`
  for status/brand/content type plus "Clear filters" when any are active.
- Job rows become structured cards: title link, StatusChip, brand/content-type, revision
  count, formatted timestamp (monospace), stage rail, and Approve/Cancel/Retry actions.
- `job.status.replace("_"," ")` → human labels via `STATUS_LABELS` ("awaiting review").
- Action errors get `role="alert"` and focus; confirm destructive Cancel with a modal.
- Create-job form: labelled brief textarea with character-count hint + inline validation,
  optional title, brand/content-type selects, token-styled buttons, modal focus trap.

---

## 6. Job workspace (`jobs/[jobId]/page.tsx`)

- Sticky header with back link, title, StatusChip, and primary actions in one action bar.
- Replace the long single scroll with tabs: **Overview / Stages / Draft / Audit / Publication**.
  - *Overview* — request, notes, key facts, and the existing approval banner restyled.
  - *Stages* — `<ol>` timeline; each `<button aria-expanded>` stage summary; details show
    feedback, error, and output JSON in a labelled, keyboard-scrollable region (today it's
    a bare `<pre>` with no label or focusability).
  - *Draft* — render `content_markdown` via existing `react-markdown` dependency with an
    editorial typography block; "Raw markdown" toggle; doctrine source count/list from
    `provenance` (currently only a count).
  - *Audit* — verdict StatusChip + summary + semantic `<table>`: Check / Severity / Scope /
    Note. `f.scope` is currently fetched but ignored; surface it. Severity becomes
    icon+text chips, not colour-only badges.
  - *Publication* — existing URL/keyword/date form restyled, with accessible field errors
    and `role="status"` confirmation.
- All `dark:` variants added; reduced-motion and 44px targets applied.

---

## 7. Remaining screens (same shell + tokens pass)

- **Docs** (`docs/page.tsx`, `docs/[docId]/page.tsx`, `components/docs/*`) — shell, dark
  tokens, sticky TOC, accessible search results (`role="status"` result count), card/list
  semantics, focus states on doc links.
- **Agents** (`agents/page.tsx`) — agent cards with StatusChip; task rows switch from
  repeated raw `<pre>` dumps to labelled `<dl>` + collapsible details; Run modal uses the
  labelled textarea + error wiring.
- **Ingest / Learning / Exports / Admin users** — shell integration, dark tokens, table
  captions/headers, visible form labels, inline errors, focus management.
- **Login** (`login/page.tsx`) — branded split-panel card, dark-aware, error `role="alert"`
  with focus to the summary, 44px inputs/button; no visual regression to auth flow.

---

## 8. Accessibility gates (must be evidenced before "done")

1. Intopia `INDEX.md` already opened; open acceptance criteria for Button, Heading,
   Landmark, Link, Modal Dialog, Table, Tabs, Text Field, Page Language, Page Title and
   print a `READ:` receipt for each.
2. Build `frontend/design/palette.json` from the Intopia template; run
   `node scripts/check-colour-contrast.js frontend/design/palette.json` from the skill
   directory; **iterate until zero failures**; paste real output into
   `frontend/design/accessibility-audit.md`. No claimed pass without output.
3. Checklist: `<html lang>`, unique page titles, headings in order, every input labelled,
   `aria-invalid` + `aria-describedby`, no `tabindex > 0`, all ARIA IDs exist, modal focus
   trap/return, colour+text status, 44px targets, reduced motion, keyboard scroll regions.

## 9. Verification

`cd frontend && npm run build` and `npm run lint` must both pass. No backend/API changes.
