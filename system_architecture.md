# Frontend architecture — Control Room UI

Persistent notes for future changes. This worktree is an isolated copy; the original
working tree was not modified.

## Design system

- `tailwind.config.ts` maps semantic colour names (`canvas`, `surface`, `raised`, `line`,
  `ink`, `muted`, `accent`, `info`, `success`, `warning`, `danger`) to CSS variables declared
  in `src/app/globals.css` for `:root` and `.dark`. Components should use these names only —
  do not reintroduce `gray-*`/`brand-*` colour utilities.
- Light/dark flip happens by toggling `.dark` on `<html>` (`useTheme`); don't duplicate
  `dark:` variants for tokenised colours.
- `panel`, `eyebrow`, `scroll-region`, `kbd`, `markdown` are component classes in
  `globals.css`. `markdown` styles rendered doctrine/draft content without the typography plugin.
- Palette is yellow-green `#BAFF39`, dim grey `#6E6E6E` and white `#FFFFFF`. The exact
  yellow-green is the fill accent in both themes; light-theme accent text/focus uses
  `#557000` because `#BAFF39` on white is 1.20:1. Dark canvas is `#111111`, surfaces are
  stepped greys derived from `#6E6E6E`, and muted text is a lighter grey. Semantic tokens
  remain the only colour API; the legacy `brand-*` scale was removed from `tailwind.config.ts`.
- `frontend/design/palette.json` + `frontend/design/accessibility-audit.md` record the
  contrast evidence. Any colour change must re-run the Intopia contrast script.

## Shell and navigation

- Every authenticated page renders `<AppShell title description eyebrow actions requireAdmin>`.
  AppShell owns `AuthGuard`, `SkipLink`, `Sidebar`, `Header`, the `<main id="main-content">`
  landmark, the single `<h1>`, and focus-on-route-change.
- Never reintroduce the old per-page `Sidebar` + `Header` + `ml-64` wrapper: the sidebar is
  a 15rem grid column on `lg` and a focus-trapped drawer below `lg`.
- `Header` takes `onOpenNav`; `Sidebar` takes `mobileOpen` / `onCloseMobile`. Nav icons come
  from `Icon.tsx`; active state uses `aria-current="page"` plus an accent rail.
- The main nav is deliberately **two accordion groups only**: Writer and Doctrine. Old pages
  (dashboard, exports, pipeline, performance, agents, ingest, users) stay routable by URL but
  are not listed. `NavGroup.tsx` is a button-driven disclosure (`aria-expanded` /
  `aria-controls`) whose panel animates `grid-template-rows` + opacity; children are removed
  from the tab order while collapsed. Every motion transition carries `motion-reduce:transition-none`.
- `Sidebar` calls `useSearchParams()` to match the Writer sub-routes, so `AppShell` wraps it in
  `<Suspense>`; `jobs/page.tsx` wraps `JobsContent` for the same reason.
- Writer submenus open `/jobs?new=1` (auto-opens the existing create-job modal) and
  `/jobs?view=rewrite` (adds a Rewrite button per job that seeds a fresh job from that job’s
  title/brand/type). `/retry` is deliberately not used here: it only accepts failed/cancelled
  jobs, so it cannot rewrite a finished article.

## Primitives

- `StatusChip` is the single status presentation (icon + text + colour). `Badge` is a
  compatibility wrapper so legacy call sites get the same treatment.
- `Modal` uses `createPortal(document.body)`, `useId` for its title, traps focus, applies
  `inert` to `header/nav/main/aside` while open, and restores focus/overflow on close.
- `Tabs` owns roving tabindex and arrow-key handling; `TabItem.content` mounts only for the
  active tab. `ProgressRail` is decorative; its `summary` prop carries the meaning.
- `Input` supports `error` and `hint`, prefixes the field name into error text, and wires
  `aria-invalid`/`aria-describedby`.

## Page structure

- Job workspace (`src/app/jobs/[jobId]/page.tsx`) uses tabs:
  Overview / Stages / Draft / Audit / Publication. Draft renders via `react-markdown` in a
  `.markdown` container with a raw-markdown toggle. Audit is a semantic table including the
  previously ignored `finding.scope` field.
- Dashboard uses semantic `dl`/`table` instead of visual-only bars; bar visuals are
  `aria-hidden` and text carries the value.
- Doctrine (`src/app/docs/page.tsx` → `DocList.tsx`) is a **full-bleed library table**, not a
  boxed two-pane card. `AppShell` accepts `fullWidth` (used only by `/docs`) and drops the
  `max-w-[1400px]` wrapper and outer padding so the toolbar, column headings, rows and
  pagination span the entire window; each section supplies its own small responsive gutter.
  `DocCard` is now a bordered table row (title/filename, classification badges, version,
  chunk-coverage bar, actions, snippet) with no card chrome. Every row has three 44px
  icon+text actions — View / Read, Modify, Delete — with no nested interactive elements.
- `DocReader.tsx` opened by View / Read is a **full-viewport reader** like the editor: it
  portals over the whole screen, with a top bar, a scrollable `DocViewer` article and a
  sticky `DocTableOfContents` rail on `xl`. Escape or the back button closes it; focus is
  trapped, the background is `inert`, and focus returns to the triggering row.
- `DocEditor.tsx` is a **full-viewport editor**, not a dialog card: it portals to
  `document.body`, owns the whole screen with a top bar, a line-number gutter, the Markdown
  textarea and a bottom status bar (Ln/Col, line/word/char counts). The gutter is a div whose
  `translateY(-scrollTop)` mirrors the textarea's own scroll, and `wrap="off"` keeps one text
  line equal to one visual row so the numbers stay aligned. Both use the same 14px/24px
  monospace metrics. Ctrl/⌘+S saves; Escape and the back button close; Tab is left to the
  browser so keyboard users can always leave the editor. The dirty-state guard, focus trap,
  `inert` background and trigger-focus return are implemented locally (the shared `Modal`
  is not used). `DocDeleteDialog` still uses `Modal` to confirm the soft delete.
- Both use `useDocMutations` (`PUT`/`DELETE /api/docs/{id}`) which revalidates every cached
  `/api/docs` key with one `useSWRConfig().mutate` call. Modify/Delete only render for
  admin/writer roles.

## Doctrine write API (new in §8)

- `PUT /api/docs/{id}` accepts `{ content }`, requires writer/admin, updates content, word
  count, hash and `last_updated`, re-chunks/re-embeds via `_rechunk_document`, rebuilds
  references, writes an audit entry and sets `content_overridden = true`.
- `DELETE /api/docs/{id}` is a **soft** delete (`status = "deleted"`), requires writer/admin,
  and is also audit-logged. Retrieval filters on `status = 'active'`, so a deleted document
  leaves agent search immediately. The source file is never touched.
- Live deployment of these changes uses `docker-compose.worktree.yml` as a second `-f`
  overlay on the original compose file. It replaces only the `app`/`alembic`/`tests` bind
  mounts for `backend` and `celery-worker`; doctrine, external and upload folders stay on
  the originals. The entrypoint runs `alembic upgrade head` on boot, so migration `0011`
  is applied automatically. Recreate with
  `docker compose -f <original>/docker-compose.yml -f docker-compose.worktree.yml up -d backend celery-worker`.
- `content_overridden` (migration `0011_editable_doctrine`) is the load-bearing flag: baked
  and uploaded doctrine files are re-scanned hourly by `reconcile_doctrine`, which would
  otherwise restore the old on-disk bytes. Both `_needs_backfill` and `_ingest_one` skip
  overridden rows. A soft-deleted row whose hash still matches the file also stays deleted,
  because `_ingest_one` returns early on an unchanged hash.

## Content calendar (ported 2026-11-25)

- The calendar feature originally lived only in the main checkout (uncommitted). It is now
  part of this worktree: `backend/app/{models,schemas,services,routers}/calendar.py` plus
  `frontend/src/{types/calendar.ts,lib/hooks/useCalendar.ts,app/calendar/page.tsx}`.
- Migration `0012_content_calendar` follows `0011_editable_doctrine`; the main checkout's
  `0011_content_calendar` is a competing head and must not be copied into this worktree.
  The live DB was already stamped `0011_editable_doctrine`, so `upgrade head` applies 0012.
- Navigation: "Calendar" is its own top-level accordion group with two children —
  "View calendar" (`/calendar`) and "New entry" (`/calendar?new=1`). The page reads the
  `new=1` query param (inside `Suspense`, as `/jobs` does) to open the create modal, and
  clears the param with `router.replace("/calendar")` on close. The header "New entry"
  button was removed so the action lives only in the nav submenu.
- The month grid is a semantic `<table>` with a visually hidden `<caption>`, `<th scope="col">`
  weekday headers, and entry buttons whose accessible name carries title, status and date.
  Filters and modal selects have visible `<label htmlFor>`; inputs come from `Input`; the
  modal reuses the shared focus-trapped `Modal`. Only semantic colour tokens are used.

## Frontend on :6969

- Since the lightweight cleanup (Step 5) the live UI is the `ragseo-platform-frontend-1`
  container, mapped `6969:3000`, built from the consolidated `main` checkout with
  `NEXT_PUBLIC_API_URL=http://192.168.0.19:8000` baked into the client bundle. The host
  `next dev -H 0.0.0.0 -p 6969` process and the old `:3000` mapping are retired.
- Never start a host `next dev` on the same port while the compose frontend is running,
  and never run `npm run build` in the source tree while a dev server uses that `.next`
  directory — Next 14 corrupts the chunk manifest (blank/"0" page, `Cannot find module
  './NNN.js'`, `/login` 500).
- Frontend code changes now deploy with `docker compose -f docker-compose.yml up -d --build
  frontend`; the API/browser split and CORS allow `http://192.168.0.19:6969`.
- Embedding provider stays `ollama` by explicit decision (2026-11-26): semantic doctrine
  search is retained. Keyword search also verified through `/api/docs/search`.

## Branding

- User-facing product name is **Odin: SEO Engine**: sidebar, login, page metadata,
  docs description, README/LICENSE/REQUIREMENTS/plan headings.
- Logo is vendored locally at `frontend/public/odin-seo-engine-logo.svg` (source:
  `https://cdn.worldvectorlogo.com/logos/phoenix.svg`). The same file is used as
  `src/app/icon.svg`, with `src/app/apple-icon.png` generated from it. Both brand
  marks are decorative (`alt=""`, `aria-hidden`) because adjacent text names the product.
- Deliberately **not** renamed: `===RAGSEO_META===` / `===RAGSEO_CONTENT===` delimiters,
  DB/user names, filesystem paths, Docker image tags, SSH key names, package names and
  the `ragseo-theme` localStorage key. These are machine contracts; changing them would
  break ingestion, auth, deployment or saved theme preferences.

## Verification commands

```
cd frontend && npm run build
cd frontend && npm run lint
```
