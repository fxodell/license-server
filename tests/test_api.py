"""API endpoint tests."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from license_server.database import Activation, License, SessionLocal
from license_server.main import app
from license_server.services import create_trial_license


@pytest.fixture
def db():
    """Create a test database session."""
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
def sample_license(db):
    """Create a sample license for testing."""
    license_key = create_trial_license(db, days=30)
    yield license_key
    # Cleanup
    db.query(License).filter(License.license_key == license_key).delete()
    db.commit()


def test_health_check(client):
    """Test health check endpoint."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] in ["connected", "disconnected"]


def test_activate_license(client, db, sample_license):
    """Test license activation."""
    machine_id = "test_machine_id_123"
    
    response = client.post(
        "/api/v1/licenses/activate",
        json={
            "license_key": sample_license,
            "machine_id": machine_id,
        },
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["license_key"] == sample_license
    assert data["machine_id"] == machine_id
    assert data["license_type"] == "trial"
    assert "expires_at" in data
    assert "activated_at" in data
    
    # Cleanup
    db.query(Activation).filter(Activation.license_key == sample_license).delete()
    db.commit()


def test_activate_invalid_license(client):
    """Test activation with invalid license key."""
    response = client.post(
        "/api/v1/licenses/activate",
        json={
            "license_key": "INVALID-KEY-XXXX-XXXX",
            "machine_id": "test_machine",
        },
    )
    
    assert response.status_code == 400
    assert "not found" in response.json()["detail"].lower()


def test_validate_license(client, db, sample_license):
    """Test license validation."""
    machine_id = "test_machine_id_123"
    
    # First activate
    activate_response = client.post(
        "/api/v1/licenses/activate",
        json={
            "license_key": sample_license,
            "machine_id": machine_id,
        },
    )
    assert activate_response.status_code == 200
    
    # Then validate
    response = client.post(
        "/api/v1/licenses/validate",
        json={
            "license_key": sample_license,
            "machine_id": machine_id,
        },
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["license_key"] == sample_license
    assert data["machine_id"] == machine_id
    assert "last_validated_at" in data
    
    # Cleanup
    db.query(Activation).filter(Activation.license_key == sample_license).delete()
    db.commit()


def test_validate_unactivated_license(client):
    """Test validation without activation."""
    response = client.post(
        "/api/v1/licenses/validate",
        json={
            "license_key": "GEO-XXXX-XXXX-XXXX-XXXX",
            "machine_id": "test_machine",
        },
    )
    
    assert response.status_code == 400
    assert "not activated" in response.json()["detail"].lower()

