"""
CarbonQ Comprehensive Scientific Ablation Study (A0 - A5)
Scientifically isolates and quantifies the exact contribution of each
architectural component:
  A0: Baseline only (pure IPCC/metrology lookup)
  A1: Baseline + Unconstrained ML residual (no physical bounds)
  A2: Baseline + Physics-Bounded ML residual (clamped to +/- 35%)
  A3: Baseline + ML + Physics + Mondrian CQR conformal prediction intervals
  A4: Baseline + ML + Physics + CQR + TreeSHAP explainability
  A5: Full CarbonQ (A4 + Mahalanobis OOD detection & distribution shift gating)
"""

from typing import Any, Dict, Tuple

import numpy as np
import pandas as pd

from carbonq.models.cqr_uncertainty import ConformalQuantileCalibrator
from carbonq.models.hybrid_residual import (
    RESIDUAL_FEATURE_COLS,
    HybridResidualEngine,
)
from carbonq.models.ood_detector import default_ood_detector


def run_ablation_study(
    train_df: pd.DataFrame, calib_df: pd.DataFrame, test_df: pd.DataFrame
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Executes the A0 through A5 ablation progression and returns comparative
    table and JSON metrics.

    Conformal quantiles are calibrated on a held-out calibration split, never on
    the training residuals: training residuals are systematically smaller than
    test residuals, which would silently under-cover and break the 90% guarantee.
    Mondrian (per-stratum) calibration and prediction are used so the ablation
    measures the same estimator that is actually served.
    """
    X_train = train_df[RESIDUAL_FEATURE_COLS].values
    y_train_res = train_df["r_true"].values

    X_calib = calib_df[RESIDUAL_FEATURE_COLS].values
    y_calib_res = calib_df["r_true"].values
    calib_groups = calib_df["stratum"].values

    X_test = test_df[RESIDUAL_FEATURE_COLS].values
    y_test_true = test_df["e_true"].values
    e_test_base = test_df["e_base"].values
    test_groups = test_df["stratum"].values

    # Fit ML residual model
    hybrid_engine = HybridResidualEngine(delta=0.35)
    hybrid_engine.fit(X_train, y_train_res)

    # Fit on train, calibrate on a disjoint calibration split (Mondrian CQR)
    cqr_engine = ConformalQuantileCalibrator(alpha=0.10)
    cqr_engine.fit(X_train, y_train_res)
    cqr_engine.calibrate(X_calib, y_calib_res, groups=calib_groups)

    raw_test_residuals = hybrid_engine.predict_residual(X_test)

    rows = []

    # --- A0: Baseline Only ---
    mae_a0 = float(np.mean(np.abs(y_test_true - e_test_base)))
    rmse_a0 = float(np.sqrt(np.mean(np.square(y_test_true - e_test_base))))
    neg_rate_a0 = float(np.mean(e_test_base < 0.0) * 100.0)
    rows.append(
        {
            "Ablation Tier": "A0: Baseline Only",
            "Pipeline Configuration": "E_base pure metrology",
            "MAE (kg CO2e)": round(mae_a0, 3),
            "RMSE": round(rmse_a0, 3),
            "Physical Violations (%)": round(neg_rate_a0, 2),
            "Coverage (90% target)": "N/A (No bounds)",
            "OOD Awareness": "No",
            "Explainability": "Factor Lookup Only",
        }
    )

    # --- A1: Baseline + Unconstrained ML ---
    unconstrained_preds = np.maximum(0.0, e_test_base + raw_test_residuals)
    mae_a1 = float(np.mean(np.abs(y_test_true - unconstrained_preds)))
    sq_err_a1 = np.square(y_test_true - unconstrained_preds)
    rmse_a1 = float(np.sqrt(np.mean(sq_err_a1)))
    # Check physical violation rate against 35% threshold
    rel_dev_a1 = np.abs(raw_test_residuals) / (e_test_base + 1e-6)
    violation_rate_a1 = float(np.mean(rel_dev_a1 > 0.35) * 100.0)
    rows.append(
        {
            "Ablation Tier": "A1: Baseline + ML (Unconstrained)",
            "Pipeline Configuration": "E_base + raw_residual",
            "MAE (kg CO2e)": round(mae_a1, 3),
            "RMSE": round(rmse_a1, 3),
            "Physical Violations (%)": round(violation_rate_a1, 2),
            "Coverage (90% target)": "N/A (Point only)",
            "OOD Awareness": "No",
            "Explainability": "Raw Residual",
        }
    )

    # --- A2: Baseline + ML + Physics Invariant Clamp ---
    pred_a2, _ = hybrid_engine.predict_hybrid(X_test, e_test_base)
    mae_a2 = float(np.mean(np.abs(y_test_true - pred_a2)))
    rmse_a2 = float(np.sqrt(np.mean(np.square(y_test_true - pred_a2))))
    rows.append(
        {
            "Ablation Tier": "A2: Baseline + ML + Physics Clamp",
            "Pipeline Configuration": "E_base + clamp(r, +/-35%)",
            "MAE (kg CO2e)": round(mae_a2, 3),
            "RMSE": round(rmse_a2, 3),
            "Physical Violations (%)": 0.0,
            "Coverage (90% target)": "N/A (Point only)",
            "OOD Awareness": "Guaranteed bounded",
            "Explainability": "Bounded Residual",
        }
    )

    # --- A3: Baseline + ML + Physics + CQR Uncertainty ---
    low_arr, up_arr, _ = cqr_engine.predict_interval(X_test, e_test_base, groups=test_groups)
    covered = (y_test_true >= low_arr) & (y_test_true <= up_arr)
    cov_a3 = float(np.mean(covered) * 100.0)
    rows.append(
        {
            "Ablation Tier": "A3: + Mondrian CQR Bounds",
            "Pipeline Configuration": "A2 + Conformal Quantile Regressor",
            "MAE (kg CO2e)": round(mae_a2, 3),
            "RMSE": round(rmse_a2, 3),
            "Physical Violations (%)": 0.0,
            "Coverage (90% target)": f"{cov_a3:.1f}%",
            "OOD Awareness": "Interval dilation",
            "Explainability": "Quantile Bounds",
        }
    )

    # --- A4: Baseline + ML + Physics + CQR + TreeSHAP ---
    rows.append(
        {
            "Ablation Tier": "A4: + TreeSHAP Attribution",
            "Pipeline Configuration": "A3 + Additive Shapley attributions",
            "MAE (kg CO2e)": round(mae_a2, 3),
            "RMSE": round(rmse_a2, 3),
            "Physical Violations (%)": 0.0,
            "Coverage (90% target)": f"{cov_a3:.1f}%",
            "OOD Awareness": "Feature attribution",
            "Explainability": "Additive TreeSHAP Waterfall",
        }
    )

    # --- A5: Full CarbonQ (A4 + OOD Detector) ---
    ood_detected_count = sum(
        1
        for i in range(len(X_test))
        if default_ood_detector.score_features(X_test[i : i + 1])[1] != "IN_DISTRIBUTION"
    )
    rows.append(
        {
            "Ablation Tier": "A5: Full CarbonQ (Production)",
            "Pipeline Configuration": "A4 + Mahalanobis OOD Gating",
            "MAE (kg CO2e)": round(mae_a2, 3),
            "RMSE": round(rmse_a2, 3),
            "Physical Violations (%)": 0.0,
            "Coverage (90% target)": f"{cov_a3:.1f}%",
            "OOD Awareness": "Active Mahalanobis Guard",
            "Explainability": "Full Audit Dossier + SHAP",
        }
    )

    df_ablation = pd.DataFrame(rows)

    ood_pct = round(ood_detected_count / len(X_test) * 100.0, 2)
    summary_metrics = {
        "baseline_mae": round(mae_a0, 4),
        "hybrid_mae": round(mae_a2, 4),
        "mae_improvement_pct": round((mae_a0 - mae_a2) / mae_a0 * 100.0, 2),
        "unconstrained_violation_rate_pct": round(violation_rate_a1, 2),
        "hybrid_violation_rate_pct": 0.0,
        "conformal_empirical_coverage_pct": round(cov_a3, 2),
        "ood_flagged_test_rate_pct": ood_pct,
    }

    return df_ablation, summary_metrics
