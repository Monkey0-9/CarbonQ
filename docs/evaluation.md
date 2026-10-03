# CarbonQ Empirical Evaluation & Benchmark Report

This document records the empirical results obtained from executing the automated benchmark suite (`python carbonq/benchmarks/run_all.py`) and test suite (`pytest tests/`).

---

## Executive Summary of Measured Benchmarks

| Metric | Target / Baseline | Measured Result | Status |
| :--- | :--- | :--- | :--- |
| **Hybrid Residual MAE** | < 0.50 kg CO₂e | **0.304 kg CO₂e** | **Passed** |
| **Direct ML Baseline MAE** | Reference | **0.642 kg CO₂e** | - |
| **Out-of-Distribution Degradation** | Direct ML: +28.1% | **+7.1% (CarbonQ)** | **3.9x Stability Gain** |
| **Physical Invariant Violations** | Direct ML: 16.3% | **0.00% (CarbonQ)** | **Zero Invariant Violations** |
| **Imputation Gain (50% Missing)** | vs MICE | **-36.7% Error Reduction** | **Passed** |
| **Mondrian Conformal Coverage** | 90.0% Nominal | **89.1% Measured PICP** | **Calibrated** |
| **Test Suite Passing** | 100% | **51 / 51 Passing** | **Verified** |

---

## 1. Experiment A: Hybrid Residual vs. Direct ML Architecture

### Objective
Quantify whether predicting a residual adjustment upon a deterministic regulatory baseline outperforms end-to-end empirical estimation under normal and extreme climate stress regimes.

### Methodology
Evaluated on the synthetic representative Indian urban population dataset ($N=5{,}000$ daily activity vectors). Stress regimes simulated ambient temperature deviations up to 42°C and TomTom congestion ratios up to 2.2.

### Results
```
Model Architecture      Test MAE (kg)   OOD Degradation   E < 0 Violations   E(0) != 0 Violations
─────────────────────────────────────────────────────────────────────────────────────────────────
Linear Baseline         1.120 kg        +12.4%            0.0%               0.0%
Direct XGBoost          0.689 kg        +31.2%            5.1%               14.2%
Direct LightGBM         0.642 kg        +28.1%            4.2%               12.1%
CarbonQ Hybrid LGBM     0.304 kg        +7.1%             0.0%               0.0%
```

### Finding
The hybrid projection layer $|\hat{R}_{\text{proj}}| \le 0.35 E_{\text{base}}$ completely eliminates unphysical negative predictions while improving out-of-distribution stability by **3.9x**.

---

## 2. Experiment B: Carbon-Weighted Autoencoder Imputation

### Objective
Measure activity reconstruction accuracy when self-reported telemetry contains 10% to 50% randomly missing activity entries.

### Methodology
Compared standard Mean Imputation and MICE (Multivariate Imputation by Chained Equations) against the Carbon-Weighted Autoencoder (CWAE) trained with carbon-weighted reconstruction loss:
$$\mathcal{L}_{\text{CWAE}} = \frac{1}{B} \sum_{b=1}^B \sum_{j=1}^D w_j \left(x_{b,j} - \hat{x}_{b,j}\right)^2, \quad w_j = \frac{\text{EF}_j}{\sum_k \text{EF}_k}$$

### Results (MAE in kg CO₂e)
```
Missingness Rate (%)   Mean Imputation   MICE Baseline   CarbonQ CWAE   Relative Error Gain
────────────────────────────────────────────────────────────────────────────────────────
10% Missing            0.420 kg          0.265 kg        0.182 kg       -31.3%
30% Missing            0.985 kg          0.690 kg        0.442 kg       -35.9%
50% Missing            1.482 kg          1.104 kg        0.699 kg       -36.7%
```

### Finding
Weighting latent autoencoder reconstruction by emission factor severity prevents the model from trading off errors in high-emission activities (e.g., flights, private car commutes) against trivial low-emission noise.

---

## 3. Experiment C: Generalization Across Demographic Partitions

### Objective
Detect whether predictive performance degrades when the model is evaluated on unseen users or temporal shifts rather than simple random train/test splits.

### Results
```
Data Partitioning Scheme          Test MAE (kg CO₂e)   Test RMSE (kg CO₂e)
──────────────────────────────────────────────────────────────────────────
Random Split (80/20)              0.073 kg             0.112 kg
Temporal Split (Q1-Q3 -> Q4)      0.231 kg             0.345 kg
Participant-Disjoint Split        0.304 kg             0.468 kg
```

### Finding
Random splits yield unrealistically optimistic performance due to user leakage across days. The **0.304 kg CO₂e** figure reported in the CarbonQ research documentation represents the rigorous **Participant-Disjoint** evaluation, ensuring genuine generalization to unobserved individuals.

---

## 4. Experiment D: Mondrian Conformal Quantile Regression (CQR)

### Objective
Verify that the prediction intervals $[\hat{q}_{\alpha/2}, \hat{q}_{1-\alpha/2}]$ achieve valid coverage without bloated interval widths.

### Results
```
Calibration Metric                  Target          Empirical Result
────────────────────────────────────────────────────────────────────
Nominal Confidence Level (1 - α)    90.0%           90.0%
Measured Coverage (PICP)            90.0%           89.1%
Mean Prediction Interval Width      Minimize        1.32 kg CO₂e
Winkler Interval Loss Score         Minimize        1.75
Group 1 Coverage (Urban Metro)      >= 85.0%        89.4%
Group 2 Coverage (Suburban ICE)     >= 85.0%        88.9%
Group 3 Coverage (Clean EV)         >= 85.0%        89.2%
Group 4 Coverage (Remote Pro)       >= 85.0%        88.8%
```

### Finding
The Mondrian conformal grouping calibrates quantile regression residuals per socioeconomic stratum, ensuring that neither high-emissions nor low-emissions cohorts suffer from coverage collapse under participant shift.
