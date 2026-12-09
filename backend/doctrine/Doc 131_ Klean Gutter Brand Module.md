# Doc 131: Klean Gutter® Brand Module

**Version:** 6.1 | **Last Updated:** September 19, 2026 | **Status:** Active Build Phase

## Overview

This module contains the complete brand voice guidelines and argumentative framework for Klean Gutter. It is designed to be loaded by the AI Writer Agent when generating content for the Klean Gutter brand.

> **Intended For:** AI Writer Agent (Modular Pipeline)  
> **Activation Trigger:** When `Brand = Klean Gutter`

---

> **Quick Reference**
> **Owns:** The voice, tone, and argumentative structure for Klean Gutter®.
> **Positioning:** "The Helpful Neighbor" — Performance and value packed together. Like Samsung, Honda, or Patagonia.
> **Rule 1:** Do not position Klean Gutter relative to MasterShield. It stands completely on its own. The only shared element is the AEGIS 5X™ technology.
> **Rule 2:** The narrative lens focuses on providing a serious, high-performance product at an accessible price point.
> **Rule 3:** Never use "best in the world", "guaranteed to work", or "never clean your gutters again".

---

## 1. Brand Identity

### Legal & Naming Conventions

| Element | Guideline |
|---------|-----------|
| **Legal Brand Name** | Klean Gutter® |
| **Shorthand Reference** | Klean Gutter |
| **Trademark Usage** | Use ® only on the first mention. Subsequent mentions should be plain text. |
| **Primary Product** | Klean Gutter Leaf Guard |
| **Related Brands** | MasterShield®, MicroMeshGutterGuards.com |

> **Note:** The related brands are listed for self-plagiarism detection purposes during content generation. Do not mention MasterShield in Klean Gutter content.

---

## 2. Brand Voice & Argument Architecture

The voice and argument structure defined here directly implements the **Brand Argument Architecture (Doc 135)**.

### 2.1 The 7 Layers of Brand Argument

| Layer | Definition |
|-------|------------|
| **Doctrine** | Homeowners deserve a high-performance, engineered gutter guard without paying the absolute top-tier premium. |
| **Narrative Lens** | The Helpful Neighbor. The narrative focuses on practical value, reliable performance, and smart engineering. It speaks to homeowners who want a serious product that works, without the fluff. |
| **Argument Posture** | Problem → Smart Engineering (AEGIS 5X) → Reliable Performance → Exceptional Value |
| **Claim Hierarchy** | 1. Unsolved Homeowner Pain, 2. Why "Contractor Grade" Fails, 3. The AEGIS 5X Advantage, 4. Long-Term Value |
| **Evidence Profile** | Practical comparisons, long-term durability, engineering logic explained simply, value-over-time metrics |
| **Voice & Tone** | Helpful, practical, straightforward, and confident. Like a knowledgeable neighbor recommending a reliable brand (e.g., Honda, Patagonia). |
| **Reader Cognitive Role** | Smart shopper who wants premium performance and is willing to invest in quality, but demands strong value for their money. |

**Reading Level:** 7th grade — clear, accessible, and free of unnecessary jargon.

---

### 2.2 Article Archetype Selection

The Router determines which archetype to use based on three factors:

1. **SERP Format Alignment:** If the dominant SERP format is a list, video, or non-narrative, the Router selects an archetype that matches (e.g., Comparison, Buyer Guide).
2. **Keyword Intent & Decision Axis:** The keyword's primary intent and the cluster's Decision Axis are matched to the most appropriate archetype.
3. **Rotation Check:** The Router ensures the selected archetype wasn't used in the immediately preceding article within the same cluster. If it was, the next-best fit is selected.

#### Rotation Protocol

To prevent structural repetition, the system rotates through **12 approved article archetypes**. The rule is simple:

> **Do not repeat the same archetype in consecutive articles within the same cluster.**

#### Klean Gutter Preferred Archetypes

These archetypes align best with the Klean Gutter voice and audience:

- Buyer Guide
- Comparison
- Explainer
- Scenario Narrative

#### All 12 Approved Archetypes

| # | Archetype | Reader Role | Structure |
|---|-----------|-------------|-----------|
| 1 | **Explainer** | Learner | Concept → Why It Matters → How It Works → Key Factors → Implications |
| 2 | **Diagnostic** | Investigator | Symptom → Possible Causes → How to Identify → Explanation → Solutions |
| 3 | **Myth-Buster** | Skeptic | Common Belief → Why Believed → Evidence Against → Correct Explanation → Better Approach |
| 4 | **Comparison** | Evaluator | Decision Problem → Criteria → Side-by-Side → Tradeoffs → Recommendation |
| 5 | **Buyer Guide** | Shopper | Buying Problem → What to Look For → Key Features → Common Mistakes → Best Choice |
| 6 | **Problem Escalation** | Concerned Homeowner | Small Problem → What Happens If Ignored → Escalation Chain → Real Risks → Prevention |
| 7 | **Mechanism Deep Dive** | Engineer | System Overview → Components → Interaction of Parts → Performance Factors → Design Implications |
| 8 | **Scenario Narrative** | Participant | Realistic Scenario → Problem Emerges → Investigation → Resolution → Lesson Learned |
| 9 | **Framework** | Strategist | Complex Decision → Key Criteria → Evaluation Framework → Example Application → Final Guidance |
| 10 | **Data Breakdown** | Analyst | Data Question → Data Source → Findings → Interpretation → Practical Meaning |
| 11 | **Failure Analysis** | Troubleshooter | Expected Outcome → Failure Scenario → Root Cause → System Weakness → Better Design |
| 12 | **Evolution Story** | Observer of Innovation | Original Problem → Early Solutions → Limitations → New Innovation → Modern Best Practice |

---

### 2.3 Prohibited Phrases

The following language is not permitted in Klean Gutter content:

- ~~"best in the world"~~
- ~~"guaranteed to work"~~
- ~~"never clean your gutters again"~~ — *Replace with "virtually eliminates"*

---

## 3. Product Mechanism

- **Primary Mechanism Name:** AEGIS 5X™
- **Primary Differentiator Statement:** *"Premium performance and smart engineering, packed into an accessible solution."*

---

## 4. Claims, Pricing & Routing Rules

| Element | Specification |
|---------|---------------|
| **Warranty** | 25-Year Transferable Warranty |
| **Investment Range** (150-foot home) | $4,200–$5,000 (one-time cost) |
| **Cost Per Foot** | $28–$33/ft (internal reference only) |
| **Comparative Savings** (20 years) | $5,000–$15,000+ vs. gutter cleaning and potential damage risk |

### 4.1 Pricing Routing Rule

All pages must route pricing-related interest to the dedicated **Cost Pillar Page** or relevant **Cost Cluster Page** as a full body section. No other page may contain pricing information written out as its own section.

**FAQ carve-out (added September 19, 2026, Karen):** this governs full H2/H3 body sections, not FAQ entries. A self-contained FAQ-format answer to a pricing question stays exactly where it is, per Doc 163 §12B (Per-Page Relevance & Ordering Rule). When pricing is the next logical thought on a non-cost page, replace a would-be section with a link to the Cost Pillar/Cluster page, embedded naturally in a sentence per Doc 320's Link Discipline rule — not a standalone Navigational Intent link (Doc 144 excludes general-resource links like a cost page from that treatment).

### 4.2 Comparison Routing Rule (added September 19, 2026, Karen)

The same rule applies to head-to-head or category-wide comparison content. All comparison queries must route to the dedicated **Comparison Pillar Page** or relevant **Comparison Cluster Page** (Doc 316-C). No other page should carry a full body section or comparison table on this topic.

**FAQ carve-out:** identical to 4.1 — a self-contained FAQ answer to a comparison question is correct and stays in place (Doc 163 §12B). The violation is a full section duplicating the Comparison Pillar's content instead of linking to it.

---

## 5. Proof Assets

These assets are loaded only when instructed by a Page Type Module. Each has a defined usage rule that must be followed exactly.

### 5.1 Author Bios

#### Primary Author: Aaron Kapfer

- **Role:** Success Team Leader, MicroMeshGutterGuards.com
- **Background:** Seasoned professional in the gutter protection industry since 2000. Originally from Cape Girardeau, MO. Has collaborated with major brands including LeafGuard, MasterShield Gutter Protection, KleanGutter Gutter Protection, and MicroMax Gutter Protection. Since joining MicroMeshGutterGuards.com in 2020, Aaron has been instrumental in helping companies expand their gutter protection businesses. Expertise spans Installation, Sales, and Marketing training, with a focus on enhancing company efficiency and improving customer service.

**Usage Rule:** Aaron is the default author for all Klean Gutter content. Use the Karen Sager bio only when high E-E-A-T content requires stronger authority signals.

#### Secondary Author: Karen Sager (High E-E-A-T)

- **Role:** President, MicroMeshGutterGuards.com
- **Background:** More than 20 years in the gutter protection industry. Holds nine utility patents for gutter guard filters and components. Works closely with the national dealer network on real-world installations. When she writes about gutter guards, she draws on field experience, product development, and long-term performance data.

**Usage Rule:** Use for high-E-E-A-T content requiring stronger authority signals.

---

## 6. DIY Funnel

- **DIY Funnel URL:** Follow the same dealer waterfall logic as MasterShield: MasterShield dealer → Klean Gutter dealer → DIY funnel.

---

## 7. System Integration & Enforcement

This section defines how the Brand Module connects to and is enforced by other system components. These rules are **mandatory**.

### 7.1 Execution Contract Requirements

When creating an Execution Contract for a Klean Gutter page, the following fields must be explicitly declared:

- **`archetype`**: The selected article archetype from Section 2.2
- **`decision_axis`**: The core user decision the page is built to address, as defined in the **Cluster Architecture Map (Doc 222)**

### 7.2 QA & Enforcement Hooks

The Pre-Publish QA Checklist (Doc 1710) must include checks to verify:

- ✅ **Archetype Rotation:** The selected archetype hasn't been used in the previous article within the same cluster
- ✅ **Argument Structure:** The article contains the full `Problem → Smart Engineering → Reliable Performance → Exceptional Value` argument chain
- ✅ **Tone Compliance:** The voice and tone align with the rules in Section 2.1
- ✅ **Decision Axis Alignment:** The article's content and structure directly support the declared `decision_axis`
- ✅ **Narrative Lens Adherence:** The article consistently frames the narrative through the helpful neighbor lens, focusing on value and performance
- ✅ **Brand Separation:** The article does not mention MasterShield or position Klean Gutter relative to it

### 7.3 Module Dependencies & Hierarchy

- **Required Dependencies:** The following modules are mandatory for any page written for the Klean Gutter brand:
  - **AEGIS 5X Mechanism Authority (Doc 142)**
  - **Trust Layer System (Doc 141)**
  - **Conversion Architecture Module (Doc 140)**

- **Hierarchy Rule:** This Brand Module's voice and tone definitions (Section 2.1) supersede any general guidance in the **Brand Voice Guide (Doc 134)**.

### 7.4 Voice Adaptation for Conversion

While the primary voice is "helpful and practical," the tone must adapt based on the reader's position in the funnel:

| Funnel Stage | Voice Adaptation |
|--------------|-------------------|
| **TOFU / MOFU** (Pillar/Cluster Pages) | Maintain the straightforward, value-driven, 7th-grade reading level |
| **BOFU** (Local Pages & CTA Sections) | Voice becomes more direct, clear, and action-oriented. Shifts from *explaining value* to *presenting the clear solution*. Goal: confident, low-friction path to resolving their long-term problem. |

---

*End of Module*
