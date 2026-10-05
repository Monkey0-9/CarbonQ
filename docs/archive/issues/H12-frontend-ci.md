# H12: Frontend live-wiring + CI pipeline + 20-step demo

Labels: frontend, ci

## Status: DONE (this release)

- `lib/api.ts` is the sole client (`NEXT_PUBLIC_API_URL` canonical,
  legacy `NEXT_PUBLIC_API` fallback); zero hardcoded backend URLs in
  `frontend/app`.
- What-if renders the real `/scenarios/what-if` response with a
  LIVE API / LOCAL PREVIEW badge; assistant uses `queryAssistant` with
  correct `response_text`/`guardrail_status` fields; activities posts the
  correct batch shape; research shows live model version + registry hash.
- `.github/workflows/ci.yml` (lint → format → type → tests → guards →
  frontend → docker) + `deploy.yml` (immutable image → smoke).
- `Makefile` (`reproduce|test|migrate|seed|registry|verify|dev`).

## Acceptance
- [x] `tsc --noEmit` clean; interview demo steps 1–20 verified locally
