"""
CarbonQ Versioned Prior Models for Cold-Start Temporal Forecasting
Provides metrologically grounded empirical baseline emission priors for cold-start users
with fewer than 3 observed days of carbon accounting history.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass(frozen=True)
class PriorProfile:
    version: str
    region: str
    authority: str
    citation: str
    mean_daily_kgco2e: float
    std_daily_kgco2e: float
    dow_seasonality_multipliers: Dict[int, float]  # 1=Monday, ..., 7=Sunday

    def get_7day_prior(self, start_dow: int = 1) -> List[float]:
        """
        Generates calibrated 7-day prior emission sequence respecting day-of-week seasonality.
        """
        prior = []
        for i in range(7):
            dow = ((start_dow - 1 + i) % 7) + 1
            mult = self.dow_seasonality_multipliers.get(dow, 1.0)
            prior.append(round(self.mean_daily_kgco2e * mult, 2))
        return prior


PRIOR_REGISTRY: Dict[str, PriorProfile] = {
    "v2026.1_in_urban_tier1": PriorProfile(
        version="v2026.1_in_urban_tier1",
        region="IN-NAT",
        authority="Central Electricity Authority (CEA) & MoEFCC",
        citation="National CO2 Baseline Database (CEA 2024) & NSSO Urban Mobility Report 2024",
        mean_daily_kgco2e=6.85,
        std_daily_kgco2e=1.24,
        dow_seasonality_multipliers={
            1: 1.00,  # Monday: normal commute baseline
            2: 1.04,  # Tuesday: peak intra-city travel
            3: 0.94,  # Wednesday: mid-week baseline
            4: 1.14,  # Thursday: elevated service demand
            5: 1.18,  # Friday: weekend travel surge
            6: 0.87,  # Saturday: lower industrial/office load
            7: 0.98,  # Sunday: discretionary leisure activities
        },
    ),
    "v2026.1_uk_urban_benchmark": PriorProfile(
        version="v2026.1_uk_urban_benchmark",
        region="GBR",
        authority="UK Department for Energy Security and Net Zero (DESNZ)",
        citation="DESNZ Greenhouse Gas Reporting Conversion Factors 2023 & Domestic Energy Survey",
        mean_daily_kgco2e=7.50,
        std_daily_kgco2e=1.65,
        dow_seasonality_multipliers={
            1: 1.02,
            2: 1.01,
            3: 0.98,
            4: 1.05,
            5: 1.12,
            6: 0.92,
            7: 0.90,
        },
    ),
}


def get_default_prior_profile(region: str = "IN-NAT") -> PriorProfile:
    """Retrieves appropriate prior profile for geographic region, falling back to national urban baseline."""
    if region in PRIOR_REGISTRY:
        return PRIOR_REGISTRY[region]
    if region.startswith("GB") or region == "UK":
        return PRIOR_REGISTRY["v2026.1_uk_urban_benchmark"]
    return PRIOR_REGISTRY["v2026.1_in_urban_tier1"]
