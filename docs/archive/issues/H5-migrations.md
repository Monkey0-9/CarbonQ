# H5: Alembic migrations 001–003 (version-controlled schema)

Labels: database

## Status: DONE (this release)

`migrations/` + `alembic.ini` (URL from Settings): `001_baseline`
(original 8 tables), `002_calc_contract` (lineage + `users.password_hash,
role`), `003_registry_sessions` (registry/session/audit tables, idempotent
for dev `create_all` databases). Verified upgrade chain on scratch sqlite.

## Acceptance
- [x] `alembic upgrade head` green on empty DB; `stamp + upgrade` on legacy dev DB
