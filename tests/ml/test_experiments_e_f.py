"""
Test Suite: Experiments E and F Verification
Verifies Out-Of-Distribution Detection benchmark (Exp E) and
TreeSHAP Faithfulness & Multi-Sector Pareto Abatement benchmark (Exp F).
"""

import pandas as pd
import pytest

from carbonq.benchmarks.exp_e_ood import run_experiment_e
from carbonq.benchmarks.exp_f_abatement import run_experiment_f
from carbonq.data_engine.synthetic_generator import generate_longitudinal_dataset


@pytest.fixture(scope="module")
def benchmark_population():
    """Generates lightweight synthetic population partition for benchmark tests."""
    df = generate_longitudinal_dataset(num_personas=20, num_days=30, seed=42)
    split_idx = int(len(df) * 0.8)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]
    return train_df, test_df


def test_experiment_e_ood_benchmark(benchmark_population):
    """Verifies that Experiment E executes and detects distribution shifts accurately."""
    train_df, test_df = benchmark_population
    df_e, summary = run_experiment_e(train_df, test_df)

    assert isinstance(df_e, pd.DataFrame)
    assert len(df_e) == 4
    assert "Evaluation Cohort / Regime" in df_e.columns
    assert "Mean Mahalanobis Score" in df_e.columns

    # In-distribution must have lower Mahalanobis distance than severe shock
    id_metrics = summary["Nominal Holdout (In-Distribution)"]
    far_metrics = summary["Severe Heatwave & Gridlock Shock (Far-OOD)"]
    anomaly_metrics = summary["Extreme Physical Telemetry Anomaly (Hard-OOD)"]

    assert id_metrics["mean_mahalanobis_score"] < far_metrics["mean_mahalanobis_score"]
    assert anomaly_metrics["far_ood_pct"] == 100.0


def test_experiment_f_abatement_benchmark(benchmark_population):
    """Verifies that Experiment F verifies TreeSHAP efficiency and Pareto packages."""
    train_df, test_df = benchmark_population
    df_f, summary = run_experiment_f(train_df, test_df)

    assert isinstance(df_f, pd.DataFrame)
    assert len(df_f) >= 4
    assert "Package" in df_f.columns
    assert "Abatement (kg/day)" in df_f.columns

    # TreeSHAP additive efficiency verification
    shap_meta = summary["shap_additive_efficiency_axiom"]
    assert shap_meta["faithfulness_compliance_pct"] == 100.0
    assert shap_meta["max_efficiency_divergence_kg"] < 1e-3

    # Top drivers exist
    top_drivers = summary["top_attribution_drivers"]
    assert len(top_drivers) >= 3
