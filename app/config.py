"""
Central configuration — the single source of truth for EcoTrack.

Every constant, emission factor, benchmark, and tunable setting lives here.
No other module is allowed to hardcode an emission factor, a label, a model
name, or a limit: they import from this file. This makes the app auditable
(all the "magic numbers" are in one reviewable place) and trivial to retune.
"""
from __future__ import annotations

# Load a local .env for development (no-op in production, where Vercel/Cloud Run
# inject env vars directly). Guarded so the app still runs if python-dotenv
# isn't installed.
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

# ---------------------------------------------------------------------------
# Emission factors — kg CO2e per unit of activity.
#
# These are *illustrative, publicly-sourced global averages* (vehicle tailpipe
# + upstream, grid electricity, dietary, and waste figures). They are NOT
# region-calibrated. A production deployment would let users pick their
# country/grid mix for precise factors. This assumption is documented in the
# README. Units are encoded in each subtype key (e.g. "_km", "_kwh", "_kg",
# "_day") so the engine never has to guess what `amount` means.
# ---------------------------------------------------------------------------
EMISSION_FACTORS: dict[str, dict[str, float]] = {
    "transport": {
        "car_petrol_km": 0.192,
        "car_diesel_km": 0.171,
        "car_electric_km": 0.053,
        "motorcycle_km": 0.103,
        "bus_km": 0.105,
        "train_km": 0.041,
        "flight_short_haul_km": 0.255,
        "flight_long_haul_km": 0.150,
        "cycling_walking_km": 0.0,
    },
    "energy": {
        "electricity_kwh": 0.475,
        "natural_gas_kwh": 0.182,
        "lpg_kg": 2.983,
    },
    "food": {
        "diet_meat_heavy_day": 7.19,
        "diet_average_day": 4.67,
        "diet_vegetarian_day": 3.81,
        "diet_vegan_day": 2.89,
    },
    "waste": {
        "landfill_kg": 0.58,
        "recycled_kg": 0.21,
        "composted_kg": 0.05,
    },
}

# Human-friendly category labels (used by the entry form + dashboard).
CATEGORY_LABELS: dict[str, str] = {
    "transport": "🚗 Transport",
    "energy": "⚡ Home Energy",
    "food": "🍽️ Food & Diet",
    "waste": "🗑️ Waste",
}

# Short educational descriptions powering the UNDERSTAND surface — what
# actually drives emissions in each category.
CATEGORY_DESCRIPTIONS: dict[str, str] = {
    "transport": (
        "Tailpipe and upstream fuel emissions from how you move. Mode matters "
        "most: a train trip emits ~5x less per km than a petrol car."
    ),
    "energy": (
        "Emissions from electricity, gas and LPG used at home. Driven by your "
        "grid's fuel mix and total consumption."
    ),
    "food": (
        "Lifecycle emissions of your diet. Animal products — especially red "
        "meat — dominate; plant-forward days cut this sharply."
    ),
    "waste": (
        "Emissions from how waste is handled. Landfill releases methane; "
        "recycling and composting are far lower-impact."
    ),
}

# National/global average ANNUAL footprints (kg CO2e/year) — illustrative
# reference points for the /benchmark "UNDERSTAND" endpoint.
BENCHMARKS: dict[str, float] = {
    "global_average": 4800.0,
    "paris_agreement_target_2030": 2300.0,
    "sustainable_target": 2000.0,
}

# ---------------------------------------------------------------------------
# Application settings — one source of truth, no hardcoded values elsewhere.
# ---------------------------------------------------------------------------
APP_NAME: str = "EcoTrack — Carbon Footprint Guide"
VERSION: str = "1.0.0"
GEMINI_MODEL: str = "gemini-2.5-flash"
MAX_RETRIES: int = 3
MAX_AMOUNT: float = 100000.0          # sanity ceiling on any single entry amount
MAX_HISTORY_DAYS: int = 365
INSIGHT_CACHE_TTL_SECONDS: int = 3600  # don't regenerate insights every page load
