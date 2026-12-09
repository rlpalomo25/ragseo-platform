# Doc 210:

**Version:** 4.0 **Date:** 2026-03-29

## 1.0 Purpose: The System's Financial Command Layer

This document defines the **Revenue Intelligence & Prioritization Engine**, the system's ultimate authority on resource allocation. Its sole purpose is to ensure that the organization's most valuable asset—time—is spent only on work that has the highest potential to generate revenue.

It serves as the mandatory first filter for all optimization and new content initiatives. It answers one question: **"Is this worth doing?"**

## 2.0 The Opportunity Score: From Concept to Calculation

The **Opportunity Score** is the single, system-wide metric used to rank the financial potential of any content asset or optimization task. It is no longer an abstract concept; it is a repeatable, weighted formula.

### 2.1 The Formula

The Opportunity Score is calculated as follows:

`Opportunity Score = (Revenue Potential * Weight_R) + (Traffic * Weight_T) + (Conversion Gap * Weight_C) + (Distribution Gap * Weight_D)`

### 2.2 Component Definitions & Scoring

Each component is scored on a simple 1-5 scale, where 5 is the highest potential.

| Component | Description | Scoring Scale (1-5) |
| :---- | :---- | :---- |
| **Revenue Potential** | The asset's direct or indirect potential to contribute to a high-value conversion (e.g., a lead form submission for a core product). | **1:** Low (e.g., informational, top-of-funnel) <br> **3:** Medium (e.g., consideration-stage, product comparison) <br> **5:** High (e.g., bottom-of-funnel, "buy now" intent) |
| **Traffic** | The asset's current or projected monthly organic traffic volume. | **1:** Very Low (\<100 visits/mo) <br> **2:** Low (100-500) <br> **3:** Medium (501-2,500) <br> **4:** High (2,501-10,000) <br> **5:** Very High (\>10,000) |
| **Conversion Gap** | The difference between the asset's current conversion rate and the established benchmark for its content type (defined in Doc 201). A larger gap means more room for improvement. | **1:** No Gap (at or above benchmark) <br> **3:** Moderate Gap (1-2% below benchmark) <br> **5:** Severe Gap (\>2% below benchmark) |
| **Distribution Gap** | The difference between the asset's current distribution performance (Reach, Seeding Rate) and the benchmarks defined in Doc 201\. | **1:** No Gap (at or above benchmark) <br> **3:** Moderate Gap (performing below benchmark on 1 metric) <br> **5:** Severe Gap (performing below benchmark on 2+ metrics) |

### 2.3 The Weights: Enforcing Strategic Focus

The weights ensure that the score reflects the system's strategic priorities. These are the default weights, which can be adjusted by the System Steward based on quarterly business objectives.

* **Weight\_R (Revenue Potential):** `0.4` (40%)  
* **Weight\_T (Traffic):** `0.2` (20%)  
* **Weight\_C (Conversion Gap):** `0.2` (20%)  
* **Weight\_D (Distribution Gap):** `0.2` (20%)

**Rationale:** This weighting scheme heavily favors assets that are closely tied to revenue and have a significant, fixable conversion problem, even if they don't have the highest traffic. It prioritizes fixing leaky buckets over simply pouring more water into the funnel.

### 2.4 Weight Adjustment Protocol

To prevent the scoring model from becoming static and misaligned with evolving business strategy, the weights are subject to a formal review and adjustment process.

* **Frequency:** The weights must be reviewed on a **quarterly basis**.  
* **Ownership:** The **System Steward** is responsible for conducting the review.  
* **Criteria for Change:** Weights may only be adjusted to reflect a significant, documented shift in quarterly business objectives. Examples include:  
  * Shifting focus from lead generation to top-of-funnel audience growth (may increase `Weight_T`).  
  * Launching a major new product line (may increase `Weight_R` for related content).  
  * A strategic decision to focus on link building and authority (may increase `Weight_D`).  
* **Approval Process:** Any proposed change to the weights must be documented with a clear rationale and approved in writing by the **Head of Marketing** (or equivalent strategic lead). The new weights are then locked in for the following quarter.

This protocol ensures that the Opportunity Score remains a true reflection of the organization's most important strategic goals.

## 3.0 The Prioritization Thresholds

The calculated Opportunity Score determines the action to be taken, as managed by the **System Governor (Doc 230\)**.

| Opportunity Score Range | Action | Description |
| :---- | :---- | :---- |
| **4.0 \- 5.0** | **Act Immediately** | The issue is routed for immediate optimization via Doc 204\. This represents a critical, high-value opportunity. |
| **2.5 \- 3.9** | **Monitor & Queue** | The issue is placed in a monitoring queue. It will be re-evaluated in the next cycle or if its metrics decline further. |
| **\< 2.5** | **Do Nothing** | The issue is logged and ignored. The potential return does not justify the resource cost. This is a critical rule for maintaining focus. |

This engine ensures that every action taken by the content system is a calculated investment, not a random act of optimization. It provides the ![][image1]mathematical foundation for a truly revenue-accountable workflow.

[image omitted: embedded chart from the Drive original]