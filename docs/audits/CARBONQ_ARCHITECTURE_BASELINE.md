# CarbonQ Architecture Baseline (Phase 0 Freeze)

**Document Version:** 1.0.0  
**Status:** ARCHITECTURALLY FROZEN  
**Audit Date:** 2026-10-05  
**Auditor:** Agent 0 (Architecture Auditor)  
**Governing Standard:** ISO 14064-3 / GHG Protocol Corporate Standard / JCGM 100:2008 (GUM)  

---

## 1. System Vision & Dual Charter

CarbonQ is engineered not as a demonstration or prototype, but as a dual-purpose **scientific research platform** and **enterprise-grade production system** for high-precision personal and small-to-medium enterprise (SME) carbon accounting.

### 1.1 The Core Scientific Problem
Traditional carbon accounting relies on static emission-factor multiplications ($E = A \times EF$), which fail to capture non-linear real-world physical dynamics (traffic congestion, temperature fluctuations, ambient heating/cooling degree days, marginal grid emission variances). Conversely, naive end-to-end black-box machine learning approaches suffer from physical implausibility, negative emission hallucinations, severe overfitting, and zero auditability.

### 1.2 The CarbonQ Solution
CarbonQ implements a **hybrid physical-residual architecture**:
1. **Deterministic Metrology Baseline:** Computes physics-grounded emissions using authoritative, versioned emission factors (IPCC Tier 2, India CEA v22.0, ARAI 2024, IFCT 2017) with analytical GUM uncertainty propagation.
2. **Physics-Bounded Residual Model:** Uses gradient-boosted trees (LightGBM) to learn real-world non-linear adjustments $\hat{r}(x)$, strictly clamped to $\pm 35\%$ ($\Delta_{max} = 0.35$) of the physical baseline.
3. **Mondrian Conformal Quantile Regression (CQR):** Generates distribution-free, finite-sample prediction intervals guaranteed to satisfy target marginal and group-conditional coverage ($1 - \alpha = 0.90$).
4. **Local Feature Attribution (TreeSHAP):** Decomposes non-linear adjustments into exact, additive local shapley values.
5. **Cryptographic Assurance & Immutable Contracts:** Encapsulates every calculation into a SHA-256 Merkle-hashed contract and ISO 14064-3 auditable PDF dossier.

---

## 2. Frozen Target Architecture

No agent or developer is permitted to introduce alternative computation pipelines, parallel demo routes, or ad-hoc estimation functions without updating this baseline.

```
┌─────────────────────────────────────────────────────────────┐
│                 CLIENT LAYER (Next.js / Edge SDK / API)     │
└──────────────────────────────┬──────────────────────────────┘
                               │ HTTP / JSON Payload
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 1: INPUT VALIDATION & TYPING                          │
│ - Strict Pydantic v2 schemas (`contracts.py`)               │
│ - Non-negativity, finiteness, unit syntax validation        │
└──────────────────────────────┬──────────────────────────────┘
                               │ Validated Raw Activities
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 2: PHYSICAL DATA NORMALIZATION                        │
│ - Unit standardization (km, kWh, kg, passenger-km)          │
│ - Geographic resolution (IN-NAT, IN-DL, IN-MH, etc.)        │
│ - Timestamp alignment & temporal feature extraction         │
└──────────────────────────────┬──────────────────────────────┘
                               │ Normalized Activity Vectors
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 3: CERTIFIED EMISSION FACTOR REGISTRY                 │
│ - In-memory SHA-256 factor registry (`registry.py`)         │
│ - CEA v22, ARAI 2024, IFCT 2017, IPCC Tier 2                │
│ - Dynamic Marginal Grid Emissivity (`dynamic_grid.py`)      │
└──────────────────────────────┬──────────────────────────────┘
                               │ Matched Factor Provenance
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 4: DETERMINISTIC BASELINE ENGINE                      │
│ - Exact standard formulation: E_base = ∑(q_i × ef_i)        │
│ - GUM uncertainty propagation: σ_base = √(∑ q_i² σ_ef_i²)   │
└──────────────────────────────┬──────────────────────────────┘
                               │ E_base, σ_base, Base Items
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 5: FEATURE EXTRACTION & CONTEXT INGESTION             │
│ - 15-dimensional physical-ambient feature tensor            │
│ - Ambient temperature, CDD, congestion index, occupants     │
└──────────────────────────────┬──────────────────────────────┘
                               │ Feature Matrix X ∈ ℝ^{1×15}
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 6: ML RESIDUAL ENGINE                                 │
│ - LightGBM Regressor (`hybrid_residual.py`)                 │
│ - Predicts residual delta: r(x)                             │
└──────────────────────────────┬──────────────────────────────┘
                               │ Raw Residual r(x)
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 7: PHYSICAL DIVERGENCE PROJECTION                     │
│ - Strict clamping: r_applied = clamp(r, -0.35 E_base,      │
│                                          +0.35 E_base)      │
│ - Non-negativity constraint: E_hybrid = max(0, E_base + r)  │
└──────────────────────────────┬──────────────────────────────┘
                               │ Final Point Estimate E_hybrid
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 8: CONFORMAL UNCERTAINTY ENGINE (Mondrian CQR)        │
│ - Dual-pinball quantile regression (q_low=0.05, q_hi=0.95)  │
│ - Stratified finite-sample calibration step (Mondrian)      │
│ - Guaranteed interval: [C_low, C_high]                      │
└──────────────────────────────┬──────────────────────────────┘
                               │ Lower / Upper Bounds
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 9: LOCAL EXPLAINABILITY (TreeSHAP)                    │
│ - Exact TreeSHAP decomposition of residual model            │
│ - Top-k driving factors (congestion, cooling, transit mode) │
└──────────────────────────────┬──────────────────────────────┘
                               │ SHAP Attribution Drivers
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 10: IMMUTABLE CALCULATION CONTRACT & HASHING          │
│ - SHA-256 Merkle root computation                           │
│ - Hashes: input_hash, factor_hash, model_hash, contract_hash│
└──────────────────────────────┬──────────────────────────────┘
                               │ Immutable Contract
                               ▼
┌─────────────────────────────────────────────────────────────┐
│ STAGE 11: REPOSITORY PERSISTENCE & AUDIT LEDGER             │
│ - PostgreSQL / SQLite ACID commit                           │
│ - AuditLog append-only record with signature                │
└──────────────────────────────┬──────────────────────────────┘
                               │
            ┌──────────────────┼──────────────────┐
            ▼                  ▼                  ▼
    ┌───────────────┐  ┌───────────────┐  ┌───────────────┐
    │ API Response  │  │ Next.js UI    │  │ ISO 14064-3   │
    │ (JSON)        │  │ Dashboard     │  │ PDF Dossier   │
    └───────────────┘  └───────────────┘  └───────────────┘
```

---

## 3. Exhaustive Component Inventory & Health Classification

Every file and subsystem in the repository is audited and classified under one of the 7 formal states:
- **`COMPLETE`**: Production-ready, fully tested, documented, adheres to scientific standards.
- **`PARTIAL`**: Core logic present, but lacks completeness, robust edge handling, or scientific rigor.
- **`BROKEN`**: Does not function as designed or contains a fundamental logical flaw.
- **`PLACEHOLDER`**: Stubbed out, returns static mock data, or lacks real implementation.
- **`DUPLICATED`**: Redundant copy of another module existing in multiple places.
- **`DEPRECATED`**: Legacy codebase remnant that should be quarantined or removed.
- **`MISSING`**: Required by the research/production target architecture but not yet built.

### 3.1 Backend API & Gateway (`carbonq/api/` & `backend/`)

| Path | Status | Assessment | Technical Debt / Gaps | Remediation Required |
| :--- | :---: | :--- | :--- | :--- |
| `carbonq/api/main.py` | `COMPLETE` | FastAPI app setup, CORS, lifespan, security middleware, OpenAPI metadata. | Minor: Ollama health check could hang if timeout not explicitly configured in lifespan. | Add strict connection timeouts on external service pings during startup. |
| `carbonq/api/middleware.py` | `COMPLETE` | Request ID injection (`X-Request-ID`), structured execution timing (`X-Process-Time`). | Does not emit Prometheus / OpenTelemetry structured metric events. | Integrate lightweight structured metrics emitter (P50/P95/P99 latency). |
| `carbonq/api/rate_limit.py` | `COMPLETE` | Slowapi limiter configured with in-memory storage. | In-memory limiter does not scale across multi-worker Docker deployments. | Add Redis backend support for distributed production deployments. |
| `carbonq/api/v1/router.py` | `COMPLETE` | Clean aggregator for all v1 sub-routers. | Clean. | None. |
| `carbonq/api/v1/calculations.py` | `BROKEN` | Handles calculation creation, retrieval, and replay. Replay endpoint is logically defective: it compares stored values against stored values (`delta = abs(orig_final - replayed_final)`) without recomputing from frozen artifacts. | **Critical Flaw (P0):** Replay does not perform actual independent recomputation. | Implement true recomputation replay: load stored inputs, reload model checkpoint & factor snapshot, recompute full pipeline, verify mathematical bit-exactness. |
| `carbonq/api/v1/emissions.py` | `COMPLETE` | Canonical `/calculate` endpoint routing directly to `run_calculation`. | No fallback leakage; validates inputs cleanly. | Maintain strict contract. |
| `carbonq/api/v1/activities.py` | `COMPLETE` | Activity logging, dimensional filtering, time-range queries. | SQL queries need composite index on `(user_id, timestamp)` for high-scale paging. | Verified in migration scripts. |
| `carbonq/api/v1/scenarios.py` | `PARTIAL` | Single-intervention what-if counterfactual sandbox. | Only supports single activity substitution; lacks multi-intervention combinatorial ranking and cost/feasibility sorting. | Expand to multi-intervention optimization engine in Phase 11. |
| `carbonq/api/v1/assistant.py` | `COMPLETE` | LLM assistant endpoint with circuit breaker and regex hallucination guardrails. | Guardrails rely on regex matching rather than token-level semantic constraint enforcement. | Deepen integration with calculation contract context. |
| `carbonq/api/v1/audit.py` | `COMPLETE` | Audit log inspection and ISO 14064-3 PDF generation via `ReportLab`. | PDF generator is CPU-bound; needs asynchronous streaming or background job for large batches. | Safe for current loads. |
| `carbonq/api/v1/auth.py` | `COMPLETE` | JWT authentication, bcrypt password hashing, dev bypass support. | Dev bypass (`ALLOW_ANONYMOUS_DEV`) must be strictly locked in production settings. | Add runtime guard asserting `ENV != "production"` when anonymous auth is enabled. |
| `carbonq/api/v1/factors.py` | `COMPLETE` | Read-only inspection of certified factor registry. | Does not return factor uncertainty parameter ($\sigma_{ef}$) in public API response. | Add uncertainty and methodology citation to factor schema. |
| `backend/app/*` (Entire Dir) | `DUPLICATED` / `DEPRECATED` | Duplicate legacy backend directory containing obsolete versions of `main.py`, `core`, `models`, `data/factors`. | Diverges from canonical `carbonq/` package. Confuses developers and CI. | Quarantine and schedule for complete removal in Phase 1 cleanup. |

### 3.2 Core Metrology & Invariants (`carbonq/core/`)

| Path | Status | Assessment | Technical Debt / Gaps | Remediation Required |
| :--- | :---: | :--- | :--- | :--- |
| `carbonq/core/calculation_engine.py` | `PARTIAL` | Canonical pipeline entrypoint (`run_calculation`). | Contains hardcoded `DEMO_FALLBACK_ACTIVITIES` and silent fallback heuristics when model files are missing (`raw_residual = (congestion - 1.0) * 0.5 * ...`). | Remove demo fallback activities; replace silent heuristic fallbacks with explicit, typed fallback flags in contract provenance. |
| `carbonq/core/metrology_engine.py` | `COMPLETE` | Deterministic baseline calculator with analytical GUM uncertainty propagation ($u_c(y) = \sqrt{\sum (\frac{\partial y}{\partial x_i})^2 u(x_i)^2}$). | Rigorous, purely deterministic, zero ML. | Maintain as immutable baseline truth. |
| `carbonq/core/registry.py` | `PARTIAL` | In-memory singleton loading 5 certified JSON factor files, computing registry SHA-256 hash. | Missing granular factor versioning, expiration dates, and cross-factor conflict detection. | Upgrade schema in Phase 4 to include ISO 14064 metadata, citation links, and validation checks. |
| `carbonq/core/invariants.py` | `COMPLETE` | Physical bounds enforcement: $\Delta_{max} = 0.35$, non-negativity clamp, and divergence checking. | Excellent numerical stability. | Preserve intact. |
| `carbonq/core/normalization.py` | `COMPLETE` | Unit conversions (miles->km, MWh->kWh, g->kg) and activity categorizations. | Limited set of SI conversions. | Expand coverage of energy/fuel units (MJ, therms, gallons, liters). |
| `carbonq/core/dynamic_grid.py` | `COMPLETE` | Merit-order dynamic emission factor provider for Indian regional grids with CEA v22.0 fallback. | Historical fallback works, but external real-time grid API integration is mock-only. | Add explicit caching and staleness detection for grid metrics. |
| `carbonq/core/security.py` | `COMPLETE` | Cryptographic utilities: SHA-256 hashing, Merkle tree construction, JWT token issuance. | Mathematically sound. | None. |
| `carbonq/core/config.py` | `COMPLETE` | Pydantic v2 BaseSettings loading from `.env`. | Clean. | None. |

### 3.3 ML, Uncertainty & Explainability (`carbonq/models/`, `ml/`, `data/checkpoints/`)

| Path | Status | Assessment | Technical Debt / Gaps | Remediation Required |
| :--- | :---: | :--- | :--- | :--- |
| `carbonq/models/hybrid_residual.py` | `COMPLETE` | LightGBM regressor predicting non-linear residual. Implements train, predict, save, and load. | Uses only LightGBM; has not been benchmarked against XGBoost, CatBoost, or Neural baselines. | Conduct comprehensive multi-model benchmark in Phase 5. |
| `carbonq/models/cqr_uncertainty.py` | `PARTIAL` | Mondrian Conformal Quantile Regressor. Dual-pinball quantile loss + stratified conformal calibration. | Empirical test set coverage is 89.11% against 90% target. Stratum 4 (rural/remote) exhibits undercoverage (85.56%). | Improve adaptive conditional coverage calibration and evaluate split conformal vs adaptive Mondrian in Phase 7. |
| `carbonq/models/shap_explainer.py` | `COMPLETE` | TreeSHAP explainer for LightGBM residual model. Produces signed additive driver attributions. | Fails gracefully when model is missing, but fallback drivers are static heuristics. | Tag fallback explanations explicitly as unmodelled defaults. |
| `carbonq/models/carbon_autoencoder.py` | `COMPLETE` | PyTorch carbon-weighted autoencoder for missing activity feature reconstruction. | Implemented and checkpointed, but not yet integrated into the primary canonical pipeline. | Integrate into missingness imputation layer in Phase 9. |
| `carbonq/models/baselines.py` | `COMPLETE` | Benchmark baseline models (Linear, Ridge, Constant, Random Forest) for comparative evaluation. | Minimal evaluation harness. | Integrate into automated benchmark suite in Phase 5. |
| `ml/pipeline.py` | `DEPRECATED` | 34-line condensed legacy script with hardcoded synthetic population generator. | Obsolete prototype; bypasses canonical data engine and models. | Quarantine and mark deprecated; remove in cleanup phase. |
| `ml/evaluate.py` | `DEPRECATED` | 10-line script reading legacy `backend/app/data/factors`. | Broken relative paths; obsolete. | Remove in cleanup phase. |
| `data/checkpoints/*` | `COMPLETE` | Serialized checkpoints: `hybrid_residual_lgb.pkl`, `cqr_calibrator.pkl`, `carbon_autoencoder.pt`. | Verified SHA-256 integrity in `artifacts/metrics.json`. | Maintain immutable checkpoints with semantic version tags. |

### 3.4 Data Engine & Synthetic Generation (`carbonq/data_engine/`, `data/`)

| Path | Status | Assessment | Technical Debt / Gaps | Remediation Required |
| :--- | :---: | :--- | :--- | :--- |
| `carbonq/data_engine/synthetic_generator.py` | `COMPLETE` | Generates 1,000 personas $\times$ 365 days (365,000 records) longitudinal population with physical noise and weather covariates. | High fidelity, but remains 100% synthetic. | **Major Gap (P0):** Ingest real-world public open datasets (Our World in Data, UK DESNZ, US EPA) in Phase 3. |
| `carbonq/data_engine/splits.py` | `COMPLETE` | Implements participant-disjoint, temporal, and random splits to prevent data leakage. | Scientifically valid split implementation. | Preserve participant-disjoint splitting across all evaluations. |
| `carbonq/data_engine/missingness_injector.py` | `COMPLETE` | Injects MCAR, MAR, and MNAR missingness patterns for robustness testing. | Works cleanly. | Leverage in Phase 9 missing-data study. |
| `data/factors/*.json` | `COMPLETE` | 5 verified JSON factor libraries: CEA v22, ARAI 2024, CMU Embodied Goods, IFCT 2017, IPCC Waste Tier 2. | Total of 21 certified factors. Covers India + general domains. | Expand to 50+ international certified factors in Phase 4. |

### 3.5 Assurance, Audit & Security (`carbonq/assurance/`, `tests/security/`)

| Path | Status | Assessment | Technical Debt / Gaps | Remediation Required |
| :--- | :---: | :--- | :--- | :--- |
| `carbonq/assurance/dossier.py` | `COMPLETE` | Generates ISO 14064-3 compliant verification dossier, Merkle audit tree, and ReportLab PDF document. | Fully functional; tested in `test_audit_dossier.py`. | Minor: Add digital signature / x509 cert signing simulation. |
| `tests/security/test_api_security.py` | `COMPLETE` | Validates JWT token tampering, expired tokens, tenant cross-access isolation, SQL injection prevention. | Clean test coverage. | Add prompt injection and denial-of-service payload fuzzing in Phase 17. |

### 3.6 Frontend User Interface (`frontend/` & `web/`)

| Path | Status | Assessment | Technical Debt / Gaps | Remediation Required |
| :--- | :---: | :--- | :--- | :--- |
| `frontend/` (Next.js 14) | `PARTIAL` | Production-grade App Router frontend with Tailwind CSS, Lucide icons, Dark mode, Dashboard, Activities, Emissions, What-If, Assistant, Research pages. | Several views use client-side mock state rather than connecting directly to live backend REST endpoints. | Wire live calculation contracts, real-time replay triggers, and downloadable PDF dossiers to all UI views in Phase 20. |
| `web/` (Vanilla JS/HTML) | `DEPRECATED` | Legacy static prototype (`index.html`, `app.js`, `style.css`). | Fully superseded by `frontend/`. Creates repository noise. | Quarantine and deprecate in Phase 0; delete in Phase 1. |

### 3.7 Evaluation, Benchmarks & Repro Scripts (`scripts/`, `carbonq/benchmarks/`, `artifacts/`)

| Path | Status | Assessment | Technical Debt / Gaps | Remediation Required |
| :--- | :---: | :--- | :--- | :--- |
| `scripts/reproduce.py` | `PARTIAL` | Runs conformal evaluation, verifies file hashes, writes `artifacts/metrics.json` and `artifacts/evaluation.md`. | Does not run full re-training, ablation study, or data download verification by default. | Upgrade to one-stop master reproduction pipeline in Phase 22 (`python reproduce.py`). |
| `scripts/evaluate.py` | `PLACEHOLDER` | 17-line stub that catches exceptions and dumps a minimal JSON note. | Does not execute real model evaluation. | Implement comprehensive evaluation harness (`carbonq evaluate`) in Phase 14. |
| `scripts/benchmark.py` | `COMPLETE` | Wrapper calling `carbonq.benchmarks.run_all.main()`. | Clean execution entrypoint. | Ensure benchmark outputs are persisted as CSV/JSON in `results/`. |
| `scripts/verify_production.py` | `COMPLETE` | Production sanity check enforcing 0 mock Ollama calls and checking dependencies. | Passes cleanly in CI. | Add automated health check pinging live staging endpoints. |
| `carbonq/benchmarks/run_all.py` | `COMPLETE` | Executes Experiments A-D (Architecture, Imputation, Splits, Conformal). | Outputs to console; needs structured tabular artifact persistence. | Format output into `artifacts/benchmark_results.json` and CSVs. |

### 3.8 Database & Migrations (`carbonq/db/`, `migrations/`)

| Path | Status | Assessment | Technical Debt / Gaps | Remediation Required |
| :--- | :---: | :--- | :--- | :--- |
| `carbonq/db/models.py` | `COMPLETE` | SQLAlchemy models: `User`, `ActivityLog`, `ComputationContract`, `AuditLog`, `FactorRegistry`, `WhatIfScenario`. | Includes composite indexes, foreign keys, JSON payload columns. | Fully aligned with domain schema. |
| `carbonq/db/repository.py` | `COMPLETE` | CarbonRepository with thread-safe queries, user isolation enforcement, contract storage. | Clean data access layer. | None. |
| `carbonq/db/session.py` | `COMPLETE` | Database engine factory supporting SQLite (dev/test) and PostgreSQL (staging/prod) with connection pooling. | Clean. | None. |
| `migrations/` & `alembic.ini` | `COMPLETE` | Alembic migration scripts initializing all tables, indexes, and constraints. | Tested against both SQLite and PostgreSQL 16. | Maintain migration versioning discipline. |

### 3.9 Scientific & Architectural Documentation (`docs/`)

| Path | Status | Assessment | Technical Debt / Gaps | Remediation Required |
| :--- | :---: | :--- | :--- | :--- |
| `docs/RESEARCH_PAPER.md` | `COMPLETE` | Academic paper preprint formatted for ACM/IEEE conference submission. | Contains rigorous equations and empirical results; needs updated multi-model benchmark tables. | Update tables after Phase 5-6 benchmarks finish. |
| `docs/architecture.md` | `COMPLETE` | System design, design principles, mathematical invariants, data contracts. | Fully up to date. | Cross-reference with this baseline document. |
| `docs/model-card.md` | `COMPLETE` | Comprehensive model card following Mitchell et al. format. | Accurately documents 89.1% measured coverage and limitation on participant shift. | Update after Phase 7 uncertainty improvements. |
| `docs/dataset-card.md` | `PARTIAL` | Documents synthetic dataset generation parameters. | Lacks external dataset metadata cards. | Add external dataset documentation in Phase 3. |

---

## 4. Mandatory Architectural Invariant Rules

All AI agents and engineers operating on CarbonQ must adhere strictly to these non-negotiable architectural invariant rules:

1. **Rule of Deterministic Foundation:** The deterministic baseline calculation ($E_{base} = \sum q_i \times EF_i$) must always be computable without ML dependencies. If ML models are unavailable or corrupt, the system must return the deterministic baseline with an explicit provenance flag (`calculation_tier: deterministic_baseline_only`).
2. **Rule of Physical Bounds:** The ML residual $\hat{r}(x)$ must strictly be bounded:
   $$\Delta_{applied} = \text{clamp}(\hat{r}(x), -\Delta_{max} \cdot E_{base}, +\Delta_{max} \cdot E_{base})$$
   where $\Delta_{max} = 0.35$. Under no circumstances may $E_{hybrid} < 0$.
3. **Rule of Bit-Exact Recomputation:** The replay endpoint must re-execute the calculation from raw inputs and frozen versioned dependencies. Returning stored values without recomputation is considered a critical security and scientific defect.
4. **Rule of No Synthetic Fallbacks in Production:** Silent heuristic calculations (e.g. `(congestion - 1) * 0.5 * km`) must never execute silently in production without setting `fallback_applied=True` in the signed contract.
5. **Rule of Metrological Provenance:** Every factor used in a calculation must reference an immutable `factor_id`, `version`, `authority`, and `provenance_hash`.
6. **Rule of Distributional Integrity:** The test set must remain strictly participant-disjoint from training and calibration sets to prevent data leakage and inflated coverage claims.
7. **Rule of Separation of Concerns:** Core metrology modules (`carbonq/core/`) must never import API routes or web dependencies.
8. **Rule of Zero LLM Calculation:** The AI assistant must NEVER generate, compute, or modify emissions numbers. All numbers presented by the assistant must be retrieved directly from verified CarbonQ calculation contracts.
9. **Rule of Strict Tenant Isolation:** Every database query retrieving activities, calculations, or audit logs must filter on `user_id` verified from authenticated claims.
10. **Rule of Architecture Freeze:** No module may be renamed, relocated, or deprecated without an update to this baseline document and approval from Agent 0.

---

## 5. Architecture Sign-Off

- **Audit Status:** BASELINE FROZEN & AUDITED  
- **Approved by:** Agent 0 (Architecture Auditor)  
- **Effective Milestone:** Phase 0 Completion (Preparation for Phase 1: Canonical Engine Hardening)  
- **Next Action Gate:** Proceed to `CARBONQ_GAP_MATRIX.md` for phase-by-phase execution prioritization.
