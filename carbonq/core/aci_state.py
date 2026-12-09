"""Process-wide Adaptive Conformal Inference (ACI) state.

The batch conformal calibrator is a frozen artifact, but ACI is a *stateful*
online procedure: each served-and-resolved interval nudges a per-stratum
miscoverage level. That state has to live somewhere between requests, so this
module owns a single lazily-initialised ``AdaptiveMondrianCalibrator`` guarded
by a lock and optionally persisted next to the model checkpoints.

Persistence is explicit (the feedback endpoint writes the state), so a process
restart with no checkpoint simply re-wraps the batch calibrator at the nominal
alpha rather than failing.
"""

from __future__ import annotations

import os
import threading
from typing import Optional

from carbonq.core.config import get_settings
from carbonq.models.cqr_uncertainty import AdaptiveMondrianCalibrator

LOCK = threading.RLock()
_STATE: Optional[AdaptiveMondrianCalibrator] = None

STATE_FILENAME = "aci_state.pkl"


def checkpoint_dir() -> str:
    """Absolute path of the model checkpoint directory."""
    path = get_settings().MODEL_PATH
    if not os.path.isabs(path):
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        path = os.path.join(root, path)
    return path


def state_path() -> str:
    """Absolute path of the persisted ACI state file."""
    return os.path.join(checkpoint_dir(), STATE_FILENAME)


def get_aci_state() -> Optional[AdaptiveMondrianCalibrator]:
    """Return the shared ACI calibrator, or ``None`` when the base model is uncalibrated."""
    global _STATE
    with LOCK:
        if _STATE is not None:
            return _STATE

        path = state_path()
        if os.path.exists(path):
            try:
                _STATE = AdaptiveMondrianCalibrator.load(path)
                return _STATE
            except Exception:  # noqa: BLE001 — corrupt state must not wedge serving
                _STATE = None

        # Imported lazily: the engine loads the same checkpoints and must not be
        # imported at module load time (avoids a circular import).
        from carbonq.core.calculation_engine import get_models

        _, base, _ = get_models()
        if base is None or not getattr(base, "calibrated", False):
            return None

        _STATE = AdaptiveMondrianCalibrator(base)
        return _STATE


def persist_aci_state() -> str:
    """Write the current ACI state to disk and return the path."""
    global _STATE
    with LOCK:
        if _STATE is None:
            raise RuntimeError("No ACI state is loaded")
        path = state_path()
        _STATE.save(path)
        return path


def reset_aci_state() -> None:
    """Drop the cached ACI state (tests and hot-reload)."""
    global _STATE
    with LOCK:
        _STATE = None


def set_aci_state(calibrator: Optional[AdaptiveMondrianCalibrator]) -> None:
    """Install a specific calibrator (tests and offline replay)."""
    global _STATE
    with LOCK:
        _STATE = calibrator
