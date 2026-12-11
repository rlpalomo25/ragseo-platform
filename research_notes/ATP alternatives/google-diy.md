# Google-native and DIY AnswerThePublic alternatives

Research accessed 2026-12-08. Scope: Google Ads Keyword Planner, Google Autocomplete, People Also Ask (PAA), Search Console, Google Trends, and Google SERP APIs, with implications for the RAGSEO platform.

## Which AnswerThePublic-like outputs can be reproduced?

### Takeaway
RAGSEO can reproduce most of ATP's *question/idea discovery* surface by combining Keyword Planner ideas, deterministic Autocomplete expansion, PAA extraction, and first-party Search Console queries. It cannot reproduce ATP's proprietary visualization/ranking exactly: Google exposes different datasets with different semantics, and Trends is relative interest rather than volume.

### Cited Findings
- Google Ads `KeywordPlanIdeaService` generates keyword ideas from seed keywords, URLs, or sites and returns historical metrics and concept annotations; the API also offers historical metrics for an existing keyword list and forecast metrics. ([Google Ads keyword planning](https://developers.google.com/google-ads/api/docs/keyword-planning/overview), accessed 2026-12-08)
- Historical Keyword Planner output includes search volume, competition, and top-of-page bid metrics; forecasts estimate future clicks, cost, or conversions for a specified campaign configuration. ([Historical metrics](https://developers.google.com/google-ads/api/docs/keyword-planning/generate-historical-metrics), [forecast metrics](https://developers.google.com/google-ads/api/docs/keyword-planning/generate-forecast-metrics), accessed 2026-12-08)
- Autocomplete predictions are based on real Google searches and are influenced by language, location, trending interest, and (for signed-in users) prior searches; Google explicitly says Autocomplete is not simply the most common queries for a topic. ([How Autocomplete predictions work](https://support.google.com/websearch/answer/7368877), accessed 2026-12-08)
- Google Trends provides a largely unfiltered, anonymized, categorized, aggregated sample, normalized to a 0–100 relative-interest scale. Low-volume terms can appear as `0`, and Google says Trends is not a perfect mirror of search activity. ([Trends FAQ](https://support.google.com/trends/answer/4365533), accessed 2026-12-08)
- Trends can compare terms over time, geography, and related queries/topics, making it useful for seasonality, momentum, and prioritization, but its normalized values are not monthly search counts. ([Trends FAQ](https://support.google.com/trends/answer/4365533), accessed 2026-12-08)
- Search Console Search Analytics returns a site's own query, page, country, device, date, and search-appearance performance with clicks, impressions, CTR, and average position. ([Search Analytics query API](https://developers.google.com/webmaster-tools/v1/searchanalytics/query), accessed 2026-12-08)
- Search Console results are sorted by clicks and are subject to internal data limits; Google does not guarantee that all rows are returned, only top rows. The API permits a `rowLimit` of 1–25,000 and paging with `startRow`, but paging cannot overcome Google's underlying top-row limitation. ([Search Analytics query API](https://developers.google.com/webmaster-tools/v1/searchanalytics/query), accessed 2026-12-08)
- PAA is a SERP feature, not a Search Console or Keyword Planner report. Google’s first-party APIs reviewed do not expose a general “give me PAA questions for this query” method; a PAA tree therefore requires either a licensed SERP provider or an end-user/browser collection workflow. The repository already treats AlsoAsked as an external source returning flat PAA questions, answers, and AI Overview citations, with no volume/CPC invented. ([RAGSEO `system_architecture.md`](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/system_architecture.md#L409), accessed 2026-12-08)
- The legacy Google Custom Search JSON API returns JSON web/image results for a Programmable Search Engine, but it is closed to new customers and existing customers must transition by 2027-01-01. It is therefore not a safe new foundation for full Google SERP/PAA extraction. ([Custom Search JSON API](https://developers.google.com/custom-search/v1/overview), accessed 2026-12-08)

### Inferences
- ATP-style “questions” can be generated without a paid ATP subscription by expanding a seed through Autocomplete prefixes/suffixes (`who`, `what`, `where`, `when`, `why`, `how`, `can`, `should`, `vs`, etc.), merging Keyword Planner ideas, and attaching PAA only when a compliant SERP source is available. The result should be labeled as a multi-source discovery set, not as one Google metric. ([Autocomplete documentation](https://support.google.com/websearch/answer/7368877); [Keyword Planner](https://developers.google.com/google-ads/api/docs/keyword-planning/overview), accessed 2026-12-08)
- The strongest ATP replacement for *commercial prioritization* is Keyword Planner (absolute-ish historical volume bands/metrics, competition, bids), while the strongest replacement for *owned-site opportunity discovery* is Search Console (actual impressions/clicks/queries). Trends and Autocomplete should be treated as directional signals; PAA should be treated as answer-intent evidence. ([Keyword Planner](https://developers.google.com/google-ads/api/docs/keyword-planning/overview); [Search Console](https://developers.google.com/webmaster-tools/v1/searchanalytics/query); [Trends FAQ](https://support.google.com/trends/answer/4365533), accessed 2026-12-08)

### Gaps
- No official Google source reviewed documents a supported public Autocomplete API or an API for bulk PAA trees. The implementation should not assume that a convenient undocumented endpoint is a supported product.
- Google does not publish an exact equivalence formula between Keyword Planner volume, Trends relative interest, Autocomplete ordering, PAA presence, and ATP's output. Any combined score is RAGSEO's model and must be labeled accordingly.

## Access, costs, limitations, and compliance

### Takeaway
The lowest-risk stack uses official OAuth/API surfaces: Google Ads API for planner data and Search Console API for connected properties. Autocomplete, Trends, and live PAA are the compliance-sensitive parts: avoid high-volume scraping of Google Search pages or undocumented endpoints, and use a licensed SERP API or user-mediated collection where PAA/SERP data is required.

### Cited Findings
- Google Ads API access is project-based as of 2026: Test access is test accounts only; Explorer permits production use up to 2,880 operations/day; Basic permits 15,000/day; Standard is unlimited daily operations but requires review. Planning services are restricted at Explorer and require Basic/Standard for production keyword planning. ([Access levels](https://developers.google.com/google-ads/api/docs/access-levels), accessed 2026-12-08)
- Google Ads keyword-planning methods have a separate limit of one request/second per customer ID (GenerateKeywordIdeas, GenerateKeywordHistoricalMetrics, and GenerateKeywordForecastMetrics). Google recommends caching because results are stable for hours/days and historical volume refreshes monthly. ([API quotas](https://developers.google.com/google-ads/api/docs/best-practices/quotas); [keyword planning](https://developers.google.com/google-ads/api/docs/keyword-planning/overview), accessed 2026-12-08)
- The Google Ads documentation reviewed specifies access levels and quotas but does not state a per-request Google Ads API fee. Budget for Google Cloud operations, OAuth/client administration, and any Google Ads account requirements; do not represent API access as a guaranteed “free unlimited” service. ([Access levels](https://developers.google.com/google-ads/api/docs/access-levels), accessed 2026-12-08)
- Search Console API requests require OAuth 2.0 and an authenticated user; read-only integrations can use `webmasters.readonly`. ([Search Console authorization](https://developers.google.com/webmaster-tools/v1/how-tos/authorizing), accessed 2026-12-08)
- Search Console's API documentation reviewed describes authorization and data limits but no per-row or per-query price. Treat it as quota-limited first-party access rather than promise-free unlimited throughput. ([Search Analytics query API](https://developers.google.com/webmaster-tools/v1/searchanalytics/query), accessed 2026-12-08)
- Autocomplete is personalized/location/language-sensitive and subject to Google's removal and policy filtering. Google says predictions are not assertions of fact and may omit queries due to policy filters. ([Autocomplete policies and behavior](https://support.google.com/websearch/answer/7368877), accessed 2026-12-08)
- Trends is sampled and normalized; Google filters very-low-volume searches, duplicate searches, special characters, and searches made by Google products/services. Google also notes that statistical noise is most visible for low/no-interest queries. ([Trends FAQ](https://support.google.com/trends/answer/4365533), accessed 2026-12-08)
- Existing Custom Search JSON API customers receive 100 queries/day free, then $5 per 1,000 queries up to 10,000/day, but the API is unavailable to new customers and ends for existing customers on 2027-01-01. ([Custom Search JSON API](https://developers.google.com/custom-search/v1/overview), accessed 2026-12-08)
- Google Terms prohibit abusing, interfering with, or disrupting services; they specifically prohibit automated access to content in violation of machine-readable instructions such as `robots.txt`, and prohibit scraping content that does not belong to you. These are broad terms, not a definitive legal opinion about every SERP collection method. ([Google Terms of Service](https://policies.google.com/terms), accessed 2026-12-08)
- The repository's existing source policy already uses kill switches, written-approval flags, append-only provenance, request fingerprints, rate limits, and explicit separation of measured GSC data from estimated vendor data. ([RAGSEO `system_architecture.md`](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/system_architecture.md#L350), accessed 2026-12-08)

### Inferences
- Do not build production volume around direct scraping of `google.com/search`, undocumented Autocomplete endpoints, or reverse-engineered PAA payloads. Even if technically feasible, it creates bot-detection, result instability, privacy/personalization, and Terms/compliance exposure. Prefer Google Ads/Search Console APIs and a contractually authorized SERP provider for PAA.
- A Google account is needed for OAuth-connected Search Console and Ads access; a customer property/account is needed for useful private data. Trends and Autocomplete have no documented account/API-cost contract comparable to Ads API, so a DIY adapter should be opt-in, low-rate, cached, and subject to policy review.
- Store raw Google-origin output only with source, timestamp, locale, device/personalization assumptions, and retention policy. Do not present Autocomplete/PAA text as factual claims or expose sensitive/disallowed predictions without moderation.

### Gaps
- Pricing and quotas can change by Google Cloud project, Ads access level, region, and product policy. Re-check the linked pricing/quota pages before launch; this note records the pages as accessed 2026-12-08.
- Google does not provide a first-party full-web SERP API in the reviewed documentation. A third-party SERP API's price, retention rights, redistribution rights, geographic coverage, and PAA/AI Overview fields must be evaluated from its current contract, not inferred from Google's APIs.
- This is product/compliance research, not legal advice. Obtain counsel's review for any automated Search-page collection, redistribution of snippets/answers, and customer-facing storage.

## Recommended RAGSEO implementation architecture

### Takeaway
Implement a provider-neutral “query intelligence” pipeline with four official adapters (Ads Planner, Search Console, Trends export/manual import, and optional Autocomplete collection) plus a separately gated licensed SERP/PAA adapter. Normalize all outputs into typed observations with provenance and confidence, cache aggressively, and keep measured, estimated, relative, and SERP-feature signals separate.

### Cited Findings
- The current RAGSEO architecture already has the required seams: source kill switches and written approvals, append-only observations with provenance, source-run fingerprints, quota/lock services, and separate measured versus estimated read surfaces. ([RAGSEO `system_architecture.md`](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/system_architecture.md#L350), accessed 2026-12-08)
- Existing AlsoAsked integration is asynchronous, bounded-polling, rate-limited, and deliberately does not invent volume/CPC; its environment flags and UI are already designed for a replaceable external source. ([RAGSEO `alsoasked_client.py`](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/backend/app/services/alsoasked_client.py#L1), [`.env.example`](file:///home/roberto/Documents/mmgg/RAGv2/ragseo-platform/.env.example#L61), accessed 2026-12-08)
- Google Ads planner responses can be cached because the official overview says responses for a keyword set remain consistent over hours/days and historical volume refreshes monthly. ([Google Ads keyword planning](https://developers.google.com/google-ads/api/docs/keyword-planning/overview), accessed 2026-12-08)
- Search Console supports explicit dimensions, filters, row limits, paging, and provisional/final data state, which maps naturally to a scheduled snapshot/report adapter. ([Search Analytics query API](https://developers.google.com/webmaster-tools/v1/searchanalytics/query), accessed 2026-12-08)

### Inferences
- **Adapters and credentials**
  1. `google_ads_planner`: OAuth/customer selection; `GenerateKeywordIdeas` for seeds/URLs, `GenerateKeywordHistoricalMetrics` for candidate lists, optional forecasts. Require Ads API access level and customer ID; enforce one-QPS/CID.
  2. `gsc_query_intelligence`: reuse the existing GSC OAuth/property connector; query dimensions `query`, `page`, `country`, `device`, `date`, and `searchAppearance`; record `dataState` and the property's timezone/lag.
  3. `google_trends`: start with user-triggered export/import or a narrowly scoped adapter rather than undocumented bulk scraping; store relative 0–100 series and related queries separately from volume.
  4. `google_autocomplete`: optional DIY collector that expands a small, user-requested seed list across explicit locale/language/device profiles, with low concurrency, cache, retention limits, and a prominent “Google prediction, not volume” label. Disable by default pending policy review.
  5. `serp_paa`: provider interface, not a hard-coded Google scraper. Accept a licensed provider's organic results, PAA questions/answers, related searches, rank, locale, device, and capture timestamp. Keep provider terms/redistribution flags in configuration; fall back to no PAA rather than scraping.
- **Canonical normalized record**
  ```text
  query_observation(
    run_id, seed_query, discovered_query, signal_family,
    source_provider, locale, country, language, device,
    value_text, volume, volume_low, volume_high, trend_index,
    impressions, clicks, ctr, avg_position, competition, cpc_low, cpc_high,
    serp_feature, rank, answer_text, source_urls,
    is_estimate, is_relative, is_provisional, data_as_of,
    request_fingerprint, raw_payload_ref, retention_until
  )
  ```
  Use `NULL` for unavailable metrics; never turn “unknown” into zero. `signal_family` should distinguish `ads_estimated`, `gsc_measured`, `trends_relative`, `autocomplete_suggestion`, and `serp_paa`.
- **Pipeline**
  1. Accept seed/topic, locale, language, device, and connected property.
  2. Generate bounded candidate queries from Ads ideas, Autocomplete prefixes, GSC queries, Trends related queries, and optional PAA.
  3. Canonicalize Unicode/case/whitespace but retain original text; deduplicate by normalized query plus locale/device/source.
  4. Enrich candidates with Ads metrics in batches, GSC metrics for owned properties, Trends comparison groups, and SERP features only through the approved provider.
  5. Score for RAGSEO using a documented weighted model (intent/question fit, GSC opportunity, Ads demand/commerciality, trend momentum, SERP/PAA evidence). Display component scores and source badges; never call the composite “Google volume.”
  6. Persist raw payload references and immutable provenance; expose freshness, sample/relative flags, API errors, and missing fields in UI.
- **Scheduling/caching**
  - Cache Autocomplete/PAA/SERP captures by query + locale + language + device + provider for a short policy-approved TTL; avoid repeated identical requests.
  - Refresh Ads historical metrics monthly or on user demand; queue under per-CID one-QPS and daily operation budgets.
  - Refresh GSC daily/weekly with final-data lag handling, and preserve provisional snapshots rather than overwriting them.
  - Refresh Trends on demand or weekly/monthly depending on use case; retain the comparison terms used because normalization is context-dependent.
- **UI/API migration**
  - Replace the current “AlsoAsked” dependency behind a generic `query-intelligence` source contract while keeping the existing adapter as one provider.
  - Add source status panels for Ads OAuth/customer/access level, GSC property/OAuth, Trends import/adapter state, Autocomplete policy gate, and SERP-provider contract/credits.
  - Preserve the current “no volume/CPC invented” behavior for PAA/Autocomplete/Trends; only Ads supplies planner metrics and only GSC supplies owned-site measured performance.
- **Compliance controls**
  - Default all new adapters off; require explicit approval for storage/redistribution.
  - Use OAuth least-privilege scopes; encrypt refresh tokens; tenant-isolate customer/property data.
  - Rate-limit and circuit-break on 429/403; do not rotate identities or bypass CAPTCHAs/robots/security controls.
  - Filter sensitive/disallowed Autocomplete/PAA text, retain URLs and attribution where provider terms require them, and provide deletion/export controls.
  - Add an adapter-level terms URL, data-retention rule, and “raw text may not be used for model training” flag; review Google/service-specific terms before enabling.

### Gaps
- Exact schema/table names should be reconciled with the current Alembic models before implementation; this note intentionally does not modify code.
- Google Ads API access approval and Search Console OAuth verification may affect onboarding time and multi-tenant design; test with a representative customer account.
- Trends and Autocomplete have no reviewed, stable first-party bulk API contract; the safest initial release is manual Trends CSV import plus an explicitly experimental, disabled-by-default Autocomplete adapter.
