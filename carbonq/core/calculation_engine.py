"""CarbonQ canonical calculation engine — the single source of truth.

Executes exactly:
    Input -> Schema validation -> Unit normalization -> Factor lookup
    -> Baseline calculation -> Uncertainty propagation (GUM) -> ML residual
    -> Physical projection -> Final estimate -> Conformal interval
    -> SHAP attribution -> Calculation contract -> Persistence

No frontend calculation. No duplicated pipeline in routes. No demo path.
Routes are thin adapters that call :func:`run_calculation`.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy.orm import Session

from carbonq.core.config import get_settings
from carbonq.core.invariants import (
    DELTA_MAX_PHYSICAL_DIVERGENCE,
    compute_hybrid_emission,
)
from carbonq.core.metrology_engine import calculate_baseline
from carbonq.core.registry import registry

ENGINE_VERSION = "1.3.0"
MODEL_VERSION = "hybrid-lgbm-residual:v1.3.0"
CODE_VERSION = "1.3.0"

# Global cached model instances
_hybrid_engine = None
_cqr_calibrator = None
_shap_explainer = None


def _checkpoint_dir() -> str:
    p = get_settings().MODEL_PATH
    if not os.path.isabs(p):
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        p = os.path.join(root, p)
    return p


def get_models() -> Tuple[Any, Any, Any]:
    """Lazy-load trained checkpoints; deterministic fallbacks when absent."""
    global _hybrid_engine, _cqr_calibrator, _shap_explainer
    from carbonq.models.cqr_uncertainty import ConformalQuantileCalibrator
    from carbonq.models.hybrid_residual import (
        RESIDUAL_FEATURE_COLS,
        HybridResidualEngine,
    )
    from carbonq.models.shap_explainer import TreeShapResidualExplainer

    ckpt = _checkpoint_dir()
    if _hybrid_engine is None:
        path = os.path.join(ckpt, "hybrid_residual_lgb.pkl")
        if os.path.exists(path):
            _hybrid_engine = HybridResidualEngine.load(path)
            if getattr(_hybrid_engine, "model", None) is not None:
                _shap_explainer = TreeShapResidualExplainer(
                    _hybrid_engine.model, RESIDUAL_FEATURE_COLS
                )  # type: ignore[arg-type]
        else:
            _hybrid_engine = HybridResidualEngine()
    if _cqr_calibrator is None:
        path = os.path.join(ckpt, "cqr_calibrator.pkl")
        if os.path.exists(path):
            _cqr_calibrator = ConformalQuantileCalibrator.load(path)
        else:
            _cqr_calibrator = ConformalQuantileCalibrator()
    return _hybrid_engine, _cqr_calibrator, _shap_explainer


def reset_model_cache() -> None:
    global _hybrid_engine, _cqr_calibrator, _shap_explainer
    _hybrid_engine = _cqr_calibrator = _shap_explainer = None


def sha256_of(data: Any) -> str:
    raw = json.dumps(data, sort_keys=True, default=str).encode()
    return hashlib.sha256(raw).hexdigest()


def validate_inputs(activities: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Stage 1–2: schema validation + physical plausibility check."""
    clean: List[Dict[str, Any]] = []
    for i, a in enumerate(activities):
        for key in ("category", "activity_type", "raw_quantity", "raw_unit"):
            if key not in a:
                raise ValueError(f"Activity[{i}] missing required field '{key}'")
        qty = float(a["raw_quantity"])
        if not math.isfinite(qty):
            raise ValueError(f"Activity[{i}] quantity must be finite")
        if qty < 0:
            raise ValueError(f"Activity[{i}] negative quantity rejected ({qty})")
        clean.append(
            {
                "category": str(a["category"]),
                "activity_type": str(a["activity_type"]),
                "raw_quantity": qty,
                "raw_unit": str(a["raw_unit"]),
                "factor_id": a.get("factor_id"),
                "quality_grade": a.get("quality_grade", "tier1_self_reported"),
            }
        )
    if not clean:
        raise ValueError("At least one activity is required")
    return clean


def extract_features(
    base_items: List[Dict[str, Any]], context: Optional[Dict[str, Any]], calc_date: Any
) -> np.ndarray:
    temp = float((context or {}).get("ambient_temp_c", 28.0))
    cdd = max(0.0, temp - 24.0)
    temp_dev = abs(temp - 22.0)
    congestion = float((context or {}).get("congestion_index", 1.2))
    occupants = int((context or {}).get("co_occupants", 1))
    dow = calc_date.weekday()
    km_car = 0.0
    km_metro = 0.0
    km_2w = 0.0
    kwh_elec = 0.0
    food_co2e = 0.0
    waste_kg = 0.0
    goods_items = 0.0
    for item in base_items:
        cat = item["category"]
        act_t = item["activity_type"]
        norm_q = item["normalized_quantity"]
        if "car" in act_t:
            km_car += norm_q
        elif "metro" in act_t:
            km_metro += norm_q
        elif "2w" in act_t or "two_wheeler" in act_t:
            km_2w += norm_q
        elif cat == "electricity":
            kwh_elec += norm_q
        elif cat == "food":
            food_co2e += item["co2e_kg"]
        elif cat == "waste":
            waste_kg += norm_q
        elif cat == "consumption":
            goods_items += norm_q
    e_base = sum(i["co2e_kg"] for i in base_items)
    return np.array(
        [
            [
                km_car,
                km_metro,
                km_2w,
                kwh_elec,
                food_co2e,
                waste_kg,
                goods_items,
                temp,
                cdd,
                temp_dev,
                congestion,
                occupants,
                math.sin(2 * math.pi * dow / 7.0),
                math.cos(2 * math.pi * dow / 7.0),
                e_base,
            ]
        ]
    )


def run_calculation(
    *,
    user_id: str,
    calculation_date: str,
    activities: List[Dict[str, Any]],
    context: Optional[Dict[str, Any]] = None,
    region: str = "IN-NAT",
    random_seed: int = 42,
    db: Optional[Session] = None,
    computation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute the full 13-stage pipeline and return contract parts."""
    import time

    from carbonq.schemas.contracts import (
        CategorySummary,
        ComputationMetrics,
        ConformalUncertainty,
        FactorProvenance,
        ImmutableCarbonComputationContract,
    )

    t_start = time.perf_counter()

    clean = validate_inputs(activities)
    try:
        calc_dt = datetime.strptime(calculation_date, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("Invalid calculation_date format (YYYY-MM-DD)") from exc

    base_res = calculate_baseline(clean)
    e_base = float(base_res["baseline_co2e"])
    se_base = float(base_res["baseline_std_error"])

    input_hash = sha256_of({"activities": clean, "date": calculation_date, "region": region})
    factor_hash = registry.registry_hash

    feats = extract_features(base_res["items"], context, calc_dt)
    from carbonq.models.ood_detector import default_ood_detector

    ood_score, ood_status, conf_rating, ood_warning = default_ood_detector.score_features(feats)
    from carbonq.core.metrics import metrics_collector

    metrics_collector.record_ood_event(ood_status)

    hybrid_engine, cqr_engine, shap_engine = get_models()
    has_hybrid = hybrid_engine is not None and getattr(hybrid_engine, "model", None) is not None
    has_cqr = cqr_engine is not None and getattr(cqr_engine, "lower_model", None) is not None
    calc_tier = "hybrid_ml_residual" if has_hybrid else "deterministic_baseline_fallback"
    fallback_applied = not has_hybrid

    if has_hybrid and has_cqr:
        model_status = "model_ready"
    elif not has_hybrid and not has_cqr:
        model_status = "baseline_only"
    else:
        model_status = "model_degraded"

    ckpt_dir = _checkpoint_dir()
    lgb_path = os.path.join(ckpt_dir, "hybrid_residual_lgb.pkl")
    if os.path.exists(lgb_path):
        with open(lgb_path, "rb") as f:
            ckpt_hash = hashlib.sha256(f.read()).hexdigest()
    else:
        ckpt_hash = None

    if e_base == 0.0:
        final_hybrid = 0.0
        ml_residual_applied = 0.0
        lower_b = 0.0
        upper_b = 0.0
        shap_drivers: List[Any] = []
        cqr_calibrated = bool(has_cqr)
        uncertainty_method = "mondrian_cqr" if has_cqr else "analytical_gum"
    else:
        if has_hybrid:
            raw_residual = float(hybrid_engine.predict_residual(feats)[0])
        else:
            raw_residual = 0.0
        final_hybrid, ml_residual_applied = compute_hybrid_emission(
            e_base, raw_residual, delta=DELTA_MAX_PHYSICAL_DIVERGENCE
        )
        if has_cqr:
            group_arg = [context["stratum"]] if context and context.get("stratum") else None
            low_arr, up_arr, _ = cqr_engine.predict_interval(
                feats, np.array([e_base]), groups=group_arg
            )
            lower_b, upper_b = float(low_arr[0]), float(up_arr[0])
            cqr_calibrated = getattr(cqr_engine, "calibrated", True)
            uncertainty_method = "mondrian_cqr" if group_arg else "pooled_cqr"
        else:
            lower_b = max(0.0, round(final_hybrid - 1.645 * se_base, 4))
            upper_b = round(final_hybrid + 1.645 * se_base, 4)
            cqr_calibrated = False
            uncertainty_method = "analytical_gum"
        if shap_engine is not None and has_hybrid:
            _, shap_drivers = shap_engine.explain_instance(feats, top_k=3)
        else:
            shap_drivers = []

    cat_summary = {
        name: CategorySummary(co2e=info["co2e"], percentage=info["percentage"])
        for name, info in base_res["category_breakdown"].items()
    }
    prov_list = [
        FactorProvenance(
            category=p["category"],
            factor_id=p["factor_id"],
            authority=p["authority"],
            version=p["version"],
            scope=p.get("scope", "Scope 3"),
            co2e_factor=p.get("co2e_factor"),
            citation=p.get("citation"),
        )
        for p in base_res["provenance"]
    ]
    contract_kwargs: Dict[str, Any] = {
        "user_id": user_id,
        "calculation_date": calculation_date,
        "region": region,
        "model_status": model_status,
        "checkpoint_hash": ckpt_hash,
        "metrics": ComputationMetrics(
            baseline_co2e=e_base,
            baseline_std_error=se_base,
            ml_residual_applied=ml_residual_applied,
            final_hybrid_co2e=final_hybrid,
            calculation_tier=calc_tier,
            fallback_applied=fallback_applied,
            model_status=model_status,
        ),
        "category_breakdown": cat_summary,
        "conformal_uncertainty": ConformalUncertainty(
            lower_bound=max(0.0, round(lower_b * (0.85 if ood_status == "FAR_OOD" else 1.0), 4)),
            upper_bound=round(
                upper_b
                * (
                    1.35 if ood_status == "FAR_OOD" else (1.15 if ood_status == "NEAR_OOD" else 1.0)
                ),
                4,
            ),
            confidence_level=0.70
            if ood_status == "FAR_OOD"
            else (0.80 if ood_status == "NEAR_OOD" else 0.90),
            interval_width=round(
                (
                    upper_b
                    * (
                        1.35
                        if ood_status == "FAR_OOD"
                        else (1.15 if ood_status == "NEAR_OOD" else 1.0)
                    )
                )
                - max(0.0, lower_b * (0.85 if ood_status == "FAR_OOD" else 1.0)),
                4,
            ),
            calibrated=cqr_calibrated,
            uncertainty_method=uncertainty_method,
        ),
        "shap_drivers": shap_drivers,
        "provenance": prov_list,
        "engine_version": ENGINE_VERSION,
        "model_version": MODEL_VERSION,
        "factor_hash": factor_hash,
        "input_hash": input_hash,
        "ood_status": ood_status,
        "ood_score": round(float(ood_score), 2),
        "raw_activities": clean,
        "context": context,
    }
    if computation_id is not None:
        contract_kwargs["computation_id"] = computation_id
    contract = ImmutableCarbonComputationContract(**contract_kwargs)
    output_hash = sha256_of(contract.model_dump())

    saved_id = None
    if db is not None:
        from carbonq.db.repository import CarbonRepository

        repo = CarbonRepository(db)
        saved = repo.save_computation_contract(
            contract,
            model_version=MODEL_VERSION,
            factor_registry_hash=factor_hash,
            input_hash=input_hash,
            output_hash=output_hash,
            random_seed=random_seed,
            code_version=CODE_VERSION,
        )
        saved_id = str(saved.id)
        if saved_id != contract.computation_id:
            data = contract.model_dump()
            data["computation_id"] = saved_id
            contract = ImmutableCarbonComputationContract(**data)
        data = contract.model_dump()
        data["computation_hash"] = sha256_of(data)
        contract = ImmutableCarbonComputationContract(**data)

    latency_ms = (time.perf_counter() - t_start) * 1000.0
    metrics_collector.record_calculation_latency(latency_ms)

    return {
        "contract": contract,
        "calculation_id": saved_id or contract.computation_id,
        "input_hash": input_hash,
        "output_hash": output_hash,
        "factor_registry_hash": factor_hash,
        "model_version": MODEL_VERSION,
        "engine_version": ENGINE_VERSION,
    }
