# Legacy Backend Quarantine & Deprecation Notice

> [!WARNING]
> **Deprecation Notice (Workstream A — Architecture & Codebase Quality)**
> The modules inside `backend/app/` are deprecated legacy prototypes retained strictly for Docker demo backwards-compatibility shims (`backend/Dockerfile` -> `backend/app/main.py`).

## Canonical Production Architecture

All authoritative enterprise calculation logic, REST endpoints, ORM persistence, and machine learning models reside exclusively within the canonical `carbonq/` package:

1. **API Endpoints**: `carbonq/api/` (Routers in `carbonq/api/v1/`)
2. **Calculation Core**: `carbonq/core/metrology_engine.py` & `carbonq/core/calculation_engine.py`
3. **Machine Learning & Conformal Calibration**: `carbonq/models/cqr_uncertainty.py` & `carbonq/models/forecast_engine.py`
4. **Relational Models & Migrations**: `carbonq/db/models.py` & `migrations/`
5. **Assurance & Verification**: `carbonq/assurance/dossier.py` (ISO 14064-3 Merkle audit proofs)

## Migration & Deletion Schedule
No new endpoints or business rules should be added to `backend/`. Direct calls must target `carbonq.api.main:app`.
