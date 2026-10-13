"""
CarbonQ Master Benchmark Runner
Executes Experiments A–G and Component Ablations A0–A5, persisting publication-ready audit tables.
Audience: Scientific Metrology Verifiers, Institutional Review Boards, Enterprise ESG Assurance.
"""

import hashlib
import json
import os
import sys
import time
import warnings

import pandas as pd

# Narrow warning filter: only suppress known third-party feature names mismatch on raw arrays
warnings.filterwarnings(
    "ignore",
    message=".*X does not have valid feature names.*",
    category=UserWarning,
)


# Ensure repository root is on sys.path so this file can be run directly as
# `python carbonq/benchmarks/run_all.py` without requiring PYTHONPATH.
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
from carbonq.benchmarks.ablation import run_ablation_study  # noqa: E402
from carbonq.benchmarks.exp_a_architecture import run_experiment_a  # noqa: E402
from carbonq.benchmarks.exp_b_imputation import run_experiment_b  # noqa: E402
from carbonq.benchmarks.exp_c_splits import run_experiment_c  # noqa: E402
from carbonq.benchmarks.exp_d_conformal import run_experiment_d  # noqa: E402
from carbonq.benchmarks.exp_e_ood import run_experiment_e  # noqa: E402
from carbonq.benchmarks.exp_f_abatement import run_experiment_f  # noqa: E402
from carbonq.benchmarks.exp_g_forecast import run_experiment_g  # noqa: E402
from carbonq.data_engine.external_loader import evaluate_on_external_benchmark  # noqa: E402
from carbonq.data_engine.splits import get_participant_disjoint_split  # noqa: E402
from carbonq.data_engine.synthetic_generator import generate_longitudinal_dataset  # noqa: E402


def main():
    print("=" * 80)
    print("      CARBONQ EMPIRICAL RESEARCH BENCHMARK SUITE (EXPERIMENTS A - G & ABLATION)     ")
    print("=" * 80)
    t_start = time.time()

    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    results_dir = os.path.join(repo_root, "results")
    os.makedirs(results_dir, exist_ok=True)

    synth_parquet = os.path.join(repo_root, "data", "synthetic", "longitudinal_population.parquet")
    parquet_hash = None
    if os.path.exists(synth_parquet):
        with open(synth_parquet, "rb") as f:
            parquet_hash = hashlib.sha256(f.read()).hexdigest()
        print(
            f"Loading cached synthetic dataset from {synth_parquet} (SHA-256: {parquet_hash[:16]}...)..."
        )
        df = pd.read_parquet(synth_parquet)
    else:
        print(
            "No cached dataset found; generating longitudinal dataset (N=200 personas x 180 days)..."
        )
        print(
            "Run `python -m carbonq.train` first to benchmark the exact data the shipped checkpoints were trained on."
        )
        df = generate_longitudinal_dataset(num_personas=200, num_days=180, seed=42)

    print(f"Total dataset instances: {len(df):,}\n")

    train_df, calib_df, test_df = get_participant_disjoint_split(
        df, train_personas_frac=0.80, val_personas_frac=0.10
    )

    # 1. Experiment A
    print(
        ">>> Running Experiment A: Architecture Comparison (Direct ML vs. Hybrid Residual Model)..."
    )
    df_a = run_experiment_a(train_df, test_df)
    print("\n[EXPERIMENT A: ARCHITECTURE BENCHMARK TABLE]")
    print(df_a.to_markdown(index=False))
    df_a.to_csv(os.path.join(results_dir, "models.csv"), index=False)
    df_a.to_json(os.path.join(results_dir, "models.json"), orient="records", indent=2)
    print()

    # 2. Experiment B
    print(">>> Running Experiment B: Missing-Data Reconstruction Across Injected Gaps...")
    df_b = run_experiment_b(train_df, test_df, missing_rates=[0.10, 0.20, 0.30, 0.40, 0.50])
    print("\n[EXPERIMENT B: MISSINGNESS BENCHMARK TABLE]")
    print(df_b.to_markdown(index=False))
    df_b.to_csv(os.path.join(results_dir, "missing_data.csv"), index=False)
    print()

    # 3. Experiment C
    print(">>> Running Experiment C: Generalization Split Protocols...")
    df_c = run_experiment_c(df)
    print("\n[EXPERIMENT C: SPLIT EVALUATION TABLE]")
    print(df_c.to_markdown(index=False))
    df_c.to_csv(os.path.join(results_dir, "splits.csv"), index=False)
    print()

    # 4. Experiment D
    print(">>> Running Experiment D: Conformal Uncertainty Calibration...")
    df_d = run_experiment_d(train_df, calib_df, test_df)
    print("\n[EXPERIMENT D: UNCERTAINTY CALIBRATION TABLE]")
    print(df_d.to_markdown(index=False))
    df_d.to_csv(os.path.join(results_dir, "uncertainty.csv"), index=False)
    df_d.to_json(os.path.join(results_dir, "uncertainty.json"), orient="records", indent=2)
    print()

    # 5. Experiment E: Out-Of-Distribution (OOD) & Distribution Shift
    print(">>> Running Experiment E: Out-Of-Distribution (OOD) Detection Benchmark...")
    df_e, ood_metrics = run_experiment_e(train_df, test_df)
    print("\n[EXPERIMENT E: OOD DETECTION BENCHMARK TABLE]")
    print(df_e.to_markdown(index=False))
    df_e.to_csv(os.path.join(results_dir, "ood_benchmark.csv"), index=False)
    with open(os.path.join(results_dir, "ood_benchmark.json"), "w", encoding="utf-8") as f:
        json.dump(ood_metrics, f, indent=2)
    print()

    # 6. Experiment F: SHAP Faithfulness & Multi-Sector Pareto Abatement
    print(">>> Running Experiment F: SHAP Faithfulness & Pareto Abatement Optimization...")
    df_f, abatement_metrics = run_experiment_f(train_df, test_df)
    print("\n[EXPERIMENT F: PARETO ABATEMENT OPTIMIZATION TABLE]")
    print(df_f.to_markdown(index=False))
    df_f.to_csv(os.path.join(results_dir, "abatement.csv"), index=False)
    with open(os.path.join(results_dir, "abatement.json"), "w", encoding="utf-8") as f:
        json.dump(abatement_metrics, f, indent=2)
    print()

    # 7. Ablation Study (A0 - A5)
    print(">>> Running Scientific Component Ablation Study (A0 - A5)...")
    df_abl, abl_metrics = run_ablation_study(train_df, test_df)
    print("\n[ABLATION STUDY A0-A5: COMPONENT ISOLATION TABLE]")
    print(df_abl.to_markdown(index=False))
    df_abl.to_csv(os.path.join(results_dir, "ablation.csv"), index=False)
    df_abl.to_json(os.path.join(results_dir, "ablation.json"), orient="records", indent=2)
    with open(os.path.join(results_dir, "ablation_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(abl_metrics, f, indent=2)
    print()

    # 8. External Empirical Validation (UK DESNZ & US EPA)
    print(">>> Running Empirical Real-World Validation against UK DESNZ benchmark...")
    ext_val = evaluate_on_external_benchmark()
    with open(os.path.join(results_dir, "external_validation.json"), "w", encoding="utf-8") as f:
        json.dump(ext_val, f, indent=2)
    print(
        f"External Validation Result: MAE={ext_val['external_mae_kg']} kg CO2e, MAPE={ext_val['external_mape_pct']}%"
    )
    print()

    print("Executing Experiment G: Multi-Horizon Forecasting & Temporal Backtesting...")
    run_experiment_g()
    print()

    elapsed = time.time() - t_start
    summary = {
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "dataset_instances": len(df),
        "personas": int(df["persona_id"].nunique()),
        "duration_seconds": round(elapsed, 2),
        "experiments_completed": [
            "exp_a",
            "exp_b",
            "exp_c",
            "exp_d",
            "exp_e",
            "exp_f",
            "exp_g_forecast",
            "ablation_a0_a5",
            "external_validation",
        ],
        "artifacts_generated": [
            "results/models.csv",
            "results/models.json",
            "results/missing_data.csv",
            "results/splits.csv",
            "results/uncertainty.csv",
            "results/uncertainty.json",
            "results/ood_benchmark.csv",
            "results/ood_benchmark.json",
            "results/abatement.csv",
            "results/abatement.json",
            "results/forecast_evaluation.json",
            "results/ablation.csv",
            "results/ablation.json",
            "results/ablation_metrics.json",
            "results/external_validation.json",
        ],
    }
    with open(os.path.join(results_dir, "benchmark_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    print("=" * 80)
    print(f"   ALL EMPIRICAL RESEARCH BENCHMARKS PERSISTED TO results/ IN {elapsed:.2f}s   ")
    print("=" * 80)


if __name__ == "__main__":
    main()
