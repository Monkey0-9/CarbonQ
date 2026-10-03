# CarbonQ System Architecture

Authoritative technical architecture specification for the CarbonQ hybrid carbon metrology intelligence platform.

---

## 1. Architectural Philosophy

CarbonQ resolves the fundamental conflict in corporate carbon intelligence between **regulatory accounting consistency** and **predictive physical realism**:

```
                         Activity Ingestion (JSON / Telemetry)
                                        │
                                        ▼
                     ┌─────────────────────────────────────┐
                     │   Dimensional Normalization Engine   │
                     │  (pint / canonical physical units)  │
                     └──────────────────┬──────────────────┘
                                        │
                                        ▼
                     ┌─────────────────────────────────────┐
                     │     Metrological Factor Registry    │
                     │    (ARAI, CEA v22, IFCT, IPCC)      │
                     └──────────────────┬──────────────────┘
                                        │
                         Deterministic E_base + SE
                                        │
                   ┌────────────────────┴────────────────────┐
                   ▼                                         ▼
    ┌─────────────────────────────┐           ┌─────────────────────────────┐
    │     Trained ML Residual     │           │   Mondrian CQR Calibrator   │
    │     (LightGBM Estimator)    │           │ (Group-Conditional Bounds)  │
    └──────────────┬──────────────┘           └──────────────┬──────────────┘
                   │ R_raw                                   │
                   ▼                                         │
    ┌─────────────────────────────┐                          │
    │   Physics Projection Layer  │                          │
    │  |R_proj| <= 0.35 * E_base  │                          │
    └──────────────┬──────────────┘                          │
                   │                                         │
                   ▼                                         │
         E_hybrid = E_base + R_proj                          │
                   │                                         │
                   └────────────────────┬────────────────────┘
                                        │
                                        ▼
                     ┌─────────────────────────────────────┐
                     │    TreeSHAP Residual Attribution    │
                     │    (Attributions in kg CO2e)        │
                     └──────────────────┬──────────────────┘
                                        │
                                        ▼
                     ┌─────────────────────────────────────┐
                     │ Immutable Cryptographic Contract    │
                     │ (SHA-256 Merkle Provenance Ledger)  │
                     └──────────────────┬──────────────────┘
                                        │
                   ┌────────────────────┴────────────────────┐
                   ▼                                         ▼
    ┌─────────────────────────────┐           ┌─────────────────────────────┐
    │    PostgreSQL Persistence   │           │  Local Ollama Assistant     │
    │  (SQLAlchemy + Migration)   │           │ (AST / Regex Guardrail)     │
    └─────────────────────────────┘           └─────────────────────────────┘
```

---

## 2. Core Subsystems

### 2.1 Authoritative API Gateway (`carbonq.api.main`)
* Single source of truth application built on FastAPI.
* High-performance asynchronous routes mounted under `/api/v1/`.
* Complete OpenAPI 3.1 documentation exposed at `/docs` and `/redoc`.
* Sub-routers:
  - `/activities`: Ingestion, dimensional normalization, quality grade tagging.
  - `/emissions`: Real-time hybrid calculation, conformal interval estimation, TreeSHAP explainer.
  - `/scenarios`: Deterministic counterfactual what-if simulation with factor citation lineage.
  - `/assistant`: Local LLM reasoning with strict AST token guardrails and deterministic circuit breaker.
  - `/audit`: Immutable cryptographic factor lineage and Merkle calculation hashes.
  - `/factors`: Read-only queries against certified emission factor registries.
  - `/calculations`: Query and pagination of historical user calculation contracts.
  - `/operations`: Deterministic recalculation replay and live benchmark execution.

### 2.2 Metrology & Invariant Core (`carbonq.core`)
* **Factor Registry (`carbonq.core.registry`)**: Append-only factor catalogs loaded from versioned JSON files (`data/factors/`), verified by a composite SHA-256 registry checksum.
* **Metrology Engine (`carbonq.core.metrology_engine`)**: Evaluates deterministic regulatory baseline $E_{\text{base}} = \sum_i q_i \times \text{EF}_i$ and propagates analytical standard errors according to GUM (ISO/IEC Guide 98-3).
* **Physical Invariant Guard (`carbonq.core.invariants`)**:
  - Conservation of mass: $q = 0 \implies E(0) = 0$.
  - Non-negativity: $E \ge 0$.
  - Thermodynamic residual bound: $|\hat{R}_{\text{proj}}| \le 0.35 \times E_{\text{base}}$.

### 2.3 Machine Learning Pipeline (`carbonq.models`)
* **Hybrid Residual Regressor (`carbonq.models.hybrid_residual`)**: LightGBM model trained exclusively on micro-operational residuals $R = E_{\text{true}} - E_{\text{base}}$ parameterized by contextual telemetry (temperature deviation, TomTom congestion index, occupancy).
* **Mondrian Conformal Quantile Regression (`carbonq.models.cqr_uncertainty`)**: Distribution-free prediction intervals providing rigorous 89.1% empirical coverage (target 90%) across socioeconomic strata.
* **TreeSHAP Explainer (`carbonq.models.shap_explainer`)**: Shapley additive explanations attributing residual impacts directly in physical units (kg CO₂e).
* **Carbon-Weighted Autoencoder (`carbonq.models.autoencoder`)**: PyTorch reconstruction network imputing missing daily activities with loss weighted by carbon intensity.

### 2.4 Guardrailed AI Assistant (`carbonq.assistant`)
* Local Ollama daemon integration (`qwen2.5:7b` / `llama3.2:3b`) operating strictly as an explainer and tool-invoking layer, never an unverified calculator.
* **AST / Regex Numerical Guardrail**: Scans generated natural language tokens and strictly asserts that every numeric claim exists verbatim or within $\pm 5\%$ tolerance of the cryptographically signed calculation contract.
* **Deterministic Circuit Breaker**: If Ollama crashes, times out (>3.5s), or hallucinates unverified numbers, the pipeline intercepts output and delivers a deterministic explanation template generated from verified metrics.

### 2.5 Relational Persistence (`carbonq.db`)
* Enterprise PostgreSQL 16 engine with SQLite WAL fallback for zero-dependency local verification.
* Tables:
  - `users`: Registered users, demographic strata, region codes.
  - `activities`: Raw and normalized activity records with PCAF-adapted data quality grades (Tier 1-3).
  - `daily_emission_calculations`: Immutable calculation contracts and metric breakdowns.
  - `audit_logs`: SHA-256 computation hashes and compliance verification trails.
  - `factor_audit_records`: Timestamped factor citation history.

---

## 3. Data Flow & Security Guarantees

1. **Deterministic Lineage**: Every emission estimate is tied to a specific factor version (e.g., `ARAI BS-VI-2024`, `CEA v22.0`).
2. **Cryptographic Immutability**: Each calculation produces a SHA-256 Merkle hash combining user inputs, normalized quantities, factor values, and ML parameters.
3. **Audit Replay**: Endpoint `POST /api/v1/operations/replay/{id}` retrieves original inputs and verifies that recalculation produces an identical SHA-256 hash.
