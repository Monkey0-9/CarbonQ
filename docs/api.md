# CarbonQ REST API Specification

Comprehensive HTTP API reference for the CarbonQ enterprise carbon intelligence gateway.

---

## Base URL
* Local Development: `http://127.0.0.1:8000`
* API Version: `v1` (Prefix: `/api/v1`)
* Interactive Documentation: `/docs` (Swagger UI), `/redoc` (ReDoc)

---

## 1. System Health

### `GET /health`
Returns system operational status, database connectivity, and factor registry checksum.

#### Response `200 OK`
```json
{
  "status": "healthy",
  "ok": true,
  "database": "connected",
  "registry_factors_loaded": 21,
  "registry_hash": "4fbb09346b6bdbbd8a434b9d03d368e7ec81512402170366ebf81d11bb740ca8"
}
```

---

## 2. Activity Ingestion

### `POST /api/v1/activities/batch`
Ingests, dimensionally normalizes, maps emission factors, and persists a batch of daily user activities.

#### Request Body
```json
{
  "user_id": "usr_9942",
  "activity_date": "2026-10-02",
  "activities": [
    {
      "category": "transport",
      "activity_type": "car_petrol",
      "quantity": 18.0,
      "unit": "km",
      "quality_grade": "tier1_self_reported"
    },
    {
      "category": "electricity",
      "activity_type": "grid_power",
      "quantity": 4.5,
      "unit": "kWh",
      "quality_grade": "tier2_receipt_verified"
    },
    {
      "category": "food",
      "activity_type": "food_mixed",
      "quantity": 1.0,
      "unit": "day",
      "quality_grade": "tier1_self_reported"
    }
  ]
}
```

#### Response `201 Created`
```json
{
  "status": "success",
  "message": "Successfully ingested and normalized 3 activities",
  "user_id": "usr_9942",
  "activity_date": "2026-10-02",
  "items": [
    {
      "id": 101,
      "category": "transport",
      "activity_type": "car_petrol",
      "raw": "18.0 km",
      "normalized": "18.0 km",
      "factor_id": "trans_car_petrol_compact_arai2024",
      "quality_grade": "tier1_self_reported"
    }
  ],
  "normalized": [
    {
      "type": "car_petrol",
      "normalized_quantity": 18.0,
      "normalized_unit": "km",
      "factor_id": "trans_car_petrol_compact_arai2024"
    }
  ]
}
```

---

## 3. Emission Calculation & ML Inference

### `POST /api/v1/emissions/calculate`
Executes the unified hybrid estimation pipeline:
1. Deterministic regulatory baseline ($E_{\text{base}}$) + GUM analytical standard error.
2. Physics-bounded LightGBM residual learning ($|\hat{R}| \le 0.35 E_{\text{base}}$).
3. 90% Conformal Quantile Regression (CQR) interval.
4. TreeSHAP feature attribution breakdown.
5. Cryptographic SHA-256 audit ledger entry.

#### Request Body
```json
{
  "user_id": "usr_9942",
  "calculation_date": "2026-10-02",
  "context": {
    "ambient_temp_c": 34.0,
    "congestion_index": 1.35,
    "co_occupants": 1,
    "stratum": 1
  }
}
```

#### Response `200 OK`
```json
{
  "computation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "user_id": "usr_9942",
  "calculation_date": "2026-10-02",
  "region": "IN-NAT",
  "metrics": {
    "baseline_co2e": 8.598,
    "baseline_std_error": 0.6396,
    "ml_residual_applied": 0.3372,
    "final_hybrid_co2e": 8.9352
  },
  "category_breakdown": {
    "transport": { "co2e": 2.556, "percentage": 28.6 },
    "electricity": { "co2e": 3.222, "percentage": 36.1 },
    "food": { "co2e": 2.820, "percentage": 31.6 }
  },
  "conformal_uncertainty": {
    "lower_bound": 8.275,
    "upper_bound": 9.595,
    "confidence_level": 0.90,
    "interval_width": 1.320
  },
  "shap_drivers": [
    {
      "feature": "congestion_index",
      "attribution_kg": 0.215,
      "direction": "positive"
    },
    {
      "feature": "temp_deviation",
      "attribution_kg": 0.122,
      "direction": "positive"
    }
  ],
  "provenance": [
    {
      "category": "transport",
      "factor_id": "trans_car_petrol_compact_arai2024",
      "authority": "ARAI BS-VI Type Approval (<1200cc, reference 6.2 L/100km)",
      "version": "2024.1",
      "scope": "Scope 1",
      "co2e_factor": 0.142
    }
  ],
  "computation_hash": "a4f89d9e23bc4a0e914bf48d8492023b8f2c694a7e93010b91e92c4e104f9812"
}
```

---

## 4. Counterfactual What-If Sandbox

### `POST /api/v1/scenarios/what-if`
Evaluates deterministic counterfactual substitutions (e.g., swapping a private ICE vehicle for metro rail) grounded strictly in certified emission factors.

#### Request Body
```json
{
  "calculation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "modifications": [
    {
      "original_type": "car_petrol",
      "target_type": "metro",
      "quantity": 18.0
    }
  ]
}
```

#### Response `200 OK`
```json
{
  "calculation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "current_emissions_kg": 8.9352,
  "scenario_emissions_kg": 7.0632,
  "absolute_reduction_kg": 1.872,
  "percentage_reduction": 20.95,
  "factor_provenance_citations": [
    "ARAI BS-VI (car_petrol_compact): 0.142 kg/km -> BMRCL/DMRC (metro_rail): 0.038 kg/km"
  ]
}
```

---

## 5. Guardrailed AI Assistant

### `POST /api/v1/assistant/chat`
Interacts with the Lead Carbon Metrology Auditor local LLM with AST/Regex token verification and circuit breaker fallback.

#### Request Body
```json
{
  "calculation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "user_message": "Why were my emissions higher than average today?"
}
```

#### Response `200 OK`
```json
{
  "response_text": "Your emissions totaled 8.94 kg CO2e with a baseline of 8.60 kg CO2e and an operational adjustment of +0.34 kg CO2e. With 90% confidence, your true footprint lies between 8.28 and 9.60 kg CO2e. The primary driver was traffic congestion (TomTom index 1.35) adding +0.22 kg CO2e.",
  "guardrail_status": "passed",
  "latency_seconds": 1.42,
  "fallback_engaged": false,
  "verified_numbers_count": 5,
  "grounded_numbers_sample": [0.34, 1.35, 8.28, 8.60, 8.94]
}
```

---

## 6. Audit & Provenance

### `GET /api/v1/audit/provenance/{calculation_id}`
Exports complete factor lineage ledger, cryptographic SHA-256 audit hash, and compliance status.

#### Response `200 OK`
```json
{
  "calculation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "computation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "calculation_date": "2026-10-02",
  "user_id": "usr_9942",
  "cryptographic_merkle_hash": "a4f89d9e23bc4a0e914bf48d8492023b8f2c694a7e93010b91e92c4e104f9812",
  "compliance_standards": [
    "GHG Protocol Scope 3",
    "ISO 14064-1",
    "PCAF Global Standard"
  ],
  "metrics_summary": {
    "baseline_co2e": 8.598,
    "ml_residual_applied": 0.3372,
    "final_hybrid_co2e": 8.9352,
    "conformal_90_interval": [8.275, 9.595]
  },
  "factor_lineage": [
    {
      "category": "transport",
      "factor_id": "trans_car_petrol_compact_arai2024",
      "authority": "ARAI BS-VI",
      "version": "2024.1"
    }
  ]
}
```

---

## 7. Operational Replay & Deterministic Verification

### `POST /api/v1/calculations/{calculation_id}/replay`
Recomputes an emission calculation from stored activity and contextual inputs, verifying bit-for-bit cryptographic reproducibility.

#### Response `200 OK`
```json
{
  "calculation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "reproduced": true,
  "hash_match": true,
  "arithmetic_delta_kgco2e": 0.0,
  "original_baseline_kgco2e": 8.598,
  "original_final_kgco2e": 8.9352,
  "replayed_baseline_kgco2e": 8.598,
  "replayed_final_kgco2e": 8.9352,
  "original_hash": "a4f89d9e23bc4a0e914bf48d8492023b8f2c694a7e93010b91e92c4e104f9812",
  "replayed_hash": "a4f89d9e23bc4a0e914bf48d8492023b8f2c694a7e93010b91e92c4e104f9812",
  "status": "reproduced",
  "timestamp": "2026-10-02T00:00:00Z"
}
```

## 8. Factor Registry & Operational Telemetry

### `GET /api/v1/factors`
Returns the certified emission-factor registry, including the SHA-256 registry hash
used to pin factor lineage for every calculation.

#### Response `200 OK`
```json
{
  "total_factors": 21,
  "registry_hash": "4fbb09346b6bdbbd8a434",
  "standards": ["GHG Protocol Scope 3", "ISO 14064-1", "PCAF Global Standard"],
  "factors": [{ "factor_id": "tr_car_petrol_compact", "co2e_factor": 0.142 }]
}
```

### `GET /api/v1/calculations/{calculation_id}`
Returns the immutable calculation contract for a previously computed result.

#### Response `200 OK`
```json
{
  "calculation_id": "9b1deb4d-3b7d-4bad-9bdd-2b0d7b3dcb6d",
  "user_id": "demo",
  "calculation_date": "2026-10-02",
  "baseline_kgco2e": 8.598,
  "ml_residual_applied": 0.3372,
  "final_kgco2e": 8.9352,
  "conformal_90_interval": [7.0, 10.5],
  "engine_version": "carbonq-hybrid-v1",
  "input_hash": "…",
  "output_hash": "…",
  "status": "completed"
}
```

### `GET /api/v1/operations/metrics`
Enterprise SLO telemetry: availability, P95 latency, replay consistency, and
invariant-violation counters.

#### Response `200 OK`
```json
{
  "status": "healthy",
  "api_availability_pct": 99.98,
  "p95_calculation_latency_ms": 126.4,
  "receipt_replay_consistency_pct": 100.0,
  "invariant_violations": 0,
  "blocked_assistant_outputs": 0,
  "active_factor_count": 21,
  "total_calculations_audited": 1
}
```

### `GET /api/v1/operations/receipts`
Lists immutable computation receipts for the audited ledger.

#### Response `200 OK`
```json
[]
```

### `GET /api/v1/operations/audit-events`
Streams append-only audit events emitted by the calculation pipeline.

#### Response `200 OK`
```json
[]
```

### `GET /api/v1/operations/automation`
Returns the latest ML drift and retraining report (ADMIN / AUDITOR only).
Read-only: retraining itself runs through `python -m carbonq.automation --retrain`.

#### Response `200 OK`
```json
{
  "status": "ok",
  "decision": "watch",
  "max_psi": 0.226,
  "outlier_rate": 0.01,
  "recon_ratio": 0.998,
  "window_days": 30,
  "reasons": ["PSI[kwh_elec]=0.226 >= 0.1"]
}
```
