# Google Analytics 4 (GA4) programmatic data extraction (as of 2026)

## 1. Which API: GA4 Data API v1 vs Universal Analytics legacy; auth, service account, property access

### Takeaway
Use the **Google Analytics Data API v1** (REST endpoints currently documented under the `v1beta` URL path, with official Python client `google-analytics-data` / `BetaAnalyticsDataClient`) with a **service account + `https://www.googleapis.com/auth/analytics.readonly`**, and grant that service-account email read access to every GA4 property. Universal Analytics (and the old Reporting API) is dead — do not build on it.

### Cited Findings
- The Data API v1 is the supported way to programmatically access GA4 report data; its responses match the GA UI and respect the property's Reporting Identity. Official samples call `POST https://analyticsdata.googleapis.com/v1beta/properties/GA_PROPERTY_ID:runReport` and use Python `google.analytics.data_v1beta.BetaAnalyticsDataClient`. — [Data API overview](https://developers.google.com/analytics/devguides/reporting/data/v1), [Quickstart](https://developers.google.com/analytics/devguides/reporting/data/v1/quickstart)
- Methods require one of two OAuth scopes: `https://www.googleapis.com/auth/analytics.readonly` or `https://www.googleapis.com/auth/analytics`. The readonly scope is sufficient for every read method we need. — [getMetadata reference / Authorization scopes](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/properties/getMetadata)
- Quickstarts instruct: install gcloud, enable the Google Analytics Data API in a Google Cloud project, supply credentials via Application Default Credentials (`GOOGLE_APPLICATION_CREDENTIALS` env var pointing at a service-account JSON key in official samples), and **grant the account access to a GA property in the Analytics UI**. — [Data API quickstart](https://developers.google.com/analytics/devguides/reporting/data/v1/quickstart), [Admin API quickstart](https://developers.google.com/analytics/devguides/config/admin/v1/quickstart)
- Analytics users are identified by email and access can be granted at **account level (all properties) or property level (only that property)**; a user needs Administrator role to add/modify users, and "Viewer" is an available permission level. — [Add, edit, and delete Analytics users and user groups](https://support.google.com/analytics/answer/9305788)
- All requests require a Google Cloud project for quota, including API-key-only requests; `x-goog-user-project` is used in REST examples. — [Quotas](https://developers.google.com/analytics/devguides/reporting/data/v1/quotas), [Data API overview](https://developers.google.com/analytics/devguides/reporting/data/v1)
- Universal Analytics was shut down: starting the week of 2024-07-01 all current/historical UA data and the UA API were inaccessible; API requests for UA properties fail. The legacy "Google Analytics Reporting API" (v4) is explicitly described only as a historical export route for UA data before shutdown. — [GA4 has replaced Universal Analytics](https://support.google.com/analytics/answer/11583528)
- "Conversions" in GA4 were renamed: Admin API marks `conversionEvents` deprecated and directs to `keyEvents`; Data API exposes metric `keyEvents`. — [Admin API overview](https://developers.google.com/analytics/devguides/config/admin/v1), [Data API schema](https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema)

### Inferences
- For a production backend, the minimal-privilege setup is one GCP service account with `analytics.readonly`, added as a **Viewer on each brand's GA4 property** (property-level grants avoid over-sharing across brands in the same GA account).
- Use the official Python client (gRPC/REST wrapper) rather than hand-rolled scraping; it already handles auth, retries, and protobuf response types.
- The docs reviewed name the product "Data API v1" while showing `v1beta` REST paths and `v1beta` client classes. Treat the `v1beta` client as the documented, currently shipped integration surface; verify whether a GA `v1` REST path/client is available before hard-coding a URL.

### Gaps
- No official page was located that explicitly states in one sentence "add the service account email as Viewer on the GA4 property"; that step is inferred from the quickstart's "grant access to a property" instruction plus the Analytics user-management doc.
- Exact GA role required for read-only Data API access (Viewer vs. "Viewer + Explore") was not verified in the fetched docs; safest is to grant Viewer and test `runReport` per property.
- Whether a stable GA `v1` REST endpoint (not `v1beta`) is available in 2026 was not confirmed from the current reference pages.

## 2. Core methods, useful dimensions/metrics, date ranges, pagination, sampling/thresholding

### Takeaway
`runReport` is the workhorse for daily historical aggregates; **`getMetadata` (not "getDimensionAndMetricMetadata")** discovers per-property dimensions/metrics including custom ones; `runRealtimeReport` is only for live widgets (limited schema, 30-minute window). paginate with `limit`/`offset`, and always inspect response metadata for sampling, thresholding, `(other)` rows, and quota.

### Cited Findings
- Available core methods: `runReport`, `batchRunReports`, `runPivotReport`, `batchRunPivotReports`, `getMetadata`, `checkCompatibility`, `runRealtimeReport`, audience exports, plus alpha funnel/chat. `runReport` is the recommended simple-query method; `batchRunReports` groups up to 5 reports in one HTTP call (each still consumes its own quota). — [Data API overview](https://developers.google.com/analytics/devguides/reporting/data/v1), [Quotas](https://developers.google.com/analytics/devguides/reporting/data/v1/quotas)
- The method is **`getMetadata`**: `GET https://analyticsdata.googleapis.com/v1beta/{name=properties/*/metadata}`; setting property ID `0` returns only universal (non-custom) dimensions/metrics. The response contains dimension and metric metadata and reveals custom fields such as `customEvent:levels_unlocked`. — [getMetadata reference](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/properties/getMetadata)
- `runRealtimeReport` events appear within seconds, covering now → 30 minutes ago (up to 60 minutes for 360); it supports a limited subset of dimensions/metrics, up to two `minuteRanges`, dimensions are optional, and multiple minute ranges add a `dateRange` dimension. — [Realtime reporting guide](https://developers.google.com/analytics/devguides/reporting/data/v1/realtime-basics)
- Confirmed API names from the official schema: dimensions `eventName`, `country`, `landingPage`, `landingPagePlusQueryString`, `sessionSource`, `sessionSourceMedium`, `firstUserSource`, `firstUserSourceMedium`, `sourceMedium`; metrics `eventCount`, `eventCountPerUser` ("Event count divided by Active users"), `sessions`, `activeUsers`, `totalUsers`, `keyEvents`, `totalRevenue` ("purchase + subscription + ad revenue minus refunds"). — [API dimensions and metrics schema](https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema)
- `runReport` request fields include `dateRanges`, `dimensionFilter`, `metricFilter`, `offset`, `limit`, `metricAggregations`, `orderBys`, `currencyCode`, `keepEmptyRows`, `returnPropertyQuota`. Default `limit` is 10,000 rows; maximum 250,000 rows **per request**; `offset` starts at 0. Multiple date ranges add a zero-based date-range index per row; overlapping ranges duplicate events. — [runReport reference](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/properties/runReport)
- Up to **nine dimensions** per `runReport` request; dimension filters use `FilterExpression` on `dimensionFilter`. Date values in examples include absolute `YYYY-MM-DD` and relative `NdaysAgo` / `yesterday` / `today`. — [Create a report](https://developers.google.com/analytics/devguides/reporting/data/v1/basics)
- Sampling: `runReport` can return sampled data for large/complex queries; check `ResponseMetaData.samplingMetadatas`. Unique counts such as active users/sessions use HyperLogLog++ approximations. 360 properties can control sampling via `properties.reportTasks.create` (`samplingLevel`, including `UNSAMPLED`, up to 1 billion events). — [Reporting data expectations](https://developers.google.com/analytics/devguides/reporting/data/v1/reporting-data-expectations)
- Thresholding: rows with small user counts may be dropped to prevent demographic/interest inference; check `ResponseMetaData.subjectToThresholding`. Potentially thresholded dimensions are `userAgeBracket`, `userGender`, `brandingInterest`, `audienceId`, `audienceName`, with 120 potentially-thresholded requests/hour allowed. — [Reporting data expectations](https://developers.google.com/analytics/devguides/reporting/data/v1/reporting-data-expectations), [Quotas](https://developers.google.com/analytics/devguides/reporting/data/v1/quotas)
- High-cardinality dimensions may roll uncommon values into an `(other)` row (common with >500 unique values/day); filters are applied after aggregation and **do not look inside** `(other)`. Check `ResponseMetaData.dataLossFromOtherRow`. Adding dimensions can reduce events included in metric calculations. — [Reporting data expectations](https://developers.google.com/analytics/devguides/reporting/data/v1/reporting-data-expectations)
- Response also carries `metadata.currencyCode` and `metadata.timeZone` (property defaults), important when storing revenue. — [Data API quickstart sample response](https://developers.google.com/analytics/devguides/reporting/data/v1/quickstart)

### Inferences
- For our SEO platform, the daily job should request: (a) event-level rows `dimensions=[date, eventName]`, `metrics=[eventCount, totalUsers, activeUsers, eventCountPerUser, totalRevenue]`, and (b) dimension breakdowns `dimensions=[date, landingPagePlusQueryString]` and `[date, sessionSourceMedium]`, `[date, country]` with `sessions`, `keyEvents`, `totalRevenue`, `activeUsers`. Keep each query to ≤9 dimensions to avoid cardinality blowups and `(other)` rolling.
- Store raw response metadata flags; never treat API numbers as perfectly exact (HLL++ / sampling / late data).
- `runRealtimeReport` should not feed historical tables; its data is transient and its schema is smaller.

### Gaps
- Exact maximum number of `dateRanges` per `runReport` request was not verified in the fetched reference (we saw multi-range examples but no explicit cap).
- Realtime schema's full list of supported dimensions/metrics was not fetched; verify before designing a live-widget query.
- Exact threshold application logic (which row counts are dropped) is not published; only the flag and quota are documented.

## 3. Quotas, concurrency, cardinalities and cost; Standard vs 360

### Takeaway
Quotas are **token-based per property and per project**, with official numeric limits (verified below). Standard properties allow 10 concurrent core/realtime requests; 360 properties allow 50 and much higher daily/hourly token budgets. Data API cost/pricing is not documented on the quota page; BigQuery export has explicit storage/query/streaming charges.

### Cited Findings
- Official quota table (Data API, verified current docs):

| Quota | Standard | Analytics 360 |
|---|---|---|
| Core tokens / property / day | 200,000 | 2,000,000 |
| Core tokens / property / hour | 40,000 | 400,000 |
| Core tokens / project / property / hour | 14,000 | 140,000 |
| Core concurrent requests / property | 10 | 50 |
| Core server errors / project / property / hour | 10 | 50 |
| Realtime tokens / property / day | 200,000 | 2,000,000 |
| Realtime tokens / property / hour | 40,000 | 400,000 |
| Realtime tokens / project / property / hour | 14,000 | 140,000 |
| Realtime concurrent requests / property | 10 | 50 |
| Realtime server errors / project / property / hour | 10 | 50 |
| Funnel tokens / property / day | 200,000 | 2,000,000 |
| Funnel concurrent requests / property | 10 | 50 |
| Potentially thresholded requests / hour | 120 | 120 |

  — [Data API quotas](https://developers.google.com/analytics/devguides/reporting/data/v1/quotas)
- Most requests charge 10 or fewer tokens, but token cost is determined at execution and rises with rows, number of dimensions/metrics, filter complexity, date-range length, high-cardinality dimensions, and property event volume. No way to pre-calculate exactly. — [Quotas](https://developers.google.com/analytics/devguides/reporting/data/v1/quotas)
- `returnPropertyQuota: true` returns `propertyQuota` with `consumed`/`remaining` for daily/hourly/project-hour/concurrency/server-errors/thresholded buckets; any bucket at 0 yields `429 RESOURCE_EXHAUSTED`. Daily quotas reset at midnight Pacific time; hourly quotas refresh within the hour but not necessarily on exact boundaries. — [Quotas](https://developers.google.com/analytics/devguides/reporting/data/v1/quotas)
- Google's own best practices: monitor `remaining` and throttle background jobs, batch up to 5 reports via `batchRunReports`, reduce complexity/cardinality, cap worker concurrency below the limit, and use truncated exponential backoff for 429/500/503. — [Quotas](https://developers.google.com/analytics/devguides/reporting/data/v1/quotas)
- Standard properties have a daily BigQuery export limit of **1M events**; 360 daily export allows up to **20B events/day**; streaming export has no volume limit. — [BigQuery Export](https://support.google.com/analytics/answer/9358801)
- Streaming BigQuery export costs **$0.05/GB ingested** (~600k events/GB, varies) plus normal BigQuery storage and query-processing charges; BigQuery sandbox is free but limited (quota failures documented at 10GB for free projects). — [BigQuery Export](https://support.google.com/analytics/answer/9358801), [Set up BigQuery Export](https://support.google.com/analytics/answer/9823238)
- Cardinality/row caps: 9 dimensions per report, 250,000 rows per request, `(other)` grouping common above ~500 distinct values/day. — [Create a report](https://developers.google.com/analytics/devguides/reporting/data/v1/basics), [runReport reference](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/properties/runReport), [Reporting data expectations](https://developers.google.com/analytics/devguides/reporting/data/v1/reporting-data-expectations)

### Inferences
- Design for ≤5 concurrent requests per property (below Standard's 10) and serialize backfills per property; a single GCP project for all brand properties avoids spreading the same property across >3 projects (which would hit per-project/property hourly caps sooner).
- Token cost is data-dependent, so budget dynamically from `returnPropertyQuota` instead of assuming a fixed cost per report.

### Gaps
- No official per-request monetary price for the Data API was found on the quotas/overview pages reviewed; do not assume "free forever" without checking Cloud billing docs.
- Live token-consumption distributions for our specific property sizes are unknown; measure from `propertyQuota` during implementation.

## 4. Alternatives: BigQuery export, scheduled queries, Data API vs legacy Reporting API

### Takeaway
Use the **Data API for small, curated daily aggregates and live counters**. Use **GA4 → BigQuery export (daily/streaming) when raw event-level data, unsampled analysis, or long history is needed**; BigQuery scheduled queries can pre-aggregate into tables that Celery copies to Postgres. Never use the UA Reporting API (sunset).

### Cited Findings
- BigQuery Export delivers all raw events from GA4 properties (including sub/roll-up properties); you own the exported data and manage it with BigQuery ACLs. Daily export is one batch per day (time not guaranteed, often mid-afternoon property time); streaming export makes current-day data available within minutes via `events_intraday_YYYYMMDD`, which is best-effort and deleted when the complete `events_YYYYMMDD` table is ready. — [BigQuery Export](https://support.google.com/analytics/answer/9358801)
- Export data differs from UI reports because BigQuery has raw event/user data without UI value additions (modeling/attribution); Google recommends BigQuery for advanced raw-event analysis and explicitly lists it as the unsampled alternative. — [BigQuery Export](https://support.google.com/analytics/answer/9358801), [Reporting data expectations](https://developers.google.com/analytics/devguides/reporting/data/v1/reporting-data-expectations)
- Streaming export excludes new-user traffic-source attribution (`traffic_source.name/source/medium`), and user attribution for existing users needs ~24h to fully process; daily tables can be updated for up to 2 calendar days + today for late events. 360-only "Fresh Daily" export typically arrives by 5am with batched intra-day updates (~60 min) and a Cloud Logging "export complete" completeness signal. — [BigQuery Export](https://support.google.com/analytics/answer/9358801)
- Setup: GA Admin → Product Links → BigQuery Links requires Editor+ in GA and OWNER-level rights on the BQ project; Google adds a built-in link identity with `roles/bigquery.user`; you can filter streams/events to stay under limits. Data begins flowing within 24h; sandbox export is free subject to limits. — [Set up BigQuery Export](https://support.google.com/analytics/answer/9823238)
- BigQuery scheduled queries support GoogleSQL, `@run_date`/`@run_time`, destination tables with `WRITE_TRUNCATE`/`WRITE_APPEND`, service-account credentials, failure emails/Pub/Sub, and a minimum 5-minute interval; on-the-hour schedules can fire multiple times (use off-the-hour times). — [Scheduling queries](https://cloud.google.com/bigquery/docs/scheduling-queries)
- BigQuery export can be configured via Admin API (`properties.bigQueryLinks.*`, Alpha). — [Admin API overview](https://developers.google.com/analytics/devguides/config/admin/v1)
- UA Reporting API is unusable in 2026; UA properties/API were shut down in July 2024. — [GA4 has replaced Universal Analytics](https://support.google.com/analytics/answer/11583528)

### Inferences
- Hybrid recommendation: Data API for the first production version (fast, no BigQuery ops), then add BigQuery export + scheduled aggregation if we need event-level paths, custom attribution, or >1M events/day per property.
- Scheduled queries should use `WRITE_TRUNCATE` on a date-partitioned aggregate table and off-the-hour scheduling to avoid duplicate appends.

### Gaps
- No reputable implementation writeup was fetched; all findings here are from official Google docs because web search returned no results in this session.
- Exact BigQuery pricing for our expected volume was not calculated; depends on region/storage/query bytes.

## 5. Reliability: latency, multiple brands/properties, retries/backoff, aggregated vs event-level data

### Takeaway
Plan for **mutable recent data** (re-fetch a rolling 2–3 day window), per-property quota/concurrency isolation, and idempotent upserts. Data API returns aggregated rows; event-level fidelity requires BigQuery export.

### Cited Findings
- GA data freshness: realtime typically a few minutes (limited dimensions/metrics); 360 intraday ~1 hour; Standard intraday 2–6 hours; daily typically 12h (360/Standard Normal), 18h (Premium Large), 24h+ (XLarge). Data processing can take 24–48h and reports may change during that time. Typical prior-day timeline: daily data ready in Explore ~11:30am, BigQuery daily events ~12pm, Reports ~3:30pm property time (not an SLA). — [Data freshness](https://support.google.com/analytics/answer/11198161)
- Intraday data can have temporary gaps in event-scoped traffic-source dimensions and stricter cardinality limits (more `(other)` rows); key-event attribution can change for up to 12 days. Offline events arriving later than 2 calendar days + today are ignored (app `first_open` exceptions). — [Data freshness](https://support.google.com/analytics/answer/11198161)
- Errors: 400 `INVALID_ARGUMENT`, 401 `UNAUTHENTICATED`, 403 `PERMISSION_DENIED`, 429 `RESOURCE_EXHAUSTED`, 500 `INTERNAL`, 503 `UNAVAILABLE`; Google recommends exponential backoff for 500/503 with retry limits. — [Error responses](https://developers.google.com/analytics/devguides/reporting/data/v1/errors)
- 403 example message: "User does not have sufficient permissions for this property" — useful for detecting a missing property grant in multi-brand setups. — [Error responses](https://developers.google.com/analytics/devguides/reporting/data/v1/errors)
- Concurrency and server-error quotas are per property and per project/property; one property accessed from >3 projects can exhaust property-level hourly tokens before the project-level bucket. — [Quotas](https://developers.google.com/analytics/devguides/reporting/data/v1/quotas)
- Daily BigQuery export tables are complete only after Google finishes updates (up to 2 calendar days + today), and 360 provides a completeness signal via Cloud Logging/Pub/Sub. — [BigQuery Export](https://support.google.com/analytics/answer/9358801)

### Inferences
- Retry policy: retry 429/500/503 with jittered exponential backoff and a max attempt cap; **do not retry 400/401/403** (alert for credential/permission problems). Respect `Retry-After` if present (not explicitly documented on the error page, so treat as best practice).
- Backfill the last 3 days nightly (and optionally 12-day window for key-event attribution) with upserts keyed by (property/domain, date, dimension tuple, metric set), rather than trusting a single "yesterday" fetch.
- Keep a `ga4_sync_state` row per (domain, property_id) with last successful date, quota snapshots, last error, and data-status flags.

### Gaps
- `Retry-After` behavior for this API was not verified in official docs.
- No official guidance was found on exact re-fetch window length for finalized attribution; the 12-day figure applies to key-event attribution credit changes, not necessarily all metrics.

## 6. Fit with existing Postgres schema and required schema changes

### Takeaway
`ga4_events` can hold the legacy CSV-style **event summary** rows, but it cannot represent country/landing-page/source-medium/sessions/realtime data; the `external_exports` file-hash registry is a poor fit for recurring API pulls. Add new fact tables and a property/connection registry instead of overloading the CSV importer.

### Cited Findings
- Local schema: `external_exports` is keyed by UUID with `file_hash` unique; all detail tables FK to it with `ON DELETE CASCADE`. `ga4_events` columns: `export_id`, `domain`, `event_name`, `event_count`, `total_users`, `events_per_user`, `total_revenue`, `start_date`, `end_date`. `lead_summaries` has `form_fills`/`vapi_calls` per week. — [backend/app/models/external.py](/home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/models/external.py), [migration 0004](/home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/alembic/versions/0004_external_data.py)
- Local importer parses GA4 UI CSV header rows (`Start date`, `End date`, `Property`) and columns `Event name`, `Event count`, `Total users`, `Event count per active user`, `Total revenue`; it stores period only on the `external_exports` row and does **not** populate `ga4_events.start_date`/`end_date`. — [external_ingest.py parse_ga4](/home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/external_ingest.py)
- Idempotency in the importer is keyed on SHA-256 of the file (`file_hash`), so re-running the same file is a no-op; API data has no file hash and changes as GA finalizes. — [external_ingest.py](/home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/external_ingest.py)
- Data API can return `date`, `eventName`, `country`, `landingPagePlusQueryString`, `sessionSourceMedium`, `sessions`, `activeUsers`, `totalUsers`, `keyEvents`, `totalRevenue`, plus response metadata flags/currency/timezone. — [API schema](https://developers.google.com/analytics/devguides/reporting/data/v1/api-schema), [runReport reference](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/properties/runReport), [Quickstart response](https://developers.google.com/analytics/devguides/reporting/data/v1/quickstart)

### Inferences
- **Can reuse** `ga4_events` only for the exact legacy event-summary shape; map `eventCount`→`event_count`, `totalUsers`→`total_users`, `totalRevenue`→`total_revenue`, `date`→`start_date`/`end_date` (set them explicitly this time). Note `eventCountPerUser` divides by **activeUsers**, while the CSV column was "per active user"; if you want "per total user" compute `eventCount / totalUsers` yourself and store `active_users` separately.
- **Does not fit / needs new schema**: `ga4_connections` (domain, property_id, GCP project, enabled flag, scopes check); `ga4_daily_metrics` with natural key (domain, property_id, date, dimension tuple) and columns for `sessions`, `active_users`, `total_users`, `key_events`, `total_revenue`, `currency`, `sampled`, `subject_to_thresholding`, `data_loss_from_other_row`, `extracted_at`, `api_version`; `ga4_realtime_snapshots` (domain, minute_range, event_name/active_users, captured_at, TTL/cleanup); optionally `ga4_raw_rows` JSONB staging for audit/debug. Add a unique index on the natural key for upserts and keep `export_id` nullable/removed for API-origin rows (or add `source` enum: `file` vs `api`).
- `lead_summaries` is unrelated to GA4 key events; do not auto-map `keyEvents` to `form_fills`/`vapi_calls` without a documented event-name mapping (e.g., `generate_lead`, custom `vapi_call`) and a new `lead_source` column.

### Gaps
- No existing `ga4_connections`/sync-state model was found in the repo; confirm no parallel integration exists in another branch.
- Whether `start_date`/`end_date` are used by any consumer was not checked beyond the importer; changing their population could affect downstream reports.

## 7. Concrete step-by-step build plan (FastAPI + SQLAlchemy/Postgres, Celery + Redis, Next.js)

### Takeaway
Build a thin, per-property API client + Celery tasks that write idempotent fact tables; keep the CSV importer untouched for backward compatibility; add live data only as a separate realtime snapshot table for the frontend.

### Cited Findings
Implementation steps (each step cites its supporting source):

1. **GCP setup**: create/choose a GCP project, enable the Google Analytics Data API v1, create a service account, download/store its key as a secret, set `GOOGLE_APPLICATION_CREDENTIALS`; add the service-account email as a read-only (Viewer) user on each brand's GA4 property. Verify with a one-off `runReport` for `country`/`activeUsers`. — [Quickstart](https://developers.google.com/analytics/devguides/reporting/data/v1/quickstart), [user management](https://support.google.com/analytics/answer/9305788)
2. **Config/registry**: add `ga4_connections` (one row per brand domain → numeric GA4 property ID, enabled flag, last success, quota snapshot). Keep the three known brand domains in mind: `kleangutter.com`, `mastershield.com`, `micromeshgutterguards.com`. — [local BRAND_DOMAINS](/home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/external_ingest.py)
3. **Migration**: add `ga4_daily_metrics`, `ga4_realtime_snapshots`, `ga4_connections` (and optionally `ga4_event_daily` as a new table rather than reusing `ga4_events`); unique indexes on natural keys; keep old CSV tables intact. — [local model](/home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/models/external.py)
4. **Client wrapper** (`backend/app/services/ga4_client.py`): use `google-analytics-data` (`BetaAnalyticsDataClient`) with `analytics.readonly`; expose `run_report(property_id, dimensions, metrics, date_range, filters, limit/offset, return_property_quota=True)`, `get_metadata()`, `run_realtime_report()`. Add per-property Redis semaphore (start ≤5 concurrency), jittered exponential backoff for 429/500/503 with max attempts, and no retry on 400/401/403. — [Quickstart](https://developers.google.com/analytics/devguides/reporting/data/v1/quickstart), [getMetadata](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/properties/getMetadata), [Realtime](https://developers.google.com/analytics/devguides/reporting/data/v1/realtime-basics), [Errors](https://developers.google.com/analytics/devguides/reporting/data/v1/errors), [Quotas](https://developers.google.com/analytics/devguides/reporting/data/v1/quotas)
5. **Celery tasks**: nightly per-property backfill of D-3..D-1 (plus optional 12-day key-event refresh) with 4 query templates: events, landing pages, acquisition, country; hourly intraday refresh of D-1 (optional, higher quota); realtime snapshot every 5–10 minutes only if a live dashboard needs it. Paginate at `limit=10000` until `rowCount` exhausted. — [runReport reference](https://developers.google.com/analytics/devguides/reporting/data/v1/rest/v1beta/properties/runReport), [Data freshness](https://support.google.com/analytics/answer/11198161)
6. **Ingest/upsert layer**: parse rows by header order, coerce metric types with `TYPE_INTEGER`/`TYPE_FLOAT` from metric headers, store currency/timezone and metadata flags; upsert with `ON CONFLICT (natural_key) DO UPDATE`, preserving old CSV data (`source='api'`). Log `propertyQuota` consumed/remaining to `ga4_connections` and warn below a safety threshold. — [basics guide](https://developers.google.com/analytics/devguides/reporting/data/v1/basics), [Quotas](https://developers.google.com/analytics/devguides/reporting/data/v1/quotas)
7. **API/frontend**: add FastAPI endpoints for daily events/acquisition/landing pages and latest realtime snapshot; Next.js reads aggregates (never calls Google directly, avoiding credential exposure). Show data-status badges when `sampled`/`subjectToThresholding`/`dataLossFromOtherRow` are true. — [Reporting data expectations](https://developers.google.com/analytics/devguides/reporting/data/v1/reporting-data-expectations)
8. **Monitoring**: alert on 403 (permission drift), 429, server-error quota consumption, and stale `last_success`; keep a runbook for adding a new brand property.
9. **Phase 2 (optional)**: link GA4 → BigQuery daily export, add a scheduled GoogleSQL query aggregating `events_YYYYMMDD` into a curated table (off-the-hour schedule, `WRITE_TRUNCATE`), and have Celery copy that table into Postgres for event-level analysis. — [BigQuery Export](https://support.google.com/analytics/answer/9358801), [Setup](https://support.google.com/analytics/answer/9823238), [Scheduled queries](https://cloud.google.com/bigquery/docs/scheduling-queries)

### Inferences
- Keeping API rows separate from CSV-derived `ga4_events` avoids mixing immutable manual exports with mutable API backfills and makes provenance explicit.
- Start with daily aggregates only; realtime adds quota cost and little SEO value beyond a live visitor counter.

### Gaps
- No existing FastAPI task/endpoint naming conventions for analytics integrations were reviewed beyond `external_ingest.py`; match repo style when implementing.
- Exact Celery queue/routing configuration depends on the current deployment and was not inspected.
