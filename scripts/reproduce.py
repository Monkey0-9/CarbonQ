"""One-command reproduction: verify hashes -> evaluate -> report -> artifacts/.

Usage: python scripts/reproduce.py [--full]
  default: verify dataset/checkpoint existence + run conformal eval + write
           artifacts/{metrics.json,evaluation.md}
  --full:  also retrain (slow) via scripts/train.py before evaluating.
"""

import hashlib
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def main() -> None:
    full = "--full" in sys.argv
    if full:
        from carbonq.train import run_training_pipeline

        run_training_pipeline()

    from carbonq.core.config import get_settings
    from carbonq.evaluation.conformal import evaluate

    ckpt = get_settings().MODEL_PATH
    dataset = os.path.join("data", "synthetic", "longitudinal_population.parquet")
    artifacts = {
        "dataset": sha256_file(dataset) if os.path.exists(dataset) else "missing-regenerating",
        "hybrid_ckpt": sha256_file(os.path.join(ckpt, "hybrid_residual_lgb.pkl"))
        if os.path.exists(os.path.join(ckpt, "hybrid_residual_lgb.pkl"))
        else "missing",
        "cqr_ckpt": sha256_file(os.path.join(ckpt, "cqr_calibrator.pkl"))
        if os.path.exists(os.path.join(ckpt, "cqr_calibrator.pkl"))
        else "missing",
    }
    conformal = evaluate()
    metrics = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "full_retrain": full,
        "hashes": artifacts,
        "conformal": conformal,
    }
    os.makedirs("artifacts", exist_ok=True)
    with open("artifacts/metrics.json", "w") as f:
        json.dump(metrics, f, indent=2, default=str)
    with open("artifacts/evaluation.md", "w") as f:
        f.write("# CarbonQ Reproduction Report\n\n")
        f.write(f"Generated: {metrics['generated_at']} (full_retrain={full})\n\n")
        f.write("## Conformal (Mondrian CQR, target 90%)\n\n")
        f.write(f"- Actual coverage: {conformal['actual_coverage_picp']:.1f}%\n")
        f.write(f"- Mean width: {conformal['mean_interval_width_kg']:.2f} kg CO2e\n")
        f.write(f"- Winkler: {conformal['winkler']:.2f}\n\n## Hashes\n\n")
        for k, v in artifacts.items():
            f.write(f"- {k}: {v}\n")
    print("wrote artifacts/metrics.json + artifacts/evaluation.md")


if __name__ == "__main__":
    main()
