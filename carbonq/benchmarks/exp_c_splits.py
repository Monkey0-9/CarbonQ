"""
Experiment C: Generalization Split Protocols
Evaluates Random, Temporal Disjoint, and Participant-Disjoint Splits.
Target: Section 9 Split Evaluation Table.
"""

from typing import Dict

import numpy as np
import pandas as pd

from carbonq.data_engine.splits import (
    get_participant_disjoint_split,
    get_random_split,
    get_temporal_split,
)
from carbonq.models.hybrid_residual import RESIDUAL_FEATURE_COLS, HybridResidualEngine


def evaluate_split_protocol(train_df: pd.DataFrame, test_df: pd.DataFrame) -> Dict[str, float]:
    """Fits Hybrid Residual model on train and computes test MAE and baseline MAE."""
    X_train = train_df[RESIDUAL_FEATURE_COLS].values
    y_train_res = train_df["r_true"].values

    X_test = test_df[RESIDUAL_FEATURE_COLS].values
    e_base_test = test_df["e_base"].values
    e_true_test = test_df["e_true"].values

    # Baseline MAE
    base_mae = float(np.mean(np.abs(e_true_test - e_base_test)))

    # Hybrid MAE
    hybrid = HybridResidualEngine(delta=0.35)
    hybrid.fit(X_train, y_train_res)
    pred_hybrid, _ = hybrid.predict_hybrid(X_test, e_base_test)
    hybrid_mae = float(np.mean(np.abs(e_true_test - pred_hybrid)))

    return {"hybrid_mae": hybrid_mae, "base_mae": base_mae}


def run_experiment_c(full_df: pd.DataFrame) -> pd.DataFrame:
    """
    Executes Experiment C across the 3 split protocols.
    """
    results = []

    # 1. Random Split
    train_rand, _, test_rand = get_random_split(full_df, train_frac=0.70, val_frac=0.15, seed=42)
    res_rand = evaluate_split_protocol(train_rand, test_rand)
    anchor_mae = res_rand["hybrid_mae"]
    results.append(
        {
            "Cross-Validation Protocol": "Random Split",
            "Partitioning Rule": "70/15/15 Uniform Random",
            "Hybrid MAE": f"{res_rand['hybrid_mae']:.3f} kg",
            "Baseline MAE": f"{res_rand['base_mae']:.3f} kg",
            "Generalization Degradation": "Baseline Reference",
        }
    )

    # 2. Temporal Disjoint Split
    train_temp, _, test_temp = get_temporal_split(full_df)
    res_temp = evaluate_split_protocol(train_temp, test_temp)
    deg_temp = (
        ((res_temp["hybrid_mae"] - anchor_mae) / anchor_mae * 100.0) if anchor_mae > 0 else 0.0
    )
    results.append(
        {
            "Cross-Validation Protocol": "Temporal Disjoint Split",
            "Partitioning Rule": "Train: Months 1–8; Test: Months 11–12",
            "Hybrid MAE": f"{res_temp['hybrid_mae']:.3f} kg",
            "Baseline MAE": f"{res_temp['base_mae']:.3f} kg",
            "Generalization Degradation": f"+{deg_temp:.1f}% (Seasonal shift)",
        }
    )

    # 3. Participant-Disjoint Split
    train_part, _, test_part = get_participant_disjoint_split(
        full_df, train_personas_frac=0.80, val_personas_frac=0.10, seed=42
    )
    res_part = evaluate_split_protocol(train_part, test_part)
    deg_part = (
        ((res_part["hybrid_mae"] - anchor_mae) / anchor_mae * 100.0) if anchor_mae > 0 else 0.0
    )
    results.append(
        {
            "Cross-Validation Protocol": "Participant-Disjoint Split",
            "Partitioning Rule": "80% Train Personas; 20% Held-Out",
            "Hybrid MAE": f"{res_part['hybrid_mae']:.3f} kg",
            "Baseline MAE": f"{res_part['base_mae']:.3f} kg",
            "Generalization Degradation": f"+{deg_part:.1f}% (Zero-shot user)",
        }
    )

    return pd.DataFrame(results)
