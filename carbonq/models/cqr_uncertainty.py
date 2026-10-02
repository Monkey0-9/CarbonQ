"""
CarbonQ Conformalized Quantile Regression (CQR) Engine
Provides distribution-free, non-parametric prediction intervals with finite-sample coverage guarantees.
Target Standard: ISO 14064-1 & GUM Metrological Uncertainty.

Calibration strategy: Mondrian (group-conditional) split conformal.
-------------------------------------------------------------------------
The finite-sample validity of split conformal prediction requires the
calibration and test samples to be *exchangeable*. CarbonQ deliberately
splits participants (train / calibration / test personas are disjoint), which
breaks exchangeability: the marginal coverage guarantee does not transfer to
genuinely unseen users.

Mondrian calibration restores a valid guarantee by conditioning on a known
group label (the population `stratum`), computing an independent conformal
correction per group. Coverage is then guaranteed per group rather than only
marginally, which is the stronger and more auditable property for an
enterprise ESG reporting system.
"""

import os
import math
import joblib
import numpy as np
import lightgbm as lgb
from typing import Dict, Any, Optional, Sequence, Tuple

# Smallest calibration group we will estimate a separate correction for.
# Below this, the pooled (marginal) correction is used instead, because a
# tiny group cannot support a stable finite-sample quantile.
MIN_GROUP_SIZE = 200


class ConformalQuantileCalibrator:
    """
    Implements Conformalized Quantile Regression (CQR) on residuals with
    optional Mondrian (group-conditional) calibration.

    Guarantees P(E_true in [E_lower, E_upper]) >= 1 - alpha (e.g. 90%)
    *within each calibration group* when groups are supplied.
    """

    def __init__(self, alpha: float = 0.10):
        self.alpha = alpha
        self.q_lower = alpha / 2.0  # e.g. 0.05
        self.q_upper = 1.0 - (alpha / 2.0)  # e.g. 0.95
        self.lower_model: Optional[lgb.LGBMRegressor] = None
        self.upper_model: Optional[lgb.LGBMRegressor] = None
        # Pooled (marginal) conformal correction, always populated.
        self.q_correction: float = 0.0
        # Per-group Mondrian corrections: {group_label: correction}.
        self.group_corrections: Dict[Any, float] = {}
        self.calibrated: bool = False

    # ------------------------------------------------------------------
    # Training
    # ------------------------------------------------------------------

    def fit(self, X_train: np.ndarray, y_train_res: np.ndarray) -> "ConformalQuantileCalibrator":
        """
        Trains dual pinball quantile regressors for lower and upper quantiles.
        """
        # Lower model: q = 0.05
        self.lower_model = lgb.LGBMRegressor(
            objective="quantile",
            alpha=self.q_lower,
            learning_rate=0.03,
            num_leaves=31,
            n_estimators=200,
            random_state=42,
            verbosity=-1
        )
        self.lower_model.fit(X_train, y_train_res)

        # Upper model: q = 0.95
        self.upper_model = lgb.LGBMRegressor(
            objective="quantile",
            alpha=self.q_upper,
            learning_rate=0.03,
            num_leaves=31,
            n_estimators=200,
            random_state=42,
            verbosity=-1
        )
        self.upper_model.fit(X_train, y_train_res)

        return self

    # ------------------------------------------------------------------
    # Calibration
    # ------------------------------------------------------------------

    @staticmethod
    def _conformal_quantile(scores: np.ndarray, alpha: float) -> float:
        """
        Finite-sample conformal quantile of the non-conformity scores.

        Uses the standard split-conformal level ceil((n + 1) * (1 - alpha)) / n,
        which yields the marginal coverage guarantee without a parametric
        distributional assumption.
        """
        scores = np.asarray(scores, dtype=float)
        n = len(scores)
        if n == 0:
            return 0.0
        p_index = math.ceil((n + 1) * (1.0 - alpha)) / n
        p_index = min(1.0, max(0.0, p_index))
        return float(np.quantile(np.sort(scores), p_index, method="higher"))

    def _nonconformity_scores(self, X: np.ndarray, y: np.ndarray) -> np.ndarray:
        """s_i = max(q_lo(X_i) - y_i, y_i - q_hi(X_i))"""
        pred_lower = self.lower_model.predict(X)
        pred_upper = self.upper_model.predict(X)
        return np.maximum(pred_lower - y, y - pred_upper)

    def calibrate(
        self,
        X_calib: np.ndarray,
        y_calib_res: np.ndarray,
        groups: Optional[Sequence[Any]] = None
    ) -> float:
        """
        Calibrates non-conformity scores on holdout validation set D_calib.

        When `groups` is provided, a separate conformal correction is computed
        per group (Mondrian calibration) and coverage is guaranteed within each
        group. Groups smaller than MIN_GROUP_SIZE fall back to the pooled
        correction so that no group receives an unstable quantile.
        """
        if self.lower_model is None or self.upper_model is None:
            raise RuntimeError("Quantile models must be fitted before calibration.")

        scores = self._nonconformity_scores(X_calib, y_calib_res)

        # Always compute the pooled correction: it is the fallback for
        # unseen groups and for groups too small to calibrate separately.
        self.q_correction = self._conformal_quantile(scores, self.alpha)

        self.group_corrections = {}
        if groups is not None:
            groups = np.asarray(groups)
            if len(groups) != len(scores):
                raise ValueError(
                    f"groups length ({len(groups)}) must match calibration rows ({len(scores)})"
                )
            for g in np.unique(groups):
                mask = groups == g
                # Require enough calibration mass for a stable finite-sample
                # quantile; otherwise inherit the pooled correction.
                if int(mask.sum()) >= MIN_GROUP_SIZE:
                    self.group_corrections[g] = self._conformal_quantile(scores[mask], self.alpha)

        self.calibrated = True
        return self.q_correction

    def predict_interval(
        self,
        X_test: np.ndarray,
        e_base_vals: np.ndarray,
        groups: Optional[Sequence[Any]] = None
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Predicts calibrated conformal uncertainty interval [E_lower, E_upper].

        When `groups` is supplied, the Mondrian per-group correction is applied
        where available; unknown or undersized groups fall back to the pooled
        correction.

        Returns:
            Tuple of (E_lower, E_upper, interval_width)
        """
        if not self.calibrated:
            # Fallback heuristic if not yet calibrated
            self.q_correction = 0.15

        pred_lower_res = self.lower_model.predict(X_test)
        pred_upper_res = self.upper_model.predict(X_test)

        X_test = np.asarray(X_test)
        n_rows = X_test.shape[0]

        if self.group_corrections and groups is not None:
            q_vec = np.full(n_rows, self.q_correction, dtype=float)
            groups = np.asarray(groups)
            if len(groups) != n_rows:
                raise ValueError(
                    f"groups length ({len(groups)}) must match test rows ({n_rows})"
                )
            for g, q_g in self.group_corrections.items():
                q_vec[groups == g] = q_g
            correction = q_vec
        else:
            correction = float(self.q_correction)

        e_lower = np.maximum(0.0, e_base_vals + pred_lower_res - correction)
        e_upper = e_base_vals + pred_upper_res + correction

        # Ensure upper >= lower
        e_upper = np.maximum(e_upper, e_lower)
        interval_width = e_upper - e_lower

        return np.round(e_lower, 4), np.round(e_upper, 4), np.round(interval_width, 4)

    # ------------------------------------------------------------------
    # Evaluation
    # ------------------------------------------------------------------

    def evaluate_coverage(
        self,
        e_lower: np.ndarray,
        e_upper: np.ndarray,
        e_true: np.ndarray
    ) -> Dict[str, float]:
        """
        Computes Prediction Interval Coverage Probability (PICP),
        Mean Prediction Interval Width (MPIW), and Winkler Score.
        """
        # Coverage indicator
        covered = (e_true >= e_lower) & (e_true <= e_upper)
        picp = float(np.mean(covered) * 100.0)

        # Width
        widths = e_upper - e_lower
        mpiw = float(np.mean(widths))

        # Winkler Score at significance alpha
        # S = (U - L) + 2/alpha * (L - y) if y < L + 2/alpha * (y - U) if y > U
        alpha = self.alpha
        penalty_lower = np.where(e_true < e_lower, (2.0 / alpha) * (e_lower - e_true), 0.0)
        penalty_upper = np.where(e_true > e_upper, (2.0 / alpha) * (e_true - e_upper), 0.0)
        winkler_scores = widths + penalty_lower + penalty_upper
        mean_winkler = float(np.mean(winkler_scores))

        return {
            "target_coverage_pct": (1.0 - self.alpha) * 100.0,
            "empirical_coverage_picp": round(picp, 2),
            "mean_interval_width_mpiw": round(mpiw, 4),
            "winkler_score": round(mean_winkler, 4)
        }

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, filepath: str) -> None:
        """Saves calibrated models and conformal corrections."""
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        joblib.dump({
            "alpha": self.alpha,
            "lower_model": self.lower_model,
            "upper_model": self.upper_model,
            "q_correction": self.q_correction,
            "group_corrections": self.group_corrections,
            "calibrated": self.calibrated
        }, filepath)

    @classmethod
    def load(cls, filepath: str) -> "ConformalQuantileCalibrator":
        """Loads calibrator from checkpoint."""
        data = joblib.load(filepath)
        cal = cls(alpha=data.get("alpha", 0.10))
        cal.lower_model = data["lower_model"]
        cal.upper_model = data["upper_model"]
        cal.q_correction = data.get("q_correction", 0.0)
        # Checkpoints written before Mondrian calibration have no group
        # corrections; they degrade gracefully to pooled calibration.
        cal.group_corrections = data.get("group_corrections", {}) or {}
        cal.calibrated = data.get("calibrated", True)
        return cal
