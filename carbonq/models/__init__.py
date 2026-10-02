"""CarbonQ Machine Learning Models Package"""
from carbonq.models.baselines import (
    train_ols_baseline,
    train_rf_baseline,
    train_direct_lgbm,
    train_direct_xgboost,
    FEATURE_COLS
)
from carbonq.models.hybrid_residual import HybridResidualEngine, RESIDUAL_FEATURE_COLS
from carbonq.models.cqr_uncertainty import ConformalQuantileCalibrator
from carbonq.models.carbon_autoencoder import CarbonImputer, CarbonActivityAutoencoder, CarbonWeightedLoss, ACTIVITY_COLS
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
