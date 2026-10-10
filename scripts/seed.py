"""Seed the emission-factor registry table from the canonical in-code registry."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from carbonq.core.registry import registry
from carbonq.db.session import SessionLocal, seed_emission_factors

with SessionLocal() as db:
    seed_emission_factors(db)
print(f"seeded factors registry_hash={registry.registry_hash}")
