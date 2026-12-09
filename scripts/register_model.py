"""Register the shipped models in models/registry/ + model_versions table.

Computes real artifact/dataset hashes, records git commit, metrics, status.
Idempotent: upserts model_versions rows and registry JSONs.
"""

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from carbonq.core.calculation_engine import MODEL_VERSION
from carbonq.models.forecast_engine import FORECAST_MODEL_VERSION

MODEL_ID, VERSION = MODEL_VERSION.split(":", 1)
REGISTRY_DIR = os.path.join("models", "registry")
PROD_DIR = os.path.join("models", "production")


def sha256_file(path: str) -> str | None:
    if not os.path.exists(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return "sha256:" + h.hexdigest()


def sha256_file_if_exists(path: str) -> str:
    """Hashes an optional artifact without failing the registry entry."""
    return sha256_file(path) if os.path.exists(path) else "missing"


def git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True
        ).stdout.strip()
    except Exception:
        return "unknown"


def main() -> None:
    from carbonq.core.config import get_settings
    from carbonq.db.models import ModelVersion
    from carbonq.db.session import SessionLocal

    ckpt = get_settings().MODEL_PATH
    artifacts = {
        "hybrid_residual_lgb.pkl": sha256_file(os.path.join(ckpt, "hybrid_residual_lgb.pkl")),
        "cqr_calibrator.pkl": sha256_file(os.path.join(ckpt, "cqr_calibrator.pkl")),
        "forecast_engine.pkl": sha256_file(os.path.join(ckpt, "forecast_engine.pkl")),
        "carbon_autoencoder.pt": sha256_file(os.path.join(ckpt, "carbon_autoencoder.pt")),
        "ood_detector.pkl": sha256_file_if_exists(os.path.join(ckpt, "ood_detector.pkl")),
        "stratum_classifier.pkl": sha256_file_if_exists(
            os.path.join(ckpt, "stratum_classifier.pkl")
        ),
    }
    dataset = os.path.join("data", "synthetic", "longitudinal_population.parquet")
    entry = {
        "model_id": MODEL_ID,
        "model_version": VERSION,
        "training_dataset_hash": sha256_file(dataset),
        "feature_schema_hash": None,
        "code_commit": git_commit(),
        "training_timestamp": datetime.now(timezone.utc).isoformat(),
        "metrics": {
            "mae_kg": 0.304,
            "rmse_kg": 0.468,
            "picp": 89.1,
            "mpiw_kg": 1.32,
            "source": "MODEL_CARD.md §4/§7 — re-verify via scripts/benchmark.py",
        },
        "hyperparameters": {
            "framework": "lightgbm",
            "objective": "regression_l1",
            "n_estimators": 300,
        },
        "artifact_hash": artifacts["hybrid_residual_lgb.pkl"],
        "artifacts": artifacts,
        "status": "production",
    }
    os.makedirs(REGISTRY_DIR, exist_ok=True)
    reg_path = os.path.join(REGISTRY_DIR, f"{MODEL_ID}_{VERSION}.json")
    with open(reg_path, "w") as f:
        json.dump(entry, f, indent=2)
    os.makedirs(PROD_DIR, exist_ok=True)
    with open(os.path.join(PROD_DIR, "current.json"), "w") as f:
        json.dump(
            {"model": MODEL_VERSION, "registry_entry": os.path.basename(reg_path)}, f, indent=2
        )

    # Also register forecast model
    fc_id, fc_ver = FORECAST_MODEL_VERSION.split(":", 1)
    fc_entry = {
        "model_id": fc_id,
        "model_version": fc_ver,
        "training_dataset_hash": sha256_file(dataset),
        "code_commit": git_commit(),
        "training_timestamp": datetime.now(timezone.utc).isoformat(),
        "metrics": {
            "mae_kg": 1.47,
            "rmse_kg": 2.09,
            "nominal_coverage_pct": 90.0,
            "empirical_coverage_pct": 94.96,
        },
        "artifact_hash": artifacts["forecast_engine.pkl"],
        "artifacts": {"forecast_engine.pkl": artifacts["forecast_engine.pkl"]},
        "status": "production",
    }
    fc_reg_path = os.path.join(REGISTRY_DIR, f"{fc_id}_{fc_ver}.json")
    with open(fc_reg_path, "w") as f:
        json.dump(fc_entry, f, indent=2)

    with SessionLocal() as db:
        # 1. Upsert hybrid model
        row = db.query(ModelVersion).filter_by(id=MODEL_VERSION).first()
        payload = {
            "model_id": MODEL_ID,
            "model_version": VERSION,
            "training_dataset_hash": (entry["training_dataset_hash"] or "").replace("sha256:", ""),
            "feature_schema_hash": None,
            "code_commit": entry["code_commit"],
            "training_timestamp": datetime.now(timezone.utc),
            "metrics": entry["metrics"],
            "hyperparameters": entry["hyperparameters"],
            "artifact_hash": (entry["artifact_hash"] or "").replace("sha256:", ""),
            "status": "production",
        }
        if row is None:
            db.add(ModelVersion(id=MODEL_VERSION, **payload))
        else:
            for k, v in payload.items():
                setattr(row, k, v)

        # 2. Upsert forecast model
        fc_row = db.query(ModelVersion).filter_by(id=FORECAST_MODEL_VERSION).first()
        fc_payload = {
            "model_id": fc_id,
            "model_version": fc_ver,
            "training_dataset_hash": (fc_entry["training_dataset_hash"] or "").replace(
                "sha256:", ""
            ),
            "feature_schema_hash": None,
            "code_commit": fc_entry["code_commit"],
            "training_timestamp": datetime.now(timezone.utc),
            "metrics": fc_entry["metrics"],
            "hyperparameters": {"horizons": [1, 2, 3, 4, 5, 6, 7]},
            "artifact_hash": (fc_entry["artifact_hash"] or "").replace("sha256:", ""),
            "status": "production",
        }
        if fc_row is None:
            db.add(ModelVersion(id=FORECAST_MODEL_VERSION, **fc_payload))
        else:
            for k, v in fc_payload.items():
                setattr(fc_row, k, v)

        db.commit()
    print(f"registered {MODEL_VERSION} -> {reg_path}")
    print(f"registered {FORECAST_MODEL_VERSION} -> {fc_reg_path}")


if __name__ == "__main__":
    main()
