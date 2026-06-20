"""
Gemini API wrapper.

Design notes:
- Singleton client created once at import (cheap reuse, no per-request setup).
- Exponential-backoff retry around the blocking SDK call (transient 5xx /
  rate-limit resilience).
- The synchronous SDK call is offloaded to a thread pool so it never blocks
  the asyncio event loop — keeps the API responsive under concurrency.
- This module produces ONLY natural-language narrative; it never computes a
  single emission figure. All numbers come from carbon_engine.
"""
from __future__ import annotations

import asyncio
import json
import os
import re
from typing import Any

from google import genai
from google.genai import types
from tenacity import retry, stop_after_attempt, wait_exponential

from app.config import GEMINI_MODEL, MAX_RETRIES

# Lazily-created singleton client. We don't build it at import time so the app
# (and serverless cold starts / the test suite) can boot even before the key is
# read, and so a missing key surfaces as a clean runtime error on the first AI
# call rather than an import crash that takes the whole process down.
_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Add it in your Vercel project "
                "settings (Environment Variables) or local .env file."
            )
        _client = genai.Client(api_key=api_key)
    return _client


@retry(
    stop=stop_after_attempt(MAX_RETRIES),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    reraise=True,
)
def _generate_sync(prompt: str) -> str:
    """Synchronous Gemini call with exponential-backoff retry."""
    contents = [types.Content(role="user", parts=[types.Part(text=prompt)])]
    return _get_client().models.generate_content(
        model=GEMINI_MODEL, contents=contents
    ).text


async def generate(prompt: str) -> str:
    """Async wrapper — offloads the blocking SDK call to a thread pool."""
    return await asyncio.to_thread(_generate_sync, prompt)


async def generate_json(prompt: str) -> Any:
    """Calls Gemini expecting JSON, strips markdown fences defensively."""
    raw = await generate(prompt)
    raw = re.sub(
        r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.MULTILINE
    )
    return json.loads(raw.strip())
