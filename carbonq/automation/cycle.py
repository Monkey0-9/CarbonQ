"""Governed automation cycle: measure drift, decide, optionally retrain.

The cycle is intentionally conservative. It never retrains on a hunch:

* drift is measured against the reference (training-era) population;
* retraining requires the ``retrain`` decision from every active signal;
* at most one retrain runs per ``min_interval_hours`` window;
* every run leaves an immutable JSON report under ``results/automation``.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

import numpy as np

from carbonq.automation.drift import (
    DECISION_NONE,
    DECISION_RETRAIN,
    DriftThresholds,
    evaluate_drift,
    neural_reconstruction_mae,
)
from carbonq.models.carbon_autoencoder import ACTIVITY_COLS, CarbonImputer

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATASET_PATH = os.path.join(_REPO_ROOT, "data", "synthetic", "longitudinal_population.parquet")
IMPUTER_PATH = os.path.join(_REPO_ROOT, "data", "checkpoints", "carbon_autoencoder.pt")
AUTOMATION_DIR = os.path.join(_REPO_ROOT, "results", "automation")
LATEST_PATH = os.path.join(AUTOMATION_DIR, "latest.json")
STATE_PATH = os.path.join(AUTOMATION_DIR, "state.json")

MAX_SAMPLE_ROWS = 2000
DEFAULT_MIN_INTERVAL_HOURS = 24


def _sha256(path: str) -> Optional[str]:
    if not os.path.exists(path):
        return None
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def _seed_sample(matrix: np.ndarray, max_rows: int = MAX_SAMPLE_ROWS) -> np.ndarray:
    if matrix.shape[0] <= max_rows:
        return matrix
    rng = np.random.RandomState(42)
    idx = np.sort(rng.choice(matrix.shape[0], size=max_rows, replace=False))
    return matrix[idx]


def _empty_report(reason: str) -> Dict[str, Any]:
    return {
        "status": "unavailable",
        "decision": DECISION_NONE,
        "reasons": [reason],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def build_report(
    dataset_path: str = DATASET_PATH,
    imputer_path: str = IMPUTER_PATH,
    window_days: int = 30,
    max_rows: int = MAX_SAMPLE_ROWS,
    thresholds: DriftThresholds = DriftThresholds(),
) -> Dict[str, Any]:
    """Measure distribution shift between the reference era and the recent window."""
    if not os.path.exists(dataset_path):
        return _empty_report(f"dataset missing: {dataset_path}")
    try:
        import pandas as pd
    except Exception as exc:  # pragma: no cover - pandas is a core dependency
        return _empty_report(f"pandas unavailable: {exc}")

    try:
        df = pd.read_parquet(dataset_path)
    except Exception as exc:
        return _empty_report(f"dataset unreadable: {exc}")

    missing_cols = [c for c in ACTIVITY_COLS if c not in df.columns]
    if missing_cols or "day" not in df.columns:
        return _empty_report(f"dataset schema mismatch (missing {missing_cols or ['day']})")

    max_day = int(df["day"].max())
    cutoff = max_day - max(1, int(window_days))
    reference_df = df[df["day"] <= cutoff]
    current_df = df[df["day"] > cutoff]

    # A pathological window (e.g. very few days) falls back to the last decile
    # so the comparison stays statistically meaningful.
    if len(current_df) < 50 or len(reference_df) < 50:
        cut = int(len(df) * 0.9)
        reference_df, current_df = df.iloc[:cut], df.iloc[cut:]

    reference = _seed_sample(reference_df[ACTIVITY_COLS].to_numpy(dtype=float), max_rows)
    current = _seed_sample(current_df[ACTIVITY_COLS].to_numpy(dtype=float), max_rows)

    imputer = CarbonImputer.load(imputer_path) if os.path.exists(imputer_path) else None
    ref_recon = neural_reconstruction_mae(imputer, reference)
    cur_recon = neural_reconstruction_mae(imputer, current)

    report = evaluate_drift(
        reference,
        current,
        ACTIVITY_COLS,
        recon_mae_reference=ref_recon,
        recon_mae_current=cur_recon,
        thresholds=thresholds,
    ).to_dict()

    from carbonq.core.calculation_engine import MODEL_VERSION
    from carbonq.models.forecast_engine import FORECAST_MODEL_VERSION

    report.update(
        {
            "status": "ok",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "window_days": window_days,
            "reference_days": [int(reference_df["day"].min()), int(reference_df["day"].max())],
            "current_days": [int(current_df["day"].min()), int(current_df["day"].max())],
            "model_version": MODEL_VERSION,
            "forecast_model_version": FORECAST_MODEL_VERSION,
            "artifacts": {
                "carbon_autoencoder.pt": _sha256(imputer_path),
                "dataset": _sha256(dataset_path),
            },
            "thresholds": thresholds.__dict__,
        }
    )
    return report


def _write_report(report: Dict[str, Any], report_dir: Optional[str] = None) -> str:
    directory = report_dir or AUTOMATION_DIR
    history = os.path.join(directory, "history")
    os.makedirs(history, exist_ok=True)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    with open(os.path.join(history, f"drift_{stamp}.json"), "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, sort_keys=True)
    latest = os.path.join(directory, "latest.json")
    with open(latest, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, sort_keys=True)
    return latest


def _read_state() -> Dict[str, Any]:
    if not os.path.exists(STATE_PATH):
        return {}
    try:
        with open(STATE_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {}


def _last_retrain_at() -> Optional[datetime]:
    raw = _read_state().get("last_retrain_at")
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None


def can_retrain(min_interval_hours: int = DEFAULT_MIN_INTERVAL_HOURS) -> bool:
    last = _last_retrain_at()
    if last is None:
        return True
    return datetime.now(timezone.utc) - last >= timedelta(hours=min_interval_hours)


def _last_retrain_snapshot() -> Optional[Dict[str, Any]]:
    history = _read_state().get("retrain_history", [])
    return history[-1] if history else None


def _made_progress(report: Dict[str, Any]) -> bool:
    """True when drift materially improved since the last automated retrain.

    Retraining a model against a moving population should be judged by outcome,
    not activity: if the same signals persist, a further automatic retrain is a
    loop. The caller escalates to a human instead.
    """
    previous = _last_retrain_snapshot()
    if previous is None:
        return True
    previous_psi = float(previous.get("max_psi", 0.0))
    if previous_psi <= 0.0:
        return True
    return float(report.get("max_psi", 0.0)) < previous_psi * 0.95


def _mark_retrain(report: Dict[str, Any]) -> None:
    os.makedirs(AUTOMATION_DIR, exist_ok=True)
    state = _read_state()
    now = datetime.now(timezone.utc).isoformat()
    state["last_retrain_at"] = now
    history = state.get("retrain_history", [])
    history.append(
        {
            "at": now,
            "max_psi": report.get("max_psi", 0.0),
            "outlier_rate": report.get("outlier_rate", 0.0),
            "recon_ratio": report.get("recon_ratio"),
        }
    )
    state["retrain_history"] = history[-20:]
    with open(STATE_PATH, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)


def _retrain(use_live_data: bool = True) -> Dict[str, Any]:
    """Run the canonical training pipeline, then re-register the artifacts."""
    from carbonq.train import run_training_pipeline

    started = datetime.now(timezone.utc).isoformat()
    run_training_pipeline(num_personas=250, num_days=180, use_live_data=use_live_data)
    registration = subprocess.run(
        [sys.executable, os.path.join("scripts", "register_model.py")],
        cwd=_REPO_ROOT,
        capture_output=True,
        text=True,
    )
    return {
        "started_at": started,
        "finished_at": datetime.now(timezone.utc).isoformat(),
        "registration_exit_code": registration.returncode,
        "registration_stdout": registration.stdout.strip()[-4000:],
        "registration_stderr": registration.stderr.strip()[-4000:],
    }


def run_cycle(
    retrain: bool = False,
    window_days: int = 30,
    min_interval_hours: int = DEFAULT_MIN_INTERVAL_HOURS,
    thresholds: DriftThresholds = DriftThresholds(),
    dataset_path: str = DATASET_PATH,
    imputer_path: str = IMPUTER_PATH,
) -> Dict[str, Any]:
    """Measure drift, persist the report, and retrain only when policy allows."""
    report = build_report(
        dataset_path=dataset_path,
        imputer_path=imputer_path,
        window_days=window_days,
        thresholds=thresholds,
    )

    retrain_requested = bool(retrain) and report.get("decision") == DECISION_RETRAIN
    if retrain_requested and not can_retrain(min_interval_hours):
        report["retrain"] = {
            "performed": False,
            "skipped_reason": f"last retrain within {min_interval_hours}h window",
        }
    elif retrain_requested and not _made_progress(report):
        report["retrain"] = {
            "performed": False,
            "skipped_reason": "drift unchanged since last retrain",
        }
        report["escalation"] = "manual_review_required"
    elif retrain_requested:
        try:
            report["retrain"] = {"performed": True, **_retrain()}
            _mark_retrain(report)
        except Exception as exc:
            report["retrain"] = {"performed": False, "error": str(exc)}
    else:
        report["retrain"] = {
            "performed": False,
            "skipped_reason": (
                "retrain not requested"
                if not retrain
                else f"drift decision is '{report.get('decision')}'"
            ),
        }

    latest = _write_report(report)
    report["report_path"] = latest
    return report


__all__ = [
    "AUTOMATION_DIR",
    "DEFAULT_MIN_INTERVAL_HOURS",
    "DATASET_PATH",
    "IMPUTER_PATH",
    "LATEST_PATH",
    "build_report",
    "can_retrain",
    "run_cycle",
]
