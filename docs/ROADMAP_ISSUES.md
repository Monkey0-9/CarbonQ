# CarbonQ: Active Engineering Issues & Enterprise Roadmap

This document catalogs the verified, active engineering enhancement issues designed for CarbonQ's production deployment roadmap. Each issue conforms to enterprise climate tech requirements, ISO 14064-1/3 standards, and rigorous machine learning invariants.

---

### Issue #1: `feat(metrology): Real-Time Dynamic Regional Grid Emission Factor Ingestion (POSOCO / Grid-India)`
- **Category:** Metrology & Scope 2 Energy Accounting
- **Priority:** High
- **Labels:** `enhancement`, `metrology`, `scope-2`

#### Background
Currently, the baseline metrology engine calculates grid electricity footprints using the Central Electricity Authority (CEA) v22.0 annual weighted national average (`0.7160 kg CO₂e / kWh`). While scientifically certified for retrospective corporate reporting, it fails to reflect real-time diurnal grid variations (e.g., peak solar penetration at 12:00 vs. thermal baseload peaking at 20:00).

#### Proposed Architecture
1. **Dynamic Provider Interface (`carbonq/core/dynamic_grid.py`)**:
   Implement a streaming adapter polling regional National Load Despatch Centre (NLDC / POSOCO) 15-minute dispatch telemetry.
2. **Marginal Carbon Intensity Calculation**:
   Compute real-time marginal emissions factor:
   $$\text{EF}_{\text{grid}}(t) = \frac{\sum_g P_g(t) \cdot \text{EF}_g}{\sum_g P_g(t)}$$
3. **Telemetry Dropout Fallback**:
   If SCADA polling fails or latency exceeds $1.5\text{s}$, automatically fall back to the certified CEA v22.0 static registry with an explicit provenance flag.

#### Acceptance Criteria
- [ ] Implement `DynamicGridFactorProvider` with in-memory TTL caching.
- [ ] Add unit tests verifying analytical GUM uncertainty propagation with dynamic factor inputs.
- [ ] Surface live marginal factor flag in `/api/v1/factors` registry endpoint.

---

### Issue #2: `feat(ml): Continuous Online Mondrian Conformal Calibration for Non-Stationary Fleets`
- **Category:** Applied Machine Learning & Uncertainty Quantification
- **Priority:** Medium-High
- **Labels:** `ml-systems`, `conformal-prediction`, `uncertainty`

#### Background
Currently, dual-pinball quantile regressors ($q=0.05, 0.95$) and Mondrian nonconformity scores are calibrated in batch mode over a held-out calibration partition (delivering **89.1%** empirical PICP across NSSO demographic cohorts). For longitudinal enterprise fleet deployments, seasonal temperature and route shifts can induce non-exchangeability over time.

#### Proposed Architecture
1. **Adaptive Split Conformal Predictor (ACI / Online Mondrian)**:
   Implement Gibbs & Candès Adaptive Conformal Inference (ACI) updating per-stratum quantile thresholds dynamically:
   $$\alpha_{t+1}^{(k)} = \alpha_t^{(k)} + \gamma (\alpha - \text{err}_t^{(k)})$$
   where $\text{err}_t^{(k)} = \mathbb{I}(y_t \notin \mathcal{C}_t(x_t))$.
2. **Step Size Governance**:
   Constrain step size parameter $\gamma \in [0.005, 0.02]$ to prevent wild interval oscillations during anomalous traffic shocks.

#### Acceptance Criteria
- [ ] Implement `AdaptiveMondrianCalibrator` class in `carbonq/models/cqr_uncertainty.py`.
- [ ] Add rolling coverage drift tests verifying coverage recovers to $1 - \alpha$ after synthetic distribution shift.
- [ ] Preserve deterministic serializability to disk (`.save()` and `.load()`).

---

### Issue #3: `feat(assurance): Automated ISO 14064-3 Third-Party Assurance Audit Trail Exporter`
- **Category:** Enterprise ESG Compliance & Cryptographic Provenance
- **Priority:** High
- **Labels:** `compliance`, `iso-14064`, `cryptography`

#### Background
Corporate sustainability disclosures require independent third-party limited or reasonable assurance pursuant to **ISO 14064-3** and **ISAE 3410**. While CarbonQ generates SHA-256 calculation contract hashes, assurance providers require signed, immutable audit bundles with full factor lineage.

#### Proposed Architecture
1. **Cryptographic Merkle Tree Bundler**:
   Aggregate all daily activity records, raw meter readings, and model residual adjustments into a signed Merkle tree root.
2. **Standardized Audit Report Generator**:
   Generate an exportable PDF/JSON-LD compliance dossier containing:
   - Factor lineage and official Gazette citations.
   - Analytical GUM error propagation calculations ($\pm \sigma_{\text{base}}$).
   - AST guardrail verification logs proving zero unverified numeric fabrications.

#### Acceptance Criteria
- [ ] Implement `GET /api/v1/audit/dossier/{batch_id}` returning signed JSON-LD and cryptographic Merkle proof.
- [ ] Export PDF summary conforming to ISO 14064-3 Section 6 disclosure requirements.
- [ ] Add test validating SHA-256 tamper-evident integrity checks.

---

### Issue #4: `feat(telemetry): Edge-Optimized Sensor Ingestion SDK for Low-Power Telematics`
- **Category:** Data Engineering & IoT Mobility
- **Priority:** Medium
- **Labels:** `iot`, `telemetry`, `data-pipeline`

#### Background
High-frequency GPS and vehicle OBD-II log streaming consumes battery and network bandwidth on mobile devices. Currently, raw logs are sent directly to `/api/v1/activities/batch`.

#### Proposed Architecture
1. **Edge Normalization & Dead-Reckoning Filter**:
   Implement lightweight client-side Kalman/dead-reckoning filter compressing high-frequency location pings into discrete trip vectors (`km`, average velocity, idling duration).
2. **Local Missingness Mask Generation**:
   Flag intermittent cellular tunnel dropouts directly on the device, formatting input matrices for the **Carbon-Weighted Autoencoder Imputer**.

#### Acceptance Criteria
- [ ] Lightweight TypeScript / Python client adapter with offline SQLite buffering.
- [ ] Batch compression reducing payload network transfer by $\ge 65\%$.
- [ ] Comprehensive unit tests verifying zero data loss during simulated network disconnects.
