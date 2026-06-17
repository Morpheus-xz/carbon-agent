"""Storage backend factory — picks the right repository from the environment."""
from __future__ import annotations

import os

from app.services.storage.base import StorageRepository
from app.services.storage.memory_store import InMemoryRepository


def get_repository() -> StorageRepository:
    """
    Returns FirestoreRepository in production (Cloud Run), or
    InMemoryRepository when ENV=test or no GCP project is configured.
    Centralising this choice here means main.py and tests never care
    which backend is active.
    """
    if os.getenv("ENV") == "test" or not os.getenv("GOOGLE_CLOUD_PROJECT"):
        return InMemoryRepository()
    from app.services.storage.firestore_store import FirestoreRepository

    return FirestoreRepository()


repository: StorageRepository = get_repository()
