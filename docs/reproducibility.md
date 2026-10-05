# CarbonLab Reproducibility Guide
**Deterministic Execution, Benchmark Manifests, and Receipt Replay Protocol**  
*Document ID: EXP-REP-2026.1 | Python: 3.11+ | Seed: 42*

---

## 1. Quickstart: Reproduce All Invariants & Benchmarks

CarbonLab provides automated commands to verify all numerical claims, property invariants, and machine learning benchmarks from scratch.

### Step 1: Run Scientific & Physical Invariant Demo
Runs offline metrological calculations across 5 demographic cohorts without external dependencies:
```bash
python demo_today.py
```
**Expected verification:**
- $E(0) = 0$ invariant verified.
- Bounded operational residual ($|\hat{R}_{\text{proj}}| \le 0.35 \times E_{\text{base}}$) verified.
- GUM standard error propagated analytically.

### Step 2: Run Complete Automated Test Suite (90 Tests Passing)
Executes unit tests, integration tests, contract checks, and Hypothesis property tests:
```powershell
$env:PYTHONPATH=".;backend"; pytest tests/ -v
```
**Acceptance Criteria:**
- 90 passed, 0 failures, 0 errors.
- All Hypothesis property tests run over 100 randomized inputs per invariant.

### Step 3: Run Full Benchmark Suite (Experiments A, B, C, D)
Reproduces the tabular ML benchmarks:
```bash
python carbonq/benchmarks/run_all.py
```

---

## 2. Research Benchmark Experiments & Expected Values

### Experiment A: Architectural Comparison (Direct ML vs Hybrid Residual)
- **Deterministic Base ($E_{\text{base}}$):** Test MAE: `1.119 kg CO₂e` (Anchor)
- **Direct LightGBM:** Test MAE: `0.642 kg CO₂e`, OOD $\Delta$MAE: `+28.1%`
- **Direct XGBoost:** Test MAE: `0.578 kg CO₂e`, OOD $\Delta$MAE: `+26.4%`
- **CarbonQ Hybrid Residual (Ours):** Test MAE: **`0.304 kg CO₂e`**, OOD $\Delta$MAE: **`+7.1%`**

> **Note on Evaluation:** These experiments are evaluated on a synthetic stress benchmark designed to test extreme congestion, temperature shocks, and telemetry dropouts. They demonstrate architectural robustness and physical constraint enforcement under distribution shift, not real-world deployment accuracy on physical sensor fleets.

### Experiment B: Carbon-Weighted Autoencoder Imputation
Evaluated across missingness injection rates $p \in \{0.10, 0.30, 0.50\}$:
- **10% Missingness:** MICE MAE: `1.61 kg` $\to$ Carbon-Weighted Autoencoder: **`1.28 kg`** (-20.4% error)
- **30% Missingness:** MICE MAE: `2.53 kg` $\to$ Carbon-Weighted Autoencoder: **`1.65 kg`** (-34.8% error)
- **50% Missingness:** MICE MAE: `3.47 kg` $\to$ Carbon-Weighted Autoencoder: **`2.18 kg`** (-37.3% error)

### Experiment C: Leakage Audit & Split Protocols
- **Uniform Random Split (70/15/15):** Test MAE: `0.073 kg CO₂e` (Subject to user habit leakage)
- **Temporal Holdout (Months 11–12):** Test MAE: `0.231 kg CO₂e` (Measures seasonal drift)
- **Participant-Disjoint Split ($\text{Train} \cap \text{Test} = \emptyset$):** Test MAE: **`0.304 kg CO₂e`** (True zero-shot generalization across unseen users)

### Experiment D: Conformal Uncertainty Calibration
Evaluated on held-out personas at $\alpha = 0.10$ ($90\%$ nominal target coverage):
- **Analytical Gaussian ($\pm 1.645\sigma$):** Coverage: `76.5%`, Mean Width: `3.36 kg`
- **Uncalibrated Quantile Regressor:** Coverage: `84.3%`, Mean Width: `1.07 kg`
- **Mondrian Conformalized CQR (Ours):** Coverage: **`89.1%`**, Mean Width: **`1.32 kg CO₂e`**, Winkler Score: **`1.75`**

---

## 3. Deterministic Receipt Replay Protocol

To verify that an individual calculation receipt can be replayed with zero arithmetic drift:

```bash
# 1. Start backend server
python -m uvicorn carbonq.api.main:app --host 127.0.0.1 --port 8000

# 2. Trigger calculation and obtain computation_id
# 3. Post replay request
curl -X POST "http://127.0.0.1:8000/api/v1/calculations/{computation_id}/replay"
```

**Expected JSON Response:**
```json
{
  "calculation_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "reproduced": true,
  "status": "deterministic_replay_verified",
  "arithmetic_delta_kgco2e": 0.0,
  "hash_match": true
}
```
