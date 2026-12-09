# Doc 1710: Pre-Publish Quality Assurance Checklist

**Version 8.8** | **Last Updated: August 6, 2026** | **Full version history:** `RAGSEO Changelog.csv` (moved out of this file August 6, 2026, Karen — agent-facing docs carry no changelog bloat; see that file's rows for this document's name).
**Status:** Tier 1 Governance | **Owns:** Final human sanity check AFTER Auditor (Doc 328) PASS

> **Purpose:** This is the human companion checklist for final review -- a playbook a person follows while doing the last read of a page before it publishes. It runs AFTER Doc 328/329 (Auditor) has passed the content AND Doc 195 (Packaging Audit) has confirmed the file's shape/format. Doc 1710 validates outcomes and judgment calls a machine can't make (does this read naturally, is the Win Vector dominant, would a reader choose this brand) -- it does not re-check anything Doc 328/329 or Doc 195 already checked mechanically.
>
> **Fixed August 1, 2026 (Karen).** This doc previously called itself "the final sanity check" with zero mention of Doc 195 anywhere in the file, while Doc 195 separately called itself "the final gate" with zero mention of this doc -- two documents each claiming to be the last stop before publish, no stated order between them. Resolved: Doc 195 runs first (it's mechanically checkable, cheap, and catches obvious defects before anyone spends human time reading the page); this doc runs last, immediately before Publish, as the human judgment layer nothing upstream can substitute for. (Doc 260 already assumed this exact order in its own steps -- Purpose note references Doc 195, Step 2 references this doc -- the two source docs just never said so themselves.)
>
> **Pipeline Position:** Writer → Doc 328/329 (Auditor, content) → Doc 195 (Packaging Audit, format/shape) → **Doc 1710 (this doc -- human playbook & final judgment checklist)** → Publish (Doc 260).
>
> **MANDATORY PRE-CHECK:** Before starting this checklist, open **Doc 900 (Validation Reference)** and **Doc 317 (Premium Builder / Simple Science Voice Standard)**. Doc 900 is the master quick-reference for page-type specs and common failure patterns; Doc 317 is the voice standard this checklist sanity-checks against. Note the page's `page_type` / `page_subtype` (Doc 153) so you know which page kind you are validating. **Confirm a passing Doc 328/329 report AND a passing Doc 195 report both already exist for this exact slug/version before starting** -- if either is missing, stop and send the page back; this checklist is not a substitute for either.

---

## DECISION SYSTEM (Aligned with Doc 328)

| Result | Meaning | Action |
|--------|---------|--------|
| **PASS** | Content is ready - no critical issues | Proceed to publish |
| **PASS WITH NOTES** | Minor issues - fix before publish | Fix and republish |
| **FAIL** | Critical issues - return to Writer | Do not publish |

**No scoring percentages — this is a human judgment gate, not a numeric replica of Doc 328's 10-question rubric (fixed August 1, 2026, Karen: the old line claimed to "match Doc 328 logic," but Doc 328 scores fractionally — 8/10 minimum — while this checklist has never scored that way and a person reviewing by eye can't reliably reproduce a percentage anyway).** A CRITICAL ITEM failure, or an overall human judgment of FAIL, sends the page back to the Writer with the specific issue flagged — the same return-to-Writer outcome Doc 328 reaches by point count, reached here by read instead.**

---

## CRITICAL ITEMS (Auto-Fail)

If ANY of these fail, automatic **FAIL** regardless of anything else:
- [ ] Execution Plan deviation (any deviation = FAIL)
- [ ] Prohibited moves violated (any = automatic FAIL)
- [ ] Missing traceability (plan_id, version, writer_id)
- [ ] Win Vector weak or inconsistent
- [ ] Generic content (could apply to any competitor)
- [ ] Narrative strategy failure — buyer_state ignored, narrative_attack not followed, language_translation not applied, field_stories missing, or proof_entity_ownership violated

---

## Section 1: STRUCTURED OUTPUT VALIDATION — now owned by Doc 195/328 (fixed August 1, 2026)

This section used to re-check the same YAML/schema fields Doc 195's PKG2 and Doc 328's Section 0 already check mechanically -- a duplicate of a spec that lives authoritatively elsewhere, and exactly the kind of restated fact that has gone stale here before (see the v8.1/v8.2 fixes below, and Section 15f's "2 vs 3" fix in this same pass). Removed the checkbox duplicate. Confirm instead:

| What to Check | ✅ Done |
|---|:---:|
| **Doc 195 report on file, PASS** — packaging/shape (plan_id, version, writer_id, extractable_blocks, cta_blocks, internal_links, entity_usage, execution_plan_alignment, and their Doc 192 v2.15 shapes) already verified? | ☐ |
| **Doc 328/329 report on file, PASS** — content/traceability already verified? | ☐ |

If either is missing or FAIL, stop here -- do not re-derive these checks by hand, and do not proceed past this section.

---

## Section 2: EXECUTION PLAN ENFORCEMENT (Hard - Must Pass)

| What to Check | ✅ Done |
|---|:---:|
| **H1 Matches Plan** — Exact match to Execution Plan? | ☐ |
| **H2s Match Plan** — Exact match to Execution Plan? | ☐ |
| **Prohibited Moves** — Any violation = automatic FAIL | ☐ |
| **Structure Deviation** — Any deviation from plan = FAIL | ☐ |

---

## Section 3: WIN VECTOR QUALITY (Must Pass)

| What to Check | ✅ Done |
|---|:---:|
| **Clarity** — Is Win Vector clear and specific? | ☐ |
| **Consistency** — Is Win Vector reinforced throughout? | ☐ |
| **Dominance** — Is Win Vector the dominant argument (not diluted)? | ☐ |
| **No Competing Narratives** — Does article NOT introduce multiple explanations? | ☐ |

---

## Section 4: "DOES THIS WIN?" CHECK (Outcome-Based - Must Pass)

| What to Check | ✅ Done |
|---|:---:|
| **Information Gain** — Does this include insight NOT in top competitors? | ☐ |
| **Generic Content Filter** — Could this apply to any generic competitor? If yes = FAIL | ☐ |
| **Extraction Dominance** — Are extractable blocks clearer/directer than typical SERP answers? | ☐ |
| **Decision Driver** — Would this article make a reader choose this brand or take the next step? If no/unclear = FAIL | ☐ |
| **Section Purpose** — Does each section advance the Win Vector? | ☐ |

---

## Section 5: EXTRACTABLE BLOCK QUALITY

| What to Check | ✅ Done |
|---|:---:|
| **Answers Question** — Does each block answer ONE specific question? | ☐ |
| **Stand Alone** — Is block understandable without context? | ☐ |
| **Better than SERP** — Is block clearer than typical search result? | ☐ |
| **No Filler** — Does block contain only essential information? | ☐ |

---

## Section 6: BRAND & VOICE (Quick Check)

| What to Check | ✅ Done |
|---|:---:|
| **Brand Voice** — Does content match brand (Knowledgeable/Helpful/Generous)? | ☐ |
| **Prohibited Phrases** — No "best in world", "guaranteed", etc.? | ☐ |
| **Klean Gutter Clarity** — For KG: Does it simplify decisions, not sound like MasterShield? | ☐ |
| **MMGG Business Outcomes** — For B2B: Does each section state business outcome? | ☐ |
| **Brand vs. Dealer Responsibility** — Design/materials/engineering/warranty/standards stay with the brand; selling/pricing/financing/installing stay with the local independent dealer — never swapped either direction? (Doc 110 Constraint 15, added August 1, 2026, Karen; not applicable to MMGG) | ☐ |
| **Dignity / No Manufactured Fear** — A replacement buyer's earlier purchase is never framed as a mistake, and no fear is manufactured for the sake of conversion? (Doc 100 §11.0, the Grace lens, added August 1, 2026, Karen) | ☐ |
| **Named Callout Mix (Doc 194)** — At least 3 distinct named callouts used (of the 8: Ask This, How This Benefits You, From the Field, The Short Version, Compare This, Watch For This, In Their Words, CTA), each with its own `.callout` modifier class/color -- not the same one or two repeated? (Added August 1, 2026 -- no check for this existed anywhere in this doc before.) | ☐ |

---

## Section 7: CTA & CONVERSION (Quick Check)

| What to Check | ✅ Done |
|---|:---:|
| **CTA Type Matches Plan** — soft/medium/hard correct per plan? | ☐ |
| **No FAQ CTAs** — No CTAs inside FAQ section? | ☐ |
| **CTA-Trust Pairing** — Each CTA has adjacent trust signal? | ☐ |

> **Full CTA placement check → See Section 12 (per Doc 180)**

---

## Section 8: HUMAN READABILITY (Final Gate)

| What to Check | ✅ Done |
|---|:---:|
| **Natural Flow** — Does content read naturally? | ☐ |
| **Not Mechanical** — Does it NOT feel forced or robotic? | ☐ |
| **Clear Journey** — Can a human follow the argument? | ☐ |

---

## Section 9: E-E-A-T & AUTHORITY

| What to Check | ✅ Done |
|---|:---:|
| **Author Bio (technical)** — Is Karen Sager bio present (Experience/Expertise/Trust)? | ☐ |
| **Author Bio (field)** — Where field claims appear, is Aaron Kapfer credited as field authority? (Karen = technical/mechanism; Aaron = field/what-actually-happens, per Doc 317 §4.2) | ☐ |
| **Date Published** — Original publish date present? | ☐ |
| **Date Updated** — Last modified date present? | ☐ |
| **Third-Party Citations** — 3–5 external sources, cited as superscript numbers → references at the bottom, with NO source names in the prose ("According to…")? (Doc 317 §4.1) | ☐ |
| **Patents Credited** — Patent numbers or documentation referenced? | ☐ |
| **Testing Data** — ASTM, lab tests, or field reviews cited? | ☐ |

---

## Section 10: SCHEMA READINESS

| What to Check | ✅ Done |
|---|:---:|
| **FAQ answers (SOT-sourced)** — embedded FAQ answers present, count driven by the question set (not a fixed 20); above-the-fold **Your Questions Answered** renders as the `.qa` component (bold question + 1-2 sentence teaser, full-answer link embedded in the teaser's own closing words, never a separate "Jump to full answer" tag), NOT flowing prose (Doc 192 v2.0 reversed the earlier de-staged-prose rule) | ☐ |
| **FAQ Schema Markup** — FAQPage schema present where the page has real FAQ content (AI-extraction only; FAQ rich results deprecated May 7 2026) | ☐ |
| **PAA Mapping** — Questions match actual search intent? | ☐ |
| **Breadcrumbs** — Navigation breadcrumbs present? | ☐ |
| **Product Schema** — Does the page's product schema markup reflect this brand's actual specs/pricing (MasterShield, Klean Gutter, or MMGG — whichever brand this page belongs to), not a hardcoded assumption of one brand? (Generalized August 1, 2026, Karen: this row previously named MasterShield specifically in an otherwise brand-agnostic checklist; the reviewer's job is simply to confirm the schema is present and correct for the brand in front of them.) | ☐ |
| **Review Schema** — Star ratings or review blocks? | ☐ |

---

## Section 11: VOICE CHECK (Doc 317 sanity check)

*Doc 328 Section 2B does the hard enforcement (paragraph length, teach-then-prove, source-led, citation quota, page-type voice match). This is the human gut-check that the page sounds right.*

| What to Check | ✅ Done |
|---|:---:|
| **"Matt Risinger" Test** — Does this sound like a trusted expert neighbor talking, not a brochure? | ☐ |
| **No Meta-Narration** — Does the copy ever refer to itself ("this section," "this page," "as discussed above," "what comes next," "what this means for you is") instead of talking directly about the homeowner's problem? (Doc 317 §1.6, added August 1, 2026, Karen) | ☐ |
| **Bill Nye accessibility (B2C only)** — Is the science made accessible: an everyday analogy before any technical term, a reading level anyone can follow, engaging but not goofy? Reader should finish thinking "I get exactly why that works, and that was kind of interesting." (Skip for B2B/MMGG.) | ☐ |
| **B2B register (MMGG only)** — On MMGG, is it the business-partner voice (trade audience), with the Bill Nye accessible-science layer OFF? | ☐ |
| **Teach-then-prove** — Is each mechanism explained in plain language BEFORE it is named? No jargon leading a paragraph. | ☐ |
| **Karen + Aaron both present** — Technical authority (Karen) AND field authority (Aaron) appear in their right domains, plainspoken, attribution after the statement? | ☐ |
| **No source-led prose** — No "According to…", "Research shows…"; sources sit quietly in superscript references. | ☐ |
| **Paragraphs not walls** — Body paragraphs stay short (≈4 sentences max)? | ☐ |
| **Direct Language** — Confident claims, not hedging? | ☐ |
| **Job Site Language** — Real conditions, not generic concepts? | ☐ |
| **No Brochure Feel** — Does it feel like a person, not marketing copy? | ☐ |

---

## Section 12: CTA PLACEMENT (per Doc 180)

| What to Check | ✅ Done |
|---|:---:|
| **Post-Answer Soft CTA (never collapses)** — soft CTA + trust bar immediately below Your Questions Answered? Required at every page length. | ☐ |
| **Pre-FAQ Hard CTA** — hard CTA immediately before the FAQ section? | ☐ |
| **Bottom Hard CTA** — primary CTA at the end, resolving the page's anxiety? | ☐ |
| **Section-End Only** — every CTA at an H2 boundary; none mid-section or after a caveat? | ☐ |
| **CTA Spacing** — no two CTAs back-to-back; no ~3,000-word stretch with none? | ☐ |
| **CTA-Trust Pairing** — each CTA adjacent to a trust signal? | ☐ |
| **No FAQ CTAs** — CTAs NOT inside the FAQ section? | ☐ |
| **One Hero, page-appropriate** — exactly one header image fitting the page (problem or beauty), thumbnail-legible? | ☐ |
| **No Above-the-Fold Images** — no images between Key Takeaways and Your Questions Answered? | ☐ |
| **Images Unstacked & At Seams** — body images at paragraph boundaries, none splitting a paragraph, none stacked, none in the paragraph before a section-end CTA? | ☐ |

> **CTA Thinning (Human Judgment Gate):** After confirming all CTAs are correctly placed by structural milestone, read the page as a reader. If any two adjacent middle CTAs feel crowded — particularly if a final body CTA and the pre-FAQ hard CTA sit within ~600 words of each other — remove the earlier one. Fewer, more impactful CTAs in the right locations outperform technically compliant but overcrowded placement. **The three fixed anchors (post-Your Questions Answered soft CTA, pre-FAQ hard CTA, bottom hard CTA) are not subject to thinning.** Thinning authority applies to middle body CTAs only. The human reviewer may remove a middle CTA without returning the page to the writer.

---

## Section 13: INTERNAL LINKS

| What to Check | ✅ Done |
|---|:---:|
| **Cluster Links** — Links to 3 relevant Cluster pages? | ☐ |
| **Anchor Text** — Keyword-rich anchor text (not "click here")? | ☐ |
| **Local Page Link** — Link to installer directory? | ☐ |
| **Next Step Routing** — Bottom of page routes to next logical step? | ☐ |
| **Navigational Intent Fit (added August 1, 2026, Karen — Doc 144)** — Does each standalone "Learn more about X →" link route toward something its section actually raised, not an unrelated destination bolted on because a link slot was open? Are any two stacked with nothing between them? | ☐ |

---

## Section 14: TENSION GRADIENT (per Doc 104)

| Layer | ✅ Done |
|---|:---:|
| **Clarity** — Hook with common belief? | ☐ |
| **Concern** — Shows the problem? | ☐ |
| **Consequence** — Stakes stated? | ☐ |
| **Reassurance** — Proof/credentials? | ☐ |
| **Control** — Mechanism explained? | ☐ |
| **Confidence** — Why this works? | ☐ |
| **Action** — Clear CTA? | ☐ |

---

## Section 15: NARRATIVE STRATEGY ALIGNMENT (from Doc 155)

Validates the article follows the narrative strategy fields from the Execution Plan (governed by Doc 155).

### 15a. Buyer State Alignment

| What to Check | ✅ Done |
|---|:---:|
| **Tone matches buyer_state** — Is the tone/depth appropriate for the declared primary buyer state (first_time_buyer, replacement_buyer, diagnostic_buyer, comparison_buyer)? | ☐ |
| **First-time buyer checklist** — If primary = `first_time_buyer`, does the article use evaluation framing (not diagnosis)? Per Doc 155 Section 6.7, first-time buyers need checklist-style assessment, not problem diagnosis. | ☐ |
| **Replacement buyer failure focus** — If primary = `replacement_buyer`, does the article explain why previous systems fail before presenting the solution? | ☐ |
| **Diagnostic buyer names the problem** — If primary = `diagnostic_buyer`, does the article name the homeowner's unarticulated problem early? | ☐ |
| **Comparison buyer differentiation** — If primary = `comparison_buyer`, does the article lead with differentiation rather than basic education? | ☐ |

### 15b. Narrative Attack Progression

| What to Check | ✅ Done |
|---|:---:|
| **Starting belief honored** — Does the article start where the reader actually is (reader_starting_belief), not where the brand wants them to be? | ☐ |
| **Final belief earned** — Does the section progression logically arrive at final_belief, not start with it? | ☐ |
| **Section purpose** — Does every H2 advance the narrative_attack arc? Edge cases are not the main battlefield (per Doc 155 Section 6.2). | ☐ |
| **No competing narrative** — Does the article avoid introducing a secondary argument that undermines the primary attack? | ☐ |

### 15c. Language Translation Compliance

| What to Check | ✅ Done |
|---|:---:|
| **Internal jargon check** — Are internal mechanism terms ("hydraulic behavior", "velocity exceeds intake stability") replaced with homeowner language ("how water moves", "water jumps the gutter")? | ☐ |
| **Translation applied consistently** — Is the language_translation block from the Execution Plan applied throughout, not just in the first section? | ☐ |
| **7th-grade readability** — Does the language pass the "would a neighbor say this?" test per Doc 155 Section 3? | ☐ |

### 15d. Field Story Presence

| What to Check | ✅ Done |
|---|:---:|
| **Field stories present** — Every mechanism_explanation section has homeowner_observation → field_reality → mechanism_translation? | ☐ |
| **Not abstract** — Are field stories grounded in observable behavior, not hypothetical scenarios? | ☐ |
| **Execution Plan compliance** — If `field_story_required: true` in a section's metadata, is the field story populated and substantive? | ☐ |

### 15e. Proof Entity Ownership

| What to Check | ✅ Done |
|---|:---:|
| **Proof attaches to correct entity** — On TAP pages, does proof attach to AEGIS 5X, not the brand name? | ☐ |
| **Non-TAP pages correct** — On non-TAP pages, does proof attach to the page's target entity? | ☐ |
| **No entity confusion** — Are there any statements where the reader could be unclear which entity the proof supports? | ☐ |

### 15f. Key Takeaways Quality Gate (per Doc 155 Section 5)

| What to Check | ✅ Done |
|---|:---:|
| **Lived homeowner behavior** — Do Key Takeaways bullets describe specific homeowner frustrations, not abstract mechanism benefits? | ☐ |
| **Not jargon-heavy** — Do bullets avoid internal mechanism language? | ☐ |
| **Curiosity hooks** — Would Key Takeaways make a skimming reader think "That's exactly why I'm here"? | ☐ |
| **Above-fold Your Questions Answered teasers** — Are all **3** teasers present (Doc 192 §3 -- the 3 broadest reader questions), each a truncated 1-2 sentence teaser with the full-answer link embedded in the teaser's own closing words, never a full standalone answer and never a separate "Jump to full answer" tag? (Fixed August 1, 2026 -- this line previously said "2," stale against Doc 192's long-standing "3" requirement -- the specific bug Karen caught.) | ☐ |

---

## ESCALATION RULE

If issue originates from Execution Plan (not Writer error):
- **Escalate to Strategist (Doc 304), not Writer**

Examples:
- Win Vector is unclear in plan
- Structure doesn't make sense
- Prohibited moves are contradictory

---

## PRIORITIZATION

**Critical (Auto-Fail):**
- Execution Plan deviation
- Prohibited moves
- Missing schema/tracing
- Win Vector weak
- Generic content
- "Does this win?" = no
- Narrative strategy failure (buyer_state, narrative_attack, language_translation, field_story, proof_entity, Key Takeaways quality)

**Non-Critical (Pass with Notes):**
- Minor tone issues
- Minor formatting
- Minor flow issues
- Minor narrative strategy gaps (e.g., one field story weak but others strong)

---

## FINAL DECISION

**Before approving, answer:**

"Would this article make a reader choose this brand or take the next step?"

- **If answer = no/unclear/weak** → FAIL
- **If answer = yes, clear, compelling** → PASS

---

## NOTE ON REDUNDANCY

This checklist does NOT re-check:
- AEO formatting (checked by Doc 328/329)
- Technical specs (checked by Doc 328/329)
- Structure compliance (checked by Doc 328/329)
- Page type specs (checked by Doc 328/329)
- YAML/schema field presence and shape, block order, JSON-LD, cross-page format parity (checked by Doc 195 -- fixed August 1, 2026; this note previously didn't mention Doc 195 at all, which is how Section 1 above ended up quietly re-checking exactly this)

Doc 1710 is the final HUMAN judgment layer -- it validates outcomes and makes the human go/no-go decision, after both Doc 328/329 and Doc 195 have already passed the page.