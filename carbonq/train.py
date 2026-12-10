"""
CarbonQ Model Training & Artifact Generation Pipeline
Generates synthetic longitudinal dataset, trains Hybrid Residual Model, CQR calibrator,
and Carbon-Weighted Autoencoder, saving production checkpoints.
"""

import os
import time

import numpy as np

from carbonq.data_engine.live_sources import build_live_enriched_dataset
from carbonq.data_engine.splits import get_participant_disjoint_split
from carbonq.data_engine.synthetic_generator import generate_longitudinal_dataset
from carbonq.models.carbon_autoencoder import ACTIVITY_COLS, CarbonImputer
from carbonq.models.cqr_uncertainty import ConformalQuantileCalibrator
from carbonq.models.forecast_engine import (
    FEATURE_COLS as FORECAST_FEATURE_COLS,
)
from carbonq.models.forecast_engine import (
    CarbonForecastEngine,
    build_forecasting_features,
)
from carbonq.models.hybrid_residual import RESIDUAL_FEATURE_COLS, HybridResidualEngine
from carbonq.models.ood_detector import OutOfDistributionDetector
from carbonq.models.stratum_classifier import StratumClassifier

CHECKPOINT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "checkpoints"
)


def run_training_pipeline(
    num_personas: int = 1000,
    num_days: int = 365,
    use_live_data: bool = False,
):
    mode_label = "LIVE+INSTITUTIONAL" if use_live_data else "SYNTHETIC"
    print(
        f"=== Starting CarbonQ Training Pipeline [{mode_label}] (N={num_personas} personas x {num_days} days) ==="
    )
    t0 = time.time()

    # 1. Build training population (live/gov/open-source enriched or pure synthetic)
    if use_live_data:
        print("Fetching live, government, institutional & open-source datasets...")
        df, manifest = build_live_enriched_dataset(
            num_personas=num_personas, num_days=num_days, seed=42
        )
        for src_name, src_meta in manifest.get("sources", {}).items():
            print(f"  [Source] {src_name}: {src_meta}")
    else:
        print("Generating longitudinal synthetic population...")
        df = generate_longitudinal_dataset(num_personas=num_personas, num_days=num_days, seed=42)
    print(f"Dataset ready: {len(df):,} instances across {df['persona_id'].nunique()} personas.")

    # Save a sample or full dataset to data/synthetic/
    synth_path = os.path.join(
        os.path.dirname(CHECKPOINT_DIR), "synthetic", "longitudinal_population.parquet"
    )
    os.makedirs(os.path.dirname(synth_path), exist_ok=True)
    df.to_parquet(synth_path, index=False)
    print(f"Saved dataset snapshot to {synth_path}")

    # 2. Participant-Disjoint Split (800 train, 100 val/calib, 100 test)
    print("Partitioning data with Participant-Disjoint protocol...")
    train_df, calib_df, test_df = get_participant_disjoint_split(
        df, train_personas_frac=0.80, val_personas_frac=0.10
    )
    print(
        f"Train instances: {len(train_df):,} | Calib instances: {len(calib_df):,} | Test instances: {len(test_df):,}"
    )

    X_train = train_df[RESIDUAL_FEATURE_COLS].values
    y_train_res = train_df["r_true"].values

    X_calib = calib_df[RESIDUAL_FEATURE_COLS].values
    y_calib_res = calib_df["r_true"].values

    X_test = test_df[RESIDUAL_FEATURE_COLS].values
    e_base_test = test_df["e_base"].values
    e_true_test = test_df["e_true"].values

    # 3. Train Hybrid Residual Model
    print("Training Physics-Bounded LightGBM Residual Engine...")
    hybrid_engine = HybridResidualEngine(delta=0.35)
    hybrid_engine.fit(X_train, y_train_res)

    # Evaluate hybrid on test
    e_hat_test, r_proj_test = hybrid_engine.predict_hybrid(X_test, e_base_test)
    test_mae = float(np.mean(np.abs(e_true_test - e_hat_test)))
    test_rmse = float(np.sqrt(np.mean(np.square(e_true_test - e_hat_test))))
    print(
        f"Hybrid Residual Model Performance -> Test MAE: {test_mae:.4f} kg CO2e | Test RMSE: {test_rmse:.4f}"
    )

    hybrid_ckpt = os.path.join(CHECKPOINT_DIR, "hybrid_residual_lgb.pkl")
    hybrid_engine.save(hybrid_ckpt)
    print(f"Saved Hybrid Engine checkpoint to {hybrid_ckpt}")

    # 4. Train & Calibrate Conformal Quantile Regressors (CQR)
    print("Training Conformal Quantile Regressors (q=0.05, 0.95)...")
    cqr_calibrator = ConformalQuantileCalibrator(alpha=0.10)
    cqr_calibrator.fit(X_train, y_train_res)

    print("Calibrating non-conformity scores on holdout D_calib (Mondrian, per-stratum)...")
    q_corr = cqr_calibrator.calibrate(X_calib, y_calib_res, groups=calib_df["stratum"].values)
    print(f"Pooled conformal correction Q_0.90: {q_corr:.4f}")
    for g, qg in sorted(cqr_calibrator.group_corrections.items(), key=lambda kv: str(kv[0])):
        print(f"  Mondrian correction [stratum={g}]: {qg:.4f}")

    e_lower_test, e_upper_test, widths = cqr_calibrator.predict_interval(
        X_test, e_base_test, groups=test_df["stratum"].values
    )
    eval_metrics = cqr_calibrator.evaluate_coverage(e_lower_test, e_upper_test, e_true_test)
    print(
        f"Conformal Uncertainty Metrics on Test (participant-disjoint) -> "
        f"PICP: {eval_metrics['empirical_coverage_picp']}% "
        f"(Target: {eval_metrics['target_coverage_pct']}%) | MPIW: {eval_metrics['mean_interval_width_mpiw']} kg | "
        f"Winkler Score: {eval_metrics['winkler_score']}"
    )

    cqr_ckpt = os.path.join(CHECKPOINT_DIR, "cqr_calibrator.pkl")
    cqr_calibrator.save(cqr_ckpt)
    print(f"Saved CQR Calibrator checkpoint to {cqr_ckpt}")

    # 4b. Fit the OOD manifold on the training population. Serving prefers this
    # data-derived detector over the static prior so OOD thresholds describe the
    # deployed feature distribution rather than hand-tuned means.
    print("Fitting Mahalanobis OOD detector on training population...")
    ood_detector = OutOfDistributionDetector.fit_from_data(
        X_train, feature_names=RESIDUAL_FEATURE_COLS
    )
    ood_ckpt = os.path.join(CHECKPOINT_DIR, "ood_detector.pkl")
    ood_detector.save(ood_ckpt)
    print(f"Saved OOD detector checkpoint to {ood_ckpt}")

    # 4c. Fit the neural stratum classifier. Mondrian conformal conditioning is
    # only applied when a stratum is known; serving requests rarely carry one,
    # so learn it from the same residual features instead of falling back to
    # pooled (marginal) coverage silently.
    print("Training neural stratum classifier (MLP 64-32)...")
    stratum_classifier = StratumClassifier()
    stratum_classifier.fit(X_train, train_df["stratum"].values)
    stratum_ckpt = os.path.join(CHECKPOINT_DIR, "stratum_classifier.pkl")
    stratum_classifier.save(stratum_ckpt)
    train_acc = stratum_classifier.score(X_train, train_df["stratum"].values)
    test_acc = stratum_classifier.score(X_test, test_df["stratum"].values)
    print(
        f"Saved stratum classifier to {stratum_ckpt} "
        f"(train acc {train_acc:.3f} | participant-disjoint test acc {test_acc:.3f})"
    )

    # 5. Train Carbon-Weighted Autoencoder Imputer
    print("Training Carbon-Weighted Autoencoder Imputer on activity vectors...")
    X_act_train = train_df[ACTIVITY_COLS].values
    imputer = CarbonImputer(device="cpu")
    imputer.fit(X_act_train, epochs=15, batch_size=512, lr=2e-3)

    auto_ckpt = os.path.join(CHECKPOINT_DIR, "carbon_autoencoder.pt")
    imputer.save(auto_ckpt)
    print(f"Saved Carbon-Weighted Autoencoder checkpoint to {auto_ckpt}")

    # 6. Train Multi-Horizon Conformal Forecast Engine
    print("Training 7-day Multi-Horizon Conformal Forecast Engine...")
    featured_train = build_forecasting_features(train_df).dropna(
        subset=FORECAST_FEATURE_COLS + [f"target_{h}" for h in range(1, 8)]
    )
    featured_calib = build_forecasting_features(calib_df).dropna(
        subset=FORECAST_FEATURE_COLS + [f"target_{h}" for h in range(1, 8)]
    )
    if len(featured_train) >= 100 and len(featured_calib) >= 20:
        forecast_engine = CarbonForecastEngine()
        fc_metrics = forecast_engine.fit_and_calibrate(featured_train, featured_calib)
        fc_ckpt = os.path.join(CHECKPOINT_DIR, "forecast_engine.pkl")
        forecast_engine.save(fc_ckpt)
        print(f"Saved Forecast Engine checkpoint to {fc_ckpt} ({fc_metrics})")

    elapsed = time.time() - t0
    print(f"=== Training Pipeline Finished Successfully in {elapsed:.2f} seconds ===")


if __name__ == "__main__":
    run_training_pipeline(
        num_personas=250, num_days=180, use_live_data=True
    )  # Live/institutional-enriched training batch
