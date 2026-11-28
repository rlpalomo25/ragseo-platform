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
- The main nav has four accordion groups: Writer, Calendar, Doctrine and Reporting. Old pages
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

## SEO source connectors (Phases 0–6)

Six sources are wired end to end but remain deliberately inert until credentials and
written approval are supplied. The authoritative plan is in
`/home/roberto/Documents/mmgg/RAGv2/ragseo-docs-archive/implementation_plan_seo_sources.md`.

### Non-negotiable rules

- Official APIs / MCP servers / paid CSV exports only. No scraping, browser automation,
  CAPTCHA or 2FA bypass, and no undocumented internal endpoints.
- Credentials and API keys live only in the backend (env + read-only `./secrets` mounts);
  the browser bundle never sees them.
- Every adapter has a kill switch (default off). Paid sources also require a separate
  written-approval flag: `AHREFS_MIRROR_APPROVED`, `ATP_STORAGE_APPROVED`,
  `UBERSUGGEST_TERMS_APPROVED`, `VISBY_STORAGE_APPROVED` — enforced by
  `Settings.source_approved()`.
- All observations are append-only and carry provenance (`provenance_source`,
  `import_method`, `capture_method`, `request_fingerprint`, `data_as_of`). A rerun of the
  same request is deduped via `source_runs`; a CSV re-import is deduped by file hash.
- Measured (GSC/GA4) and estimated (Ahrefs/ATP/Ubersuggest/Visby) numbers never mix:
  `v_measured_metrics` and `v_estimated_metrics` are the only curated read surfaces, and
  `metric_observations.signal_family` / `is_estimate` are immutable per source family.
- A missing vendor value stays `NULL`; it is never coerced to `0`. Provisional / sampled /
  thresholded data is flagged rather than silently treated as final.

### Storage and services

- Migrations `0013_source_foundations` → `0019_visby_snapshots` add the provenance ledger,
  source run/quota tables, GSC properties, GA4 connections, and per-vendor estimate tables.
  Single Alembic head: `0019_visby_snapshots`.
- `app/services/source_runs.py` owns the run ledger, request fingerprints and observation /
  quota writes; `source_limits.py` owns Redis-backed locks, rate limits and concurrency slots.
- `celery-beat` schedules the source sweeps. Paid-source beat entries no-op until their kill
  switch and approval flag are both on. **When changing migrations, rebuild worker and beat
  with `--build`** — they bake the Alembic script directory and do not mount `backend/alembic`,
  so a plain `up -d` can leave them on a stale image that cannot locate the new head.
- Admin UI lives in `frontend/src/components/ingest/Source{Csc,Ga4,Ahrefs,Atp,Ubersuggest,Visby}Card.tsx`
  and is mounted on `/ingest`. Every card shows enabled/approval state and the exact env
  flag needed to activate it; none can bypass the backend gate.
- Reporting (reader-facing) lives at `/reporting/<source>` with a placeholder per source;
  the GSC page renders `components/reporting/gsc/GscReport.tsx`. Its data comes from
  `GET /api/gsc/report`, available to any authenticated reader (not just admins), with
  `/api/gsc/report/properties` as the minimal picker feed. Admin sync controls stay on
  `/api/gsc/*` behind `require_admin`.

### Per-source boundaries

- **GSC** — exact `siteUrl` strings only, `webmasters.readonly`; explicit `type`, `rowLimit`,
  `startRow`, `dataState`; D-3 final, D-2/D-1 provisional. Detail rows are stored for drill-down
  but never summed into the KPI tiles. `GscClient.query()` is the one-day sync wrapper over
  `query_range()`; the latter takes optional `row_limit`/`max_pages` caps for top-N panels.
- **GSC reporting** — `services/gsc_report.py` fetches 30d/3mo/6mo on demand, stops at Pacific
  D-3 `dataState=final`, and appends each panel to `external_exports` as
  `source_type=search_console_report_api` with full provenance. A repeat request reuses the
  fingerprinted snapshot; `force=true` appends a new capture instead of overwriting. Days,
  Pages, Devices and totals use `webMultimodal`; Queries uses `web` because Google rejects
  query grouping for multimodal. Absent metrics stay `NULL` and render as `—`.
- **GSC Page Indexing** — the GSC UI's aggregate Page Indexing screen has no public API, so the
  second tab uses official per-URL `urlInspection.index.inspect` results for up to 25 top pages
  from the selected window plus official `sitemaps.list/get` declarations. `services/gsc_indexing.py`
  caches both as append-only `external_exports` (`gsc_url_inspection`, `gsc_sitemaps`,
  `gsc_indexing_top_pages`) with full provenance, `is_estimate=false` and `signal_family=measured`.
  Missing canonicals/verdicts/counts stay `NULL` (rendered `—`); a sitemap total is only shown when
  every contributing value is known. Core Vitals is deliberately absent: PageSpeed Insights needs
  its own API key and the user chose to skip it for now.
- **GA4** — numeric property IDs only, `BetaAnalyticsDataClient`, `analytics.readonly`,
  ≤5 concurrent requests/property, realtime isolated from history; key events are never
  auto-mapped to leads.
- **Ahrefs** — v3 endpoints only, keyset pagination, `max(50, row_cost × rows)` unit accounting
  with cache HIT = 0, monthly cap fail-closed with PAYG off; "Data by Ahrefs" attribution;
  no numeric spam score.
- **ATP** — scoped `atp_pk_live_` PAT and `/api/public/v1` only; raw beta fields preserved;
  completion requires `status=completed` plus a `snapshot`; 24h dedupe.
- **Ubersuggest** — 12 allowlisted MCP tools, no REST/internal endpoints; 401 triggers one
  token refresh + retry, 429/quota errors are not blindly retried, tool `isError` is recorded.
  150 daily searches / 250 monthly credits; hash-idempotent CSV with explicit header specs.
- **Visby** — official Prompt Visibility CSV + five documented MCP tools; versioned,
  append-only snapshots with prompt/competitor/methodology versions; Perplexity and Copilot
  are traffic-only sources. `visibility_fusion_daily` shows Visby estimates next to GSC facts
  side by side, never summed into one score.

## Verification commands

```
cd frontend && npm run build
cd frontend && npm run lint
```
