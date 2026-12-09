import json
import sys
import urllib.request

routes = [
    "/",
    "/activities",
    "/emissions",
    "/insights",
    "/forecast",
    "/what-if",
    "/assistant",
    "/factors",
    "/research",
    "/settings",
]

frontend_port = 3000
try:
    with urllib.request.urlopen("http://localhost:3000/", timeout=2):
        frontend_port = 3000
except Exception:
    try:
        with urllib.request.urlopen("http://localhost:3001/", timeout=2):
            frontend_port = 3001
    except Exception:
        pass

print(f"=== CHECKING ALL FRONTEND ROUTES (PORT {frontend_port}) ===")
frontend_ok = True
for r in routes:
    url = f"http://localhost:{frontend_port}{r}"
    try:
        with urllib.request.urlopen(url, timeout=5) as resp:
            print(f"  {r:<16} -> HTTP {resp.status} OK")
    except Exception as e:
        print(f"  {r:<16} -> FAILED: {e}")
        frontend_ok = False

print("\n=== CHECKING ALL BACKEND REST ENDPOINTS (PORT 8000) ===")
backend_ok = True
try:
    with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=5) as resp:
        body = resp.read().decode()
        print(f"  /health          -> HTTP {resp.status} OK: {body[:75]}...")
except Exception as e:
    print(f"  /health          -> FAILED: {e}")
    backend_ok = False

from carbonq.core.security import create_access_token

token = create_access_token("demo", "USER")


def post_json(path, data):
    req = urllib.request.Request(
        f"http://127.0.0.1:8000{path}",
        data=json.dumps(data).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status, json.loads(r.read().decode())


calc_id = None
try:
    status, res = post_json(
        "/api/v1/emissions/calculate",
        {
            "user_id": "demo",
            "calculation_date": "2026-10-02",
            "context": {
                "ambient_temp_c": 30.0,
                "congestion_index": 1.2,
                "co_occupants": 1,
                "stratum": 1,
            },
        },
    )
    metrics = res.get("metrics", {})
    calc_id = res.get("computation_id")
    print(
        f"  /calculate       -> HTTP {status} OK: base={metrics.get('baseline_co2e')} kg, total={metrics.get('final_hybrid_co2e')} kg"
    )
except Exception as e:
    print(f"  /calculate       -> FAILED: {e}")
    backend_ok = False

try:
    status, res = post_json(
        "/api/v1/scenarios/what-if",
        {
            "calculation_id": calc_id or "calc_latest_demo",
            "modifications": [
                {"original_type": "car_petrol", "target_type": "metro", "quantity": 18}
            ],
        },
    )
    print(
        f"  /what-if         -> HTTP {status} OK: abatement={res.get('absolute_reduction_kg', 0)} kg CO2e"
    )
except Exception as e:
    print(f"  /what-if         -> FAILED: {e}")
    backend_ok = False

try:
    status, res = post_json(
        "/api/v1/assistant/chat",
        {"calculation_id": calc_id, "user_message": "Why were emissions high today?"},
    )
    print(f"  /assistant/chat  -> HTTP {status} OK: status={res.get('guardrail_status')}")
except Exception as e:
    print(f"  /assistant/chat  -> FAILED: {e}")
    backend_ok = False

print("\n=== FINAL VERIFICATION SUMMARY ===")
if frontend_ok and backend_ok:
    print("ALL FRONTEND ROUTES AND BACKEND ENDPOINTS ARE 100% OPERATIONAL AND VERIFIED!")
    sys.exit(0)
else:
    print("ONE OR MORE CHECKS ENCOUNTERED ISSUES.")
    sys.exit(1)
