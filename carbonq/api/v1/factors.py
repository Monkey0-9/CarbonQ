"""
FastAPI Route: Certified Factor Registry Inspection
GET /api/v1/factors
"""

from fastapi import APIRouter, status
from typing import List, Dict, Any
from carbonq.core.registry import registry

router = APIRouter(prefix="/factors", tags=["Factor Registry"])


@router.get("", status_code=status.HTTP_200_OK)
def list_emission_factors():
    """
    Returns full immutable metrological factor catalog with source citations,
    uncertainty bounds, and registry version metadata.
    """
    factors = registry.list_all()
    return {
        "registry_hash": registry.registry_hash,
        "total_factors": len(factors),
        "standards": ["CEA India v22.0", "ARAI BS-VI 2024", "IFCT 2017", "MoEFCC / IPCC Tier-2", "CMU EIO-LCA"],
        "factors": factors
    }
