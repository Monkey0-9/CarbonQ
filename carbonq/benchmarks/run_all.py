"""
CarbonQ Master Benchmark Runner
Executes Experiments A, B, C, and D and prints publication-ready audit tables.
Audience: JP Morgan Chase, Apple, Amazon Sustainability Science, IBM Envizi.
"""

import os
import sys
import time
import warnings
import pandas as pd

# Suppress feature name UserWarnings when evaluating models fitted with DataFrames on arrays
warnings.filterwarnings("ignore", category=UserWarning)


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
from carbonq.data_engine.synthetic_generator import generate_longitudinal_dataset
from carbonq.data_engine.splits import get_participant_disjoint_split
from carbonq.benchmarks.exp_a_architecture import run_experiment_a
from carbonq.benchmarks.exp_b_imputation import run_experiment_b
from carbonq.benchmarks.exp_c_splits import run_experiment_c
from carbonq.benchmarks.exp_d_conformal import run_experiment_d


def main():
    print("=" * 80)
    print("      CARBONQ EMPIRICAL RESEARCH BENCHMARK SUITE (EXPERIMENTS A - D)     ")
    print("=" * 80)
    t_start = time.time()

    # NOTE: this file lives at <repo>/carbonq/benchmarks/run_all.py, so the
    # repository root is three dirname() calls up. Getting this wrong silently
    # regenerates a different dataset than the one the shipped checkpoints were
    # trained on, which makes benchmark numbers irreproducible.
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    synth_parquet = os.path.join(repo_root, "data", "synthetic", "longitudinal_population.parquet")
    if os.path.exists(synth_parquet):
        print(f"Loading cached synthetic dataset from {synth_parquet}...")
        df = pd.read_parquet(synth_parquet)
    else:
        print("No cached dataset found; generating longitudinal dataset (N=200 personas x 180 days)...")
        print("Run `python -m carbonq.train` first to benchmark the exact data the shipped checkpoints were trained on.")
        df = generate_longitudinal_dataset(num_personas=200, num_days=180, seed=42)

    print(f"Total dataset instances: {len(df):,}\n")

    train_df, calib_df, test_df = get_participant_disjoint_split(df, train_personas_frac=0.80, val_personas_frac=0.10)

    # 1. Experiment A
    print(">>> Running Experiment A: Architecture Comparison (Direct ML vs. Hybrid Residual Model)...")
    df_a = run_experiment_a(train_df, test_df)
    print("\n[EXPERIMENT A: ARCHITECTURE BENCHMARK TABLE]")
    print(df_a.to_markdown(index=False))
    print()

    # 2. Experiment B
    print(">>> Running Experiment B: Missing-Data Reconstruction Across Injected Gaps...")
    df_b = run_experiment_b(train_df, test_df, missing_rates=[0.10, 0.20, 0.30, 0.40, 0.50])
    print("\n[EXPERIMENT B: MISSINGNESS BENCHMARK TABLE]")
    print(df_b.to_markdown(index=False))
    print()

    # 3. Experiment C
    print(">>> Running Experiment C: Generalization Split Protocols...")
    df_c = run_experiment_c(df)
    print("\n[EXPERIMENT C: SPLIT EVALUATION TABLE]")
    print(df_c.to_markdown(index=False))
    print()

    # 4. Experiment D
    print(">>> Running Experiment D: Conformal Uncertainty Calibration...")
    df_d = run_experiment_d(train_df, calib_df, test_df)
    print("\n[EXPERIMENT D: UNCERTAINTY CALIBRATION TABLE]")
    print(df_d.to_markdown(index=False))
    print()

    elapsed = time.time() - t_start
    print("=" * 80)
    print(f"   ALL 4 RESEARCH EXPERIMENTS COMPLETED SUCCESSFULLY IN {elapsed:.2f}s   ")
    print("=" * 80)


if __name__ == "__main__":
    main()
