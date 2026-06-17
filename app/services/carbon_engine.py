"""
Carbon Footprint Calculation Engine.

Design principle: every gram of CO2e in this app is computed by pure,
deterministic, unit-tested functions below — never by an LLM. Gemini is
used elsewhere ONLY to narrate numbers this engine already produced.
This keeps the app's core numbers auditable, reproducible, and testable,
while still using AI for what it's good at: personalized language.
"""
from __future__ import annotations

from app.config import EMISSION_FACTORS


def calculate_co2e(category: str, subtype: str, amount: float) -> float:
    """
    Computes kg CO2e for a single logged activity.

    Raises ValueError if category/subtype is not recognised — this is a
    deliberate fail-loud choice: silently returning 0 for an unknown
    activity would corrupt a user's footprint total without any signal.
    """
    try:
        factor = EMISSION_FACTORS[category][subtype]
    except KeyError as exc:
        raise ValueError(
            f"Unknown category/subtype combination: {category}/{subtype}"
        ) from exc
    return round(amount * factor, 4)


def aggregate_by_category(entries: list[dict]) -> dict[str, float]:
    """Sums co2e_kg across entries, grouped by top-level category."""
    totals: dict[str, float] = {}
    for e in entries:
        totals[e["category"]] = totals.get(e["category"], 0.0) + e["co2e_kg"]
    return {k: round(v, 2) for k, v in totals.items()}


def total_footprint(entries: list[dict]) -> float:
    """Sums co2e_kg across all entries. Returns 0.0 for an empty list —
    never raises, since 'no data yet' is a valid, common state."""
    return round(sum(e["co2e_kg"] for e in entries), 2)


def simulate_change(
    category: str, subtype: str, current_amount: float, new_amount: float
) -> dict:
    """
    Computes the CO2e delta of swapping one activity amount for another
    of the SAME category/subtype (e.g. driving 50km/week -> 10km/week).
    Powers the /simulate 'what-if' endpoint — pure math, no AI.
    """
    current_co2e = calculate_co2e(category, subtype, current_amount)
    new_co2e = calculate_co2e(category, subtype, new_amount)
    saved = round(current_co2e - new_co2e, 4)
    pct_change = round((saved / current_co2e) * 100, 1) if current_co2e else 0.0
    return {
        "current_co2e_kg": current_co2e,
        "new_co2e_kg": new_co2e,
        "saved_co2e_kg": saved,
        "percent_reduction": pct_change,
    }


def rank_categories_by_impact(totals: dict[str, float]) -> list[str]:
    """Returns category names sorted highest-impact first. Used to decide
    which categories to prioritise in tips and insights."""
    return sorted(totals, key=totals.get, reverse=True)
