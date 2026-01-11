"""Pytest configuration and fixtures."""
from __future__ import annotations

import os
import tempfile

# Set in-memory database for tests BEFORE any database imports
# Use a temporary file-based database for better compatibility
test_db_file = tempfile.NamedTemporaryFile(delete=False, suffix=".db")
test_db_path = test_db_file.name
test_db_file.close()
os.environ["DATABASE_URL"] = f"sqlite:///{test_db_path}"

# Import after setting environment variable
import pytest

from license_server.database import Base, SessionLocal, engine, init_db

# Initialize test database tables
init_db()


@pytest.fixture(autouse=True)
def reset_db():
    """Reset database before each test."""
    # Drop and recreate all tables before each test
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    # Cleanup after test (tables are dropped, but file remains for next test)


def pytest_sessionfinish(session, exitstatus):
    """Clean up test database file after all tests."""
    try:
        os.unlink(test_db_path)
    except FileNotFoundError:
        pass

