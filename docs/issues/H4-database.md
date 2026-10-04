# H4: Production-grade database — 16 tables + lineage columns

Labels: database

## Status: DONE (this release)

Added `calculation_inputs/outputs`, `model_versions`, `model_predictions`,
`uncertainty_intervals`, `audit_events`, `assistant_sessions/messages`;
every `Calculation` carries `model_version, factor_registry_hash,
input_hash, output_hash, random_seed, code_version`. `init_db/create_all`
is development-only.

## Acceptance
- [x] `alembic upgrade head` creates all tables from empty DB
- [x] Lineage columns populated on every `/emissions/calculate`
