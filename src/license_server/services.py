"""Business logic for license management."""
from __future__ import annotations

import secrets
import string
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from license_server.database import Activation, License, Validation
from license_server.models import LicenseDetailResponse, LicenseResponse

# Far-future date for perpetual licenses (2099-12-31 23:59:59 UTC)
PERPETUAL_EXPIRES_AT = datetime(2099, 12, 31, 23, 59, 59, tzinfo=timezone.utc)


def generate_license_key() -> str:
    """
    Generate a secure license key.
    
    Format: GEO-XXXX-XXXX-XXXX-XXXX (23 chars total: "GEO-" + 4 groups of 4 chars with dashes)
    """
    # Generate 4 groups of 4 alphanumeric characters
    chars = string.ascii_uppercase + string.digits
    groups = []
    for _ in range(4):
        group = "".join(secrets.choice(chars) for _ in range(4))
        groups.append(group)
    return f"GEO-{'-'.join(groups)}"


def create_trial_license(db: Session, days: int = 30) -> str:
    """
    Create a trial license.
    
    Args:
        db: Database session
        days: Number of days until expiration (default: 30)
        
    Returns:
        License key
    """
    license_key = generate_license_key()
    expires_at = (datetime.now(timezone.utc) + timedelta(days=days)).replace(tzinfo=None)
    
    license_obj = License(
        license_key=license_key,
        license_type="trial",
        expires_at=expires_at,
        max_activations=1,
        is_revoked=False,
    )
    
    db.add(license_obj)
    db.commit()
    db.refresh(license_obj)
    
    return license_key


def create_full_license(db: Session, expires_at: datetime | None = None) -> str:
    """
    Create a full license (can be perpetual if expires_at is None).
    
    Args:
        db: Database session
        expires_at: Expiration date (None for perpetual)
        
    Returns:
        License key
    """
    license_key = generate_license_key()
    
    license_obj = License(
        license_key=license_key,
        license_type="full",
        expires_at=expires_at,
        max_activations=1,
        is_revoked=False,
    )
    
    db.add(license_obj)
    db.commit()
    db.refresh(license_obj)
    
    return license_key


def activate_license(db: Session, license_key: str, machine_id: str) -> LicenseResponse:
    """
    Activate a license for a specific machine.
    
    Args:
        db: Database session
        license_key: License key to activate
        machine_id: Machine fingerprint ID
        
    Returns:
        LicenseResponse with activation data
        
    Raises:
        ValueError: If license not found, revoked, expired, or activation limit reached
    """
    # Find license
    license_obj = db.query(License).filter(License.license_key == license_key).first()
    if not license_obj:
        raise ValueError("License key not found")
    
    if license_obj.is_revoked:
        raise ValueError("License has been revoked")
    
    # Check if already activated for this machine
    existing_activation = (
        db.query(Activation)
        .filter(
            Activation.license_key == license_key,
            Activation.machine_id == machine_id,
            Activation.is_active == True,  # noqa: E712
        )
        .first()
    )
    
    if existing_activation:
        # Return existing activation
        expires_at = existing_activation.expires_at or PERPETUAL_EXPIRES_AT.replace(tzinfo=None)
        # Convert to timezone-aware UTC for ISO format
        expires_at_aware = expires_at.replace(tzinfo=timezone.utc) if expires_at.tzinfo is None else expires_at
        activated_at_aware = existing_activation.activated_at.replace(tzinfo=timezone.utc) if existing_activation.activated_at.tzinfo is None else existing_activation.activated_at
        return LicenseResponse(
            license_key=license_key,
            machine_id=machine_id,
            expires_at=expires_at_aware.isoformat(),
            license_type=existing_activation.license_type,  # type: ignore[arg-type]
            activated_at=activated_at_aware.isoformat(),
            last_validated_at=None,
        )
    
    # Check activation limit
    active_count = (
        db.query(Activation)
        .filter(Activation.license_key == license_key, Activation.is_active == True)  # noqa: E712
        .count()
    )
    
    if active_count >= license_obj.max_activations:
        raise ValueError("Maximum activation limit reached for this license")
    
    # Check expiration (database stores naive UTC datetimes)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    if license_obj.expires_at and license_obj.expires_at < now:
        raise ValueError("License has expired")
    
    # Create activation
    activation = Activation(
        license_key=license_key,
        machine_id=machine_id,
        expires_at=license_obj.expires_at,
        license_type=license_obj.license_type,  # type: ignore[arg-type]
        is_active=True,
    )
    
    db.add(activation)
    db.commit()
    db.refresh(activation)
    
    expires_at = activation.expires_at or PERPETUAL_EXPIRES_AT.replace(tzinfo=None)
    # Convert to timezone-aware UTC for ISO format
    expires_at_aware = expires_at.replace(tzinfo=timezone.utc) if expires_at.tzinfo is None else expires_at
    activated_at_aware = activation.activated_at.replace(tzinfo=timezone.utc) if activation.activated_at.tzinfo is None else activation.activated_at
    return LicenseResponse(
        license_key=license_key,
        machine_id=machine_id,
        expires_at=expires_at_aware.isoformat(),
        license_type=activation.license_type,  # type: ignore[arg-type]
        activated_at=activated_at_aware.isoformat(),
        last_validated_at=None,
    )


def validate_license(db: Session, license_key: str, machine_id: str) -> LicenseResponse:
    """
    Validate an activated license.
    
    Args:
        db: Database session
        license_key: License key to validate
        machine_id: Machine fingerprint ID
        
    Returns:
        LicenseResponse with validation data
        
    Raises:
        ValueError: If activation not found, inactive, or expired
    """
    # Find active activation
    activation = (
        db.query(Activation)
        .filter(
            Activation.license_key == license_key,
            Activation.machine_id == machine_id,
            Activation.is_active == True,  # noqa: E712
        )
        .first()
    )
    
    if not activation:
        raise ValueError("License not activated for this machine")
    
    # Check expiration (database stores naive UTC datetimes)
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    status = "valid"
    if activation.expires_at and activation.expires_at < now:
        status = "expired"
        raise ValueError("License has expired")
    
    # Check if license was revoked
    license_obj = db.query(License).filter(License.license_key == license_key).first()
    if license_obj and license_obj.is_revoked:
        status = "invalid"
        activation.is_active = False
        db.commit()
        raise ValueError("License has been revoked")
    
    # Update expiration from license if it changed (license extension)
    if license_obj and license_obj.expires_at != activation.expires_at:
        activation.expires_at = license_obj.expires_at
        db.commit()
    
    # Create validation record
    validation = Validation(
        license_key=license_key,
        machine_id=machine_id,
        activation_id=activation.id,
        status=status,
    )
    db.add(validation)
    db.commit()
    
    # Get last validation time (for last_validated_at field)
    last_validation = (
        db.query(Validation)
        .filter(Validation.activation_id == activation.id)
        .order_by(Validation.validated_at.desc())
        .first()
    )
    
    expires_at = activation.expires_at or PERPETUAL_EXPIRES_AT.replace(tzinfo=None)
    # Convert to timezone-aware UTC for ISO format
    expires_at_aware = expires_at.replace(tzinfo=timezone.utc) if expires_at.tzinfo is None else expires_at
    activated_at_aware = activation.activated_at.replace(tzinfo=timezone.utc) if activation.activated_at.tzinfo is None else activation.activated_at
    last_validated_aware = None
    if last_validation:
        last_validated_aware = last_validation.validated_at.replace(tzinfo=timezone.utc) if last_validation.validated_at.tzinfo is None else last_validation.validated_at
    return LicenseResponse(
        license_key=license_key,
        machine_id=machine_id,
        expires_at=expires_at_aware.isoformat(),
        license_type=activation.license_type,  # type: ignore[arg-type]
        activated_at=activated_at_aware.isoformat(),
        last_validated_at=last_validated_aware.isoformat() if last_validated_aware else None,
    )


def revoke_license(db: Session, license_key: str) -> bool:
    """
    Revoke a license (deactivate all activations).
    
    Args:
        db: Database session
        license_key: License key to revoke
        
    Returns:
        True if revoked, False if not found
    """
    license_obj = db.query(License).filter(License.license_key == license_key).first()
    if not license_obj:
        return False
    
    license_obj.is_revoked = True
    # Deactivate all activations
    db.query(Activation).filter(Activation.license_key == license_key).update({"is_active": False})
    db.commit()
    
    return True


def extend_license(db: Session, license_key: str, new_expires_at: datetime) -> bool:
    """Extend a license expiration date.
    
    Args:
        db: Database session
        license_key: License key to extend
        new_expires_at: New expiration date (will be converted to naive UTC if timezone-aware)
        
    Returns:
        True if extended, False if not found
    """
    license_obj = db.query(License).filter(License.license_key == license_key).first()
    if not license_obj:
        return False
    
    # Convert to naive UTC for database storage
    expires_at_naive = new_expires_at.replace(tzinfo=None) if new_expires_at.tzinfo else new_expires_at
    
    license_obj.expires_at = expires_at_naive
    # Update all activations
    db.query(Activation).filter(Activation.license_key == license_key).update({"expires_at": expires_at_naive})
    db.commit()
    
    return True


def get_license_details(db: Session, license_key: str) -> LicenseDetailResponse | None:
    """
    Get detailed information about a license (admin endpoint).
    
    Args:
        db: Database session
        license_key: License key to get details for
        
    Returns:
        LicenseDetailResponse if found, None otherwise
    """
    license_obj = db.query(License).filter(License.license_key == license_key).first()
    if not license_obj:
        return None
    
    # Count activations
    active_count = (
        db.query(Activation)
        .filter(Activation.license_key == license_key, Activation.is_active == True)  # noqa: E712
        .count()
    )
    total_count = (
        db.query(Activation)
        .filter(Activation.license_key == license_key)
        .count()
    )
    
    # Convert datetime to ISO format strings
    expires_at_str = None
    if license_obj.expires_at:
        expires_at_aware = license_obj.expires_at.replace(tzinfo=timezone.utc) if license_obj.expires_at.tzinfo is None else license_obj.expires_at
        expires_at_str = expires_at_aware.isoformat()
    
    created_at_aware = license_obj.created_at.replace(tzinfo=timezone.utc) if license_obj.created_at.tzinfo is None else license_obj.created_at
    updated_at_aware = license_obj.updated_at.replace(tzinfo=timezone.utc) if license_obj.updated_at.tzinfo is None else license_obj.updated_at
    
    return LicenseDetailResponse(
        license_key=license_obj.license_key,
        license_type=license_obj.license_type,  # type: ignore[arg-type]
        expires_at=expires_at_str,
        max_activations=license_obj.max_activations,
        is_revoked=license_obj.is_revoked,
        created_at=created_at_aware.isoformat(),
        updated_at=updated_at_aware.isoformat(),
        active_activations_count=active_count,
        total_activations_count=total_count,
    )

