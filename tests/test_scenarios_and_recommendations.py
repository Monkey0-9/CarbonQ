"""
Unit & Integration Tests: Scenarios & Decarbonization Recommendations
Tests counterfactual what-if, multi-sector compound interventions, and Pareto-ranked recommendations.
"""

from fastapi.testclient import TestClient

from carbonq.api.main import app

client = TestClient(app)


def test_what_if_counterfactual_flow():
    payload = {
        "baseline_co2e": 10.0,
        "modifications": [
            {
                "original_category": "transport",
                "original_type": "car_petrol_compact",
                "target_type": "metro_rail",
                "quantity": 25.0,
                "unit": "km",
            }
        ],
    }
    response = client.post("/api/v1/scenarios/what-if", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["current_emissions_kg"] == 10.0
    assert data["scenario_emissions_kg"] < 10.0
    assert data["absolute_reduction_kg"] > 0.0
    assert len(data["factor_provenance_citations"]) == 1
    assert "ARAI" in data["factor_provenance_citations"][0]


def test_compound_interventions_multi_sector():
    payload = {
        "baseline_co2e": 15.0,
        "interventions": [
            {
                "intervention_name": "EV Commute Shift",
                "category": "transport",
                "original_type": "car_petrol_compact",
                "target_type": "metro_rail",
                "quantity": 30.0,
                "unit": "km",
            },
            {
                "intervention_name": "Rooftop Solar Shift",
                "category": "electricity",
                "original_type": "grid_power_net",
                "target_type": "solar_rooftop_offset",
                "quantity": 10.0,
                "unit": "kWh",
            },
        ],
    }
    response = client.post("/api/v1/scenarios/compound-interventions", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["initial_emissions_kg"] == 15.0
    assert data["compound_emissions_kg"] < 15.0
    assert data["total_reduction_kg"] > 0.0
    assert data["annualized_reduction_kg"] > 0.0
    assert len(data["interventions_breakdown"]) == 2
    assert len(data["provenance_citations"]) == 2


def test_actionable_recommendations_pareto_ranking():
    payload = {
        "activities": [
            {
                "category": "transport",
                "activity_type": "car_petrol_compact",
                "quantity": 40.0,
                "unit": "km",
            },
            {
                "category": "electricity",
                "activity_type": "grid_power_net",
                "quantity": 15.0,
                "unit": "kWh",
            },
            {
                "category": "food",
                "activity_type": "diet_non_vegetarian_heavy",
                "quantity": 1.0,
                "unit": "day",
            },
            {
                "category": "waste",
                "activity_type": "waste_landfill_mixed",
                "quantity": 2.0,
                "unit": "kg",
            },
        ]
    }
    response = client.post("/api/v1/scenarios/recommendations", json=payload)
    assert response.status_code == 200
    data = response.json()
    assert data["current_daily_co2e"] > 0.0
    assert data["current_annual_co2e"] > 0.0
    recs = data["recommendations"]
    assert len(recs) >= 3

    # Check Pareto sorting
    scores = [r["pareto_score"] for r in recs]
    assert scores == sorted(scores, reverse=True)

    # Check that provenance citation is included
    for r in recs:
        assert len(r["provenance_citation"]) > 0
        assert r["daily_reduction_kg"] > 0.0
        assert r["annual_reduction_kg"] == round(r["daily_reduction_kg"] * 365.0, 2)


def test_recommendations_fail_closed_on_empty():
    response = client.post("/api/v1/scenarios/recommendations", json={"activities": []})
    assert response.status_code == 422


import pytest


@pytest.mark.parametrize("target_type", ["metro", "ev2w", "bus", "active"])
def test_what_if_accepts_dashboard_aliases(target_type: str):
    """Regression: the dashboard's shorthand target types must resolve, never 500."""
    response = client.post(
        "/api/v1/scenarios/what-if",
        json={
            "baseline_co2e": 10.0,
            "modifications": [
                {
                    "original_category": "transport",
                    "original_type": "car_petrol_compact",
                    "target_type": target_type,
                    "quantity": 25.0,
                    "unit": "km",
                }
            ],
        },
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["scenario_emissions_kg"] <= 10.0
    assert len(data["factor_provenance_citations"]) == 1


def test_what_if_unknown_target_is_422_not_500():
    response = client.post(
        "/api/v1/scenarios/what-if",
        json={
            "baseline_co2e": 10.0,
            "modifications": [
                {
                    "original_category": "transport",
                    "original_type": "car_petrol_compact",
                    "target_type": "hyperloop_not_registered",
                    "quantity": 25.0,
                    "unit": "km",
                }
            ],
        },
    )
    assert response.status_code == 422
