"""
CarbonQ Physics-Bounded Hybrid Residual Model
Combines auditable deterministic metrology with a LightGBM operational residual regressor
and an invariant thermodynamic projection layer.
"""

import os

import joblib
import numpy as np

try:
    import lightgbm as lgb

    _LGBM_AVAILABLE = True
except ImportError:
    lgb = None  # type: ignore[assignment]
    _LGBM_AVAILABLE = False
from typing import Any, Optional, Tuple

from sklearn.ensemble import HistGradientBoostingRegressor

from carbonq.core.invariants import (
    DELTA_MAX_PHYSICAL_DIVERGENCE,
    compute_hybrid_emission,
)

RESIDUAL_FEATURE_COLS = [
    "km_car",
    "km_metro",
    "km_2w",
    "kwh_elec",
    "food_co2e",
    "waste_kg",
    "goods_items",
    "temp_ambient",
    "cdd",
    "temp_dev",
    "congestion_index",
    "occupancy",
    "dow_sin",
    "dow_cos",
    "e_base",
]


class HybridResidualEngine:
    """
    Hybrid Carbon Model:
    E_hat = max(0, E_base + clip(f_theta(A, Z, E_base), -0.35*E_base, +0.35*E_base))
    """

    def __init__(self, delta: float = DELTA_MAX_PHYSICAL_DIVERGENCE):
        self.delta = delta
        self.model: Optional[Any] = None
        self.feature_names = RESIDUAL_FEATURE_COLS

    def fit(self, X: np.ndarray, residuals: np.ndarray) -> "HybridResidualEngine":
        """
        Trains LightGBM regressor directly on residuals R = E_true - E_base.
        Falls back to sklearn HistGradientBoosting when LightGBM is unavailable.
        """
        if _LGBM_AVAILABLE:
            self.model = lgb.LGBMRegressor(  # type: ignore[attr-defined]
                objective="regression_l1",  # Pinball MAE loss
                learning_rate=0.03,
                num_leaves=63,
                n_estimators=300,
                subsample=0.8,
                colsample_bytree=0.8,
                random_state=42,
                verbosity=-1,
            )
        else:
            self.model = HistGradientBoostingRegressor(
                loss="absolute_error",
                learning_rate=0.03,
                max_leaf_nodes=63,
                max_iter=300,
                random_state=42,
            )
        self.model.fit(X, residuals)
        return self

    def predict_residual(self, X: np.ndarray) -> np.ndarray:
        """Predicts raw unconstrained residuals."""
        if self.model is None:
            raise RuntimeError("Model is not trained or loaded.")
        return self.model.predict(X)

    def predict_hybrid(
        self, X: np.ndarray, e_base_vals: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Predicts final hybrid emissions with thermodynamic safety bounding.

        Returns:
            Tuple of (E_hat, R_proj)
        """
        raw_residuals = self.predict_residual(X)
        e_hat_list = []
        r_proj_list = []

        for r_raw, e_b in zip(raw_residuals, e_base_vals):
            e_h, r_p = compute_hybrid_emission(e_b, r_raw, delta=self.delta)
            e_hat_list.append(e_h)
            r_proj_list.append(r_p)

        return np.array(e_hat_list), np.array(r_proj_list)

    def save(self, filepath: str) -> None:
        """Saves model checkpoint."""
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        joblib.dump(
            {"model": self.model, "delta": self.delta, "features": self.feature_names}, filepath
        )

    @classmethod
    def load(cls, filepath: str) -> "HybridResidualEngine":
        """Loads model checkpoint."""
        data = joblib.load(filepath)
        engine = cls(delta=data.get("delta", DELTA_MAX_PHYSICAL_DIVERGENCE))
        engine.model = data["model"]
        engine.feature_names = data.get("features", RESIDUAL_FEATURE_COLS)
        return engine
