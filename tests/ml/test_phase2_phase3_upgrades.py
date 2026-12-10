"""Verification tests for Phase 2 & Phase 3 ML, Conformal, OOD, and Neural upgrades."""

import numpy as np
import pandas as pd

from carbonq.core.calculation_engine import extract_extended_features
from carbonq.edge.vectorizer import extract_telematics_regime, vectorize_pings
from carbonq.models.carbon_autoencoder import CarbonImputer
from carbonq.models.cqr_uncertainty import ConformalQuantileCalibrator
from carbonq.models.forecast_engine import CarbonForecastEngine, build_forecasting_features
from carbonq.models.hybrid_residual import EXTENDED_RESIDUAL_FEATURE_COLS, HybridResidualEngine
from carbonq.models.ood_detector import OutOfDistributionDetector
from carbonq.models.stratum_classifier import StratumClassifier


def test_extended_residual_features_and_legacy_slicing():
    from datetime import date

    items = [
        {
            "category": "transport",
            "activity_type": "car_petrol_compact",
            "normalized_quantity": 20.0,
            "co2e_kg": 2.84,
        }
    ]
    ctx = {
        "ambient_temp_c": 31.0,
        "congestion_index": 1.6,
        "co_occupants": 1,
        "ef_grid_marginal": 0.82,
        "avg_velocity_kmh": 18.5,
        "idle_minutes": 12.0,
    }
    ext = extract_extended_features(items, ctx, date(2026, 10, 2))
    assert ext.shape == (1, 18)
    assert ext[0, 15] == 0.82
    assert ext[0, 16] == 18.5
    assert ext[0, 17] == 12.0

    # 15-feature legacy model must slice 18-D input cleanly
    rng = np.random.RandomState(42)
    X_15 = rng.normal(size=(80, 15))
    y_15 = rng.normal(size=80)
    eng_15 = HybridResidualEngine().fit(X_15, y_15)
    pred_15 = eng_15.predict_residual(ext)
    assert pred_15.shape == (1,)

    # 18-feature model uses all 18 columns
    X_18 = rng.normal(size=(80, 18))
    eng_18 = HybridResidualEngine().fit(X_18, y_15)
    assert eng_18.feature_names == EXTENDED_RESIDUAL_FEATURE_COLS
    assert eng_18.predict_residual(ext).shape == (1,)


def test_per_stratum_ood_and_entropy_gated_stratum_classifier():
    rng = np.random.RandomState(7)
    X_a = rng.normal(loc=0.0, scale=0.5, size=(220, 15))
    X_b = rng.normal(loc=8.0, scale=0.5, size=(220, 15))
    X = np.vstack([X_a, X_b])
    groups = [1] * 220 + [2] * 220

    det = OutOfDistributionDetector.fit_from_data(X, groups=groups, min_group_size=200)
    assert set(det.stratum_stats.keys()) == {1, 2}
    # Point at stratum 2 centroid should be IN_DISTRIBUTION via per-stratum Mahalanobis
    score, status, _, _ = det.score_features(np.full((1, 15), 8.0))
    assert status == "IN_DISTRIBUTION", f"Expected IN_DISTRIBUTION, got {status} (score={score})"

    # Physical hard bound still forces FAR_OOD
    x_extreme = np.zeros((1, 15))
    x_extreme[0, 3] = 600.0
    _, extreme_status, _, _ = det.score_features(x_extreme)
    assert extreme_status == "FAR_OOD"

    # Entropy-gated StratumClassifier returns None when uncertain
    clf = StratumClassifier().fit(X, np.array(groups))
    midpoint = np.full((1, 15), 4.0)
    assert clf.predict_confident(midpoint, min_confidence=0.99) is None
    assert clf.predict_confident(np.zeros((1, 15)), min_confidence=0.55) is not None


def test_cqr_non_crossing_before_correction():
    rng = np.random.RandomState(11)
    X = rng.normal(size=(120, 4))
    y = rng.normal(size=120)
    cal = ConformalQuantileCalibrator(alpha=0.10).fit(X[:80], y[:80])
    cal.calibrate(X[80:], y[80:])
    lo, hi, w = cal.predict_interval(X[80:], np.full(40, 10.0))
    assert np.all(hi >= lo)
    assert np.all(w >= 0.0)


def test_forecast_horizon_aci_adapts_radius():
    rng = np.random.RandomState(5)
    rows = []
    for day in range(60):
        rows.append(
            {
                "persona_id": "p1",
                "day": day,
                "dow": day % 7,
                "temp_ambient": 28.0,
                "congestion_index": 1.2,
                "e_base": 5.0 + 0.1 * (day % 7),
                "e_true": 5.5 + rng.normal(scale=0.6),
            }
        )
    df = build_forecasting_features(pd.DataFrame(rows)).dropna()
    split = len(df) // 2
    eng = CarbonForecastEngine(horizons=[1, 2])
    eng.fit_and_calibrate(df.iloc[:split], df.iloc[split:])
    r_before = eng.horizon_models[1].conformal_radius
    # Burst of misses should shrink aci_alpha and widen radius
    r_after = eng.update_horizon_aci(1, [False] * 10, gamma=0.05)
    assert r_after is not None and r_after >= r_before


def test_context_conditioned_heteroscedastic_autoencoder_and_telematics(tmp_path):
    rng = np.random.RandomState(9)
    X = np.abs(rng.normal(loc=5.0, scale=2.0, size=(64, 6)))
    ctx = rng.normal(size=(64, 5))
    imp = CarbonImputer(seed=9).fit(X, epochs=2, context=ctx, heteroscedastic=True)
    path = str(tmp_path / "cwae_ctx.pt")
    imp.save(path)
    loaded = CarbonImputer.load(path)
    assert loaded.fitted is True
    assert loaded.context_dim == 5
    assert loaded.heteroscedastic is True

    X_inc = X[:2].copy()
    X_inc[0, 0] = np.nan
    X_inc[1, 3] = np.nan
    imputed, unc = loaded.impute_with_uncertainty(X_inc, context=ctx[:2])
    assert np.all(np.isfinite(imputed))
    assert unc[0, 0] > 0.0 and unc[0, 1] == 0.0

    pings = [
        {"lat": 12.9716, "lon": 77.5946, "t": 0.0},
        {"lat": 12.9720, "lon": 77.5946, "t": 30.0},
        {"lat": 12.9720, "lon": 77.5946, "t": 90.0},
        {"lat": 12.9800, "lon": 77.5946, "t": 150.0},
    ]
    vec = vectorize_pings(pings)
    regime = extract_telematics_regime(pings)
    assert vec.km > 0.0
    assert 0.0 <= regime["idle_ratio"] <= 1.0
    assert regime["speed_std_kmh"] >= 0.0
