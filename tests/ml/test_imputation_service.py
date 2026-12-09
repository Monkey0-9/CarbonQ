"""Neural data-completeness inference: correctness, safety, and determinism.

These tests pin the production guarantees of the live autoencoder path:

* the advisory block never contaminates an audited footprint;
* an absent/corrupt checkpoint fails closed instead of guessing;
* out-of-distribution input suppresses estimation;
* identical input replays bit-identically.
"""

import numpy as np
import pytest

from carbonq.core.calculation_engine import ACTIVITY_CHANNELS, run_calculation
from carbonq.models.carbon_autoencoder import ACTIVITY_COLS, CarbonImputer
from carbonq.models.imputation_service import (
    CHANNELS,
    NeuralCompletenessAnalyzer,
    reset_completeness_analyzer,
)

ACTIVITIES = [
    {
        "category": "transport",
        "activity_type": "car_petrol_compact",
        "raw_quantity": 12,
        "raw_unit": "km",
    },
    {
        "category": "electricity",
        "activity_type": "grid_power_net",
        "raw_quantity": 3.5,
        "raw_unit": "kWh",
    },
]
CONTEXT = {"ambient_temp_c": 31.0, "congestion_index": 1.4}


@pytest.fixture(autouse=True)
def _clean_analyzer_cache():
    reset_completeness_analyzer()
    yield
    reset_completeness_analyzer()


def test_channel_order_matches_feature_vector():
    """The completeness channel order must match the autoencoder input columns."""
    assert ACTIVITY_CHANNELS == tuple(ACTIVITY_COLS)
    assert tuple(spec.name for spec in CHANNELS) == tuple(ACTIVITY_COLS)


def test_full_coverage_reports_no_reconstruction():
    analyzer = NeuralCompletenessAnalyzer()
    report = analyzer.analyze({spec.name: 1.0 for spec in CHANNELS})

    # Availability (not usage) is what the field reports, so a receipt is
    # stable regardless of process warm-up order.
    assert report.model_loaded is True
    assert report.channels_not_reported == ()
    assert report.coverage_pct == 100.0
    assert report.estimated_unreported_kg_co2e == 0.0
    assert report.reconstructions == ()
    assert report.suppression_reason is None


def test_partial_coverage_reconstructs_every_missing_channel():
    analyzer = NeuralCompletenessAnalyzer()
    report = analyzer.analyze({"km_car": 12.0, "kwh_elec": 3.5})

    assert report.model_loaded is True
    assert report.coverage_pct == pytest.approx(100.0 * 2 / 6, abs=1e-2)
    assert set(report.channels_not_reported) == {
        "km_metro",
        "km_2w",
        "food_co2e",
        "waste_kg",
    }
    assert len(report.reconstructions) == 4
    assert report.suppression_reason is None

    for item in report.reconstructions:
        assert item.reconstructed_quantity >= 0.0
        assert item.kg_co2e == pytest.approx(
            item.reconstructed_quantity * item.ef_kg_per_unit, abs=1e-3
        )

    total = round(sum(item.kg_co2e for item in report.reconstructions), 4)
    assert report.estimated_unreported_kg_co2e == pytest.approx(total, abs=1e-3)


def test_analysis_is_bit_identical_across_calls():
    analyzer = NeuralCompletenessAnalyzer()
    reported = {"km_car": 12.0}
    assert analyzer.analyze(reported) == analyzer.analyze(reported)


def test_missing_checkpoint_fails_closed(tmp_path):
    analyzer = NeuralCompletenessAnalyzer(checkpoint_path=str(tmp_path / "absent.pt"))
    report = analyzer.analyze({"km_car": 12.0})

    assert report.model_loaded is False
    assert report.suppression_reason == "checkpoint_unavailable"
    assert report.estimated_unreported_kg_co2e == 0.0
    assert report.reconstructions == ()


def test_corrupt_checkpoint_fails_closed(tmp_path):
    bogus = tmp_path / "corrupt.pt"
    bogus.write_bytes(b"not-a-torch-checkpoint")
    report = NeuralCompletenessAnalyzer(checkpoint_path=str(bogus)).analyze({"km_car": 1.0})

    assert report.model_loaded is False
    assert report.suppression_reason == "checkpoint_unavailable"
    assert report.estimated_unreported_kg_co2e == 0.0


def test_far_ood_suppresses_estimation():
    report = NeuralCompletenessAnalyzer().analyze({"km_car": 12.0}, ood_status="FAR_OOD")

    assert report.model_loaded is True
    assert report.suppression_reason == "far_ood_input_suppressed"
    assert report.estimated_unreported_kg_co2e == 0.0


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), -5.0, None, "n/a"])
def test_malformed_values_are_treated_as_unreported(bad_value):
    """Bad quantities must degrade to 'unreported', never crash the pipeline."""
    report = NeuralCompletenessAnalyzer().analyze({"km_car": bad_value, "kwh_elec": 2.0})

    assert "km_car" in report.channels_not_reported
    assert "kwh_elec" in report.channels_reported


def test_unknown_channels_are_ignored():
    report = NeuralCompletenessAnalyzer().analyze({"not_a_channel": 99.0})

    assert report.channels_reported == ()
    assert report.coverage_pct == 0.0


def test_untrained_imputer_refuses_to_impute():
    """A randomly-initialised network must never fabricate a reconstruction."""
    imputer = CarbonImputer(device="cpu")
    assert imputer.fitted is False
    with pytest.raises(RuntimeError, match="not fitted"):
        imputer.impute(np.array([[1.0, np.nan, 2.0, np.nan, np.nan, np.nan]]))


def test_load_of_absent_checkpoint_is_not_fitted():
    imputer = CarbonImputer.load("data/checkpoints/__does_not_exist__.pt")
    assert imputer.fitted is False


def test_completeness_never_alters_audited_totals(monkeypatch):
    """The advisory block must not move baseline or final footprint by even 1e-9."""
    baseline_run = run_calculation(
        user_id="u-completeness",
        calculation_date="2026-12-08",
        activities=ACTIVITIES,
        context=CONTEXT,
    )

    # Disable neural estimation entirely; audited numbers must be identical.
    monkeypatch.setattr(
        "carbonq.models.imputation_service.get_completeness_analyzer",
        lambda: NeuralCompletenessAnalyzer(checkpoint_path="__absent__.pt"),
    )
    suppressed_run = run_calculation(
        user_id="u-completeness",
        calculation_date="2026-12-08",
        activities=ACTIVITIES,
        context=CONTEXT,
    )

    assert suppressed_run["contract"].data_completeness.model_loaded is False
    assert (
        suppressed_run["contract"].metrics.baseline_co2e
        == baseline_run["contract"].metrics.baseline_co2e
    )
    assert (
        suppressed_run["contract"].metrics.final_hybrid_co2e
        == baseline_run["contract"].metrics.final_hybrid_co2e
    )


def test_contract_exposes_advisory_completeness():
    result = run_calculation(
        user_id="u-contract",
        calculation_date="2026-12-08",
        activities=ACTIVITIES,
        context=CONTEXT,
    )
    contract = result["contract"]
    block = contract.data_completeness

    assert block is not None
    assert block.channels_reported == ["km_car", "kwh_elec"]
    assert block.advisory_notice
    assert block.estimated_unreported_kg_co2e >= 0.0
    # The category breakdown must still sum to the baseline alone: advisory kg
    # is never folded into any audited component.
    assert sum(c.co2e for c in contract.category_breakdown.values()) == pytest.approx(
        contract.metrics.baseline_co2e, abs=1e-6
    )
    # Serialises cleanly (receipts persist the full contract).
    assert "data_completeness" in contract.model_dump()
