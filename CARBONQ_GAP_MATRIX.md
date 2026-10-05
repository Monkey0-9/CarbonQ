# CarbonQ Gap Matrix & Phase-by-Phase Roadmap

**Document Version:** 1.0.0  
**Status:** ACTIVE GOVERNANCE DIRECTIVE  
**Last Updated:** 2026-10-05  
**Auditor:** Agent 0 (Architecture Auditor)  

---

## 1. Executive Summary

CarbonQ possesses an exceptional mathematical and engineering foundation: a functional FastAPI backend, clean Next.js 14 frontend, PostgreSQL database with Alembic migrations, ISO 14064-3 signed dossier generation, and a working hybrid physics-bounded ML pipeline. 

However, to elevate CarbonQ from a **functional prototype** to an **indisputable research and production system**, 27 specific gaps across scientific rigor, data integrity, and production engineering must be systematically addressed.

This matrix maps every phase (Phase 0 through Phase 27) with its current state, specific technical gap, severity priority, responsible agent role, and hard acceptance criteria.

---

## 2. Global Priority Taxonomy

- **P0 (Must Fix / Fundamental Flaw):** Fatal scientific or security defect. Violates reproducibility, produces invalid numbers, or relies on false claims. Must be resolved before any benchmark or paper submission.
- **P1 (Major / Functional Gap):** Significant functional or research gap required for competitive distinction and enterprise reliability.
- **P2 (Finalization / Hardening):** Polish, documentation completeness, packaging, and final peer audits.

---

## 3. Comprehensive Master Gap Matrix (Phases 0 – 27)

| Phase | Phase Name | Current State | Specific Gap & Technical Defect | Priority | Responsible Agent | Hard Acceptance Criteria |
| :---: | :--- | :---: | :--- | :---: | :--- | :--- |
| **0** | **Architecture Baseline & Gap Audit** | `IN PROGRESS` | Lack of frozen baseline; divergent legacy code (`backend/app/`, `web/`, `ml/pipeline.py`) causing confusion. | **P0** | Agent 0 (Architecture Auditor) | 4 governance files created (`BASELINE`, `GAP_MATRIX`, `MODULE_OWNERSHIP`, `DEPENDENCY_GRAPH`); zero unmapped files. |
| **1** | **Canonical Calculation Pipeline** | `PARTIAL` | `calculation_engine.py` contains hardcoded `DEMO_FALLBACK_ACTIVITIES` and silent fallback heuristics when models are absent. Duplicate legacy routes in `backend/app/`. | **P0** | Agent 1 (Calculation Core) | Exactly ONE calculation path; all legacy paths deleted; zero silent fallbacks; typed `calculation_tier` and fallback provenance in output contract. |
| **2** | **True Replay & Scientific Reproducibility** | `BROKEN` | `POST /calculations/{id}/replay` re-reads stored values and checks `orig_final == replayed_final`. It does not execute recomputation from raw inputs, model weights, and factor snapshots. | **P0** | Agent 2 (Reproducibility Engineer) | Replay endpoint loads raw input snapshot, reloads exact factor and model artifacts, executes end-to-end recomputation from scratch, and confirms $\Delta < 10^{-6}$ and bit-exact SHA-256 match. |
| **3** | **Data Foundation & External Validation** | `PARTIAL` | Model is trained and evaluated 100% on synthetic data (`longitudinal_population.parquet`). No empirical validation against public, real-world data. | **P0** | Agent 3 (Data Researcher) | Structured `data/` hierarchy with raw/external/processed/validation splits. Ingestion of real-world datasets (UK DESNZ, US EPA, Our World in Data) with SHA-256 manifests. |
| **4** | **Factor Registry Metrology Upgrade** | `PARTIAL` | 21 factors across 5 JSON files. Missing formal ISO 14064 metrological metadata (authority, effective dates, uncertainty bounds, methodology citation). | **P1** | Agent 4 (Carbon Metrology Agent) | Every factor contains 16-field standard schema; automated factor validation suite detecting duplicate factors, incompatible units, stale factors, and missing uncertainty. |
| **5** | **ML Model Multi-Algorithm Benchmark** | `PARTIAL` | Only LightGBM is trained. No systematic empirical comparison with Linear, Random Forest, XGBoost, CatBoost, or Neural Network baselines. | **P0** | Agent 5 (ML Research Scientist) | Objective benchmark comparing 7 algorithms across 8 metrics (MAE, RMSE, $R^2$, MAPE, Median AE, P95 AE, inference latency, memory footprint). Winning model selected strictly by evidence. |
| **6** | **Rigorous Ablation Study** | `MISSING` | No scientific proof measuring the incremental contribution of each component (Baseline alone vs Baseline + ML vs Baseline + ML + Clamp vs + CQR vs + SHAP). | **P0** | Agent 6 (Ablation Scientist) | Empirical execution of A0 (baseline only) through A5 (full CarbonQ). Output saved to `results/ablation.csv`, `results/ablation.json`, and `figures/ablation.png`. |
| **7** | **Uncertainty Calibration & Conditional Coverage** | `PARTIAL` | Nominal 90% target achieves 89.11% measured overall coverage. Stratum 4 (rural/remote) exhibits severe undercoverage at 85.56%. | **P0** | Agent 7 (Uncertainty Researcher) | Evaluation of CQR, Mondrian CQR, Split Conformal, and Adaptive Conformal. Coverage across ALL strata $\ge 89.5\%$ with minimized Mean Prediction Interval Width (MPIW) and Winkler score. |
| **8** | **Out-Of-Distribution (OOD) Detection** | `MISSING` | System naively generates confident predictions for extreme/unseen inputs (e.g., 5000 kWh/day or non-existent transit modes) without warning. | **P0** | Agent 8 (OOD Scientist) | Mahalanobis distance / feature-space density estimator flagging inputs as `IN_DISTRIBUTION`, `NEAR_OOD`, or `FAR_OOD`. Lowers confidence flag and emits warnings. |
| **9** | **Missing-Data & Imputation Robustness** | `PARTIAL` | `carbon_autoencoder.pt` exists but is not benchmarked against simple imputation methods (Mean, Median, KNN, MICE) across MCAR, MAR, and MNAR missingness rates (10% to 50%). | **P1** | Agent 3 & Agent 5 | Comparative evaluation of 5 imputers with carbon-weighted error curves published to `results/missing_data.csv`. |
| **10** | **Scientific SHAP Attribution Hardening** | `PARTIAL` | TreeSHAP explainer exists, but explanation drivers are not mathematically coupled to the physical baseline items and what-if engine. | **P1** | Agent 5 (ML Research Scientist) | Signed additive local feature attributions summing exactly to $r(x)$. Verifiable translation into human-understandable actionable activity drivers. |
| **11** | **Multi-Intervention What-If Engine** | `PARTIAL` | Counterfactual sandbox only tests single item substitution. Cannot evaluate multi-domain compound interventions (transport + grid solar + dietary shift). | **P1** | Agent 1 (Calculation Core) | Multi-intervention simulator with Pareto-frontier ranking (emission reduction vs feasibility vs financial cost). |
| **12** | **Deterministic Recommendation Engine** | `MISSING` | Recommendations either absent or delegated to LLM prompts, risking non-deterministic hallucinations. | **P1** | Agent 1 & Agent 4 | Deterministic heuristic & optimization pipeline calculating ranked mitigation opportunities before any LLM formatting. |
| **13** | **AI Assistant Architecture Redesign** | `PARTIAL` | Assistant uses Ollama client with regex guardrails, but lacks tool-calling integration to retrieve verified contracts dynamically. | **P1** | Agent 10 (Security/Assistant) | Assistant operates strictly as a read-only reasoning interface; zero independent mathematical generation; tool-calling contract fetching. |
| **14** | **Unified Evaluation Harness (`carbonq evaluate`)** | `PLACEHOLDER` | `scripts/evaluate.py` is a 17-line stub. Benchmark scripts are fragmented across `carbonq/benchmarks/`. | **P1** | Agent 0 & Agent 5 | Single CLI command `carbonq evaluate` executing dataset validation, model metrics, conformal coverage, OOD, SHAP consistency, and replay checks with standardized tabular output. |
| **15** | **External Competitor Benchmark Suite** | `MISSING` | CarbonQ is only compared against its own synthetic baselines. No comparison with standard IPCC Tier 1 calculators, GHG Protocol workbooks, or open-source libraries. | **P1** | Agent 9 (Benchmark Researcher) | Comparative benchmark vs standard emission-factor lookup engines on accuracy, uncertainty, explainability, auditability, and speed. |
| **16** | **Adversarial Stress Testing** | `PARTIAL` | 90 existing tests pass, but lack adversarial fuzzing (zero activity, massive 10,000x activity, negative inputs, invalid leap dates, corrupted unicode, DB disconnects). | **P1** | Agent 10 (Security/QA) | Stress test suite with 25+ failure modes ensuring 100% deterministic graceful degradation without unhandled 500 crashes. |
| **17** | **Security & Multi-Tenant Audit** | `PARTIAL` | Basic JWT auth and user checks exist. No formal audit for tenant isolation leakage, prompt injection evasion, or PDF generation denial-of-service. | **P1** | Agent 10 (Security Engineer) | Automated security test suite asserting: User A cannot read User B's calculation/dossier under any token alteration; prompt injection fuzzing; safe memory limits on PDF generation. |
| **18** | **Production Observability & Metrics** | `PARTIAL` | Timing headers exist (`X-Process-Time`), but no structured Prometheus metrics, P50/P95/P99 latency tracking, or OOD event counters. | **P1** | Agent 0 (Release Engineer) | Structured `/metrics` endpoint exporting P50/P95/P99 latency for baseline, ML, CQR, and DB layers, plus error and OOD rate counters. |
| **19** | **Production Reliability & Graceful Degradation** | `PARTIAL` | System crashes or fails if ML models are missing rather than degrading cleanly. | **P1** | Agent 1 & Agent 0 | Explicit health, readiness, and liveness probes (`/health/live`, `/health/ready`). Verified 2-tier graceful degradation: ML down -> deterministic baseline executes; LLM down -> calculations execute without interruption. |
| **20** | **Frontend Experience & Contract Binding** | `PARTIAL` | Next.js frontend has gorgeous layout but components use isolated mock state. | **P1** | Frontend Lead / Agent 0 | End-to-end integration: Live calculation submission, waterfall emissions breakdown, interactive what-if sandbox, real-time replay trigger, and instant PDF download. |
| **21** | **Research Artifact Package** | `PARTIAL` | `artifacts/` only contains `metrics.json` and `evaluation.md`. Lacks standardized publication figures and tables. | **P2** | Agent 6 & Agent 11 | `research/` package containing publication-ready figures (`figures/*.png`), CSV tables (`results/*.csv`), updated `model_card.md`, and `dataset_card.md`. |
| **22** | **One-Command Master Reproducibility** | `PARTIAL` | `scripts/reproduce.py` requires manual flags and does not execute full end-to-end retraining and replay verification. | **P0** | Agent 2 (Reproducibility Engineer) | Single command `python reproduce.py` executing data hash check -> train -> evaluate -> generate tables -> run replay -> output `CARBONQ REPRODUCTION: PASS`. |
| **23** | **Hardened Testing Pyramid** | `PARTIAL` | 90 unit/property tests exist. Missing concurrency race tests, DB transaction rollback tests, and full E2E HTTP workflow tests. | **P1** | Agent 10 (QA/Test Engineer) | 120+ tests covering unit, property (Hypothesis), integration, concurrency, security, and full API lifecycle. |
| **24** | **CI/CD Quality Gates** | `COMPLETE` / `PARTIAL` | GitHub Actions CI passes backend and frontend push checks, but lacks model validation gates and security linter gates. | **P1** | Agent 0 (Release Engineer) | CI pipeline enforcing: lint -> typecheck -> unit -> security -> reproducibility -> Docker build -> staging deploy smoke test. |
| **25** | **Research-Grade Documentation** | `PARTIAL` | Extensive docs exist in `docs/`, but have minor divergences and lack unified onboarding index for independent researchers. | **P2** | Agent 0 & Agent 11 | Fully harmonized documentation covering Architecture, API, ML, Data, Metrology, Security, Reproducibility, and Limitations. |
| **26** | **Independent Scientific Claim Audit** | `MISSING` | Claims in README and papers have not been audited through an adversarial academic peer review lens. | **P0** | Agent 11 (Scientific Reviewer) | Independent peer review audit producing `SCIENTIFIC_CLAIM_AUDIT.md` verifying dataset independence, baseline fairness, conformal validity, and statistical significance. |
| **27** | **Principal Engineer Production Audit** | `MISSING` | Final sign-off ensuring deployability, auditability, disaster recovery, and operational readiness. | **P0** | Agent 12 (Principal Engineer) | Comprehensive production audit producing `PRODUCTION_RELEASE_AUDIT.md` certifying zero critical CVEs, sub-100ms P95 latency, and zero hallucination risk. |

---

## 4. Deep-Dive on Critical P0 Flaws

### Gap 2.1: The False Replay Defect
- **Current Defect in `carbonq/api/v1/calculations.py`:**
  ```python
  orig_baseline = contract.metrics.baseline_co2e
  orig_final = contract.metrics.final_hybrid_co2e
  replayed_baseline = orig_baseline
  replayed_final = orig_final
  delta = abs(orig_final - replayed_final)
  ```
  The endpoint merely re-reads the persisted contract and compares stored values against themselves. This is a scientific tautology, not a replay.
- **Required Remediation (Phase 2):**
  1. Deserialize stored raw activity inputs.
  2. Load factor snapshots matching the stored `factor_hash`.
  3. Load the ML model checkpoint matching the stored `model_hash`.
  4. Pass the inputs through `run_calculation`.
  5. Compute arithmetic divergence: $\delta = |E_{orig} - E_{recomputed}|$.
  6. Assert $\delta < 10^{-6}$ and matching SHA-256 Merkle root.

### Gap 3.1: 100% Synthetic Data Dependency
- **Current Defect:** The entire evaluation suite runs against synthetic personas generated by `synthetic_generator.py`. No real-world household or SME empirical dataset is included.
- **Required Remediation (Phase 3):** Ingest at least 2 public real-world datasets:
  1. UK Department for Energy Security and Net Zero (DESNZ) household energy consumption & transport survey data.
  2. Open-source mobility & smart meter consumption traces (e.g. Pecan Street or Low Carbon London subsets).

### Gap 7.1: Conformal Stratum 4 Undercoverage
- **Current Defect:** `artifacts/metrics.json` records:
  - Overall PICP: 89.11% (marginal target: 90%)
  - Stratum 1 (Metro): 91.11%
  - Stratum 2 (Suburban): 87.55%
  - Stratum 3 (Two-Wheeler): 91.89%
  - Stratum 4 (Remote): 85.56% $\rightarrow$ **4.44% undercoverage deficit**.
- **Required Remediation (Phase 7):** Calibrate stratum-specific conformal adjustment factors ($\hat{q}_{\alpha}^{(s)}$) with shrinkage regularization to guarantee valid coverage even for small sample strata.

---

## 5. Execution Dependency & Sequencing Plan

```
[Phase 0: Freeze Baseline & Matrix] (Current)
                 │
                 ▼
[Phase 1: Canonical Calculation Engine] ───► [Phase 2: True Replay Recompute]
                 │                                        │
                 ▼                                        ▼
[Phase 3: Data Foundation & Ingestion] ────► [Phase 4: Factor Registry Upgrade]
                 │                                        │
                 ▼                                        ▼
[Phase 5: Multi-Model ML Benchmark] ───────► [Phase 6: Full Ablation Study]
                 │                                        │
                 ▼                                        ▼
[Phase 7: Uncertainty Calibration] ────────► [Phase 8: OOD Detection]
                 │                                        │
                 ▼                                        ▼
[Phase 9: Missing Data Robustness] ────────► [Phase 10: SHAP Hardening]
                 │                                        │
                 ▼                                        ▼
[Phase 11: Multi-Intervention What-If] ────► [Phase 12: Deterministic Recs]
                 │                                        │
                 ▼                                        ▼
[Phase 13: Assistant Tool-Calling] ────────► [Phase 14: Unified Eval CLI]
                 │                                        │
                 ▼                                        ▼
[Phase 15: External Benchmark] ────────────► [Phase 16: Adversarial Stress]
                 │                                        │
                 ▼                                        ▼
[Phase 17: Security & Tenant Audit] ───────► [Phase 18: Observability]
                 │                                        │
                 ▼                                        ▼
[Phase 19: Production Reliability] ────────► [Phase 20: Frontend Live Binding]
                 │                                        │
                 ▼                                        ▼
[Phase 21: Research Artifact Package] ─────► [Phase 22: Master Reproduce Script]
                 │                                        │
                 ▼                                        ▼
[Phase 23: Testing Pyramid 120+] ──────────► [Phase 24: CI/CD Quality Gates]
                 │                                        │
                 ▼                                        ▼
[Phase 25: Master Documentation] ──────────► [Phase 26: Scientific Audit]
                                                          │
                                                          ▼
                                            [Phase 27: Production Sign-Off]
                                                          │
                                                          ▼
                                                  🚀 CARBONQ 1.0 RELEASE
```
