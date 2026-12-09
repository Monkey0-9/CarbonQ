# CarbonQ Module Ownership & Agent Governance

**Document Version:** 1.0.0  
**Status:** ACTIVE GOVERNANCE DIRECTIVE  
**Last Updated:** 2026-10-05  
**Auditor:** Agent 0 (Architecture Auditor)  

---

## 1. Single Source of Truth & Boundary Demarcation

To prevent code divergence, architectural drift, and accidental regressions, strict ownership boundaries and single sources of truth are established across the CarbonQ repository.

### 1.1 Canonical vs Deprecated Modules

| Canonical Module (Single Source of Truth) | Deprecated / Duplicated Target | Policy & Action |
| :--- | :--- | :--- |
| `carbonq/api/` | `backend/app/api/` | **QUARANTINE & REMOVE:** All REST routes must live exclusively in `carbonq/api/`. `backend/` is scheduled for deletion in Phase 1. |
| `carbonq/core/` | `backend/app/core/` | **QUARANTINE & REMOVE:** All metrology, normalization, factor registries, and invariants live exclusively in `carbonq/core/`. |
| `carbonq/models/` | `backend/app/models/`, `ml/` | **QUARANTINE & REMOVE:** Machine learning, CQR, and SHAP logic live exclusively in `carbonq/models/`. `ml/pipeline.py` and `ml/evaluate.py` are deprecated. |
| `data/factors/` | `backend/app/data/factors/` | **DELETE DUPLICATE:** Certified factors live exclusively in `data/factors/`. |
| `frontend/` (Next.js 14 App Router) | `web/` (Legacy Vanilla HTML/JS) | **DEPRECATE:** Production user interface is Next.js 14 in `frontend/`. `web/` is retained solely as an offline static reference or deleted. |
| `carbonq/core/calculation_engine.py` | `demo_today.py`, `launch_verify.py` | **SINGLE PIPELINE:** `run_calculation()` is the only calculation engine. Standalone scripts must call `run_calculation()` and never implement bespoke math. |

---

## 2. Directory & Subsystem Ownership Matrix

Every subsystem is assigned a designated lead agent role and a strict file modification policy:
- **`LOCKED`**: Core invariants and baseline metrology. Requires explicit approval from Agent 0 to modify.
- **`PROTECTED`**: High-impact production modules. Modifiable only by designated lead agent with mandatory test suites.
- **`OPEN`**: Experimental, benchmark, or documentation directories.

| Subsystem | Directory / Path | Lead Agent Role | Policy | Single Source of Truth Description |
| :--- | :--- | :--- | :---: | :--- |
| **API Gateway** | `carbonq/api/` | Agent 1 (Calculation Core) / Agent 10 (Security) | `PROTECTED` | FastAPI application, middleware, route handlers, rate limiting. |
| **Core Invariants** | `carbonq/core/invariants.py` | Agent 0 (Architecture Auditor) | `LOCKED` | Physical bounds ($\Delta_{max}=0.35$), non-negativity assertions. |
| **Metrology Engine** | `carbonq/core/metrology_engine.py` | Agent 4 (Carbon Metrologist) | `LOCKED` | Purely deterministic baseline calculations and analytical GUM propagation. |
| **Factor Registry** | `carbonq/core/registry.py`, `data/factors/` | Agent 4 (Carbon Metrologist) | `PROTECTED` | Certified emission factor catalog and SHA-256 integrity hashes. |
| **Calculation Engine**| `carbonq/core/calculation_engine.py`| Agent 1 (Calculation Core) | `PROTECTED` | The 13-stage canonical calculation pipeline (`run_calculation`). |
| **ML Models** | `carbonq/models/hybrid_residual.py` | Agent 5 (ML Research Scientist) | `PROTECTED` | Residual model architecture, training, and serialization. |
| **Uncertainty & CQR**| `carbonq/models/cqr_uncertainty.py` | Agent 7 (Uncertainty Researcher) | `PROTECTED` | Mondrian CQR calibrator and quantile regressors. |
| **Explainability** | `carbonq/models/shap_explainer.py` | Agent 5 (ML Research Scientist) | `PROTECTED` | TreeSHAP feature attribution driver. |
| **Data Engine** | `carbonq/data_engine/`, `data/` | Agent 3 (Data Researcher) | `PROTECTED` | Ingestion, splitting, and missingness injection. |
| **Database & Schema** | `carbonq/db/`, `migrations/` | Agent 1 (Calculation Core) | `PROTECTED` | SQLAlchemy models, repositories, and Alembic migrations. |
| **Assurance & Dossier**| `carbonq/assurance/` | Agent 2 (Reproducibility) | `PROTECTED` | ISO 14064-3 Merkle audit logs and PDF generator. |
| **AI Assistant** | `carbonq/assistant/` | Agent 10 (Security/Assistant) | `PROTECTED` | Ollama client, circuit breaker, and regex guardrails. |
| **Frontend UI** | `frontend/` | Frontend Lead / Agent 0 | `PROTECTED` | Next.js 14 React 18 dashboard, components, and pages. |
| **Evaluation Harness**| `scripts/`, `carbonq/benchmarks/` | Agent 0 / Agent 5 / Agent 9 | `OPEN` | Reproducibility, evaluation, and benchmark scripts. |
| **Documentation** | `docs/`, `research/` | Agent 11 (Scientific Reviewer) | `OPEN` | Model cards, dataset cards, methodology, and papers. |

---

## 3. Standardized Agent Execution Contracts

Every agent assigned to a phase must execute under a rigorous, isolated specification. Agents are strictly prohibited from modifying out-of-scope files.

### 3.1 Agent 1 — Calculation Core Engineer (Phase 1)
- **Role:** Principal Core Metrology Engineer
- **Objective:** Establish the canonical calculation pipeline as the single source of truth; eliminate legacy paths, demo fallbacks, and silent heuristic calculations.
- **Files Allowed to Modify:**
  - `carbonq/core/calculation_engine.py`
  - `carbonq/core/normalization.py`
  - `carbonq/schemas/contracts.py`
  - `carbonq/api/v1/emissions.py`
  - `tests/test_invariants.py`
  - `tests/test_golden_fixture.py`
- **Files Strictly Forbidden to Modify:**
  - `carbonq/core/invariants.py` (LOCKED)
  - `carbonq/core/metrology_engine.py` (LOCKED)
  - `carbonq/models/cqr_uncertainty.py`
- **Acceptance Criteria:**
  1. `DEMO_FALLBACK_ACTIVITIES` completely removed from `calculation_engine.py`.
  2. Silent fallback residuals replaced with explicit `fallback_applied=True` contract flags.
  3. Deletion or complete deprecation isolation of `backend/app/`.
  4. 100% deterministic reproducibility for identical inputs.
  5. All 90 existing tests pass without regression.

### 3.2 Agent 2 — Reproducibility & Replay Engineer (Phase 2 & Phase 22)
- **Role:** Chief Verification & Reproducibility Scientist
- **Objective:** Fix the calculation replay endpoint to perform true end-to-end recomputation from stored raw inputs, model weights, and factor snapshots.
- **Files Allowed to Modify:**
  - `carbonq/api/v1/calculations.py`
  - `carbonq/assurance/dossier.py`
  - `scripts/reproduce.py`
  - `tests/test_audit_dossier.py`
  - `tests/test_api_endpoints.py`
- **Files Strictly Forbidden to Modify:**
  - `carbonq/core/metrology_engine.py`
  - `carbonq/models/*`
- **Acceptance Criteria:**
  1. `POST /api/v1/calculations/{id}/replay` actually calls `run_calculation()` with the stored input activities.
  2. Replay asserts arithmetic convergence: $|E_{original} - E_{recomputed}| < 10^{-6}$.
  3. Replay asserts cryptographic equality of SHA-256 computation hash.
  4. Replay fails with `divergence_detected` if an activity quantity is altered.
  5. `python scripts/reproduce.py` executes end-to-end and outputs `CARBONQ REPRODUCTION: PASS`.

### 3.3 Agent 3 — Data Foundation Researcher (Phase 3 & Phase 9)
- **Role:** Principal Data Metrologist
- **Objective:** Expand data foundation beyond synthetic personas by ingesting public, real-world carbon datasets with formal provenance manifests.
- **Files Allowed to Modify:**
  - `carbonq/data_engine/*`
  - `data/manifests/*`
  - `data/raw/*`, `data/processed/*`, `data/validation/*`
  - `docs/dataset-card.md`
- **Files Strictly Forbidden to Modify:**
  - `carbonq/core/*`
  - `carbonq/api/*`
- **Acceptance Criteria:**
  1. Establish `data/` directory hierarchy (`raw/`, `external/`, `processed/`, `validation/`, `manifests/`).
  2. Ingest at least 2 real-world public open datasets (UK DESNZ, US EPA, Our World in Data).
  3. Create SHA-256 checksum manifest for every dataset file.
  4. Implement participant-disjoint external validation loader.

### 3.4 Agent 4 — Carbon Metrologist (Phase 4)
- **Role:** Senior Carbon Accounting Specialist
- **Objective:** Upgrade the certified factor registry to research-grade ISO 14064 standards.
- **Files Allowed to Modify:**
  - `data/factors/*.json`
  - `carbonq/core/registry.py`
  - `carbonq/api/v1/factors.py`
  - `tests/test_metrology_invariants.py`
- **Acceptance Criteria:**
  1. Every factor contains 16 mandatory fields (factor_id, category, value, unit, co2e_scope, authority, version, effective_from, effective_to, geography, uncertainty, methodology, citation, hash).
  2. Implement automated factor validator detecting duplicates, incompatible units, and stale dates.
  3. Registry recomputes canonical SHA-256 root hash across all loaded factors.

### 3.5 Agent 5 — ML Research Scientist (Phase 5, 10)
- **Role:** Principal Applied ML Researcher
- **Objective:** Execute objective multi-model residual benchmark (Linear, RF, XGBoost, LightGBM, CatBoost, Neural Net) and harden TreeSHAP feature attributions.
- **Files Allowed to Modify:**
  - `carbonq/models/*`
  - `carbonq/train.py`
  - `carbonq/benchmarks/exp_a_architecture.py`
  - `results/models.csv`
- **Files Strictly Forbidden to Modify:**
  - `carbonq/core/invariants.py`
  - `carbonq/core/metrology_engine.py`
- **Acceptance Criteria:**
  1. Train and evaluate 7 model variants on identical participant-disjoint splits.
  2. Record 8 standardized metrics (MAE, RMSE, $R^2$, MAPE, MedAE, P95 AE, latency, memory).
  3. Winning model selected strictly by empirical evidence.
  4. TreeSHAP decomposition verified to sum additively to raw residual.

### 3.6 Agent 6 — Ablation Scientist (Phase 6 & Phase 21)
- **Role:** Scientific Verification Researcher
- **Objective:** Conduct rigorous ablation study from A0 (baseline only) to A5 (full CarbonQ) to scientifically prove each architectural layer's value.
- **Files Allowed to Modify:**
  - `carbonq/benchmarks/*`
  - `results/ablation.csv`, `results/ablation.json`
  - `figures/ablation.png`
  - `docs/ablation_report.md`
- **Acceptance Criteria:**
  1. Evaluate A0 (Baseline), A1 (Baseline + ML), A2 (Baseline + ML + Physics Clamp), A3 (Baseline + ML + Physics + CQR), A4 (+ SHAP), A5 (Full System).
  2. Generate publishable comparative table and PNG plot.
  3. Quantify physical violation rate of unconstrained ML vs bounded hybrid.

### 3.7 Agent 7 — Uncertainty & Conformal Researcher (Phase 7)
- **Role:** Conformal Prediction Specialist
- **Objective:** Upgrade Mondrian CQR calibration to eliminate undercoverage in rural/remote strata and achieve valid conditional coverage ($\ge 89.5\%$).
- **Files Allowed to Modify:**
  - `carbonq/models/cqr_uncertainty.py`
  - `carbonq/evaluation/conformal.py`
  - `tests/test_adaptive_conformal.py`
  - `tests/test_conformal_and_wiring.py`
- **Acceptance Criteria:**
  1. Compare Standard CQR, Mondrian CQR, Split Conformal, and Adaptive Conformal.
  2. Achieve empirical PICP $\ge 89.5\%$ across ALL strata, including Stratum 4 (Remote).
  3. Minimize Mean Prediction Interval Width (MPIW) and Winkler score without artificial interval ballooning.
  4. Preserve the established 89.1% test invariant reference.

### 3.8 Agent 8 — OOD & Robustness Scientist (Phase 8)
- **Role:** Out-of-Distribution & Uncertainty Scientist
- **Objective:** Implement input density and distribution shift detection to prevent confident hallucinations on extreme or unrepresented inputs.
- **Files Allowed to Modify:**
  - `carbonq/models/ood_detector.py` (New)
  - `carbonq/core/calculation_engine.py`
  - `carbonq/schemas/contracts.py`
  - `tests/test_ood.py` (New)
- **Acceptance Criteria:**
  1. Mahalanobis distance / feature-space density estimator trained on training population feature manifold.
  2. Classify inputs into `IN_DISTRIBUTION`, `NEAR_OOD`, or `FAR_OOD`.
  3. Extreme inputs (e.g. 5,000 kWh/day) automatically flagged as `FAR_OOD` with confidence degraded to `LOW`.

### 3.9 Agent 9 — Benchmark & Competitor Researcher (Phase 15)
- **Role:** Comparative Benchmarking Specialist
- **Objective:** Benchmark CarbonQ against public competitor calculators and standard emission-factor engines.
- **Files Allowed to Modify:**
  - `carbonq/benchmarks/competitors.py` (New)
  - `results/competitor_benchmark.csv`
  - `docs/benchmark_comparison.md`
- **Acceptance Criteria:**
  1. Benchmark CarbonQ vs IPCC Tier 1 lookup, Simple Regressor, and standard open calculators.
  2. Compare accuracy, uncertainty quantification, explainability, auditability, latency, and data requirements.

### 3.10 Agent 10 — Security & Multi-Tenant Engineer (Phase 16, 17, 23)
- **Role:** Principal Application Security Engineer
- **Objective:** Audit and harden multi-tenant data isolation, rate limiting, cryptographic verification, prompt injection defense, and adversarial stress tolerance.
- **Files Allowed to Modify:**
  - `carbonq/api/middleware.py`
  - `carbonq/api/v1/auth.py`
  - `carbonq/assistant/guardrail_verifier.py`
  - `tests/security/*`
  - `tests/test_stress.py` (New)
- **Acceptance Criteria:**
  1. Zero cross-tenant data leakage: automated tests prove User A cannot access User B's calculations or dossiers under any token forgery attempt.
  2. 25+ adversarial stress test scenarios pass with zero unhandled 500 crashes.
  3. Assistant hallucination & prompt injection defenses verified with zero mathematical leakage.

### 3.11 Agent 11 — Scientific Reviewer (Phase 25, 26)
- **Role:** Lead Peer Reviewer (Adversarial Academic Auditor)
- **Objective:** Review the entire platform as an adversarial academic referee for top-tier publication (e.g. Nature Climate Change / ACM FAccT).
- **Files Allowed to Modify:**
  - `SCIENTIFIC_CLAIM_AUDIT.md` (New)
  - `docs/RESEARCH_PAPER.md`
  - `docs/limitations.md`
- **Acceptance Criteria:**
  1. Challenge every scientific claim in the repository.
  2. Verify participant-disjoint test sets have zero data leakage.
  3. Verify statistical significance of all ML vs baseline improvements.
  4. Ensure all limitations are openly documented without overclaiming.

### 3.12 Agent 12 — Principal Release Engineer (Phase 24, 27)
- **Role:** Principal Operations & Release Architect
- **Objective:** Complete final production audit, verify CI/CD pipelines, Docker container images, and sign off on CarbonQ 1.0 release.
- **Files Allowed to Modify:**
  - `PRODUCTION_RELEASE_AUDIT.md` (New)
  - `.github/workflows/*`
  - `Dockerfile.backend`
  - `docker-compose.yml`
- **Acceptance Criteria:**
  1. Clean, green build on all CI/CD pipelines.
  2. Zero high or critical CVE vulnerabilities.
  3. Single-command reproduction passes without intervention (`python scripts/reproduce.py`).
  4. Formal sign-off on CarbonQ 1.0 release readiness.

---

## 4. Mandatory Agent Completion Protocol

No agent may declare its phase complete simply because its local tests pass. Every completing agent MUST conclude its work by delivering the following 10-point handover report:

1. **What I Changed:** Precise summary of architectural and code modifications.
2. **Why:** Technical rationale, scientific justification, or defect resolution.
3. **Files Changed:** Exact list of modified, created, or deleted files.
4. **Tests Added:** Description of new unit, property, or integration tests introduced.
5. **Tests Executed:** Comprehensive test suite execution output (e.g., `pytest tests/`).
6. **Test Results:** Total tests passed, failed, or skipped (must be 100% passing).
7. **Research Impact:** Empirical impact on accuracy, uncertainty, coverage, or reproducibility.
8. **Known Limitations:** Explicit caveats, residual edge cases, or domain assumptions.
9. **Remaining Work:** Dependencies or subsequent phases unblocked by this phase.
10. **Verification Command:** The exact shell command for the next agent to independently verify the implementation.

---

## 5. Branching & Concurrency Guardrails

1. **One Phase, One Isolated Flow:** Parallel agents must never edit the same core calculation or schema files simultaneously.
2. **Invariant Immutability:** Any modification to `carbonq/core/invariants.py` or `carbonq/core/metrology_engine.py` requires unanimous approval and must not break the 90 existing baseline tests.
3. **Continuous Integration Gate:** Every merge to `main` must pass the full test suite and Docker build checks.
