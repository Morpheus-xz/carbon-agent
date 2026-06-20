"""
EcoTrack — Carbon Footprint Guide — FastAPI Backend v1.0.0
Helps users understand, track, and reduce their carbon footprint
through personalized, AI-narrated insights over deterministic math.

Every route below is tagged with the problem-statement verb it serves:
  understand  → /categories, /benchmark
  track       → /entries (POST/GET/DELETE), /summary
  reduce      → /tips, /simulate, /goals
  personalized-insights → /insights
"""
from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import Cookie, FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import (
    APP_NAME,
    BENCHMARKS,
    CATEGORY_DESCRIPTIONS,
    CATEGORY_LABELS,
    EMISSION_FACTORS,
    GEMINI_MODEL,
    VERSION,
)
from app.models import (
    BenchmarkResponse,
    EntryInput,
    EntryResponse,
    GoalInput,
    GoalResponse,
    HealthResponse,
    InsightResponse,
    SimulateRequest,
    SummaryResponse,
    TipsResponse,
)
from app.prompt import INSIGHTS_PROMPT, TIPS_PROMPT
from app.services import carbon_engine
from app.services.gemini_service import generate_json
from app.services.storage import repository

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title=APP_NAME, version=VERSION)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS: no credentials + no wildcard-with-credentials combo (a common
# misconfiguration). We only need GET/POST/DELETE.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next) -> Response:
    """OWASP security headers on every response."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Strict-Transport-Security"] = (
        "max-age=31536000; includeSubDomains"
    )
    return response


@app.middleware("http")
async def assign_anonymous_uid(request: Request, call_next) -> Response:
    """Assign an anonymous httponly cookie on first visit — continuity
    across visits without collecting any PII.

    The new id is injected into the request's cookie header *before* the
    handler runs, so the very first request already reads (and stores under)
    the same id that gets persisted in the response. Otherwise a first-visit
    POST would write under 'anonymous' but be read back under the new id.
    """
    is_new = "ecotrack_uid" not in request.cookies
    uid = request.cookies.get("ecotrack_uid") or str(uuid.uuid4())
    if is_new:
        headers = MutableHeaders(scope=request.scope)
        existing = headers.get("cookie")
        cookie = f"ecotrack_uid={uid}"
        headers["cookie"] = f"{existing}; {cookie}" if existing else cookie

    response = await call_next(request)

    if is_new:
        response.set_cookie(
            "ecotrack_uid",
            uid,
            max_age=31536000,
            httponly=True,
            samesite="lax",
        )
    return response


# ---------------------------------------------------------------------------
# meta
# ---------------------------------------------------------------------------
@app.get("/health", response_model=HealthResponse, tags=["meta"])
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        model=GEMINI_MODEL,
        version=VERSION,
        storage_backend=type(repository).__name__,
    )


# ---------------------------------------------------------------------------
# UNDERSTAND
# ---------------------------------------------------------------------------
@app.get("/categories", tags=["understand"])
async def get_categories() -> dict:
    """UNDERSTAND: exposes emission factors + labels + explanations for the
    entry form and educates users on what drives each category's footprint.
    Single source of truth shared with the frontend (no duplication)."""
    return {
        "labels": CATEGORY_LABELS,
        "descriptions": CATEGORY_DESCRIPTIONS,
        "factors": EMISSION_FACTORS,
    }


@app.get("/benchmark", response_model=BenchmarkResponse, tags=["understand"])
async def get_benchmark() -> BenchmarkResponse:
    """UNDERSTAND: context for 'is my footprint high or low'."""
    return BenchmarkResponse(**BENCHMARKS)


# ---------------------------------------------------------------------------
# TRACK
# ---------------------------------------------------------------------------
@app.post("/entries", response_model=EntryResponse, tags=["track"])
@limiter.limit("60/minute")
async def add_entry(
    request: Request,
    body: EntryInput,
    uid: str = Cookie(default="anonymous", alias="ecotrack_uid"),
) -> EntryResponse:
    """TRACK: logs one activity, computing CO2e via the deterministic
    carbon_engine — never via Gemini."""
    co2e = carbon_engine.calculate_co2e(
        body.category.value, body.subtype, body.amount
    )
    entry = {
        "category": body.category.value,
        "subtype": body.subtype,
        "amount": body.amount,
        "co2e_kg": co2e,
        "note": body.note,
        "logged_at": datetime.now(timezone.utc).isoformat(),
    }
    saved = await repository.add_entry(uid, entry)
    logger.info(
        "ENTRY | user=%s | category=%s | co2e=%.2f",
        uid,
        body.category.value,
        co2e,
    )
    return EntryResponse(**saved)


@app.get("/entries", response_model=list[EntryResponse], tags=["track"])
async def list_entries(
    uid: str = Cookie(default="anonymous", alias="ecotrack_uid"),
    days: Optional[int] = None,
) -> list[EntryResponse]:
    """TRACK: returns the user's logged activities."""
    entries = await repository.list_entries(uid, since_days=days)
    return [EntryResponse(**e) for e in entries]


@app.delete("/entries/{entry_id}", tags=["track"])
async def delete_entry(
    entry_id: str,
    uid: str = Cookie(default="anonymous", alias="ecotrack_uid"),
) -> dict:
    """TRACK: removes one logged activity."""
    deleted = await repository.delete_entry(uid, entry_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Entry not found")
    return {"deleted": True}


@app.get("/summary", response_model=SummaryResponse, tags=["track"])
async def get_summary(
    uid: str = Cookie(default="anonymous", alias="ecotrack_uid"),
    days: int = 30,
) -> SummaryResponse:
    """TRACK: aggregated footprint over a period, with a global-average
    comparison. Computed entirely by the deterministic engine."""
    entries = await repository.list_entries(uid, since_days=days)
    total = carbon_engine.total_footprint(entries)
    by_cat = carbon_engine.aggregate_by_category(entries)
    ranked = carbon_engine.rank_categories_by_impact(by_cat)
    global_period_avg = round(BENCHMARKS["global_average"] / 365 * days, 1)
    vs_pct = (
        round(((total - global_period_avg) / global_period_avg) * 100, 1)
        if total
        else None
    )
    return SummaryResponse(
        total_co2e_kg=total,
        by_category=by_cat,
        top_category=ranked[0] if ranked else None,
        period_days=days,
        benchmark_global_avg_kg=global_period_avg,
        vs_global_avg_pct=vs_pct,
    )


# ---------------------------------------------------------------------------
# PERSONALIZED INSIGHTS
# ---------------------------------------------------------------------------
@app.get(
    "/insights",
    response_model=InsightResponse,
    tags=["personalized-insights"],
)
async def get_insights(
    uid: str = Cookie(default="anonymous", alias="ecotrack_uid"),
) -> InsightResponse:
    """PERSONALIZED INSIGHTS: Gemini narrates THIS user's real computed
    numbers — grounded, never inventing its own footprint figures."""
    summary = await get_summary(uid=uid)
    if summary.total_co2e_kg == 0:
        return InsightResponse(
            headline="Log your first activity to unlock personalized insights!",
            narrative=(
                "Once you add a few entries, EcoTrack will analyse your "
                "specific habits and highlight where you can make the "
                "biggest impact."
            ),
            top_contributor=None,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )
    prompt = INSIGHTS_PROMPT.format(
        period_days=summary.period_days,
        total_kg=summary.total_co2e_kg,
        by_category=summary.by_category,
        top_category=summary.top_category,
        global_avg=summary.benchmark_global_avg_kg,
        vs_avg_pct=summary.vs_global_avg_pct,
    )
    try:
        data = await generate_json(prompt)
    except Exception as exc:
        logger.error("Insight generation failed: %s", exc)
        raise HTTPException(
            status_code=502, detail=f"AI insight service error: {exc}"
        )
    return InsightResponse(
        headline=data["headline"],
        narrative=data["narrative"],
        top_contributor=summary.top_category,
        generated_at=datetime.now(timezone.utc).isoformat(),
    )


# ---------------------------------------------------------------------------
# REDUCE
# ---------------------------------------------------------------------------
@app.get("/tips", response_model=TipsResponse, tags=["reduce"])
async def get_tips(
    uid: str = Cookie(default="anonymous", alias="ecotrack_uid"),
) -> TipsResponse:
    """REDUCE: ranked, personalized action items targeting the user's
    actual top-emission category."""
    summary = await get_summary(uid=uid)
    ranked = list(summary.by_category.keys())
    ranked.sort(key=lambda c: summary.by_category[c], reverse=True)
    prompt = TIPS_PROMPT.format(
        ranked_categories=ranked or ["transport", "energy", "food", "waste"],
        by_category=summary.by_category,
    )
    try:
        data = await generate_json(prompt)
    except Exception as exc:
        logger.error("Tip generation failed: %s", exc)
        raise HTTPException(
            status_code=502, detail=f"AI tips service error: {exc}"
        )
    return TipsResponse(**data)


@app.post("/simulate", tags=["reduce"])
@limiter.limit("30/minute")
async def simulate(request: Request, body: SimulateRequest) -> dict:
    """REDUCE: pure-math what-if calculator — zero AI calls, instant."""
    return carbon_engine.simulate_change(
        body.category.value,
        body.subtype,
        body.current_amount,
        body.new_amount,
    )


@app.get("/goals", response_model=Optional[GoalResponse], tags=["reduce"])
async def get_goal(
    uid: str = Cookie(default="anonymous", alias="ecotrack_uid"),
):
    """REDUCE: current monthly goal and progress toward it."""
    goal = await repository.get_goal(uid)
    if not goal:
        return None
    summary = await get_summary(uid=uid, days=30)
    target = goal["target_kg_co2e_per_month"]
    progress = round((summary.total_co2e_kg / target) * 100, 1) if target else 0.0
    return GoalResponse(
        target_kg_co2e_per_month=target,
        current_month_kg_co2e=summary.total_co2e_kg,
        on_track=summary.total_co2e_kg <= target,
        progress_pct=progress,
    )


@app.post("/goals", response_model=GoalResponse, tags=["reduce"])
async def set_goal(
    body: GoalInput,
    uid: str = Cookie(default="anonymous", alias="ecotrack_uid"),
) -> GoalResponse:
    """REDUCE: set a monthly CO2e reduction target."""
    await repository.set_goal(uid, body.model_dump())
    return await get_goal(uid=uid)


# ---------------------------------------------------------------------------
# Static frontend
# ---------------------------------------------------------------------------
# Anchor paths to the project root so they resolve regardless of the process
# working directory (Cloud Run runs from /app; Vercel serverless runs from a
# different cwd than where the static/ dir lives).
_STATIC_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static"
)
app.mount("/static", StaticFiles(directory=_STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    return FileResponse(os.path.join(_STATIC_DIR, "index.html"))
