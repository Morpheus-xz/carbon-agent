"""Pydantic validation tests — input safety at the model layer."""
import pytest
from pydantic import ValidationError

from app.models import EntryInput, GoalInput, SimulateRequest


def test_entry_input_rejects_unknown_subtype_for_category():
    with pytest.raises(ValidationError):
        EntryInput(category="transport", subtype="rocket_km", amount=10)


def test_entry_input_accepts_valid():
    e = EntryInput(category="transport", subtype="car_petrol_km", amount=10)
    assert e.amount == 10


def test_entry_input_rejects_zero_amount():
    with pytest.raises(ValidationError):
        EntryInput(category="transport", subtype="car_petrol_km", amount=0)


def test_entry_input_rejects_note_too_long():
    with pytest.raises(ValidationError):
        EntryInput(
            category="transport",
            subtype="car_petrol_km",
            amount=10,
            note="x" * 201,
        )


def test_goal_input_rejects_negative_target():
    with pytest.raises(ValidationError):
        GoalInput(target_kg_co2e_per_month=-100)


def test_simulate_request_rejects_unknown_subtype():
    with pytest.raises(ValidationError):
        SimulateRequest(
            category="food",
            subtype="not_a_diet",
            current_amount=1,
            new_amount=2,
        )
