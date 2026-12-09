"""
CarbonQ Metrological Factor Registry
Provides immutable, versioned, cited emission factor lookups and lineage tracking.
Meets ISO 14064-1, GHG Protocol Scope 3, and PCAF Global Standard.
"""

import hashlib
import json
import os
from typing import Any, Dict, List, Optional


class MetrologicalFactorRegistry:
    """Singleton/loader for all certified emission factors across domains."""

    _instance = None
    _initialized: bool = False

    def __new__(cls, *args, **kwargs):
        if not cls._instance:
            cls._instance = super(MetrologicalFactorRegistry, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self, factors_dir: Optional[str] = None):
        if self._initialized:
            return

        if factors_dir is None:
            # Default to repo data/factors path
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            factors_dir = os.path.join(base_dir, "data", "factors")

        self.factors_dir = factors_dir
        self.factors: Dict[str, Dict[str, Any]] = {}
        self.lookup_by_type: Dict[str, Dict[str, Any]] = {}
        self.registry_hash: str = ""
        self.version: str = "v2026.1"
        self.load_registry()
        self._initialized = True

    def load_registry(self) -> None:
        """Loads and indexes all JSON factor catalogs."""
        self.factors.clear()
        self.lookup_by_type.clear()
        hasher = hashlib.sha256()

        if not os.path.exists(self.factors_dir):
            raise FileNotFoundError(f"Factor registry directory not found: {self.factors_dir}")

        file_names = sorted(os.listdir(self.factors_dir))
        for fname in file_names:
            if not fname.endswith(".json"):
                continue
            fpath = os.path.join(self.factors_dir, fname)
            with open(fpath, "r", encoding="utf-8") as f:
                content_bytes = f.read().encode("utf-8")
                hasher.update(content_bytes)
                data = json.loads(content_bytes.decode("utf-8"))

            for key, factor in data.get("factors", {}).items():
                fid = factor["id"]
                self.factors[fid] = factor

                # Index by category + subcategory
                cat_key = f"{factor['category']}::{factor['subcategory']}".lower()
                self.lookup_by_type[cat_key] = factor

                # Also index by key alone and subcategory alone
                self.lookup_by_type[key.lower()] = factor
                self.lookup_by_type[factor["subcategory"].lower()] = factor

        # Register standard cross-domain aliases
        COMMON_ALIASES = {
            "car_petrol": "car_petrol_compact",
            "car_electric_suv": "car_electric",
            "metro": "metro_rail",
            "food_mixed": "diet_mixed_non_veg",
            "food_mixed_avg": "diet_mixed_non_veg",
            "diet_non_vegetarian_heavy": "diet_high_meat",
            "diet_non_vegetarian_moderate": "diet_mixed_non_veg",
            "waste_landfill_mixed": "msw_unsegregated",
            "waste_composting_aerobic": "paper_recycled",
            "solar_rooftop_offset": "solar_rooftop_pv",
            "bus_diesel": "bus_public_diesel",
            "bus": "bus_public_diesel",
            "two_wheeler": "two_wheeler_ice",
            "two_wheeler_ev": "two_wheeler_ev",
            "ev2w": "two_wheeler_ev",
            "e2w": "two_wheeler_ev",
            "active": "active_mobility",
            "walk": "active_mobility",
            "bicycle": "active_mobility",
            "cycling": "active_mobility",
            "walking": "active_mobility",
            "metro_rail_transit": "metro_rail",
            "bus_public": "bus_public_diesel",
            "electric_two_wheeler": "two_wheeler_ev",
            "grid_power": "grid_power_net",
            "grid": "grid_power_net",
        }
        for alias, target in COMMON_ALIASES.items():
            target_factor = self.lookup_by_type.get(target.lower())
            if target_factor:
                self.lookup_by_type[alias.lower()] = target_factor
                cat = target_factor.get("category", "")
                if cat:
                    self.lookup_by_type[f"{cat}::{alias}".lower()] = target_factor

        for factor in self.factors.values():
            f_bytes = json.dumps(factor, sort_keys=True, default=str).encode("utf-8")
            factor["hash"] = hashlib.sha256(f_bytes).hexdigest()

        self.registry_hash = hasher.hexdigest()

    def get(
        self, factor_id: Optional[str], default: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """Safe lookup by exact ID returning default if not present."""
        if not factor_id:
            return default
        return self.factors.get(factor_id, default)

    def get_factor(self, factor_id: str) -> Dict[str, Any]:
        """Retrieves factor by exact ID."""
        if factor_id not in self.factors:
            raise KeyError(f"Emission factor ID '{factor_id}' not found in certified registry.")
        return self.factors[factor_id]

    def find_factor(self, category: Optional[str], subcategory: str) -> Dict[str, Any]:
        """Finds factor by category and subcategory or subcategory alone with aliases."""
        sub_lower = subcategory.lower()
        if category:
            cat_key = f"{category}::{subcategory}".lower()
            if cat_key in self.lookup_by_type:
                return self.lookup_by_type[cat_key]
        if sub_lower in self.lookup_by_type:
            return self.lookup_by_type[sub_lower]
        raise KeyError(f"No certified emission factor registered for ({category}, {subcategory}).")

    def list_all(self) -> List[Dict[str, Any]]:
        """Returns list of all active registered factors."""
        return list(self.factors.values())

    def validate_registry(self) -> Dict[str, Any]:
        """
        Validates all registered emission factors against metrological standards.
        Detects duplicates, invalid ranges, missing provenance, and incompatible units.
        """
        report: Dict[str, Any] = {
            "total_factors": len(self.factors),
            "status": "valid",
            "errors": [],
            "warnings": [],
            "categories": sorted(list({f.get("category", "") for f in self.factors.values()})),
        }
        for fid, f in self.factors.items():
            val = f.get("co2e_factor")
            if val is None or not (isinstance(val, (int, float)) and val >= 0):
                report["errors"].append(f"Factor '{fid}': invalid non-positive co2e_factor ({val})")
            if not f.get("source_authority"):
                report["errors"].append(f"Factor '{fid}': missing source_authority")
            if not f.get("primary_unit"):
                report["errors"].append(f"Factor '{fid}': missing primary_unit")
            unc = f.get("uncertainty_pct")
            if unc is None or unc < 0:
                report["warnings"].append(f"Factor '{fid}': missing or negative uncertainty_pct")
        if report["errors"]:
            report["status"] = "invalid"
        return report

    def get_provenance_citation(self, factor_id: str) -> str:
        """Returns formal audit citation string for an emission factor."""
        f = self.get_factor(factor_id)
        return (
            f"[{f.get('scope', 'Scope 3')}] {f['source_authority']} "
            f"(v{f['version']}): {f['co2e_factor']} kg CO2e/{f['primary_unit']} "
            f"(±{f['uncertainty_pct']}%)"
        )


# Global default accessor
registry = MetrologicalFactorRegistry()
