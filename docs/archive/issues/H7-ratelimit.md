# H7: Rate limits + security headers + body guard + request IDs

Labels: security, observability

## Status: DONE (this release)

slowapi limits (default `RATE_LIMIT`, 30/min calculate, 20/min chat,
60/min replay; 429 envelope), 1MB body guard (413), `X-Request-ID`
echo, `nosniff/DENY/no-referrer` headers, per-request structured logs
with latency. `tests/security` pins headers + request IDs.

## Acceptance
- [x] 429 path returns structured `{code,message,request_id}`
