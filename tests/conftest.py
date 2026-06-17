"""
Test configuration.

Sets ENV=test BEFORE importing the app so the storage factory picks the
in-memory backend — the whole suite runs with zero GCP credentials and no
network calls. Gemini is mocked at the call site in app.main.
"""
import os

os.environ["ENV"] = "test"
os.environ.setdefault("GEMINI_API_KEY", "test-key")

from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    # Fresh in-memory storage per test for isolation.
    from app.services.storage.memory_store import InMemoryRepository
    import app.main as main

    main.repository = InMemoryRepository()
    return TestClient(main.app)


@pytest.fixture
def mock_gemini():
    with patch("app.main.generate_json", new_callable=AsyncMock) as mock:
        yield mock
