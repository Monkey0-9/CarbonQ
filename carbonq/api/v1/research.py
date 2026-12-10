"""Research artifact endpoints.

Serves the *actual* benchmark artifacts committed under ``results/`` so the
research UI renders measured numbers instead of hardcoded marketing figures.
If an artifact is missing the endpoint reports it explicitly rather than
inventing a value.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, status

router = APIRouter(prefix="/research", tags=["Research Artifacts"])

_RESULTS_DIR = Path(__file__).resolve().parents[3] / "results"

# Only whitelisted, non-sensitive evaluation artifacts are exposed.
_ARTIFACTS = {
    "models": "models.json",
    "ablation": "ablation.json",
    "uncertainty": "uncertainty.json",
    "ood_benchmark": "ood_benchmark.json",
    "benchmark_summary": "benchmark_summary.json",
    "external_validation": "external_validation.json",
}


@router.get("/artifacts", status_code=status.HTTP_200_OK)
def get_research_artifacts() -> Dict[str, Any]:
    """Return the measured benchmark artifacts with explicit availability flags."""
    payload: Dict[str, Any] = {}
    missing = []
    for key, filename in _ARTIFACTS.items():
        path = _RESULTS_DIR / filename
        if not path.exists():
            missing.append(filename)
            payload[key] = None
            continue
        try:
            with path.open("r", encoding="utf-8") as handle:
                payload[key] = json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Corrupt research artifact '{filename}': {exc}",
            ) from exc

    # ``missing`` holds filenames, not registry keys: filter on the value.
    payload["available_artifacts"] = [
        filename for filename in _ARTIFACTS.values() if filename not in missing
    ]
    payload["missing_artifacts"] = missing
    return payload
