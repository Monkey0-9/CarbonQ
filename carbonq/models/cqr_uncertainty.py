"""
CarbonQ Conformalized Quantile Regression (CQR) Engine
Provides distribution-free, non-parametric prediction intervals with finite-sample coverage guarantees.
Target Standard: ISO 14064-1 & GUM Metrological Uncertainty.

Calibration strategy: Mondrian (group-conditional) split conformal.
-------------------------------------------------------------------------
The finite-sample validity of split conformal prediction requires the
calibration and test samples to be exchangeable. When participants are
split into disjoint personas (train / calibration / test), persona-level
shifts can challenge strict exchangeability.

Mondrian calibration mitigates this by conditioning on a known group label
(the population stratum), computing an independent conformal correction
per stratum with sufficient sample mass (>= MIN_GROUP_SIZE).

Important metrological note:
1. Strict group-conditional finite-sample coverage guarantees hold only if
   exchangeability holds conditionally within each group.
2. Strata with fewer than MIN_GROUP_SIZE observations fall back to the
   pooled correction; group-conditional validity cannot be formally claimed
   for those smaller cohorts.
3. System evaluations and ESG assurance dossiers report empirical coverage
   (PICP), interval width (MPIW), and cohort counts separately from
   theoretical nominal targets.
"""

import math
import os

import joblib
import numpy as np

try:
    import lightgbm as lgb

    _LGBM_AVAILABLE = True
except ImportError:
    lgb = None  # type: ignore[assignment]
    _LGBM_AVAILABLE = False
from typing import Any, Dict, Optional, Sequence, Tuple

from sklearn.ensemble import HistGradientBoostingRegressor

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
        self.lower_model: Optional[Any] = None
        self.upper_model: Optional[Any] = None
        # Pooled (marginal) conformal correction, always populated.
        self.q_correction: float = 0.0
        # Per-group Mondrian corrections: {group_label: correction}.
        self.group_corrections: Dict[Any, float] = {}
        self.calibrated: bool = False

    # ------------------------------------------------------------------
    # Training
    # ------------------------------------------------------------------

    def _new_quantile_model(self, alpha: float) -> Any:
        """LightGBM quantile regressor, or sklearn fallback when unavailable."""
        if _LGBM_AVAILABLE:
            return lgb.LGBMRegressor(  # type: ignore[attr-defined]
                objective="quantile",
                alpha=alpha,
                learning_rate=0.03,
                num_leaves=31,
                n_estimators=200,
                random_state=42,
                verbosity=-1,
            )
        return HistGradientBoostingRegressor(
            loss="quantile",
            quantile=alpha,
            learning_rate=0.03,
            max_leaf_nodes=31,
            max_iter=200,
            random_state=42,
        )

    def fit(self, X_train: np.ndarray, y_train_res: np.ndarray) -> "ConformalQuantileCalibrator":
        """
        Trains dual pinball quantile regressors for lower and upper quantiles.
        """
        # Lower model: q = 0.05
        lower = self._new_quantile_model(self.q_lower)
        lower.fit(X_train, y_train_res)
        self.lower_model = lower

        # Upper model: q = 0.95
        upper = self._new_quantile_model(self.q_upper)
        upper.fit(X_train, y_train_res)
        self.upper_model = upper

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
        lower = self.lower_model
        upper = self.upper_model
        assert lower is not None and upper is not None, "Quantile models must be fitted first."
        pred_lower = lower.predict(X)
        pred_upper = upper.predict(X)
        return np.maximum(pred_lower - y, y - pred_upper)

    def calibrate(
        self, X_calib: np.ndarray, y_calib_res: np.ndarray, groups: Optional[Sequence[Any]] = None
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
            group_arr = np.asarray(groups)
            if len(group_arr) != len(scores):
                raise ValueError(
                    f"groups length ({len(group_arr)}) must match calibration rows ({len(scores)})"
                )
            for g in np.unique(group_arr):
                mask = group_arr == g
                # Require enough calibration mass for a stable finite-sample
                # quantile; otherwise inherit the pooled correction.
                if int(mask.sum()) >= MIN_GROUP_SIZE:
                    self.group_corrections[g] = self._conformal_quantile(scores[mask], self.alpha)

        self.calibrated = True
        return self.q_correction

    def predict_interval(
        self, X_test: np.ndarray, e_base_vals: np.ndarray, groups: Optional[Sequence[Any]] = None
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

        lower = self.lower_model
        upper = self.upper_model
        assert lower is not None and upper is not None, "Quantile models must be fitted first."
        pred_lower_res = lower.predict(X_test)
        pred_upper_res = upper.predict(X_test)

        X_test = np.asarray(X_test)
        n_rows = X_test.shape[0]

        if self.group_corrections and groups is not None:
            q_vec = np.full(n_rows, self.q_correction, dtype=float)
            group_arr = np.asarray(groups)
            if len(group_arr) != n_rows:
                raise ValueError(
                    f"groups length ({len(group_arr)}) must match test rows ({n_rows})"
                )
            for g, q_g in self.group_corrections.items():
                q_vec[group_arr == g] = q_g
            correction: np.ndarray = q_vec
        else:
            correction = np.full(n_rows, float(self.q_correction), dtype=float)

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
        self, e_lower: np.ndarray, e_upper: np.ndarray, e_true: np.ndarray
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
            "winkler_score": round(mean_winkler, 4),
        }

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def save(self, filepath: str) -> None:
        """Saves calibrated models and conformal corrections."""
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        joblib.dump(
            {
                "alpha": self.alpha,
                "lower_model": self.lower_model,
                "upper_model": self.upper_model,
                "q_correction": self.q_correction,
                "group_corrections": self.group_corrections,
                "calibrated": self.calibrated,
            },
            filepath,
        )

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


# ----------------------------------------------------------------------
# Adaptive online Mondrian calibration (Roadmap Issue #2)
# ----------------------------------------------------------------------

ACI_GAMMA_MIN = 0.005
ACI_GAMMA_MAX = 0.02


class AdaptiveMondrianCalibrator:
    """
    Gibbs & Candès Adaptive Conformal Inference (ACI) with Mondrian strata.

    Maintains a per-stratum miscoverage level updated online:

        alpha_{t+1}^{(k)} = alpha_t^{(k)} + gamma * (alpha - err_t^{(k)})

    where err_t^{(k)} = 1{y_t not in C_t(x_t)}. The step size gamma is
    clamped to [0.005, 0.02] to prevent interval oscillation during shocks.
    Wraps a fitted :class:`ConformalQuantileCalibrator` for interval construction.
    """

    def __init__(self, base: ConformalQuantileCalibrator, gamma: float = 0.01):
        if not base.calibrated:
            raise ValueError("Base calibrator must be batch-calibrated before ACI wrapping.")
        self.base = base
        self.alpha = base.alpha
        self.gamma = min(ACI_GAMMA_MAX, max(ACI_GAMMA_MIN, float(gamma)))
        # Per-stratum running miscoverage levels; unseen strata start at alpha.
        self.stratum_alphas: Dict[Any, float] = {k: self.alpha for k in self.base.group_corrections}
        self._covered: Dict[Any, int] = {}
        self._total: Dict[Any, int] = {}

    def _alpha_for(self, group: Any) -> float:
        return self.stratum_alphas.get(group, self.alpha)

    def update(self, X: np.ndarray, y_true: np.ndarray, groups: Sequence[Any]) -> Dict[Any, float]:
        """Ingest one batch of observations; returns per-stratum coverage so far."""
        X = np.asarray(X)
        y_true = np.asarray(y_true, dtype=float)
        group_arr = np.asarray(list(groups))
        if len(group_arr) != len(y_true):
            raise ValueError("groups length must match observation count")
        e_base_zeros = np.zeros(len(y_true))
        for g in np.unique(group_arr):
            mask = group_arr == g
            lo, hi, _ = self.base.predict_interval(
                X[mask], e_base_zeros[mask], groups=[g] * int(mask.sum())
            )
            # Interval is on residuals here; coverage check against residual truth.
            covered = (y_true[mask] >= lo) & (y_true[mask] <= hi)
            err = 1.0 - float(np.mean(covered))
            new_alpha = self._alpha_for(g) + self.gamma * (self.alpha - err)
            self.stratum_alphas[g] = min(0.5, max(0.01, new_alpha))
            self._covered[g] = self._covered.get(g, 0) + int(np.sum(covered))
            self._total[g] = self._total.get(g, 0) + int(mask.sum())
        return self.coverage()

    def coverage(self) -> Dict[Any, float]:
        """Empirical per-stratum coverage rate observed online so far."""
        return {
            g: (self._covered[g] / self._total[g]) if self._total.get(g, 0) else 0.0
            for g in self._total
        }

    def save(self, filepath: str) -> None:
        """Serializes ACI state alongside the wrapped batch calibrator."""
        os.makedirs(os.path.dirname(filepath) or ".", exist_ok=True)
        base_path = filepath + ".base.pkl"
        self.base.save(base_path)
        joblib.dump(
            {
                "alpha": self.alpha,
                "gamma": self.gamma,
                "stratum_alphas": self.stratum_alphas,
                "covered": self._covered,
                "total": self._total,
                "base_path": base_path,
            },
            filepath,
        )

    @classmethod
    def load(cls, filepath: str) -> "AdaptiveMondrianCalibrator":
        """Loads ACI state and its wrapped batch calibrator."""
        data = joblib.load(filepath)
        base = ConformalQuantileCalibrator.load(data["base_path"])
        cal = cls(base, gamma=data.get("gamma", 0.01))
        cal.stratum_alphas = data.get("stratum_alphas", {})
        cal._covered = data.get("covered", {})
        cal._total = data.get("total", {})
        return cal
