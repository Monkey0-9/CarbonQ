"""Issue #1: DynamicGridFactorProvider — formula, TTL cache, fail-closed fallback."""
import time

from carbonq.core.dynamic_grid import (
    DynamicGridFactorProvider,
    marginal_intensity,
    STATIC_CEA_FACTOR,
)


def test_marginal_intensity_weights_by_dispatch():
    dispatch = [
        {"source": "solar", "power_mw": 4000.0},
        {"source": "coal", "power_mw": 6000.0},
    ]
    ef = marginal_intensity(dispatch)
    expected = (4000 * 0.041 + 6000 * 0.98) / 10000.0
    assert abs(ef - expected) < 1e-9


def test_marginal_intensity_rejects_empty_and_negative():
    import pytest

    with pytest.raises(ValueError):
        marginal_intensity([])
    with pytest.raises(ValueError):
        marginal_intensity([{"source": "coal", "power_mw": -5.0}])


def test_disabled_provider_returns_static():
    provider = DynamicGridFactorProvider(enabled=False)
    reading = provider.get_factor("IN-NAT")
    assert reading.factor == STATIC_CEA_FACTOR
    assert reading.provenance == "static"


def test_ttl_cache_avoids_second_poll():
    provider = DynamicGridFactorProvider(enabled=False, cache_ttl_s=900)
    first = provider.get_factor("IN-KA")
    second = provider.get_factor("IN-KA")
    assert first.as_of == second.as_of
    provider.invalidate("IN-KA")
    third = provider.get_factor("IN-KA")
    assert third.as_of >= first.as_of


def test_unreachable_feed_falls_back_with_flag():
    provider = DynamicGridFactorProvider(
        enabled=True,
        feed_url="http://127.0.0.1:9/no-feed",
        timeout_s=0.3,
        cache_ttl_s=0,
    )
    reading = provider.get_factor("IN-NAT")
    assert reading.factor == STATIC_CEA_FACTOR
    assert reading.provenance == "fallback"
    assert provider.fallback_count >= 1


def test_factors_endpoint_surfaces_live_flag():
    from fastapi.testclient import TestClient
    from carbonq.api.main import app

    client = TestClient(app)
    res = client.get("/api/v1/factors")
    assert res.status_code == 200
    body = res.json()
    live = body["live_marginal_grid_factor"]
    assert live["provenance"] in ("live", "fallback", "static")
    assert live["factor_kg_per_kwh"] > 0
