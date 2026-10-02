"""
CarbonQ SQLAlchemy 2.0 Relational ORM Models
Defines PostgreSQL 16 / SQLite compatible persistence models.
Target Standard: ISO 14064-1 & GHG Protocol Scope 3.
"""

from datetime import datetime, date
from uuid import uuid4
from sqlalchemy import (
    Column,
    String,
    Float,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Text,
    JSON,
    Index,
    UniqueConstraint
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    email = Column(String(255), unique=True, nullable=False, index=True)
    home_region = Column(String(32), nullable=False, default="IN-KA")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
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
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    activities = relationship("Activity", back_populates="emission_factor")

    __table_args__ = (
        Index("idx_factors_lookup", "category", "subcategory", "region", "version"),
    )


class Activity(Base):
    __tablename__ = "activities"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    activity_date = Column(Date, nullable=False, index=True)
    category = Column(String(32), nullable=False)
    activity_type = Column(String(64), nullable=False)
    raw_quantity = Column(Float, nullable=False)
    raw_unit = Column(String(32), nullable=False)
    normalized_quantity = Column(Float, nullable=False)
    normalized_unit = Column(String(32), nullable=False)
    factor_id = Column(String(64), ForeignKey("emission_factors.id"), nullable=False)
    quality_grade = Column(String(32), nullable=False, default="tier1_self_reported")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="activities")
    emission_factor = relationship("EmissionFactorModel", back_populates="activities")

    __table_args__ = (
        Index("idx_user_activity_date", "user_id", "activity_date"),
    )


class Calculation(Base):
    __tablename__ = "calculations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    calculation_date = Column(Date, nullable=False, index=True)
    baseline_co2e = Column(Float, nullable=False)
    baseline_std_error = Column(Float, nullable=False, default=0.0)
    ml_residual_raw = Column(Float, nullable=False, default=0.0)
    ml_residual_bounded = Column(Float, nullable=False, default=0.0)
    final_hybrid_co2e = Column(Float, nullable=False)
    model_version = Column(String(64), nullable=False, default="v1.0.0-hybrid")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="calculations")
    conformal_interval = relationship("ConformalInterval", back_populates="calculation", uselist=False, cascade="all, delete-orphan")
    shap_attributions = relationship("ShapAttribution", back_populates="calculation", cascade="all, delete-orphan")
    whatif_scenarios = relationship("WhatIfScenario", back_populates="calculation", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="calculation", cascade="all, delete-orphan")

    __table_args__ = (
        UniqueConstraint("user_id", "calculation_date", name="uq_user_calc_date"),
    )


class ConformalInterval(Base):
    __tablename__ = "conformal_intervals"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    calculation_id = Column(String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, unique=True)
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
    calculation_id = Column(String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True)
    feature_name = Column(String(128), nullable=False)
    feature_value = Column(Float, nullable=False)
    attribution_kg = Column(Float, nullable=False)
    direction = Column(String(8), nullable=False)

    calculation = relationship("Calculation", back_populates="shap_attributions")


class WhatIfScenario(Base):
    __tablename__ = "whatif_scenarios"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    calculation_id = Column(String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True)
    scenario_name = Column(String(128), nullable=False)
    baseline_co2e = Column(Float, nullable=False)
    scenario_co2e = Column(Float, nullable=False)
    delta_co2e = Column(Float, nullable=False)
    percentage_change = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    calculation = relationship("Calculation", back_populates="whatif_scenarios")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid4()))
    calculation_id = Column(String(36), ForeignKey("calculations.id", ondelete="CASCADE"), nullable=False, index=True)
    computation_hash = Column(String(64), nullable=False)
    payload_snapshot = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    calculation = relationship("Calculation", back_populates="audit_logs")
