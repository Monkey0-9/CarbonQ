"""
Experiment E: Out-Of-Distribution (OOD) & Distribution Shift Detection Benchmark
Systematically evaluates the Mahalanobis distance manifold density estimator and physical
guardrails across In-Distribution, Covariate-Shift, and Severe Anomaly regimes.
Target: ISO 14064-3 Metrological Guardrails & NIST AI RMF Reliability Benchmark.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from carbonq.models.hybrid_residual import RESIDUAL_FEATURE_COLS
from carbonq.models.ood_detector import default_ood_detector


def run_experiment_e(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Executes Experiment E across 4 distribution regimes:
      1. In-Distribution (Nominal Test Partition)
      2. Near-OOD: Moderate Climate & Traffic Shift
      3. Far-OOD: Extreme Atmospheric & Urban Gridlock Shock
      4. Physical Anomaly: Unplausible Telemetry Spikes
    """
    # 1. In-Distribution Cohort
    X_test_id = test_df[RESIDUAL_FEATURE_COLS].values

    # 2. Near-OOD Cohort: Covariate shift (elevated temperature + moderate congestion)
    df_near = test_df.copy()
    temp_col = "temp_ambient" if "temp_ambient" in df_near.columns else "ambient_temp_c"
    dev_col = "temp_dev" if "temp_dev" in df_near.columns else "temp_deviation"
    df_near[temp_col] = np.clip(df_near[temp_col] + 7.5, 10.0, 39.0)
    df_near["congestion_index"] = np.clip(df_near["congestion_index"] * 1.35, 1.0, 1.85)
    df_near[dev_col] = np.abs(df_near[temp_col] - 22.0)
    X_test_near = df_near[RESIDUAL_FEATURE_COLS].values

    # 3. Far-OOD Cohort: Extreme heatwave (> 42C) and severe gridlock (> 2.0)
    df_far = test_df.copy()
    df_far[temp_col] = 43.5
    df_far["congestion_index"] = 2.2
    df_far[dev_col] = 21.5
    df_far["km_car"] = df_far["km_car"] * 2.2
    X_test_far = df_far[RESIDUAL_FEATURE_COLS].values

    # 4. Physical Hard-Boundary Anomaly: Sensor telemetry corruption / extreme outliers
    df_anomaly = test_df.head(min(len(test_df), 500)).copy()
    df_anomaly["km_car"] = 1200.0
    df_anomaly["kwh_elec"] = 650.0
    df_anomaly["e_base"] = 320.0
    X_test_anomaly = df_anomaly[RESIDUAL_FEATURE_COLS].values

    cohorts = [
        ("Nominal Holdout (In-Distribution)", X_test_id, "Standard Metrological Ingestion"),
        (
            "Moderate Climate & Traffic Shift (Near-OOD)",
            X_test_near,
            "Widen CQR Interval (+15%), Retain Point Estimate",
        ),
        (
            "Severe Heatwave & Gridlock Shock (Far-OOD)",
            X_test_far,
            "Widen CQR Interval (+35%), Lower Confidence to 70%",
        ),
        (
            "Extreme Physical Telemetry Anomaly (Hard-OOD)",
            X_test_anomaly,
            "Trigger FAR_OOD Alarm, Flag Physical Breach",
        ),
    ]

    rows: List[Dict[str, Any]] = []
    summary_metrics: Dict[str, Any] = {}

    for name, X_cohort, action in cohorts:
        scores: List[float] = []
        statuses: List[str] = []
        confs: List[str] = []

        for i in range(len(X_cohort)):
            feat_vec = X_cohort[i : i + 1]
            sc, st, cf, _ = default_ood_detector.score_features(feat_vec)
            scores.append(sc)
            statuses.append(st)
            confs.append(cf)

        n = len(scores)
        pct_id = round(sum(s == "IN_DISTRIBUTION" for s in statuses) / n * 100.0, 1)
        pct_near = round(sum(s == "NEAR_OOD" for s in statuses) / n * 100.0, 1)
        pct_far = round(sum(s == "FAR_OOD" for s in statuses) / n * 100.0, 1)
        mean_score = round(float(np.mean(scores)), 2)

        rows.append(
            {
                "Evaluation Cohort / Regime": name,
                "Sample Count": n,
                "Mean Mahalanobis Score": mean_score,
                "In-Distribution (%)": f"{pct_id}%",
                "Near-OOD (%)": f"{pct_near}%",
                "Far-OOD (%)": f"{pct_far}%",
                "Mitigation Protocol": action,
            }
        )

        summary_metrics[name] = {
            "sample_count": n,
            "mean_mahalanobis_score": mean_score,
            "in_distribution_pct": pct_id,
            "near_ood_pct": pct_near,
            "far_ood_pct": pct_far,
        }

    df_results = pd.DataFrame(rows)
    return df_results, summary_metrics
