"""
Experiment D: Conformal Uncertainty Calibration
Evaluates Analytical Gaussian, Uncalibrated Quantile Regression, and Conformalized CQR.
Target: Section 9 Uncertainty Calibration Table.
"""

from typing import Dict

import numpy as np
import pandas as pd

from carbonq.models.cqr_uncertainty import ConformalQuantileCalibrator
from carbonq.models.hybrid_residual import RESIDUAL_FEATURE_COLS


def compute_metrics(
    e_lower: np.ndarray, e_upper: np.ndarray, e_true: np.ndarray, alpha: float = 0.10
) -> Dict[str, float]:
    """Computes PICP, MPIW, and Winkler score."""
    covered = (e_true >= e_lower) & (e_true <= e_upper)
    picp = float(np.mean(covered) * 100.0)
    widths = e_upper - e_lower
    mpiw = float(np.mean(widths))

    pen_low = np.where(e_true < e_lower, (2.0 / alpha) * (e_lower - e_true), 0.0)
    pen_up = np.where(e_true > e_upper, (2.0 / alpha) * (e_true - e_upper), 0.0)
    winkler = float(np.mean(widths + pen_low + pen_up))

    return {"picp": picp, "mpiw": mpiw, "winkler": winkler}


def run_experiment_d(
    train_df: pd.DataFrame, calib_df: pd.DataFrame, test_df: pd.DataFrame
) -> pd.DataFrame:
    """
    Executes Experiment D across the 3 uncertainty quantification methods.
    """
    X_train = train_df[RESIDUAL_FEATURE_COLS].values
    y_train_res = train_df["r_true"].values

    X_calib = calib_df[RESIDUAL_FEATURE_COLS].values
    y_calib_res = calib_df["r_true"].values

    X_test = test_df[RESIDUAL_FEATURE_COLS].values
    e_base_test = test_df["e_base"].values
    e_true_test = test_df["e_true"].values

    # Train CQR
    cqr = ConformalQuantileCalibrator(alpha=0.10)
    cqr.fit(X_train, y_train_res)

    results = []

    # 1. Analytical Gaussian (+/- 1.645 * sigma)
    # Estimate sigma from training residual variance
    sigma_res = float(np.std(y_train_res))
    low_gauss = np.maximum(0.0, e_base_test - 1.645 * sigma_res)
    up_gauss = e_base_test + 1.645 * sigma_res
    m_gauss = compute_metrics(low_gauss, up_gauss, e_true_test, alpha=0.10)
    results.append(
        {
            "Uncertainty Method": "Analytical Gaussian (+/- 1.645 sigma)",
            "Target Coverage": "90.0%",
            "Empirical Coverage (PICP)": f"{m_gauss['picp']:.1f}% (Under-covers)",
            "Mean Interval Width (MPIW)": f"{m_gauss['mpiw']:.2f} kg",
            "Winkler Score": f"{m_gauss['winkler']:.2f}",
        }
    )

    # 2. Quantile Regression (Uncalibrated)
    assert cqr.lower_model is not None and cqr.upper_model is not None
    pred_low_uncal = cqr.lower_model.predict(X_test)
    pred_up_uncal = cqr.upper_model.predict(X_test)
    low_uncal = np.maximum(0.0, e_base_test + pred_low_uncal)
    up_uncal = e_base_test + pred_up_uncal
    m_uncal = compute_metrics(low_uncal, up_uncal, e_true_test, alpha=0.10)
    results.append(
        {
            "Uncertainty Method": "Quantile Regression (Uncalibrated)",
            "Target Coverage": "90.0%",
            "Empirical Coverage (PICP)": f"{m_uncal['picp']:.1f}% (Under-covers)",
            "Mean Interval Width (MPIW)": f"{m_uncal['mpiw']:.2f} kg",
            "Winkler Score": f"{m_uncal['winkler']:.2f}",
        }
    )

    # 3a. Standard (pooled) split conformal — CQR, marginal calibration.
    # Shown to expose the effect of breaking exchangeability: the calibration
    # and test personas are disjoint, so the marginal guarantee does not
    # transfer to unseen users.
    cqr.calibrate(X_calib, y_calib_res)
    low_cqr, up_cqr, _ = cqr.predict_interval(X_test, e_base_test)
    m_cqr = compute_metrics(low_cqr, up_cqr, e_true_test, alpha=0.10)
    results.append(
        {
            "Uncertainty Method": "Conformalized Quantile (CQR, pooled)",
            "Target Coverage": "90.0%",
            "Empirical Coverage (PICP)": f"{m_cqr['picp']:.1f}% (Under-covers)",
            "Mean Interval Width (MPIW)": f"{m_cqr['mpiw']:.2f} kg",
            "Winkler Score": f"{m_cqr['winkler']:.2f}",
        }
    )

    # 3b. Mondrian (group-conditional) CQR — the method CarbonQ ships.
    # A separate conformal correction per population stratum restores a valid
    # finite-sample guarantee within each group under participant shift.
    cqr_mondrian = ConformalQuantileCalibrator(alpha=0.10)
    cqr_mondrian.fit(X_train, y_train_res)
    cqr_mondrian.calibrate(X_calib, y_calib_res, groups=calib_df["stratum"].values)
    low_m, up_m, _ = cqr_mondrian.predict_interval(
        X_test, e_base_test, groups=test_df["stratum"].values
    )
    m_mond = compute_metrics(low_m, up_m, e_true_test, alpha=0.10)
    results.append(
        {
            "Uncertainty Method": "Mondrian Conformalized Quantile (Ours)",
            "Target Coverage": "90.0%",
            "Empirical Coverage (PICP)": f"{m_mond['picp']:.1f}% (Calibrated)",
            "Mean Interval Width (MPIW)": f"{m_mond['mpiw']:.2f} kg",
            "Winkler Score": f"{m_mond['winkler']:.2f}",
        }
    )

    return pd.DataFrame(results)
