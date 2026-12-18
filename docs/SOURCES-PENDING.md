# Data sources — pending review and resolution paths

> **Superseded in part (2026-12-18):** DataForSEO is now live, Visby MCP is fixed
> (dedicated dev/prod OAuth clients, refresh-with-`resource` + token write-back),
> GSC MMGG is live via `sc-domain:`, and prod's Anthropic key was replaced with the
> valid dev key. See the Dec 2026 section at the top of `memory.md` for current
> state; the account-action items below (Ahrefs key, AlsoAsked Pro, Ubersuggest
> subscription) remain open.

**Date:** 2026-12-16
**Scope:** every external data source in the platform, its live state on dev + prod,
what is blocking it, and the exact steps to close each gap. Verified against code
(`backend/app/config.py`, `backend/app/services/*_client.py`, readiness/status
functions), the live dev stack, and the prod VPS after the 2026-12-16 config fix.

## State of all sources

| Source | Dev | Prod (VPS) | Blocking item |
|---|---|---|---|
| GSC (Google Search Console) | ✅ enabled + configured | ✅ enabled + configured | MMGG property not yet added (see P3) |
| GA4 | ✅ enabled + configured | ✅ enabled + configured | none |
| SERP (Google Drive exports) | ✅ enabled + configured | ✅ enabled + configured (fixed 2026-12-16: prod compose now passes `SERP_*`) | none |
| Visby (MCP) | ✅ enabled + configured + OAuth token | ✅ enabled + configured + OAuth token | none |
| Ahrefs | ✅ enabled + configured | ✅ enabled + configured | optional sub-items (see P4) |
| Serper.dev | ✅ enabled/approved/configured | ✅ enabled/approved/configured | none |
| AlsoAsked | ✅ enabled + configured | ✅ enabled + configured | none |
| **DataForSEO** | ❌ disabled, no credentials | ❌ disabled, no credentials | **P1 — account + API credentials never existed** |
| **Ubersuggest** | ❌ disabled, no MCP URL/token | ❌ disabled, no MCP URL/token | **P2 — subscription + one-time human OAuth consent** |
| ATP | retired (historical rows only) | retired | none — intentional |

Evidence (dev, 2026-12-16): `source_enabled()` true for gsc/ga4/serp/visby/ahrefs/
serper/alsoasked; `dataforseo_readiness` →
`(False, "DataForSEO is disabled (DATAFORSEO_ENABLED=false).")`;
`UbersuggestMcpClient.ready == False, mcp_url_set == False`.
Credentials for P1/P2 were searched across every `.env` on the dev machine and
the repo — none exist anywhere.

---

## P1 — DataForSEO (recommended primary path)

**Why:** DataForSEO already replaces Ubersuggest in this codebase for keyword
volume, monthly history, CPC, competition, difficulty and ranked keywords
(`config.py:149-154`). The client, spend ceiling ($1.00/refresh hard cap),
report storage and UI are complete and tested. Only credentials are missing.

**Readiness gate** (`dataforseo_client.py:55-63`): `SEO_SOURCES_ENABLED=true` +
`DATAFORSEO_ENABLED=true` + `DATAFORSEO_LOGIN` + `DATAFORSEO_PASSWORD` non-empty.

**Resolution path (human, ~10 minutes, then fully automated):**

1. Register at <https://app.dataforseo.com/register> ("Try for free").
2. Top up the balance — pay-as-you-go, **$50 minimum top-up, balance never
   expires** (per <https://dataforseo.com/pricing>, fetched 2026-12-16).
   Keywords Data starts at $0.0012/task; a normal refresh of the 3 brand
   domains is far below the $1.00/refresh cap configured in the app.
3. Copy the **API login** and **API password** from
   <https://app.dataforseo.com/api-access> — these are *not* the account
   email/password (`.env.example:82-85`).
4. Set in `.env` on **both** dev and prod:
   ```
   DATAFORSEO_ENABLED=true
   DATAFORSEO_LOGIN=<api login>
   DATAFORSEO_PASSWORD=<api password>
   # already defaulted correctly, no change needed:
   # DATAFORSEO_DOMAINS=mastershield.com,kleangutter.com,micromeshgutterguards.com
   # DATAFORSEO_MAX_COST_PER_REFRESH=1.0
   ```
5. Recreate backend + workers (`docker compose up -d` / prod equivalent),
   then an admin clicks **Pull new data** on `/reporting/dataforseo`.
   The first pull verifies the credentials end-to-end (a 40100-series auth
   error surfaces as "rejected the credentials" in the UI).
6. Hand the two values to whoever maintains the app and they will be placed
   in both `.env` files — never commit them (`.env` is gitignored).

**Cost exposure:** bounded twice — account balance ($50 prepaid) and the
app-side $1.00-per-refresh ceiling. Do not raise the cap without need.

## P2 — Ubersuggest (optional; code gap fixed 2026-12-16)

**Why optional:** DataForSEO (P1) covers the same keyword-estimate data.
Ubersuggest only adds value if a subscription already exists or its specific
estimates are wanted. Its CSV-upload path also works without MCP.

**What was broken in code (now fixed):** production built
`UbersuggestMcpClient()` with no token provider, so every MCP call sent
`Authorization: Bearer ` (empty) and could never authenticate against the
OAuth-protected endpoint. Fixed by mirroring the proven Visby pattern:

- `backend/app/services/ubersuggest_oauth.py` — runtime token provider
  (reads `/app/secrets/ubersuggest-oauth.json`, refresh-grant, in-memory cache)
- `backend/scripts/ubersuggest_oauth.py` — one-time consent script
  (dynamic client registration + PKCE S256 + authorization code, per the
  server's published OAuth metadata)
- `ubersuggest_sync.sync_mcp_report` now wires the provider
- `UBERSUGGEST_OAUTH_TOKEN_FILE` added to both compose files + env examples,
  and `UBERSUGGEST_MCP_URL` preset to the canonical endpoint
- Tests: `tests/test_ubersuggest_oauth.py` (mirrors the Visby suite) — green

**Live endpoint verified 2026-12-16:** `POST https://ubersuggest-mcp.neilpatelapi.com/mcp`
returns `401 invalid_token / Missing Authorization header` with
`resource_metadata` pointing at published OAuth metadata
(authorization/token/registration endpoints, PKCE S256, code+refresh grants,
public client `token_endpoint_auth_method=none`). Step 1 of the script
(dynamic registration + consent URL) was executed successfully against the
live server.

**Resolution path (requires a paid Ubersuggest subscription + a human browser):**

1. Subscribe to Ubersuggest (app quotas assumed by config: Individual plan,
   150 daily searches / 250 monthly credits — `config.py:144-145,148`).
2. Generate the consent URL (dev machine, from repo root):
   ```bash
   docker compose run --rm -v "$PWD/secrets:/app/secrets" backend \
     python scripts/ubersuggest_oauth.py --auth-url-only
   ```
3. Open the URL, log in to Ubersuggest, approve access, copy the `code=`
   value from the `http://localhost:8081/` redirect.
4. Exchange the code (same volume mount):
   ```bash
   docker compose run --rm -v "$PWD/secrets:/app/secrets" backend \
     python scripts/ubersuggest_oauth.py --code 'PASTE_CODE'
   ```
   This writes `/app/secrets/ubersuggest-oauth.json` (mode 0600). Copy the
   same file to the prod VPS `secrets/` (it is gitignored, like all secrets).
5. Set in `.env` on both machines:
   ```
   UBERSUGGEST_ENABLED=true
   UBERSUGGEST_TERMS_APPROVED=true
   UBERSUGGEST_MCP_URL=https://ubersuggest-mcp.neilpatelapi.com/mcp
   UBERSUGGEST_DOMAINS=mastershield.com,kleangutter.com,micromeshgutterguards.com
   ```
6. Recreate backend + workers, verify `/reporting/ubersuggest`, then queue
   an admin MCP report. The weekly `ubersuggest.domain_sweep` beat task then
   runs automatically (it already skips cleanly while not approved).

**Zero-subscription alternative:** skip MCP entirely and upload Ubersuggest
CSV exports via `POST /api/ubersuggest/csv` — needs only
`UBERSUGGEST_ENABLED=true` + `UBERSUGGEST_TERMS_APPROVED=true`.

## P3 — GSC: MMGG property (sub-gap on a connected source)

`GSC_PROPERTIES` on both machines lists only `https://mastershield.com/` and
`https://kleangutter.com/`. `micromeshgutterguards.com` page evidence currently
comes from the manually ingested GSC export (34 Page Map pages), not live sync.

**Path:** add/verify the property in Google Search Console, grant the OAuth
account access, append `https://micromeshgutterguards.com/` to
`GSC_PROPERTIES` in both `.env` files, recreate backend/workers, run a Page
Map sync from `/analysis`. Blocked only on Google-side property access —
no code change needed.

## P4 — Ahrefs sub-items (connected; optional tuning)

- `AHREFS_PAYG_ENABLED=false` — intentional: PAYG stays off and fails closed
  at the unit cap (`ahrefs_sync.py`). Enable only with a deliberate budget decision.
- `AHREFS_DOMAINS=mastershield.com,kleangutter.com` — MMGG not tracked.
  Append `micromeshgutterguards.com` if MMGG Ahrefs data is wanted.
- `AHREFS_REPORT_KEYWORDS` empty — the live report falls back to each
  domain's tracked keywords; set only to force specific keywords.

## P5 — ATP (no action)

Retired 2026-12-11, replaced by Serper.dev. Historical tables/models remain
read-compatible; no routes, scheduler or UI. Do not re-enable.

## Re-audit 2026-12-16 (later same day) — newly found breakage

Live checks were run against dev and prod (config-only status is not proof of
connectivity). GSC and GA4 were seeded + backfilled 28 days on prod and are
healthy. The remaining breakage:

- **Ahrefs — BROKEN (both machines):** key present but rejected.
  `GET /v3/subscription-info/limits-and-usage` → `401 ["Error","Unauthorized"]`;
  scheduled `rank_snapshot` runs failed `http_401` on 2026-12-07 and 2026-12-14;
  zero snapshots stored. Path: verify/replace the API key in the Ahrefs
  dashboard (Settings → API; confirm the plan includes API access), update
  `AHREFS_API_KEY` in both `.env` files, recreate backend/workers. No code change.
- **Visby — BROKEN (both machines):** OAuth refresh returns HTTP 400 —
  `VisbyRefreshError: human re-authorisation is required` (failed run
  2026-11-28; no successful sync since). Prod has 0 Visby projects/prompts.
  Path: re-run the one-time consent (`backend/scripts/visby_oauth.py` —
  `--auth-url-only`, approve in browser, `--code PASTE_CODE`), which rewrites
  `/app/secrets/visby-oauth.json`; copy to prod `secrets/`; the Monday
  07:00 `visby.project_sweep` then resumes.
- **AlsoAsked — BROKEN (plan, both machines):** live key is accepted
  (not 401) but search returns `402 insufficient_plan: upgrade to a Pro plan
  to access the live API`. Zero searches stored. Path: upgrade the AlsoAsked
  account to Pro (or use an `aa-sandbox-` key for sandbox-host testing).
  No code change.
- **SERP — verified WORKING:** Drive folder "Keyword Research" lists 216 files
  recursively; auth and folder access are healthy on dev (prod shares the
  credentials and folder id).
- **Serper.dev — verified WORKING:** live search completed on dev
  (2026-12-16, 8 results). No beat schedule exists for Serper/AlsoAsked/SERP —
  they are admin-triggered by design, so zero prod rows means "never queued
  yet", not broken.

## Decision needed from the account owner

1. **DataForSEO:** create the account + $50 top-up and provide the API
   login/password (P1). This is the recommended path and the only spend.
2. **Ubersuggest:** only if a subscription already exists — say so, and the
   OAuth consent steps (P2 steps 2–4) will be driven from here.
3. **GSC MMGG:** confirm Search Console property access (P3).
