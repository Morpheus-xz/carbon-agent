"""
Pydantic models — every request and response shape in one validated place.

Validation here is a first-class security control: positive/bounded amounts,
known-enum categories, server-verified subtypes, and capped string lengths
mean malformed or hostile input is rejected at the edge, before it ever
reaches business logic or storage.
"""
from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator

from app.config import EMISSION_FACTORS, MAX_AMOUNT


class ActivityCategory(str, Enum):
    transport = "transport"
    energy = "energy"
    food = "food"
    waste = "waste"


class EntryInput(BaseModel):
    """One activity the user wants to log."""

    category: ActivityCategory
    subtype: str = Field(..., min_length=1, max_length=64)
    amount: float = Field(..., gt=0, le=MAX_AMOUNT)
    note: Optional[str] = Field(None, max_length=200)

    @field_validator("subtype")
    @classmethod
    def subtype_must_be_known(cls, v: str, info) -> str:
        category = info.data.get("category")
        if category and v not in EMISSION_FACTORS.get(category.value, {}):
            valid = list(EMISSION_FACTORS.get(category.value, {}).keys())
            raise ValueError(f"Unknown subtype '{v}'. Valid options: {valid}")
        return v


class EntryResponse(BaseModel):
    id: str
    category: str
    subtype: str
    amount: float
    co2e_kg: float
    note: Optional[str] = None
    logged_at: str


class SummaryResponse(BaseModel):
    total_co2e_kg: float
    by_category: dict[str, float]
    top_category: Optional[str]
    period_days: int
    benchmark_global_avg_kg: float
    vs_global_avg_pct: Optional[float]


class InsightResponse(BaseModel):
    headline: str
    narrative: str
    top_contributor: Optional[str]
    generated_at: str


class TipItem(BaseModel):
    title: str
    impact_kg_co2e_per_year: float
    effort: str  # "low" | "medium" | "high"
    explanation: str


class TipsResponse(BaseModel):
    tips: list[TipItem]


class SimulateRequest(BaseModel):
    category: ActivityCategory
    subtype: str
    current_amount: float = Field(..., ge=0, le=MAX_AMOUNT)
    new_amount: float = Field(..., ge=0, le=MAX_AMOUNT)

    @field_validator("subtype")
    @classmethod
    def subtype_must_be_known(cls, v: str, info) -> str:
        category = info.data.get("category")
        if category and v not in EMISSION_FACTORS.get(category.value, {}):
            valid = list(EMISSION_FACTORS.get(category.value, {}).keys())
            raise ValueError(f"Unknown subtype '{v}'. Valid options: {valid}")
        return v


class GoalInput(BaseModel):
    target_kg_co2e_per_month: float = Field(..., gt=0, le=MAX_AMOUNT)


class GoalResponse(BaseModel):
    target_kg_co2e_per_month: float
    current_month_kg_co2e: float
    on_track: bool
    progress_pct: float


class CategoryInfo(BaseModel):
    """One row in the UNDERSTAND emission-factor reference."""

    key: str
    label: str
    description: str
    subtypes: dict[str, float]


class BenchmarkResponse(BaseModel):
    global_average: float
    paris_agreement_target_2030: float
    sustainable_target: float


class HealthResponse(BaseModel):
    status: str
    model: str
    version: str
    storage_backend: str
