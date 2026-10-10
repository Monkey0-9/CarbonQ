"""
Experiment B: Missing-Data Reconstruction Across Injected Gaps
Benchmarks Mean Baseline, Standard MICE, MissForest, and Carbon-Weighted Autoencoder
across missingness probabilities p in {0.10, 0.20, 0.30, 0.40, 0.50}.
Target: Section 9 Missingness Benchmark Table.
"""

from typing import List

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.experimental import enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer, SimpleImputer

from carbonq.data_engine.missingness_injector import ACTIVITY_COLUMNS, inject_mar
from carbonq.models.carbon_autoencoder import CarbonImputer

# Emission factors vector corresponding to ACTIVITY_COLUMNS
# km_car: 0.142, km_metro: 0.038, km_2w: 0.045, kwh_elec: 0.716, food_co2e: 1.0, waste_kg: 0.55
EF_VECTOR = np.array([0.142, 0.038, 0.045, 0.716, 1.000, 0.550])


def compute_carbon_from_activities(act_matrix: np.ndarray, goods_co2e: np.ndarray) -> np.ndarray:
    """Computes total carbon emission from activity channels + goods."""
    act_co2e = np.dot(act_matrix, EF_VECTOR)
    return act_co2e + goods_co2e


def run_experiment_b(
    train_df: pd.DataFrame,
    test_df: pd.DataFrame,
    missing_rates: List[float] = [0.10, 0.20, 0.30, 0.40, 0.50],
) -> pd.DataFrame:
    """
    Executes Experiment B across the 5 missingness rates.
    """
    X_train_clean = train_df[ACTIVITY_COLUMNS].values
    test_df[ACTIVITY_COLUMNS].values
    goods_test = test_df["goods_items"].values * 8.5
    e_true_test = test_df["e_true"].values

    # Train Carbon-Weighted Imputer
    imputer_ours = CarbonImputer(device="cpu")
    imputer_ours.fit(X_train_clean, epochs=10, batch_size=512, lr=3e-3)

    results = []

    for p in missing_rates:
        # Inject MAR missingness
        masked_test, mask = inject_mar(test_df, drop_prob=p, seed=42)
        X_test_missing = masked_test[ACTIVITY_COLUMNS].values

        # 1. Mean Baseline Imputation
        mean_imp = SimpleImputer(strategy="mean")
        mean_imp.fit(X_train_clean)
        X_imp_mean = mean_imp.transform(X_test_missing)
        e_imp_mean = compute_carbon_from_activities(X_imp_mean, goods_test)
        mae_mean = float(np.mean(np.abs(e_true_test - e_imp_mean)))

        # 2. Standard MICE (IterativeImputer)
        mice_imp = IterativeImputer(max_iter=5, random_state=42)
        mice_imp.fit(X_train_clean[:2000])  # Sampled fit for speed
        X_imp_mice = mice_imp.transform(X_test_missing)
        e_imp_mice = compute_carbon_from_activities(X_imp_mice, goods_test)
        mae_mice = float(np.mean(np.abs(e_true_test - e_imp_mice)))

        # 3. MissForest (Iterative with ExtraTreesRegressor)
        rf_imp = IterativeImputer(
            estimator=ExtraTreesRegressor(n_estimators=10, random_state=42),
            max_iter=3,
            random_state=42,
        )
        rf_imp.fit(X_train_clean[:1500])
        X_imp_rf = rf_imp.transform(X_test_missing)
        e_imp_rf = compute_carbon_from_activities(X_imp_rf, goods_test)
        mae_rf = float(np.mean(np.abs(e_true_test - e_imp_rf)))

        # 4. Carbon-Weighted Autoencoder Imputer (Ours)
        X_imp_ours = imputer_ours.impute(X_test_missing)
        e_imp_ours = compute_carbon_from_activities(X_imp_ours, goods_test)
        mae_ours = float(np.mean(np.abs(e_true_test - e_imp_ours)))

        reduction_vs_mice = ((mae_mice - mae_ours) / mae_mice * 100.0) if mae_mice > 0 else 0.0

        results.append(
            {
                "Missingness Rate (p)": f"{int(p * 100)}% Missing",
                "Mean Baseline MAE": f"{mae_mean:.2f} kg",
                "Standard MICE MAE": f"{mae_mice:.2f} kg",
                "MissForest MAE": f"{mae_rf:.2f} kg",
                "Carbon-Weighted Imputer MAE": f"{mae_ours:.2f} kg",
                "Error Reduction vs. MICE": f"-{reduction_vs_mice:.1f}%",
            }
        )

    return pd.DataFrame(results)
