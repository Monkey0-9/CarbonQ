"""
CarbonQ Controlled Missingness Injection Engine
Implements MCAR, MAR, and MNAR mechanisms for empirical imputation benchmarking.
Target: Experiment B Missingness Protocols.
"""

from typing import Tuple

import numpy as np
import pandas as pd

ACTIVITY_COLUMNS = ["km_car", "km_metro", "km_2w", "kwh_elec", "food_co2e", "waste_kg"]


def inject_mcar(
    df: pd.DataFrame, drop_prob: float, seed: int = 42
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Missing Completely at Random (MCAR):
    Uniform independent drop probability across activity channels.
    """
    np.random.seed(seed)
    df_masked = df.copy()
    mask = pd.DataFrame(True, index=df.index, columns=ACTIVITY_COLUMNS)

    for col in ACTIVITY_COLUMNS:
        rand_vals = np.random.rand(len(df))
        drop_indices = rand_vals < drop_prob
        df_masked.loc[drop_indices, col] = np.nan
        mask.loc[drop_indices, col] = False

    return df_masked, mask


def inject_mar(
    df: pd.DataFrame, drop_prob: float, seed: int = 42
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Missing at Random (MAR):
    Probability of missing dietary log depends on long travel (commute > 30 km).
    """
    np.random.seed(seed)
    df_masked = df.copy()
    mask = pd.DataFrame(True, index=df.index, columns=ACTIVITY_COLUMNS)

    # General drop on other activities
    for col in ["km_metro", "km_2w", "kwh_elec", "waste_kg"]:
        drops = np.random.rand(len(df)) < (drop_prob * 0.8)
        df_masked.loc[drops, col] = np.nan
        mask.loc[drops, col] = False

    # MAR for food conditioned on total travel distance
    total_travel = df["km_car"] + df["km_metro"] + df["km_2w"]
    food_drop_prob = np.where(total_travel > 30.0, min(0.95, drop_prob * 1.8), drop_prob * 0.4)
    food_drops = np.random.rand(len(df)) < food_drop_prob
    df_masked.loc[food_drops, "food_co2e"] = np.nan
    mask.loc[food_drops, "food_co2e"] = False

    # Car drop
    car_drops = np.random.rand(len(df)) < drop_prob
    df_masked.loc[car_drops, "km_car"] = np.nan
    mask.loc[car_drops, "km_car"] = False

    return df_masked, mask


def inject_mnar(
    df: pd.DataFrame, drop_prob: float, seed: int = 42
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """
    Missing Not at Random (MNAR):
    Users selectively omit high-emission activities (car trips omitted at 40% higher rate).
    """
    np.random.seed(seed)
    df_masked = df.copy()
    mask = pd.DataFrame(True, index=df.index, columns=ACTIVITY_COLUMNS)

    # Car trip omission probability is higher when car distance is high
    car_km = df["km_car"].values
    car_prob = np.where(car_km > 25.0, min(0.90, drop_prob * 1.4), drop_prob * 0.7)
    car_drops = np.random.rand(len(df)) < car_prob
    df_masked.loc[car_drops, "km_car"] = np.nan
    mask.loc[car_drops, "km_car"] = False

    for col in ["km_metro", "km_2w", "kwh_elec", "food_co2e", "waste_kg"]:
        drops = np.random.rand(len(df)) < drop_prob
        df_masked.loc[drops, col] = np.nan
        mask.loc[drops, col] = False

    return df_masked, mask
