# Visby.AI programmatic data extraction (2026)

## 1. What Visby provides, and what is actually exposed

### Takeaway
Visby provides AI-visibility scores, prompt-level mention tracking, citations, competitor/share-of-voice benchmarks, and AI-referral traffic/revenue attribution. Public documentation exposes these mainly as dashboard views, a small MCP tool set, Prompt Visibility CSV export, Report Builder PDF export, and summary emails; there is no documented public REST API or bulk raw-data export.

### Cited Findings
- Visby markets tracking across ChatGPT, Claude, Gemini, and Google AI Overviews, with visibility scores, citations, trends, prompts that trigger mentions, competitor share of voice, and AI traffic/revenue attribution to ChatGPT, Gemini, Claude, Perplexity, and Copilot — [Visby homepage](https://visby.ai/); [Visby features](https://visby.ai/features).
- Paid plans are priced from $79/month; every plan includes three AI engines of choice from ChatGPT, Claude, Gemini, and AI Overviews, plus competitor tracking and citation analytics, funnel tracking, GSC/GA4/Bing/Shopify integrations, and MCP access — [Visby pricing](https://visby.ai/pricing).
- The marketing site says “4 AI engines in one dashboard” while the pricing FAQ says every plan includes three engines of choice; these statements conflict and should be verified in the account — [Visby homepage](https://visby.ai/); [Visby pricing](https://visby.ai/pricing).
- Official MCP documentation says Visby can return workspaces/projects, visibility across ChatGPT/Claude/Gemini/Google AI Overview, tracked prompts, AI traffic/page views/purchase metrics from ChatGPT/Gemini/Claude/Perplexity/Copilot, and GSC clicks/impressions/queries/pages when those integrations are connected — [Visby MCP docs](https://docs.visby.ai/README.md).
- Google AI Overview became a trackable engine on 2026-08-06; a Citations page was added 2026-05-08; prompt import by CSV and bulk prompt archiving were added in June/September 2026 — [Visby changelog](https://visby.ai/changelog).
- Perplexity tracking remains “Under Review” on the public roadmap, while Perplexity appears in Visby’s traffic-attribution surfaces; this suggests visibility tracking and traffic attribution are different data families — [Visby roadmap](https://visby.ai/roadmap); [Visby MCP docs](https://docs.visby.ai/README.md).
- Visby’s own measurement guide defines mention rate, share of voice, citation rate, source share, average position, rank-one rate, and sentiment, and states that mention, citation, and recommendation must be counted separately — [How to Measure AI Visibility and Share of Voice in 2026](https://visby.ai/blogs/how-to-measure-ai-visibility).
- A hands-on third-party review reports prompt-level views of actual ChatGPT/Gemini/Claude responses, cited sources, funnel stages, competitor share of voice, and a report builder that can export PDF; it also reports a 30-day refresh and beta-stage reporting — [StackVerdict Visby AI review, updated 2026-08-30](https://www.stackverdict.org/ai-reviews/visby-ai-review/).

### Inferences
- Treat “AI visibility score,” “mention rate,” “citation rate,” and “share of voice” as distinct, vendor-computed signals rather than interchangeable metrics; Visby itself says there is no industry-standard score formula and that scores from different tools are not comparable — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
- Treat Perplexity and Copilot primarily as referral-traffic sources unless a future account confirms them as tracked prompt engines; the official roadmap still lists Perplexity tracking as under review — [Visby roadmap](https://visby.ai/roadmap); [Visby MCP docs](https://docs.visby.ai/README.md).
- The highest-fidelity data (full answer text, ordered brand mentions, cited URLs, model version) is described in Visby’s methodology guidance but is not documented as available in any public export or API; assume only summarized/table data is programmatically available until verified in the app — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility); [Visby MCP docs](https://docs.visby.ai/README.md).
- Recommended production hierarchy: (1) official CSV from Prompt Visibility tables for detail, (2) official MCP for sanctioned summary reads, (3) PDF/summary emails for human reporting only, (4) browser automation only for downloading official exports with an authenticated human session and written permission, and (5) no reverse-engineered private endpoints — [Visby changelog](https://visby.ai/changelog); [Visby MCP docs](https://docs.visby.ai/README.md).

### Gaps
- Exact Prompt Visibility CSV column names, delimiters, date formats, and whether citation rows or full answer text are included were not publicly documented and require a logged-in account check — [Visby changelog](https://visby.ai/changelog).
- No public document states the visibility-score formula, model-version field, run count per prompt, or whether historical raw runs can be exported — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
- No public document confirms whether dashboard/share links exist for read-only external access — [Visby sitemap](https://visby.ai/sitemap_en-US.xml).

## 2. Public API status in 2026

### Takeaway
I found no evidence of a public REST API in 2026. The only documented programmatic interface is a remote MCP server using OAuth, with five listed tools and no published request/response schemas, rate limits, quotas, or bulk/history endpoints.

### Cited Findings
- The public sitemap contains marketing, blog, legal, and report pages but no API-reference or developer-docs page; `https://visby.ai/api` and `https://api.visby.ai` returned 404 when checked — [Visby sitemap](https://visby.ai/sitemap_en-US.xml); [visby.ai/api](https://visby.ai/api); [api.visby.ai](https://api.visby.ai).
- `docs.visby.ai` is explicitly titled “Visby MCP Docs,” not a REST API reference; its only documented server URL is `https://mcp.visby.ai/mcp` — [Visby MCP docs root](https://docs.visby.ai); [Visby MCP README](https://docs.visby.ai/README.md).
- MCP authentication is OAuth; the authorization screen requests “Access Visby MCP tools,” and clients can set each tool permission to always allow, ask each time, or deny — [Visby MCP README](https://docs.visby.ai/README.md).
- The documented MCP tools are: List workspaces, List projects, Get project, List prompts, Get visibility summary — [Visby MCP README](https://docs.visby.ai/README.md); [Visby MCP setup guide](https://visby.ai/blogs/visby-mcp-is-live-step-by-step-setup-guide).
- MCP server access is included on Starter, Growth, and Enterprise plans; no separate API tier is documented — [Visby pricing](https://visby.ai/pricing).
- ChatGPT custom MCP connectors require a paid ChatGPT plan (Plus/Pro/Business/Enterprise/Edu) and Developer mode; Gemini requires Gemini CLI rather than the web app; Copilot uses a remote HTTP MCP server in VS Code — [Visby MCP README](https://docs.visby.ai/README.md).
- Public pricing quotas are: Starter 1 domain, 15 prompts, 45 AI answers analyzed/month; Growth 3 domains, 90 prompts, 270 answers; Enterprise 5+ domains, 250+ prompts, 750+ answers. One “AI answer analyzed” is one tracked-prompt run on one engine, analyzed for mentions, position, sentiment, and competitors — [Visby pricing](https://visby.ai/pricing).
- No endpoint paths beyond the MCP server URL, no auth-token lifetime, no JSON schema, no rate limit, and no MCP-specific quota are published in the docs — [Visby MCP README](https://docs.visby.ai/README.md).

### Inferences
- Do not invent Visby REST endpoint names, API-key headers, or quota figures; the only defensible implementation is against documented MCP tools or user-downloadable exports until Visby publishes otherwise — [Visby MCP README](https://docs.visby.ai/README.md); [Visby sitemap](https://visby.ai/sitemap_en-US.xml).
- MCP is suitable for lightweight, sanctioned reads (workspace/project/prompt lists and visibility summary) but is not documented as a bulk historical data pipeline; CSV remains the better source for prompt-level tables — [Visby MCP README](https://docs.visby.ai/README.md); [Visby changelog](https://visby.ai/changelog).
- Contact `support@visby.ai` to request a REST API, scheduled CSV export, webhook, written automation permission, and data-retention terms before productionizing any browser automation — [Visby homepage contact](https://visby.ai/); [Visby terms](https://visby.ai/legal/terms-of-service).

### Gaps
- Whether an undocumented private API exists is unknown and should not be assumed; no public evidence was found — [Visby sitemap](https://visby.ai/sitemap_en-US.xml); [Visby MCP README](https://docs.visby.ai/README.md).
- MCP tool arguments, response JSON shape, pagination, error codes, token refresh behavior, and historical date-range parameters are undocumented — [Visby MCP README](https://docs.visby.ai/README.md).
- API pricing/tier requirements beyond “MCP included on all plans” are undocumented — [Visby pricing](https://visby.ai/pricing).

## 3. Official exports, browser automation, and ToS caveats

### Takeaway
Official machine-readable export evidence is limited to CSV on Prompt Visibility tables; Report Builder supports PDF, and monthly summary emails exist. No scheduled CSV, webhook, or public dashboard-share API is documented. Browser automation should be a last-mile downloader for official exports on an owned account, with explicit permission and conservative behavior.

### Cited Findings
- CSV export was added to Prompt Visibility tables on 2026-04-17, and CSV prompt import was added on 2026-06-22 — [Visby changelog](https://visby.ai/changelog).
- Report Builder was added on 2026-03-31 with PDF download; GA4 traffic data and a Traffic page were added to the Full Template on 2026-04-10 — [Visby changelog](https://visby.ai/changelog).
- Monthly summary emails exist, with Google AI Overview metrics added on 2026-08-11 — [Visby changelog](https://visby.ai/changelog).
- A third-party hands-on review confirms PDF export from Report Builder but describes the builder as beta and missing competitor/GA/GSC widgets at the time of testing — [StackVerdict review](https://www.stackverdict.org/ai-reviews/visby-ai-review/).
- Visby’s Terms say all content and technology in the platform, including code, design, algorithms, and branding, are owned by Adsby B.V. and may not be copied, modified, or redistributed without written permission; Visby may change, suspend, or discontinue features at any time — [Visby Terms of Service, §§7 and 9](https://visby.ai/legal/terms-of-service).
- The Terms make users responsible for the accuracy and legality of domains and third-party data connections, and allow suspension or termination for violations or use that harms the service — [Visby Terms of Service, §§3 and 8](https://visby.ai/legal/terms-of-service).
- `robots.txt` currently says `User-agent: * / Allow: /`; this is not a license to scrape private/authenticated app data and may change — [visby.ai/robots.txt](https://visby.ai/robots.txt).
- 2FA was added on 2026-10-26, so automation must not attempt to bypass human authentication or security controls — [Visby changelog](https://visby.ai/changelog).

### Inferences
- Preferred browser-automation pattern: a Celery job with Playwright using a human-approved persistent browser profile/session, navigating only the logged-in account, clicking the official CSV export control on Prompt Visibility, saving the downloaded file to the existing upload folder, and handing it to the hash-deduped importer; do not call hidden XHR/GraphQL endpoints or scrape rendered text — [Visby changelog](https://visby.ai/changelog); [local importer](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/external_ingest.py).
- Keep automation read-only, low-frequency, single-tenant, and abort on CAPTCHA/2FA/session-expiry; alert a human instead of retrying aggressively — [Visby Terms of Service](https://visby.ai/legal/terms-of-service); [Visby changelog](https://visby.ai/changelog).
- Store the downloaded CSV as a user-owned export artifact with provenance and hash; do not redistribute Visby UI or derived raw datasets outside the licensed platform without written permission — [Visby Terms of Service](https://visby.ai/legal/terms-of-service).
- PDF and email outputs are useful for audit/reporting but should not be primary ingestion inputs because they are not structured row data — [Visby changelog](https://visby.ai/changelog); [StackVerdict review](https://www.stackverdict.org/ai-reviews/visby-ai-review/).

### Gaps
- No official documentation of scheduled CSV export, export API, webhooks, or shareable dashboard links was found — [Visby sitemap](https://visby.ai/sitemap_en-US.xml); [Visby MCP README](https://docs.visby.ai/README.md).
- It is not public whether automated downloading via browser tooling is permitted; written confirmation from Visby is required before production use — [Visby Terms of Service](https://visby.ai/legal/terms-of-service).
- Logged-in CSV column layout and file naming were not verifiable from public sources — [Visby changelog](https://visby.ai/changelog).

## 4. Volatility, model coverage, and snapshot strategy

### Takeaway
AI answers are inherently volatile; Visby itself recommends measuring rates over repeated runs and keeping prompt/competitor sets stable. Public docs do not state a numeric refresh SLA; a hands-on reviewer reports 30-day refresh. Store append-only snapshots with set versions and sample counts.

### Cited Findings
- Visby’s measurement guide says an identical question can produce a different answer almost every time, that single observations are misleading, and that teams should use fixed prompt sets, repeated runs, and trend rates rather than snapshots — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
- The same guide recommends daily or weekly runs, 2–4 weeks of baseline collection, stable location/language/account settings, storing response text, brand order, cited URLs, and model version, and not changing prompt or competitor lists mid-stream — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
- The guide warns that AI visibility scores are vendor-specific, that there is no industry-standard formula, and that small changes can be noise; it suggests believing a change only if it holds across two periods or several models — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
- A hands-on third-party review reports Visby’s prompt data refreshes every 30 days and calls this its biggest practical constraint; this conflicts with the guide’s general recommendation and is not confirmed by a public Visby SLA — [StackVerdict review](https://www.stackverdict.org/ai-reviews/visby-ai-review/).
- Changelog evidence shows active change: visibility-score calculation changed on 2026-01-12 and a zero-score bug was fixed on 2026-03-19 for responses generated after that date — [Visby changelog](https://visby.ai/changelog).
- Changelog evidence also shows insight scores re-scanned at regular intervals, prompt update timing shown on prompt result pages, and monthly summary emails — [Visby changelog](https://visby.ai/changelog).
- Coverage is changing: Google AI Overview added 2026-08-06, Category Temperature added 2026-10-21 with a repeat run one month later, and Google AI Mode/Perplexity tracking remain under review — [Visby changelog](https://visby.ai/changelog); [Visby roadmap](https://visby.ai/roadmap).
- Visby reports 250+ teams and first GEO tasks in about 30 minutes, but these are marketing claims, not data-freshness guarantees — [Visby homepage](https://visby.ai/).

### Inferences
- Model prompt tracking vs traffic attribution must be stored separately: official docs list ChatGPT/Claude/Gemini/AI Overview as visibility engines, while traffic includes Perplexity/Copilot — [Visby MCP docs](https://docs.visby.ai/README.md); [Visby roadmap](https://visby.ai/roadmap).
- Every Visby import should create a new immutable snapshot row rather than overwrite history; include `observed_at`, `ingested_at`, `prompt_set_version`, `competitor_set_version`, `engine`, `locale`, `sample_size`, `answers_analyzed`, and `source_file_hash` — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility); [local external_exports pattern](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/models/external.py).
- Score comparisons must be versioned by vendor methodology; a score change caused by Visby’s 2026-03-19 fix or 2026-01-12 calculation change is not a real visibility change — [Visby changelog](https://visby.ai/changelog).
- Treat missing data as `NULL`, not zero; zero is a measured absence only when the snapshot contains an explicit zero and a non-zero sample size — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
- Schedule import checks weekly but expect new prompt-level data at a slower cadence until the account confirms otherwise; do not present daily Visby deltas as independent daily samples — [StackVerdict review](https://www.stackverdict.org/ai-reviews/visby-ai-review/).

### Gaps
- No public numeric refresh SLA, sampling algorithm, confidence interval, model-version field, location setting, or language default is documented — [Visby MCP README](https://docs.visby.ai/README.md); [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
- Whether historical runs can be re-pulled/backfilled is unknown — [Visby MCP README](https://docs.visby.ai/README.md).

## 5. Reconciliation with `ai_overview_impressions` and GSC data

### Takeaway
Do not write Visby data into `ai_overview_impressions` or `search_console_daily`. Visby is sampled/model-generated visibility; GSC AI Overview impressions and GSC search metrics are first-party observed demand; AI referral sessions are behavioral traffic. Keep them in separate facts and join only in a curated presentation layer with explicit provenance and units.

### Cited Findings
- Existing `ai_overview_impressions` has `export_id`, `domain`, `dim_type`, `key`, `day`, and `impressions`, i.e. first-party GSC-style daily/dimension impressions — [local model](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/models/external.py).
- The existing importer parses AI Overview zips with chart/pages/countries/devices files into `dim_type` values `chart`, `pages`, `countries`, and `devices`, using `Date` for chart rows — [local importer](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/external_ingest.py).
- GSC daily data is stored separately as `search_console_daily` with clicks, impressions, CTR, and position — [local model](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/models/external.py).
- `external_exports` records `source_type`, domain, brand, file name, SHA-256 `file_hash`, period, export time, row count, status, and error; re-imports are hash-deduped — [local model](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/models/external.py); [local importer docstring](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/external_ingest.py).
- Visby’s own guide distinguishes GSC generative-AI impressions, Bing AI Performance citations, and GA4 referral sessions from sampled prompt visibility, and recommends layering first-party data on top rather than treating them as the same signal — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
- Visby’s documented MCP can return GSC clicks/impressions/queries/pages and AI traffic/page views/purchase metrics, but those are repackaged third-party/first-party signals and should retain their original source semantics — [Visby MCP docs](https://docs.visby.ai/README.md).
- Visby warns that prompt sets and competitor sets change trend lines and that vendor scores are not comparable across tools — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).

### Inferences
- Add a `metric_dictionary` (or `signal_definition`) table with `source`, `signal_family`, `unit`, `grain`, `denominator`, `collection_method`, `engine_or_surface`, and `confidence`; classify at least `visby_simulated_visibility`, `gsc_ai_overview_impressions`, `gsc_search_metrics`, and `ga4_ai_referral_traffic` — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility); [local model](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/models/external.py).
- Use a read-only fusion view such as `visibility_fusion_daily(domain, day, engine_or_surface, key_type, key, visby_mention_rate, visby_citation_rate, visby_share_of_voice, gsc_ai_overview_impressions, ai_referral_sessions, sample_size, source_export_ids)`; never collapse these into one `impressions` column — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility); [local importer](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/external_ingest.py).
- Keep `google_ai_overview` (Google SERP surface) distinct from `gemini` (assistant model) and from `chatgpt`/`claude`; Perplexity/Copilot traffic rows must not be interpreted as visibility scores — [Visby homepage](https://visby.ai/); [Visby MCP docs](https://docs.visby.ai/README.md); [Visby roadmap](https://visby.ai/roadmap).
- Do not equate GSC queries with Visby prompts. If a relationship is useful, add a curated `prompt_query_link` table with confidence and human approval; otherwise display side-by-side only — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
- When Visby MCP supplies GSC or GA4 data, write it to the Visby-provenance tables or to existing GSC tables only with `source_type='visby_gsc_proxy'` and a raw-payload hash; never overwrite a first-party GSC export with a vendor-repackaged value — [local external_exports pattern](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/models/external.py).
- Show confidence bands or at least `answers_analyzed` beside Visby rates; show GSC impression volume beside GSC-derived rates — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).

### Gaps
- No documented mapping exists between Visby visibility score and GSC AI Overview impressions, so any conversion would be invented and must not be attempted — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
- No stable cross-source key exists for prompt-to-query or citation-to-page joins beyond manual curation — [Visby MCP docs](https://docs.visby.ai/README.md).

## 6. Concrete build plan for the existing stack

### Takeaway
Implement a two-track, append-only ingestion pipeline: official CSV as the authoritative detailed source and MCP as a sanctioned summary source. Reuse the existing `external_exports` hash-dedupe pattern, add Visby-specific fact tables, schedule Celery imports conservatively, and render separated signals in Next.js.

### Cited Findings
- The existing importer accepts a folder of messy exports, classifies files, parses in memory, and bulk-inserts rows under an `external_exports` registry keyed by SHA-256, with one transaction per file — [local importer](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/external_ingest.py).
- Weekly market-data import is exposed via `POST /api/ingest/external` and can also auto-run on first boot via `RUN_EXTERNAL=1`; users can upload through `/exports` — [weekly import prompt](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/WEEKLY_GSC_IMPORT_PROMPT.md).
- Celery is configured with Redis broker/backend and a `beat_schedule`; tasks use explicit registered names such as `doctrine.reconcile` and `pipeline.sweep_stale` — [local Celery config](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/celery_app.py); [local tasks](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/tasks.py).
- Frontend already consumes learning snapshots such as `ai_overview_impressions` in Next.js pages — [local frontend type](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/frontend/src/types/learning.ts); [local learning page](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/frontend/src/app/learning/page.tsx).
- Vendor constraints for the adapter are: CSV only on Prompt Visibility tables, OAuth MCP with five tools, all plans include MCP, no public REST API, and ToS restrictions on copying/redistributing platform content — [Visby changelog](https://visby.ai/changelog); [Visby MCP README](https://docs.visby.ai/README.md); [Visby terms](https://visby.ai/legal/terms-of-service).

### Inferences
The following is a design recommendation based on the cited local patterns and vendor constraints, not a claim about Visby internals.

1. **Validation gate (before code).** Create or use a paid Visby account; confirm which three engines are enabled; export the Prompt Visibility CSV and record exact columns; test the five MCP tools through an approved client; email `support@visby.ai` for written confirmation of automated download, data retention, and any REST/scheduled-export option. Do not proceed past read-only manual validation without permission — [Visby pricing](https://visby.ai/pricing); [Visby MCP README](https://docs.visby.ai/README.md); [Visby terms](https://visby.ai/legal/terms-of-service).
2. **Alembic migration `0012_visby_snapshots.py`.** Add enums/fields for `source_kind` (`prompt_csv`, `mcp_summary`, `report_pdf`), `signal_family`, `engine_role`, and `metric_unit`. Reuse `external_exports` with `source_type` values `visby_prompt_csv` and `visby_mcp_snapshot`, keeping `file_hash` as the idempotency key — [local external model](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/models/external.py).
3. **Core tables to add** (all with `export_id` FK to `external_exports`, `ON DELETE CASCADE`, and append-only inserts):
   - `visby_projects`: `workspace_id`, `project_id`, `domain`, `brand`, enabled engines, language, location, engine_set_version.
   - `visby_prompt_set_versions`: `project_id`, `version`, `activated_at`, `checksum`, `archived_prompt_count`.
   - `visby_prompts`: `prompt_id`, `text`, `funnel_stage`, `tags`, `is_branded`, `language`, `location`, `prompt_set_version`, `first_seen_at`, `archived_at`.
   - `visby_observations`: `project_id`, `prompt_id`, `engine`, `observed_at`, `run_index`, `visibility_score`, `mentioned`, `mention_count`, `position`, `sentiment`, `intent`, `answers_analyzed`, `answer_text_hash`, `model_version_hint`, `source_kind`.
   - `visby_brand_mentions`: `observation_id`, `brand_name`, `is_own_brand`, `mention_position`, `sentiment`.
   - `visby_citations`: `observation_id`, `cited_url`, `cited_domain`, `is_own_domain`, `citation_position`, `source_title`.
   - `visby_competitor_benchmarks`: `project_id`, `snapshot_id`, `engine`, `funnel_stage`, `competitor_id`, `share_of_voice`, `mention_rate`, `avg_position`, `visibility_score`, `competitor_set_version`.
   - `visby_traffic_daily`: `project_id`, `domain`, `source_engine`, `day`, `sessions`, `page_views`, `conversions`, `revenue`, `engagement_seconds`.
   - `visby_metric_dictionary`: `metric_code`, `signal_family`, `source`, `unit`, `grain`, `denominator`, `collection_method`, `caveat`.
   - Unique constraints: `(export_id, project_id, prompt_id, engine, observed_at, run_index)` for observations; `(export_id, domain, source_engine, day)` for traffic; `(export_id, metric_code)` for dictionary rows. These mirror the existing export-scoped idempotency model — [local importer](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/external_ingest.py).
4. **FastAPI ingestion adapter.** Add `POST /api/ingest/visby` accepting an uploaded CSV file plus multipart metadata (`domain`, `project_id`, `engine_set`, `observed_at`, `prompt_set_version`) and `POST /api/ingest/visby/mcp-snapshot` accepting a normalized JSON snapshot. Both should: compute SHA-256, skip duplicate hashes, write raw payload to the upload folder, validate header/schema strictly, insert rows in one transaction, update `row_count/status/error`, and return `{imported, skipped, errors}`. Follow the existing `/api/ingest/external` contract — [weekly import prompt](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/WEEKLY_GSC_IMPORT_PROMPT.md); [local importer](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/external_ingest.py).
5. **Normalizer/service layer.** Create `backend/app/services/visby_ingest.py` with pure functions: `parse_prompt_csv()`, `normalize_mcp_snapshot()`, `detect_prompt_set_change()`, `validate_engine_role()`, and `build_external_export_meta()`. Unknown columns/engines should fail loudly rather than be silently coerced; this protects against Visby schema changes — [Visby changelog](https://visby.ai/changelog).
6. **Celery worker and beat entry.** Register `visby.sync` with an explicit task name in `app/tasks.py` and add a weekly beat entry in `app/celery_app.py` (e.g. Monday 07:00 UTC). The task should: acquire a Redis lock, check consent/session validity, attempt official CSV download via Playwright or MCP summary sync, hash-dedupe, call the ingestion service, release the lock, and alert on CAPTCHA/2FA/auth failure. Use existing `acks_late` and worker-lost settings — [local Celery config](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/celery_app.py); [local tasks](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/tasks.py).
7. **Browser automation fallback details.** Store a human-approved Playwright storage state in an encrypted secret, navigate only to the Prompt Visibility page, click the visible CSV export control, save the browser download, and never call discovered network endpoints directly. Rate-limit to one run per week, abort on security challenges, and log only non-sensitive metadata — [Visby changelog](https://visby.ai/changelog); [Visby terms](https://visby.ai/legal/terms-of-service).
8. **Read models and API.** Add FastAPI endpoints `GET /api/visby/snapshots`, `/api/visby/prompts/{id}/trend`, `/api/visby/competitors`, `/api/visby/citations`, and `/api/visby/fusion/daily`. Each response must include `source_export_id`, `source_kind`, `observed_at`, `answers_analyzed`, and `engine_set_version` — [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility); [local external model](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/models/external.py).
9. **Fusion view.** Create `visibility_fusion_daily` as a view, not a materialized merged fact, joining by `domain + day + engine_or_surface + key`. Keep `NULL` vs `0` semantics explicit; show GSC AI Overview impressions and Visby mention rate side by side rather than summing them — [local AI Overview parser](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/external_ingest.py); [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
10. **Next.js UI.** Add an “AI Visibility” tab with source badges (`Visby sampled | GSC observed | GA4 referral`), engine chips, prompt-set/competitor-set version selectors, trend charts with sample-size tooltips, and a “methodology changed” marker when Visby’s score version changes — [Visby changelog](https://visby.ai/changelog); [local frontend pattern](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/frontend/src/app/learning/page.tsx).
11. **Tests and monitoring.** Add tests for hash idempotency, duplicate rerun, unknown engine, changed CSV header, prompt archive handling, null-vs-zero, Perplexity-as-traffic-only, and score-version flagging. Track freshness with `last_successful_visby_snapshot_at` and expected cadence; do not alert on missing daily data until the observed refresh cadence is known — [StackVerdict review](https://www.stackverdict.org/ai-reviews/visby-ai-review/); [Visby measurement guide](https://visby.ai/blogs/how-to-measure-ai-visibility).
12. **Rollout.** Phase 1 manual CSV import only; Phase 2 MCP summary sync; Phase 3 permissioned browser downloader; Phase 4 UI fusion. Keep a kill switch so a ToS or UI change can disable collection without deleting historical snapshots — [Visby terms](https://visby.ai/legal/terms-of-service).

### Gaps
- Build estimates depend on the actual CSV layout and MCP payloads, which require account access; do not hard-code mappings until validated — [Visby changelog](https://visby.ai/changelog); [Visby MCP README](https://docs.visby.ai/README.md).
- Written permission for automated download and long-term storage is not publicly documented — [Visby terms](https://visby.ai/legal/terms-of-service).
- No public API means future breakage risk is high; maintain versioned adapters and a fallback to manual CSV upload — [Visby sitemap](https://visby.ai/sitemap_en-US.xml); [Visby MCP README](https://docs.visby.ai/README.md).
