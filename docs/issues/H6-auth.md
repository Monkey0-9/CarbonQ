# H6: JWT auth + RBAC (USER/RESEARCHER/ADMIN) + resource ownership

Labels: security

## Status: DONE (this release)

`POST /auth/register|/login`, `GET /auth/me`; pbkdf2-hashed passwords,
short-lived HS256 tokens. Receipt/replay enforce ownership
(`403` on cross-user access). Dev tolerates legacy anonymous `user_id`;
non-dev requires a token. Covered by `tests/security/test_api_security.py`
(201/200/401/409/403/404).

## Acceptance
- [x] Cross-user `GET /calculations/{id}` → 403 (test-pinned)
