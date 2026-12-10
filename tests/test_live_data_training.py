"""Tests for live, government, institutional, and open-source data training ingestion."""

from unittest.mock import patch

import pandas as pd

from carbonq.data_engine import live_sources
from carbonq.models.carbon_autoencoder import ACTIVITY_COLS
from carbonq.models.hybrid_residual import RESIDUAL_FEATURE_COLS


def test_uk_desnz_rows_match_training_schema():
    df = live_sources.load_uk_desnz_as_training_rows()
    assert not df.empty
    for col in RESIDUAL_FEATURE_COLS + ACTIVITY_COLS + ["e_true", "r_true", "persona_id", "stratum"]:
        assert col in df.columns, f"Missing column: {col}"
    assert (df["e_true"] > 0).all()


def test_build_live_enriched_dataset_offline_fallback():
    with (
        patch.object(
            live_sources,
            "fetch_open_meteo_weather",
            return_value=({"Delhi": [{"date": "2026-01-01", "temp_c": 22.0}]}, "cached"),
        ),
        patch.object(
            live_sources,
            "fetch_uk_grid_carbon_intensity",
            return_value=({"current_kg_per_kwh": 0.21}, "cached"),
        ),
        patch.object(
            live_sources,
            "fetch_world_bank_india_priors",
            return_value=({"indicators": {}}, "fallback"),
        ),
        patch.object(
            live_sources,
            "fetch_owid_energy_priors",
            return_value=({"countries": {"IND": {"carbon_intensity_elec": 716.0}}}, "cached"),
        ),
        patch.object(live_sources, "load_live_db_activities", return_value=pd.DataFrame()),
    ):
        df, manifest = live_sources.build_live_enriched_dataset(num_personas=15, num_days=20, seed=42)

    assert len(df) >= 15 * 20
    assert manifest["sources"]["open_meteo_weather"]["status"] == "cached"
    assert manifest["sources"]["uk_desnz_2023"]["rows"] > 0
    for col in RESIDUAL_FEATURE_COLS + ACTIVITY_COLS + ["e_true", "r_true"]:
        assert col in df.columns


def test_global_regional_grid_factors():
    from carbonq.core.dynamic_grid import DynamicGridFactorProvider

    provider = DynamicGridFactorProvider(enabled=False)
    assert provider.get_factor("IN-NAT").factor == 0.716
    assert provider.get_factor("CN").factor == 0.582
    assert provider.get_factor("US").factor == 0.369
    assert provider.get_factor("GB").factor == 0.207
    assert provider.get_factor("GLOBAL").factor == 0.481


def test_live_temperature_for_region_fail_closed():
    live_sources._LIVE_TEMP_CACHE.clear()
    with patch("carbonq.data_engine.live_sources.httpx.Client", side_effect=RuntimeError("offline")):
        assert live_sources.fetch_live_temperature_for_region("CN", timeout_s=0.1) is None

