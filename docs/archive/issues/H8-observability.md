# H8: Structured logging + real operations metrics

Labels: observability

## Status: DONE (this release)

`carbonq/api/middleware.py` logs `request_id/method/path/status/latency_ms`
on every request; log level from Settings. Auth writes `audit_events`.

## Follow-up (new issue if needed)
- Promote `/operations/metrics` hardcoded SLOs to live counters.
