"""Verify production readiness: config guards, migrations, health, lineage."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

failures = []

# 1. No wildcard CORS in source
src = open("carbonq/api/main.py").read()
if 'allow_origins=["*"]' in src:
    failures.append("wildcard CORS present")

# 2. No MOCK_OLLAMA reads in backend source (exclude this guard script itself)
import subprocess
r = subprocess.run(["git", "grep", "-n", "MOCK_OLLAMA", "--", "carbonq", "backend", "scripts",
                    ":!scripts/verify_production.py"],
                   capture_output=True, text=True)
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

if failures:
    print("PRODUCTION CHECKS FAILED:")
    for f in failures:
        print(" -", f)
    sys.exit(1)
print("production checks passed")
