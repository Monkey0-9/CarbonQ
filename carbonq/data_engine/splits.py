"""
CarbonQ Cross-Validation & Data Leakage Prevention Splitters
Implements Random, Temporal Holdout, and Participant-Disjoint Protocols.
Target Standard: ISO 14064-1 & ML Best Practices.
"""

from typing import Tuple, Optional
import numpy as np
import pandas as pd


def get_random_split(
    df: pd.DataFrame,
    train_frac: float = 0.70,
    val_frac: float = 0.15,
    seed: int = 42
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Protocol 1: Uniform Random Split."""
    np.random.seed(seed)
    shuffled_indices = np.random.permutation(df.index)
    n = len(df)
    n_train = int(n * train_frac)
    n_val = int(n * val_frac)

    train_idx = shuffled_indices[:n_train]
    val_idx = shuffled_indices[n_train:n_train + n_val]
    test_idx = shuffled_indices[n_train + n_val:]

    return df.loc[train_idx].copy(), df.loc[val_idx].copy(), df.loc[test_idx].copy()


def get_temporal_split(
    df: pd.DataFrame,
    train_max_day: Optional[int] = None,
    val_max_day: Optional[int] = None
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Protocol 2: Temporal Holdout Split (Strict chronological order).
    Defaults to 8 months train (67%), 2 months val (16%), 2 months test (17%).
    """
    max_d = int(df["day"].max())
    if train_max_day is None:
        train_max_day = int(max_d * (8.0 / 12.0))
    if val_max_day is None:
        val_max_day = int(max_d * (10.0 / 12.0))

    train_df = df[df["day"] <= train_max_day].copy()
    val_df = df[(df["day"] > train_max_day) & (df["day"] <= val_max_day)].copy()
    test_df = df[df["day"] > val_max_day].copy()

    return train_df, val_df, test_df


def get_participant_disjoint_split(
    df: pd.DataFrame,
    train_personas_frac: float = 0.80,
    val_personas_frac: float = 0.10,
    seed: int = 42
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Protocol 3: Participant-Disjoint Split (Strict zero-overlap of personas).
    Ensures Train Users ∩ Test Users = ∅.
    """
    np.random.seed(seed)
    unique_personas = np.sort(df["persona_id"].unique())
    np.random.shuffle(unique_personas)

    n_p = len(unique_personas)
    n_train_p = int(n_p * train_personas_frac)
    n_val_p = int(n_p * val_personas_frac)

    train_p = set(unique_personas[:n_train_p])
    val_p = set(unique_personas[n_train_p:n_train_p + n_val_p])
    test_p = set(unique_personas[n_train_p + n_val_p:])

    train_df = df[df["persona_id"].isin(train_p)].copy()
    val_df = df[df["persona_id"].isin(val_p)].copy()
    test_df = df[df["persona_id"].isin(test_p)].copy()

    return train_df, val_df, test_df
