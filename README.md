# CarbonQ v1.3: Explainable Hybrid ML for Auditable Carbon Accounting

[![Reference: GHG Protocol](https://img.shields.io/badge/Reference-GHG_Protocol_Scope_3-10b981.svg)](docs/methodology.md)
[![Framework: ISO 14064-1 & Adapted PCAF](https://img.shields.io/badge/Framework-ISO_14064--1_|_Adapted_PCAF-38bdf8.svg)](docs/limitations.md)
[![CI Tests: 194 Passing](https://img.shields.io/badge/CI_Tests-194_Passing-brightgreen.svg)](tests/)
[![Enterprise Gates: 12/12](https://img.shields.io/badge/Verification_Gates-12%2F12-brightgreen.svg)](scripts/verify_all.py)
[![Critical User Journey: 12 Stages](https://img.shields.io/badge/CUJ-12_Stages_Passing-brightgreen.svg)](tests/test_critical_user_journey.py)
[![Browser E2E: Playwright](https://img.shields.io/badge/Browser_E2E-Playwright_7%2F7-brightgreen.svg)](frontend/e2e/app.spec.ts)
[![Database: PostgreSQL 16 (22 Gates)](https://img.shields.io/badge/Database-PostgreSQL_16_(22_Gates)-blue.svg)](scripts/verify_postgres_advanced.py)
[![Security: Multi-Tenant RBAC](https://img.shields.io/badge/Security-Multi--Tenant_RBAC-blueviolet.svg)](carbonq/core/security.py)
[![7-Day Forecast: 94.98% PICP](https://img.shields.io/badge/7--Day_Forecast-94.98%25_PICP_|_10.21%25_vs_Persistence-059669.svg)](results/forecast_evaluation.json)
[![Architecture: Bounded Hybrid ML](https://img.shields.io/badge/Architecture-Bounded_Hybrid_ML-6366f1.svg)](carbonq/)
[![Uncertainty: Mondrian CQR + ACI](https://img.shields.io/badge/Uncertainty-Mondrian_CQR_%2B_ACI-8b5cf6.svg)](carbonq/models/cqr_uncertainty.py)
[![OOD Detection: Mahalanobis Gated](https://img.shields.io/badge/OOD_Detection-Mahalanobis_Gated-purple.svg)](carbonq/models/ood_detector.py)
[![Attribution: TreeSHAP](https://img.shields.io/badge/Explainability-C%2B%2B_TreeSHAP-06b6d4.svg)](carbonq/models/shap_explainer.py)
[![Safety: Contract-Grounded Verifier](https://img.shields.io/badge/Safety-Contract--Grounded_Verifier-f59e0b.svg)](carbonq/assistant/)
[![Assurance: ISO 14064-3 Dossier](https://img.shields.io/badge/Assurance-Merkle_Dossier_Exporter-0ea5e9.svg)](carbonq/assurance/)

> **Physics-First, Bounded Hybrid Carbon Accounting**
> CarbonQ is an open-source reference implementation engineered with reference to GHG Protocol Scope 3 and ISO 14064-1 principles. It anchors every footprint on deterministic statutory metrology, bounds ML operational adjustments to $\pm 35\%$, quantifies uncertainty with Mondrian Conformalized Quantile Regression (CQR) + online Adaptive Conformal Inference (ACI), and verifies natural-language audit explanations against signed JSON calculation contracts.

---

## 1. Why CarbonQ?

Traditional carbon accounting breaks in two opposite directions:

1. **Static Spreadsheets (Too Coarse):** Standard calculators apply a single static factor (e.g., `0.142 kg CO₂e/km` for a compact petrol car) whether you cruise on an open highway or crawl for two hours in 41°C bumper-to-bumper traffic with AC at maximum.
2. **Unconstrained AI (Un-auditable):** Pure black-box neural networks can hallucinate impossible values, drift wildly out of distribution, or predict **negative emissions**—none of which survive a financial or ESG audit.

### The Core Hybrid Equation

$$\hat{E} = \max\Big(0,\; E_{\text{base}} + \hat{R}_{\text{proj}}\Big), \qquad \left|\hat{R}_{\text{proj}}\right| \le 0.35\, E_{\text{base}}$$

| Term | Role | Plain-English Meaning |
|---|---|---|
| **$E_{\text{base}}$** | Metrological Baseline | Deterministic sum $\sum A_i \cdot \text{EF}_i$ from certified static catalogs (CEA v22.0, ARAI BS-VI, IFCT 2017, MoEFCC/IPCC) with GUM analytical error propagation. |
| **$\hat{R}_{\text{proj}}$** | Bounded ML Residual | LightGBM adjustment for operational context (traffic congestion, ambient temperature, occupancy, day-of-week), clamped strictly to $\pm 35\%$ of $E_{\text{base}}$. |
| **$\max(0, \dots)$** | Non-Negativity Floor | Enforces conservation of mass: gross activity emissions can never be negative. |
| **$[q_{05}, q_{95}]$** | Mondrian CQR + ACI | Distribution-free 90% prediction intervals calibrated per demographic stratum and adapted online under distribution shift. |
| **TreeSHAP** | Exact Attribution | Native C++ Shapley decomposition of $\hat{R}_{\text{proj}}$ into physical $\text{kg CO}_2\text{e}$ drivers. |
| **Merkle Dossier** | Cryptographic Audit | RFC 6962 SHA-256 Merkle proofs + Section-6 PDF export (`GET /api/v1/audit/dossier/{batch_id}`). |

---

## 2. 60-Second Quickstart

**Prerequisites:** Python `3.11`–`3.12` + Node.js `18+` (for local), **or** Docker Desktop (for containers).

### Option A: 1-Click / 1-Command Setup (Recommended)

Automatically creates `.env` (SQLite), installs missing packages, seeds `carbonq.db`, trains & registers ML/neural models with live global data, and launches both Backend (`:8000`) & CarbonLab Frontend (`:3000`):

```bash
# Windows (or double-click start.bat)
.\start.bat

# macOS / Linux
./start.sh

# Cross-platform Python / Make
python scripts/setup_and_run.py
# or: make quickstart
```

### Option B: Zero-Config Docker Compose (PostgreSQL 16 + Backend + CarbonLab)

```bash
# Windows (or double-click start-docker.bat)
.\start-docker.bat

# Any OS CLI
docker compose up --build

# Include optional local Ollama AI container:
docker compose --profile ai up --build
```

Open `http://localhost:3000` (CarbonLab UI) and `http://localhost:8000/docs` (FastAPI Swagger).

### Option C: Manual Local Development

```bash
git clone https://github.com/Monkey0-9/CarbonQ.git
cd CarbonQ

python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux / macOS:      source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

cp .env.example .env
python scripts/seed.py
python scripts/train.py --live --personas 500 --days 180
python scripts/register_model.py
python -m uvicorn carbonq.api.main:app --host 127.0.0.1 --port 8000 --reload
```

In a second terminal, launch the **CarbonLab** Next.js 14 dashboard:

```bash
cd frontend
npm install
npm run dev
```

---

## 2.1 Global Live & Historical Data + Automated Retraining

`carbonq/data_engine/live_sources.py` aggregates real-world government, institutional, and open-source feeds with fail-closed local caching (`data/external/live_cache/`):

- **Open-Meteo Weather API:** Historical & live daily temperatures across 13 cities (India, China, UK, US) + region-aware inference weather (`live_weather=true`).
- **UK National Grid ESO / NESO API:** Live + 61-day historical half-hourly grid carbon intensity and generation mix.
- **World Bank Open Data & OWID / Ember Energy:** Multi-country grid carbon intensity and electricity baselines (`IND`, `CHN`, `GBR`, `USA`, `WLD`).
- **Government Empirical & Factor Registries:** UK DESNZ 2023, US EPA 2024, CEA v22.0, ARAI BS-VI 2024, IFCT 2017, MoEFCC/IPCC Tier-2, plus live `carbonq.db` user activities.
- **Regional Grid API:** `GET /api/v1/factors?region=IN-NAT|CN|US|GB|EU|JP|AU|BR|GLOBAL` and `POST /api/v1/emissions/calculate` (`region` + `live_weather`).
- **Automated Drift & Retraining:** `python -m carbonq.automation --check` / `--retrain` monitors PSI drift, Mahalanobis outliers, and PyTorch autoencoder reconstruction MAE.

---

## 3. System Architecture & Data Flow

```mermaid
flowchart TD
    subgraph Frontend ["CarbonLab UI — Next.js 14 (frontend/)"]
        UI["11 App Router Views (Overview, Activities, Emissions, Forecast, What-If, Assistant, Factors, Research, Insights, Settings, Login)"]
    end

    subgraph Gateway ["FastAPI REST Gateway (carbonq/api/)"]
        API["/api/v1/* (Auth, Activities, Emissions, Calculations, Forecast, Scenarios, Uncertainty, Audit, Operations)"]
    end

    subgraph Engine ["Physics-Bounded ML Core (carbonq/core/ & carbonq/models/)"]
        Norm["1. Unit Normalization & Validation"] --> Metrology["2. Metrology Core: E_base = Σ A_i · EF_i + GUM σ"]
        Metrology --> OOD["3. Mahalanobis OOD Screening (Global + Per-Stratum)"]
        OOD --> CWAE["4. Carbon-Weighted Autoencoder (Advisory Completeness Only)"]
        OOD --> LGB["5. LightGBM Residual -> Clamp ±0.35·E_base -> E_hat ≥ 0"]
        LGB --> SHAP["6. C++ TreeSHAP Waterfall"]
        LGB --> CQR["7. Mondrian CQR + Online ACI [q05, q95]"]
    end

    subgraph Assurance ["Zero-Hallucination Guardrail & Ledger"]
        API --> Assistant["Ollama LLM / Circuit Breaker"]
        Assistant --> Verifier["AST/Regex + Key-Value Verifier (±0.05)"]
        Engine --> DB["PostgreSQL 16 / SQLite + Alembic + RFC 6962 Merkle Dossier"]
    end

    UI --> API --> Engine
```

> **Strict Accounting Boundary:** The Carbon-Weighted Autoencoder (`carbonq/models/imputation_service.py`) produces **advisory data-completeness disclosures only** (`data_completeness`). Reconstructed channels are never added to `baseline_co2e` or `final_hybrid_co2e`, and are automatically suppressed on `FAR_OOD` inputs.

---

## 4. Verified Benchmarks & Limitations

All benchmark figures below are measured by `python carbonq/benchmarks/run_all.py` and stored in [`results/`](results/). See **[docs/limitations.md](docs/limitations.md)** for dataset scope (synthetic cohort of 45,000 instances / 250 personas, plus UK DESNZ 2023 external validation) and explicit non-claims.

### Architecture Comparison (`results/models.json`)

| Architecture Variant | Loss / Formulation | Test MAE (kg CO₂e) | Test RMSE | OOD $\Delta$ MAE |
|---|---|---:|---:|---:|
| Deterministic Base ($E_{\text{base}}$) | Pure Metrology | `1.119` | `1.574` | `±0.0%` (Anchor) |
| OLS Linear Regression | Direct $w^T X$ | `0.361` | `0.492` | `+48.2%` (Severe) |
| Random Forest ($B=150$) | Direct $\frac{1}{B}\sum T_b(X)$ | `0.206` | `0.304` | `+34.5%` |
| Direct LightGBM | Direct Gradient Boosting | `0.642` | `1.091` | `+28.1%` |
| Direct XGBoost | Direct Gradient Boosting | `0.578` | `1.163` | `+26.4%` |
| **Hybrid Residual (CarbonQ)** | **$E_{\text{base}} + \text{clip}(\hat{R}, \pm 0.35 E_{\text{base}})$** | **`0.304`** | **`0.564`** | **`+7.1%` (Stable)** |

### Conformal Uncertainty Calibration (`results/uncertainty.json`, Target: `90.0%`)

| Uncertainty Method | Empirical Coverage (PICP) | Mean Width (MPIW) | Winkler Score |
|---|---:|---:|---:|
| Analytical Gaussian ($\pm 1.645\sigma$) | `76.5%` (Under-covers) | `3.36 kg` | `8.58` |
| Quantile Regression (Uncalibrated) | `84.3%` (Under-covers) | `1.07 kg` | `1.94` |
| Conformalized Quantile (CQR, pooled) | `84.2%` (Under-covers) | `1.07 kg` | `1.94` |
| **Mondrian CQR (CarbonQ)** | **`89.1%` (Calibrated)** | **`1.32 kg`** | **`1.75`** |

### 7-Day Multi-Horizon Forecast (`results/forecast_evaluation.json`, 5,600 samples) & External Validation (`results/external_validation.json`)

- **7-Day Forecast (`CarbonForecastEngine`):** MAE `1.4503 kg` (`10.21%` reduction vs. persistence baseline `1.6152 kg`; rolling 7-day mean baseline is `1.3802 kg`), RMSE `2.0843 kg`, empirical conformal coverage **`94.98%`** (nominal `90.0%`).
- **UK DESNZ 2023 External Validation ($n=20$):** MAE `1.2334 kg`, RMSE `1.4518 kg`, MAPE `18.47%` (`validated_reproducible`).

---

## 5. Testing, Linting & Verification Commands

| Check | Command | Scope |
|---|---|---|
| **Full 12-Gate Suite** | `python scripts/verify_all.py` | Ruff, Mypy, Pytest, CUJ, Security Guards, P0 Gates, Postgres (15 + 22 gates), Benchmarks A–G, Frontend `tsc` + `build` |
| **Backend Tests** | `pytest tests/ -v` | 194 tests (unit, API, security/RBAC, ML, conformal, guardrails, Hypothesis property invariants) |
| **12-Stage CUJ** | `pytest tests/test_critical_user_journey.py -v` | End-to-end calculation, replay, tenant isolation, fault injection |
| **Lint & Format** | `ruff check carbonq scripts tests && ruff format --check carbonq scripts tests` | Zero lint or formatting drift |
| **Type Check** | `mypy carbonq/core/config.py carbonq/core/calculation_engine.py carbonq/models/cqr_uncertainty.py` | Core & CQR static typing |
| **PostgreSQL 16 (22 Gates)** | `python scripts/verify_postgres_advanced.py` | Concurrency, idempotency, transaction atomicity, Alembic `006 ↔ 005` |
| **Benchmarks (Exps A–G)** | `python carbonq/benchmarks/run_all.py` | Regenerates `results/*.csv` and `results/*.json` |
| **Frontend Checks & E2E** | `cd frontend && npm run typecheck && npm run build && npm run test:e2e` | TypeScript check, Next.js build, 7 Playwright E2E tests |
| **ML Drift & Retrain** | `make automation-check` / `make automation-retrain` | PSI + Mahalanobis + autoencoder drift check & governed retrain |

---

## 6. Frontend Routes (`frontend/app/`) & REST API (`/api/v1`)

### CarbonLab UI (11 App Router Views)

| Route | Purpose |
|---|---|
| `/` | Overview: gross emissions, cohort metrics, daily breakdown |
| `/activities` | Activity logger (Transport, Electricity, Food, Waste, Consumables), live `/preview`, audit modal, edit/soft-delete |
| `/emissions` | $E_{\text{base}}$, $\hat{R}_{\text{proj}}$, Mondrian CQR intervals, TreeSHAP waterfall |
| `/forecast` | 7-day forward projection with 90% conformal ribbon and horizon table |
| `/what-if` | Counterfactual substitution simulator ($\Delta E$ abatement) |
| `/assistant` | Contract-grounded audit chat assistant |
| `/factors` | Certified 23-factor registry with citations, uncertainty, and live marginal grid factor |
| `/research` | Measured benchmark results from `results/*.json` |
| `/insights` | Anomaly triage, congestion/thermal penalties, Pareto recommendations |
| `/settings` | Profile region, data-quality, and governance settings |
| `/login` | JWT authentication (register / sign-in) |

### Core REST API Endpoints

| Method | Endpoint | Key Parameters / Payload | Purpose |
|---|---|---|---|
| `GET` | `/health`, `/health/live`, `/health/ready` | — | Liveness/readiness, DB, model artifact SHA-256 integrity, Ollama status |
| `POST` | `/api/v1/auth/register`, `/login`, `/refresh` | `email`, `password`, `home_region` | Rate-limited JWT auth (15-min expiry) |
| `GET`/`PATCH` | `/api/v1/auth/me` | `home_region` | Current authenticated user profile |
| `POST` | `/api/v1/activities`, `/activities/preview` | `category`, `activity_type`, `quantity`, `unit` | Deterministic GUM activity ingestion & non-persisting preview |
| `POST` | `/api/v1/activities/batch` | `activities`, `trip_vectors` (`mode`, `km`, `avg_velocity_kmh`, `idle_minutes`) | Batch normalization & `tier3_sensor_telemetry` ingestion |
| `GET`/`PUT`/`DELETE` | `/api/v1/activities`, `/activities/{id}`, `/{id}/audit` | `start_date`, `end_date`, `category`, `limit`, `offset` | Filtered ledger, recalculating updates, soft delete, audit trail |
| `POST` | `/api/v1/emissions/calculate` | `calculation_date`, `activities` or DB lookup, `context` (`stratum`, etc.) | Full hybrid pipeline + contract persistence |
| `GET`/`POST` | `/api/v1/calculations`, `/{id}`, `/{id}/replay` | `limit`, `offset` | Tenant-isolated receipts & bit-exact replay verification |
| `GET` | `/api/v1/forecast/7-day`, `/forecast/evaluation` | `horizon_days` (1–14), `reference_date` | 7-day conformal forecast & backtest report |
| `POST` | `/api/v1/scenarios/what-if`, `/compound-interventions`, `/recommendations` | `calculation_id` / `baseline_co2e`, `modifications` | Deterministic counterfactual $\Delta E$ & Pareto abatement plan |
| `GET`/`POST` | `/api/v1/uncertainty/adaptive`, `/feedback` | `observations`, `persist` | Inspect & update online ACI per-stratum $\alpha_t$ (`POST` requires `ADMIN`/`RESEARCHER`) |
| `POST` | `/api/v1/assistant/chat` | `calculation_id` / `contract`, `user_message` | Guardrailed Ollama auditor with deterministic fallback |
| `GET` | `/api/v1/audit/provenance/{id}`, `/dossier/{batch_id}` | `format=json\|pdf` | Provenance ledger & signed ISO 14064-3 Merkle dossier |
| `GET` | `/api/v1/factors`, `/research/artifacts` | — | 23-factor catalog + benchmark JSON artifacts |
| `GET` | `/api/v1/operations/metrics`, `/receipts`, `/audit-events`, `/automation` | `limit` | SLO metrics, tenant-isolated receipts/audits, drift report |

---

## 7. Repository Map & Documentation

| Path | Responsibility |
|---|---|
| `carbonq/api/` | FastAPI gateway, middleware, rate limiting, and `/api/v1/*` routers |
| `carbonq/core/` | Metrology engine, invariants, normalization, factor registry, security, config, ACI state, dynamic grid |
| `carbonq/models/` | Hybrid LightGBM residual, Mondrian CQR + ACI, Mahalanobis OOD, TreeSHAP, Carbon-Weighted Autoencoder, Stratum MLP, Forecast engine |
| `carbonq/edge/` | GPS ping dead-reckoning trip vectorizer & telematics regime extractor |
| `carbonq/assistant/` | Ollama client, semantic/numerical guardrail verifier, deterministic circuit breaker |
| `carbonq/assurance/` | RFC 6962 Merkle dossier builder & ReportLab PDF exporter |
| `carbonq/automation/` | PSI/OOD/reconstruction drift detector & governed retraining CLI |
| `carbonq/benchmarks/` | Reproducible Experiments A–G & ablations |
| `frontend/` | Next.js 14 App Router dashboard + Playwright E2E suite |
| `migrations/` | Alembic PostgreSQL 16 migrations (`001`–`006`) |
| `scripts/` | 12-gate verification runner, model registration, DB/production checks |
| `tests/` | 194 automated tests (API, security, ML, invariants, CUJ) |
| `docs/` | [Methodology](docs/methodology.md), [Factor Governance](docs/factor-governance.md), [Threat Model](docs/threat-model.md), [Reproducibility](docs/reproducibility.md), [Limitations](docs/limitations.md), [Automation](docs/AUTOMATION.md), [ADRs](docs/adr/) |

---

## 8. Contributing & Governance

- See **[CONTRIBUTING.md](CONTRIBUTING.md)** for setup, coding invariants, and PR checks.
- See **[SECURITY.md](SECURITY.md)** for vulnerability reporting and **[MODEL_CARD.md](MODEL_CARD.md)** / **[DATASET_CARD.md](DATASET_CARD.md)** for model and data governance.
- License: **[LICENSE](LICENSE)**.
