"""Model-drift monitoring signals for the CarbonQ inference stack.

Three independent detectors run on the same activity window:

1. **Population Stability Index (PSI)** per activity feature — classical
   distribution shift against the reference (training-era) population.
2. **Mahalanobis outlier rate** — a multivariate distance to the reference
   manifold; catches correlations that univariate PSI misses.
3. **Neural reconstruction error** — the carbon-weighted autoencoder is a
   learned model of the activity manifold. A surge in its reconstruction error
   on recent rows means the deployed neural component no longer explains
   production traffic.

The module is intentionally pure (NumPy only): the caller supplies arrays and
a fitted imputer, which keeps the decision policy unit-testable and
deterministic.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence

import numpy as np

DECISION_NONE = "none"
DECISION_WATCH = "watch"
DECISION_RETRAIN = "retrain"


@dataclass(frozen=True)
class DriftThresholds:
    """Policy thresholds, aligned with common PSI governance bands."""

    psi_watch: float = 0.10
    psi_retrain: float = 0.25
    outlier_watch: float = 0.05
    outlier_retrain: float = 0.10
    recon_watch_ratio: float = 1.25
    recon_retrain_ratio: float = 1.50
    mahalanobis_threshold: float = 3.0


@dataclass
class DriftReport:
    decision: str
    reasons: List[str] = field(default_factory=list)
    max_psi: float = 0.0
    feature_psi: Dict[str, float] = field(default_factory=dict)
    outlier_rate: float = 0.0
    outlier_threshold: float = 0.0
    median_mahalanobis: float = 0.0
    recon_mae_reference: Optional[float] = None
    recon_mae_current: Optional[float] = None
    recon_ratio: Optional[float] = None
    sample_sizes: Dict[str, int] = field(default_factory=dict)
    neural_available: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def population_stability_index(
    reference: Sequence[float] | np.ndarray,
    current: Sequence[float] | np.ndarray,
    bins: int = 10,
    eps: float = 1e-6,
) -> float:
    """PSI between a reference and a current 1-D sample.

    Reference quantiles define the bin edges, so the index is asymmetric by
    design: it answers "how far did production move from the training bin
    shape", not the reverse.
    """
    ref = np.asarray(reference, dtype=float)
    cur = np.asarray(current, dtype=float)
    ref = ref[np.isfinite(ref)]
    cur = cur[np.isfinite(cur)]
    if ref.size == 0 or cur.size == 0:
        return 0.0

    edges = np.unique(np.quantile(ref, np.linspace(0.0, 1.0, bins + 1)))
    if edges.size < 2:
        # Degenerate reference (constant column): no measurable drift.
        return 0.0
    edges = edges.astype(float)
    edges[0] = -np.inf
    edges[-1] = np.inf

    ref_pct = np.histogram(ref, bins=edges)[0] / ref.size
    cur_pct = np.histogram(cur, bins=edges)[0] / cur.size
    ref_pct = np.clip(ref_pct, eps, None)
    cur_pct = np.clip(cur_pct, eps, None)
    return float(np.sum((cur_pct - ref_pct) * np.log(cur_pct / ref_pct)))


def mahalanobis_distances(
    reference: np.ndarray, current: np.ndarray, eps: float = 1e-6
) -> np.ndarray:
    """Per-row Mahalanobis distance of ``current`` from the ``reference`` manifold."""
    ref = np.asarray(reference, dtype=float)
    cur = np.asarray(current, dtype=float)
    if ref.ndim != 2 or cur.ndim != 2 or ref.shape[0] == 0 or cur.shape[0] == 0:
        return np.zeros(0, dtype=float)
    if ref.shape[1] != cur.shape[1]:
        raise ValueError("reference and current must share the same feature width")

    mu = ref.mean(axis=0)
    cov = np.atleast_2d(np.cov(ref, rowvar=False))
    cov = cov + np.eye(cov.shape[0]) * eps
    inv = np.linalg.pinv(cov)
    diff = cur - mu
    return np.sqrt(np.einsum("ij,jk,ik->i", diff, inv, diff))


def neural_reconstruction_mae(imputer: Any, X: np.ndarray) -> Optional[float]:
    """Mean absolute reconstruction error of the autoencoder across all columns.

    Each column is masked in turn; the error is how badly the learned manifold
    predicts a value it did not see. Returns ``None`` when the imputer is not
    fitted, so callers never treat an untrained network as evidence.
    """
    if imputer is None or not getattr(imputer, "fitted", False):
        return None
    arr = np.asarray(X, dtype=float)
    if arr.ndim != 2 or arr.shape[0] == 0:
        return None

    errors: List[float] = []
    for col in range(arr.shape[1]):
        masked = arr.copy()
        masked[:, col] = np.nan
        try:
            predicted = imputer.impute(masked)[:, col]
        except Exception:
            return None
        errors.append(float(np.mean(np.abs(predicted - arr[:, col]))))
    return float(np.mean(errors)) if errors else None


def evaluate_drift(
    reference: np.ndarray,
    current: np.ndarray,
    feature_names: Iterable[str],
    recon_mae_reference: Optional[float] = None,
    recon_mae_current: Optional[float] = None,
    thresholds: DriftThresholds = DriftThresholds(),
    outlier_quantile: float = 0.99,
) -> DriftReport:
    """Combine all signals into a governed ``none | watch | retrain`` decision."""
    ref = np.asarray(reference, dtype=float)
    cur = np.asarray(current, dtype=float)
    names = list(feature_names)

    feature_psi: Dict[str, float] = {}
    for idx, name in enumerate(names):
        if idx >= ref.shape[1] or idx >= cur.shape[1]:
            break
        feature_psi[name] = round(population_stability_index(ref[:, idx], cur[:, idx]), 6)

    # Calibrate the distance cutoff on the reference population itself: under
    # no drift exactly (1 - outlier_quantile) of reference rows exceed it. A
    # fixed sigma cutoff would mislabel heavy-tailed features as anomalous.
    ref_distances = mahalanobis_distances(ref, ref)
    if ref_distances.size >= 200:
        outlier_threshold = float(np.quantile(ref_distances, outlier_quantile))
    else:
        outlier_threshold = thresholds.mahalanobis_threshold

    distances = mahalanobis_distances(ref, cur)
    outlier_rate = float(np.mean(distances > outlier_threshold)) if distances.size else 0.0
    median_distance = float(np.median(distances)) if distances.size else 0.0

    recon_ratio: Optional[float] = None
    if (
        recon_mae_reference is not None
        and recon_mae_current is not None
        and recon_mae_reference > 0.0
    ):
        recon_ratio = recon_mae_current / recon_mae_reference

    reasons: List[str] = []
    decision = DECISION_NONE

    def escalate(level: str, reason: str) -> None:
        nonlocal decision
        reasons.append(reason)
        if level == DECISION_RETRAIN:
            decision = DECISION_RETRAIN
        elif level == DECISION_WATCH and decision == DECISION_NONE:
            decision = DECISION_WATCH

    for name, psi in feature_psi.items():
        if psi >= thresholds.psi_retrain:
            escalate(DECISION_RETRAIN, f"PSI[{name}]={psi:.3f} >= {thresholds.psi_retrain}")
        elif psi >= thresholds.psi_watch:
            escalate(DECISION_WATCH, f"PSI[{name}]={psi:.3f} >= {thresholds.psi_watch}")

    if outlier_rate >= thresholds.outlier_retrain:
        escalate(
            DECISION_RETRAIN,
            f"outlier_rate={outlier_rate:.3f} >= {thresholds.outlier_retrain}",
        )
    elif outlier_rate >= thresholds.outlier_watch:
        escalate(
            DECISION_WATCH,
            f"outlier_rate={outlier_rate:.3f} >= {thresholds.outlier_watch}",
        )

    if recon_ratio is not None:
        if recon_ratio >= thresholds.recon_retrain_ratio:
            escalate(
                DECISION_RETRAIN,
                f"recon_ratio={recon_ratio:.3f} >= {thresholds.recon_retrain_ratio}",
            )
        elif recon_ratio >= thresholds.recon_watch_ratio:
            escalate(
                DECISION_WATCH,
                f"recon_ratio={recon_ratio:.3f} >= {thresholds.recon_watch_ratio}",
            )

    return DriftReport(
        decision=decision,
        reasons=reasons,
        max_psi=max(feature_psi.values(), default=0.0),
        feature_psi=feature_psi,
        outlier_rate=round(outlier_rate, 6),
        outlier_threshold=round(outlier_threshold, 6),
        median_mahalanobis=round(median_distance, 6),
        recon_mae_reference=(
            round(recon_mae_reference, 6) if recon_mae_reference is not None else None
        ),
        recon_mae_current=round(recon_mae_current, 6) if recon_mae_current is not None else None,
        recon_ratio=round(recon_ratio, 6) if recon_ratio is not None else None,
        sample_sizes={"reference": int(ref.shape[0]), "current": int(cur.shape[0])},
        neural_available=recon_ratio is not None,
    )
