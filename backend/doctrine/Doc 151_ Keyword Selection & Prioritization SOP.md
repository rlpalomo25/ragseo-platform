# Doc 151: Keyword Selection & Prioritization SOP

**Document:** 151
**Version:** 3.7
**Last Updated:** October 24, 2026

**Intended For:** Content Manager, SEO Director
**Purpose:** This document defines the human-in-the-loop process for selecting and approving the 5 weekly keywords before they enter the automated production pipeline.

---

## IMPORTANT: Human vs AI Roles

**This document (151):** Human validation process - used by YOU to validate AI output.

**Doc 300 (Analyst Agent):** AI process - the machine that analyzes and selects keywords.

**How they work together:**
1. Doc 300 (AI) loads Doc 111, Doc 150, Doc 210, Doc 191, and the Article Tracking Source → outputs 2 keywords with Win Vector + Deployment Strategy, already reconciled against what is already published, in production, or assigned, and against the ~90-day seasonal window
2. You (human) use Doc 151 → validate the AI's selection against your standards, including the Article Tracking Reconciliation (Step 0)
3. You approve/reject → keywords move to pipeline

**You need to understand:**
- Doc 111 (Keyword Governance) - to check existing inventory
- Doc 150 (Competitive Analysis) - for build phase logic
- Doc 210 (Revenue Intelligence) - consulted only as a pillar-improvement signal (see §1.1's boundary statement, added Round 4) — not this document's own weighting method
- Doc 191 (Seasonal Content Engine) - for the ~90-day seasonal lookahead (see §1.2)
- The current Article Tracking Source - for the reconciliation check before any topic is recommended (see Step 0)

**Doc 300 loads these itself. You just need to know what it knows.**

---

## 1.0 The Weekly Goal

The system requires a steady input of high-value targets. The weekly goal is to select **exactly 5 keywords** for production.

**The "Work Until Done" Principle:** This target is a minimum. The team must work until 5 keywords are fully validated and approved, even if the analysis carries over into the next week. The pipeline cannot run empty.

**Reconciling the counts across Doc 150, Doc 300, this section, and §5.0 below (added October 24, 2026, Karen/Luther; extended October 24, 2026, second pass — Luther's review flags, both rounds):** Four numbers appear across the documents that touch keyword selection. They are not in conflict once each is tied to the pipeline stage it actually governs:
- **Doc 150's "max 3 primary keywords, reject if exceeded" (§7.5, §8).** Doc 150 is the Competitive Analysis SOP — an earlier, input-gathering stage. Its own §2.0 Governance Override Rule is explicit: Doc 150 "provides inputs, not final decisions," and "the final keyword selection authority rests with the Analyst Agent" (Doc 300). Doc 150's 3-primary-keyword output is a competitive-analysis-stage shortlist that feeds Doc 300 — it is not a weekly production quota, and it does not bind Doc 300's own batch size or this document's 5-keyword goal.
- **Doc 300's batch size — exactly 2 Intel Pack objects per Analyst run.** This is the Analyst Agent's fixed, unchanged machine output contract: the atomic unit of AI-generated candidates. Multiple batches run within a single weekly cycle to build up that cycle's candidate pool; this number is a schema constraint on one run, not a weekly quota.
- **§5.0's Weekly Deliverable — 2 to 5 prioritized topics.** This is the curated, Article-Tracking-reconciled research output presented to the owner each cycle (§5.0, gated by §6.0) — drawn from the cycle's accumulated batches after Step 0 and Step 2 filtering below. It is a recommendation set for owner review, not yet an approved production commitment, and can genuinely be fewer than 5 in a cycle where fewer candidates clear Step 0/Step 2.
- **This section's weekly goal — exactly 5 keywords approved for production.** This is the "work until done" target for keywords actually entering Phase 3 (§4.0), reached as the owner approves recommendations drawn from one or more weekly deliverables (§5.0) across one or more cycles. A single cycle's 2–5 recommendation is not itself the 5 approved production keywords until the owner signs off (§3.0).

Doc 231 (Keyword Selection & Approval Workflow) describes a fifth, older model — a single keyword proposed and approved conversationally one at a time — that predates Doc 300's current batch/JSON contract entirely. It does not add a fifth number to reconcile here; it is stale and superseded by the above, and is logged as its own open item (§3.0 below and the change summary) rather than folded into this reconciliation.

No change is made to Doc 150's 3-primary-keyword output rule, Doc 300's 2-object batch contract, or this section's 5-keyword production target — all three are preserved exactly. Only the relationship between them, Doc 231's stale model, and the 2–5 owner-facing deliverable is clarified.

---

## 1.1 Scoring Criteria & Thresholds

### Opportunity Score Formula

Each keyword receives an **Opportunity Score (0-100)** calculated as:

```
Opportunity Score = (Revenue Weight × 0.35) + (Search Volume × 0.25) + (Competition Gap × 0.20) + (AI Visibility × 0.20)
```

| Component | Weight | Calculation | Threshold |
|-----------|--------|-------------|-----------|
| **Revenue Weight** | 35% | Real lead/call data (CTM) / 100 | ≥ 15 |
| **Search Volume** | 25% | Monthly searches / 100 | ≥ 10 |
| **Competition Gap** | 20% | (100 - Domain Difficulty) | ≥ 30 |
| **AI Visibility** | 20% | AI Overview presence × 10 | ≥ 5 |

### Relationship to Doc 210's Opportunity Score (added October 24, 2026, Karen/Luther — Round 4, Stage 1 Architecture Correction, decision 6)

Doc 210 (Revenue Intelligence & Prioritization Engine) is preserved exactly as written — its own Opportunity Score formula, its 0.4/0.2/0.2/0.2 weights, and its Head-of-Marketing-gated weight-change process are unchanged by this document. Doc 210 governs system-wide resource allocation and optimization prioritization for existing content assets (owned by the System Governor, Doc 230) — a different question from the one this section's formula and Step 1's practical sort order answer, which is which **new or expansion** candidate this document's weekly cycle should select.

**How the two interact:** when Doc 300 flags a candidate's `opportunity_type` as `pillar_improvement`, it is because that pillar already has an existing Doc 210 score in the "Act Immediately" range, or an existing Doc 201 rubric failure — Doc 300 cites that finding (in its `pillar_alignment` field — never invented, never recomputed); it does not calculate or re-run Doc 210's formula. This document treats that citation as one more input into its own Step 1 sort (§2.0) and its §5.0 Weekly Deliverable, the same way it already treats `revenue_signal` and `data_confidence`. Neither document recomputes, overrides, or changes the other's authority, formula, or weights.

**Provisional status of this document's Step 1 categorical sort (added October 24, 2026, Karen/Luther — Round 5, correction 2).** The categorical sort used in Step 1 below (`batch_priority` → `revenue_signal`/`data_confidence` → `priority_rank`) is a provisional, not-yet-validated working stand-in for this section's own numeric Opportunity Score model — it has not yet been exercised against actual weekly research opportunities, starting with the Monday, October 26, 2026 test cycle. **It must not be represented as equivalent to, or a computed substitute for, the Opportunity Score formula above, which remains unimplemented** (see Step 1's "traced finding" below for why). This provisional status is a statement about this document's own interim sort, not a claim about Doc 210: Doc 210's Opportunity Score, formula, and weights are fully preserved either way and are not affected by, or equivalent to, this document's provisional sort.

**Separating opportunity category from seasonal timing (added October 24, 2026, Karen/Luther — Round 5, correction 1).** Round 4 incorrectly folded timing into `opportunity_type` by including `seasonal` as one of its three values. A seasonal opportunity can equally be a pillar improvement or a cluster expansion — category and timing are independent questions. Doc 300's `opportunity_type` is now two values only (`pillar_improvement | cluster_expansion`); a separate, independent field, `seasonality` (`evergreen | seasonal`), carries the timing dimension and rides alongside it. See §1.2 below and §5.0's Weekly Deliverable Format.

### Minimum Thresholds for Selection

| Metric | Minimum | Maximum |
|--------|---------|---------|
| **Opportunity Score** | 50 | 100 |
| **Monthly Search Volume** | 100 | 10,000 |
| **Domain Difficulty** | — | 70 |
| **Intent Match** | Problem/Solution | Commercial/Transactional |

### Priority Tiers

| Tier | Score Range | Action |
|------|-------------|--------|
| **Tier 1 (P0)** | 75-100 | Immediate production |
| **Tier 2 (P1)** | 50-74 | Queue for next cycle |
| **Tier 3 (P2)** | < 50 | Research only |

---

## 1.2 Seasonal Evaluation Window — Rolling 90-Day Lookahead (added October 24, 2026, Karen/Luther)

Every weekly keyword research cycle evaluates seasonal opportunities approximately **90 days ahead**, in addition to evergreen keyword prioritization — **alongside it, not after it, and not only once evergreen opportunities are exhausted.** Consider geographic relevance, search demand, changing weather conditions, homeowner needs, and competitive timing.

Source the forward window from Doc 191's Seasonal Content Calendar (§5.0) and Trigger Categories (§1.0). A candidate surfaced primarily because of its seasonal window must still pass the standard Opportunity Score and Sanity Check requirements below — seasonal relevance does not exempt a keyword from them.

**Do not force a seasonal recommendation into the weekly 2-5 when the data does not support one.** A cycle with no qualifying seasonal opportunity in its 90-day window simply returns evergreen recommendations; label this explicitly in the Weekly Deliverable (§5.0) rather than silently omitting the category.

**Seasonality is tracked independently of opportunity category (added October 24, 2026, Karen/Luther — Round 5, correction 1).** Doc 300 now carries a dedicated `seasonality` field (`evergreen | seasonal`) on every Intel Pack, separate from `opportunity_type` (`pillar_improvement | cluster_expansion`). A seasonal opportunity is not a third category — it is a pillar improvement or a cluster expansion that also happens to fall inside the ~90-day window above. Do not treat "seasonal" as something that competes with or replaces a pillar/cluster classification.

---

## 2.0 The Selection Process

This process begins after the Analyst Agent (Doc 300) has run one or more weekly batches against the raw data (each batch delivering exactly 2 Intel Pack objects, per Doc 300).

### Step 0: Article Tracking Reconciliation (added October 24, 2026, Karen/Luther)

Before reviewing the Opportunity Report (Step 1), retrieve the current Article Tracking source: the **"Article Tracking" Google Sheet in Drive**, confirmed by the owner on October 24, 2026 as the live workbook the production and publishing team uses (see Doc 300 Phase 1, "Article Tracking Source"). Treat any attached or local copy as a snapshot, not authoritative, unless verified current for this cycle.

Reconcile every candidate keyword/topic against:
- Already published articles, by brand
- Completed but unpublished articles
- Articles currently being written
- Articles awaiting review or revision
- Assigned articles not yet completed
- Existing pillars, clusters, and related keyword coverage

Do not recommend a topic simply because a competitor or keyword tool identifies it as an opportunity — check first whether the topic is already covered, assigned, or in production. For each candidate, classify it as one of:
- **Genuinely new** — no existing or in-progress coverage.
- **Refresh opportunity** — an existing published article on the topic has gone stale (Doc 206) rather than needing a new article.
- **Justified supporting article** — a related article already exists or is in progress, but this candidate serves a distinct search intent and has a clear content architecture relative to it (Doc 221, Doc 222).
- **Unnecessary duplicate** — materially the same intent as an existing, assigned, or in-progress article; do not recommend.

**Do not automatically exclude a topic because a related article exists.** Multiple articles on a subject are appropriate when they serve distinct search intents and have a clear content architecture. **The owner confirms all pillar pages are completed — do not recommend rebuilding a completed pillar as a new article.**

### Step 1: Review the Accumulated Candidate Pool (corrected October 24, 2026, Karen/Luther — traced gap, see change summary)

**Traced finding, not silently resolved:** No agent in the current pipeline compiles a ranked "Opportunity Report" or calculates this document's §1.1 Opportunity Score formula automatically. Doc 300 (the actual Analyst Agent) outputs only categorical fields per keyword (`revenue_signal`: high/medium/low; `data_confidence`: high/medium/low; `competitive_gap`: text) and a batch-level `batch_priority` (revenue/strategic/growth) — it does not output a 0–100 numeric score. Doc 210's own "Opportunity Score" is a separate, differently-weighted formula for general resource-allocation decisions (Doc 230's domain), not this document's keyword-selection formula, and is not wired into Doc 300 either. **§1.1's formula and thresholds remain this document's standing target scoring model — not deleted or superseded — but closing the gap (building an actual compiler step that calculates it) requires its own authorization and is not done here.** **The sort below is therefore provisional, not a validated equivalent of §1.1's numeric model (see §1.1's "Provisional status" note, added Round 5) — treat its ranking as a working stand-in to be checked against real outcomes as weekly cycles actually run, not as a scored, settled answer.** Until then, work directly from what Doc 300 actually provides:

1. Collect every Intel Pack produced this cycle (across all batches run) into one working candidate list.
2. Sort the list using Doc 300's actual fields: `batch_priority` (revenue > strategic > growth) first, as the primary cross-batch signal; then highest `revenue_signal` and `data_confidence`; then `priority_rank` (1 before 2) as the final tiebreaker — as the practical, currently-executable stand-in for the §1.1 Opportunity Score ranking. (`priority_rank` only orders the 2 keywords within one batch, per Doc 300 PHASE 4 — it was added as an explicit field on October 24, 2026, closing a gap where Doc 304 and Doc 306 already required it but Doc 300's schema never defined it. It is not a cross-batch ranking tool on its own.)
3. Filter out any keywords that belong to a Cluster or Local category if their parent Pillar page does not yet exist (per the 3-Phase Production Hierarchy).

**Carrying `opportunity_type`, `seasonality`, and `recommended_action` forward (added October 24, 2026, Karen/Luther — Round 4; `seasonality` added Round 5, correction 1):** Doc 300's `opportunity_type` (pillar_improvement / cluster_expansion — two values as of Round 5), `seasonality` (evergreen / seasonal, independent of `opportunity_type`), and `recommended_action` (advisory only) ride along with each candidate into this list and into the §5.0 Weekly Deliverable below — none of them change the sort order in step 2 above. **Before accepting a `pillar_improvement` candidate, confirm it actually cites a named, existing Doc 210 score or Doc 201 rubric finding** (in Doc 300's `pillar_alignment` field, per Doc 300 PHASE 4). Do not propose rebuilding or substantially reworking a completed pillar on the strength of a competitor-outranking observation alone — if no real Doc 210/201 finding is cited, reclassify the candidate as `cluster_expansion`, or hold it under "Additional research required" in §5.0 instead of asserting a pillar deficiency that isn't evidenced. **A candidate's `seasonality` has no bearing on this check** — a seasonal pillar_improvement still needs its Doc 210/201 citation; a seasonal cluster_expansion needs none, same as an evergreen one. `recommended_action` is advisory only here too — it tells the owner what the evidence points to; it does not route the candidate anywhere by itself.

### Step 2: The Human Sanity Check
For the top 10 keywords on the filtered list (or all of them, if the cycle produced fewer than 10), perform a manual review using this checklist:

#### Sanity Check Checklist Template

**Copy this template for each keyword:**

```
KEYWORD: [Insert Keyword]
Date: [Date]
Reviewed By: [Name]

CHECKLIST:
☐ 1. Intent Match: [Problem/Solution/Commercial/Transactional]
    Notes: 
☐ 2. Article Tracking Status: [New / Refresh / Justified Supporting / Duplicate — per Step 0]
    Existing/Related Article URL or Tracker Reference: 
☐ 3. Brand Fit: [MasterShield / Klean Gutter / MMGG]
    Reason: 
☐ 4. Stage Alignment: [TOFU / MOFU / BOFU]
    Page Type: [Pillar / Cluster / Local]
☐ 5. Seasonal Timing: [Evergreen / Seasonal — target window: ______]
    Publish Month: 
☐ 6. Revenue Signal: [Leads: X] [Calls: X]
☐ 7. AI Visibility: [Question-based / Not]
    
RESULT: ☐ PASS (4+ checks including 1,2,3)  ☐ FAIL
```

#### Sanity Check Checklist (Reference Table)

| # | Check | Pass/Fail | Notes |
|---|-------|-----------|-------|
| 1 | **Intent Match:** Does keyword indicate a problem our product solves? | ☐ | Problem/Solution = pass; Commercial = evaluate |
| 2 | **Multi-Brand Check:** Search Doc 111 - is this keyword approved for multi-brand deployment? If YES (especially AEGIS 5X related), this is entity reinforcement - NOT cannibalization. Proceed if distinct angles exist per brand. **Also confirm Step 0's Article Tracking classification is recorded for this keyword — a "Duplicate" classification fails this check regardless of multi-brand status.** | ☐ | Multi-brand = allowed; Single-brand = check existing coverage |
| 3 | **Brand Fit:** Which brand(s) should target? (MasterShield/Klean Gutter/MMGG) | ☐ | Per Doc 135 and Doc 300 multi-brand rules |
| 4 | **Stage Alignment:** TOFU/MOFU/BOFU matches page type? | ☐ | Pillar=TOFU, Cluster=MOFU, Local=BOFU |
| 5 | **Seasonal Timing:** Evergreen, or seasonal within the current ~90-day lookahead window (§1.2)? | ☐ | Check Doc 191; do not force a seasonal label the data doesn't support |
| 6 | **Revenue Signal:** Does CTM data support this keyword? | ☐ | Real leads > 0 = pass |
| 7 | **AI Visibility Potential:** Can this rank in AI Overviews? | ☐ | Question-based = good |

**Decision:** Keywords must pass checks #1, #2, #3 AND have at least 4/7 total passes to proceed.

### Step 3: Select the Final 5
Select the top 5 keywords that pass the sanity check. 

**Important (corrected October 24, 2026, Karen/Luther — Round 7, production model correction):** A keyword bundle approved for multi-brand deployment counts as **one** target toward the weekly goal of 5, regardless of how many brand-differentiated drafts it produces — the default is MasterShield primary, plus a substantively differentiated Klean Gutter draft and a substantively differentiated MMGG draft from the same research, unless a named brand-specific exception applies (see §5.0). Separate execution plans exist to prevent self-plagiarism between drafts, not to multiply the weekly count.

---

## 3.0 The Approval Gate

Once the 5 keywords are selected, they must be formally approved before moving to Phase 3 (Data Collection).

1. Enter the 5 selected keywords into the **Keyword Selection & Approval Workflow (Doc 231)** tracker.
2. Assign the target Brand and Page Type (Pillar, Cluster, Local) for each.
3. The SEO Director reviews and signs off on the selection.

**Still logged, not fixed here (confirmed again on October 24, 2026, second pass):** Doc 231 itself describes a single-keyword, conversational approval exchange ("Analyst Agent will generate an Opportunity Report," operator replies "Approved, proceed with [Keyword]") and does not describe a literal tracker artifact. This step's citation of Doc 231 as "the tracker" has not been corrected, pending the owner's decision on whether to retire/rewrite Doc 231 or build the tracker it describes — out of scope for this amendment and not required for Monday's research stage to run.

---

## 4.0 Handoff to Phase 3

Once approved, the 5 keywords are handed off to the **Strategist Agent (Doc 304)** for:
- SERP data collection
- Answer the Public questions
- Competitor benchmarks
- Execution Plan building

**Note:** The Analyst Agent (Doc 300) performs only keyword selection. It does NOT do SERP analysis, Visby, or citation validation. Those tasks belong to Doc 304.

**Recommended-action scope limit on this handoff (added October 24, 2026, Karen/Luther — Round 5, correction 3, confirmed compatibility finding).** Doc 304 and Doc 306 were both checked directly against Doc 300's `recommended_action` field: neither document's Required Inputs table references it (or `opportunity_type`/`seasonality`), and neither has any routing logic for "improve or refresh an existing page" as distinct from "build a new page." Doc 306's Step 4 (Page Type Selection) and Doc 304's whole strategic-directive model assume a new page is being built. **Only keywords whose `recommended_action` is `new_cluster_article` or `justified_supporting_article` proceed through this Phase 3 handoff to Doc 304/306 as currently defined.** A keyword whose `recommended_action` is `targeted_improvement` or `substantial_refresh` is a pillar-improvement candidate for an *existing* page — it does not enter this handoff; the owner decides its actual route (a Doc 361 brand-specific refresh track, or a Doc 204 fix playbook) separately, outside this document's scope. `defer_monitor` candidates do not proceed anywhere this cycle. **This is a confirmed, not-yet-closed gap, not a fix:** making Doc 304/306 themselves recognize and route refresh/improvement candidates automatically would need its own amendment to those two (live production) documents and is out of scope here — see the change summary. It is not a blocker for Monday's research-stage test, since §6.0 below already stops the weekly cycle at the recommendation stage, before any handoff happens.

**This handoff, and anything further (Execution Plans, outlines, drafts, audits), is gated by §6.0, Workflow Control, below.**

---

## 5.0 Weekly Deliverable Format (added October 24, 2026, Karen/Luther — permanent requirement)

Return **2–5 prioritized article topics with keyword bundles** as the weekly deliverable to the owner. For each recommended topic, include:
- Topic and primary keyword
- Supporting keyword bundle
- **Target brand deployment** (corrected October 24, 2026, Karen/Luther — Round 7) — default: all three brands (MasterShield primary; Klean Gutter and MMGG as substantively differentiated reuses of the same research), unless a named brand-specific exception applies (state it); plus target search intent
- **Opportunity classification — pillar improvement or cluster expansion** (Doc 300's `opportunity_type`, two values as of October 24, 2026, Round 5 — timing is reported separately, see the seasonality bullet below)
- **Recommended content action** (Doc 300's `recommended_action` — new cluster article, targeted improvement, substantial refresh, justified supporting article, or defer/monitor; advisory only, the owner decides actual routing; added October 24, 2026, Round 4)
- Research evidence and competitive opportunity — for a pillar-improvement recommendation, name the specific Doc 210 score or Doc 201 rubric finding relied on (cited, never invented)
- Article Tracking status and existing-content overlap (per Step 0)
- **Evergreen or seasonal classification** (Doc 300's `seasonality` field, confirmed against §1.2's 90-day window — independent of the opportunity classification above; corrected October 24, 2026, Round 5, correction 1)
- Seasonal target window, where applicable
- Reason for priority
- Additional FAQ and SERP data the owner must still obtain

**Clearly identify any recommendation that was excluded or deferred because an article on that topic is already in production**, and state why, per Step 0's classification.

**Local opportunities are intentionally not included in this deliverable (added October 24, 2026, Round 4).** Local-content research and the owner's dealer-territory database are a separate, later workstream (see the change summary) — this document's weekly deliverable covers pillar, cluster, and seasonal candidates only until that workstream resolves.

---

## 6.0 Workflow Control (added October 24, 2026, Karen/Luther — permanent requirement)

**STOP after delivering the weekly keyword recommendations (§5.0).** Do not proceed to additional FAQ/SERP research, Execution Plans, outlines, drafts, or audits until the owner reviews the topics and supplies the next required inputs.

**This gate applies to every weekly research cycle going forward — it is not limited to any single test or project.**

---

*End of Document*
