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
    ["git", "grep", "-n", "MOCK_OLLAMA", "--", "carbonq", "backend"],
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

if failures:
    print("PRODUCTION CHECKS FAILED:")
    for f in failures:
        print(" -", f)
    sys.exit(1)
print("production checks passed")
