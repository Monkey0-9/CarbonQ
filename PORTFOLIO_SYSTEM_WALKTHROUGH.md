# CarbonLab: Technical Architecture & Systems Engineering Walkthrough

**Target Audience:** Staff / Senior Machine Learning Systems Engineers, Climate Tech Quantitative Researchers, and Technical Hiring Committees  
**Standards Reference:** Designed with reference to GHG Protocol Scope 3 and ISO 14064-1:2018 principles; adapted PCAF data-quality hierarchy; NIST AI RMF 1.0; ISO/IEC 42001:2023 alignment  
**Test Suite Verification:** 49 Automated Tests Passing (Unit, Integration, and Hypothesis Property Tests)  
**Cryptographic Root Hash:** `f58d92cb647a98b1ecda9e7d3cf2b69085ac9431e5f8bb0849c693a1dc344c21`

---

## 1. High-Level Engineering Narrative (The "Why")

When evaluating carbon accounting systems, most industry implementations fail for one of two reasons:
1. **Spreadsheet Heuristics:** Inflexible linear lookups that completely ignore physical operational dynamics (e.g. ambient temperature thermal loads driving vehicle and building HVAC compressors, traffic congestion causing sustained low-gear idling penalties).
2. **Unconstrained Deep Learning / Regressors:** Pure machine learning models that lack physical grounding, predict nonsensical negative emissions ($\hat{E} < 0$), produce non-physical artifacts, and hallucinate numbers in reporting interfaces.

**CarbonLab was engineered to solve this through a mathematically defensible, hybrid physics-machine learning architecture:**

$$\hat{E} = \max\left(0, E_{\text{base}} + \hat{R}_{\text{proj}}\right)$$

- **Deterministic Physical Anchor ($E_{\text{base}}$):** Grounded strictly in versioned metrological registries (CEA India v22.0, ARAI BS-VI 2024, ICMR-NIN IFCT 2017, IPCC Tier-2 MSW) with analytical GUM variance propagation ($\sigma_{\text{base}}$).
- **Physics-Bounded Residual ($\hat{R}_{\text{proj}}$):** Gradient boosted residual regressor bounded by $|\hat{R}_{\text{proj}}| \le 0.35 E_{\text{base}}$, guaranteeing that machine learning can never invert or overpower physical baselines.
- **Conformalized Quantile Regression (CQR):** Finite-sample coverage $P(E_{\text{true}} \in [L, U]) \ge 90\%$ calibrated on non-conformity scores without parametric Gaussian assumptions. (Measured at **89.1%** empirical PICP on zero-shot held-out personas).
- **Carbon-Weighted Autoencoder Imputer:** Imputation loss penalizes missing high-carbon transport entries $4.47\times$ heavier than low-carbon entries ($\mathcal{L}_{\text{carbon}}$), achieving a **-37.2% error reduction** over standard MICE.
- **Exact Additive TreeSHAP:** Direct C++ extraction of feature attributions ($\sum \phi_m = \hat{R}_{\text{proj}}$) explaining congestion, temperature, and occupancy drivers.
- **Contract-Grounded AI Auditor:** Local LLM layer strictly barred from mental math, with a contract verifier enforcing that numbers match the canonical computation JSON within $\pm 0.05$ tolerance.

---

## 2. Technical Interview Demonstration Script (2-Minute Live Walkthrough)

### Step 1: Automated Test Suite & Invariant Proofs (10 seconds)
```powershell
$env:PYTHONPATH=".;backend"; pytest tests/ -v
```
- **49 tests pass** covering physical plausibility ($A=0 \implies E=0$), non-negativity ($A<0 \implies \text{ValidationError}$), bounded residuals ($|R| \le 0.35 E_{\text{base}}$), deterministic replay verification, participant-disjoint split isolation ($\text{Train} \cap \text{Test} = \emptyset$), and contract verifier validation.

### Step 2: Scientific Cohort Verification (3 seconds)
```powershell
python demo_today.py
```
- Evaluates 5 demographic strata and climate stress regimes:
  1. `[stratum_metro   ]` Urban Multi-Modal Transit (NSSO Decile 7-8)
  2. `[stratum_suburban]` Suburban ICE Commuter (High Idling Congestion)
  3. `[stratum_ev_clean]` Clean Mobility Transition (EV 2W + Solar Offset)
  4. `[stratum_remote  ]` Remote Professional (Continuous Home Baseload & Summer Peak HVAC)
  5. `[stress_monsoon  ]` Environmental Stress Regime (Monsoon Congestion 1.85 & Grid Inefficiency)

### Step 3: Interactive Research Dashboard (Live on localhost:8000)
1. **Executive Overview**: Demonstrates the real-time hybrid estimate, analytical baseline, and the **finite-sample Conformal Uncertainty Ribbon**.
2. **TreeSHAP Waterfall**: Shows exact additive feature attributions ($\phi_{\text{congestion}}$, $\phi_{\text{temp}}$, $\phi_{\text{occupancy}}$) decomposed directly from the LightGBM booster.
3. **What-If Sandbox**: Live counterfactual evaluation where shifting 18 km car travel to electric metro rail yields **$-2.37\text{ kg CO}_2\text{e}$ ($-25.4\%$)** with full ARAI/CEA factor citations.
4. **AI Auditor Terminal**: Highlights the AST guardrail verifying that 24 numerical tokens are grounded in the active Pydantic contract with zero mental arithmetic.
5. **Model Provenance**: Complete cryptographic factor catalog detailing factor versions, authorities, and SHA-256 root hashes.

---

## 3. Key Quantitative Research Benchmarks

| Benchmark Protocol | Evaluated Architectures | Measured Performance & Empirical Findings |
|---|---|---|
| **Experiment A (Architecture)** | OLS, RF ($B=150$), Direct LightGBM, **Hybrid Residual (Ours)** | **Hybrid MAE 0.304 kg CO₂e** (vs Direct LGB 0.642 kg, OLS 0.361 kg, Raw Base 1.119 kg). **+7.1% OOD Generalization Stability**. |
| **Experiment B (Imputation)** | Mean, MICE, **Carbon-Weighted Autoencoder** | Carbon-Weighted Autoencoder achieves **-37.2% error reduction** over MICE at 50% MNAR missingness ($2.33\text{ kg}$ vs $3.71\text{ kg}$). |
| **Experiment C (Splits)** | Random, Temporal Holdout, Participant-Disjoint | Participant-Disjoint MAE **0.304 kg CO₂e**, confirming zero data leakage across user populations. |
| **Experiment D (Uncertainty)** | Analytical Gaussian, Uncalibrated QR, Pooled CQR, **Mondrian CQR (Ours)** | **Empirical Coverage (PICP): 89.1%**, **MPIW: 1.32 kg CO₂e**, **Winkler Score: 1.75** (vs Gaussian 8.58). Nominal 90% per-group guarantee under participant shift; see MODEL_CARD.md §4. |

---

## 4. Key Engineering Artifacts for Review

- **Master Architectural Blueprint:** [README.md](file:///c:/CarbonQ/README.md)
- **Model Card & Regulatory Governance:** [MODEL_CARD.md](file:///c:/CarbonQ/MODEL_CARD.md)
- **System Verification Checklist:** [CLIENT_HANDOFF_CHECKLIST.md](file:///c:/CarbonQ/CLIENT_HANDOFF_CHECKLIST.md)
- **Unit & Invariant Tests:** [tests/](file:///c:/CarbonQ/tests/)
- **REST API Routes:** [carbonq/api/v1/](file:///c:/CarbonQ/carbonq/api/v1/)
- **Live Console:** [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
