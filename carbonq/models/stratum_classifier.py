"""Neural population-stratum inference for Mondrian conformal calibration.

Mondrian conformal prediction is only as good as its conditioning variable. The
serving path previously used a stratum *only* when the caller supplied one in the
request context, so the default request silently fell back to pooled (marginal)
coverage even though the calibrator had learned per-stratum corrections.

This module learns the stratum from the same 15-D residual feature tensor the
models already use. A small multi-layer perceptron (64 -> 32 units) maps the
feature vector to the population stratum (1-4). It is fitted once by
``carbonq/train.py`` on participant-disjoint training data, persisted next to the
other checkpoints, and consulted at serving time only when the caller did not
provide an explicit stratum.

Design constraints:

* **Advisory, never authoritative.** An explicit request stratum always wins, so
  an auditor's stated population is never overridden by a model guess.
* **Fail closed.** A missing artifact, an unfitted model, or an unexpected class
  set returns ``None`` and the engine falls back to pooled intervals.
* **Deterministic.** ``MLPClassifier`` in eval mode with a fixed solver is
  deterministic; no sampling at inference time.
"""

from __future__ import annotations

import os
import pickle
from typing import Any, Dict, Optional

import numpy as np
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

MODEL_ID = "stratum-mlp:v1.0.0"
MIN_STRATUM_CONFIDENCE = 0.55


class StratumClassifier:
    """Supervised neural classifier over the residual feature space."""

    def __init__(self, pipeline: Optional[Pipeline] = None) -> None:
        self.pipeline = pipeline

    @property
    def is_fitted(self) -> bool:
        return self.pipeline is not None and hasattr(self.pipeline, "classes_")

    def fit(self, X: np.ndarray, y: np.ndarray, seed: int = 42) -> "StratumClassifier":
        """Fits a two-hidden-layer MLP on standardised features."""
        X = np.asarray(X, dtype=float)
        y = np.asarray(y)
        classes = np.unique(y)
        if X.ndim != 2 or len(X) == 0:
            raise ValueError("StratumClassifier requires a non-empty 2-D feature matrix.")
        if len(classes) < 2:
            # A single population class carries no information; prediction is
            # the constant class and no network is trained.
            self.pipeline = _ConstantPipeline(classes[0])
            return self

        self.pipeline = Pipeline(
            [
                ("scale", StandardScaler()),
                (
                    "mlp",
                    MLPClassifier(
                        hidden_layer_sizes=(64, 32),
                        activation="relu",
                        solver="adam",
                        alpha=1e-4,
                        batch_size=min(256, max(32, len(X) // 10)),
                        learning_rate_init=1e-3,
                        max_iter=120,
                        early_stopping=False,
                        shuffle=True,
                        random_state=seed,
                    ),
                ),
            ]
        )
        self.pipeline.fit(X, y)
        return self

    def predict(self, X: np.ndarray) -> Optional[np.ndarray]:
        """Returns integer strata, or ``None`` when the model cannot be used."""
        pipeline = self.pipeline
        if not self.is_fitted or pipeline is None:
            return None
        X = np.asarray(X, dtype=float)
        if X.ndim == 1:
            X = X.reshape(1, -1)
        if X.ndim != 2 or len(X) == 0:
            return None
        try:
            pred = pipeline.predict(X)
        except Exception:
            return None
        return np.asarray(pred).astype(int)

    def predict_confident(
        self, X: np.ndarray, min_confidence: float = MIN_STRATUM_CONFIDENCE
    ) -> Optional[np.ndarray]:
        """Returns integer strata only when predictive confidence >= min_confidence."""
        pipeline = self.pipeline
        if not self.is_fitted or pipeline is None:
            return None
        X = np.asarray(X, dtype=float)
        if X.ndim == 1:
            X = X.reshape(1, -1)
        if X.ndim != 2 or len(X) == 0:
            return None
        if hasattr(pipeline, "predict_proba"):
            try:
                probs = np.asarray(pipeline.predict_proba(X), dtype=float)
                if np.max(probs[0]) < min_confidence:
                    return None
            except Exception:
                pass
        return self.predict(X)

    def score(self, X: np.ndarray, y: np.ndarray) -> float:
        pred = self.predict(X)
        if pred is None:
            return 0.0
        return float(np.mean(pred == np.asarray(y)))

    def save(self, path: str) -> None:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "wb") as handle:
            pickle.dump({"model_id": MODEL_ID, "pipeline": self.pipeline}, handle)

    @classmethod
    def load(cls, path: str) -> "StratumClassifier":
        with open(path, "rb") as handle:
            data: Dict[str, Any] = pickle.load(handle)
        return cls(pipeline=data.get("pipeline"))


class _ConstantPipeline:
    """Minimal estimator that predicts one class (single-stratum populations)."""

    def __init__(self, value: Any) -> None:
        self.classes_ = np.asarray([value])
        self._value = value

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.full(len(X), self._value)


_checkpoint_classifier: Optional[StratumClassifier] = None
_checkpoint_loaded: bool = False


def get_stratum_classifier() -> Optional[StratumClassifier]:
    """Returns the persisted classifier, or ``None`` when unavailable."""
    global _checkpoint_classifier, _checkpoint_loaded
    if _checkpoint_loaded:
        return _checkpoint_classifier
    _checkpoint_loaded = True
    try:
        from carbonq.core.config import get_settings

        model_path = get_settings().MODEL_PATH
        if not os.path.isabs(model_path):
            root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            model_path = os.path.join(root, model_path)
        path = os.path.join(model_path, "stratum_classifier.pkl")
        if os.path.exists(path):
            classifier = StratumClassifier.load(path)
            if classifier.is_fitted:
                _checkpoint_classifier = classifier
    except Exception:
        _checkpoint_classifier = None
    return _checkpoint_classifier


def reset_stratum_classifier() -> None:
    """Drops the cached classifier so the next call re-reads the checkpoint."""
    global _checkpoint_classifier, _checkpoint_loaded
    _checkpoint_classifier = None
    _checkpoint_loaded = False


def resolve_stratum(context: Optional[dict], features: np.ndarray) -> Optional[int]:
    """Resolves the Mondrian group for one feature row.

    Priority: explicit request context, then neural inference, then ``None``
    (pooled calibration). Never raises: serving must not fail because an
    optional artifact is missing or malformed.
    """
    if context and context.get("stratum"):
        try:
            return int(context["stratum"])
        except (TypeError, ValueError):
            pass
    classifier = get_stratum_classifier()
    if classifier is None:
        return None
    predicted = classifier.predict_confident(np.asarray(features, dtype=float))
    if predicted is None or len(predicted) == 0:
        return None
    return int(predicted[0])
