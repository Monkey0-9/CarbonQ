"""
CarbonQ Dynamic Regional Grid Emission Factor Provider (Roadmap Issue #1).

Polls regional NLDC/POSOCO 15-minute dispatch telemetry and computes the
real-time marginal carbon intensity:

    EF_grid(t) = sum_g P_g(t) * EF_g / sum_g P_g(t)

Fail-closed contract: any poller error, empty dispatch, or latency beyond
GRID_FEED_TIMEOUT_S falls back to the certified CEA v22.0 static registry
factor with provenance="fallback". When GRID_FEED_ENABLED is false (the
default), the static factor is always returned with provenance="static".
"""

from __future__ import annotations

import json
import time
import urllib.request
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

# Per-generation-source emission factors (kg CO2e/kWh), CEA-consistent defaults.
SOURCE_EF: Dict[str, float] = {
    "coal": 0.98,
    "lignite": 1.10,
    "gas": 0.47,
    "naphtha": 0.65,
    "diesel": 0.78,
    "hydro": 0.011,
    "nuclear": 0.012,
    "solar": 0.041,
    "wind": 0.011,
    "biomass": 0.18,
    "other_renewable": 0.03,
}

STATIC_CEA_FACTOR = 0.716  # CEA v22.0 weighted national average, kg CO2e/kWh
STATIC_FACTOR_ID = "elec_grid_in_cea_v22_net"

# Regional static grid emission factors (kg CO2e/kWh) from CEA v22.0, Ember/OWID, US EPA, UK DESNZ
REGIONAL_STATIC_FACTORS: Dict[str, float] = {
    "IN-NAT": 0.716,
    "IND": 0.716,
    "CN": 0.582,
    "CN-NAT": 0.582,
    "CHN": 0.582,
    "US": 0.369,
    "US-NAT": 0.369,
    "USA": 0.369,
    "GB": 0.207,
    "UK": 0.207,
    "GBR": 0.207,
    "EU": 0.242,
    "DE": 0.381,
    "DEU": 0.381,
    "FR": 0.056,
    "FRA": 0.056,
    "JP": 0.462,
    "JPN": 0.462,
    "AU": 0.549,
    "AUS": 0.549,
    "BR": 0.104,
    "BRA": 0.104,
    "GLOBAL": 0.481,
    "WLD": 0.481,
}


@dataclass
class GridFactorReading:
    factor: float
    provenance: str  # "live" | "fallback" | "static"
    region: str
    as_of: float
    source: str
    latency_s: float


class DynamicGridFactorProvider:
    """TTL-cached marginal grid factor with fail-closed static fallback."""

    def __init__(
        self,
        *,
        enabled: bool = False,
        feed_url: str = "",
        timeout_s: float = 1.5,
        cache_ttl_s: int = 900,
        static_factor: float = STATIC_CEA_FACTOR,
    ) -> None:
        self.enabled = enabled
        self.feed_url = feed_url
        self.timeout_s = timeout_s
        self.cache_ttl_s = cache_ttl_s
        self.static_factor = static_factor
        self._cache: Dict[str, GridFactorReading] = {}
        self.poll_count = 0
        self.fallback_count = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_factor(self, region: str = "IN-NAT") -> GridFactorReading:
        now = time.time()
        cached = self._cache.get(region)
        if cached is not None and (now - cached.as_of) < self.cache_ttl_s:
            return cached
        reading = self._resolve(region, now)
        self._cache[region] = reading
        return reading

    def invalidate(self, region: Optional[str] = None) -> None:
        if region is None:
            self._cache.clear()
        else:
            self._cache.pop(region, None)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _resolve(self, region: str, now: float) -> GridFactorReading:
        fallback_ef = (
            self.static_factor
            if region == "IN-NAT" or self.static_factor != STATIC_CEA_FACTOR
            else REGIONAL_STATIC_FACTORS.get(region.upper(), self.static_factor)
        )
        if not self.enabled or not self.feed_url:
            return GridFactorReading(
                factor=fallback_ef,
                provenance="static",
                region=region,
                as_of=now,
                source="Regional static registry (CEA/EPA/DESNZ/Ember)",
                latency_s=0.0,
            )
        started = time.monotonic()
        try:
            dispatch = self._poll_dispatch(region)
            factor = marginal_intensity(dispatch)
            latency = time.monotonic() - started
            if latency > self.timeout_s:
                raise TimeoutError(f"dispatch latency {latency:.2f}s exceeded {self.timeout_s}s")
            self.poll_count += 1
            return GridFactorReading(
                factor=factor,
                provenance="live",
                region=region,
                as_of=now,
                source="NLDC/POSOCO 15-min dispatch telemetry",
                latency_s=latency,
            )
        except Exception:
            self.fallback_count += 1
            return GridFactorReading(
                factor=fallback_ef,
                provenance="fallback",
                region=region,
                as_of=now,
                source="Regional static registry fallback",
                latency_s=time.monotonic() - started,
            )

    def _poll_dispatch(self, region: str) -> List[Dict[str, Any]]:
        """Fetch 15-min dispatch records: [{source, power_mw}]."""
        url = self.feed_url.format(region=region)
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout_s) as resp:
            payload = json.loads(resp.read().decode())
        records = payload.get("dispatch", payload if isinstance(payload, list) else [])
        dispatch = [
            {
                "source": str(r.get("source", "other_renewable")),
                "power_mw": float(r.get("power_mw", 0.0)),
            }
            for r in records
        ]
        if not dispatch:
            raise ValueError("empty dispatch telemetry")
        return dispatch


def marginal_intensity(dispatch: List[Dict[str, Any]]) -> float:
    """EF_grid(t) = sum(P_g * EF_g) / sum(P_g). Raises on empty dispatch."""
    total_power = 0.0
    weighted = 0.0
    for record in dispatch:
        power = float(record.get("power_mw", 0.0))
        if power < 0:
            raise ValueError(f"negative dispatch power rejected ({power})")
        source = str(record.get("source", "other_renewable")).lower()
        ef = SOURCE_EF.get(source, SOURCE_EF["other_renewable"])
        total_power += power
        weighted += power * ef
    if total_power <= 0.0:
        raise ValueError("Cannot resolve marginal factor: total dispatch power is zero.")
    return weighted / total_power


_default_provider: Optional[DynamicGridFactorProvider] = None


def get_default_provider() -> DynamicGridFactorProvider:
    """Process-wide provider wired to central Settings (disabled by default)."""
    global _default_provider
    if _default_provider is None:
        from carbonq.core.config import get_settings

        settings = get_settings()
        _default_provider = DynamicGridFactorProvider(
            enabled=settings.GRID_FEED_ENABLED,
            feed_url=settings.GRID_FEED_URL,
            timeout_s=settings.GRID_FEED_TIMEOUT_S,
            cache_ttl_s=settings.GRID_CACHE_TTL_S,
        )
    return _default_provider


def reset_default_provider() -> None:
    global _default_provider
    _default_provider = None
