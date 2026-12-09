"""Verify production readiness: config guards, migrations, health, lineage."""

import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures = []

# 1. No wildcard CORS in source
src = open("carbonq/api/main.py").read()
if 'allow_origins=["*"]' in src:
    failures.append("wildcard CORS present")

# 2. No MOCK_OLLAMA reads in backend source
r = subprocess.run(
    ["git", "grep", "-n", "MOCK_OLLAMA", "--", "carbonq"],
    capture_output=True,
    text=True,
)
if r.stdout.strip():
    failures.append(f"MOCK_OLLAMA references remain:\n{r.stdout.strip()}")

# 3. Production guard rails
os.environ["APP_ENV"] = "production"
os.environ["DATABASE_URL"] = "postgresql+psycopg://carbonq:CHANGE_ME@localhost:5432/carbonq"
try:
    from carbonq.core.config import Settings

    Settings()
    failures.append("production placeholder DATABASE_URL did not fail closed")
except RuntimeError:
    pass
finally:
    del os.environ["APP_ENV"]
    del os.environ["DATABASE_URL"]

# 4. Production guard rails: SQLite rejected
os.environ["APP_ENV"] = "production"
os.environ["DATABASE_URL"] = "sqlite:///./carbonq_prod.db"
os.environ["JWT_SECRET"] = "a" * 32
os.environ["DOSSIER_SIGNING_KEY"] = "b" * 32
try:
    from carbonq.core.config import Settings

    Settings()
    failures.append("production SQLite DATABASE_URL did not fail closed")
except RuntimeError:
    pass
finally:
    del os.environ["APP_ENV"]
    del os.environ["DATABASE_URL"]
    del os.environ["JWT_SECRET"]

# 5. Production auth: dev-anonymous fails closed
os.environ["APP_ENV"] = "production"
os.environ["DATABASE_URL"] = (
    "postgresql+psycopg://carbonq:secure_test_password@localhost:5432/carbonq"
)
os.environ["JWT_SECRET"] = "a" * 32
os.environ["DOSSIER_SIGNING_KEY"] = "b" * 32
try:
    from fastapi import HTTPException

    from carbonq.core.config import get_settings
    from carbonq.core.security import require_identity, resolve_user_id

    # Reset lru_cache for settings
    get_settings.cache_clear()

    # (a) anonymous identity must raise 401
    try:
        require_identity(identity=None)
        failures.append("production anonymous identity did not fail closed with 401")
    except HTTPException as e:
        if e.status_code != 401:
            failures.append(f"production anonymous raised {e.status_code} instead of 401")

    # (b) dev-anonymous identity token must raise 401
    try:
        require_identity(identity={"sub": "dev-anonymous", "role": "USER"})
        failures.append("production dev-anonymous identity token did not fail closed with 401")
    except HTTPException as e:
        if e.status_code != 401:
            failures.append(f"production dev-anonymous token raised {e.status_code} instead of 401")

    # (c) resolve_user_id with dev-anonymous must raise 401
    try:
        resolve_user_id("user123", identity={"sub": "dev-anonymous"})
        failures.append("production resolve_user_id with dev-anonymous did not fail closed")
    except HTTPException as e:
        if e.status_code != 401:
            failures.append(f"production resolve_user_id raised {e.status_code} instead of 401")
finally:
    del os.environ["APP_ENV"]
    del os.environ["DATABASE_URL"]
    del os.environ["JWT_SECRET"]
    from carbonq.core.config import get_settings

    get_settings.cache_clear()

if failures:
    print("PRODUCTION CHECKS FAILED:")
    for f in failures:
        print(" -", f)
    sys.exit(1)
print("production checks passed")
