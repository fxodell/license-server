"""Admin endpoint tests."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from license_server.database import Activation, License, SessionLocal
from license_server.main import app
from license_server.services import activate_license, create_trial_license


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
def admin_credentials():
    """Admin credentials for testing."""
    return ("admin", "changeme")


@pytest.fixture
def sample_license(db):
    """Create a sample license for testing."""
    license_key = create_trial_license(db, days=30)
    yield license_key
    # Cleanup handled by conftest reset_db


@pytest.fixture
def activated_license(db, sample_license):
    """Create an activated license for testing."""
    machine_id = "test_machine_123"
    activate_license(db, sample_license, machine_id)
    yield sample_license, machine_id


def test_get_license_details(client, db, sample_license, admin_credentials):
    """Test getting license details (admin endpoint)."""
    username, password = admin_credentials
    
    response = client.get(
        f"/api/v1/licenses/{sample_license}",
        auth=(username, password),
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["license_key"] == sample_license
    assert data["license_type"] == "trial"
    assert data["max_activations"] == 1
    assert data["is_revoked"] is False
    assert data["active_activations_count"] == 0
    assert data["total_activations_count"] == 0
    assert "expires_at" in data
    assert "created_at" in data
    assert "updated_at" in data


def test_get_license_details_not_found(client, admin_credentials):
    """Test getting license details for non-existent license."""
    username, password = admin_credentials
    
    response = client.get(
        "/api/v1/licenses/INVALID-KEY-XXXX-XXXX",
        auth=(username, password),
    )
    
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_get_license_details_unauthorized(client, sample_license):
    """Test getting license details without authentication."""
    response = client.get(f"/api/v1/licenses/{sample_license}")
    
    assert response.status_code == 401


def test_revoke_license(client, db, sample_license, activated_license, admin_credentials):
    """Test revoking a license (admin endpoint)."""
    license_key, machine_id = activated_license
    username, password = admin_credentials
    
    # Verify license is active
    activation = (
        db.query(Activation)
        .filter(Activation.license_key == license_key, Activation.machine_id == machine_id)
        .first()
    )
    assert activation.is_active is True
    
    # Revoke license
    response = client.post(
        f"/api/v1/licenses/{license_key}/revoke",
        auth=(username, password),
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "License revoked successfully"
    assert data["license_key"] == license_key
    
    # Verify license is revoked
    db.refresh(activation)
    assert activation.is_active is False
    
    license_obj = db.query(License).filter(License.license_key == license_key).first()
    assert license_obj.is_revoked is True


def test_revoke_license_not_found(client, admin_credentials):
    """Test revoking non-existent license."""
    username, password = admin_credentials
    
    response = client.post(
        "/api/v1/licenses/INVALID-KEY-XXXX-XXXX/revoke",
        auth=(username, password),
    )
    
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_revoke_license_unauthorized(client, sample_license):
    """Test revoking license without authentication."""
    response = client.post(f"/api/v1/licenses/{sample_license}/revoke")
    
    assert response.status_code == 401


def test_extend_license(client, db, sample_license, activated_license, admin_credentials):
    """Test extending a license expiration date (admin endpoint)."""
    license_key, machine_id = activated_license
    username, password = admin_credentials
    
    # Get current expiration
    license_obj = db.query(License).filter(License.license_key == license_key).first()
    original_expires_at = license_obj.expires_at
    assert original_expires_at is not None
    
    # Extend license
    new_expires_at = (datetime.now(timezone.utc) + timedelta(days=60)).replace(tzinfo=None)
    new_expires_at_str = new_expires_at.replace(tzinfo=timezone.utc).isoformat()
    
    response = client.post(
        f"/api/v1/licenses/{license_key}/extend",
        json={"new_expires_at": new_expires_at_str},
        auth=(username, password),
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "License extended successfully"
    assert data["license_key"] == license_key
    assert data["new_expires_at"] == new_expires_at_str
    
    # Verify expiration updated
    db.refresh(license_obj)
    assert license_obj.expires_at == new_expires_at
    
    # Verify activation expiration updated
    activation = (
        db.query(Activation)
        .filter(Activation.license_key == license_key, Activation.machine_id == machine_id)
        .first()
    )
    assert activation.expires_at == new_expires_at


def test_extend_license_not_found(client, admin_credentials):
    """Test extending non-existent license."""
    username, password = admin_credentials
    new_expires_at = (datetime.now(timezone.utc) + timedelta(days=60)).replace(tzinfo=timezone.utc).isoformat()
    
    response = client.post(
        "/api/v1/licenses/INVALID-KEY-XXXX-XXXX/extend",
        json={"new_expires_at": new_expires_at},
        auth=(username, password),
    )
    
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_extend_license_invalid_date(client, sample_license, admin_credentials):
    """Test extending license with invalid date format."""
    username, password = admin_credentials
    
    response = client.post(
        f"/api/v1/licenses/{sample_license}/extend",
        json={"new_expires_at": "invalid-date"},
        auth=(username, password),
    )
    
    assert response.status_code == 400
    assert "invalid date format" in response.json()["detail"].lower()


def test_extend_license_unauthorized(client, sample_license):
    """Test extending license without authentication."""
    new_expires_at = (datetime.now(timezone.utc) + timedelta(days=60)).replace(tzinfo=timezone.utc).isoformat()
    
    response = client.post(
        f"/api/v1/licenses/{sample_license}/extend",
        json={"new_expires_at": new_expires_at},
    )
    
    assert response.status_code == 401

