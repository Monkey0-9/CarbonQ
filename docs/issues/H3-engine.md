# H3: Canonical calculation engine (single source of truth)

Labels: backend

## Status: DONE (this release)

New `carbonq/core/calculation_engine.py::run_calculation` executes the
13-stage chain (validate → normalize → lookup → baseline → GUM → ML
residual → projection → final → conformal → SHAP → contract → persist).
`POST /emissions/calculate` is a thin adapter. Negative quantities and
impossible units are rejected (422), never clipped.

## Acceptance
- [x] No duplicate pipeline in routes; `tests/security` asserts 422s
- [x] Same input → same `output_hash`
