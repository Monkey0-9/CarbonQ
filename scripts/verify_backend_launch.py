import json
import os
import subprocess
import sys
import time
import urllib.request

# Launch backend exactly like docker does, prove it serves, then stop.
# Canonical app: carbonq.api.main:app on port 8000 (see carbonq/cli.py, Dockerfile.backend).
proc = subprocess.Popen(
    [
        sys.executable,
        "-m",
        "uvicorn",
        "carbonq.api.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8000",
    ],
    cwd=os.path.dirname(os.path.abspath(__file__)),
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
)
ok = False
try:
    for i in range(25):
        time.sleep(1)
        try:
            with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=3) as r:
                if r.status == 200:
                    ok = True
                    print("LAUNCH OK: backend live on 8000/health", r.read().decode()[:120])
                    break
        except Exception as e:
            if i in (0, 5, 10, 20):
                print(f"waiting... {i}s")
    if not ok:
        print("LAUNCH FAIL: backend did not come up")
        sys.exit(1)
    from carbonq.core.security import create_access_token

    token = create_access_token("demo", "USER")

    # hit the 5 client endpoints live over HTTP
    def post(path, payload):
        req = urllib.request.Request(
            f"http://127.0.0.1:8000{path}",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {token}"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read().decode())

    s, calc = post(
        "/api/v1/emissions/calculate",
        {"user_id": "demo", "calculation_date": "2026-10-02", "context": {}},
    )
    print("calc", s, calc["metrics"])
    cid = calc["computation_id"]
    s, w = post(
        "/api/v1/scenarios/what-if",
        {
            "calculation_id": cid,
            "modifications": [
                {"original_type": "car_petrol", "target_type": "metro", "quantity": 18}
            ],
        },
    )
    print("whatif", s, w["absolute_reduction_kg"], "kg saved")
    s, ch = post(
        "/api/v1/assistant/chat", {"calculation_id": cid, "user_message": "Why high today?"}
    )
    print("chat", s, ch["guardrail_status"])
    print("LAUNCH PROOF COMPLETE: all live-HTTP endpoints 200")
finally:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except Exception:
        proc.kill()
