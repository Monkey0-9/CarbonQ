# H9: Conformal + SHAP test suites (coverage, width, additivity)

Labels: ml-systems

## Status: DONE (this release)

`carbonq/evaluation/conformal.py` + `scripts/evaluate_conformal.py` +
`tests/ml/test_conformal.py` (nominal coverage, width, per-group
corrections, `MIN_GROUP_SIZE` fallback, OOD). `tests/ml/test_shap.py`
asserts `sum(shap)+expected == output` to 1e-6 on the shipped checkpoint.
Reproduced: PICP 89.1%, MPIW 1.32kg, strata 91.1/87.5/91.9/85.6.

## Acceptance
- [x] `python scripts/reproduce.py` writes `artifacts/metrics.json`
