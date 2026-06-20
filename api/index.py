"""
Vercel serverless entrypoint.

Vercel's Python runtime detects an ASGI application exported as `app` and wraps
it automatically — no uvicorn process is needed here. All routes (API + the
static frontend mounted inside the FastAPI app) are served through this single
function; `vercel.json` rewrites every path to it.
"""
from app.main import app  # noqa: F401  (re-exported for the Vercel runtime)
