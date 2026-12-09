# CarbonQ v1.3: Explainable Hybrid Machine Learning for Personal Carbon Accounting

[![Reference: GHG Protocol](https://img.shields.io/badge/Reference-GHG_Protocol_Scope_3-10b981.svg)](docs/methodology.md)
[![Framework: ISO 14064-1 & Adapted PCAF](https://img.shields.io/badge/Framework-ISO_14064--1_|_Adapted_PCAF-38bdf8.svg)](docs/limitations.md)
[![CI Tests: 180 Passing](https://img.shields.io/badge/CI_Tests-180_Passing-brightgreen.svg)](tests/)
[![Enterprise Gates: 12/12 Passing](https://img.shields.io/badge/Enterprise_Gates-12%2F12_Passing-brightgreen.svg)](scripts/verify_all.py)
[![P0 Milestones: 13/13 Verified](https://img.shields.io/badge/P0_Milestones-13%2F13_Verified-brightgreen.svg)](scripts/verify_p0_issues.py)
[![Critical User Journey: 12 Stages Passing](https://img.shields.io/badge/CUJ-12_Stages_Passing-brightgreen.svg)](tests/test_critical_user_journey.py)
[![Browser E2E: Playwright Passing](https://img.shields.io/badge/Browser_E2E-Playwright_Passing-brightgreen.svg)](frontend/e2e/)
[![Database: PostgreSQL 16 (22 Gates)](https://img.shields.io/badge/Database-PostgreSQL_16_(22_Gates)-blue.svg)](scripts/verify_postgres_advanced.py)
[![Security: Multi--Tenant RBAC Isolated](https://img.shields.io/badge/Security-Multi--Tenant_RBAC_Isolated-blueviolet.svg)](carbonq/core/security.py)
[![7-Day Forecast: Conformal 94.96% PICP](https://img.shields.io/badge/7--Day_Forecast-94.96%25_Coverage_|_8.88%25_Abatement-059669.svg)](carbonq/benchmarks/exp_g_forecast.py)
[![Architecture: Bounded Hybrid Physics-ML](https://img.shields.io/badge/Architecture-Bounded_Hybrid_ML-6366f1.svg)](carbonq/)
[![Uncertainty: Mondrian CQR + ACI](https://img.shields.io/badge/Uncertainty-Mondrian_CQR_+_Online_ACI-8b5cf6.svg)](carbonq/models/cqr_uncertainty.py)
[![OOD Detection: Mahalanobis Gated](https://img.shields.io/badge/OOD_Detection-Mahalanobis_Gated-purple.svg)](carbonq/models/ood_detector.py)
[![Attribution: TreeSHAP](https://img.shields.io/badge/Explainability-C++_TreeSHAP_Waterfall-06b6d4.svg)](carbonq/models/shap_explainer.py)
[![Safety: Contract-Grounded Verifier](https://img.shields.io/badge/Safety-Contract--Grounded_Verifier-f59e0b.svg)](carbonq/assistant/)
[![Assurance: ISO 14064-3 Dossier](https://img.shields.io/badge/Assurance-Merkle_Dossier_Exporter-0ea5e9.svg)](carbonq/assurance/)

> **Quantitative Climate Tech & Applied ML Systems Reference Implementation**
> An audit-ready, full-stack enterprise prototype engineered with reference to GHG Protocol Scope 3 and ISO 14064-1 principles. Enforces physical plausibility, accounting invariants, non-parametric conformal uncertainty quantification (Mondrian CQR with online Adaptive Conformal Inference), and zero-hallucination natural language audit verification for enterprise and personal carbon accounting.
> The CarbonLab dashboard (`frontend/`) is the evidence-first web interface to the CarbonQ engine.

---

## 1. Engineering Philosophy: Making Complex Climate Science Simple & Trustworthy

> *"The job of an engineer is not to make life more complex—it is to take a messy, chaotic real-world problem and engineer a solution that is simple, trustworthy, and genuinely useful."*

Traditional carbon accounting is broken in two opposite directions:
1. **The Spreadsheet Trap (Too Dumb):** A standard spreadsheet treats driving 10 km on an open highway the exact same as crawling 10 km in a 2-hour, bumper-to-bumper traffic jam with the air conditioner blasting. It ignores operational reality.
2. **The Pure AI Trap (Too Reckless):** Unconstrained neural networks and deep ML models try to predict everything from data alone. When sudden weather or traffic changes occur, they hallucinate impossible numbers or even output **negative carbon footprints**. You cannot take a black-box guess to a financial or ESG auditor.

### **The CarbonLab Solution: Physics First, AI Refined**

CarbonLab bridges this gap with an intuitive, 3-part mathematical architecture:

$$\hat{E} = \max\left(0, E_{\text{base}} + \hat{R}_{\text{proj}}\right)$$

#### **How the Formula Works in Everyday Life**

| Component | Engineering Term | Plain-English Meaning | Real-World Example |
|---|---|---|---|
| **$E_{\text{base}}$** | Metrological Baseline | **The Statutory Anchor** | Government tables say a compact petrol car emits `0.142 kg CO₂e / km`. Driving 10 km gives an initial baseline of **$1.42\text{ kg}$**. Transparent, standardized, indisputable. |
| **$\hat{R}_{\text{proj}}$** | Contextual Residual | **The Real-World Friction** | It's 41°C outside, the AC is on maximum, and traffic is crawling at 8 km/h. Machine Learning calculates an extra **$+0.38\text{ kg}$** of fuel wasted. |
| **$\vert\hat{R}\vert \le 0.35 E_{\text{base}}$** | Thermodynamic Bounding | **The Safety Rails** | AI is allowed to refine reality by at most $\pm 35\%$. It can capture traffic or weather penalties, but **it can never overpower or invert physical science**. |
| **$\max(0, \dots)$** | Non-Negativity Floor | **The Common Sense Guard** | You cannot emit negative carbon by driving your car. The floor prevents mathematical anomalies. |
| **$\hat{E}$** | Hybrid Estimate | **The True Footprint** | $1.42\text{ kg} + 0.38\text{ kg} = \mathbf{1.80\text{ kg CO}_2\text{e}}$. Accurate to your actual day, fully explainable to an auditor. |

---

### **The Engineer's Translation Guide: Tech Jargon $\to$ Human Value**

| Technical Term | What It Actually Means | Why It Matters to You |
|---|---|---|
| **Metrological Core ($E_{\text{base}}$)** | Official rule-based calculation ($\sum A_i \cdot \text{EF}_i$) using statutory catalogs (CEA v22.0, ARAI BS-VI, IFCT). | Complete transparency. No black box; every baseline number traces back to a published government filing. |
| **Thermodynamic Projection ($35\%$ Clamp)** | A mathematical safety box that limits AI adjustments to $\vert\hat{R}\vert \le 0.35 \cdot E_{\text{base}}$. | AI can fine-tune for road and weather conditions, but it is physically prevented from breaking accounting reality. |
| **Mondrian Conformal Coverage** | A non-parametric uncertainty band $[q_{05}, q_{95}]$ calibrated across demographic cohorts. | **No fake precision.** Instead of guessing *"exactly 14.28 kg"*, we give a guaranteed 90% confidence range (**89.1%** empirical PICP across held-out demographic personas). |
| **TreeSHAP Attribution** | Exact mathematical decomposition of AI adjustments into physical kg CO₂e. | **An itemized receipt.** Shows you exactly what caused your emissions (e.g., *+1.2 kg from traffic jams, -0.4 kg from eco-driving*). |
| **Carbon-Weighted Autoencoder** | Smart missing-data filler that weights errors by climate severity. | If you forget to log commute vs. cup of tea, it prioritizes reconstructing the high-carbon transport accurately. |
| **Signed Merkle Assurance Dossier** | ISO 14064-3 cryptographic ledger with per-leaf mathematical proofs and Section-6 PDF exports. | **Tamper-proof seal.** Auditors and regulators can mathematically verify that no numbers were changed after the fact. |
| **Contract-Grounded Verifier** | An AST/Regex guardrail barring the LLM assistant from doing mental arithmetic. | **Zero hallucinations.** Chat responses read directly from the signed JSON contract ($\pm 0.05$ tolerance). |

---

## 2. Full-Stack System Architecture

```mermaid
flowchart TD
    subgraph Frontend ["Next.js 14 Enterprise Dashboard (React 18 / TypeScript)"]
        UI1["Overview / Key Metrics"] --> Route["App Router Navigation"]
        UI2["Activities & Dimensional Logs"] --> Route
        UI3["Emissions & Waterfall Attribution"] --> Route
        UI4["What-If Scenario Sandbox"] --> Route
        UI5["Audit Assistant Chat"] --> Route
        UI6["Research & Benchmark Suite"] --> Route
    end

    subgraph RESTGateway ["FastAPI REST Gateway (Uvicorn / Pydantic v2)"]
        Route --> REST["API Endpoints /api/v1/*"]
        REST --> Health["/health & Telemetry"]
        REST --> CalcEngine["/emissions/calculate"]
        REST --> Counterfactual["/scenarios/what-if"]
        REST --> Audit["/assistant/chat"]
    end

    subgraph PhysicsMLEngine ["Physics-Bounded ML Core"]
        CalcEngine --> Metrology["Metrology Engine: E_base = Σ A_i · EF_i"]
        Metrology --> GUM["GUM Analytical Error Propagation"]
        CalcEngine --> AutoEncoder["Carbon-Weighted Autoencoder Imputer"]
        AutoEncoder --> LGB["LightGBM Residual Regressor"]
        LGB --> Projection["Thermodynamic Projection: |R| ≤ 0.35 · E_base"]
        Projection --> EHat["Hybrid Estimate: E_hat = max(0, E_base + R_proj)"]
        LGB --> SHAP["TreeSHAP Waterfall Decomposition"]
        CalcEngine --> CQR["Mondrian Conformal Quantile Regressor q05/q95"]
    end

    subgraph SafetyLayer ["Zero-Hallucination Audit Verification Guardrail"]
        Audit --> LLM["Audit Assistant Engine"]
        LLM --> Guardrail["AST / Regex Ground Truth Verifier ±0.05"]
        Guardrail -- Pass --> AuditOut["Verified Client Audit Ledger"]
        Guardrail -- Fail / Timeout --> Fallback["Deterministic Rule-Based Circuit Breaker"]
        Fallback --> AuditOut
    end
```

---

## 3. Technology Stack & Key Highlights

| Component | Framework / Library | Description & Version |
|---|---|---|
| **Frontend UI** | **Next.js 14 (App Router)** | Modern dashboard built with React 18, TypeScript, TailwindCSS, Recharts 2.12, Lucide-React. Serves 12 interactive views. |
| **Backend API** | **FastAPI & Uvicorn** | High-performance async REST gateway with OpenAPI schema, CORS middleware, thread-safe operational metrics collector, and Pydantic v2 data validation. |
| **Database & ORM** | **PostgreSQL 16 & Alembic** | SQLAlchemy 2.0 DeclarativeBase, Psycopg 3 binary driver, and 6 automated Alembic schema migrations (`001` through `006_idempotency_unique_constraint`). |
| **ML Models** | **PyTorch 2.x & LightGBM** | PyTorch carbon-weighted autoencoders, LightGBM residual regressors, and dual-pinball CQR estimators. |
| **Forecasting Engine** | **LightGBM Direct Multi-Horizon** | Leakage-safe 7-day direct forward autoregressive regressor with CQR conformal calibration (94.96% empirical coverage, validated against UK DESNZ 2023 dataset). |
| **OOD & Guardrails** | **Mahalanobis Estimator** | 15-D manifold density detector calibrated against $\chi^2_{15}$ distribution; triggers dynamic CQR interval dilation (+15% / +35%). |
| **Explainability** | **TreeSHAP (shap)** | Exact additive C++ feature attribution satisfying local additive efficiency axiom ($\sum \phi_j + \phi_0 = f(x)$). |
| **Uncertainty** | **Mondrian CQR** | Non-parametric split conformal calibration with finite-sample coverage per demographic stratum. |
| **Safety & Audit** | **AST Grounding & Circuit Breaker** | Strict regex/AST guardrail validating LLM output numbers against physical JSON contracts (zero hallucinations). |
| **Testing & QA** | **Pytest & Playwright E2E** | 180 backend pytest tests + 7 Playwright Chromium E2E tests + 22 advanced PostgreSQL concurrency checks + 7 research benchmarks (A–G) + strict fail-closed CI. |

---

## 4. Detailed Step-by-Step Setup & How to Run

### **Prerequisites**
- **Python:** `3.11` or `3.12` (Python 3.11.9 recommended)
- **Node.js:** `v18.x` or `v20.x` (`npm v10+`)
- **Git** & optional **Docker / Docker Compose**

---

### **Option A: Running Locally (Recommended for Development & Interviews)**

#### **Step 1: Clone Repository & Setup Virtual Environment**
```bash
git clone https://github.com/Monkey0-9/CarbonQ.git
cd CarbonQ

# Create and activate Python virtual environment
python -m venv venv
# On Windows PowerShell:
.\venv\Scripts\Activate.ps1
# On Linux / macOS:
source venv/bin/activate
```

#### **Step 2: Install Python Dependencies**
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

#### **Step 2b: Configure Environment (never commit `.env`)**
```bash
cp .env.example .env            # local defaults
# cp .env.development.example .env   # alternative: sqlite + OLLAMA_ENABLED=false
```
Set `OLLAMA_ENABLED=false` to run fully offline (no Ollama network calls).
Production uses `.env.production.example` as the template: real Postgres
password (`CHANGE_ME` fails closed), `ALLOWED_ORIGINS=https://…`,
`OLLAMA_ENABLED=true`. Only `NEXT_PUBLIC_*` is exposed to the browser.

#### **Step 3: Start FastAPI Backend Server**
```bash
# Launch canonical FastAPI backend from repo root
python -m uvicorn carbonq.api.main:app --host 127.0.0.1 --port 8000 --reload
```
- **Backend API Base:** `http://127.0.0.1:8000`
- **Interactive OpenAPI Docs:** `http://127.0.0.1:8000/docs`
- **Health Check Endpoint:** `http://127.0.0.1:8000/health`

#### **Step 4: Start Next.js Frontend Dashboard**
Open a new terminal window:
```bash
cd CarbonQ/frontend

# Install Node dependencies
npm install

# Launch Next.js development server
npm run dev
```
- **Web Dashboard URL:** `http://localhost:3000` (or `http://localhost:3001` if port 3000 is occupied).

---

### **Option B: One-Command Automated Live HTTP Verification**
To verify end-to-end backend startup, health check, emission calculation, what-if counterfactual simulation, and AI assistant chat over live HTTP:
```bash
python scripts/verify_backend_launch.py
```
*Output Proof:*
```
LAUNCH OK: backend live on 8000/health
calc 200 {'baseline_co2e': 8.129, 'final_hybrid_co2e': 9.325, ...}
whatif 200 2.37 kg saved
chat 200 PASSED
LAUNCH PROOF COMPLETE: all live-HTTP endpoints 200
```

---

### **Option C: Running with Docker Compose**
To launch both frontend and backend in isolated production containers:
```bash
cp .env.example .env
docker compose up --build
```
- **Frontend Container:** `http://localhost:3000`
- **Backend Container:** `http://localhost:8000`

---

## 5. How to Run Tests & Empirical Research Benchmarks

### **0. One-Command Unified Verification Runner (All Gates End-to-End)**
```bash
python scripts/verify_all.py
```
*Executes all 11 enterprise verification gates sequentially (Ruff lint/format, Mypy typing, 180 Pytest tests, 12-stage Critical User Journey, production security guards, PostgreSQL 16 critical path, 22-gate advanced PostgreSQL concurrency & isolation suite, empirical benchmarks A–G, and frontend TypeScript build).*

### **1. Run Full Backend Test Suite (180 Passing Tests — 100% Green)**
```bash
pytest tests/ -v
```
*Validates dimensional normalization, GUM analytical error propagation, Mondrian conformal calibration, OOD detection propagation, property invariants, LLM guardrails, schema-driven activity lifecycle CRUD & immutable audit delta tracking, and direct multi-horizon 7-day forecasting across 180 automated tests.*

### **2. Run 12-Stage Critical User Journey & Fault Injections**
```bash
pytest tests/test_critical_user_journey.py -v
```
*Executes the end-to-end mission-critical path: User Registration $\to$ Activity Ingestion with Normalization $\to$ Factor Provenance Lineage $\to$ Deterministic Baseline Metrology $\to$ ML Residual Thermodynamic Bounding $\to$ Conformal 90% Uncertainty Interval $\to$ Atomic Persistence $\to$ Immutable Receipt $\to$ Deterministic Replay $\to$ Forecast $\to$ Cross-Tenant Isolation $\to$ Fault Injection Resistance (NaN, $\pm\infty$, negative quantities, forged JWTs, concurrent submissions).*

### **3. Run Advanced PostgreSQL 16 Concurrency & Isolation Suite (22 Gates)**
```bash
python scripts/verify_postgres_advanced.py
```
*Spins up real PostgreSQL 16 and executes 22 rigorous enterprise validation gates: multi-tenant registration, cross-tenant 403 authorization denial across receipts, replay, dossiers, provenance, and CRUD; concurrent duplicate idempotency submissions with ThreadPoolExecutor (proves exactly 1 record created via unique constraint); transaction atomicity & rollback; persistence across engine restart; and full Alembic downgrade/upgrade migration lifecycle (006 $\leftrightarrow$ 005).*

### **4. Run Browser E2E Tests (Playwright Chromium — 7/7 Passing)**
```bash
cd frontend
npm run test:e2e
```
*Executes 7 headless browser tests verifying end-to-end functionality across Dashboard, Activity Logging & Audit Trace, 7-Day Forecasting with numeric axes & tooltips, Emissions calculations, What-If sandbox, Empirical Benchmarks, and Factor Catalog.*

### **5. Run Production Security Guards Check**
```bash
python scripts/verify_production.py
```
*Enforces zero arithmetic hallucinations, zero unverified synthetic constants, and strict fail-closed security invariants.*

### **6. Run Complete Empirical Research Benchmarks (Experiments A – G & Ablation)**
```bash
python carbonq/benchmarks/run_all.py
```
*Executes all 7 empirical benchmark experiments and component ablation study, saving structured results to `results/*.csv` and `results/*.json`:*
- **Exp A:** Architecture Comparison (Direct ML vs. Physics-Bounded Hybrid Residual)
- **Exp B:** Missing-Data Reconstruction Across Injected Gaps (MICE, MissForest, Carbon-Weighted Autoencoder)
- **Exp C:** Generalization Split Protocols (Random, Temporal, Participant-Disjoint NSSO Cohorts)
- **Exp D:** Conformal Uncertainty Calibration (Gaussian, Quantile, Pooled CQR, Mondrian CQR)
- **Exp E:** Out-Of-Distribution (OOD) & Covariate Shift Detection Benchmark (In-Dist, Near-OOD, Far-OOD, Hard Anomaly)
- **Exp F:** TreeSHAP Faithfulness & Multi-Sector Pareto Abatement Optimization (P1 Transit, P2 Solar, P3 Diet, P4 Compound Net-Zero)
- **Exp G:** 7-Day Direct Multi-Horizon Forecast Temporal Backtesting across 5,600 forecast points (LightGBM vs. Persistence vs. 7-Day Rolling Mean; 8.88% MAE reduction, 94.96% empirical conformal coverage)
- **Ablation A0–A5:** Component isolation proving marginal value of each architectural layer.

### **7. Run Lint, Format & Static Type Checks (Fail-Closed CI Standard)**
```bash
# Linter (0 errors)
ruff check carbonq scripts tests

# Code format check (100% formatted)
ruff format --check carbonq scripts tests

# Type check
mypy carbonq/core/config.py carbonq/core/calculation_engine.py carbonq/models/cqr_uncertainty.py

# Frontend TypeScript check & build
cd frontend && npx tsc --noEmit && npm run build
```

---

## 6. What Happens Under the Hood: Workflow Execution

When a user submits activities via the web dashboard or REST API:

```
[ User Input Log ]
      │
      ▼
1. Dimensional Normalization
   • Converts km, kWh, kg, items into standard physical base SI units.
      │
      ▼
2. Metrological Deterministic Core (E_base)
   • Matches inputs with certified factor registry (CEA v22.0, ARAI BS-VI, IFCT 2017).
   • Calculates baseline: E_base = Σ A_i · EF_i
   • Computes analytical variance via GUM error propagation: σ_base = √(Σ (A_i · σ_EF_i)^2 + (EF_i · σ_A_i)^2)
      │
      ▼
3. Carbon-Weighted Autoencoder Imputer (if missing values present)
   • Reconstructs missing entries with L_carbon loss prioritizing high-impact activity channels.
      │
      ▼
4. LightGBM Residual Prediction & Thermodynamic Projection Layer
   • Predicts residual R = E_true - E_base based on ambient temperature, traffic congestion, and occupancy.
   • Enforces strict thermodynamic projection: |R_proj| ≤ 0.35 · E_base
   • Calculates final hybrid estimate: E_hat = max(0, E_base + R_proj)
      │
      ▼
5. Mondrian Conformal Quantile Regression (CQR)
   • Generates 90% uncertainty interval [q_05, q_95] with group-conditional finite-sample coverage guarantees.
      │
      ▼
6. Native C++ TreeSHAP Waterfall Attribution
   • Computes exact feature attributions explaining the physical residual adjustment (e.g., +1.19 kg CO₂e due to traffic congestion).
      │
      ▼
7. Contract-Grounded LLM Auditor Verification
   • Validates any textual AI responses against the JSON computation payload with ±0.05 numerical tolerance.
   • Triggers circuit breaker fallback if hallucination or timeout occurs.
```

---

## 7. Interactive Frontend Page Routes

The CarbonQ dashboard (CarbonLab UI) features 10 specialized views:

| Route Path | Module Name | Primary Purpose & Features |
|---|---|---|
| `/` | **Overview** | Executive summary, total gross emissions, PCAF Tier-2 coverage, cohort breakdown, and daily footprint breakdown. |
| `/activities` | **Activities** | Schema-driven activity logger (Transport, Electricity, Food, Waste, Consumables) with live unit conversion, deterministic server calculation preview, interactive ledger table, category filter, modal audit trail, editing with automatic recalculation, and soft delete. |
| `/emissions` | **Emissions & Waterfalls** | Deep breakdown of $E_{\text{base}}$, $\hat{R}_{\text{proj}}$, Mondrian CQR intervals, and interactive TreeSHAP waterfall charts. |
| `/insights` | **Insights & Anomaly Audit** | Outlier detection, temperature efficiency metrics, congestion idling penalties, and high-impact reduction recommendations. |
| `/forecast` | **Forecast & Trends** | 7-Day forward footprint projection powered by `CarbonForecastEngine`, featuring numeric axes ($kg\text{ CO}_2e$ and dates), vertical "TODAY" origin divider, solid observed history line, dashed predicted projection line, 90% CQR conformal shaded ribbon, interactive tooltips, horizon table toggle, and 4 KPI summary cards. |
| `/what-if` | **What-If Sandbox** | Real-time counterfactual simulator (e.g., substituting Petrol Car with Metro Rail) showing instant $\Delta E$ abatement. |
| `/assistant` | **AI Assistant Audit** | Interactive chat assistant backed by AST/Regex zero-math verifier to explain receipt calculations without hallucinations. |
| `/factors` | **Factor Registry** | Interactive catalog of 23 certified statutory emission factors (CEA, ARAI, NIN IFCT, CMU) with provenance citations and SHA-256 hashes. |
| `/research` | **Research Benchmarks** | Live view of empirical research experiments A–G comparing Direct ML vs. Bounded Hybrid architectures. |
| `/settings` | **Settings & Governance** | System settings, data-quality controls, and governance configuration. |

---

## 8. REST API Gateway Reference

| HTTP Method | Route Endpoint | Payload Summary | Description & Enforced Invariant |
|---|---|---|---|
| `POST` | `/api/v1/activities` | `{"user_id": "...", "category": "...", "activity_name": "...", "quantity": ..., "unit": "..."}` | Ingests single activity record, executes deterministic GUM calculation, binds factor provenance, and creates immutable audit log in PostgreSQL. |
| `POST` | `/api/v1/activities/preview` | `{"category": "...", "activity_name": "...", "quantity": ..., "unit": "..."}` | Computes real-time deterministic preview of emissions ($kg\text{ CO}_2e$) and uncertainty without database mutation. |
| `GET` | `/api/v1/activities` | Query params: `user_id`, `category`, `start_date`, `end_date`, `location`, `limit`, `offset` | Fetches filtered, paginated ledger of active activities with statutory factor lineage and audit metadata. |
| `GET` | `/api/v1/activities/{id}` | Path param `id` | Inspects single activity record with complete calculation provenance, factor ID/version/source, and engine version. |
| `PUT` | `/api/v1/activities/{id}` | `{"quantity": ..., "unit": "...", ...}` | Updates activity, triggers deterministic recalculation, records updated timestamp, and persists immutable delta audit log. |
| `DELETE` | `/api/v1/activities/{id}` | Path param `id` | Soft deletes activity record (`is_deleted=True`, `deleted_at=now`), preserves historical audit history, and records deletion in audit trail. |
| `GET` | `/api/v1/activities/{id}/audit` | Path param `id` | Retrieves complete immutable audit history log for an activity record including action types, previous values, and new values. |
| `POST` | `/api/v1/activities/batch` | `{"user_id": "...", "activities": [...], "trip_vectors": [...]}` | Ingests dimensional activity records with automatic normalization; accepts edge-compressed trip vectors as `tier3_sensor_telemetry`. Empty/unknown input is an explicit 422, never a guessed zero. |
| `GET` | `/api/v1/forecast/7-day` | Query params: `user_id`, `start_date` | Generates 7-day multi-horizon carbon forecast ($y_{t+1} \dots y_{t+7}$) with 90% CQR conformal prediction intervals ($lower \le point \le upper$). |
| `GET` | `/api/v1/forecast/evaluation` | None | Retrieves empirical backtest evaluation report across 5,600 forecast points (MAE, RMSE, baseline comparisons, empirical coverage, freshness). |
| `POST` | `/api/v1/emissions/calculate` | `{"user_id": "...", "calculation_date": "YYYY-MM-DD", "context": {"stratum": 1}}` | Executes end-to-end hybrid estimation, GUM error propagation, CQR 90% interval, and TreeSHAP waterfall decomposition. |
| `POST` | `/api/v1/auth/register`, `/login`, `/refresh` | `{"email": "...", "password": "..."}` | Rate-limited JWT registration, login, and active-user token refresh (15-minute expiry). |
| `GET` | `/api/v1/calculations` | Query params: `limit` (1–100), `offset` | Bulk-loaded, tenant-isolated calculation receipts list. |
| `GET` | `/api/v1/calculations/{id}` | Path param `id` | Fetches immutable calculation contract with pinned factor lineages and cryptographic receipt hash. |
| `POST` | `/api/v1/calculations/{id}/replay` | Path param `id` | Deterministic replay engine verifying mathematical reproducibility down to $\Delta = 0.000000\text{ kg}$. |
| `GET`/`POST` | `/api/v1/uncertainty/adaptive`, `/feedback` | `{"observations": [...], "persist": true}` | Inspects and updates online Gibbs & Candès Adaptive Conformal Inference (ACI) per-stratum $\alpha_t^{(k)}$. |
| `GET` | `/api/v1/research/artifacts` | None | Serves measured benchmark JSON artifacts from `results/` with explicit availability flags. |
| `GET` | `/api/v1/operations/metrics` | None | Live operational telemetry via `OperationalMetricsCollector`: dynamic P50/P95/P99 latency percentiles, availability %, replay consistency %, OOD detection counters, database volume, and zero invariant violations. |
| `GET` | `/api/v1/operations/receipts` | None | Fetches chronological calculation receipts. Enforces strict tenant isolation: regular users only view their own receipts; ADMIN/AUDITOR roles view platform receipts. |
| `GET` | `/api/v1/operations/audit-events` | None | Fetches tamper-evident activity and calculation audit trails with tenant isolation and RBAC access control. |
| `POST` | `/api/v1/scenarios/what-if` | `{"calculation_id": "...", "modifications": [...]}` | Counterfactual simulation of lifestyle substitutions ($\Delta E = \sum A_{\text{new}}\text{EF}_{\text{new}} - A_{\text{old}}\text{EF}_{\text{old}}$). |
| `POST` | `/api/v1/assistant/chat` | `{"calculation_id": "...", "user_message": "..."}` | Guardrailed conversational LLM auditor grounded in the immutable contract JSON. |
| `GET` | `/api/v1/audit/provenance/{id}` | Path param `id` | Cryptographic Merkle provenance trail linking calculation to verified regulatory filings. |
| `GET` | `/api/v1/audit/dossier/{batch_id}?format=json\|pdf` | Path param `batch_id` (calculation id, else user id) | Signed ISO 14064-3 assurance dossier: JSON-LD with Merkle proofs, or Section-6 PDF summary. |
| `GET` | `/api/v1/factors` | None | Certified 23-factor registry catalog with versions, citations, uncertainty ratings, and the live marginal grid factor flag. |

---

## 9. Governed Metrological Factor Registry

| Domain | Source Authority | Regulatory Filing / Standard | Version | Reference Factor Value |
|---|---|---|---|---|
| **Electricity** | Central Electricity Authority (CEA) | CO₂ Baseline Database for Indian Power Sector | v22.0 (2024) | `0.7160 kg CO₂e / kWh` |
| **Electricity** | Central Electricity Authority (Combined Margin) | CDM / Scope 2 Combined Margin Baseline | v22.0 (2024) | `0.7420 kg CO₂e / kWh` |
| **Cooking Gas** | Petroleum Planning & Analysis Cell (PPAC) / IPCC | LPG Direct Combustion Lifecycle | 2024.1 | `2.9830 kg CO₂e / kg` |
| **Transport** | Automotive Research Association of India (ARAI) | BS-VI Real Driving Emissions (Compact Petrol) | 2024 Series | `0.1420 kg CO₂e / km` |
| **Transport** | Automotive Research Association of India (ARAI) | BS-VI Real Driving Emissions (SUV Petrol) | 2024 Series | `0.1880 kg CO₂e / km` |
| **Transport** | Automotive Research Association of India (ARAI) | BS-VI Real Driving Emissions (Diesel Sedan) | 2024 Series | `0.1640 kg CO₂e / km` |
| **Transport** | ARAI / CEA Unified Grid Lifecycle | Electric Two-Wheeler (EV 0.032 kWh/km) | 2024 Series | `0.0229 kg CO₂e / km` |
| **Transport** | BMRCL / DMRC Sustainability Reports | Urban Rapid Transit Metro Rail | 2024-Tier2 | `0.0380 kg CO₂e / p-km` |
| **Transport** | ASRTU / MoRTH Fleet Operational Statistics | Urban Diesel Public Transit Bus | 2023-24 | `0.0280 kg CO₂e / p-km` |
| **Diet / Food** | ICMR - National Institute of Nutrition (NIN) | Indian Food Composition Tables (IFCT) | 2017 (Rev 2023) | `1.8500 kg CO₂e / day` (Lacto-Veg) |
| **Diet / Food** | Poore & Nemecek (Science 360:6392) | Cradle-to-plate Food Environmental Impact | 2018.1 | `2.8200 kg CO₂e / day` (Mixed) |
| **Waste** | MoEFCC / IPCC Tier-2 FOD Model | Municipal Solid Waste in Tropical Climates | 2023.1 | `0.5500 kg CO₂e / kg` |
| **Consumables** | Carnegie Mellon University (CMU) | EIO-LCA India Industrial Production Model | 2022.1 | `8.5000 kg CO₂e / item` |

---

## 10. Standards Reference & Technical Documentation

For detailed mathematical formulations, finite-sample conformal metrics, factor governance, and documented engineering limitations, refer to:
- **[docs/methodology.md](docs/methodology.md)**: Accounting boundaries, equations, and uncertainty separation.
- **[docs/factor-governance.md](docs/factor-governance.md)**: Append-only factor schema, review workflows, and rollback policy.
- **[docs/threat-model.md](docs/threat-model.md)**: Security architecture, tenant isolation, and prompt injection controls.
- **[docs/reproducibility.md](docs/reproducibility.md)**: Exact commands to reproduce benchmark tables and receipt replays.
- **[docs/limitations.md](docs/limitations.md)**: Explicit non-claims, synthetic dataset scope, and adapted PCAF disclosures.
- **[docs/AUTOMATION.md](docs/AUTOMATION.md)**: ML drift monitoring and governed retraining automation.
- **[docs/audits/](docs/audits/)**: Historical architecture, gap, ownership, and release-audit records.
- **[MODEL_CARD.md](MODEL_CARD.md)**: Formal machine learning governance card.

---

## 11. Production Roadmap — Completed

All roadmap issues are complete. The completion record lives in
**[docs/archive/ROADMAP_ISSUES_v2_complete.md](docs/archive/ROADMAP_ISSUES_v2_complete.md)**
(index at [docs/archive/](docs/archive/)); new issues use the standardized
templates in [`.github/ISSUE_TEMPLATE/`](.github/ISSUE_TEMPLATE/):

| Issue # | Domain / Component | Title | Status |
|---|---|---|---|
| **#1** | **Metrology / Scope 2** | `feat(metrology): Real-Time Dynamic Regional Grid Emission Factor Ingestion (POSOCO/Grid-India)` | ✅ Done · `carbonq/core/dynamic_grid.py` |
| **#2** | **ML / Uncertainty** | `feat(ml): Continuous Online Mondrian Conformal Calibration for Non-Stationary Fleets` | ✅ Done · `AdaptiveMondrianCalibrator` |
| **#3** | **Assurance / Audit** | `feat(assurance): Automated ISO 14064-3 Third-Party Assurance Audit Trail Exporter` | ✅ Done · `carbonq/assurance/` + `GET /audit/dossier/{batch_id}` |
| **#4** | **Data Engineering** | `feat(telemetry): Edge-Optimized Sensor Ingestion SDK for Low-Power Telematics` | ✅ Done · `carbonq/edge/` + `sdks/edge/` |
| **#5** | **Database & Migrations** | `feat(db): Real PostgreSQL 16 Lifecycle Integration, Alembic Migrations & Persistence Recovery` | ✅ Done · `scripts/verify_postgres.py` (15/15 passing checks) |
| **#6** | **ML Safety & Guardrails** | `feat(ml): Out-Of-Distribution (OOD) 15-D Mahalanobis Detector with Dynamic CQR Dilation` | ✅ Done · `carbonq/models/ood_detector.py` + `004_ood_fields.py` |
| **#7** | **Quality Assurance / E2E** | `test(frontend): Playwright Browser E2E Test Suite for Dashboard, Calculations & Sandbox` | ✅ Done · `frontend/e2e/app.spec.ts` (7/7 passing tests) |
| **#8** | **Scientific Benchmarks** | `feat(benchmarks): Empirical Experiments E (OOD Regimes) & F (TreeSHAP & Pareto Abatement)` | ✅ Done · `carbonq/benchmarks/exp_e_ood.py`, `exp_f_abatement.py` |
| **#9** | **DevOps & Containers** | `ci(docker,ci): Multi-Stage Non-Root Production Dockerfiles & Fail-Closed CI Pipeline` | ✅ Done · `.github/workflows/ci.yml` (Zero `\|\| true`, 100% green) |
| **#10** | **Activity Logging & Lifecycle** | `feat(activities): Schema-Driven Activity CRUD, Deterministic GUM Calculation, Idempotent Writes & Audit Trail` | ✅ Done · `carbonq/api/v1/activities.py`, `005_activity_lifecycle.py` |
| **#11** | **Forecasting Engine & Backtesting** | `feat(forecasting): Direct Multi-Horizon 7-Day Forecast Engine, Conformal Calibration & Exp G Benchmark` | ✅ Done · `carbonq/models/forecast_engine.py`, `exp_g_forecast.py` |


---

## 12. ML Automation & Repository Layout

The ML stack monitors itself. `carbonq/automation/` fuses three independent
signals — per-feature Population Stability Index, a Mahalanobis outlier rate
calibrated on the reference population, and the carbon autoencoder's neural
reconstruction error — into a single `none | watch | retrain` decision. Reports
are written to `results/automation/`; a retrain only runs when the policy says
`retrain`, at most once per 24 hours, and stops with
`manual_review_required` if drift has not improved since the previous retrain.

```bash
make automation-check    # measure drift, write results/automation/latest.json
make automation-retrain  # governed retrain + registry re-registration
```

`GET /api/v1/operations/automation` (ADMIN/AUDITOR) serves the latest report;
`.github/workflows/automation.yml` runs the weekly check. Details:
[docs/AUTOMATION.md](docs/AUTOMATION.md).

### Repository map

| Path | Responsibility |
|---|---|
| `carbonq/api/` | FastAPI gateway: auth, activities, calculations, factors, forecast, assurance, operations |
| `carbonq/core/` | Metrology engine, invariants, factor registry, security, config, metrics |
| `carbonq/models/` | Hybrid residual model, Mondrian/ACI conformal intervals, OOD detector, autoencoder, forecast engine |
| `carbonq/automation/` | Drift detection, decision policy, governed retraining CLI |
| `carbonq/assurance/` | Merkle-tree assurance dossiers |
| `carbonq/assistant/` | Zero-hallucination LLM guardrail |
| `carbonq/benchmarks/` | Reproducible Experiments A–G |
| `frontend/` | Next.js 14 App Router dashboard |
| `scripts/` | Verification gates, model registration, release checks |
| `tests/` | API, security, ML, invariant, and automation suites |
| `docs/` | Methodology, governance, threat model, automation, ADRs |
