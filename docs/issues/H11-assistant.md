# H11: Assistant verifier architecture (Ollama explains, never calculates)

Labels: ai, security

## Status: DONE (this release)

Flow is contract → Ollama → numeric/entity verifier → PASS or
deterministic fallback (already in `ollama_client.py`; kept and
tightened). `OLLAMA_ENABLED=false` is the explicit offline mode for
tests/dev only. Chat transcripts persist to
`assistant_sessions/messages`. Existing guardrail tests
(`test_guardrail_hallucination.py`) plus new injection coverage in
`tests/security`.

## Acceptance
- [x] Ollama down → fallback with correct numbers + `fallback_engaged`
