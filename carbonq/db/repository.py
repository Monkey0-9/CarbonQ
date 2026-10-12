"""
CarbonQ Persistence Repository & Cryptographic Audit Hash Ledger
Implements CRUD, contract serialization, and tamper-evident audit logging.
"""

import hashlib
import json
from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from uuid import uuid4

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from carbonq.db.models import (
    Activity,
    ActivityAuditLog,
    AuditLog,
    Calculation,
    CalculationInput,
    ConformalInterval,
    ShapAttribution,
    User,
)
from carbonq.schemas.contracts import (
    CategorySummary,
    ComputationMetrics,
    ConformalUncertainty,
    ImmutableCarbonComputationContract,
    ShapDriver,
)


class CarbonRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_or_create_user(
        self,
        user_id: Optional[str] = None,
        email: Optional[str] = None,
        home_region: str = "IN-KA",
    ) -> User:
        """Finds or creates a user."""
        if user_id:
            user = self.db.query(User).filter_by(id=user_id).first()
            if user:
                return user

        if email:
            user = self.db.query(User).filter_by(email=email).first()
            if user:
                return user

        email_addr = email or (
            f"{user_id}@enterprise.esg" if user_id else f"user_{uuid4().hex}@enterprise.esg"
        )
        user = User(
            id=user_id or str(uuid4()),
            email=email_addr,
            home_region=home_region,
            is_active=True,
        )
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def record_activities(
        self, user_id: str, activity_date: date, activities: List[Dict[str, Any]]
    ) -> List[Activity]:
        """Saves batch activities with normalized quantities, individual emissions, and audit log."""
        saved_records = []
        for act in activities:
            idem_key = act.get("idempotency_key")
            if idem_key:
                existing = (
                    self.db.query(Activity)
                    .filter_by(user_id=user_id, idempotency_key=idem_key, is_deleted=False)
                    .first()
                )
                if existing:
                    saved_records.append(existing)
                    continue

            activity_id = str(uuid4())
            rec = Activity(
                id=activity_id,
                user_id=user_id,
                activity_date=activity_date,
                category=act["category"],
                activity_type=act["activity_type"],
                raw_quantity=float(act["raw_quantity"]),
                raw_unit=act["raw_unit"],
                normalized_quantity=float(act["normalized_quantity"]),
                normalized_unit=act["normalized_unit"],
                factor_id=act["factor_id"],
                quality_grade=act.get("quality_grade", "tier1_self_reported"),
                location=act.get("location", "Bengaluru, IN"),
                source=act.get("source", "sensor_telemetry"),
                co2e_kg=float(act.get("co2e_kg", 0.0)),
                uncertainty_kg=float(act.get("uncertainty_kg", 0.0)),
                uncertainty_pct=float(act.get("uncertainty_pct", 0.0)),
                factor_version=act.get("factor_version"),
                factor_source=act.get("factor_source"),
                calculation_engine_version=act.get("calculation_engine_version", "1.3.0"),
                idempotency_key=idem_key,
                is_deleted=False,
            )

            audit = ActivityAuditLog(
                activity_id=activity_id,
                user_id=user_id,
                action="CREATED",
                old_values=None,
                new_values={
                    "raw_quantity": rec.raw_quantity,
                    "raw_unit": rec.raw_unit,
                    "category": rec.category,
                    "activity_type": rec.activity_type,
                    "co2e_kg": rec.co2e_kg,
                    "factor_id": rec.factor_id,
                },
                factor_id=rec.factor_id,
                engine_version=rec.calculation_engine_version,
            )

            if idem_key:
                try:
                    with self.db.begin_nested():
                        self.db.add(rec)
                        self.db.flush()
                        self.db.add(audit)
                        self.db.flush()
                    saved_records.append(rec)
                except IntegrityError:
                    # Concurrent duplicate insert for the same (user_id, idempotency_key)
                    existing = (
                        self.db.query(Activity)
                        .filter_by(user_id=user_id, idempotency_key=idem_key, is_deleted=False)
                        .first()
                    )
                    if existing:
                        saved_records.append(existing)
                    else:
                        raise
            else:
                self.db.add(rec)
                self.db.flush()
                self.db.add(audit)
                saved_records.append(rec)

        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            # If concurrent duplicate occurred at commit boundary, retrieve existing records
            saved_records = []
            for act in activities:
                idem_key = act.get("idempotency_key")
                if idem_key:
                    existing = (
                        self.db.query(Activity)
                        .filter_by(user_id=user_id, idempotency_key=idem_key, is_deleted=False)
                        .first()
                    )
                    if existing:
                        saved_records.append(existing)
            if not saved_records:
                raise
        return saved_records

    def get_activity(self, activity_id: str, user_id: str) -> Optional[Activity]:
        """Fetches a specific activity record belonging to the user."""
        return self.db.query(Activity).filter_by(id=activity_id, user_id=user_id).first()

    def list_activities(
        self,
        user_id: str,
        *,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        category: Optional[str] = None,
        include_deleted: bool = False,
        limit: int = 100,
        offset: int = 0,
    ) -> Tuple[List[Activity], int]:
        """Lists and filters activities for a user with total count."""
        q = self.db.query(Activity).filter(Activity.user_id == user_id)
        if not include_deleted:
            q = q.filter(Activity.is_deleted.is_(False))
        if start_date:
            q = q.filter(Activity.activity_date >= start_date)
        if end_date:
            q = q.filter(Activity.activity_date <= end_date)
        if category:
            q = q.filter(Activity.category == category)
        total = q.count()
        records = (
            q.order_by(Activity.activity_date.desc(), Activity.created_at.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return records, total

    def update_activity(
        self,
        activity_id: str,
        user_id: str,
        updates: Dict[str, Any],
    ) -> Optional[Activity]:
        """Updates activity fields, records audit delta, and updates timestamp."""
        act = self.get_activity(activity_id, user_id)
        if not act or act.is_deleted:
            return None

        old_vals = {
            "raw_quantity": act.raw_quantity,
            "raw_unit": act.raw_unit,
            "category": act.category,
            "activity_type": act.activity_type,
            "co2e_kg": act.co2e_kg,
            "uncertainty_kg": act.uncertainty_kg,
            "factor_id": act.factor_id,
            "location": act.location,
            "source": act.source,
        }

        for k, v in updates.items():
            if hasattr(act, k) and v is not None:
                setattr(act, k, v)
        act.updated_at = datetime.now(timezone.utc)

        audit = ActivityAuditLog(
            activity_id=act.id,
            user_id=user_id,
            action="UPDATED",
            old_values=old_vals,
            new_values={
                "raw_quantity": act.raw_quantity,
                "raw_unit": act.raw_unit,
                "category": act.category,
                "activity_type": act.activity_type,
                "co2e_kg": act.co2e_kg,
                "uncertainty_kg": act.uncertainty_kg,
                "factor_id": act.factor_id,
                "location": act.location,
                "source": act.source,
            },
            factor_id=act.factor_id,
            engine_version=act.calculation_engine_version,
        )
        self.db.add(audit)
        self.db.commit()
        self.db.refresh(act)
        return act

    def delete_activity(self, activity_id: str, user_id: str) -> bool:
        """Soft-deletes (archives) an activity record and writes an audit event."""
        act = self.get_activity(activity_id, user_id)
        if not act or act.is_deleted:
            return False
        act.is_deleted = True
        act.deleted_at = datetime.now(timezone.utc)
        act.updated_at = datetime.now(timezone.utc)

        audit = ActivityAuditLog(
            activity_id=act.id,
            user_id=user_id,
            action="DELETED",
            old_values={"is_deleted": False},
            new_values={"is_deleted": True, "deleted_at": act.deleted_at.isoformat()},
            factor_id=act.factor_id,
            engine_version=act.calculation_engine_version,
        )
        self.db.add(audit)
        self.db.commit()
        return True

    def get_activity_audit_logs(self, activity_id: str, user_id: str) -> List[ActivityAuditLog]:
        """Returns chronological audit trail for a given activity."""
        return (
            self.db.query(ActivityAuditLog)
            .filter_by(activity_id=activity_id, user_id=user_id)
            .order_by(ActivityAuditLog.created_at.desc())
            .all()
        )

    def save_computation_contract(
        self,
        contract: ImmutableCarbonComputationContract,
        *,
        model_version: str = "hybrid-lgbm-residual:v1.3.0",
        factor_registry_hash: Optional[str] = None,
        input_hash: Optional[str] = None,
        output_hash: Optional[str] = None,
        random_seed: float = 42.0,
        code_version: str = "1.3.0",
    ) -> Calculation:
        """Persists the full calculation contract with conformal intervals, SHAP drivers, and audit hash."""
        calc_dt = datetime.strptime(contract.calculation_date, "%Y-%m-%d").date()

        # Check if already exists for this date and user
        calc = (
            self.db.query(Calculation)
            .filter_by(user_id=contract.user_id, calculation_date=calc_dt)
            .first()
        )

        actual_id = contract.computation_id
        if calc:
            # Update existing with matching computation_id
            actual_id = calc.id
            calc.baseline_co2e = contract.metrics.baseline_co2e
            calc.baseline_std_error = contract.metrics.baseline_std_error or 0.0
            calc.ml_residual_raw = contract.metrics.ml_residual_applied
            calc.ml_residual_bounded = contract.metrics.ml_residual_applied
            calc.final_hybrid_co2e = contract.metrics.final_hybrid_co2e
            calc.model_version = model_version
            calc.factor_registry_hash = factor_registry_hash
            calc.input_hash = input_hash
            calc.output_hash = output_hash
            calc.random_seed = random_seed
            calc.code_version = code_version
            calc.ood_status = contract.ood_status
            calc.ood_score = contract.ood_score

            # Remove old conformal and shap records
            self.db.query(ConformalInterval).filter_by(calculation_id=calc.id).delete()
            self.db.query(ShapAttribution).filter_by(calculation_id=calc.id).delete()
        else:
            calc = Calculation(
                id=actual_id,
                user_id=contract.user_id,
                calculation_date=calc_dt,
                baseline_co2e=contract.metrics.baseline_co2e,
                baseline_std_error=contract.metrics.baseline_std_error or 0.0,
                ml_residual_raw=contract.metrics.ml_residual_applied,
                ml_residual_bounded=contract.metrics.ml_residual_applied,
                final_hybrid_co2e=contract.metrics.final_hybrid_co2e,
                model_version=model_version,
                factor_registry_hash=factor_registry_hash,
                input_hash=input_hash,
                output_hash=output_hash,
                random_seed=random_seed,
                code_version=code_version,
                ood_status=contract.ood_status,
                ood_score=contract.ood_score,
            )
            self.db.add(calc)
            self.db.flush()

        # Add conformal interval
        ci = ConformalInterval(
            calculation_id=calc.id,
            significance_alpha=0.100,
            coverage_confidence=contract.conformal_uncertainty.confidence_level * 100.0,
            lower_bound=contract.conformal_uncertainty.lower_bound,
            upper_bound=contract.conformal_uncertainty.upper_bound,
            interval_width=contract.conformal_uncertainty.upper_bound
            - contract.conformal_uncertainty.lower_bound,
            conformal_score_q=0.0,
        )
        self.db.add(ci)

        # Add SHAP drivers
        for driver in contract.shap_drivers:
            shap_rec = ShapAttribution(
                calculation_id=calc.id,
                feature_name=driver.feature,
                feature_value=0.0,
                attribution_kg=driver.attribution_kg,
                direction=driver.direction,
            )
            self.db.add(shap_rec)

        # Persist normalized calculation inputs for bit-exact replay audit
        if contract.raw_activities:
            self.db.query(CalculationInput).filter_by(calculation_id=calc.id).delete()
            for act in contract.raw_activities:
                c_in = CalculationInput(
                    calculation_id=calc.id,
                    category=str(act.get("category", "transport")),
                    activity_type=str(act.get("activity_type", "")),
                    raw_quantity=float(act.get("raw_quantity", 0.0)),
                    raw_unit=str(act.get("raw_unit", "")),
                    normalized_quantity=float(
                        act.get("normalized_quantity", act.get("raw_quantity", 0.0))
                    ),
                    normalized_unit=str(act.get("normalized_unit", act.get("raw_unit", ""))),
                    factor_id=str(act.get("factor_id", "")),
                )
                self.db.add(c_in)

        # Compute cryptographic audit hash with normalized computation_id
        payload_dict = contract.model_dump()
        payload_dict["computation_id"] = actual_id
        payload_bytes = json.dumps(payload_dict, sort_keys=True).encode("utf-8")
        comp_hash = hashlib.sha256(payload_bytes).hexdigest()

        audit = AuditLog(
            calculation_id=calc.id,
            computation_hash=comp_hash,
            payload_snapshot=payload_dict,
        )
        self.db.add(audit)
        self.db.commit()
        self.db.refresh(calc)
        return calc

    def get_calculation_inputs(self, calculation_id: str) -> List[Dict[str, Any]]:
        """Retrieves raw activities logged for a calculation_id."""
        records = self.db.query(CalculationInput).filter_by(calculation_id=calculation_id).all()
        return [
            {
                "category": r.category,
                "activity_type": r.activity_type,
                "raw_quantity": r.raw_quantity,
                "raw_unit": r.raw_unit,
                "normalized_quantity": r.normalized_quantity,
                "normalized_unit": r.normalized_unit,
            }
            for r in records
        ]

    def get_computation_contract(
        self, calculation_id: str
    ) -> Optional[ImmutableCarbonComputationContract]:
        """Loads calculation contract from DB by calculation_id or audit snapshot."""
        calc = self.db.query(Calculation).filter_by(id=calculation_id).first()

        # Also check if calculation_id matches an audit_log computation_id in snapshot
        if not calc:
            all_audits = (
                self.db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(50).all()
            )
            for a in all_audits:
                if (
                    a.payload_snapshot
                    and a.payload_snapshot.get("computation_id") == calculation_id
                ):
                    calc = self.db.query(Calculation).filter_by(id=a.calculation_id).first()
                    break

        if not calc:
            return None

        audit = (
            self.db.query(AuditLog)
            .filter_by(calculation_id=calculation_id)
            .order_by(AuditLog.created_at.desc())
            .first()
        )
        if audit and audit.payload_snapshot:
            data = dict(audit.payload_snapshot)
            data["computation_hash"] = audit.computation_hash
            return ImmutableCarbonComputationContract(**data)

        # Synthesize from child records
        ci = self.db.query(ConformalInterval).filter_by(calculation_id=calculation_id).first()
        shap_recs = self.db.query(ShapAttribution).filter_by(calculation_id=calculation_id).all()

        drivers = [
            ShapDriver(
                feature=s.feature_name,
                attribution_kg=s.attribution_kg,
                direction=s.direction,  # type: ignore
            )
            for s in shap_recs
        ]

        conf_unc = ConformalUncertainty(
            lower_bound=ci.lower_bound if ci else max(0.0, calc.final_hybrid_co2e * 0.85),
            upper_bound=ci.upper_bound if ci else calc.final_hybrid_co2e * 1.15,
            confidence_level=0.90,
            interval_width=(ci.upper_bound - ci.lower_bound)
            if ci
            else (calc.final_hybrid_co2e * 0.30),
        )

        return ImmutableCarbonComputationContract(
            computation_id=calc.id,
            user_id=calc.user_id,
            calculation_date=calc.calculation_date.isoformat(),
            region="IN-NAT",
            metrics=ComputationMetrics(
                baseline_co2e=calc.baseline_co2e,
                baseline_std_error=calc.baseline_std_error,
                ml_residual_applied=calc.ml_residual_bounded,
                final_hybrid_co2e=calc.final_hybrid_co2e,
            ),
            category_breakdown={
                "transport": CategorySummary(co2e=calc.final_hybrid_co2e * 0.4, percentage=40.0),
                "electricity": CategorySummary(co2e=calc.final_hybrid_co2e * 0.3, percentage=30.0),
                "food": CategorySummary(co2e=calc.final_hybrid_co2e * 0.2, percentage=20.0),
                "waste": CategorySummary(co2e=calc.final_hybrid_co2e * 0.05, percentage=5.0),
                "consumption": CategorySummary(co2e=calc.final_hybrid_co2e * 0.05, percentage=5.0),
            },
            conformal_uncertainty=conf_unc,
            shap_drivers=drivers,
            provenance=[],
            ood_status=getattr(calc, "ood_status", "IN_DISTRIBUTION") or "IN_DISTRIBUTION",
            ood_score=float(getattr(calc, "ood_score", 0.0) or 0.0),
        )
