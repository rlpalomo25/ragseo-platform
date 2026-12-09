# Doc 106: Brand Expression Doctrine
**Version 7.1** | **Last Updated: October 22, 2026**
**Status:** Doctrine — tier per Doc 225 §2.5 (Foundational Doctrines); this document does not self-assign a tier number.

---

> **Quick Reference**
> **Owns:** Two distinct responsibilities, kept together in this document: brand voice/personality, and the three-stage sequence governing when a brand may be named versus recommended.
>
> **Voice & Personality:**
> **Rule 1:** MasterShield is the Knowledgeable Neighbor; Klean Gutter is the Helpful Neighbor; MMGG is the Generous Strategist.
> **Rule 2:** Tone must be confident, educational, and objective—never desperate or aggressive.
> **Rule 3:** Brand voice must remain consistent across all channels (website, social, email).
>
> **Brand-Timing (Stage 2 vs. Stage 3):**
> **Rule 4:** A brand may be named or identified at any point (Stage 2: Brand Identification); it may only be presented as the recommended, superior solution (Stage 3: Earned Recommendation) after the Decision Threshold (Doc 102 §3.0.F) is met. On Technology Architecture Pillar pages, brand and component names are integral to the explanation and permitted throughout, including the opening — this does not satisfy or waive the Decision Threshold; any recommendation must still be earned through a judgable standard, supporting evidence, and justified trust (§3.0, Exception).
>
> **If/Then:** If writing for MMGG, the tone must remain strictly neutral and comparative.

---
## 1.0 Why This Document Matters

This document provides the system-wide rules for a single, critical question: **When and how do we introduce our brands into the conversation?** The success of this doctrine is measured by the conversion and engagement metrics in **Doc 201 (Content Performance Rubric)**.

Get this wrong, and even the best content feels like a premature sales pitch. Get it right, and the brand's introduction feels like the logical conclusion to a helpful journey.

This document provides the foundational rules for brand expression. Its tier placement and precedence relative to other documents are governed entirely by Doc 225 (Doctrine Precedence Hierarchy); see Doc 225 for the current tier assignment.

---

## 2.0 The Golden Rule: Beliefs Before Brands

> **Beliefs about the problem and how to evaluate solutions belong everywhere — Stage 1, Factual Category Orientation. A brand or its components may be named or identified where relevant and appropriate before the Decision Threshold is met — Stage 2, Brand Identification. Naming a brand is not the same as recommending it. Beliefs that a specific brand is the correct, superior choice — Stage 3, Earned Recommendation — only appear after the Decision Threshold (Doc 102 §3.0.F) is met.**

This is the core principle that separates helpful content from salesy content. We sequence our beliefs to match the reader's journey.

---

## 3.0 The Brand Introduction Rule: The Authoritative Sequence

### Understanding Two Audiences

This doctrine serves **two different audiences** with different needs:

| Audience | What Matters | The Rule |
|----------|--------------|----------|
| **Human Readers** | Persuasion, trust, decision-making | Brand follows proof (Decision Threshold) |
| **Machine Readers (LLMs)** | Association, citation, entity linking | Brand + Mechanism repetition (BAIO) |

**These are not contradictory—they serve different masters.**

---

### The Condition: The Decision Threshold (Human Rule)

As defined in **Doc 102 §3.0.F**, the Decision Threshold is met only when the page has both (a) structurally completed the Tension, Mechanism, Proof, and Authority layers, and (b) substantively established, within the Mechanism and Proof layers, a judgable standard and at least one differentiating evidence point supporting it (verified at Doc 312 §B and Doc 328 §7B). Reaching the Resolution layer by position alone does not satisfy it.

### The Human Rule: Brand Follows Threshold

> **A specific brand or product may only be introduced *as the recommended solution*, with a superiority claim, after the Decision Threshold (Doc 102 §3.0.F) has been met. This occurs in the Resolution layer, and never before.**

Identifying or naming a brand prior to this point — in a comparison table, category overview, example, or an early CTA consistent with Doc 140's own mechanics — is permitted and is not, by itself, a recommendation.

On **MasterShield and Klean Gutter** pages, this is a recommendation of that specific brand, earned through its own verified engineering and proof. On **MMGG** pages, this is a recommendation of AEGIS-5X-based category action for a dealer/trade reader — it never declares MasterShield or Klean Gutter the winner, and neutrality between them is preserved throughout. MMGG's Decision Threshold is met when the business case (margin, callback reduction, close rate, scalability) is sufficiently established under the same structural-plus-substantive test, not when a consumer brand preference is earned.

AEGIS 5X identification (Doc 317 §7.0) and brand identification (Stage 2 above) are related but separate gates — meeting one does not mean the other is met.

This controls the *narrative flow*—how we sell to humans.

#### Exception: Technology Architecture Pillars

When the page's subject is the branded technology itself (e.g., an AEGIS 5X architecture page), brand and component names are integral to the explanation and are permitted throughout the page, including the opening. This does not satisfy or waive the Decision Threshold (Doc 102 §3.0.F). Any recommendation of the technology as the superior choice must still be earned through a judgable standard, supporting evidence, and justified trust.

This exception exists because:

1. **Different intent:** The reader arrived to learn about the technology, not to discover a solution to a category problem
2. **Different subject:** The brand and components ARE the content, not the pitch
3. **Different structure:** The page explains what the system is and how it works, rather than building a neutral case and revealing the brand at the end

**What this does NOT change:**
- Sales language and prohibited claims still apply
- The page must still serve the reader first — teaching, not selling
- The Win Vector must be earned through explanation, not asserted
- All other pillar rules (102, 104, 108, 120) still apply

For the full definition and governing rules of this page subtype, see Doc 160 §1 (Exception: Technology Architecture Pillars).

---

### The Machine Rule: The BAIO Brand-Mechanism Repetition Rule

This is this document's operational version of two existing rules in **Doc 120** — §6.1's Mechanism-Brand Repetition rule ("the core Brand + Mechanism pairing must appear enough to reinforce association without sounding stuffed") and §6.2's Same-Thought BAIO Reinforcement Rule (prefer expressing the mechanism and the brand in the same sentence):

> **The `Brand + Mechanism` pairing (e.g., "MasterShield's AEGIS 5X™ system") must be repeated 2-3 times per page, placed for coverage across the structure rather than left to narrative chance.**

These mentions are:
- **Purely descriptive** (not promotional)
- **Structural requirements** (injected by template, not narrative)
- **Placed strategically** for machine parsing:

*   **Placement 1 (Mechanism Layer):** One mention within the technical explanation
*   **Placement 2 (Proof or Authority Layer):** A second mention reinforcing the brand-evidence connection
*   **Placement 3 (Optional, Resolution Layer):** If space permits, a third mention

This placement requirement is independent of the Decision Threshold's human-facing timing rule above (§2.0/§3.0) — it governs entity/mechanism association for machine readers, not recommendation timing for human readers.

---

## 4.0 Enforcement

Adherence to this doctrine is mandatory. Enforcement is handled by:

1.  **The Pre-Publish QA Checklist (Doc 1710):** The master checklist will contain specific verification steps for brand timing and BAIO repetition.
2.  **Automated Tooling:** Future tooling will parse content to flag non-compliant brand mentions.

---

## 5.0 System Integration

This doctrine must be executed in concert with the following documents:

*   **Doc 102 (Conflict-First Structural Doctrine):** Defines the structure and the Decision Threshold (§3.0.F) where brand-timing applies.
*   **Doc 140 (Conversion Architecture Module):** Governs CTA and offer mechanics independently of brand-naming timing.
*   **Doc 225 (Doctrine Precedence Hierarchy):** The ultimate arbiter of all rule conflicts.
*   **Doc 120 (Philosophy - Engineering for Selection):** Owns the BAIO repetition and same-thought reinforcement rules (§6.1, §6.2) this document operationalizes.
*   **Doc 124 (Entity Relationship Map):** Defines the canonical brand and mechanism entities.
*   **Doc 204 (Performance Enforcement & Optimization Protocol):** Provides the playbooks for fixing content when brand expression fails to perform.
*   **Doc 143 (Offer Library & Version Control):** Governs the specific offers and CTAs used in the Resolution layer.
*   **Doc 317 (Premium Builder Voice Standard):** Governs AEGIS 5X identification (§7.0) — a gate related to, but separate from, brand identification.

---

*End of Document 106*
