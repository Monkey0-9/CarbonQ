"""
CarbonQ Database Initialization CLI
Creates database tables and seeds statutory emission factors.
Usage:
    python -m carbonq.db.init_db
"""

import logging
from carbonq.db.session import engine, SessionLocal, seed_emission_factors
from carbonq.db.models import Base

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)


def init_database() -> None:
    logger.info("Initializing CarbonLab database tables...")
    Base.metadata.create_all(bind=engine)
    logger.info("Tables successfully verified/created.")

    db = SessionLocal()
    try:
        logger.info("Synchronizing statutory emission factor catalog...")
        seed_emission_factors(db)
        logger.info("Factor catalog successfully synchronized.")
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
