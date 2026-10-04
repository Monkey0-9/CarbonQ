# H2: Env-controlled CORS + live /health dependency checks

Labels: security, observability

## Status: DONE (this release)

`allow_origins=["*"]` replaced with `settings.allowed_origins`
(`GET,POST,PUT,PATCH,DELETE`; `Authorization,Content-Type`). `/health`
now runs `SELECT 1` (reports `latency_ms`) plus model version, factor
registry `factors_loaded` + `hash`, and Ollama status instead of the
literal `"database": "connected"`.

## Acceptance
- [x] Evil-origin preflight rejected with production origins
- [x] DB-down returns `degraded`; `tests/test_api_endpoints.py` asserts new shape
