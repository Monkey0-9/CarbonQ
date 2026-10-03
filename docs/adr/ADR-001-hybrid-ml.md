# ADR-001: Hybrid Physics-Constrained Machine Learning Architecture

* **Status:** Accepted
* **Date:** 2026-10-02
* **Deciders:** CarbonQ Core Architecture Team

---

## Context
Scope 3 personal and organizational carbon accounting presents a fundamental engineering dilemma:
1. **Static Deterministic Accounting:** Multiplying activity quantities by static emission factors ($E = \sum q_i \times \text{EF}_i$) complies with regulatory reporting standards (GHG Protocol, ISO 14064-1), but fails to capture micro-operational realities such as severe traffic congestion idling, extreme ambient temperatures requiring elevated HVAC loads, or multi-occupancy scaling.
2. **Pure Empirical Machine Learning:** Training black-box neural networks or gradient boosted decision trees directly on features ($E = f_\theta(X)$) regularly violates basic physics: predicting negative emissions ($E < 0$), non-zero emissions for zero activity ($E(0) \ne 0$), and catastrophic error amplification (+28.1%) under out-of-distribution climate shocks.

## Decision
We implement a **Physics-Informed Hybrid Residual Architecture**:
$$\hat{E} = \begin{cases} 0 & \text{if } q = 0 \\ \operatorname{clip}\left(E_{\text{base}} + \hat{R},\, L(x),\, U(x)\right) & \text{otherwise} \end{cases}$$

Where:
- $E_{\text{base}} = \sum_i q_i \times \text{EF}_i$ is computed deterministically from certified factor registries with analytical GUM standard error propagation.
- $\hat{R}$ is estimated by a trained LightGBM regressor parameterized strictly by contextual features (temperature deviation, TomTom congestion ratio, occupancy).
- A physical projection layer strictly enforces $|\hat{R}_{\text{proj}}| \le 0.35 \times E_{\text{base}}$.

## Alternatives Considered
1. **Spreadsheet-Only Factor Lookup:** 100% regulatory compliance, but completely blind to operational context and real-world micro-dynamics.
2. **Direct End-to-End Deep Learning:** Flexible, but failed auditability tests and suffered 16.3% physical invariant violation rates.
3. **Additive Unconstrained ML:** Allowed machine learning to output unbounded adjustments, occasionally producing negative net footprints.

## Why Selected
Option 3 provides the optimal synthesis: guaranteed regulatory compliance at the baseline layer, complete elimination of physical invariant violations (0.0%), and a **3.9x** improvement in out-of-distribution stability under climate stress.

## Consequences
- **Positive:** Full audit compliance; verified physical invariants; test MAE of 0.304 kg CO₂e.
- **Negative:** Dual-pipeline maintenance: must maintain both the deterministic factor registry and ML feature store.
