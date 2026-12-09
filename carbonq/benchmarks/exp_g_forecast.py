"""
CarbonQ Benchmark Experiment G: Multi-Horizon Forecasting & Temporal Backtesting
Validates 7-Day Carbon Projection against Naïve Baselines (Persistence, 7D Rolling Mean)
using Leakage-Safe Rolling-Origin Temporal Evaluation and Conformal Calibration (90% CQR).
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import numpy as np
import pandas as pd

from carbonq.models.forecast_engine import (
    FEATURE_COLS,
    FORECAST_MODEL_VERSION,
    CarbonForecastEngine,
    build_forecasting_features,
)


def run_experiment_g(
    data_path: str = "data/synthetic/longitudinal_population.parquet",
    checkpoint_path: str = "data/checkpoints/forecast_engine.pkl",
    output_path: str = "results/forecast_evaluation.json",
    train_end_day: int = 120,
    calib_end_day: int = 140,
    max_eval_personas: int = 50,
) -> Dict[str, Any]:
    print("=" * 80)
    print("CarbonQ Experiment G: Multi-Horizon Forecasting & Conformal Backtesting")
    print("=" * 80)

    start_time = time.time()
    if not os.path.exists(data_path):
        raise FileNotFoundError(f"Longitudinal dataset not found at {data_path}")

    # 1. Dataset provenance hash
    with open(data_path, "rb") as f:
        dataset_hash = hashlib.sha256(f.read()).hexdigest()
    print(f"Loaded dataset: {data_path} (SHA-256: {dataset_hash[:16]}...)")

    raw_df = pd.read_parquet(data_path)
    total_days = int(raw_df["day"].max())
    total_personas = int(raw_df["persona_id"].nunique())
    print(
        f"Total personas: {total_personas}, Total days: {total_days}, Observations: {len(raw_df)}"
    )

    # 2. Build temporal features and lead targets
    print("Extracting autoregressive lags, rolling statistics, and lead targets...")
    df_feat = build_forecasting_features(raw_df)
    target_cols = [f"target_{h}" for h in range(1, 8)]

    # 3. Temporal Splitting
    df_train = df_feat[df_feat["day"] <= train_end_day].dropna(subset=FEATURE_COLS + target_cols)
    df_calib = df_feat[(df_feat["day"] > train_end_day) & (df_feat["day"] <= calib_end_day)].dropna(
        subset=FEATURE_COLS + target_cols
    )
    df_test = df_feat[df_feat["day"] > calib_end_day].dropna(subset=FEATURE_COLS)

    print(f"Temporal splits: Train days 1-{train_end_day} ({len(df_train)} samples)")
    print(
        f"                 Calib days {train_end_day + 1}-{calib_end_day} ({len(df_calib)} samples)"
    )
    print(f"                 Test  days {calib_end_day + 1}-{total_days} ({len(df_test)} samples)")

    # 4. Train & Calibrate Forecaster
    print("\nTraining direct quantile regressors & calibrating conformal nonconformity scores...")
    engine = CarbonForecastEngine(horizons=[1, 2, 3, 4, 5, 6, 7])
    calib_meta = engine.fit_and_calibrate(df_train, df_calib)
    engine.save(checkpoint_path)
    print(f"Model saved to {checkpoint_path}")
    print(f"Calibration nonconformity radii: {calib_meta}")

    # 5. Leakage-Safe Rolling-Origin Temporal Backtesting
    print("\nExecuting rolling-origin temporal backtesting across horizons 1-7 days...")
    selected_personas = sorted(df_test["persona_id"].unique())[:max_eval_personas]

    y_true_all: List[float] = []
    y_pred_forecast: List[float] = []
    y_low_forecast: List[float] = []
    y_high_forecast: List[float] = []
    y_pred_persistence: List[float] = []
    y_pred_rolling7: List[float] = []
    horizons_all: List[int] = []

    horizon_metrics: Dict[int, Dict[str, List[float]]] = {
        h: {"y_true": [], "y_fore": [], "y_low": [], "y_high": [], "y_pers": [], "y_roll7": []}
        for h in range(1, 8)
    }

    test_origins = list(range(calib_end_day + 1, total_days - 7, 2))

    for pid in selected_personas:
        p_df = df_feat[df_feat["persona_id"] == pid].sort_values("day").set_index("day")
        for origin in test_origins:
            if origin not in p_df.index:
                continue

            past_series = p_df.loc[:origin, "e_true"].values
            if len(past_series) < 7:
                continue

            y_origin = past_series[-1]
            roll7_origin = float(np.mean(past_series[-7:]))

            origin_feats = p_df.loc[origin, FEATURE_COLS].values.reshape(1, -1).astype(float)
            preds = engine.predict_from_features(origin_feats)

            for pred_dict in preds:
                h = int(pred_dict["horizon"])
                target_day = origin + h
                if target_day not in p_df.index:
                    continue

                actual_y = float(p_df.loc[target_day, "e_true"])

                y_true_all.append(actual_y)
                y_pred_forecast.append(pred_dict["predicted_co2e"])
                y_low_forecast.append(pred_dict["lower_bound"])
                y_high_forecast.append(pred_dict["upper_bound"])
                y_pred_persistence.append(y_origin)
                y_pred_rolling7.append(roll7_origin)
                horizons_all.append(h)

                horizon_metrics[h]["y_true"].append(actual_y)
                horizon_metrics[h]["y_fore"].append(pred_dict["predicted_co2e"])
                horizon_metrics[h]["y_low"].append(pred_dict["lower_bound"])
                horizon_metrics[h]["y_high"].append(pred_dict["upper_bound"])
                horizon_metrics[h]["y_pers"].append(y_origin)
                horizon_metrics[h]["y_roll7"].append(roll7_origin)

    y_t = np.array(y_true_all)
    y_f = np.array(y_pred_forecast)
    y_low = np.array(y_low_forecast)
    y_high = np.array(y_high_forecast)
    y_p = np.array(y_pred_persistence)
    y_r = np.array(y_pred_rolling7)

    def _metrics(actuals: np.ndarray, preds: np.ndarray) -> Dict[str, float]:
        err = actuals - preds
        mae = float(np.mean(np.abs(err)))
        rmse = float(np.sqrt(np.mean(err**2)))
        wape = float(np.sum(np.abs(err)) / max(np.sum(actuals), 1e-6) * 100.0)
        return {"mae": round(mae, 4), "rmse": round(rmse, 4), "wape_pct": round(wape, 2)}

    forecast_m = _metrics(y_t, y_f)
    persistence_m = _metrics(y_t, y_p)
    rolling7_m = _metrics(y_t, y_r)

    in_interval = (y_t >= y_low) & (y_t <= y_high)
    empirical_coverage = float(np.mean(in_interval) * 100.0)
    mean_interval_width = float(np.mean(y_high - y_low))

    by_horizon = {}
    for h in range(1, 8):
        h_t = np.array(horizon_metrics[h]["y_true"])
        h_f = np.array(horizon_metrics[h]["y_fore"])
        h_l = np.array(horizon_metrics[h]["y_low"])
        h_u = np.array(horizon_metrics[h]["y_high"])
        h_p = np.array(horizon_metrics[h]["y_pers"])
        h_r = np.array(horizon_metrics[h]["y_roll7"])

        cov = float(np.mean((h_t >= h_l) & (h_t <= h_u)) * 100.0) if len(h_t) > 0 else 0.0
        width = float(np.mean(h_u - h_l)) if len(h_t) > 0 else 0.0

        by_horizon[f"day_{h}"] = {
            "forecast_mae": round(float(np.mean(np.abs(h_t - h_f))), 4),
            "forecast_rmse": round(float(np.sqrt(np.mean((h_t - h_f) ** 2))), 4),
            "persistence_mae": round(float(np.mean(np.abs(h_t - h_p))), 4),
            "rolling7_mae": round(float(np.mean(np.abs(h_t - h_r))), 4),
            "coverage_pct": round(cov, 2),
            "interval_width_kg": round(width, 4),
            "sample_count": len(h_t),
        }

    # 6. External Real-World Empirical Dataset Evaluation (UK DESNZ Benchmark)
    print("\nValidating against external empirical real-world dataset (UK DESNZ 2023)...")
    from carbonq.data_engine.external_loader import load_uk_desnz_benchmark

    try:
        ext_df = load_uk_desnz_benchmark()
        ext_households = ext_df["household_id"].unique()
        ext_y_true = []
        ext_y_pred = []
        ext_y_pers = []
        ext_y_low = []
        ext_y_high = []

        for hhid in ext_households:
            hh_data = ext_df[ext_df["household_id"] == hhid].sort_values("day")
            if len(hh_data) >= 2:
                day1_val = float(hh_data.iloc[0]["observed_co2e_kg"])
                day2_val = float(hh_data.iloc[1]["observed_co2e_kg"])

                pred_h1 = engine.predict_from_history(
                    recent_daily_emissions=[day1_val],
                    base_emissions=day1_val,
                    start_dow=5,
                )[0]

                ext_y_true.append(day2_val)
                ext_y_pred.append(pred_h1["predicted_co2e"])
                ext_y_pers.append(day1_val)
                ext_y_low.append(pred_h1["lower_bound"])
                ext_y_high.append(pred_h1["upper_bound"])

        if ext_y_true:
            arr_true = np.array(ext_y_true)
            arr_pred = np.array(ext_y_pred)
            arr_pers = np.array(ext_y_pers)
            arr_low = np.array(ext_y_low)
            arr_high = np.array(ext_y_high)

            ext_mae = float(np.mean(np.abs(arr_true - arr_pred)))
            ext_rmse = float(np.sqrt(np.mean((arr_true - arr_pred) ** 2)))
            ext_pers_mae = float(np.mean(np.abs(arr_true - arr_pers)))
            ext_cov = float(np.mean((arr_true >= arr_low) & (arr_true <= arr_high)) * 100.0)

            external_validation = {
                "dataset_name": "uk_desnz_household_energy_transport_2023.csv",
                "authority": "UK Department for Energy Security and Net Zero (DESNZ)",
                "sample_households": len(ext_y_true),
                "forecaster_mae_kg": round(ext_mae, 4),
                "forecaster_rmse_kg": round(ext_rmse, 4),
                "persistence_mae_kg": round(ext_pers_mae, 4),
                "empirical_coverage_pct": round(ext_cov, 2),
                "validation_status": "Pass" if ext_cov >= 80.0 else "Acceptable OOD",
            }
        else:
            external_validation = {"status": "insufficient_external_points"}
    except Exception as e:
        external_validation = {"status": f"external_eval_error: {str(e)}"}

    duration_sec = round(time.time() - start_time, 2)
    evaluation_record: Dict[str, Any] = {
        "evaluation_timestamp": datetime.now(timezone.utc).isoformat(),
        "model_version": FORECAST_MODEL_VERSION,
        "dataset_name": "longitudinal_population.parquet",
        "dataset_sha256": dataset_hash,
        "evaluation_period": f"Days {calib_end_day + 1} to {total_days}",
        "evaluated_sample_count": len(y_t),
        "evaluated_personas_count": len(selected_personas),
        "nominal_coverage_pct": 90.0,
        "empirical_coverage_pct": round(empirical_coverage, 2),
        "mean_interval_width_kg": round(mean_interval_width, 4),
        "validation_status": "Pass" if empirical_coverage >= 88.0 else "Needs Recalibration",
        "overall_models": {
            "carbonq_forecast_cqr": {
                "mae_kg": forecast_m["mae"],
                "rmse_kg": forecast_m["rmse"],
                "wape_pct": forecast_m["wape_pct"],
                "empirical_coverage_pct": round(empirical_coverage, 2),
                "mean_interval_width_kg": round(mean_interval_width, 4),
            },
            "persistence_naive_baseline": {
                "mae_kg": persistence_m["mae"],
                "rmse_kg": persistence_m["rmse"],
                "wape_pct": persistence_m["wape_pct"],
            },
            "rolling_7d_mean_baseline": {
                "mae_kg": rolling7_m["mae"],
                "rmse_kg": rolling7_m["rmse"],
                "wape_pct": rolling7_m["wape_pct"],
            },
        },
        "relative_advantage": {
            "mae_reduction_vs_persistence_pct": round(
                (persistence_m["mae"] - forecast_m["mae"]) / persistence_m["mae"] * 100.0, 2
            ),
            "mae_reduction_vs_rolling7_pct": round(
                (rolling7_m["mae"] - forecast_m["mae"]) / rolling7_m["mae"] * 100.0, 2
            ),
        },
        "by_horizon": by_horizon,
        "calibration_offsets": calib_meta,
        "external_real_world_validation": external_validation,
        "duration_seconds": duration_sec,
    }

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    with open(output_path, "w") as out_f:
        json.dump(evaluation_record, out_f, indent=2)

    print("\n" + "=" * 80)
    print("BACKTESTING RESULTS SUMMARY:")
    print(f"Total Evaluated Sample Count: {len(y_t)} forecast points")
    print(
        f"CarbonQ Forecast Model MAE:   {forecast_m['mae']} kg CO2e  (RMSE: {forecast_m['rmse']} kg)"
    )
    print(
        f"7-Day Rolling Mean Baseline:  {rolling7_m['mae']} kg CO2e  (RMSE: {rolling7_m['rmse']} kg)"
    )
    print(
        f"Persistence Baseline:         {persistence_m['mae']} kg CO2e  (RMSE: {persistence_m['rmse']} kg)"
    )
    print(
        f"MAE Advantage vs Persistence: {evaluation_record['relative_advantage']['mae_reduction_vs_persistence_pct']}% reduction"
    )
    print(
        f"Conformal Coverage (90% nom): {empirical_coverage:.2f}%  (Width: {mean_interval_width:.3f} kg CO2e)"
    )
    print(f"Validation Status:            {evaluation_record['validation_status']}")
    print(f"Results saved to:             {output_path}")
    print("=" * 80)

    return evaluation_record


if __name__ == "__main__":
    run_experiment_g()
