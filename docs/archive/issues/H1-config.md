# H1: Centralize configuration — Pydantic Settings + env templates

Labels: security, config

## Status: DONE (this release)

Replaced scattered `os.getenv` / `MOCK_OLLAMA=true` defaults with one
`carbonq/core/config.py` Settings object (`APP_ENV, DATABASE_URL,
OLLAMA_BASE_URL, OLLAMA_MODEL, OLLAMA_ENABLED, ALLOWED_ORIGINS, LOG_LEVEL,
RATE_LIMIT, MODEL_PATH, FACTOR_REGISTRY_PATH, JWT_*`). Production boots
fail-closed on placeholder secrets. `.env.example`,
`.env.development.example`, `.env.production.example` committed; real
`.env` git-ignored.

## Acceptance
- [x] Single Settings object; `MOCK_OLLAMA` has zero references in `carbonq/`
- [x] `scripts/verify_production.py` passes
