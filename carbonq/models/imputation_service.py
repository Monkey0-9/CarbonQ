"""CarbonQ live neural data-completeness inference.

The carbon-weighted autoencoder (``carbonq/models/carbon_autoencoder.py``) was
previously exercised only by ``carbonq/train.py`` and the Experiment-B
missingness benchmark: a trained checkpoint existed on disk but no production
code path ever loaded it. This module is the inference layer that the canonical
calculation engine actually calls.

Design contract — non-negotiable:

1. **Advisory only.** A reconstruction describes a channel the user did *not*
   report. Reconstructed kg CO2e is never added to ``baseline_co2e`` or
   ``final_hybrid_co2e``, so the audited footprint is never inflated by a
   model guess. Auditors instead see a separately labelled completeness gap,
   which is what ISO 14064-1 data-quality disclosure requires.
2. **Fail closed.** A missing checkpoint, missing PyTorch, an unfitted model, or
   an input outside the calibration manifold (``FAR_OOD``) yields zero
   estimates plus an explicit suppression reason — never a guessed number.
3. **Deterministic.** ``eval()`` mode, no gradients, no sampling: identical
   input yields bit-identical output so calculation receipts replay exactly.
"""

from __future__ import annotations

import math
import os
import threading
from dataclasses import dataclass
from typing import Dict, List, Mapping, Optional, Tuple

import numpy as np

from carbonq.models.carbon_autoencoder import ACTIVITY_COLS, CarbonImputer

ADVISORY_NOTICE = (
    "Neural reconstruction of unreported activity channels. Advisory data-quality "
    "disclosure only: these values are excluded from the audited baseline and final "
    "footprint and must not be reported as measured emissions."
)

MODEL_ID = "carbon-weighted-autoencoder:v1.0.0"


@dataclass(frozen=True)
class ChannelSpec:
    """Physical meaning of one autoencoder input column."""

    name: str
    unit: str
    ef_kg_per_unit: float
    label: str


CHANNELS: Tuple[ChannelSpec, ...] = (
    ChannelSpec("km_car", "km", 0.142, "Petrol vehicle distance"),
    ChannelSpec("km_metro", "km", 0.038, "Metro rail distance"),
    ChannelSpec("km_2w", "km", 0.045, "Two-wheeler distance"),
    ChannelSpec("kwh_elec", "kWh", 0.716, "Grid electricity draw"),
    ChannelSpec("food_co2e", "kg CO2e", 1.0, "Dietary footprint"),
    ChannelSpec("waste_kg", "kg", 0.550, "Municipal solid waste"),
)

CHANNEL_BY_NAME: Dict[str, ChannelSpec] = {spec.name: spec for spec in CHANNELS}


@dataclass(frozen=True)
class ReconstructedChannel:
    channel: str
    label: str
    reconstructed_quantity: float
    unit: str
    ef_kg_per_unit: float
    kg_co2e: float


@dataclass(frozen=True)
class CompletenessReport:
    model_loaded: bool
    model_version: str
    channels_reported: Tuple[str, ...]
    channels_not_reported: Tuple[str, ...]
    coverage_pct: float
    estimated_unreported_kg_co2e: float
    reconstructions: Tuple[ReconstructedChannel, ...]
    suppression_reason: Optional[str]
    advisory_notice: str = ADVISORY_NOTICE

    def to_contract(self):
        """Materialises the Pydantic contract twin (import kept local for layering)."""
        from carbonq.schemas.contracts import (
            DataCompleteness,
            ReconstructedChannelEstimate,
        )

        return DataCompleteness(
            model_loaded=self.model_loaded,
            model_version=self.model_version,
            channels_reported=list(self.channels_reported),
            channels_not_reported=list(self.channels_not_reported),
            coverage_pct=self.coverage_pct,
            estimated_unreported_kg_co2e=self.estimated_unreported_kg_co2e,
            reconstructions=[
                ReconstructedChannelEstimate(
                    channel=r.channel,
                    label=r.label,
                    reconstructed_quantity=r.reconstructed_quantity,
                    unit=r.unit,
                    ef_kg_per_unit=r.ef_kg_per_unit,
                    kg_co2e=r.kg_co2e,
                )
                for r in self.reconstructions
            ],
            suppression_reason=self.suppression_reason,
            advisory_notice=self.advisory_notice,
        )


def _default_checkpoint_path() -> str:
    """Resolves ``MODEL_PATH/carbon_autoencoder.pt`` relative to the repo root."""
    from carbonq.core.config import get_settings

    path = get_settings().MODEL_PATH
    if not os.path.isabs(path):
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        path = os.path.join(root, path)
    return os.path.join(path, "carbon_autoencoder.pt")


class NeuralCompletenessAnalyzer:
    """Thread-safe, lazily-loaded inference wrapper around :class:`CarbonImputer`."""

    def __init__(self, checkpoint_path: Optional[str] = None):
        self._checkpoint_path = checkpoint_path or _default_checkpoint_path()
        self._imputer: Optional[CarbonImputer] = None
        self._loaded = False
        self._lock = threading.Lock()

    @property
    def checkpoint_path(self) -> str:
        return self._checkpoint_path

    def _ensure_loaded(self) -> Optional[CarbonImputer]:
        with self._lock:
            if self._loaded:
                return self._imputer
            try:
                imputer = CarbonImputer.load(self._checkpoint_path)
                self._imputer = imputer if imputer.fitted else None
            except Exception:
                # Any loader failure degrades to "no estimates", never a guess.
                self._imputer = None
            self._loaded = True
            return self._imputer

    def reset(self) -> None:
        with self._lock:
            self._imputer = None
            self._loaded = False

    def analyze(
        self,
        reported: Mapping[str, float],
        *,
        ood_status: str = "IN_DISTRIBUTION",
        context: Optional[np.ndarray] = None,
    ) -> CompletenessReport:
        """Reconstruct unreported activity channels for one calculation day.

        Args:
            reported: Channel name -> observed quantity. Only members of
                :data:`CHANNELS` are considered; unknown keys are ignored.
            ood_status: Distribution status from the Mahalanobis detector. A
                ``FAR_OOD`` input suppresses estimation entirely.

        Returns:
            A :class:`CompletenessReport`. Never raises for empty or malformed
            inputs; it degrades to an explicit suppression instead.
        """
        observed: Dict[str, float] = {}
        for spec in CHANNELS:
            if spec.name not in reported:
                continue
            value = reported[spec.name]
            try:
                quantity = float(value)
            except (TypeError, ValueError):
                continue
            # Non-finite or negative values are treated as unreported rather
            # than being trusted; they are already rejected upstream.
            if math.isfinite(quantity) and quantity >= 0.0:
                observed[spec.name] = quantity

        reported_names = tuple(spec.name for spec in CHANNELS if spec.name in observed)
        missing = tuple(spec for spec in CHANNELS if spec.name not in observed)
        coverage_pct = round(len(reported_names) / len(CHANNELS) * 100.0, 2)

        # Resolve the checkpoint unconditionally: ``model_loaded`` must depend
        # only on checkpoint availability, never on whether an earlier call in
        # this process happened to warm the cache. Otherwise a receipt replayed
        # in a fresh process could hash differently from the original.
        imputer = self._ensure_loaded()

        if not missing:
            return CompletenessReport(
                model_loaded=imputer is not None,
                model_version=MODEL_ID,
                channels_reported=reported_names,
                channels_not_reported=(),
                coverage_pct=coverage_pct,
                estimated_unreported_kg_co2e=0.0,
                reconstructions=(),
                suppression_reason=None,
            )

        if imputer is None:
            return CompletenessReport(
                model_loaded=False,
                model_version=MODEL_ID,
                channels_reported=reported_names,
                channels_not_reported=tuple(spec.name for spec in missing),
                coverage_pct=coverage_pct,
                estimated_unreported_kg_co2e=0.0,
                reconstructions=(),
                suppression_reason="checkpoint_unavailable",
            )

        if ood_status == "FAR_OOD":
            return CompletenessReport(
                model_loaded=True,
                model_version=MODEL_ID,
                channels_reported=reported_names,
                channels_not_reported=tuple(spec.name for spec in missing),
                coverage_pct=coverage_pct,
                estimated_unreported_kg_co2e=0.0,
                reconstructions=(),
                suppression_reason="far_ood_input_suppressed",
            )

        row = np.full((1, len(ACTIVITY_COLS)), np.nan, dtype=np.float64)
        for name, quantity in observed.items():
            row[0, ACTIVITY_COLS.index(name)] = quantity

        try:
            reconstructed_matrix = imputer.impute(row, context=context)
        except RuntimeError:
            return CompletenessReport(
                model_loaded=False,
                model_version=MODEL_ID,
                channels_reported=reported_names,
                channels_not_reported=tuple(spec.name for spec in missing),
                coverage_pct=coverage_pct,
                estimated_unreported_kg_co2e=0.0,
                reconstructions=(),
                suppression_reason="checkpoint_unavailable",
            )

        reconstructions: List[ReconstructedChannel] = []
        total_kg = 0.0
        for spec in missing:
            raw = float(reconstructed_matrix[0, ACTIVITY_COLS.index(spec.name)])
            quantity = round(max(0.0, raw), 4) if math.isfinite(raw) else 0.0
            kg_co2e = round(quantity * spec.ef_kg_per_unit, 4)
            total_kg += kg_co2e
            reconstructions.append(
                ReconstructedChannel(
                    channel=spec.name,
                    label=spec.label,
                    reconstructed_quantity=quantity,
                    unit=spec.unit,
                    ef_kg_per_unit=spec.ef_kg_per_unit,
                    kg_co2e=kg_co2e,
                )
            )

        return CompletenessReport(
            model_loaded=True,
            model_version=MODEL_ID,
            channels_reported=reported_names,
            channels_not_reported=tuple(spec.name for spec in missing),
            coverage_pct=coverage_pct,
            estimated_unreported_kg_co2e=round(total_kg, 4),
            reconstructions=tuple(reconstructions),
            suppression_reason=None,
        )


_analyzer: Optional[NeuralCompletenessAnalyzer] = None


def get_completeness_analyzer() -> NeuralCompletenessAnalyzer:
    """Returns the process-wide analyzer (lazy singleton)."""
    global _analyzer
    if _analyzer is None:
        _analyzer = NeuralCompletenessAnalyzer()
    return _analyzer


def reset_completeness_analyzer() -> None:
    """Drops the cached analyzer so the next call re-reads the checkpoint."""
    global _analyzer
    _analyzer = None
