"""Abstract persistence interface for EcoTrack."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional


class StorageRepository(ABC):
    """
    Abstract persistence interface. Any storage backend (Firestore,
    in-memory, future SQL) must implement exactly these five operations.
    Routes in main.py depend on this interface, never on a concrete
    backend — this is what makes the app trivially testable and lets us
    swap Firestore for an in-memory fake in tests with zero mocking magic.
    """

    @abstractmethod
    async def add_entry(self, user_id: str, entry: dict) -> dict: ...

    @abstractmethod
    async def list_entries(
        self, user_id: str, since_days: Optional[int] = None
    ) -> list[dict]: ...

    @abstractmethod
    async def delete_entry(self, user_id: str, entry_id: str) -> bool: ...

    @abstractmethod
    async def get_goal(self, user_id: str) -> Optional[dict]: ...

    @abstractmethod
    async def set_goal(self, user_id: str, goal: dict) -> dict: ...
