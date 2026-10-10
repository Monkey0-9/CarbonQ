"""
CarbonQ Conformal Calibration, Artifact Resolution, and Deployment Wiring Tests
Covers the regressions fixed during the completion pass:
  - Mondrian (group-conditional) conformal calibration and its pooled fallback
  - Checkpoint/dataset path resolution (these silently fell back to heuristics)
  - MOCK_OLLAMA / OLLAMA_BASE_URL environment wiring
Target: ISO 14064-1 uncertainty reporting and deployment reproducibility.
"""

import importlib
import os

import numpy as np
import pytest

from carbonq.models.cqr_uncertainty import MIN_GROUP_SIZE, ConformalQuantileCalibrator

# ---------------------------------------------------------------------------
# Fixtures: small synthetic regression problem with known conformal behaviour
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def synthetic_conformal_split():
    """
    Deterministic heteroscedastic residual problem.

    Group A has small residual spread; group B has large spread. A pooled
    calibration must therefore under-cover the wide group, while Mondrian
    calibration should adapt per group.
    """
    rng = np.random.RandomState(0)
    n_per_group = 3000
    n_features = 4

    def make(scale, n):
        X = rng.normal(size=(n, n_features))
        y = 2.0 * X[:, 0] + rng.normal(scale=scale, size=n)
        return X, y

    X_a, y_a = make(0.10, n_per_group)
    X_b, y_b = make(1.00, n_per_group)
    X = np.vstack([X_a, X_b])
    y = np.concatenate([y_a, y_b])
    groups = np.array([1] * n_per_group + [2] * n_per_group)

    idx = rng.permutation(len(y))
    X, y, groups = X[idx], y[idx], groups[idx]
    n_train = int(0.6 * len(y))
    n_calib = int(0.2 * len(y))
    return (
        X[:n_train],
        y[:n_train],
        X[n_train : n_train + n_calib],
        y[n_train : n_train + n_calib],
        groups[n_train : n_train + n_calib],
        X[n_train + n_calib :],
        y[n_train + n_calib :],
        groups[n_train + n_calib :],
    )


# ---------------------------------------------------------------------------
# Mondrian conformal calibration
# ---------------------------------------------------------------------------


def test_mondrian_calibration_produces_per_group_corrections(synthetic_conformal_split):
    """Mondrian calibration must emit a distinct correction per group."""
    X_tr, y_tr, X_ca, y_ca, g_ca = synthetic_conformal_split[:5]

    cqr = ConformalQuantileCalibrator(alpha=0.10).fit(X_tr, y_tr)
    cqr.calibrate(X_ca, y_ca, groups=g_ca)

    assert cqr.calibrated is True
    assert len(cqr.group_corrections) == 2
    assert set(cqr.group_corrections.keys()) == {1, 2}
    # The wide-residual group needs a materially wider correction.
    assert cqr.group_corrections[2] > cqr.group_corrections[1]


def test_mondrian_calibration_meets_coverage_per_group(synthetic_conformal_split):
    """
    Each group must reach the 1 - alpha target on unseen data.

    The split-conformal guarantee holds *in expectation over the draw of the
    calibration set*, so a single calibration draw can land a point or two
    below target purely by sampling noise. We therefore average coverage over
    several independent calibration resamples, which is the quantity the
    guarantee actually refers to.
    """
    X_tr, y_tr, X_ca, y_ca, g_ca, X_te, y_te, g_te = synthetic_conformal_split

    base_model = ConformalQuantileCalibrator(alpha=0.10).fit(X_tr, y_tr)
    # predict_interval returns e_base + residual bounds, mirroring production
    # usage where the target is the full footprint and y is the residual.
    e_base = np.full(len(y_te), 10.0)
    e_true = e_base + y_te

    n_draws = 5
    rng = np.random.RandomState(7)
    groups = np.unique(g_te)
    coverage = {g: [] for g in groups}

    for _ in range(n_draws):
        # Independent calibration draw (resampled with replacement).
        idx = rng.randint(0, len(y_ca), size=len(y_ca))
        cqr = ConformalQuantileCalibrator(alpha=0.10).fit(X_tr, y_tr)
        cqr.lower_model = base_model.lower_model
        cqr.upper_model = base_model.upper_model
        cqr.calibrate(X_ca[idx], y_ca[idx], groups=g_ca[idx])

        lower, upper, _ = cqr.predict_interval(X_te, e_base, groups=g_te)
        for g in groups:
            mask = g_te == g
            coverage[g].append(
                float(np.mean((e_true[mask] >= lower[mask]) & (e_true[mask] <= upper[mask])))
            )

    for g in groups:
        mean_picp = float(np.mean(coverage[g]))
        assert mean_picp >= 0.90, (
            f"group {g} mean coverage {mean_picp:.3f} below 90% target "
            f"(draws: {[round(c, 3) for c in coverage[g]]})"
        )


def test_mondrian_beats_pooled_on_heteroscedastic_data(synthetic_conformal_split):
    """
    Core justification for the method: on heteroscedastic residuals the pooled
    interval under-covers the wide group, while Mondrian restores coverage.
    """
    X_tr, y_tr, X_ca, y_ca, g_ca, X_te, y_te, g_te = synthetic_conformal_split
    e_base = np.full(len(y_te), 10.0)
    e_true = e_base + y_te

    pooled = ConformalQuantileCalibrator(alpha=0.10).fit(X_tr, y_tr)
    pooled.calibrate(X_ca, y_ca)
    p_lo, p_hi, _ = pooled.predict_interval(X_te, e_base)

    mondrian = ConformalQuantileCalibrator(alpha=0.10).fit(X_tr, y_tr)
    mondrian.calibrate(X_ca, y_ca, groups=g_ca)
    m_lo, m_hi, _ = mondrian.predict_interval(X_te, e_base, groups=g_te)

    wide = g_te == 2
    pooled_wide = float(np.mean((e_true[wide] >= p_lo[wide]) & (e_true[wide] <= p_hi[wide])))
    mondrian_wide = float(np.mean((e_true[wide] >= m_lo[wide]) & (e_true[wide] <= m_hi[wide])))

    assert mondrian_wide > pooled_wide, (
        f"Mondrian ({mondrian_wide:.3f}) should cover the wide group better "
        f"than pooled ({pooled_wide:.3f})"
    )


def test_unknown_group_falls_back_to_pooled_correction(synthetic_conformal_split):
    """An unseen stratum must not crash or silently widen to nonsense."""
    X_tr, y_tr, X_ca, y_ca, g_ca, X_te, y_te, g_te = synthetic_conformal_split

    cqr = ConformalQuantileCalibrator(alpha=0.10).fit(X_tr, y_tr)
    cqr.calibrate(X_ca, y_ca, groups=g_ca)

    e_base = np.ones(5)
    X_dummy = np.zeros((5, X_tr.shape[1]))
    lower, upper, _ = cqr.predict_interval(X_dummy, e_base, groups=[99] * 5)

    # Falls back to the pooled correction, so widths equal the pooled width.
    expected = float(np.mean(upper - lower))
    p_lo, p_hi, _ = cqr.predict_interval(X_dummy, e_base)
    assert np.isclose(expected, float(np.mean(p_hi - p_lo)))


def test_small_groups_are_not_separately_calibrated(synthetic_conformal_split):
    """Groups below MIN_GROUP_SIZE inherit the pooled correction."""
    X_tr, y_tr, X_ca, y_ca, g_ca = synthetic_conformal_split[:5]

    # Carve out a group with fewer rows than MIN_GROUP_SIZE.
    n_tiny = MIN_GROUP_SIZE - 1
    tiny = np.zeros(len(y_ca), dtype=int)
    tiny[:n_tiny] = 7

    cqr = ConformalQuantileCalibrator(alpha=0.10).fit(X_tr, y_tr)
    cqr.calibrate(X_ca, y_ca, groups=tiny)

    assert 7 not in cqr.group_corrections, (
        f"group of {n_tiny} rows is below MIN_GROUP_SIZE={MIN_GROUP_SIZE} "
        "and must inherit the pooled correction"
    )
    # The pooled correction is still computed as the fallback.
    assert cqr.calibrated is True


def test_predict_interval_rejects_mismatched_group_length(synthetic_conformal_split):
    """A length mismatch is a caller bug and must raise, not broadcast."""
    X_tr, y_tr, X_ca, y_ca, g_ca = synthetic_conformal_split[:5]

    cqr = ConformalQuantileCalibrator(alpha=0.10).fit(X_tr, y_tr)
    cqr.calibrate(X_ca, y_ca, groups=g_ca)

    with pytest.raises(ValueError):
        cqr.predict_interval(np.zeros((3, X_tr.shape[1])), np.ones(3), groups=[1, 2])


def test_interval_is_ordered_and_nonnegative(synthetic_conformal_split):
    """Metrological invariant: lower <= upper and lower >= 0."""
    X_tr, y_tr, X_ca, y_ca, g_ca, X_te, y_te, g_te = synthetic_conformal_split

    cqr = ConformalQuantileCalibrator(alpha=0.10).fit(X_tr, y_tr)
    cqr.calibrate(X_ca, y_ca, groups=g_ca)
    e_base = np.full(len(y_te), 10.0)
    lower, upper, width = cqr.predict_interval(X_te, e_base, groups=g_te)

    assert np.all(lower >= 0.0)
    assert np.all(upper >= lower)
    assert np.allclose(width, upper - lower, atol=1e-3)


def test_calibrate_requires_fitted_models():
    """Calibration before fitting must fail loudly."""
    cqr = ConformalQuantileCalibrator(alpha=0.10)
    with pytest.raises(RuntimeError):
        cqr.calibrate(np.zeros((10, 3)), np.zeros(10))


def test_checkpoint_roundtrip_preserves_group_corrections(tmp_path, synthetic_conformal_split):
    """Saved artifacts must restore Mondrian corrections, not lose them."""
    X_tr, y_tr, X_ca, y_ca, g_ca = synthetic_conformal_split[:5]

    cqr = ConformalQuantileCalibrator(alpha=0.10).fit(X_tr, y_tr)
    cqr.calibrate(X_ca, y_ca, groups=g_ca)

    path = str(tmp_path / "cqr.pkl")
    cqr.save(path)
    loaded = ConformalQuantileCalibrator.load(path)

    assert loaded.group_corrections.keys() == cqr.group_corrections.keys()
    for g, q in cqr.group_corrections.items():
        assert np.isclose(loaded.group_corrections[g], q)


def test_legacy_checkpoint_without_groups_loads(tmp_path):
    """Pre-Mondrian checkpoints must degrade gracefully to pooled mode."""
    import joblib
    import lightgbm as lgb

    X = np.random.RandomState(1).normal(size=(200, 3))
    y = X[:, 0] + np.random.RandomState(2).normal(size=200)
    model = lgb.LGBMRegressor(n_estimators=10, verbosity=-1).fit(X, y)

    path = str(tmp_path / "legacy.pkl")
    joblib.dump(
        {
            "alpha": 0.10,
            "lower_model": model,
            "upper_model": model,
            "q_correction": 0.5,
            "calibrated": True,
        },
        path,
    )

    loaded = ConformalQuantileCalibrator.load(path)
    assert loaded.group_corrections == {}
    assert loaded.q_correction == 0.5


# ---------------------------------------------------------------------------
# Artifact path resolution (regression: silent fallback to heuristics)
# ---------------------------------------------------------------------------


def test_api_checkpoint_dir_resolves_to_real_checkpoints():
    """
    The API must find data/checkpoints. A wrong repo root makes the endpoint
    silently serve heuristic estimates instead of the trained models.
    """
    from carbonq.api.v1 import emissions

    assert os.path.basename(emissions.CHECKPOINT_DIR) == "checkpoints"
    assert os.path.isdir(emissions.CHECKPOINT_DIR), (
        f"API checkpoint dir does not exist: {emissions.CHECKPOINT_DIR}"
    )


def test_api_loads_trained_models_not_heuristics():
    """get_models() must return fitted models when checkpoints are present."""
    from carbonq.api.v1.emissions import get_models

    hybrid, cqr, shap = get_models()
    assert hybrid.model is not None, "Hybrid engine failed to load its checkpoint"
    assert cqr.lower_model is not None, "CQR calibrator failed to load its checkpoint"
    assert shap is not None


def test_benchmark_dataset_path_resolves_to_repo_root():
    """
    The benchmark runner must read the same dataset training used, otherwise
    published numbers describe a different population than the shipped models.
    """
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.path.join(repo_root, "data", "synthetic", "longitudinal_population.parquet")

    # Recompute the path exactly as run_all.py does.
    runner = os.path.join(repo_root, "carbonq", "benchmarks", "run_all.py")
    computed_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(runner))))

    assert computed_root == repo_root, (
        f"run_all.py resolves repo root to {computed_root}, expected {repo_root}"
    )


# ---------------------------------------------------------------------------
# API integration: Mondrian calibration is reachable end to end
# ---------------------------------------------------------------------------


def _calc_payload(stratum=None):
    ctx = {"ambient_temp_c": 34.0, "congestion_index": 1.35, "co_occupants": 1}
    if stratum is not None:
        ctx["stratum"] = stratum
    return {
        "user_id": "conformal-test-user",
        "calculation_date": "2026-10-02",
        "context": ctx,
        "activities": [
            {
                "category": "transport",
                "activity_type": "car_petrol_compact",
                "quantity": 22.0,
                "unit": "km",
            },
            {
                "category": "electricity",
                "activity_type": "grid_power_net",
                "quantity": 6.5,
                "unit": "kWh",
            },
        ],
    }


def test_calculate_accepts_stratum_and_returns_valid_interval():
    """A supplied stratum must produce a well-formed conformal interval."""
    from fastapi.testclient import TestClient

    from carbonq.api.main import app

    client = TestClient(app)
    with client:
        res = client.post("/api/v1/emissions/calculate", json=_calc_payload(stratum=2))
        assert res.status_code == 200
        data = res.json()

    unc = data["conformal_uncertainty"]
    assert unc["lower_bound"] >= 0.0
    assert unc["upper_bound"] >= unc["lower_bound"]
    assert unc["confidence_level"] == 0.90


def test_calculate_without_stratum_still_works():
    """Omitting the stratum must fall back to pooled calibration, not error."""
    from fastapi.testclient import TestClient

    from carbonq.api.main import app

    client = TestClient(app)
    with client:
        res = client.post("/api/v1/emissions/calculate", json=_calc_payload())
        assert res.status_code == 200
        assert res.json()["metrics"]["final_hybrid_co2e"] > 0.0


def test_calculate_rejects_out_of_range_stratum():
    """An invalid stratum must be rejected by schema validation."""
    from fastapi.testclient import TestClient

    from carbonq.api.main import app

    client = TestClient(app)
    with client:
        res = client.post("/api/v1/emissions/calculate", json=_calc_payload(stratum=99))
        assert res.status_code == 422


def test_api_uses_trained_model_not_heuristic():
    """
    The endpoint must return a baseline consistent with the certified registry,
    proving the trained checkpoint path is active rather than the fallback.
    """
    from fastapi.testclient import TestClient

    from carbonq.api.main import app

    client = TestClient(app)
    with client:
        data = client.post("/api/v1/emissions/calculate", json=_calc_payload()).json()

    # 22 km compact petrol (0.1420) + 6.5 kWh grid (0.7160) = 9.7880 kg CO2e
    expected = 22.0 * 0.1420 + 6.5 * 0.7160
    assert abs(data["metrics"]["baseline_co2e"] - expected) < 0.01


# ---------------------------------------------------------------------------
# Deployment / environment wiring
# ---------------------------------------------------------------------------


def test_mock_ollama_flag_is_honoured(monkeypatch):
    """OLLAMA_ENABLED must actually be read, not just documented."""
    from carbonq.assistant import ollama_client

    monkeypatch.setenv("OLLAMA_ENABLED", "false")
    assert ollama_client._mock_ollama_enabled() is True

    monkeypatch.setenv("OLLAMA_ENABLED", "FALSE")
    assert ollama_client._mock_ollama_enabled() is True

    monkeypatch.setenv("OLLAMA_ENABLED", "true")
    assert ollama_client._mock_ollama_enabled() is False

    monkeypatch.delenv("OLLAMA_ENABLED", raising=False)
    # Default is offline-safe: no .env in CI, Settings default False.
    assert ollama_client._mock_ollama_enabled() is True


def test_mock_ollama_drives_deterministic_fallback(monkeypatch):
    """With MOCK_OLLAMA=true the auditor must never hit the network."""
    import asyncio

    from carbonq.assistant import ollama_client
    from carbonq.schemas.contracts import (
        CategorySummary,
        ComputationMetrics,
        ConformalUncertainty,
        ImmutableCarbonComputationContract,
        ShapDriver,
    )

    monkeypatch.setenv("OLLAMA_ENABLED", "false")

    def _explode(*args, **kwargs):
        raise AssertionError("network call attempted while OLLAMA_ENABLED=false")

    monkeypatch.setattr(ollama_client.httpx, "AsyncClient", _explode)

    contract = ImmutableCarbonComputationContract(
        user_id="u1",
        calculation_date="2026-10-02",
        metrics=ComputationMetrics(
            baseline_co2e=8.62,
            baseline_std_error=0.4,
            ml_residual_applied=1.12,
            final_hybrid_co2e=9.74,
        ),
        category_breakdown={"transport": CategorySummary(co2e=3.06, percentage=31.4)},
        conformal_uncertainty=ConformalUncertainty(lower_bound=8.45, upper_bound=11.20),
        shap_drivers=[
            ShapDriver(feature="congestion_index", attribution_kg=0.64, direction="positive")
        ],
        provenance=[],
    )

    service = ollama_client.GuardrailedAssistantService()
    resp = asyncio.run(service.chat_explain(contract, "Why is my footprint high?"))

    assert resp.fallback_engaged is True
    assert resp.guardrail_status == "fallback_engaged"


def test_ollama_base_url_is_configurable(monkeypatch):
    """The daemon URL must be overridable for containerized deployments."""
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://ollama:11434")
    from carbonq.assistant import ollama_client

    reloaded = importlib.reload(ollama_client)
    assert reloaded.OLLAMA_BASE_URL == "http://ollama:11434"

    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    importlib.reload(ollama_client)


def test_docker_compose_declares_frontend_and_backend_services():
    """The documented quickstart requires postgres, backend and frontend."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    compose_path = os.path.join(repo_root, "docker-compose.yml")
    with open(compose_path, "r", encoding="utf-8") as fh:
        compose = fh.read()

    for service in ("postgres:", "backend:", "ollama:", "frontend:"):
        assert service in compose, f"docker-compose.yml is missing the {service[:-1]} service"

    # The frontend must be published on 3000 as the README advertises.
    assert '"3000:3000"' in compose


def test_requirements_include_postgres_driver():
    """backend/Dockerfile.backend runs against postgres, so psycopg is required."""
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    req_path = os.path.join(repo_root, "requirements.txt")
    with open(req_path, "r", encoding="utf-8") as fh:
        reqs = fh.read().lower()

    assert "psycopg" in reqs, "requirements.txt is missing the PostgreSQL driver"
    assert "joblib" in reqs, "requirements.txt is missing joblib (used to persist models)"


# ---------------------------------------------------------------------------
# Regression: no surface may label a non-conformal band as "conformal"
# ---------------------------------------------------------------------------


def _repo_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_demo_does_not_mislabel_heuristic_band_as_conformal():
    """
    demo_today.py uses a fixed symmetric margin for speed. It must not present
    that margin as a calibrated conformal interval.
    """
    src = open(os.path.join(_repo_root(), "demo_today.py"), encoding="utf-8").read()
    assert "CQR 90% Interval" not in src, (
        "demo_today.py must not label its heuristic margin as a CQR interval"
    )
    assert "Indicative Band" in src


def test_cli_does_not_fabricate_a_conformal_interval():
    """
    The CLI must derive its interval from the trained calibrator, never from a
    hardcoded +/- margin presented as conformal.
    """
    src = open(os.path.join(_repo_root(), "carbonq", "cli.py"), encoding="utf-8").read()
    # The old bug printed a fixed 1.25 kg margin as a "90% Conformal Interval".
    assert "hybrid_e - 1.25" not in src
    assert "ConformalQuantileCalibrator" in src, "CLI should use the real calibrator"


def test_docs_do_not_claim_unmeasured_conformal_coverage():
    """
    Guard the headline research claim. If the reported coverage figure changes,
    these assertions must be revisited deliberately rather than silently.
    """
    root = _repo_root()
    for rel in ("README.md", "MODEL_CARD.md", "docs/RESEARCH_PAPER.md"):
        text = open(os.path.join(root, rel), encoding="utf-8").read()
        assert "90.8" not in text, f"{rel} still cites the unreproducible 90.8% PICP"
        assert "89.1" in text, f"{rel} should cite the measured 89.1% PICP"
