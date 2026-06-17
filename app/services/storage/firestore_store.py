"""
Firestore-backed implementation. Lazily initialises the client so the
module can be imported safely even when GOOGLE_APPLICATION_CREDENTIALS
isn't set (e.g. in CI) — the client is only created on first real use.

Uses Application Default Credentials on Cloud Run (no service-account key
files are ever committed or read from disk).
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from google.cloud import firestore

from app.services.storage.base import StorageRepository


class FirestoreRepository(StorageRepository):
    def __init__(self) -> None:
        self._db: Optional[firestore.AsyncClient] = None

    @property
    def db(self) -> firestore.AsyncClient:
        if self._db is None:
            self._db = firestore.AsyncClient()
        return self._db

    async def add_entry(self, user_id: str, entry: dict) -> dict:
        entry_id = str(uuid.uuid4())
        doc = {**entry, "id": entry_id}
        await (
            self.db.collection("users")
            .document(user_id)
            .collection("entries")
            .document(entry_id)
            .set(doc)
        )
        return doc

    async def list_entries(
        self, user_id: str, since_days: Optional[int] = None
    ) -> list[dict]:
        col = (
            self.db.collection("users")
            .document(user_id)
            .collection("entries")
        )
        if since_days is not None:
            cutoff = (
                datetime.now(timezone.utc) - timedelta(days=since_days)
            ).isoformat()
            col = col.where("logged_at", ">=", cutoff)
        return [doc.to_dict() async for doc in col.stream()]

    async def delete_entry(self, user_id: str, entry_id: str) -> bool:
        ref = (
            self.db.collection("users")
            .document(user_id)
            .collection("entries")
            .document(entry_id)
        )
        if not (await ref.get()).exists:
            return False
        await ref.delete()
        return True

    async def get_goal(self, user_id: str) -> Optional[dict]:
        doc = await (
            self.db.collection("users")
            .document(user_id)
            .collection("meta")
            .document("goal")
            .get()
        )
        return doc.to_dict() if doc.exists else None

    async def set_goal(self, user_id: str, goal: dict) -> dict:
        await (
            self.db.collection("users")
            .document(user_id)
            .collection("meta")
            .document("goal")
            .set(goal)
        )
        return goal
