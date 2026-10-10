"""SQLAlchemy models mirroring spec 3.1 DDL."""

import uuid

from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def uid():
    return str(uuid.uuid4())


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    email: Mapped[str] = mapped_column(String(255), unique=True)
    home_region: Mapped[str] = mapped_column(String(32), default="IN-KA")


class EmissionFactor(Base):
    __tablename__ = "emission_factors"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    category: Mapped[str] = mapped_column(String(32))
    subcategory: Mapped[str] = mapped_column(String(64))
    region: Mapped[str] = mapped_column(String(32))
    co2e_factor: Mapped[float] = mapped_column(Float)
    primary_unit: Mapped[str] = mapped_column(String(32))
    uncertainty_pct: Mapped[float] = mapped_column(Float)
    source_authority: Mapped[str] = mapped_column(String(255))
    version: Mapped[str] = mapped_column(String(32))


class Activity(Base):
    __tablename__ = "activities"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    activity_date: Mapped[str] = mapped_column(String(10))
    category: Mapped[str] = mapped_column(String(32))
    activity_type: Mapped[str] = mapped_column(String(64))
    raw_quantity: Mapped[float] = mapped_column(Float)
    raw_unit: Mapped[str] = mapped_column(String(32))
    normalized_quantity: Mapped[float] = mapped_column(Float)
    normalized_unit: Mapped[str] = mapped_column(String(32))
    factor_id: Mapped[str] = mapped_column(ForeignKey("emission_factors.id"))


class Calculation(Base):
    __tablename__ = "calculations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    calculation_date: Mapped[str] = mapped_column(String(10))
    baseline_co2e: Mapped[float] = mapped_column(Float)
    baseline_std_error: Mapped[float] = mapped_column(Float)
    ml_residual_raw: Mapped[float] = mapped_column(Float)
    ml_residual_bounded: Mapped[float] = mapped_column(Float)
    final_hybrid_co2e: Mapped[float] = mapped_column(Float)
    model_version: Mapped[str] = mapped_column(String(64), default="hybrid-lgbm-v1")
