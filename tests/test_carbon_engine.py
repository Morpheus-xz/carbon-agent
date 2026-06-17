"""Exhaustive tests for the pure, deterministic carbon engine."""
import pytest

from app.config import EMISSION_FACTORS
from app.services import carbon_engine


def test_calculate_co2e_known_activity_correct_value():
    # 100 km petrol car @ 0.192 kg/km = 19.2 kg
    assert carbon_engine.calculate_co2e("transport", "car_petrol_km", 100) == 19.2


def test_calculate_co2e_unknown_category_raises():
    with pytest.raises(ValueError):
        carbon_engine.calculate_co2e("spaceship", "warp_km", 10)


def test_calculate_co2e_unknown_subtype_raises():
    with pytest.raises(ValueError):
        carbon_engine.calculate_co2e("transport", "teleport_km", 10)


def test_calculate_co2e_zero_amount_returns_zero():
    assert carbon_engine.calculate_co2e("transport", "car_petrol_km", 0) == 0.0


def test_calculate_co2e_rounds_to_four_dp():
    val = carbon_engine.calculate_co2e("energy", "electricity_kwh", 3.333333)
    assert val == round(3.333333 * EMISSION_FACTORS["energy"]["electricity_kwh"], 4)


def test_aggregate_by_category_empty_list_returns_empty_dict():
    assert carbon_engine.aggregate_by_category([]) == {}


def test_aggregate_by_category_multiple_entries_same_category_sums():
    entries = [
        {"category": "transport", "co2e_kg": 10.0},
        {"category": "transport", "co2e_kg": 5.0},
        {"category": "food", "co2e_kg": 7.0},
    ]
    out = carbon_engine.aggregate_by_category(entries)
    assert out == {"transport": 15.0, "food": 7.0}


def test_total_footprint_empty_list_returns_zero():
    assert carbon_engine.total_footprint([]) == 0.0


def test_total_footprint_sums_all():
    entries = [{"co2e_kg": 1.5}, {"co2e_kg": 2.25}]
    assert carbon_engine.total_footprint(entries) == 3.75


def test_simulate_change_reduction_positive_savings():
    out = carbon_engine.simulate_change("transport", "car_petrol_km", 50, 10)
    assert out["saved_co2e_kg"] > 0
    assert out["percent_reduction"] == 80.0


def test_simulate_change_increase_negative_savings():
    out = carbon_engine.simulate_change("transport", "car_petrol_km", 10, 50)
    assert out["saved_co2e_kg"] < 0


def test_simulate_change_zero_current_amount_no_division_error():
    out = carbon_engine.simulate_change("transport", "car_petrol_km", 0, 10)
    assert out["percent_reduction"] == 0.0
    assert out["saved_co2e_kg"] < 0


def test_rank_categories_by_impact_orders_descending():
    totals = {"food": 3.0, "transport": 9.0, "waste": 1.0}
    assert carbon_engine.rank_categories_by_impact(totals) == [
        "transport",
        "food",
        "waste",
    ]


def test_rank_categories_by_impact_empty_dict_returns_empty_list():
    assert carbon_engine.rank_categories_by_impact({}) == []
