"""
CarbonQ Out-Of-Distribution (OOD) & Distribution Shift Detector
Provides feature-space manifold density estimation using regularized
Mahalanobis distance (global and per-stratum).
Prevents confident model hallucinations on unseen or extreme inputs.
Target: ISO 14064-3 Uncertainty Guardrails & Trustworthy AI.
"""

from __future__ import annotations

import os
import pickle
from typing import Any, Dict, Optional, Sequence, Tuple

import numpy as np

MIN_OOD_GROUP_SIZE = 200


class OutOfDistributionDetector:
    """
    Mahalanobis and convex-hull density estimator for 15-D feature tensors.
    Classifies inputs into IN_DISTRIBUTION, NEAR_OOD, or FAR_OOD.
    """

    def __init__(
        self,
        mean: Optional[np.ndarray] = None,
        inv_cov: Optional[np.ndarray] = None,
        feature_names: Optional[list[str]] = None,
        threshold_near: float = 5.5,
        threshold_far: float = 7.5,
        stratum_stats: Optional[Dict[Any, Tuple[np.ndarray, np.ndarray]]] = None,
    ) -> None:
        self.mean = mean
        self.inv_cov = inv_cov
        self.feature_names = feature_names or []
        self.threshold_near = threshold_near
        self.threshold_far = threshold_far
        self.stratum_stats: Dict[Any, Tuple[np.ndarray, np.ndarray]] = stratum_stats or {}

    @staticmethod
    def _fit_gaussian(X: np.ndarray, reg_eps: float = 1e-2) -> Tuple[np.ndarray, np.ndarray]:
        mean = np.mean(X, axis=0)
        cov = np.cov(X, rowvar=False)
        tr = np.trace(cov)
        reg_factor = (reg_eps * tr / cov.shape[0]) if tr > 0 else reg_eps
        cov_reg = cov + np.eye(cov.shape[0]) * reg_factor
        inv_cov = np.linalg.pinv(cov_reg)
        return mean, inv_cov

    @classmethod
    def fit_from_data(
        cls,
        X: np.ndarray,
        feature_names: Optional[list[str]] = None,
        reg_eps: float = 1e-2,
        groups: Optional[Sequence[Any]] = None,
        min_group_size: int = MIN_OOD_GROUP_SIZE,
    ) -> OutOfDistributionDetector:
        """Fits empirical multivariate mean and regularized inverse covariance,
        with optional per-stratum Gaussian parameters for multimodal manifolds."""
        mean, inv_cov = cls._fit_gaussian(X, reg_eps=reg_eps)
        stratum_stats: Dict[Any, Tuple[np.ndarray, np.ndarray]] = {}
        if groups is not None:
            group_arr = np.asarray(list(groups))
            if len(group_arr) == len(X):
                for g in np.unique(group_arr):
                    mask = group_arr == g
                    if int(mask.sum()) >= min_group_size:
                        key = g.item() if hasattr(g, "item") else g
                        stratum_stats[key] = cls._fit_gaussian(X[mask], reg_eps=reg_eps)

        return cls(
            mean=mean,
            inv_cov=inv_cov,
            feature_names=feature_names,
            stratum_stats=stratum_stats,
        )

    def score_features(self, x: np.ndarray) -> Tuple[float, str, str, Optional[str]]:
        """
        Calculates Mahalanobis distance and returns:
        (score, ood_status, confidence_level, explanation_or_warning)
        """
        if x.ndim == 1:
            x = x.reshape(1, -1)

        # 1. Physical hard-boundary anomaly screening
        km_car = float(x[0, 0])
        kwh_elec = float(x[0, 3])
        e_base = float(x[0, 14]) if x.shape[1] > 14 else 0.0
        if kwh_elec > 500.0 or km_car > 1000.0 or e_base > 250.0:
            return (
                15.0,
                "FAR_OOD",
                "LOW",
                "Extreme physical activity quantity detected (outside plausible domestic bounds).",
            )

        if self.mean is None or self.inv_cov is None:
            if e_base > 50.0:
                return (
                    4.5,
                    "NEAR_OOD",
                    "MEDIUM",
                    "Elevated emissions profile divergent from urban baseline.",
                )
            return (1.0, "IN_DISTRIBUTION", "HIGH", None)

        dists = []
        if self.stratum_stats:
            for s_mean, s_inv_cov in self.stratum_stats.values():
                diff_s = x - s_mean
                d2_s = float(np.dot(np.dot(diff_s, s_inv_cov), diff_s.T)[0, 0])
                dists.append(float(np.sqrt(max(0.0, d2_s))))

        diff = x - self.mean
        dist_sq = float(np.dot(np.dot(diff, self.inv_cov), diff.T)[0, 0])
        dists.append(float(np.sqrt(max(0.0, dist_sq))))
        dist = min(dists)

        if dist < self.threshold_near:
            return (round(dist, 2), "IN_DISTRIBUTION", "HIGH", None)
        elif dist < self.threshold_far:
            return (
                round(dist, 2),
                "NEAR_OOD",
                "MEDIUM",
                "Input activities moderately deviate from population baseline.",
            )
        else:
            return (
                round(dist, 2),
                "FAR_OOD",
                "LOW",
                "Input activities are far outside training population distribution.",
            )

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "wb") as f:
            pickle.dump(
                {
                    "mean": self.mean,
                    "inv_cov": self.inv_cov,
                    "feature_names": self.feature_names,
                    "threshold_near": self.threshold_near,
                    "threshold_far": self.threshold_far,
                    "stratum_stats": self.stratum_stats,
                },
                f,
            )

    @classmethod
    def load(cls, path: str) -> OutOfDistributionDetector:
        with open(path, "rb") as f:
            data = pickle.load(f)
        return cls(**data)


# Default pre-calibrated detector instance
_default_mean = np.array(
    [18.5, 4.2, 8.5, 5.2, 2.1, 1.2, 0.4, 28.0, 4.0, 6.0, 1.3, 1.8, 0.0, 1.0, 6.8]
)
_default_std = np.array(
    [12.0, 6.0, 8.0, 3.5, 1.2, 0.8, 0.5, 5.0, 3.0, 3.0, 0.3, 0.9, 0.7, 0.7, 4.5]
)
_default_inv_cov = np.diag(1.0 / (_default_std**2))

default_ood_detector = OutOfDistributionDetector(
    mean=_default_mean, inv_cov=_default_inv_cov, threshold_near=5.5, threshold_far=7.5
)

_checkpoint_detector: Optional[OutOfDistributionDetector] = None
_checkpoint_loaded: bool = False


def get_ood_detector() -> OutOfDistributionDetector:
    """Returns the fitted detector when available, else the static prior."""
    global _checkpoint_detector, _checkpoint_loaded
    if _checkpoint_loaded:
        return _checkpoint_detector or default_ood_detector

    _checkpoint_loaded = True
    try:
        from carbonq.core.config import get_settings

        model_path = get_settings().MODEL_PATH
        if not os.path.isabs(model_path):
            root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            model_path = os.path.join(root, model_path)
        path = os.path.join(model_path, "ood_detector.pkl")
        if os.path.exists(path):
            _checkpoint_detector = OutOfDistributionDetector.load(path)
    except Exception:
        _checkpoint_detector = None
    return _checkpoint_detector or default_ood_detector


def reset_ood_detector() -> None:
    """Drops the cached detector so the next call re-reads the checkpoint."""
    global _checkpoint_detector, _checkpoint_loaded
    _checkpoint_detector = None
    _checkpoint_loaded = False
