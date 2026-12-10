"""
FastAPI Route: Certified Factor Registry Inspection
GET /api/v1/factors
"""

from fastapi import APIRouter, status

from carbonq.core.dynamic_grid import get_default_provider
from carbonq.core.registry import registry

router = APIRouter(prefix="/factors", tags=["Factor Registry"])


@router.get("", status_code=status.HTTP_200_OK)
def list_emission_factors(region: str = "IN-NAT"):
    """
    Returns full immutable metrological factor catalog with source citations,
    uncertainty bounds, and registry version metadata.
    """
    factors = registry.list_all()
    provider = get_default_provider()
    grid = provider.get_factor(region)
    global_regions = {
        r: round(provider.get_factor(r).factor, 4)
        for r in ("IN-NAT", "CN", "US", "GB", "EU", "JP", "AU", "BR", "GLOBAL")
    }
    return {
        "registry_hash": registry.registry_hash,
        "total_factors": len(factors),
        "standards": [
            "CEA India v22.0",
            "ARAI BS-VI 2024",
            "IFCT 2017",
            "MoEFCC / IPCC Tier-2",
            "CMU EIO-LCA",
            "US EPA 2024",
            "UK DESNZ 2023",
            "Ember / OWID Global",
        ],
        "factors": factors,
        "live_marginal_grid_factor": {
            "factor_kg_per_kwh": round(grid.factor, 4),
            "provenance": grid.provenance,
            "region": grid.region,
            "as_of": grid.as_of,
            "source": grid.source,
        },
        "global_regional_grid_factors_kg_per_kwh": global_regions,
    }
