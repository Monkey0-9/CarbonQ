# ADR 0005: Explicit Adaptation of PCAF Data Quality Scoring for Personal Telemetry

* **Status:** Accepted
* **Date:** 2026-10-02
* **Deciders:** CarbonLab Core Architecture Team
* **Target Audience:** Methodology, Product Design, and Regulatory Assurance

---

## Context & Problem Statement

The Partnership for Carbon Accounting Financials (PCAF) Global Standard defines a widely respected 5-tier data quality hierarchy (Score 1 = highest quality / verified primary data, Score 5 = lowest quality / broad economic estimates). However, PCAF was primarily authored for **financial institutions and financed/facilitated emissions** (e.g. loans, equity investments, project finance), not for consumer daily activities.

Claiming direct "PCAF Compliance" for personal transport, home electricity, or dietary accounting is methodologically indefensible and will be flagged by senior ESG and sustainability engineering interviewers.

## Decision Drivers

- **Defensible Regulatory Language:** Avoid overclaiming formal compliance with a financial sector standard.
- **Intuitive Quality Tiering:** Retain the valuable 1–5 hierarchical grading pattern to communicate estimation certainty to users and auditors.
- **Transparent Adaptation:** Make the mapping from telemetry sources to data quality scores completely explicit.

## Considered Options

1. **Option A:** Retain "Strict PCAF Compliance" claim in marketing and documentation.
2. **Option B:** Eliminate data-quality scoring entirely and rely only on numeric uncertainty ($\pm \sigma$).
3. **Option C:** Re-anchor as **"Data Quality Hierarchy (Adapted from PCAF Scoring Principles for Personal Telemetry)"** with documented mapping.

## Decision Outcome

Chosen **Option C: Explicit Adapted Data Quality Hierarchy**.

### Data Quality Score Mapping

| Quality Grade | Adapted CarbonLab Meaning | Source Telemetry Example | Relative Uncertainty ($\sigma_A$) |
|---|---|---|---|
| **Tier 1 (Highest)** | Verified Primary Utility / Direct Metering | Smart electricity meter API, automated utility bill webhook | $\pm 2.0\%$ |
| **Tier 2 (High)** | Verified Physical Transaction / Receipt | Commercial fuel invoice, flight e-ticket PNR, transit tap log | $\pm 5.0\%$ |
| **Tier 3 (Standard)** | Continuous Sensor Telemetry | GPS distance log with automatic speed profiling | $\pm 8.0\%$ |
| **Tier 4 (Estimated)** | User-Entered Structured Activity | Manual distance or meal entry with known vehicle/diet type | $\pm 10.0\%$ |
| **Tier 5 (Imputed / Proxy)** | Statistical / ML Imputation | Missing activity reconstructed via carbon-weighted autoencoder | $\ge \pm 20.0\%$ |

### Consequences

#### Positive
- Retains high credibility during technical and ESG interviews by showing nuanced standard domain awareness.
- Provides users and auditors with instant visibility into which proportion of their daily footprint is observed vs imputed.
- Directly feeds into GUM analytical error propagation and conformal stratum assignment.

#### Negative / Trade-Offs
- Requires clarifying the distinction in UI tooltips and documentation.
