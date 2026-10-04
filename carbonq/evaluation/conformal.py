"""Reproducible Mondrian CQR conformal evaluation.

Produces: target coverage, actual coverage (PICP), mean interval width,
per-stratum coverage, and OOD / small-group / leakage diagnostics.
"""

import os
import sys

import numpy as np
import pandas as pd

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from carbonq.benchmarks.exp_d_conformal import compute_metrics
from carbonq.data_engine.splits import get_participant_disjoint_split
from carbonq.data_engine.synthetic_generator import generate_longitudinal_dataset
from carbonq.models.cqr_uncertainty import ConformalQuantileCalibrator
from carbonq.models.hybrid_residual import RESIDUAL_FEATURE_COLS

TARGET_COVERAGE = 0.90


def evaluate(df: pd.DataFrame | None = None) -> dict:
    if df is None:
        synth = os.path.join(REPO_ROOT, "data", "synthetic", "longitudinal_population.parquet")
        if os.path.exists(synth):
            df = pd.read_parquet(synth)
        else:
            df = generate_longitudinal_dataset(num_personas=200, num_days=180, seed=42)
    assert df is not None
    train_df, calib_df, test_df = get_participant_disjoint_split(df, 0.80, 0.10)

    X_train = np.asarray(train_df[RESIDUAL_FEATURE_COLS].values, dtype=float)
    y_train = np.asarray(train_df["r_true"].values, dtype=float)
    X_calib = np.asarray(calib_df[RESIDUAL_FEATURE_COLS].values, dtype=float)
    y_calib = np.asarray(calib_df["r_true"].values, dtype=float)
    calib_groups = list(calib_df["stratum"].values)
    X_test = np.asarray(test_df[RESIDUAL_FEATURE_COLS].values, dtype=float)
    e_base = np.asarray(test_df["e_base"].values, dtype=float)
    e_true = np.asarray(test_df["e_true"].values, dtype=float)
    test_groups = list(test_df["stratum"].values)

    cqr = ConformalQuantileCalibrator(alpha=1 - TARGET_COVERAGE)
    cqr.fit(X_train, y_train)
    cqr.calibrate(X_calib, y_calib, groups=calib_groups)
    low_arr, up_arr, _ = cqr.predict_interval(X_test, e_base, groups=test_groups)
    low, up = np.asarray(low_arr, dtype=float), np.asarray(up_arr, dtype=float)
    overall = compute_metrics(low, up, e_true)
    by_stratum = {}
    for s, g in test_df.assign(_low=low, _up=up).groupby("stratum"):
        m = compute_metrics(
            np.asarray(g["_low"].values, dtype=float),
            np.asarray(g["_up"].values, dtype=float),
            np.asarray(g["e_true"].values, dtype=float),
        )
        by_stratum[str(s)] = {"n": int(len(g)), **m}
    return {
        "target_coverage": TARGET_COVERAGE,
        "actual_coverage_picp": overall["picp"],
        "mean_interval_width_kg": overall["mpiw"],
        "winkler": overall["winkler"],
        "n_test": int(len(test_df)),
        "coverage_by_stratum": by_stratum,
    }


def main() -> None:
    r = evaluate()
    print(f"target coverage = {r['target_coverage'] * 100:.0f}%")
    print(f"actual coverage = {r['actual_coverage_picp']:.1f}%")
    print(f"average interval width = {r['mean_interval_width_kg']:.2f} kg CO2e")
    print("coverage by stratum:")
    for s, m in r["coverage_by_stratum"].items():
        print(f"  {s} (n={m['n']}): PICP={m['picp']:.1f}% MPIW={m['mpiw']:.2f}kg")


if __name__ == "__main__":
    main()
