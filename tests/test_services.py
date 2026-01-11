"""Business logic service tests."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from license_server.database import Activation, License, SessionLocal
from license_server.services import (
    activate_license,
    create_trial_license,
    extend_license,
    revoke_license,
    validate_license,
)


@pytest.fixture
def db():
    """Create a test database session."""
    session = SessionLocal()
    yield session
    # Cleanup
    session.query(Activation).delete()
    session.query(License).delete()
    session.commit()
    session.close()


def test_create_trial_license(db):
    """Test creating a trial license."""
    license_key = create_trial_license(db, days=30)
    
    assert license_key.startswith("GEO-")
    assert len(license_key) == 23  # GEO-XXXX-XXXX-XXXX-XXXX (4 + 4*4 + 3 dashes = 23)
    
    license_obj = db.query(License).filter(License.license_key == license_key).first()
    assert license_obj is not None
    assert license_obj.license_type == "trial"
    assert license_obj.expires_at is not None
    assert license_obj.max_activations == 1
    assert license_obj.is_revoked is False


def test_activate_license(db):
    """Test license activation."""
    license_key = create_trial_license(db, days=30)
    machine_id = "test_machine_123"
    
    result = activate_license(db, license_key, machine_id)
    
    assert result.license_key == license_key
    assert result.machine_id == machine_id
    assert result.license_type == "trial"
    
    # Check activation exists in database
    activation = (
        db.query(Activation)
        .filter(Activation.license_key == license_key, Activation.machine_id == machine_id)
        .first()
    )
    assert activation is not None
    assert activation.is_active is True


def test_activate_same_license_twice(db):
    """Test activating the same license twice returns existing activation."""
    license_key = create_trial_license(db, days=30)
    machine_id = "test_machine_123"
    
    result1 = activate_license(db, license_key, machine_id)
    result2 = activate_license(db, license_key, machine_id)
    
    # Should return same activation
    assert result1.activated_at == result2.activated_at
    assert result1.license_key == result2.license_key
    
    # Should only have one activation record
    count = (
        db.query(Activation)
        .filter(Activation.license_key == license_key, Activation.machine_id == machine_id)
        .count()
    )
    assert count == 1


def test_activate_invalid_license(db):
    """Test activating invalid license raises error."""
    with pytest.raises(ValueError, match="not found"):
        activate_license(db, "INVALID-KEY-XXXX-XXXX", "test_machine")


def test_validate_license(db):
    """Test license validation."""
    license_key = create_trial_license(db, days=30)
    machine_id = "test_machine_123"
    
    # Activate first
    activate_license(db, license_key, machine_id)
    
    # Then validate
    result = validate_license(db, license_key, machine_id)
    
    assert result.license_key == license_key
    assert result.machine_id == machine_id
    assert result.last_validated_at is not None


def test_validate_unactivated_license(db):
    """Test validating unactivated license raises error."""
    license_key = create_trial_license(db, days=30)
    
    with pytest.raises(ValueError, match="not activated"):
        validate_license(db, license_key, "different_machine")


def test_validate_expired_license(db):
    """Test validating expired license raises error."""
    license_key = create_trial_license(db, days=30)  # Create valid license first
    machine_id = "test_machine_123"
    
    # Activate first
    activate_license(db, license_key, machine_id)
    
    # Then expire the license
    license_obj = db.query(License).filter(License.license_key == license_key).first()
    activation_obj = (
        db.query(Activation)
        .filter(Activation.license_key == license_key, Activation.machine_id == machine_id)
        .first()
    )
    expired_date = (datetime.now(timezone.utc) - timedelta(days=1)).replace(tzinfo=None)
    license_obj.expires_at = expired_date
    activation_obj.expires_at = expired_date
    db.commit()
    
    # Validate should fail
    with pytest.raises(ValueError, match="expired"):
        validate_license(db, license_key, machine_id)


def test_revoke_license(db):
    """Test license revocation."""
    license_key = create_trial_license(db, days=30)
    machine_id = "test_machine_123"
    
    # Activate
    activate_license(db, license_key, machine_id)
    
    # Revoke
    result = revoke_license(db, license_key)
    assert result is True
    
    # Check license is revoked
    license_obj = db.query(License).filter(License.license_key == license_key).first()
    assert license_obj.is_revoked is True
    
    # Check activation is deactivated
    activation = (
        db.query(Activation)
        .filter(Activation.license_key == license_key, Activation.machine_id == machine_id)
        .first()
    )
    assert activation.is_active is False


def test_extend_license(db):
    """Test license extension."""
    license_key = create_trial_license(db, days=30)
    machine_id = "test_machine_123"
    
    # Activate
    activate_license(db, license_key, machine_id)
    
    # Extend (convert to naive UTC for database storage)
    new_expires_at = (datetime.now(timezone.utc) + timedelta(days=60)).replace(tzinfo=None)
    result = extend_license(db, license_key, new_expires_at)
    assert result is True
    
    # Check expiration updated (database stores naive UTC)
    license_obj = db.query(License).filter(License.license_key == license_key).first()
    assert license_obj.expires_at == new_expires_at
    
    activation = (
        db.query(Activation)
        .filter(Activation.license_key == license_key, Activation.machine_id == machine_id)
        .first()
    )
    assert activation.expires_at == new_expires_at

