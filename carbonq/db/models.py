"""
CarbonQ SQLAlchemy 2.0 Relational ORM Models
Defines PostgreSQL 16 / SQLite compatible persistence models.
Target Standard: ISO 14064-1 & GHG Protocol Scope 3.
"""

from datetime import date, datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, relationship


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=True)
    role = Column(String(16), nullable=False, default="USER")
    home_region = Column(String(32), nullable=False, default="IN-KA")
    created_at = Column(DateTime, default=utc_now, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    activities = relationship("Activity", back_populates="user", cascade="all, delete-orphan")
    calculations = relationship("Calculation", back_populates="user", cascade="all, delete-orphan")


class EmissionFactorModel(Base):
    __tablename__ = "emission_factors"

    id = Column(String(64), primary_key=True)
    category = Column(String(32), nullable=False, index=True)
    subcategory = Column(String(64), nullable=False)
    region = Column(String(32), nullable=False, default="IN-NAT")
    co2e_factor = Column(Float, nullable=False)
    primary_unit = Column(String(32), nullable=False)
    uncertainty_pct = Column(Float, nullable=False)
    source_authority = Column(String(255), nullable=False)
    version = Column(String(32), nullable=False)
    valid_from = Column(Date, nullable=False, default=date(2024, 1, 1))
    valid_to = Column(Date, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    activities = relationship("Activity", back_populates="emission_factor")

    __table_args__ = (Index("idx_factors_lookup", "category", "subcategory", "region", "version"),)


class Activity(Base):
    __tablename__ = "activities"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    activity_date = Column(Date, nullable=False, index=True)
    category = Column(String(32), nullable=False)
    activity_type = Column(String(64), nullable=False)
    raw_quantity = Column(Float, nullable=False)
    raw_unit = Column(String(32), nullable=False)
    normalized_quantity = Column(Float, nullable=False)
    normalized_unit = Column(String(32), nullable=False)
    factor_id = Column(String(64), ForeignKey("emission_factors.id"), nullable=False)
    quality_grade = Column(String(32), nullable=False, default="tier1_self_reported")
    location = Column(String(128), nullable=True, default="Bengaluru, IN")
    source = Column(String(64), nullable=True, default="sensor_telemetry")
    co2e_kg = Column(Float, nullable=False, default=0.0)
    uncertainty_kg = Column(Float, nullable=False, default=0.0)
    uncertainty_pct = Column(Float, nullable=False, default=0.0)
    factor_version = Column(String(32), nullable=True)
    factor_source = Column(String(255), nullable=True)
    calculation_engine_version = Column(String(32), nullable=True, default="1.3.0")
    idempotency_key = Column(String(64), nullable=True, index=True)
    is_deleted = Column(Boolean, nullable=False, default=False, index=True)
    deleted_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    user = relationship("User", back_populates="activities")
    emission_factor = relationship("EmissionFactorModel", back_populates="activities")
    audit_logs = relationship(
        "ActivityAuditLog", back_populates="activity", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("idx_user_activity_date", "user_id", "activity_date"),
        UniqueConstraint("user_id", "idempotency_key", name="uq_user_idempotency_key"),
    )


class ActivityAuditLog(Base):
    """Immutable audit ledger tracking creation, edits, and archival of activity records."""

    __tablename__ = "activity_audit_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    activity_id = Column(
        String(36), ForeignKey("activities.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = Column(String(36), nullable=False, index=True)
    action = Column(String(32), nullable=False)  # CREATED | UPDATED | DELETED | RECALCULATED
    old_values = Column(JSON, nullable=True)
    new_values = Column(JSON, nullable=True)
    factor_id = Column(String(64), nullable=True)
    engine_version = Column(String(32), nullable=True, default="1.3.0")
    created_at = Column(DateTime, default=utc_now, nullable=False)

    activity = relationship("Activity", back_populates="audit_logs")


class Calculation(Base):
    __tablename__ = "calculations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    calculation_date = Column(Date, nullable=False, index=True)
    baseline_co2e = Column(Float, nullable=False)
    baseline_std_error = Column(Float, nullable=False, default=0.0)
    ml_residual_raw = Column(Float, nullable=False, default=0.0)
    ml_residual_bounded = Column(Float, nullable=False, default=0.0)
    final_hybrid_co2e = Column(Float, nullable=False)
    model_version = Column(String(64), nullable=False, default="hybrid-lgbm-residual:v1.3.0")
    factor_registry_version = Column(String(32), nullable=True)
    factor_registry_hash = Column(String(64), nullable=True)
    input_hash = Column(String(64), nullable=True)
    output_hash = Column(String(64), nullable=True)
    random_seed = Column(Float, nullable=True, default=42.0)
    code_version = Column(String(32), nullable=True, default="1.3.0")
    ood_status = Column(String(32), nullable=True, default="IN_DISTRIBUTION")
    ood_score = Column(Float, nullable=True, default=0.0)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    user = relationship("User", back_populates="calculations")
    conformal_interval = relationship(
        "ConformalInterval",
        back_populates="calculation",
        uselist=False,
        cascade="all, delete-orphan",
    )
    shap_attributions = relationship(
        "ShapAttribution", back_populates="calculation", cascade="all, delete-orphan"
    )
    whatif_scenarios = relationship(
        "WhatIfScenario", back_populates="calculation", cascade="all, delete-orphan"
    )
    audit_logs = relationship(
        "AuditLog", back_populates="calculation", cascade="all, delete-orphan"
    )

    # A calculation is an immutable audit receipt keyed by its computation_id.
    # Several calculations may legitimately share a day, so the only index here
    # is a lookup accelerator for per-user history, never a uniqueness rule.
    __table_args__ = (Index("idx_user_calc_date", "user_id", "calculation_date"),)


class ConformalInterval(Base):
    __tablename__ = "conformal_intervals"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    calculation_id = Column(
        String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    significance_alpha = Column(Float, nullable=False, default=0.100)
    coverage_confidence = Column(Float, nullable=False, default=90.00)
    lower_bound = Column(Float, nullable=False)
    upper_bound = Column(Float, nullable=False)
    interval_width = Column(Float, nullable=False)
    conformal_score_q = Column(Float, nullable=False, default=0.0)

    calculation = relationship("Calculation", back_populates="conformal_interval")


class ShapAttribution(Base):
    __tablename__ = "shap_attributions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    calculation_id = Column(
        String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feature_name = Column(String(128), nullable=False)
    feature_value = Column(Float, nullable=False)
    attribution_kg = Column(Float, nullable=False)
    direction = Column(String(8), nullable=False)

    calculation = relationship("Calculation", back_populates="shap_attributions")


class WhatIfScenario(Base):
    __tablename__ = "whatif_scenarios"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    calculation_id = Column(
        String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scenario_name = Column(String(128), nullable=False)
    baseline_co2e = Column(Float, nullable=False)
    scenario_co2e = Column(Float, nullable=False)
    delta_co2e = Column(Float, nullable=False)
    percentage_change = Column(Float, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    calculation = relationship("Calculation", back_populates="whatif_scenarios")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    calculation_id = Column(
        String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    computation_hash = Column(String(64), nullable=False)
    payload_snapshot = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    calculation = relationship("Calculation", back_populates="audit_logs")


class CalculationInput(Base):
    """One normalized input line of a calculation (reproducibility ledger)."""

    __tablename__ = "calculation_inputs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    calculation_id = Column(
        String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category = Column(String(32), nullable=False)
    activity_type = Column(String(64), nullable=False)
    raw_quantity = Column(Float, nullable=False)
    raw_unit = Column(String(32), nullable=False)
    normalized_quantity = Column(Float, nullable=False)
    normalized_unit = Column(String(32), nullable=False)
    factor_id = Column(String(64), nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)


class CalculationOutput(Base):
    """One named output of a calculation (baseline, residual, final, bounds)."""

    __tablename__ = "calculation_outputs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    calculation_id = Column(
        String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    output_name = Column(String(64), nullable=False)
    output_value = Column(Float, nullable=False)
    output_unit = Column(String(32), nullable=False, default="kg_co2e")
    created_at = Column(DateTime, default=utc_now, nullable=False)


class ModelVersion(Base):
    """Model registry entry — training lineage for every served version."""

    __tablename__ = "model_versions"

    id = Column(String(64), primary_key=True)  # e.g. hybrid-lgbm-residual:v1.3.0
    model_id = Column(String(64), nullable=False, index=True)
    model_version = Column(String(32), nullable=False)
    training_dataset_hash = Column(String(64), nullable=True)
    feature_schema_hash = Column(String(64), nullable=True)
    code_commit = Column(String(64), nullable=True)
    training_timestamp = Column(DateTime, nullable=True)
    metrics = Column(JSON, nullable=True)
    hyperparameters = Column(JSON, nullable=True)
    artifact_hash = Column(String(64), nullable=True)
    status = Column(String(32), nullable=False, default="staging")
    created_at = Column(DateTime, default=utc_now, nullable=False)


class ModelPrediction(Base):
    """Every served prediction, linked to registry version + calculation."""

    __tablename__ = "model_predictions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    calculation_id = Column(
        String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    model_version_id = Column(String(64), ForeignKey("model_versions.id"), nullable=True)
    residual_raw = Column(Float, nullable=False, default=0.0)
    residual_bounded = Column(Float, nullable=False, default=0.0)
    latency_ms = Column(Float, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)


class UncertaintyInterval(Base):
    """Generic uncertainty record (CQR intervals live in conformal_intervals)."""

    __tablename__ = "uncertainty_intervals"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    calculation_id = Column(
        String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    method = Column(String(32), nullable=False, default="cqr-mondrian")
    lower_bound = Column(Float, nullable=False)
    upper_bound = Column(Float, nullable=False)
    confidence_level = Column(Float, nullable=False, default=0.90)
    created_at = Column(DateTime, default=utc_now, nullable=False)


class AuditEvent(Base):
    """Security/operational audit trail (who did what, when)."""

    __tablename__ = "audit_events"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(String(36), nullable=True, index=True)
    action = Column(String(64), nullable=False)
    resource_type = Column(String(64), nullable=True)
    resource_id = Column(String(64), nullable=True)
    request_id = Column(String(64), nullable=True)
    detail = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)


class AssistantSession(Base):
    __tablename__ = "assistant_sessions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    calculation_id = Column(
        String(36), ForeignKey("calculations.id", ondelete="SET NULL"), nullable=True
    )
    created_at = Column(DateTime, default=utc_now, nullable=False)

    messages = relationship(
        "AssistantMessage", back_populates="session", cascade="all, delete-orphan"
    )


class AssistantMessage(Base):
    __tablename__ = "assistant_messages"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    session_id = Column(
        String(36),
        ForeignKey("assistant_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role = Column(String(16), nullable=False)  # user | assistant | verifier
    content = Column(Text, nullable=False)
    guardrail_status = Column(String(32), nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    session = relationship("AssistantSession", back_populates="messages")
