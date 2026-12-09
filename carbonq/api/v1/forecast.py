"""
FastAPI Routes: 7-Day Carbon Forecasting & Backtesting Evaluation
GET /api/v1/forecast/7-day
GET /api/v1/forecast/evaluation
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import date, datetime, timedelta, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from carbonq.core.security import require_identity, resolve_user_id
from carbonq.db.models import Activity, Calculation
from carbonq.db.session import get_db
from carbonq.models.forecast_engine import (
    CONFIDENCE_LEVEL,
    FORECAST_MODEL_VERSION,
    CarbonForecastEngine,
)
from carbonq.schemas.contracts import (
    ForecastHistoricalPoint,
    ForecastPoint,
    SevenDayForecastResponse,
)

router = APIRouter(prefix="/forecast", tags=["Forecasting"])

_REPO_ROOT = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
)
_ENGINE_CACHE: Optional[CarbonForecastEngine] = None
CHECKPOINT_PATH = os.path.join(_REPO_ROOT, "data", "checkpoints", "forecast_engine.pkl")
EVALUATION_PATH = os.path.join(_REPO_ROOT, "results", "forecast_evaluation.json")
REGISTRY_PATH = os.path.join(_REPO_ROOT, "models", "registry", "carbonq-forecast-cqr_v1.0.0.json")


def _sha256_file(path: str) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            digest.update(chunk)
    return "sha256:" + digest.hexdigest()


def _verify_forecast_artifact() -> None:
    """Refuse to unpickle a checkpoint that diverges from its registry entry.

    The forecast model is loaded with joblib (arbitrary code execution), so the
    shipped bytes must be the registered bytes. A mismatch fails closed rather
    than serving an unexplained model.
    """
    if not os.path.exists(REGISTRY_PATH):
        raise RuntimeError(f"Forecast registry entry missing: {REGISTRY_PATH}")
    with open(REGISTRY_PATH, "r") as fh:
        entry = json.load(fh)
    expected = (entry.get("artifacts") or {}).get(os.path.basename(CHECKPOINT_PATH)) or entry.get(
        "artifact_hash"
    )
    if not expected:
        raise RuntimeError("Forecast registry entry carries no artifact hash.")
    actual = _sha256_file(CHECKPOINT_PATH)
    if actual != expected:
        raise RuntimeError(
            "Forecast artifact hash mismatch: "
            f"registry={expected} actual={actual}. "
            "Re-register the artifact via scripts/register_model.py."
        )


def _get_forecast_engine() -> CarbonForecastEngine:
    global _ENGINE_CACHE
    if _ENGINE_CACHE is None:
        if os.path.exists(CHECKPOINT_PATH):
            try:
                _verify_forecast_artifact()
            except RuntimeError as exc:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
                ) from exc
            _ENGINE_CACHE = CarbonForecastEngine.load(CHECKPOINT_PATH)
        else:
            _ENGINE_CACHE = CarbonForecastEngine()
    return _ENGINE_CACHE


@router.get("/7-day", response_model=SevenDayForecastResponse)
def get_seven_day_forecast(
    user_id: Optional[str] = Query(None),
    horizon_days: int = Query(7, ge=1, le=14),
    reference_date: Optional[date] = Query(None),
    db: Session = Depends(get_db),
    identity: dict = Depends(require_identity),
):
    """
    Returns 7-day forward emissions projection with calibrated 90% conformal intervals
    and past 7-day observed emissions history. Distinguishes observed from imputed/prior data.
    """
    claimed = user_id or (identity.get("sub") if identity else None)
    resolved_id = resolve_user_id(claimed, identity)
    engine = _get_forecast_engine()

    if not engine.horizon_models:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Forecast engine model artifact is not loaded or calibrated.",
        )

    # The served engine supports a fixed horizon set; never echo a horizon the
    # model cannot produce (previously horizon_days=14 returned 7 points while
    # reporting 14).
    max_supported_horizon = max(engine.horizons)
    effective_horizon = min(horizon_days, max_supported_horizon)

    today = reference_date or datetime.now(timezone.utc).date()
    history_cutoff = today - timedelta(days=30)

    # Query historical daily emissions for user (bounded to recent 30-day window)
    # 1. Check calculations table
    calc_rows = (
        db.query(Calculation.calculation_date, Calculation.final_hybrid_co2e)
        .filter(
            Calculation.user_id == resolved_id,
            Calculation.calculation_date >= history_cutoff,
            Calculation.calculation_date <= today,
        )
        .order_by(Calculation.calculation_date.asc())
        .all()
    )

    # 2. Check activities table
    act_rows = (
        db.query(Activity.activity_date, func.sum(Activity.co2e_kg))
        .filter(
            Activity.user_id == resolved_id,
            Activity.is_deleted.is_(False),
            Activity.activity_date >= history_cutoff,
            Activity.activity_date <= today,
        )
        .group_by(Activity.activity_date)
        .order_by(Activity.activity_date.asc())
        .all()
    )

    daily_map: Dict[str, float] = {}
    for r_dt, val in calc_rows:
        dt_str = r_dt.isoformat() if hasattr(r_dt, "isoformat") else str(r_dt)
        daily_map[dt_str] = float(val)
    for r_dt, val in act_rows:
        dt_str = r_dt.isoformat() if hasattr(r_dt, "isoformat") else str(r_dt)
        if dt_str not in daily_map:
            daily_map[dt_str] = float(val or 0.0)

    # Determine past 7 days sequence
    past_dates = [today - timedelta(days=i) for i in range(6, -1, -1)]
    historical_series: List[ForecastHistoricalPoint] = []
    emissions_values: List[float] = []

    has_real_history = len(daily_map) >= 3
    data_source = "user_database" if has_real_history else "calibrated_reference_prior"
    cold_start_warning = not has_real_history

    observed_days_count = sum(1 for d in past_dates if d.isoformat() in daily_map)
    history_coverage_pct = round((observed_days_count / len(past_dates)) * 100.0, 1)

    # Reference prior pattern for urban profile if cold start
    from carbonq.models.forecast_priors import get_default_prior_profile

    prior_profile = get_default_prior_profile()
    reference_prior = prior_profile.get_7day_prior(start_dow=past_dates[0].isoweekday())

    for idx, d in enumerate(past_dates):
        d_str = d.isoformat()
        if d_str in daily_map:
            val = round(daily_map[d_str], 4)
            quality = "observed"
            is_imp = False
            obs_val: Optional[float] = val
        elif has_real_history:
            # Impute with average of observed days
            val = round(float(sum(daily_map.values()) / max(len(daily_map), 1)), 4)
            quality = "imputed_mean"
            is_imp = True
            obs_val = None  # Strictly None for imputed data
        else:
            val = reference_prior[idx % len(reference_prior)]
            quality = "reference_prior"
            is_imp = True
            obs_val = None  # Strictly None for cold-start prior data

        emissions_values.append(val)
        historical_series.append(
            ForecastHistoricalPoint(
                date=d_str,
                co2e=val,
                data_quality=quality,
                is_imputed=is_imp,
                observed_co2e=obs_val,
            )
        )

    # Predict forward days
    preds = engine.predict_from_history(
        recent_daily_emissions=emissions_values,
        base_emissions=emissions_values[-1],
        start_dow=today.isoweekday(),
    )

    forecast_series: List[ForecastPoint] = []
    for p in preds:
        h = int(p["horizon"])
        if h > effective_horizon:
            continue
        fut_dt = (today + timedelta(days=h)).isoformat()
        forecast_series.append(
            ForecastPoint(
                date=fut_dt,
                horizon=h,
                predicted_co2e=p["predicted_co2e"],
                lower_bound=p["lower_bound"],
                upper_bound=p["upper_bound"],
                interval_width=p["interval_width"],
            )
        )

    # Cumulative projected emissions over horizon
    total_projected_co2e = round(sum(f.predicted_co2e for f in forecast_series), 3)

    return SevenDayForecastResponse(
        status="success",
        user_id=resolved_id,
        origin_date=today.isoformat(),
        horizon_days=effective_horizon,
        model_version=FORECAST_MODEL_VERSION,
        confidence_level=CONFIDENCE_LEVEL,
        nominal_coverage_pct=90.0,
        data_source=data_source,
        cumulative_projected_co2e=total_projected_co2e,
        cold_start_warning=cold_start_warning,
        prior_version=prior_profile.version if cold_start_warning else None,
        prior_citation=prior_profile.citation if cold_start_warning else None,
        history_coverage_pct=history_coverage_pct,
        historical=historical_series,
        forecast=forecast_series,
        freshness_timestamp=datetime.now(timezone.utc).isoformat(),
    )


@router.get("/evaluation")
def get_forecast_evaluation():
    """
    Returns verified backtesting metrics derived from leakage-safe rolling-origin temporal evaluation.
    Never returns mock values: returns status UNVALIDATED if evaluation artifacts are absent.
    """
    if not os.path.exists(EVALUATION_PATH):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evaluation record missing. Run carbonq/benchmarks/exp_g_forecast.py to generate genuine metrics.",
        )

    try:
        with open(EVALUATION_PATH, "r") as f:
            data = json.load(f)
        return data
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read evaluation record: {str(e)}",
        )
