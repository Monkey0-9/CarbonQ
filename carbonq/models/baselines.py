"""
CarbonQ Baseline Regressor Models
Implements Ordinary Least Squares, Random Forest, Direct LightGBM, and Direct XGBoost.
Target: Experiment A Architecture Benchmarks.
"""

from typing import Dict, Any, Tuple
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
import lightgbm as lgb
import xgboost as xgb

FEATURE_COLS = [
    "km_car", "km_metro", "km_2w", "kwh_elec", "food_co2e", "waste_kg", "goods_items",
    "temp_ambient", "cdd", "temp_dev", "congestion_index", "occupancy", "dow_sin", "dow_cos"
]


def train_ols_baseline(X_train: np.ndarray, y_train: np.ndarray) -> LinearRegression:
    """Trains direct OLS Linear Regression."""
    model = LinearRegression()
    model.fit(X_train, y_train)
    return model


def train_rf_baseline(X_train: np.ndarray, y_train: np.ndarray, n_estimators: int = 150) -> RandomForestRegressor:
    """Trains Random Forest baseline."""
    model = RandomForestRegressor(
        n_estimators=n_estimators,
        max_depth=16,
        min_samples_split=5,
        random_state=42,
        n_jobs=-1
    )
    model.fit(X_train, y_train)
    return model


def train_direct_lgbm(X_train: np.ndarray, y_train: np.ndarray) -> lgb.LGBMRegressor:
    """Trains Direct LightGBM Regressor on E_true."""
    model = lgb.LGBMRegressor(
        objective="regression_l1",
        learning_rate=0.03,
        num_leaves=63,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
        verbosity=-1
    )
    model.fit(X_train, y_train)
    return model


def train_direct_xgboost(X_train: np.ndarray, y_train: np.ndarray) -> xgb.XGBRegressor:
    """Trains Direct XGBoost Regressor on E_true."""
    model = xgb.XGBRegressor(
        objective="reg:absoluteerror",
        learning_rate=0.03,
        max_depth=6,
        subsample=0.8,
        colsample_bytree=0.8,
        random_state=42,
        verbosity=0
    )
    model.fit(X_train, y_train)
    return model
