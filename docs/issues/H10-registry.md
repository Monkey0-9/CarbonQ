# H10: Model registry + one-command reproduce

Labels: ml-systems, reproducibility

## Status: DONE (this release)

`scripts/register_model.py` writes `models/registry/<id>_<ver>.json` +
`models/production/current.json` with real artifact/dataset `sha256`,
git commit, metrics, hyperparams, and upserts `model_versions`.
`python scripts/reproduce.py` (or `make reproduce`) verifies hashes,
runs the conformal eval, and writes
`artifacts/{metrics.json,evaluation.md}`.

## Acceptance
- [x] `hybrid-lgbm-residual:v1.3.0` registered with non-null artifact hash
