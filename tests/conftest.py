import pytest

from core import database


@pytest.fixture(autouse=True, scope="session")
def _init_test_database():
    """Ensure the jobs table exists before any test hits the API or DB layer
    directly. The FastAPI lifespan does this too, but tests that use
    TestClient without the `with` context manager skip lifespan events."""
    database.init_db()
