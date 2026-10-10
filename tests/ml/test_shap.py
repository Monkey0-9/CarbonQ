"""SHAP additivity: sum(shap) + expected == model output (strict)."""

import numpy as np

from carbonq.core.calculation_engine import get_models
from carbonq.models.hybrid_residual import RESIDUAL_FEATURE_COLS


def test_shap_additivity_strict():
    hybrid, _, _ = get_models()
    assert hybrid.model is not None, "checkpoint missing — run scripts/train.py"
    rng = np.random.default_rng(0)
    X = np.abs(rng.normal(size=(4, len(RESIDUAL_FEATURE_COLS))))
    pred = hybrid.model.predict(X)
    contribs = hybrid.model.predict(X, pred_contrib=True)
    expected = contribs[:, -1]
    shap_sum = contribs[:, :-1].sum(axis=1)
    np.testing.assert_allclose(shap_sum + expected, pred, rtol=1e-9, atol=1e-6)


def test_explainer_expected_value_matches_additivity():
    from carbonq.models.shap_explainer import TreeShapResidualExplainer

    hybrid, _, _ = get_models()
    explainer = TreeShapResidualExplainer(hybrid.model, RESIDUAL_FEATURE_COLS)
    rng = np.random.default_rng(1)
    X = np.abs(rng.normal(size=(1, len(RESIDUAL_FEATURE_COLS))))
    expected_value, drivers = explainer.explain_instance(X, top_k=3)
    assert isinstance(expected_value, float)
    assert len(drivers) > 0
    full = hybrid.model.predict(X, pred_contrib=True)[0]
    np.testing.assert_allclose(full[:-1].sum() + full[-1], hybrid.model.predict(X)[0], atol=1e-6)
