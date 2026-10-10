"""
CarbonQ TreeSHAP Local Additive Feature Explainer
Decomposes operational residual R_hat into local Shapley attributions (kg CO2e)
using LightGBM's high-performance native C++ TreeSHAP engine.
Target Standard: ISO 14064-1 & Explainable AI Standards.
"""

from typing import Any, Dict, List, Tuple

import numpy as np

try:
    import lightgbm as lgb

    _LGBM_AVAILABLE = True
except ImportError:
    lgb = None  # type: ignore[assignment]
    _LGBM_AVAILABLE = False
from carbonq.schemas.contracts import ShapDriver

FEATURE_HUMAN_NAMES = {
    "congestion_index": "Traffic Congestion Penalty",
    "temp_dev": "HVAC Thermal Deviation",
    "cdd": "Cooling Degree Days (AC Load)",
    "occupancy": "Carpooling / Passenger Occupancy",
    "dow_sin": "Day-of-Week Mobility Pattern",
    "dow_cos": "Day-of-Week Mobility Pattern",
    "temp_ambient": "Ambient Temperature",
    "km_car": "Petrol Vehicle Operational Distance",
    "kwh_elec": "Grid Electricity Draw",
    "food_co2e": "Dietary Footprint Intensity",
    "km_metro": "Public Transit Offset",
    "km_2w": "Two-Wheeler Commute",
    "waste_kg": "Municipal Solid Waste Generation",
    "goods_items": "Embodied Goods Consumption",
    "e_base": "Deterministic Baseline Level",
}


class TreeShapResidualExplainer:
    def __init__(self, lgb_model: Any, feature_names: List[str]):
        self.lgb_model = lgb_model
        self.feature_names = feature_names
        self.booster = lgb_model.booster_

    def explain_instance(
        self, feature_vector: np.ndarray, top_k: int = 5
    ) -> Tuple[float, List[ShapDriver]]:
        """
        Decomposes instance residual into additive Shapley values using exact TreeSHAP.

        Returns:
            Tuple of (phi_0 expected baseline, list of top ShapDriver items)
        """
        if feature_vector.ndim == 1:
            feature_vector = feature_vector.reshape(1, -1)

        # LightGBM native C++ TreeSHAP: returns shape (1, num_features + 1)
        # Last column is the expected value (bias/base value) phi_0
        contribs = self.booster.predict(feature_vector, pred_contrib=True)[0]

        feature_shap_vals = contribs[:-1]
        expected_value = float(contribs[-1])

        drivers: List[Dict[str, Any]] = []
        for name, val in zip(self.feature_names, feature_shap_vals, strict=False):
            human_name = FEATURE_HUMAN_NAMES.get(name, name.replace("_", " ").title())
            drivers.append(
                {
                    "raw_name": name,
                    "feature": human_name,
                    "attribution_kg": round(float(val), 4),
                    "direction": "positive" if val >= 0.0 else "negative",
                    "abs_val": abs(float(val)),
                }
            )

        # Sort by absolute impact
        drivers.sort(key=lambda d: float(d["abs_val"]), reverse=True)

        top_drivers = [
            ShapDriver(
                feature=str(d["feature"]),
                attribution_kg=float(d["attribution_kg"]),
                direction=str(d["direction"]),  # type: ignore[arg-type]
            )
            for d in drivers[:top_k]
        ]

        return expected_value, top_drivers
