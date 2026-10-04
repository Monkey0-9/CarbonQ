"""
CarbonQ Database Session & Engine Configuration
Supports PostgreSQL 16 with automatic fallback to SQLite for local development and testing.
"""

import os
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from carbonq.db.models import Base, EmissionFactorModel, User
from carbonq.core.config import get_settings
from carbonq.core.registry import registry
from datetime import date

settings = get_settings()
DATABASE_URL = settings.DATABASE_URL

connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Dependency for acquiring database sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed_emission_factors(db: Session) -> None:
    """Synchronizes registry emission factors into the relational table."""
    factors = registry.list_all()
    for f in factors:
        existing = db.query(EmissionFactorModel).filter_by(id=f["id"]).first()
        if not existing:
            v_from = date(2024, 1, 1)
            model_entry = EmissionFactorModel(
                id=f["id"],
                category=f["category"],
                subcategory=f["subcategory"],
                region=f.get("region", "IN-NAT"),
                co2e_factor=float(f["co2e_factor"]),
                primary_unit=f["primary_unit"],
                uncertainty_pct=float(f.get("uncertainty_pct", 5.0)),
                source_authority=f["source_authority"],
                version=f["version"],
                valid_from=v_from,
                valid_to=None
            )
            db.add(model_entry)
    db.commit()


def init_db() -> None:
    """Creates all tables and seeds the metrological factor catalog."""
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed_emission_factors(db)
