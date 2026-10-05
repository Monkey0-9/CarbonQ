# CarbonQ Dependency Graph & Execution Call-Topology

**Document Version:** 1.0.0  
**Status:** ARCHITECTURAL SPECIFICATION  
**Last Updated:** 2026-10-05  
**Auditor:** Agent 0 (Architecture Auditor)  

---

## 1. End-to-End System Topology & Dataflow

The diagram below illustrates the end-to-end dataflow through CarbonQ, from client ingestion to persistence, assurance dossier generation, and response delivery.

```mermaid
flowchart TD
    subgraph ClientLayer ["Client & Ingestion Layer"]
        UI[Next.js 14 Web Dashboard]
        SDK[Edge TypeScript SDK]
        CLI[CarbonQ CLI / Developer Tools]
    end

    subgraph APIGateway ["API Gateway (carbonq/api/)"]
        AuthMid[Auth & Tenant Middleware]
        RateLim[Rate Limiter - Slowapi]
        Router[API v1 Router]
    end

    subgraph CanonicalPipeline ["Canonical Calculation Engine (carbonq/core/calculation_engine.py)"]
        V1[Stage 1: Input Validation]
        N2[Stage 2: Physical Normalization]
        R3[Stage 3: Certified Factor Resolution]
        B4[Stage 4: Deterministic Metrology Baseline]
        F5[Stage 5: 15-D Feature Vectorization]
        M6[Stage 6: ML Residual Prediction]
        P7[Stage 7: Physical Invariant Clamp - 35%]
        C8[Stage 8: Mondrian CQR Conformal Bounds]
        S9[Stage 9: TreeSHAP Feature Attribution]
        H10[Stage 10: Merkle Root & Hash Assembly]
    end

    subgraph DataRegistryStore ["Data & Metrological Foundation"]
        FacDB[(Certified Factor Registry: 21 JSON Factors)]
        GridSvc[Dynamic Indian Grid Provider CEA v22]
        ModelCkpt[(Model Weights: LGBM / CQR / Autoencoder)]
    end

    subgraph PersistenceAssurance ["Persistence & Assurance Layer"]
        DB[(PostgreSQL 16 / SQLite Repository)]
        AuditLog[(Append-Only Audit Ledger)]
        PDFGen[ISO 14064-3 ReportLab Dossier Engine]
    end

    UI --> AuthMid
    SDK --> AuthMid
    CLI --> AuthMid

    AuthMid --> RateLim
    RateLim --> Router
    Router --> V1

    V1 --> N2
    N2 --> R3
    FacDB --> R3
    GridSvc --> R3

    R3 --> B4
    B4 --> F5
    F5 --> M6
    ModelCkpt --> M6
    ModelCkpt --> C8
    ModelCkpt --> S9

    M6 --> P7
    B4 -.-> P7
    P7 --> C8
    P7 --> S9

    C8 --> H10
    S9 --> H10
    B4 --> H10

    H10 --> DB
    H10 --> AuditLog
    AuditLog --> PDFGen

    H10 --> Router
    Router --> UI
    PDFGen --> UI
```

---

## 2. Canonical Calculation Engine Call Graph

Inside `run_calculation()` in `carbonq/core/calculation_engine.py`, the call hierarchy is strictly linear and functional:

```
run_calculation(user_id, calculation_date, activities, context, region, db)
 │
 ├── 1. validate_inputs(activities)
 │      └── Assert: required fields present, quantity >= 0, quantity is finite
 │
 ├── 2. calculate_baseline(clean_activities)  [carbonq/core/metrology_engine.py]
 │      ├── normalize_quantity(activity)      [carbonq/core/normalization.py]
 │      ├── registry.lookup(category, type)    [carbonq/core/registry.py]
 │      ├── E_base = ∑ (norm_q_i × ef_i)
 │      └── σ_base = √(∑ norm_q_i² × σ_ef_i²)  (GUM Analytical Uncertainty)
 │
 ├── 3. extract_features(base_items, context, calc_dt)
 │      └── Vectorize: [km_car, km_metro, km_2w, kwh, food, waste, goods,
 │                      temp, CDD, temp_dev, congestion, occupants,
 │                      sin_dow, cos_dow, E_base] -> X ∈ ℝ^{1×15}
 │
 ├── 4. get_models()  [Lazy-load / Cache]
 │      ├── HybridResidualEngine.load("hybrid_residual_lgb.pkl")
 │      ├── ConformalQuantileCalibrator.load("cqr_calibrator.pkl")
 │      └── TreeShapResidualExplainer(model, feature_cols)
 │
 ├── 5. ML Residual & Physical Clamping
 │      ├── raw_residual = hybrid_engine.predict_residual(X)[0]
 │      └── E_hybrid, r_applied = compute_hybrid_emission(E_base, raw_residual, delta=0.35)
 │          [carbonq/core/invariants.py: clamp(r, -0.35*E_base, +0.35*E_base)]
 │
 ├── 6. Conformal Interval Estimation (Mondrian CQR)
 │      └── lower_b, upper_b = cqr_engine.predict_interval(X, [E_base], groups=[stratum])
 │
 ├── 7. SHAP Feature Attribution
 │      └── shap_drivers = shap_explainer.explain_instance(X, top_k=3)
 │
 ├── 8. Contract Assembly & Cryptographic Hashing
 │      ├── input_hash = sha256_of({activities, date, region})
 │      ├── factor_hash = registry.registry_hash
 │      ├── model_hash = "hybrid-lgbm-residual:v1.3.0"
 │      └── computation_hash = sha256_of(contract_content)
 │
 └── 9. Persistence (Optional if db provided)
        ├── repo.save_computation_contract(contract)
        └── repo.log_audit_event(calculation_id, computation_hash, user_id)
```

---

## 3. Inter-Module Import Rules & Boundary Constraints

To maintain modularity and prevent circular dependencies or architectural rot, the following import rules are enforced by static analysis and code reviews:

```mermaid
graph TD
    API["carbonq.api"] --> Core["carbonq.core"]
    API --> Schemas["carbonq.schemas"]
    API --> DB["carbonq.db"]
    API --> Assurance["carbonq.assurance"]
    API --> Assistant["carbonq.assistant"]

    Core --> Schemas
    Core --> Models["carbonq.models"]
    Core --> DataEngine["carbonq.data_engine"]

    Models --> Schemas

    Assurance --> Schemas
    Assurance --> Core

    Assistant --> Schemas
    Assistant --> Core

    DB --> Schemas
```

### 3.1 Strict Prohibition Rules
1. **`carbonq.core` MUST NEVER import `carbonq.api`:** Core computation logic must be completely decoupled from HTTP, web frameworks, and FastAPI routes.
2. **`carbonq.models` MUST NEVER import `carbonq.db`:** Machine learning models and calibrators operate solely on NumPy tensors and Pandas DataFrames; they have zero database awareness.
3. **`carbonq.schemas` MUST BE LEAF-LEVEL:** Schemas define pure Pydantic v2 data transfer objects and calculation contracts; they must never import `core`, `api`, or `db`.
4. **No Direct Model Access by API Routes:** API routes (e.g. `emissions.py`, `scenarios.py`) must call `run_calculation()` in `carbonq.core.calculation_engine` rather than invoking `HybridResidualEngine` or `ConformalQuantileCalibrator` directly.

---

## 4. Data & Artifact Generation Pipeline

The following flow details how raw factors and synthetic/real datasets are transformed into trained model checkpoints, certified registries, and production evaluation artifacts:

```
[Raw Factors: data/factors/*.json]
        │
        ▼
[Factor Registry: carbonq/core/registry.py] ───► Compute SHA-256 factor_hash
                                                        │
[Synthetic Generator: carbonq/data_engine/]             │
        │                                               │
        ▼                                               │
[Dataset: data/synthetic/longitudinal_population.parquet]│
        │                                               │
        ├── Participant-Disjoint Split (80/10/10)        │
        │   ├── Train Set (800 personas)                │
        │   ├── Calibration Set (100 personas)          │
        │   └── Test Set (100 personas)                 │
        │                                               │
        ▼                                               │
[Training Pipeline: carbonq/train.py]                   │
        │                                               │
        ├── 1. Train LightGBM Residual Model            │
        │      └── Output: data/checkpoints/hybrid_residual_lgb.pkl
        │                                               │
        ├── 2. Calibrate Mondrian CQR Calibrator        │
        │      └── Output: data/checkpoints/cqr_calibrator.pkl
        │                                               │
        └── 3. Train Carbon Autoencoder                 │
               └── Output: data/checkpoints/carbon_autoencoder.pt
                                                        │
                                                        ▼
[Production Runtime: carbonq/core/calculation_engine.py]
        │
        ▼
[Evaluation & Artifacts: scripts/reproduce.py]
        ├── artifacts/metrics.json (PICP, MPIW, Winkler, SHA-256 Hashes)
        └── artifacts/evaluation.md (Human-Readable Scientific Report)
```

---

## 5. Verification & Testing Dependency Hierarchy

The testing pyramid is organized into 5 progressive verification layers:

```
▲ Layer 4: End-to-End System Tests
│   └── test_api_endpoints.py, test_demo_backend_today.py
│
├── Layer 3: Security & Cryptographic Isolation Tests
│   └── test_api_security.py, test_audit_dossier.py
│
├── Layer 2: Statistical, Conformal & ML Tests
│   └── test_adaptive_conformal.py, test_conformal.py, test_shap.py
│
├── Layer 1: Pipeline & Property Invariant Tests
│   └── test_conformal_and_wiring.py, test_property_invariants.py, test_invariants.py
│
▼ Layer 0: Core Metrology & Unit Tests
    └── test_metrology_invariants.py, test_dynamic_grid.py, test_golden_fixture.py
```

- **Execution Rule:** If any Layer 0 or Layer 1 test fails, all downstream layer executions are invalid and halted immediately.
