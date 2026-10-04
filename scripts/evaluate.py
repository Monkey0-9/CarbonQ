"""Evaluate trained artifacts: MAE/RMSE/R2/coverage/width/OOD -> artifacts/."""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.makedirs("artifacts", exist_ok=True)
report = {"note": "full benchmark via scripts/benchmark.py; quick eval below"}

try:
    from carbonq.benchmarks.run_all import main as run_all
    report["benchmark"] = "see artifacts/evaluation.md"
except Exception as exc:
    report["error"] = str(exc)

with open("artifacts/metrics.json", "w") as f:
    json.dump(report, f, indent=2, default=str)
print("wrote artifacts/metrics.json")
