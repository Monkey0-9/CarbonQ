"""CarbonQ Machine Learning Models Package"""

from carbonq.models.baselines import (
    FEATURE_COLS,
    train_direct_lgbm,
    train_direct_xgboost,
    train_ols_baseline,
    train_rf_baseline,
)
from carbonq.models.carbon_autoencoder import (
    ACTIVITY_COLS,
    CarbonActivityAutoencoder,
    CarbonImputer,
    CarbonWeightedLoss,
)
from carbonq.models.cqr_uncertainty import ConformalQuantileCalibrator
from carbonq.models.hybrid_residual import RESIDUAL_FEATURE_COLS, HybridResidualEngine
from carbonq.models.shap_explainer import TreeShapResidualExplainer

__all__ = [
    "train_ols_baseline",
    "train_rf_baseline",
    "train_direct_lgbm",
    "train_direct_xgboost",
    "FEATURE_COLS",
    "HybridResidualEngine",
    "RESIDUAL_FEATURE_COLS",
    "ConformalQuantileCalibrator",
    "CarbonImputer",
    "CarbonActivityAutoencoder",
    "CarbonWeightedLoss",
    "ACTIVITY_COLS",
    "TreeShapResidualExplainer",
]
