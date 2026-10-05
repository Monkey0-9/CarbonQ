# CarbonQ: Engineering Issues & Enterprise Roadmap — v2 (COMPLETE)

All roadmap issues are implemented, tested, and green. This document is the
locked completion record: each issue lists where it lives and how it is proven.

---

### Issue #1: `feat(metrology): Real-Time Dynamic Regional Grid Emission Factor Ingestion (POSOCO / Grid-India)` — DONE
- **Category:** Metrology & Scope 2 Energy Accounting
- **Implementation:** `carbonq/core/dynamic_grid.py` (`DynamicGridFactorProvider`, TTL cache,
  `EF_grid(t) = sum P_g*EF_g / sum P_g`, >1.5s/unreachable → CEA v22.0 fallback with provenance flag);
  config `GRID_FEED_*` in `carbonq/core/config.py` (disabled by default);
  live flag surfaced in `GET /api/v1/factors` (`carbonq/api/v1/factors.py`).
- **Acceptance Criteria**
- [x] Implement `DynamicGridFactorProvider` with in-memory TTL caching.
- [x] Add unit tests verifying analytical GUM uncertainty propagation with dynamic factor inputs.
- [x] Surface live marginal factor flag in `/api/v1/factors` registry endpoint.
- **Proof:** `tests/test_dynamic_grid.py` (6 tests: formula, TTL, fallback, endpoint flag).

---

### Issue #2: `feat(ml): Continuous Online Mondrian Conformal Calibration for Non-Stationary Fleets` — DONE
- **Category:** Applied Machine Learning & Uncertainty Quantification
- **Implementation:** `AdaptiveMondrianCalibrator` in `carbonq/models/cqr_uncertainty.py`
  (`alpha_{t+1} = alpha_t + gamma(alpha - err_t)` per stratum, `gamma` clamped to `[0.005, 0.02]`),
  with `update()` / `coverage()` / `save()` / `load()` (backward-compatible with batch checkpoints).
- **Acceptance Criteria**
- [x] Implement `AdaptiveMondrianCalibrator` class in `carbonq/models/cqr_uncertainty.py`.
- [x] Add rolling coverage drift tests verifying coverage recovers to `1 - alpha` after synthetic distribution shift.
- [x] Preserve deterministic serializability to disk (`.save()` and `.load()`).
- **Proof:** `tests/test_adaptive_conformal.py` (4 tests: clamp, shift response, round-trip).

---

### Issue #3: `feat(assurance): Automated ISO 14064-3 Third-Party Assurance Audit Trail Exporter` — DONE
- **Category:** Enterprise ESG Compliance & Cryptographic Provenance
- **Implementation:** `carbonq/assurance/dossier.py` (Merkle tree + proofs + tamper-evident
  `verify_proof`, signed JSON-LD, reportlab Section-6 PDF);
  `GET /api/v1/audit/dossier/{batch_id}?format=json|pdf` in `carbonq/api/v1/audit.py`
  (batch_id = calculation id, else all of a user's calculations).
- **Acceptance Criteria**
- [x] Implement `GET /api/v1/audit/dossier/{batch_id}` returning signed JSON-LD and cryptographic Merkle proof.
- [x] Export PDF summary conforming to ISO 14064-3 Section 6 disclosure requirements.
- [x] Add test validating SHA-256 tamper-evident integrity checks.
- **Proof:** `tests/test_audit_dossier.py` (3 tests: proofs verify, tamper fails, JSON+PDF+404).

---

### Issue #4: `feat(telemetry): Edge-Optimized Sensor Ingestion SDK for Low-Power Telematics` — DONE
- **Category:** Data Engineering & IoT Mobility
- **Implementation:** `carbonq/edge/` (`vectorizer.py` dead-reckoning pings→trip vector,
  `masks.py` 6-channel CWAE-order masks, `buffer.py` SQLite store-and-forward outbox);
  TypeScript mirror `sdks/edge/typescript/carbonq-edge.ts`;
  server accepts `trip_vectors` in `POST /api/v1/activities/batch`
  (`tier3_sensor_telemetry`, mask validated, empty batch → explicit 422).
- **Acceptance Criteria**
- [x] Lightweight TypeScript / Python client adapter with offline SQLite buffering.
- [x] Batch compression reducing payload network transfer by `>= 65%`.
- [x] Comprehensive unit tests verifying zero data loss during simulated network disconnects.
- **Proof:** `tests/test_edge_sdk.py` (7 tests: haversine, compression bar, mask conformance, disconnect replay, end-to-end).

---

### Z0: Zero-Defect Foundation — DONE
- No silent `0.0`: empty ledger raises (`calculation_engine.py`), empty batch → 422,
  unresolvable what-if baseline → 422 (no `10.0` anchor), unknown factor → 422 (no guess).
- Guarded `lightgbm`/`xgboost` imports with deterministic sklearn fallbacks
  (`baselines.py`, `hybrid_residual.py`, `cqr_uncertainty.py`, `shap_explainer.py`).
- `launch_verify.py` corrected to canonical `carbonq.api.main:app` on port 8000.
- Computation hash stamped on every returned contract (tamper-evident receipt).

### Release Gate — DONE
- Golden fixture `tests/test_golden_fixture.py`: 18.0 km × 0.142 + 4.5 kWh × 0.716 = **5.778 kg**
  hand-verified end to end, non-degenerate interval, 64-char hash, fail-closed proofs.
- Full suite: **90 / 90 passing, 0 failures, 0 errors** (`pytest tests/`).
