# ADR 0001: Deterministic Metrology Core with Bounded Machine Learning Residuals

* **Status:** Accepted
* **Date:** 2026-10-02
* **Deciders:** CarbonLab Core Architecture Team
* **Target Audience:** Enterprise ESG Auditing & Applied ML Engineering

---

## Context & Problem Statement

Carbon accounting for Scope 3 emissions has historically suffered from a false dichotomy:
1. **Static Deterministic Multipliers (Spreadsheets):** Multiplying activity quantities by static emission factors ($E = A \times \text{EF}$) satisfies regulatory consistency (GHG Protocol, ISO 14064-1), but fails to capture real-world non-linear operational dynamics (e.g., severe traffic congestion idling, extreme ambient temperature HVAC loads, multi-occupancy scaling).
2. **Pure Empirical Machine Learning (End-to-End Regressors):** Training deep neural networks or gradient boosted decision trees directly on activity features ($E = f_{\theta}(X)$) leads to severe physical violations: predicting negative emissions ($E < 0$), non-zero emissions for zero activity ($E(0) \ne 0$), and extreme out-of-distribution (OOD) degradation under climate shocks.

## Decision Drivers

- **Regulatory Defensibility:** Primary accounting must be traceable to official statutory filings (e.g., CEA CO₂ baseline, ARAI BS-VI data).
- **Physical Invariants:** Gross activity emissions must never be negative ($E \ge 0$), and exactly zero activity must yield exactly zero emissions ($E(0) = 0$).
- **Predictive Superiority:** Operational micro-dynamics (traffic, temperature, vehicle efficiency) should be captured where empirical data exists.

## Considered Options

1. **Option A:** Pure deterministic lookup spreadsheets.
2. **Option B:** Direct end-to-end Machine Learning regressor (LightGBM/XGBoost).
3. **Option C:** Physics-informed hybrid architecture ($E = \max(0, E_{\text{base}} + \hat{R}_{\text{proj}})$).

## Decision Outcome

Chosen **Option C: Physics-Informed Hybrid Architecture**.

### Mathematical Formulation
$$\hat{E} = \begin{cases} 0 & \text{if } q = 0 \\ \operatorname{clip}\left(E_{\text{base}} + \hat{R},\, L(x),\, U(x)\right) & \text{otherwise} \end{cases}$$

Where:
- $E_{\text{base}} = \sum_i q_i \times \text{EF}_i$ is computed deterministically from versioned factor registries with GUM error propagation.
- $\hat{R}$ is estimated by a LightGBM regressor trained strictly on the residual $R = E_{\text{true}} - E_{\text{base}}$.
- The projection layer enforces $|\hat{R}_{\text{proj}}| \le 0.35 \times E_{\text{base}}$, preventing machine learning adjustments from inverting or overpowering verified regulatory baselines.

### Consequences

#### Positive
- Retains 100% auditable regulatory compliance at the baseline layer.
- Guarantees physical plausibility invariants by mathematical construction.
- Demonstrates superior out-of-distribution stability (+7.1% error degradation vs +28.1% for direct ML under climate stress).

#### Negative / Trade-Offs
- Requires dual pipeline infrastructure: maintaining both a deterministic factor catalog and an ML feature store.
- Limits the machine learning model from capturing extreme anomalies that genuinely exceed $\pm 35\%$ without an explicit human review override.
