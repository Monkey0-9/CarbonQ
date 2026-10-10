"""
Unit & Integration Tests: Carbon Forecasting Engine, Conformal Calibration, and Backtesting
Target Standard: ISO 14064-1, Conformal Quantile Regression (CQR)
"""

import os

import pytest
from fastapi.testclient import TestClient

from carbonq.api.main import app
from carbonq.models.forecast_engine import (
    CONFIDENCE_LEVEL,
    FORECAST_MODEL_VERSION,
    CarbonForecastEngine,
)


@pytest.fixture
def client():
    return TestClient(app)


class TestForecastModelEngine:
    """Verifies model loading, inference shapes, physical invariants, and calibration."""

    def test_checkpoint_artifact_exists_and_loads(self):
        ckpt_path = "data/checkpoints/forecast_engine.pkl"
        assert os.path.exists(ckpt_path), f"Checkpoint missing at {ckpt_path}"
        engine = CarbonForecastEngine.load(ckpt_path)
        assert engine.model_version == FORECAST_MODEL_VERSION
        assert len(engine.horizon_models) == 7
        for h in range(1, 8):
            assert h in engine.horizon_models
            assert engine.horizon_models[h].regressor is not None
            assert engine.horizon_models[h].conformal_radius > 0.0

    def test_multi_horizon_prediction_invariants(self):
        ckpt_path = "data/checkpoints/forecast_engine.pkl"
        engine = CarbonForecastEngine.load(ckpt_path)

        # 7 past daily observations (e.g. urban commuter profile)
        past_emissions = [7.2, 6.8, 8.1, 7.5, 6.9, 5.4, 6.1]
        preds = engine.predict_from_history(past_emissions, base_emissions=6.5)

        assert len(preds) == 7
        for p in preds:
            h = p["horizon"]
            val = p["predicted_co2e"]
            low = p["lower_bound"]
            high = p["upper_bound"]
            width = p["interval_width"]

            # Physical non-negativity invariant
            assert val >= 0.0, f"Predicted CO2e cannot be negative (horizon {h}: {val})"
            assert low >= 0.0, f"Lower bound cannot be negative (horizon {h}: {low})"

            # Interval validity
            assert low <= val <= high, (
                f"Violated conformal bracket at h={h}: {low} <= {val} <= {high}"
            )
            assert width == round(high - low, 4)

    def test_leakage_safety_temporal_alignment(self):
        """Verifies that rolling window statistics only condition on past observations."""
        ckpt_path = "data/checkpoints/forecast_engine.pkl"
        engine = CarbonForecastEngine.load(ckpt_path)

        series_a = [5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 5.0]
        series_b = [5.0, 5.0, 5.0, 5.0, 5.0, 5.0, 25.0]  # Shock on latest day

        pred_a = engine.predict_from_history(series_a)
        pred_b = engine.predict_from_history(series_b)

        # Horizon 1 should reflect the shock
        assert pred_b[0]["predicted_co2e"] != pred_a[0]["predicted_co2e"]


class TestForecastApiEndpoints:
    """Verifies REST endpoints for 7-day inference and genuine evaluation metrics."""

    def test_get_seven_day_forecast_endpoint(self, client):
        resp = client.get("/api/v1/forecast/7-day")
        assert resp.status_code == 200
        data = resp.json()

        assert data["status"] == "success"
        assert data["model_version"] == FORECAST_MODEL_VERSION
        assert data["confidence_level"] == CONFIDENCE_LEVEL
        assert data["nominal_coverage_pct"] == 90.0
        assert data["cumulative_projected_co2e"] > 0.0

        assert len(data["historical"]) == 7
        assert len(data["forecast"]) == 7

        first_step = data["forecast"][0]
        assert first_step["horizon"] == 1
        assert "predicted_co2e" in first_step
        assert "lower_bound" in first_step
        assert "upper_bound" in first_step
        assert "interval_width" in first_step

    def test_get_forecast_evaluation_endpoint(self, client):
        resp = client.get("/api/v1/forecast/evaluation")
        assert resp.status_code == 200
        data = resp.json()

        assert data["model_version"] == FORECAST_MODEL_VERSION
        assert data["validation_status"] == "Pass"
        assert data["empirical_coverage_pct"] >= 88.0
        assert data["evaluated_sample_count"] > 1000

        # Verifies models comparison
        models = data["overall_models"]
        assert "carbonq_forecast_cqr" in models
        assert "persistence_naive_baseline" in models
        assert "rolling_7d_mean_baseline" in models

        # Check by_horizon granularity
        assert "day_1" in data["by_horizon"]
        assert "day_7" in data["by_horizon"]
