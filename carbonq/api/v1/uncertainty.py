"""Adaptive conformal uncertainty endpoints.

The batch CQR calibrator guarantees coverage at a fixed alpha. Real fleets
drift, so the served miscoverage level is adapted online with Gibbs & Candès
Adaptive Conformal Inference (see ``AdaptiveMondrianCalibrator``). These
routes expose the live per-stratum state and accept the resolved interval
outcomes that drive the update.

POST /api/v1/uncertainty/feedback
GET  /api/v1/uncertainty/adaptive
"""

from __future__ import annotations

from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field

from carbonq.api.rate_limit import limiter
from carbonq.core import aci_state
from carbonq.core.security import require_identity, require_role

router = APIRouter(prefix="/uncertainty", tags=["Uncertainty & Calibration"])


class IntervalOutcome(BaseModel):
    """One served interval whose eventual observation is now known."""

    stratum: str = Field(
        ..., min_length=1, description="Mondrian stratum the interval was served for"
    )
    covered: bool = Field(
        ..., description="Whether the observed value fell inside the served interval"
    )


class FeedbackRequest(BaseModel):
    observations: List[IntervalOutcome] = Field(..., min_length=1, max_length=5000)
    persist: bool = Field(True, description="Persist the adapted state to the checkpoint directory")


class StratumAdaptation(BaseModel):
    stratum: str
    alpha: float
    target_coverage_pct: float
    empirical_coverage_pct: float
    observations: int


class AdaptiveStateResponse(BaseModel):
    status: str
    gamma: float
    nominal_alpha: float
    strata: List[StratumAdaptation]
    observations_ingested: int = 0
    persisted: bool = False
    state_path: Optional[str] = None


def _require_state():
    calibrator = aci_state.get_aci_state()
    if calibrator is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Adaptive calibration unavailable: the batch conformal calibrator is not loaded.",
        )
    return calibrator


def _snapshot(calibrator, *, status_text: str, ingested: int = 0) -> AdaptiveStateResponse:
    coverage = calibrator.coverage()
    strata = [
        StratumAdaptation(
            stratum=str(group),
            alpha=round(float(alpha), 6),
            target_coverage_pct=round((1.0 - float(alpha)) * 100.0, 2),
            empirical_coverage_pct=round(float(coverage.get(group, 0.0)) * 100.0, 2),
            observations=int(calibrator._total.get(group, 0)),
        )
        for group, alpha in sorted(calibrator.stratum_alphas.items(), key=lambda kv: str(kv[0]))
    ]
    return AdaptiveStateResponse(
        status=status_text,
        gamma=calibrator.gamma,
        nominal_alpha=calibrator.alpha,
        strata=strata,
        observations_ingested=ingested,
    )


@router.get("/adaptive", response_model=AdaptiveStateResponse)
def get_adaptive_state(identity: Annotated[dict, Depends(require_identity)]):
    """Current per-stratum miscoverage levels and observed coverage."""
    calibrator = _require_state()
    return _snapshot(calibrator, status_text="adaptive_state_current")


@router.post("/feedback", response_model=AdaptiveStateResponse)
@limiter.limit("120/minute")
def submit_interval_feedback(
    request: Request,
    payload: FeedbackRequest,
    identity: Annotated[dict, Depends(require_role("ADMIN", "RESEARCHER"))],
):
    """Ingest resolved interval outcomes and adapt per-stratum alpha.

    Each observation reports whether the interval that was *served* for that
    stratum contained the eventual value. That indicator is precisely the
    quantity ACI recurses on, so no re-scoring of the original feature vector
    is required.

    Restricted to ADMIN/RESEARCHER: the Adapted Conformal Inference state is a
    single global error budget, so an ordinary USER could otherwise move the
    uncertainty intervals served to every tenant.
    """
    calibrator = _require_state()
    groups = [o.stratum for o in payload.observations]
    covered = [o.covered for o in payload.observations]

    with aci_state.LOCK:
        calibrator.update_from_outcomes(groups, covered)
        snapshot = _snapshot(calibrator, status_text="adaptive_state_updated", ingested=len(groups))
        if payload.persist:
            try:
                snapshot.state_path = aci_state.persist_aci_state()
                snapshot.persisted = True
            except OSError as exc:
                raise HTTPException(
                    status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                    detail=f"Adapted state could not be persisted: {exc}",
                ) from exc
    return snapshot
