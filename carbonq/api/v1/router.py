"""CarbonQ API v1 Master Router"""

from fastapi import APIRouter

from carbonq.api.v1.activities import router as activities_router
from carbonq.api.v1.assistant import router as assistant_router
from carbonq.api.v1.audit import router as audit_router
from carbonq.api.v1.auth import router as auth_router
from carbonq.api.v1.calculations import router as calculations_router
from carbonq.api.v1.emissions import router as emissions_router
from carbonq.api.v1.factors import router as factors_router
from carbonq.api.v1.forecast import router as forecast_router
from carbonq.api.v1.operations import router as operations_router
from carbonq.api.v1.research import router as research_router
from carbonq.api.v1.scenarios import router as scenarios_router
from carbonq.api.v1.uncertainty import router as uncertainty_router

api_v1_router = APIRouter(prefix="/api/v1")

api_v1_router.include_router(activities_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(emissions_router)
api_v1_router.include_router(scenarios_router)
api_v1_router.include_router(assistant_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(factors_router)
api_v1_router.include_router(calculations_router)
api_v1_router.include_router(operations_router)
api_v1_router.include_router(forecast_router)
api_v1_router.include_router(research_router)
api_v1_router.include_router(uncertainty_router)
