"""In-memory storage backend for local dev and the test suite."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from app.services.storage.base import StorageRepository


class InMemoryRepository(StorageRepository):
    """Process-local dict-backed store. Used for local dev and the
    entire test suite — fast, deterministic, no network calls."""

    def __init__(self) -> None:
        self._entries: dict[str, list[dict]] = {}
        self._goals: dict[str, dict] = {}

    async def add_entry(self, user_id: str, entry: dict) -> dict:
        entry = {**entry, "id": str(uuid.uuid4())}
        self._entries.setdefault(user_id, []).append(entry)
        return entry

    async def list_entries(
        self, user_id: str, since_days: Optional[int] = None
    ) -> list[dict]:
        entries = self._entries.get(user_id, [])
        if since_days is None:
            return entries
        cutoff = datetime.now(timezone.utc) - timedelta(days=since_days)
        return [e for e in entries if e["logged_at"] >= cutoff.isoformat()]

    async def delete_entry(self, user_id: str, entry_id: str) -> bool:
        entries = self._entries.get(user_id, [])
        before = len(entries)
        self._entries[user_id] = [e for e in entries if e["id"] != entry_id]
        return len(self._entries[user_id]) < before

    async def get_goal(self, user_id: str) -> Optional[dict]:
        return self._goals.get(user_id)

    async def set_goal(self, user_id: str, goal: dict) -> dict:
        self._goals[user_id] = goal
        return goal
