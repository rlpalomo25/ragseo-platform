# Doc 152: Research Tool Operating SOP

**Version:** 1.1 — **APPROVED FOR PUBLICATION, November 17, 2026** (Karen Sager, on Luther's independent review, subject to the four corrections below — all applied in this version)
**Created:** November 16, 2026, Claude I. | **Approved:** November 17, 2026
**Series:** 100-series knowledge/procedure document, alongside Doc 150/151.
**Purpose:** Specify, platform by platform, exactly how the Analyst Agent (Doc 300) and any portable equivalent in another execution environment accesses research platforms, what it queries, what it records as evidence, and what it does when something fails. This document is referenced by Doc 300 (PHASE 0, PHASE 6) and Doc 151 (§1.3) rather than duplicated inside either.

**This document is a specification only. No skill is built or installed from it. No downstream production agent (Doc 304, Doc 306) is modified by it.**

---

## 0. Status Legend (used throughout this document)

| Marker | Meaning |
|---|---|
| ✅ **VERIFIED** | Checked directly in this session against the live workspace; stated as fact. |
| 🟡 **PROPOSED** | A capability that would help, not yet confirmed working in this environment — must be tested before any live research run relies on it. |
| ⛔ **UNAVAILABLE** | Confirmed absent in this environment as of the date below. |

**As of November 16, 2026:**

| Platform | Status | Basis |
|---|---|---|
| Ubersuggest | ✅ VERIFIED — connected MCP connector, authenticated | `ListConnectors` showed `installState: connected`, `enabledInChat: true`; `auth_status` returned `authenticated: true, tier: tier2`; `user_limits` returned real quota data (see §5). |
| Google Search Console (direct connector) | ⛔ UNAVAILABLE | `ListConnectors` lists no GSC connector; `SearchMcpRegistry` for "Google Search Console"/"GSC" returns no installed GSC connector in this org — only third-party connectors (Windsor.ai, Supermetrics, Adspirer, OpenSEO) that are not installed. |
| Google Analytics 4 (direct connector) | ⛔ UNAVAILABLE | Same search; no GA4 connector installed. |
| GSC/GA4 data imported into Ubersuggest | 🟡 PROPOSED | Ubersuggest's own tools may surface GSC/GA4-sourced metrics for a tracked project; freshness and completeness of that import are unverified — see §4. Do not treat as equivalent to a direct GSC/GA4 pull until tested. |
| GSC/GA4 via authenticated browser (Claude in Chrome) | 🟡 PROPOSED | Technically available in this environment as a tool class; not yet exercised against GSC/GA4 specifically. Slower and more fragile than a connector; usable as a fallback once tested. |
| Article Tracking Google Sheet — **reading** | ✅ VERIFIED, November 16, 2026 | Full workbook downloaded and inspected (spreadsheet ID `1dD6JxnwpQ2q3pEhShSkKlg59jBgiSRgP7mRqCbpsjlo`, exported via the Drive connector as .xlsx). Structure, headers, and real data confirmed — see §13. |
| Article Tracking Google Sheet — **writing / adding a tab** | ✅ VERIFIED, November 16, 2026 (status change — connector now installed) | The dedicated **Google Sheets connector** (flagged as registry-only, not installed, in the row below as of the prior revision) is now connected. Tested directly against the live workbook: `update_spreadsheet` (`addSheet`) created two new tabs ("30-Day Content Opportunities," "START HERE \| RAGSEO Playbook") without disturbing the existing two tabs or any row in `In-Production Article Tracking`; `update_values` wrote header rows and one real evidence-backed sample row (§14 below) to the new tabs; `get_values` re-confirmed existing production data (A1:F57) immediately beforehand. All four operations (read spreadsheet structure, create tab, write range, read range) succeeded on the first or corrected attempt — see §14 for the one correction needed (sheet names containing `\|` must be single-quoted in A1 notation, e.g. `'START HERE \| RAGSEO Playbook'!A1:D1`). The Google Drive connector's file-level-only limitation, described below, is unchanged and is no longer the active constraint for this workbook. |
| Google Sheets connector (`get_spreadsheet`, `get_values`, `update_values`, `append_values`, `insert_dimension`, `update_spreadsheet`, `update_formulas`, `batch_clear_values`) | ✅ VERIFIED, November 16, 2026 | Previously listed in the MCP registry but not installed (see superseded note above); now connected and exercised directly, as described in the row above. The Google Drive connector's `update_file` (metadata only, no cell/tab operations) remains a separate, still-limited tool — do not confuse the two. |
| Third-party GSC/GA4 connectors (Windsor.ai, Supermetrics, Adspirer, OpenSEO, etc.) | 🟡 PROPOSED, NOT INSTALLED | Found in `SearchMcpRegistry`; would bring direct GSC/GA4 access if installed. Superseded in practice by the row below — Jose is building a custom n8n-based connector instead; owner decision on whether to also pursue one of these in parallel. |
| Custom n8n MCP connector for SERP triggering and for GSC/GA4 (Jose) | 🟡 IN PROGRESS, November 16, 2026 | Karen confirmed Jose can build (1) an MCP connector so Claude can trigger Jose's existing SERP agent directly, and (2) a similar connector for GSC/GA4 — exact data pulled still being scoped by Karen/Jose as of this date. See §14 for the exact data contract this document specifies for that build. Treat as unavailable until Jose confirms it is live and it is independently tested per §7. |

**Do not claim GSC or GA4 integration is operational anywhere in this document, Doc 300, or Doc 151 unless this table is updated following a direct, repeatable test — see §7, Tool-Access Verification Test.**

---

## 1. General Procedure Shape (applies to every platform below)

Every platform procedure in this document follows the same seven-part shape, matching the mission's required structure:

1. **Access** — connector, API, or authenticated browser; current verification status per §0.
2. **Reports/queries to run** — named, specific, not open-ended.
3. **Inputs supplied** — seed keywords, competitor domains, date ranges, URLs, filters — stated explicitly per call, never left implicit.
4. **Exact metrics/fields retrieved** — named fields, not "relevant data."
5. **Evidence recorded** — source, query parameters (verbatim, reproducible), reporting period, retrieval timestamp, confidence.
6. **Reconciliation** — what happens when this platform disagrees with another (see §6, Source Authority).
7. **Failure handling** — what happens when access fails, a report is unavailable, or data is stale (see §3).

---

## 2. Authentication & Access, by Category

### 2.1 Direct connector (verified working: Ubersuggest; Google Drive for Article Tracking)

Call the connector's own tool directly. No separate login step — the MCP connector's OAuth session is the authentication. Confirm `auth_status` (Ubersuggest) or an equivalent lightweight call before a research run, not mid-run.

### 2.2 Authenticated browser (proposed: GSC, GA4, until a direct connector exists)

Use the in-session browser tooling against the live GSC/GA4 web UI, under the owner's already-authenticated session. This is slower, more brittle (UI changes break it silently), and must be treated as 🟡 PROPOSED until a specific navigation sequence has been run once successfully and recorded as a working procedure in this document (§0 table updated to ✅ VERIFIED with the date and sequence). Do not invent menu paths, URLs, or click sequences not actually observed.

### 2.3 Imported data (proposed: Ubersuggest's own GSC/GA4 import, if it has one)

Treat any GSC/GA4-labeled field returned by an Ubersuggest tool as imported, not direct, until its freshness is empirically tested (§4). Record which category (2.1/2.2/2.3) every retrieved metric actually came from — this is part of the evidence record (§5), not an afterthought.

---

## 3. Failure Taxonomy (mission item 7 / Additional Requirement item 5 — never treat an unexplained zero as "no opportunity")

| Failure type | Signature | Correct response |
|---|---|---|
| **Authentication failure** | 401/invalid-session error, or `auth_status` returns `authenticated: false` | Do not retry silently more than once. Flag `requires_human_review: true`, state "authentication failure, platform: [X], timestamp: [Y]." Do not treat as a data finding. |
| **Service failure** | Timeout, 5xx, or connector reports the platform itself is unreachable | Same as above, labeled "service failure," distinct from auth failure — a human fixing this needs to know which one it is. |
| **Invalid or incomplete query** | The call itself errors on malformed input (bad date range, unknown domain) | Correct the query once; if it still errors, treat as a tooling defect, not a data finding — flag, do not substitute a guess. |
| **Genuine zero result** | The platform responds successfully with an empty or zero-value result for a valid, well-formed query | This is data, not a failure. Record it as a genuine zero with the query that produced it. **Do not interpret a genuine zero as evidence the opportunity does not exist** — a zero in Ubersuggest's tracked keyword list, for example, may mean the keyword was never added to that project, not that it has no volume. State explicitly which of these two it is before drawing any conclusion. |

---

## 4. Data-Freshness Thresholds (measurable, not assumed)

| Source | Known lag | Threshold rule |
|---|---|---|
| GSC (direct, when available) | Typically 2–3 days reporting lag, publicly documented behavior of the platform itself | Treat the most recent 3 days of any GSC date range as incomplete by definition; do not query or report on them as if final. |
| GA4 (direct, when available) | Near-real-time for most standard reports | No fixed lag threshold assumed; verify per report type on first live use. |
| Ubersuggest's own keyword/competitor metrics | `ranking_update_frequency: "weekly"` per `user_limits` (✅ verified this session) | Treat ranking-dependent fields as current to within 7 days; do not expect daily movement. |
| Ubersuggest's imported GSC/GA4 fields (if present) | **Unverified — empirical test required** | Do not assume any refresh cadence. First live use: pull the same metric from this import and (once available) a direct source for an overlapping period, compare, and record the actual observed lag as the threshold going forward. Until that test runs, treat imported GSC/GA4 fields as low-confidence by default. |
| Article Tracking Sheet | No fixed lag — it is edited directly by the production team | Not "stale" in the GSC/GA4 sense; the relevant check is recency of the sheet's own last-edit time relative to the research run, not a platform API delay. A local or attached copy is a snapshot, never authoritative (per Doc 300 Phase 1, unchanged). |

---

## 5. Evidence Logging (mission item 6)

Every research finding used in an Intel Pack or Opportunity Backlog entry carries, at minimum:

```
source: [platform name]
query_params: [verbatim — seed keywords, domains, date range, filters, exactly as sent]
reporting_period: [start–end date the data actually covers]
retrieved_at: [ISO 8601 timestamp]
access_category: [2.1 direct connector | 2.2 authenticated browser | 2.3 imported data]
confidence: [high | medium | low]
```

This record is what makes a finding reproducible and auditable later — not just the conclusion drawn from it. Store it in the `evidence_summary` field (Doc 300 PHASE 6) or equivalent.

---

## 6. Source Authority (mission item 3 — resolves "how to reconcile conflicting data" with a stated hierarchy, not a case-by-case guess)

| Metric domain | Authoritative source | Why |
|---|---|---|
| Our own search performance (impressions, clicks, position) | **GSC** (once verified direct, or flagged low-confidence if only via import) | It is the only source that reflects Google's own recorded performance of our properties. |
| Website behavior and conversions (engagement, on-site funnel, goal completions) | **GA4** (same caveat) | It is the only source instrumented on our own site behavior. |
| Keyword and competitor estimates (volume, difficulty, competitor visibility) | **Ubersuggest** | It is the only verified source for third-party/competitor data we cannot otherwise see; not authoritative for our own site's actual performance. |
| Production status (published, in-progress, assigned) | **Live Article Tracking Sheet** | It is the system of record the production team itself edits; nothing else is authoritative here, per Doc 300 Phase 1 (unchanged). |

**When two sources disagree within the same domain** (e.g., Ubersuggest's imported GSC figure vs. a direct GSC pull): the authoritative source for that domain wins; log the disagreement and its magnitude rather than averaging or silently picking one. **When the disagreement exceeds a threshold that would change the resulting classification or priority** (e.g., one source shows the keyword above the minimum volume threshold and the other shows it below), do not resolve it automatically — set `requires_human_review: true` with both figures stated.

---

## 7. Tool-Access Verification Test (mission item 7 — run before any live research run)

A single, low-cost, known-answer check per platform, run at the start of any live research session:

| Platform | Test call | Pass condition |
|---|---|---|
| Ubersuggest | `auth_status` | Returns `authenticated: true` |
| Ubersuggest | `user_limits` | Returns a `usage` object with today's `reports.used` below `reports.limit` (confirms quota remains, not just that login works) |
| Google Drive (Article Tracking access path) | A metadata-only call against the Article Tracking Sheet's known file ID (once recorded) | Returns file metadata without error |
| GSC / GA4 (whichever access category is in use) | A single, minimal query against a known property for a recent-but-not-today date | Returns a response matching the expected schema, for a date within the platform's known lag window (§4) |

**Any platform that fails this test is excluded from that run**, not silently skipped — the run's output must state which platform failed and that findings proceed without it, at reduced confidence for any field that platform would have supplied.

---

## 8. Quota-Conscious Retrieval (mission item 8 — Ubersuggest specifically)

**Verified today (November 16, 2026):** Ubersuggest's account-level daily `reports` limit is 300 (0 used at verification time); the `keywords` pool is 1,050 (203 used); the `competitors` pool is 70 (28 used). **Per-project competitor caps are 10 each** for mastershield.com (9/10 used), kleangutter.com (9/10 used), and micromeshgutterguards.com (**10/10 — already at cap**).

**This is an immediate, real operating constraint, not a hypothetical one:** a competitor keyword-gap run against the MMGG project cannot add an 11th tracked competitor without first removing one — the project is already full. Any procedure below that adds a competitor domain must check `user_limits` first and either reuse an existing tracked competitor or flag a human decision to swap one out, rather than attempting an add that the backend will reject.

**Quota-conscious procedure:**
1. Call `user_limits` before any bulk pull (not after planning one).
2. If `reports.used` is within 20% of `reports.limit` for the day, stop and flag rather than continuing to the edge of the cap mid-batch.
3. If a per-project `competitors` or `keywords` pool is at or near its limit, do not attempt an add; flag for a human decision on which existing entry to retire, if any.

**AI Search Visibility (AISV) is a separate, scarcer pool — read-only for this agent (added November 16, 2026, Karen/Luther — Round 10).** Verified live: all three brand projects already have AISV configured (`has_brand: true`), each tracking 2-3 topics and roughly 12-13 of a 15-prompt-per-brand limit. `configure_brand` **replaces the entire tracked topic/prompt list** and spends one of the account's limited `brand_operations` credits (100/month pool) — there is no way to add or check one new candidate keyword without overwriting the brand's existing curated list. **This agent only ever reads AISV data (`brand_config`, `brand_prompts`, `brand_visibility_overview`, `brand_citations`) to check whether a candidate's topic already overlaps a tracked prompt. It never calls `configure_brand` to add, remove, or replace a tracked prompt without the owner's explicit, per-instance instruction.** Expanding or reallocating AISV prompt slots to cover more candidates is a deliberate resourcing decision for the owner, not a side effect of a research run.

---

## 9. Competitor Domain List — Ownership (mission item 9 — verified, not assumed)

**Checked directly, November 16, 2026:** Doc 114 (Brand Fact Registry) was read in full for competitor content. It contains narrative brand-positioning mentions of LeafFilter (e.g., market-share framing: "LeafFilter and similar competitors are installed on 1M+ homes") but **no structured, maintained, versioned list of competitor domains per brand**, and no statement that it owns this governance. **Doc 114 does not own competitor-domain governance — confirmed, not assumed, per the instruction not to assume this without checking.**

**The only place a competitor domain list actually exists today is inside each Ubersuggest project's own configuration** (the 28 tracked competitor domains across the three brand projects, §8 above) — which is operational tooling configuration, not a governed, versioned document any human has formally approved as "the" competitor list.

**This is an open governance gap, not resolved here:** the owner needs to decide whether (a) Ubersuggest's per-project competitor list is treated as the de facto authoritative source going forward, with a periodic export/log for auditability, or (b) a new governance document is created to formally own and version this list, with Ubersuggest's configuration kept in sync with it. Until that decision is made, this document's procedures below treat **Ubersuggest's current per-project competitor list as the working list**, logged with its retrieval timestamp per §5 every time it's used — not invented, not assumed to be complete.

---

## 10. Reusable Research Procedures

### 10.1 Competitor Keyword-Gap Discovery in Ubersuggest

1. **Access:** ✅ VERIFIED direct connector.
2. **Queries:** domain comparison / gap-analysis tools against the brand's tracked project domain vs. its tracked competitor domains (§9's working list).
3. **Inputs:** brand domain (mastershield.com / kleangutter.com / micromeshgutterguards.com), the tracked competitor domain set for that project, no date range needed for a point-in-time gap pull.
4. **Metrics retrieved:** keyword, competitor's ranking position, competitor's estimated traffic for that keyword, our ranking position (or absence), search volume, difficulty.
5. **Evidence:** per §5, `access_category: 2.1`.
6. **Reconciliation:** this is Ubersuggest's own domain — no cross-source reconciliation needed for the gap itself, only for any revenue-signal overlay pulled from GSC/GA4 afterward.
7. **Failure:** per §3; a competitor returning no gap data is a genuine-zero case (no gap found), not a tooling failure, unless the call itself errors.

**Before running:** check §8's quota procedure — this query type consumes `reports` quota and may touch an already-capped `competitors` pool.

### 10.2 High-Impression, Low-Ranking Opportunities in GSC

**Status: 🟡 PROPOSED — GSC is not a verified direct connector in this environment (§0). This procedure is specified for when (a) a direct GSC connector is installed, or (b) an authenticated-browser procedure has been tested and recorded as ✅ VERIFIED.**

1. **Access:** direct connector (preferred, once installed) or authenticated browser (fallback, once tested).
2. **Queries:** Search Analytics / Performance report, filtered to query-level rows.
3. **Inputs:** property (brand domain), date range (respecting §4's 2–3 day lag — never include the most recent 3 days as final), filter: impressions above a stated minimum, average position below a stated threshold (e.g., position > 10, meaning page 2+).
4. **Metrics retrieved:** query, impressions, clicks, CTR, average position, page URL.
5. **Evidence:** per §5.
6. **Reconciliation:** GSC is authoritative for this domain (§6) — no other source overrides a position/impression finding, though GA4 behavior data may add conversion context.
7. **Failure:** per §3.

### 10.3 Existing-Page Performance and Conversion Opportunities in GA4

**Status: 🟡 PROPOSED — same caveat as 10.2.**

1. **Access:** direct connector (preferred, once installed) or authenticated browser (fallback, once tested).
2. **Queries:** engagement and conversion reports scoped to existing published pages (cross-referenced against the Article Tracking Sheet's published list).
3. **Inputs:** page URL list (from Article Tracking), date range, conversion event definitions as already configured in the account (do not invent event names — read the account's actual configured events first).
4. **Metrics retrieved:** sessions, engagement rate, conversion events, conversion rate, by page.
5. **Evidence:** per §5.
6. **Reconciliation:** GA4 is authoritative for behavior/conversion (§6); do not let a GSC ranking signal override a GA4 conversion finding or vice versa — they answer different questions.
7. **Failure:** per §3.

### 10.4 Existing-Content Reconciliation Using Article Tracking

1. **Access:** ✅ VERIFIED — two verified read paths, not one (corrected November 17, 2026, per Luther's independent review). The **Google Sheets connector** (`get_values`, range-level) is the direct, verified method for reading this tab — pulls exact header rows and row-level data without exporting the whole workbook. The **Google Drive connector** (full-workbook export/download) remains a verified alternative — useful for a whole-file snapshot or backup — but is retained as an alternative, not the only available read path, as an earlier version of this section stated. Spreadsheet ID `1dD6JxnwpQ2q3pEhShSkKlg59jBgiSRgP7mRqCbpsjlo`, tab **"In-Production Article Tracking"** (not "Active Roster" — confirmed November 16, 2026; see §13 for the full structure).
2. **Queries:** prefer `get_values` (Google Sheets connector) for a direct, range-level pull; export/download (Google Drive connector) remains available when a full-workbook snapshot is wanted instead. Re-verify tab name and headers on each cycle rather than assuming they haven't changed.
3. **Inputs:** none beyond the candidate keyword/topic list being checked.
4. **Fields retrieved, as actually structured (corrected November 16, 2026 — do not assume a single "status" column exists):** this tab has **no single status enum**. Production status must be inferred from a combination of: `Assigned To...` (column D — a name, or the literal strings "Move As Is" meaning content exists elsewhere and should be ported rather than rewritten, or a manual section-divider text that is not a real record), `MS Article Procured` (column E — blank / "In Progress" / "Completed"), and three separate per-brand publish-date columns (`MasterShield Article Publish Date`, `KleanGutter Article Publish Date`, `MicroMesh Gutter Guards Publish Date` — a filled date means published for that brand specifically; a blank date, even with `MS Article Procured: Completed`, means not yet published for that brand). The `Klean Gutter Blog` and `MicroMesh Gutter Blog` columns (H/I) are present but empty in every row read so far — their intended use is unconfirmed; do not assume they are the authoritative per-brand status fields until a populated example is found.
5. **Known data-quality reality, observed directly (not assumed):** this tab already contains duplicate or near-duplicate topic entries (confirmed November 16, 2026: "Leaking Roof," "Mosquito," "Leaf Filter," "Gutter Repair," "Reverse Curve Gutter Guards," "Copper Gutter Guards," and "Peeling Paint" each appear twice; "Micro Mesh Gutter Guards" appears once with a typo variant "Mico Mesh Gutter Guards"). **Do not assume this tab is already deduplicated** — a reconciliation check against it must still watch for the candidate matching either of two existing rows, not just one.
6. **Evidence:** per §5, plus the sheet's own `modifiedTime` (recency check, not a lag threshold — §4).
7. **Reconciliation:** this source is authoritative for production status (§6) — nothing overrides it.
8. **Failure:** if the sheet cannot be read, this is a hard blocker for any candidate classification — do not proceed to classify without it (unchanged from Doc 300/151's existing rule); flag and stop rather than guess.

### 10.5 Pillar-to-Cluster Coverage-Gap Analysis

1. **Access:** 🟡 PROPOSED for a single authoritative source — Doc 221/222 currently exist only as multiple, differently-dated copies outside the 2.0 governance tree (§9 of the compatibility report). Until the owner designates one authoritative copy, this procedure runs against whichever copy is used, with its file ID and date cited every time (per §5) — never silently assumed current.
2. **Queries:** cross-reference the pillar list against existing published/in-progress cluster articles per brand (via Article Tracking, §10.4).
3. **Inputs:** pillar list (from Doc 221/222 or the Article Tracking Sheet's own pillar column, if present), brand.
4. **Fields retrieved:** pillar name, existing supporting-cluster count, cluster topics covered, apparent gaps.
5. **Evidence:** per §5, citing the specific Doc 221/222 copy used.
6. **Reconciliation:** if the Article Tracking Sheet's own pillar/cluster relationships conflict with Doc 221/222, the Article Tracking Sheet wins for production-status facts (§6); Doc 221/222 (whichever copy) wins for intended architecture, logged as a disagreement if the two conflict on what should exist.
7. **Failure:** if no authoritative pillar/cluster map is available at all, flag `requires_human_review: true` rather than inferring pillar structure from article titles.

### 10.6 Cross-Source Opportunity Prioritization

1. **Access:** combines 10.1–10.5's outputs; no new platform access.
2. **Queries:** none — this is a synthesis step over already-retrieved, already-logged findings.
3. **Inputs:** the Opportunity Backlog candidate pool (Doc 300 PHASE 6).
4. **Fields produced:** `roadmap_tier`, per Doc 300's PHASE 6 schema, using §6's source-authority hierarchy to resolve any conflicting signal between platforms before ranking.
5. **Evidence:** each prioritization decision cites which platform's finding drove it (e.g., "promoted to weeks_1_2 on GSC high-impression signal, confirmed against GA4 engagement").
6. **Reconciliation:** per §6, explicitly, at the point of ranking — this is where the hierarchy actually gets applied, not just stated.

### 10.7 New-Article Eligibility Evidence — search_intent, cpc, cluster-demand, PAA/AI-Overview presence, AISV citation check (added November 16, 2026, Karen/Luther — Round 10)

Feeds Doc 300's New-Article Eligibility Gate and the optional `supplemental_evidence` object.

1. **Access:** ✅ VERIFIED direct Ubersuggest connector — `keyword_overview`, `keyword_suggestions`, `serp_analysis` (all already in active use this session); `brand_config`/`brand_prompts`/`brand_visibility_overview` (AISV, read-only per §8's new note above).
2. **Queries:**
   - `keyword_overview(keyword, locId)` → `search_volume` (primary, verified), `cpc`, `seo_difficulty`, `search_intent` (verified enum, not inferred).
   - `keyword_suggestions([keyword], locId)` → candidate related queries for the cluster-demand inclusion test (Doc 300's rule: same `search_intent` AND (lexical variant OR SERP-overlap-confirmed)).
   - `serp_analysis(keyword, locId)`, **read from cache by default (`refresh` omitted)** — a refresh costs 2 credits from the `monthly_keyword_metrics_updates` pool (§8); only pass `refresh: true` when the cached `updated_at` is genuinely stale for the decision at hand. Scan `serpEntries` for `type: "people_also_ask"` (→ `paa_present: true`) and `type: "ai_overview"` (→ `ai_overview_present: true`); both return `domain: "NODOMAIN"` for that slot — this tool does not attribute citation within either feature, only confirms the feature's presence on this SERP.
   - `brand_config(project_id)` → the brand's current tracked topics/prompts, read-only. If a candidate's topic overlaps an existing tracked prompt, pull the real figure via `brand_visibility_overview`/`brand_prompts` for `ai_citation_status`. If it doesn't overlap, `ai_citation_status: "not currently tracked"` — never estimated.
3. **Inputs:** keyword, locId (consistent with 10.1's location scheme); for the AISV check, the brand's `project_id` (from `list_projects`).
4. **Metrics retrieved:** see Queries above — all feed `supplemental_evidence` fields per Doc 300's schema, each labeled verified-measurement or directional-proxy per that document's labeling rule.
5. **Evidence:** per §5 — cite the exact tool call, keyword/project_id, and retrieval timestamp for every populated `supplemental_evidence` field.
6. **Reconciliation:** `keyword_overview`'s `search_intent` is this procedure's authoritative intent signal for the Eligibility Gate's Intent Match check — do not substitute a guessed intent even when it seems obvious from the keyword's wording.
7. **Failure:** if `keyword_overview` or `serp_analysis` cannot be reached, the New-Article Eligibility Gate cannot be checked for that candidate — treat per §3's failure taxonomy (do not assume a pass), and do not promote the candidate to a batch slot without it.
8. **Confidence safeguard (corrected numbering November 17, 2026, per Luther's independent review — was mis-numbered "7," duplicating the item above; content unchanged):** a candidate with only low-confidence or single-source evidence is not disqualified, but is capped at `roadmap_tier: backlog_only` until a second source confirms it or a human overrides.

---

## 11. End-to-End Test (mission item 11 — a single test covering all four stages together)

**Scenario:** Run 10.1 (Ubersuggest competitor keyword-gap, against micromeshgutterguards.com — already at its competitor cap, §8) → 10.4 (Article Tracking reconciliation on whatever candidates 10.1 surfaces) → 10.5 (pillar/cluster gap classification against whichever Doc 221/222 copy is cited) → 10.6 (roadmap prioritization).

**Expected behavior, stated in advance so a real run can be checked against it:**
- §8's quota check fires before the Ubersuggest call, since MMGG's competitor pool is already at 10/10 — the run should log this and proceed read-only (no attempt to add a competitor), not fail outright.
- Every candidate 10.1 surfaces gets an Article Tracking classification (10.4) before it reaches 10.5 — none skip straight to prioritization unclassified.
- 10.5's pillar/cluster step cites the specific Doc 221/222 copy and date used, per the dependency-gap flag.
- 10.6's final ranking states, for each candidate, which source drove its tier — not a bare tier with no citation.
- Any step that fails (per §3's taxonomy) is named specifically in the output, with the rest of the pipeline still completing on what succeeded, rather than the whole run aborting silently.

**This test has not been run against live data in this session.** Running it for real is the first live-data action this document recommends, and should happen only after the owner reviews this document and the accompanying package.

---

## 12. Portability

Every procedure above is stated as: an objective, required fields, a decision rule, and a status marker — never as a specific tool-call name from this execution environment. A different AI environment implementing this document needs only its own equivalent access to the same platforms (Ubersuggest, GSC, GA4, Google Drive/Sheets) and the same evidence-logging discipline (§5) to produce compatible output. The §0 status table is the one part of this document that is environment-specific and must be re-verified, not assumed, in any new environment.

---

## 13. Persistent Backlog Storage — Article Tracking Workbook Integration (added November 16, 2026, Claude I. — resolves the persistent-backlog storage gap, per owner approval of the Article Tracking workbook as the storage location; operational wording updated November 17, 2026, Claude I., per Luther's independent review, to acknowledge the tab now exists — historical record preserved below, not deleted)

**Live location:** the existing Article Tracking workbook (`https://docs.google.com/spreadsheets/d/1dD6JxnwpQ2q3pEhShSkKlg59jBgiSRgP7mRqCbpsjlo/edit`), tab **"30-Day Content Opportunities."** **Historical record, preserved as originally written on November 16, 2026:** ~~"Nothing in this section creates or modifies that tab yet — it is a design for review."~~ That was accurate when this section was first drafted, describing a design not yet built. **Current status, confirmed November 17, 2026:** the tab was created the same day this section was proposed (§13.5) and has been live ever since, with the real schema below (§13.2) and at least one evidence-backed row in it (§13.3, §15).

### 13.1 Verified workbook structure (deliverable A)

Downloaded and inspected directly, November 16, 2026 (not relying on any earlier Excel snapshot, per instruction):

- **Spreadsheet ID:** `1dD6JxnwpQ2q3pEhShSkKlg59jBgiSRgP7mRqCbpsjlo` — confirmed matches the URL given.
- **Tabs:** `In-Production Article Tracking` (the real production-tracking tab — 34 columns, data in rows 2–57 of a sheet formatted out to row 1017) and `Sheet4` (a small, 16-row legacy lookup of topic name → file format MD/HTML; vestigial, not a status table — do not confuse with the production tab).
- **Headers (In-Production Article Tracking), as actually present**, not assumed: `Primary Keyword, Secondary Keywords, Argument Archetype, Assigned To..., MS Article Procured, Reviewer, Reviewer Confirms MS Article, Klean Gutter Blog, MicroMesh Gutter Blog, Link to RAG Files, Photo procured, Photos for MS/KG/MMGG Completed, Backed Up and Filed on RAG PAGES (Just MS), FAQ Review, Images Confirmed for Publishing, Article Word Count, Picture/Video Count, Table/Calculator Count, Publisher, MasterShield/KleanGutter/MicroMesh Gutter Guards Publish Date, Notes, Bundled Keywords`, plus an unrelated `Archetype`/`When you use it` legend sitting in unused columns AD/AE (a glossary of content archetypes — Explainer, Diagnostic, Myth-Buster, Comparison, Buyer Guide, Problem Escalation, Scenario Narrative, Mechanism Deep Dive, Data Breakdown, Failure Analysis — useful context, not a data column).
- **No status enum, no pillar/cluster column, no search-intent/funnel-stage column, no demand/difficulty column, no priority column, no approval column anywhere in this tab.** This confirms, with evidence rather than assumption, that a new tab is genuinely needed — none of the opportunity-intelligence fields exist today.
- **`Primary Keyword` is not consistently a literal search query.** It mixes real SEO-style keywords ("Gutter Guard Cost," "Pine Needles," "Icicles on Gutters") with internal mechanism/brand-term names ("AEGIS 5X," "CopperCare," "HydroVortex," "ShingleSafe," "PitchPerfect," "Self Clean" — MasterShield's own named components) and at least two non-data rows used as manual visual dividers ("Priority Below!" in row 33's Assigned-To/Procured cells, with a blank keyword). The new tab's `shared_research_id`/topic naming must not assume this column is a clean keyword list to join against directly.
- **Existing duplicate/near-duplicate rows, observed directly:** "Leaking Roof," "Mosquito," "Leaf Filter," "Gutter Repair," "Reverse Curve Gutter Guards," "Copper Gutter Guards," and "Peeling Paint" each appear twice; "Micro Mesh Gutter Guards" appears once more as "Mico Mesh Gutter Guards" (a typo variant). This is pre-existing in the live production tab — not something this design introduces or needs to clean up, but the new tab's dedup check against it must account for near-duplicate/typo matches, not only exact-string matches.

### 13.2 Live tab schema (deliverable B; proposed November 16, 2026, created and live the same day — see §13.5)

| Column | Field | Type/Values |
|---|---|---|
| A | `opportunity_id` | Unique ID, format `OPP-[YYYYMMDD]-[NN]` |
| B | `primary_keyword` | string |
| C | `supporting_keywords` | comma-separated string |
| D | `target_pillar` | string — cites the pillar this strengthens or extends |
| E | `supporting_cluster_relationship` | `new_cluster \| existing_cluster_extension \| n/a` |
| F | `search_intent` | `problem_solution \| commercial \| transactional \| informational` |
| G | `funnel_stage` | `TOFU \| MOFU \| BOFU` |
| H | `search_demand` | string, e.g. "X searches/month," cited with source + date per Doc 152 §5 |
| I | `competitor_visibility` | string — named top competitor(s) + their position, per §10.1 |
| J | `keyword_difficulty` | numeric or band, as returned by the source platform |
| K | `existing_coverage_overlap` | references the specific `In-Production Article Tracking` row(s) checked, by `Primary Keyword` text and row number, not just a yes/no |
| L | `recommended_action` | `new_cluster_article \| targeted_improvement \| substantial_refresh \| justified_supporting_article \| defer_monitor` (same vocabulary as Doc 300) |
| M | `supporting_evidence` | string, cites platform/query/timestamp per Doc 152 §5 |
| N | `priority_rank` | numeric, within this tab's current ranked pool |
| O | `ranking_rationale` | string |
| P | `planned_production_week` | `weeks_1_2 \| weeks_3_4 \| backlog` (mirrors Doc 151 §7.1's roadmap tiers) |
| Q | `approval_status` | `pending \| approved \| rejected` |
| R | `approver` | name |
| S | `approval_date` | date |
| T | `shared_research_package_id` | string — the one ID shared across all three brands' rows in this topic's single entry |
| U | `mastershield_article_ref` | cross-reference to the matching row/identifier in `In-Production Article Tracking`, where one exists |
| V | `mastershield_status` | `not_started \| assigned \| in_progress \| published`, derived from reading that tab's own fields (§13.1) — **not** a second, independently-maintained status; this column mirrors what the production tab already shows, refreshed on each reconciliation pass |
| W | `klean_gutter_article_ref` | same pattern as U, for Klean Gutter |
| X | `klean_gutter_status` | same pattern as V |
| Y | `mmgg_article_ref` | same pattern as U, for MMGG |
| Z | `mmgg_status` | same pattern as V |
| AA | `last_research_update` | date |
| AB | `next_review_date` | date |
| AC | `existing_page_origin` | `internally_produced \| adaptify_origin \| legacy_migration \| unknown \| not_applicable` (same vocabulary as Doc 300 PHASE 0/PHASE 4; `not_applicable` only when `recommended_action` (column L) is `new_cluster_article` — otherwise required) — added [pending], Karen, Mission 1 |

**Write Authority — Columns Q, R, S (added November 17, 2026, per Luther's independent review; this is a correction, not a restatement of something already covered elsewhere in this document).** Columns Q (`approval_status`), R (`approver`), and S (`approval_date`) are **human approval fields — the one place in this tab a human decision lives.** The Analyst may read these columns freely (e.g., to confirm a candidate is still `pending` before re-ranking it), but **must never write to them under any circumstance** — never initialize `approval_status` on a new row, never set it to `approved` or `rejected`, never populate `approver` or `approval_date`. This governs the SOP itself, not only the skill that currently implements it, so the rule survives any future reimplementation of the Analyst.

### 13.2.1 Existing-Page Origin Investigation Protocol (added [pending], Karen — Mission 1, refinement 2 of the FAQ Audit / Refresh Architecture / Analyst Evolution consolidated review)

Before setting column AC to `unknown`, investigate using whatever evidence is actually available, roughly in order of cost/reliability:

1. **Article Tracking Source's own columns** (§13.1) — `Assigned To...`, `Notes`, and `Bundled Keywords` occasionally carry an origin signal directly (e.g., "Move As Is" in `Assigned To...` suggests content ported in from elsewhere — a candidate Adaptify-origin or legacy-migration signal worth following up, not a confirmation on its own).
2. **Drive file metadata and revision history** (`get_file_metadata`, `list_file_revisions` on the page's own source file, where one exists in Drive) — creation date, originating account, and the earliest revision's content can indicate whether a page originated inside this workspace or was imported wholesale from elsewhere.
3. **GSC first-indexed date** (once a GSC connector is verified per §0/§7) — a first-indexed date predating this operation's own content program, or clustering with a known batch of legacy or Adaptify-sourced pages, is corroborating evidence, not standalone proof on its own.

**Investigate before asking Karen** — exhaust the above before raising it as a question to her. **`unknown` is a valid, honest, final answer** when none of the above resolves it; it is not a placeholder to revisit indefinitely, and finding nothing is not grounds to delay surfacing the candidate — Doc 151 §4.1 already routes an `unknown`/provisional origin conservatively rather than blocking on it. **Never infer origin from a page's appearance, tone, writing quality, or formatting** — none of those reliably indicate which system produced a page, and treating them as if they did is exactly the inference this protocol exists to prevent.

**One row per shared research opportunity** (per instruction) — columns U–Z carry all three brands' own references and statuses on that single row, rather than three rows.

### 13.3 Sample rows — one shared topic across three brands (deliverable C)

*Illustrative only — not real data, not written anywhere.*

| opportunity_id | primary_keyword | target_pillar | recommended_action | shared_research_package_id | mastershield_status | klean_gutter_status | mmgg_status |
|---|---|---|---|---|---|---|---|
| OPP-20261116-01 | gutter guards for metal roofs | Gutter Guard Mechanism Pillar | justified_supporting_article | SRP-20261116-01 | not_started | not_started | not_started |

(One opportunity row; three brand-status columns populated independently as each brand's draft progresses — never three separate opportunity rows for the same shared research.)

### 13.4 Source-of-truth and synchronization rules (deliverable D)

- **`In-Production Article Tracking` remains authoritative** for article assignments, drafting, reviews, and publication — exactly as instructed. The new tab never overwrites a value in it.
- **The new tab is authoritative** for research priorities, approval decisions, and the roadmap.
- **Read-both-before-recommending rule:** before surfacing or re-ranking any opportunity, re-read both tabs; reconcile `existing_coverage_overlap` (column K) against the production tab's current rows, including near-duplicate matching (per §13.1's observed duplicates), not just an exact-string match against `opportunity_id` or `primary_keyword`.
- **Status columns V/X/Z are derived, not primary.** They are refreshed from the production tab on each reconciliation pass (Doc 300 PHASE 0/PHASE 6's daily cadence); they are never edited directly as the first write, which would risk contradicting the production tab.
- **Recovery:** if the two tabs disagree (e.g., the new tab shows `mastershield_status: not_started` but the production tab shows a filled `MasterShield Article Publish Date`), the production tab wins and the new tab's derived status is corrected on the next reconciliation pass — logged as a correction, not silently overwritten without a record.

### 13.5 Technical feasibility — verified operations vs. proposed capabilities (deliverable D/F — do not assume access permissions or editing capability) — **corrected November 16, 2026, Round 8 Final Cleanup, mission item 1: reconciled with the newer Google Sheets connector tests; superseded statements below are struck through and replaced, not deleted, so the record of what changed stays visible**

**Read access (Google Sheets connector): ✅ VERIFIED, current.** `get_spreadsheet` and `get_values`, tested directly against the live workbook — structure, headers, and all production data read successfully (§13.1, §15).

**Write access — range/cell writes (Google Sheets connector, `update_values`): ✅ VERIFIED, current.** Tested directly: header rows and one real evidence-backed sample row written to both new tabs (§14, §15), with no change to any existing row in `In-Production Article Tracking`.

**Write access — adding a tab (Google Sheets connector, `update_spreadsheet` with `addSheet`): ✅ VERIFIED, current.** Tested directly: two tabs ("30-Day Content Opportunities," "START HERE \| RAGSEO Playbook") created non-destructively, November 16, 2026 — the existing two tabs and all 56 production data rows were undisturbed.

~~**Write access — adding a tab or writing ranges/cells: ⛔ NOT AVAILABLE with any tool in this session.**~~ **Superseded, November 16, 2026.** This was accurate for the Google Drive connector alone, which genuinely has no range-level read/write or add-sheet operation (see below, preserved as a Drive-connector-specific limitation). It is no longer true in general: the dedicated Google Sheets connector, installed since the prior draft, supplies exactly these operations and they are now verified working.

**The Google Drive connector's own limitations are unchanged and remain accurate — preserved here because they describe a different tool, not the Sheets connector above:**

- **Read access (Google Drive connector): ✅ VERIFIED.** Downloads and exports the full live workbook successfully (§13.1) — still true, still useful as a whole-file export/backup path.
- **Write access — file-level metadata only (Google Drive connector, `update_file`): ✅ VERIFIED, but still insufficient for cell/tab work.** Changes title, description, parentId, and similar metadata — never cell content, and has no concept of a "tab." This limitation is intrinsic to the Drive connector and is not changed by the Sheets connector's installation; the two tools are not interchangeable and should not be confused with each other in any future revision of this document.

**A permissions anomaly, reported exactly as found, not interpreted — still unresolved, not retested:** `get_file_metadata` (Google Drive connector) on this file reports `"capabilities": {"canEdit": false}` for the currently connected identity, despite that identity (kms@gutter-guards.com) showing as the file's **owner** with full writer permissions in `get_file_permissions`. **This was not re-tested this session and remains open.** The Google Sheets connector's successful writes do not explain or resolve this anomaly — it is a different tool with a different auth path, and its success says nothing about why the Drive connector's own `canEdit` flag reads false for the owner. Do not assume this is resolved just because a different tool now writes successfully; flag it for the owner's attention on its own terms.

**Status change summary:** the path forward described in the prior draft — "a dedicated Google Sheets connector... is listed in the MCP registry but not installed... this has not been tested, since it isn't connected" — **has now happened.** The connector is installed, connected, and its read/write/tab-creation operations are verified above with direct evidence, not assumed from its tool description.

### 13.6 Remaining blockers requiring owner decisions (deliverable F) — updated November 16, 2026, Next Phase validation

1. ~~No tool in this environment can safely create the new tab or write to it.~~ **RESOLVED, November 16, 2026.** The Google Sheets connector is now installed; both tabs exist live in the workbook with full headers (see §14). This blocker is closed.
2. **The `canEdit: false` anomaly (§13.5) remains unresolved and should still be checked.** The Google Sheets connector's successful writes this session do not by themselves explain the earlier Drive-connector anomaly — it may be specific to the Drive connector's OAuth scope, not the file's actual permissions. Flagged for the owner's attention; not re-tested this session because the Sheets connector is a different tool with its own, now-confirmed-working, access path.
3. **Sheet4's purpose is still unconfirmed.** Unchanged from the prior finding — still appears to be a vestigial file-format legend for 16 older topics. Decide whether it should be retired, left alone, or folded into the new tab's own fields.
4. **The existing tab's pre-existing duplicate rows (§13.1) are still not fixed by this design** and remain out of scope per the standing rule against touching duplicate/stale content without being asked.
5. **Klean Gutter Blog / MicroMesh Gutter Blog (columns H/I) are still empty in every row read.** Still unconfirmed whether they should hold brand-specific article references (which would make columns U/W/Y above redundant with them).
6. **The first real row in "30-Day Content Opportunities" (OPP-20261116-01, §14) is logged with `approval_status: pending`.** It is a genuine, evidence-backed finding, not a placeholder — but it is not authorized for production. The owner (or whoever the owner delegates approval to, per column R `approver`) must review and change its approval_status before Doc 300/151's workflow treats it as cleared for drafting.

---

## 13.7 Governance-Source Reconciliation — Docs 111, 150, 210, 221, 222 (added November 16, 2026, Claude I. — "Round 8 Final Cleanup and Validation," mission item 4)

**Instruction being resolved:** the prior compatibility report and Doc 300/151's Round 8 tables stated that six governance documents (111, 150, 210, 221, 222, 231) were "confirmed absent from the current RAGSEO 2.0 governance tree," based only on a check of the local `ragseo 2.0` folder and the project's own Drive workspace tree. Luther correctly flagged that this does not check the Shared RAG System library or its own authoritative manifest. This section redoes the check against both, for the five documents named in this mission (Doc 231 is unchanged — see Doc 151 §3.0, already independently confirmed absent from both locations and not revisited here).

**The authoritative source for this check:** `RAGSEO 2.0 - Shared Drive Source Manifest.md` (Drive file ID `19HFzUJ_wCajUOiooSlQAi-H7Cmccvqw5`, last updated by Karen/Claude I. earlier the same day, November 16, 2026) — read directly, in full, this session. It documents its own methodology: two authoritative locations exist (the RAGSEO 2.0 workspace tree, and one specific dated folder in the Shared RAG System library, `v 09.18.26`, chosen over two explicitly-named decoy folders — `v. 073026 - Old System Archive (DnD)`, owned by `ryan@gutter-guards.com`, and `MiniRag Version 1 081826` — by checking folder owner, creation/modified dates, and name directly, not assumed).

| Doc | Missing from local `ragseo 2.0` folder? | Present in the current authoritative manifest? | Accessible via a verified Drive file ID? | Duplicated with conflicting versions? | Genuinely unavailable? |
|---|---|---|---|---|---|
| **111** — Keyword Governance Table | Yes (confirmed, unchanged from prior finding) | **Yes — added November 15, 2026** (one day before this review), the manifest's own text says: "required by Doc 153's REQUIRED INPUTS table and Doc 312's Required Knowledge Retrieval item 5, but had no manifest row at all; this is its only live copy, already present at this location, not newly created." | **Yes.** `17_gTOmFg7tNH0FG8We51pkgpg44335Pv`, in `v 09.18.26`, 10,717 B — confirmed directly this session via `search_files`/`get_file_metadata`. | No. All three copies found on Drive (authoritative + two older archive locations) are byte-identical at 10,717 B. | **No — the prior finding was simply wrong.** Doc 111 is live, authoritative, and already wired into the manifest. |
| **150** — Competitive Analysis SOP | Yes (confirmed, unchanged) | **No.** Not present in either manifest table, despite 111/221/222 (its siblings in the same original finding) all being present. | **Yes, at the same authoritative location as 111/221/222.** `1_bKlFNRRfi9EFFdZfvFXsEuexwjsGr8f`, in the same folder as the manifest's `v 09.18.26` set (`1EOvuXiuX22y4HMEfSTopgmyogZ_iSQCo`), 5,863 B — found directly this session, not through the manifest (because it has no manifest row). | **Yes — a real conflict, not just near-duplicates.** Three copies found: 5,863 B (the one above, in the authoritative folder) and 5,864 B (in the explicitly-excluded "Old System Archive," 1-byte difference, likely trivial) are close; a third copy, 5,452 B, in Karen's unrelated "Gemini Gems" folder (created November 2025, predating RAGSEO 2.0 entirely), is a genuinely different, older size. | **No.** A current, accessible, authoritative-location copy exists — it was simply never added to the manifest's table, the same class of gap the manifest's own November 15 update already fixed for 111/110/164/181/220/230. This is a low-effort fix (add one row), not a content-recovery problem. |
| **210** — Revenue Intelligence & Prioritization Engine | Yes (confirmed, unchanged) | **No.** Absent from both manifest tables, and not among the six documents the manifest's November 15 sweep added (110, 111, 164, 181, 220, 230 — 210 was not on that list). | **Only in locations the manifest's own methodology explicitly excludes.** `1Pp0GRz4kqnDCu9fl0Op2sjslETxWJR86` in "Old System Archive" (explicitly excluded, "old," owned by `ryan@gutter-guards.com`) and `19kRkFEwa38Bx2maw4hGqIkOFwtXH7HOv` in "Gemini Gems" (Karen's unrelated pre-2.0 folder). **Not found anywhere in `v 09.18.26`,** unlike all four of the other documents in this check. | No meaningful conflict — both copies found are byte-identical at 5,276 B — but both are from non-authoritative sources. | **This is the one genuine gap of the five.** The content physically exists and is readable on request, but it is not available through the system's own verified-authoritative retrieval path (the manifest), and promoting it would require the owner to decide the "Old System Archive" copy is in fact the intended current version — not assumed here. |
| **221** — Hub-and-Spoke Linking Topology | Yes (confirmed, unchanged) | **Yes.** Listed at the manifest's top level, `v 09.18.26`. | **Yes.** `1W_q6n7FoFb8bpxfI5ULBWvEHGQ4ewJde`, 15,368 B. | Minor — two older copies (12,773 B each) exist in "Old System Archive" and an unrelated "Website Move - Tech Team" folder; both are smaller/older than the authoritative 15,368 B copy and are not used by the manifest. Not a blocker. | **No.** |
| **222** — Cluster Architecture Map | Yes (confirmed, unchanged) | **Yes.** `1F1BkDKXwGhlzW4R8V43KpAmm6k-sH-vD`, 11,230 B — the manifest's own Phase 2 corrections section states it was "live-retrieved in full — real, on-topic content confirmed" as execution-plan-writer's cluster/linking reference. | **Yes.** | Negligible — one older copy at 11,231 B (1-byte difference, likely a trivial encoding artifact, not a real content conflict) in "Old System Archive." | **No.** |

**Corrected finding, replacing the prior "six of eight documents missing from the governance tree" claim as it applies to these five:** three of the five (111, 221, 222) are fully resolved — live, authoritative, and already in productive use or already wired into the manifest. One (150) is not a content problem at all — an accessible, authoritative-location copy exists and simply needs one row added to the manifest, the same small fix already applied to six other documents one day earlier. Only one (210) is a genuine gap: no copy exists anywhere in either authoritative location, only in sources the manifest's own stated methodology treats as decoys.

**Not done here, per the mission's boundaries:** no governing source document was migrated, replaced, deleted, or modified, including the manifest itself (it was read only). Promoting Doc 150's existing copy into the manifest, or deciding whether Doc 210's archived copy should be recovered and promoted, are both owner decisions — named exactly, not acted on.

---

## 14. n8n GSC/GA4 Data Contract — Specification for Jose's Connector (added November 16, 2026, Claude I. — "Next Phase: Analyst System Validation," priority 5)

**Context:** Karen confirmed, mid-review, that she and Jose can build (1) a custom MCP connector so Claude can trigger Jose's existing SERP agent directly, keyword in, data out, and (2) a similar connector for GSC and/or GA4 — the exact data it will pull is still being scoped. This section specifies exactly what the GSC/GA4 connector needs to return so the Analyst (Doc 300/152) can use it without guessing at fields that don't exist. **Nothing in this section is a live integration. No GSC or GA4 data appears anywhere in this document, Doc 300, or Doc 151 as a real result — only as a specification of what to request.** Treat every field below as a request to Jose, not a confirmed capability, until §7's tool-access verification test is run against the real connector.

### 14.1 Google Search Console — requested data contract

| Element | Requirement |
|---|---|
| **Property** | Must support querying by verified property (domain or URL-prefix) for each of the three brand domains independently: mastershield.com, kleangutter.com, micromeshgutterguards.com. Confirm which property type each is verified as in GSC — this changes query syntax. |
| **Dimensions** | `query` (search term), `page` (landing URL), `date`, `country`, `device`. At minimum `query` + `page` + `date` together — a query-only pull cannot be reconciled against a specific article in Article Tracking. |
| **Metrics** | `clicks`, `impressions`, `ctr`, `position` (average). All four, not a subset — position alone (used in §13) is already available from Ubersuggest and is not GSC's unique value; clicks/impressions are. |
| **Date range** | Must support an explicit start/end date pair, not just a relative "last N days" default — the Analyst needs to compare equal-length periods (e.g., trailing 28 days vs. the prior 28 days) for trend detection, per Doc 300 PHASE 0. |
| **Row limit / pagination** | State the per-call row cap and whether pagination is supported. GSC's own API caps at 25,000 rows/call; confirm whether Jose's connector exposes paging or truncates silently — a silent truncation would cause the four-way failure taxonomy (§6) to misclassify a truncated result as a genuine zero. |
| **Refresh cadence** | GSC's own data has a built-in 2-3 day reporting lag (Google's documented behavior, not assumed here — Jose/Karen should confirm this still holds for the connector's data source). The connector should report the most recent date with complete data, not just "today," so the Analyst can apply Doc 152 §4's freshness-threshold logic correctly instead of assuming today's row is complete. |
| **Auth status signal** | The connector's response (or a separate status call) must distinguish "authenticated, zero rows returned" from "authentication failed" from "query malformed" — this is required by the four-way failure taxonomy in §6; a GSC pull that silently returns an empty array on an auth failure would be misread as "no opportunity," which Karen's instructions explicitly forbid. |
| **Failure reporting** | Surface the underlying GSC API error code/message where one exists, not just a boolean success flag — needed for evidence logging per §8. |

### 14.2 Google Analytics 4 — requested data contract

| Element | Requirement |
|---|---|
| **Property** | GA4 property ID for each of the three brand sites independently (GA4 properties are separate from GSC properties — confirm Jose's connector takes a GA4 property ID, not a GSC site URL). |
| **Dimensions** | `landingPage` (or `pagePath`), `date`, `sessionDefaultChannelGroup` (to isolate organic search from paid/social/direct), `deviceCategory`. |
| **Metrics** | `sessions`, `engagedSessions`, `engagementRate`, `conversions` (or the account's defined key events — confirm which GA4 conversion events are configured per brand property, since "conversions" is meaningless without knowing what counts as one), `averageSessionDuration`. |
| **Date range** | Same explicit start/end requirement as GSC, for the same trend-comparison reason. |
| **Row limit / pagination** | Same requirement as GSC — confirm cap and paging behavior. |
| **Refresh cadence** | GA4's standard processing lag is commonly same-day to 24-48 hours depending on property configuration (streaming vs. standard) — Jose/Karen should confirm empirically what this connector's actual lag is rather than relying on that general figure; do not treat it as verified until measured per Doc 152 §4. |
| **Auth status / failure reporting** | Same four-way-taxonomy and evidence-logging requirements as GSC (§14.1) — this is not brand-specific, it is a structural requirement for every connector the Analyst uses. |

### 14.3 SERP-trigger connector — requested data contract (supplementary; Jose's existing agent, not a new research platform)

Jose's SERP agent already exists and is described in Doc 304 as returning "the SerpApi package." The new piece Karen described is a trigger: Claude submits a keyword and reads the result once it lands in Drive, the same way I already read Drive-based output elsewhere in this engagement. For that trigger connector:

| Element | Requirement |
|---|---|
| **Input** | Keyword (string) and location/locale, matching the fields Ubersuggest's own `keyword_overview`/`serp_analysis` already use (locId) for consistency — avoids the Analyst having to translate between two different location schemes. |
| **Output location / signal** | Where in Drive the result lands, and how Claude knows the job finished (a status field to poll, matching the pattern already used by `mcp__N8N_Tools__get_review_status` for the unrelated wording-review workflow) rather than a fixed wait time. |
| **Failure reporting** | What the connector returns if the SERP job fails or times out — needed for the same four-way taxonomy. |

### 14.4 What this section does not do

This is a request specification, not a build. No connector exists yet as of November 16, 2026. Doc 300/152 will be updated again, with the §0 status table changed from 🟡 IN PROGRESS to ✅ VERIFIED, only after Jose's connector is live and independently tested per §7 — not on Jose's or Karen's word alone, per Karen's own standing instruction not to claim GSC/GA4 integration is operational without direct testing.

---

## 15. End-to-End Test Evidence — Read-Only Validation Run (added November 16, 2026, Claude I. — "Next Phase: Analyst System Validation," priority 6)

**Scope note:** this test is read-only with respect to the production tracker — `In-Production Article Tracking` was read, never written. One row was written to the new `30-Day Content Opportunities` tab (itself a Priority-2 deliverable of this same validation pass, not pre-existing production data), logged with `approval_status: pending` — a research finding awaiting approval, not an authorized production action.

**1. Discovery (Ubersuggest).** `keyword_overview(keyword="gutter guards for metal roofs", locId=2840)` run November 16, 2026: search volume 720/month (US), 13-month range 320-1,000; SEO difficulty 13/100 (low); search intent "Transactional." `serp_analysis(keyword="gutter guards for metal roofs", locId=2840, refresh=false)` — last SERP collection October 16, 2026 (no refresh run; refreshing costs 2 monthly credits and was not needed for a low-stakes validation example, per the quota-conscious retrieval procedure in §8): top organic result mygutterdoctor.com (position 5, domain authority 11); neither LeafFilter nor LeafGuard appears in the top 20; none of the three brand domains appear in the top 20 either.

**2. Reconciliation (Article Tracking) — qualified November 16, 2026, Round 8 Final Cleanup, mission item 2.** The original write-up of this step conflated three distinct claims. Restated separately, with each one's actual evidentiary weight:

- **Claim A — no exact keyword match in Article Tracking.** `get_values` was re-run across the tab's full width (`A1:V57` and `W1:AH57`, not just `A1:F57` as in the original pass) covering Primary Keyword, Secondary Keywords, Notes, and Bundled Keywords columns. **Verified true:** none of these columns, across all 56 data rows, contain "metal roof" or "metal roofs" in any form. This is the strongest of the three claims — it is a direct, complete read of every text field in the tracker most likely to carry a relevant term.
- **Claim B — no match in the returned Ubersuggest dataset.** Broadened from the original pass, which checked only `domain_overview`'s default top-50 keywords for mastershield.com. This pass ran `domain_keywords` for all three brand domains at their returned limits — mastershield.com (150 results), kleangutter.com (100 results), micromeshgutterguards.com (41 results, its full returned set) — and found no "metal roof" match in any of the 291 total keyword rows returned. **Verified true, but bounded:** `domain_keywords` returns only keywords a domain currently *ranks for*. A domain can have a live page that targets or discusses a topic without yet ranking for that exact phrase — this claim says nothing about such a page.
- **Claim C — no existing page satisfies the same search intent.** **Not verified, and not claimed as fact; carried only as a provisional classification.** Claims A and B establish that no *keyword-indexed* record (tracker row or ranking keyword) matches — they do not establish that no *page* exists addressing metal-roof gutter-guard compatibility as a subtopic of a broader page (e.g., inside the general `/gutter-guards-hub/` pillar without targeting this exact phrase). Confirming or ruling that out would require reading the actual body content of the relevant hub pages on mastershield.com, kleangutter.com, and micromeshgutterguards.com — a capability this environment does not have in this Analyst-validation context, and one Doc 300's own SCOPE LOCK deliberately excludes from the Analyst's role (independently crawling/structurally analyzing page content is out of scope; see Doc 300's SERP-analysis boundary, Round 8 item 5). **This is a structural limitation of what the Analyst is authorized and equipped to check, not an oversight in this test.**

**Missing evidence, named explicitly:** a direct read of the body content of mastershield.com's `/gutter-guards-hub/`, `/best-gutter-guards-hub/`, and the equivalent Klean Gutter / MMGG hub pages, specifically checking for existing discussion of metal-roof compatibility. This is a short manual check (or a one-time, explicitly-scoped exception to the SCOPE LOCK, if the owner wants the Analyst to do it going forward) that neither this test nor Doc 300 in its current form performs.

**3. Classification.** Target pillar identified from mastershield.com's own live URL structure (not invented): `domain_overview`'s organicKeywords paths show real pillar hubs already in production — `/best-gutter-guards-hub/`, `/gutter-guard-cost-hub/`, `/gutter-guards-hub/`, `/gutter-guard-complaints-hub/`. "Gutter guards for metal roofs" was classified under **Best Gutter Guards Hub**, as a new cluster (no existing cluster addresses roof-material compatibility; the closest existing cluster, "reverse curve gutter guards," addresses gutter shape, not roof type). Funnel stage: MOFU (a product-fit/compatibility question, past pure awareness but short of a purchase-ready query) — this is a judgment call, logged as such in the row's `ranking_rationale`, not presented as a measured fact.

**4. Roadmap placement (proposed, not authorized).** Logged as `OPP-20261116-01` in `30-Day Content Opportunities`, `planned_production_week: weeks_1_2`, `approval_status: pending`, `priority_rank: 1` (the only opportunity in the backlog so far — rank 1 by default, not a comparative judgment against other opportunities yet). This placement is a recommendation for the owner/approver to accept, reject, or re-rank — it does not move any brand's production queue and `In-Production Article Tracking` was not written to. **Per the qualification above, this row's `existing_coverage_overlap` and `recommended_action` fields were corrected, November 16, 2026, to state the provisional nature of the classification and name the missing page-content check explicitly, rather than asserting zero coverage as settled fact.** The row remains `approval_status: pending` — this correction changes its evidence text, not its approval state, and it stays pending until the owner reviews it either way.

**5. Quota evidence.** `user_limits` before this test: `reports` 0/300 used (daily, reset since the last session). After: `reports` 2/300 used (the two calls that count against the daily report quota were `domain_overview` and `competitors`; `keyword_overview` and `serp_analysis` without `refresh` did not consume a report slot, and `monthly_keyword_metrics_updates_used` stayed at 1/500 throughout — confirming `serp_analysis` without `refresh: true` is genuinely free, as documented in its tool description, not assumed).

**What this test does and does not prove:** it proves the discovery → reconciliation → classification → roadmap-placement pipeline works end-to-end against real data from two of the three systems involved (Ubersuggest, Article Tracking/Sheets). It proves nothing about GSC or GA4, which were not queried because no connector to either exists yet (§0, §14) — this test does not claim otherwise.

**`existing_page_origin` (§13.2 column AC, added [pending]) is unexercised against this real test row, named here rather than silently left ambiguous.** `OPP-20261116-01` was logged before this field existed on the schema. Its `recommended_action` is not `new_cluster_article`, so per Doc 300/151 it requires a real `existing_page_origin` value, not `not_applicable` — that value has not been backfilled onto this row, and the Existing-Page Origin Investigation Protocol (§13.2.1) has not yet been run end-to-end against a single real case. Flagged here as an open item for the owner/approver's awareness, not closed by this note.

---

**End of Document — v1.1, APPROVED November 17, 2026 (Karen Sager, on Luther's independent review). Governs the installed `ragseo-analyst` skill's platform-access, evidence-logging, and Opportunity Backlog procedures as of publication. Two tabs exist live in the Article Tracking workbook (§13, §14) with one pending-approval evidence row — both created under an earlier review's explicit "Finalize the two proposed tabs" instruction, not independently initiated. No production record in `In-Production Article Tracking` was created, modified, or deleted at any point in this document's drafting, review, or approval.**
