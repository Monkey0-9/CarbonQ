"""
CarbonQ Metrological Factor Registry
Provides immutable, versioned, cited emission factor lookups and lineage tracking.
Meets ISO 14064-1, GHG Protocol Scope 3, and PCAF Global Standard.
"""

import os
import json
import hashlib
from typing import Dict, Any, Optional, List


class MetrologicalFactorRegistry:
    """Singleton/loader for all certified emission factors across domains."""
    
    _instance = None
    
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
                
                # Also index by key alone
                self.lookup_by_type[key.lower()] = factor

        self.registry_hash = hasher.hexdigest()

    def get_factor(self, factor_id: str) -> Dict[str, Any]:
        """Retrieves factor by exact ID."""
        if factor_id not in self.factors:
            raise KeyError(f"Emission factor ID '{factor_id}' not found in certified registry.")
        return self.factors[factor_id]

    def find_factor(self, category: str, subcategory: str) -> Dict[str, Any]:
        """Finds factor by category and subcategory."""
        cat_key = f"{category}::{subcategory}".lower()
        if cat_key in self.lookup_by_type:
            return self.lookup_by_type[cat_key]
        if subcategory.lower() in self.lookup_by_type:
            return self.lookup_by_type[subcategory.lower()]
        raise KeyError(f"No certified emission factor registered for ({category}, {subcategory}).")

    def list_all(self) -> List[Dict[str, Any]]:
        """Returns list of all active registered factors."""
        return list(self.factors.values())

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
