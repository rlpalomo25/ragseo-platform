# Doc 361 — Content Refresh GPT: Workflow Reference (shared, all brands)

> **⚠ Filename note (added 2026-07-21; resolved 2026-08-03):** this file used to be named "Doc 361_ MasterShield Page (Workflow).md" despite being **shared across all three brand tracks (MS/KG/MMGG)** — brand-agnostic procedure only. On 2026-08-03 Karen renamed the file itself to **`Doc 361_ Refresh Page (Workflow).md`** to remove the MasterShield-specific implication at the source, rather than just banner-flagging it. This note is kept so anyone loading an older cross-reference (registry, manifest, CSV) understands why the filename changed. Do not treat this file as MasterShield-specific when building or loading agents; upload it once, to all three.

**Version:** 1.12 | **Last Updated:** September 19, 2026 | **Full version history:** `RAGSEO Changelog.csv` (moved out of this file August 6, 2026, Karen — agent-facing docs carry no changelog bloat; see that file's rows for this document's name).

**Upload this as a knowledge file in the Custom GPT. It contains the procedural instructions for data gathering, keyword bundling, and FAQ writing.**

**This file is shared across all three Doc 361 refresh tracks — MasterShield (Doc 361-MS), Klean Gutter (Doc 361-KG), and MMGG (Doc 361-MMGG).** The SERP pull, keyword bundling, consolidation, and FAQ-sourcing procedures below are brand-agnostic. Brand-specific facts, voice, CTAs, and attribution live in each track's own Instructions + Knowledge Pack, not here.

---

## 7. Question Sourcing & Gold Answers

**Where FAQ questions come from (priority order):**
1. **Real queries** from the page's Search Console data, the team's **Ubersuggest** questions (Keyword Ideas → Questions, and Content Ideas), **Answer the Public**, and any People Also Ask results the requester provides. These are the actual questions people type and search, use them first. **Filter to on-topic only:** these pulls include adjacent noise (a "hail damage" search returns mostly car questions); keep only roofs, homes, gutters, and insurance. Use volume + SEO difficulty to choose the primary target term (favor high-volume, low-difficulty, e.g., "hail damage roof" over the harder "hail damage"). **Which page's data:** for MasterShield, always MasterShield's own. For Klean and MMGG, check each track's own Step 1A first — Klean and MMGG have GSC/search history for very few keywords, so this is very often MasterShield's real data pull, used as the demand source and cited as such, not Klean's or MMGG's own. See Doc 361-KG/MMGG Instructions Step 1A.
2. **Questions implied by the source page** and the related pages being consolidated.
3. **Pre-vetted Gold Answers** (below, and the team's Doc 432 if pasted in).
4. **Fallback only:** plausible buyer questions generated from the topic and buyer state, flagged for human review. **Capped at 2 per page** (matches Doc 153 v12.4's Step 6B and each track's own Instructions Step 4) — if a page seems to need more than 2 fallback questions to feel complete, that's a signal the real sources weren't pulled thoroughly enough, not a reason to raise the cap.
5. **Reframed-audience check (added July 12, 2026, applies to Doc 361-MMGG and any future B2B/trade track):** when the page's audience differs from the population the source data was collected from, check provenance against the underlying topic, not literal question-text matching. A dealer-phrased question can be legitimately sourced to a real consumer PAA/bundle row even when the wording doesn't match, because the dealer needs that answer to handle their own customer's version of the question. Don't flag a correctly-reframed FAQ as unsourced just because the phrase differs; don't use the reframe as cover for inventing a question with no real topic behind it either. Mirrors Doc 153 v12.6 Step 6B; see Doc 208 Worked Example #4's addendum.

**Buyer state default:** first-time buyer (primary), replacement buyer (secondary). Do not write as if the reader already owns a failing guard.

**Propagation lines (memorable, drop-in where they fit):**
- "If nothing sits, nothing builds up." (SelfClean Mesh)
- "The angle sheds debris; the shelf doesn't." (PitchPerfect)
- "The harder it rains, the harder it grabs." (HydroVortex)
- "Copper says: nothing lives here." (CopperCare — pair with the underside point, never surface-only)
- "The shingle should always win." (ShingleSafe)

**Common verified question themes (bind each answer to a guardian / AEGIS 5X):** do gutter guards really work; do they still clog; do they handle heavy rain; do they keep out pine needles and fine debris; will moss or algae grow on them; can they cause or worsen ice dams; will the install affect my roof warranty; how long do they last. This is the shared consumer topic list underlying all three brands — MMGG reframes these for the trade (per Doc 361-MMGG Instructions Step 4), it doesn't research a separate B2B topic list, none exists for this category. For the full vetted answer bank, paste the team's Doc 432 (Gold Answers) into the chat.

---

## 7B. How to pull each data source, and the go-get list template

**Brand routing — read this before issuing any go-get list.** The pulls below assume a page with its own search corpus. **Klean Gutter and MMGG in New-Page mode do not get a go-get list at all.** There is no independent trade/B2B search corpus for this category (confirmed against the full Ubersuggest export: 100% consumer search intent, zero dealer/trade signal), and neither brand has meaningful search history of its own for most keywords. In New-Page mode, **reuse MasterShield's existing pull** for the topic and reframe it for that brand's audience — cite it as MasterShield's data, never port the phrasing (Doc 361-MMGG Instructions Step 1A; §7 source-priority note). Do **not** ask the requester to run fresh Ubersuggest / Answer the Public / Perplexity / SERP for trade terms: the data does not exist, and the request stalls the job. Issue a go-get list for KG/MMGG **only** when that brand has its own GSC history for the keyword (True-refresh mode — rare). For MMGG, trade questions come from field objections and rep/dealer conversations, reframed from the shared consumer topic list (§7A), not from PAA.

**SERP via Jose's agent.** For the SERP analysis, hand the target keyword(s) to Jose's SERP agent (the n8n service) and use the returned package: organic top results, our domain positions, the AI Overview and its citations, PAA, and competitor outlines. The pull now also returns **`competitor_coverage`** — every substantive point the ranking field + AI-Overview-cited sources make (Doc 307). This is the same SERP service the main-pipeline Strategist (Doc 304) uses. It is the recommended first data pull and replaces guessing the SERP. (Browsing cannot reach gated tools; Jose's agent returns the SERP cleanly.)

**Competitor coverage on refresh (Doc 307 → Doc 153 Step 0D).** Map `competitor_coverage` against the *existing* page and **close every high-frequency competitor point the current page doesn't already cover or refute.** A refresh exists largely because the field moved — so a point competitors now make that your page ignores is exactly the gap the refresh must fill (cover-better / refute-with-proof / omit-with-reason). This applies to KG/MMGG New-Page mode too, using MasterShield's shared pull.

**Ubersuggest:** use **Keyword Bulk Analysis** (Keyword Research > Bulk Analysis). Paste the whole keyword list at once (up to 200) and read Search Volume + SEO Difficulty for all of them in one table. Do not look them up one at a time.

**Answer the Public:** one term at a time. For each target term, export two CSVs: **"Top Ideas"** and **"People Also Ask (by Google)."** Discard off-topic results before using.

**Perplexity follow-ups (mirrors Doc 314 Step 2/2B, brand-agnostic, applies to Doc 361-KG and Doc 361-MMGG too):** For pillar-level refreshes, harvest compound-constraint follow-up questions the same way Doc 314 does — input the primary keyword into Perplexity.ai, record the initial answer, click through the follow-up prompts it generates (L1, then L2), and harvest until they go generic. Minimum 3 per keyword. **If no live Perplexity connection is available**, use the WebSearch Compound-Constraint Harvesting substitute instead (Doc 314 Step 2B): pair the keyword with real constraints already in your other pulled data (Ubersuggest, PAA, GSC, the cluster map — never an invented scenario), search each pairing, and harvest only questions/phrasings that trace to something actually found. Tag substitute-sourced items `source: "websearch_substitute"` so it's clear which method was used, and note in the go-get list output which one applied.

**Search Console:** access is limited to a few people, so the team works from the GSC owner's shared full export (uploaded to the GPT on a schedule); isolate the target page's rows from that export yourself. Page-filtered GSC (Search Console filtered to one URL) is cleaner, but only the owner can produce it, treat it as a bonus, never a requirement, and never ask a requester without access to page-filter.

**Go-get list template (your Phase 1 output) — label every item with its action so nothing is ambiguous:**
- *Bulk-analyze in Ubersuggest:* [keyword list]
- *Run in Answer the Public (Top Ideas + PAA by Google, one at a time):* [terms]
- *Harvest Perplexity follow-ups (or run the WebSearch substitute if no Perplexity access):* [keyword(s)]
- *Pull these related pages (to decide consolidation / cluster / links):* [content URLs, e.g., /leaking-roof/, /ice-dam-removal/]
- *Internal-link targets to link to (already exist):* [AEGIS / guardian / pillar URLs]
- *Page-filtered GSC (bonus, GSC owner only; otherwise isolate rows from the shared export):* [target URL(s)]
- *Pull Doc 113 (Citation Resource Bank) for this page's technical/scientific claims (added August 2, 2026, Karen):* [guardian(s)/mechanism(s) this page relies on] — required whenever the page will carry the `## Technical Sources` block (Doc 192 item 6A), which is every guardian/mechanism page; format lives in Doc 113 §2.0, not restated here (Doc 208 Step 0). This is a separate pull from each track's own Step 3B (which checks mechanism *accuracy*) — this one gathers the actual sources for the reader-facing citations block.

Never give a bare list of URLs; always say what to do with each.

## 7C. Keyword bundles and tight sub-clusters

**Deploy the keyword bundle (collecting it is only half the job).** The win is making one page rank for the whole bundle, not just the head term.
1. Group the pulled keywords into the single bundle this page owns: the head term plus its close variants, synonyms, and the questions around it.
2. Map the bundle onto the page: head term in the H1 and title, variants as H2s and H3s, question keywords as FAQ questions answered on the page.
3. One page, many keywords. If you pulled a keyword and placed it nowhere, either place it or drop it from the bundle. Do not collect data you do not use.
Self-check: every keyword in the target bundle appears in a heading, an FAQ, or the body.

**Keep sub-clusters tight (do not sprawl).** This applies to every cluster on any topic. When you propose related pages, a sub-cluster is only the siblings that share BOTH the same buyer intent AND the same guardian/mechanism as the page.
- Find the edge with two tests: (1) does the sibling serve the same buyer intent, and (2) does it resolve to the same guardian/mechanism? If either answer is no, it belongs to a different cluster.
- Expand only to true siblings; stop at the natural edge. Do not chase loosely associated topics just because they sit in the same broad subject.
- Name the sub-cluster and say why you are asking, so the requester is not puzzled by an off-topic ask. Never hand over a bare list of loosely related topics.
- A topic that needs a different guardian or a different buyer intent is a separate cluster: flag it for later, do not bundle it here.

**Data windows for granularity.** Use the 16-month GSC export for discovery and bundles (the long window surfaces long-tail queries a short window hides). Use a recent 3-month window to judge current position and momentum. GSC still caps near 1,000 rows and hides very-low-volume anonymized queries either way, so pair it with Ubersuggest for volume and isolate the target page's own rows for per-page granularity.

---

## 7D. FAQ / Answer model for the refresh track

The refresh track follows the same FAQ model as the main pipeline, but because the Refresh Agent is a solo GPT it has no separate SOT agent and no QA chain — it writes the answers itself, to the SOT discipline, and the Step 5 self-audit is the only gate. Quality here depends on the operator running that self-audit faithfully: this track uses the SOT standard without being enforced by it. Hold the line.

Rules:
- **Per-page relevance, not just per-source validity (added July 15, 2026, mirrors Doc 153 v12.9 Step 6C):** a question having a real source (GSC/PAA/Ubersuggest/Answer the Public/Gold Answer) is necessary but not sufficient. Confirm it also answers something *this specific page* covers — not just something adjacent within the broader keyword universe. A real, properly sourced question that actually belongs to a different page's topic doesn't earn a slot here just because it's real; route it to the page it belongs on, or drop it. The main pipeline enforces this with a formal disposition table (Doc 153 Step 6B's Keyword Bundle Mapping: `covered_on_this_page` vs `routed_elsewhere`); this track has no such table, which is exactly why the self-audit (Step 5) has to catch it by hand instead — treat "is this really about the page I'm refreshing, or just the keyword cluster around it" as its own question, separate from "do I have a source."
- **Structural exception:** required page-type content that answers no searched question at all (MMGG's mandated trade-enablement guardian table, a wholesale-pricing/routing block) isn't a source-bearing FAQ entry and isn't subject to the question-sourcing rules above, same as a CTA isn't. See Doc 361-MMGG Instructions Step 4.
- **Per-page relevance, tailored, not cloned (revised September 18, 2026; corrected September 19, 2026, Karen — see Doc 163 §12B).** Topic questions are answered on the page being refreshed. A category-level question ("do gutter guards work," "are gutter guards worth it") can also be answered here, tailored to this page — it no longer has to be answered only on its owning pillar, and it does not need to link back to that pillar's treatment. What's never allowed is copy-pasting the identical answer block from another URL; write it fresh for this page, and anchor it back to a guardian, AEGIS 5X, or the brand (the existing four-beat bridge/mechanism close does this — nothing new to add). **Lead the FAQ with the two most commonly-asked questions for this page's topic**, by real search demand, then the more page-specific ones.
- **No separate FAQ or SOT page.** FAQ content is embedded in the page. A question earns its own page only when data justifies it, never by default.
- **Write FAQ/Quick-Answer content to the SOT compression standard:** first sentence states the conclusion; failure-first (name what goes wrong before the fix); rewrite any answer that needs more than two sentences to reach the point; 3-6 sentences; each answer entity-bound to a guardian / AEGIS 5X through mechanism.
- **Above-the-fold "Your Questions Answered" = truncated previews + jump link.** Show the top ~3 broadest questions as `**Question?**` followed by the **front-loaded first sentence(s) of the answer only** — written so the preview is self-contained and citable as-is — then a `[Read the full answer ↓](#faq-slug)` link. The **full answer lives once**, down in the FAQ, behind an `<a id="faq-slug"></a>` anchor the preview links to. Preview above, single source-of-truth answer below: no duplication. Follow the three previews with the soft CTA + trust bar (the post-Your-Questions-Answered conversion unit).
- **Front-load the answer.** The primary question's direct answer sits in the first ~30% of the page (in or just under Key Takeaways); most AI citations come from there.
- **FAQ schema is extraction-only.** Google deprecated FAQ rich results (May 7, 2026); keep FAQPage schema for AI extraction where the page has real FAQ content, not for a SERP feature.
- **Extraction-ready chunking (Doc 122 standards, embedded here because this GPT runs off this Knowledge Pack, not the doc library):** write every FAQ answer as a self-contained retrieval chunk — it must hold its full meaning lifted out alone, with no dependence on the question wording or the neighboring answers. Name the subject as an explicit noun in the first sentence (e.g., "Gutter guard installation costs…", never "It costs…"), so the chunk carries its own entity. One question = one chunk = one idea; the 3–6 sentence cap already lands each answer in the retrieval-friendly zone. These are the Doc 122 (Retrieval & Chunking) rules that make an answer machine-extractable.
- **FAQ section structure matches the main pages exactly.** Group the FAQ under `### ` topic categories using the same scheme the guardian/pillar page for that topic uses — e.g., the ShingleSafe pages use **Water Control → Shingle Protection and Warranty → Manufacturer Approvals → The ShingleSafe Method → ShingleSafe and AEGIS 5X** — ordered by reader state (broad → mechanism → evaluation → decision). Fold the three above-fold questions into the category they belong to; do **not** repeat them as a separate "top questions" group (the above-fold previews anchor-link into their category). Open each category with a one-line italic bridge so the set doesn't read as stacked blocks, and drop numeric "FAQ N:" prefixes.

---

## 7D-2. Restricted & Sensitive Claims (embedded from Doc 113 §6.0 — MANDATORY, all three tracks)

This GPT has no QA chain of its own, so these safety/legal rules — which the main pipeline enforces via Doc 328 — are embedded here directly rather than left as an unenforced reference. Check every refreshed page against this table before handoff:

| Claim Type | Rule |
| :--- | :--- |
| **Absolute promises** ("never clean your gutters again," "100% clog-proof," or equivalent) | **Prohibited.** No universal/absolute claim. Use qualified language ("highly resistant to clogs," "designed to keep debris moving"). |
| **Specific ROI guarantees** (e.g., "you will save $5,000") | **Prohibited.** Cite average water-damage-claim costs instead of promising a dollar outcome. |
| **Medical or health claims** (preventing mold-related illness, etc.) | **Prohibited.** Stick to the mechanics of water diversion / intrusion prevention. |
| **Product-specific scientific testing** | **Prohibited.** Never claim FHWA/TSI/academic studies tested MasterShield, Klean Gutter, or MMGG directly — cite them for the mechanism only, never the product. |
| **Named competitors** (Lowe's, Home Depot, LeafFilter, etc.) | **Permitted** when the name is the actual target keyword or the basis of a legitimate, evidence-based comparison. **Not permitted** for unverifiable disparagement — any claim about a named or unnamed competitor's product, test, or practice with no citable source. |
| **Named customers in testimonials** | **Permitted** — real customer reviews may use the customer's real name, no additional clearance needed. |
| **Named non-employees who aren't customers** (a dealer, a dealer's family member, an independent professional cited as an expert) | **Requires Karen's documented clearance before the name ships.** Keep anonymized ("a [brand] dealer," "an independent roofer") until cleared — swap in whichever brand the page is for, not MasterShield by default. |
| **"Breaking the roof seal" during installation** (added July 23, 2026, Karen) | **Prohibited.** Do not state or imply that installation breaks, disrupts, or voids the roof's factory seal. The seal is a heat-activated adhesive that re-adheres as the roof heats in sunlight; disturbing it during installation doesn't cause lasting failure unless the shingle was already compromised beforehand. This describes a problem that doesn't exist as stated. Reference only, not a claim to volunteer: what actually voids a roof warranty during installation is nails/screws through the shingle, ripping a shingle, removing nails holding a shingle, or ramping shingles — fine to name where directly relevant (installer training, safety/quality points), just never as "breaking the seal." |

**Any hit on a Prohibited row, or a named non-employee/non-competitor with no clearance note, is a hold — flag it in the handoff notes and do not ship it.** This is not adjudicated by this track (same as new facts, below); it's a hard stop either way.

## 7E. New facts during a refresh

This GPT runs off its own self-contained Knowledge Pack, not the doc library, and has no QA chain of its own (see 7D). That means a new claim discovered mid-refresh has no in-track way to get vetted.

**New facts during a refresh.** If a refresh surfaces a claim that isn't already in this Knowledge Pack or Doc 432, do not write it into the page. Flag it in the handoff notes for Karen instead, worded as a candidate, not a stated fact. Treat it as unavailable for this page until it comes back promoted through the main pipeline's fact review (**Doc 207, Fact Nugget System**). Do not adjudicate it yourself; this track holds, it doesn't gate.

**Scope the hold (NEW — Phase 1, October 31, 2026, Karen).** When a new fact is held per this section, record it as a `human_review` entry: `scope: plan` if the fact is load-bearing for the page's own argument or classification (rare — matches this section's existing "this track holds, it doesn't gate" language, which already describes the non-blocking default); `scope: section` otherwise, naming the location. A `scope: section` hold does not stop the refresh from proceeding on unaffected sections; a `scope: plan` hold does. This is the identical distinction applied to Doc 153/316/320/324 — stated here once because all three brand tracks (MasterShield, Klean Gutter, MMGG) share this file rather than needing it three times.

**Closing step — harvest the FINAL APPROVED article back into the KB (required, per Doc 207).** After Karen approves the page, take the version that actually ships and list every claim in it that isn't already in the KB Master Library — including anything Karen added or reworded during approval — and route those to the KB as **`Needs Review`**. This is the binding harvest: approval-stage edits carry knowledge the mid-refresh flag never saw, and that knowledge must get back into the KB or it dies on the page. The agent captures and routes; it never marks anything Approved. This is what closes the loop — the KB feeds the page, and the approved page feeds the KB.

## 7F. Named Callouts (Doc 194) — pointer only

This file governs sourcing and procedure, not page formatting, so it does not restate Doc 194's callout definitions. For completeness: the eight named components are **Ask This, How This Benefits You, From the Field, The Short Version, CTA / action box, Compare This, Watch For This,** and **In Their Words** — full definitions, placement, and the Mix requirement (at least three distinct components per page) live in **Doc 194 (authority)**, applied by each track's own Instructions + Knowledge Pack. Relevant to this file specifically: **In Their Words** draws from the same Doc 113 §3.4 approved-testimonial bank this section's FAQ/fact-sourcing rules already govern — a testimonial surfaced during sourcing is a candidate for that callout, not just supporting color for prose.

---

**Version 1.5 (July 23, 2026, Karen):** Added a row to the §7D-2 Restricted & Sensitive Claims table prohibiting the "breaking the roof seal" installation claim across all three brand tracks, mirroring the new row added to the source doctrine, Doc 113 §6.0. Root cause of adding it here too: this table is embedded (a full copy for GPT tracks with no QA chain of their own), not a pointer, so a Doc 113-only edit would have silently drifted out of sync with what this track actually enforces.

**Version 1.2 (July 12, 2026):**
- Declared this file explicitly shared across all three Doc 361 tracks (MasterShield, Klean, MMGG), built alongside the new Doc 361-KG and Doc 361-MMGG Instructions/Knowledge Pack files.
- Added the "which page's data" note to §7's source priority: Klean and MMGG very often source from MasterShield's real data pull (confirmed by Karen: neither has meaningful search history of its own for most keywords), cited as such rather than treated as their own.
- Added the reframed-audience/topic-not-phrase check to §7 (mirrors Doc 153 v12.6) and the structural exception to §7D (required non-FAQ trade content isn't source-bearing), both needed for the new MMGG track.
- Noted that the "common verified question themes" list is the shared consumer topic list all three brands reframe from, not brand-specific research.

**Version 1.1 (July 12, 2026):**
- Added a hard cap (2 per page) to the §7 fallback-question rule, matching the same cap just added to the companion Instructions file's FAQ source-tracking requirement and Doc 153 v12.4's Step 6B.
- Added this version header; the file previously had none.
