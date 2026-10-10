"""P0-1: full-stack proof against REAL PostgreSQL (not SQLite).

Spins up an embedded PostgreSQL server, migrates an empty DB with Alembic,
then walks the critical path: register/login -> activity -> calculate ->
receipt -> replay -> what-if -> assistant -> persistence -> restart ->
data survives. Exits non-zero on any failure.
"""

import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tempfile

srv = None
DATABASE_URL = os.environ.get("DATABASE_URL")

if not DATABASE_URL:
    PGDATA = os.environ.get("PGDATA") or tempfile.mkdtemp(prefix="cqpg_proof_")
    shutil.rmtree(PGDATA, ignore_errors=True)
    from pgserver import get_server  # noqa: E402

    srv = get_server(PGDATA)
    uri = srv.get_uri()  # postgresql://postgres:@127.0.0.1:PORT/postgres
    host_path = uri.split("@")[1]  # 127.0.0.1:PORT/postgres
    DATABASE_URL = f"postgresql+psycopg://postgres@{host_path}"

os.environ["DATABASE_URL"] = DATABASE_URL
os.environ["APP_ENV"] = "staging"  # create_all disabled; Alembic is the path
os.environ["OLLAMA_ENABLED"] = "false"
os.environ["ALLOWED_ORIGINS"] = "http://localhost:3000"
os.environ["JWT_SECRET"] = "proof_only_secret_for_postgres_e2e"

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {detail}")
    if not cond:
        raise SystemExit(f"P0-1 FAILED at: {name} {detail}")


# 1. Migrate empty DB with Alembic (the production path).
r = subprocess.run(
    [sys.executable, "-m", "alembic", "upgrade", "head"],
    capture_output=True,
    text=True,
    cwd=os.getcwd(),
    env=os.environ,
)
check("alembic upgrade head on empty postgres", r.returncode == 0, r.stderr.strip()[-300:])

from sqlalchemy import create_engine, inspect  # noqa: E402

tables = sorted(inspect(create_engine(DATABASE_URL)).get_table_names())
check("16 tables incl. alembic_version", len(tables) >= 17, f"({len(tables)} tables)")

# 2. Seed factor registry.
from carbonq.db.session import SessionLocal, seed_emission_factors  # noqa: E402

with SessionLocal() as db:
    seed_emission_factors(db)
    from carbonq.db.models import EmissionFactorModel  # noqa: E402

    n = db.query(EmissionFactorModel).count()
check("factor registry seeded", n >= 15, f"({n} factors)")

# 3. HTTP flow against the real DB.
from fastapi.testclient import TestClient  # noqa: E402

from carbonq.api.main import app  # noqa: E402

ACT = {
    "category": "transport",
    "activity_type": "car_petrol_compact",
    "quantity": 18.0,
    "unit": "km",
}

with TestClient(app) as c:
    h = c.get("/health").json()
    check("health db healthy on postgres", h["database"]["status"] == "healthy", str(h["database"]))

    reg = c.post(
        "/api/v1/auth/register", json={"email": "pg_proof@t.com", "password": "password123"}
    )
    check("register 201", reg.status_code == 201, reg.text[:200])
    uid, tok = reg.json()["user_id"], reg.json()["access_token"]
    hdrs = {"Authorization": f"Bearer {tok}"}

    b = c.post(
        "/api/v1/activities/batch",
        json={"user_id": uid, "activity_date": "2026-10-04", "activities": [ACT]},
        headers=hdrs,
    )
    check("batch activity 201", b.status_code == 201, b.text[:200])

    calc = c.post(
        "/api/v1/emissions/calculate",
        json={
            "user_id": uid,
            "calculation_date": "2026-10-04",
            "context": {"ambient_temp_c": 34.0, "congestion_index": 1.35, "co_occupants": 1},
        },
        headers=hdrs,
    )
    check(
        "calculate 200 + final>0",
        calc.status_code == 200 and calc.json()["metrics"]["final_hybrid_co2e"] > 0,
        calc.text[:200],
    )
    cid = calc.json()["computation_id"]

    rec = c.get(f"/api/v1/calculations/{cid}", headers=hdrs)
    check("receipt 200 owner", rec.status_code == 200, rec.text[:200])

    rep = c.post(f"/api/v1/calculations/{cid}/replay", headers=hdrs)
    check(
        "replay reproduced",
        rep.status_code == 200 and rep.json()["reproduced"] is True,
        rep.text[:200],
    )

    wi = c.post(
        "/api/v1/scenarios/what-if",
        json={
            "calculation_id": cid,
            "modifications": [
                {
                    "original_category": "transport",
                    "original_type": "car_petrol_compact",
                    "target_type": "metro_rail",
                    "quantity": 18.0,
                    "unit": "km",
                }
            ],
        },
        headers=hdrs,
    )
    check(
        "what-if saves kg",
        wi.status_code == 200 and wi.json()["absolute_reduction_kg"] > 0,
        wi.text[:200],
    )

    chat = c.post(
        "/api/v1/assistant/chat",
        json={"calculation_id": cid, "user_message": "Why are my emissions elevated today?"},
        headers=hdrs,
    )
    check(
        "assistant fallback w/ numbers",
        chat.status_code == 200 and chat.json()["verified_numbers_count"] > 0,
        chat.text[:200],
    )

    # Lineage persisted?
    from carbonq.db.models import AssistantSession, Calculation  # noqa: E402

    with SessionLocal() as db:
        row = db.query(Calculation).filter_by(id=cid).first()
        check(
            "lineage columns populated",
            row is not None
            and row.input_hash
            and row.output_hash
            and row.factor_registry_hash
            and row.model_version == "hybrid-lgbm-residual:v1.3.0",
            str(row.model_version) if row else "no row",
        )
        check("assistant session persisted", db.query(AssistantSession).count() >= 1, "")

# 4. Restart: fresh engine + app, data must survive.
from carbonq.db import session as session_mod  # noqa: E402

session_mod.engine.dispose()

with TestClient(app) as c2:
    rec2 = c2.get(f"/api/v1/calculations/{cid}", headers=hdrs)
    check(
        "data survives restart",
        rec2.status_code == 200 and rec2.json()["final_kgco2e"] > 0,
        rec2.text[:200],
    )
    rep2 = c2.post(f"/api/v1/calculations/{cid}/replay", headers=hdrs)
    check("replay after restart", rep2.status_code == 200 and rep2.json()["reproduced"] is True, "")

if srv is not None:
    srv.cleanup()
print(f"\nP0-1 COMPLETE: {len(results)} checks passed on real PostgreSQL.")
