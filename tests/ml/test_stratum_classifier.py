"""Tests for neural stratum inference used to condition Mondrian intervals."""

from __future__ import annotations

import numpy as np

import carbonq.models.stratum_classifier as sc


def _blobs(n_per_class: int = 150, seed: int = 7):
    rng = np.random.RandomState(seed)
    X, y = [], []
    for stratum in (1, 2, 3, 4):
        X.append(rng.normal(loc=stratum * 2.5, scale=0.5, size=(n_per_class, 15)))
        y.append(np.full(n_per_class, stratum))
    return np.vstack(X), np.hstack(y)


def test_mlp_learns_separable_strata():
    X, y = _blobs()
    clf = sc.StratumClassifier().fit(X, y)
    assert clf.is_fitted
    pred = clf.predict(X)
    assert pred is not None
    assert pred.shape == (len(X),)
    assert np.issubdtype(pred.dtype, np.integer)
    assert clf.score(X, y) > 0.95


def test_save_load_roundtrip_preserves_predictions(tmp_path):
    X, y = _blobs()
    clf = sc.StratumClassifier().fit(X, y)
    path = tmp_path / "stratum_classifier.pkl"
    clf.save(str(path))

    loaded = sc.StratumClassifier.load(str(path))
    assert loaded.is_fitted
    np.testing.assert_array_equal(clf.predict(X), loaded.predict(X))


def test_single_class_falls_back_to_constant():
    X = np.zeros((40, 15))
    y = np.full(40, 3)
    clf = sc.StratumClassifier().fit(X, y)
    pred = clf.predict(X)
    assert pred is not None
    assert np.all(pred == 3)


def test_unfitted_classifier_returns_none():
    clf = sc.StratumClassifier()
    assert clf.predict(np.zeros((2, 15))) is None


def test_resolve_stratum_prefers_explicit_context(monkeypatch):
    X, y = _blobs()
    clf = sc.StratumClassifier().fit(X, y)
    monkeypatch.setattr(sc, "get_stratum_classifier", lambda: clf)

    assert sc.resolve_stratum({"stratum": 2}, X[:1]) == 2


def test_resolve_stratum_uses_neural_prediction(monkeypatch):
    X, y = _blobs()
    clf = sc.StratumClassifier().fit(X, y)
    monkeypatch.setattr(sc, "get_stratum_classifier", lambda: clf)

    row = X[:1]
    expected = int(clf.predict(row)[0])
    assert sc.resolve_stratum(None, row) == expected


def test_resolve_stratum_without_artifact_falls_back_to_pooled(monkeypatch):
    monkeypatch.setattr(sc, "get_stratum_classifier", lambda: None)
    assert sc.resolve_stratum(None, np.zeros((1, 15))) is None
    assert sc.resolve_stratum({"stratum": None}, np.zeros((1, 15))) is None
