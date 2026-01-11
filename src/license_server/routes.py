"""API route handlers."""
from __future__ import annotations

import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Security
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy import text
from sqlalchemy.orm import Session

from license_server.config import get_admin_password, get_admin_username
from license_server.database import get_db
from license_server.models import (
    ActivateRequest,
    ErrorResponse,
    ExtendLicenseRequest,
    HealthResponse,
    LicenseDetailResponse,
    LicenseResponse,
    ValidateRequest,
)
from license_server.services import activate_license, extend_license, get_license_details, revoke_license, validate_license

router = APIRouter()
security = HTTPBasic()


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    """
    Health check endpoint.
    
    Returns:
        Health status with database connection status
    """
    try:
        # Test database connection using SQLAlchemy text()
        db.execute(text("SELECT 1"))
        db.commit()
        return HealthResponse(status="ok", database="connected")
    except Exception:
        return HealthResponse(status="ok", database="disconnected")


@router.post("/licenses/activate", response_model=LicenseResponse)
def activate(
    request: ActivateRequest,
    db: Session = Depends(get_db),
) -> LicenseResponse:
    """
    Activate a license for a specific machine.
    
    Args:
        request: Activation request with license_key and machine_id
        db: Database session
        
    Returns:
        LicenseResponse with activation data
        
    Raises:
        HTTPException: 400 if activation fails (invalid key, expired, etc.)
    """
    try:
        return activate_license(db, request.license_key, request.machine_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Internal server error: {exc}") from exc


@router.post("/licenses/validate", response_model=LicenseResponse)
def validate(
    request: ValidateRequest,
    db: Session = Depends(get_db),
) -> LicenseResponse:
    """
    Validate an activated license.
    
    Args:
        request: Validation request with license_key and machine_id
        db: Database session
        
    Returns:
        LicenseResponse with validation data
        
    Raises:
        HTTPException: 400 if validation fails (not activated, expired, etc.)
    """
    try:
        return validate_license(db, request.license_key, request.machine_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Internal server error: {exc}") from exc


def verify_admin(credentials: HTTPBasicCredentials = Security(security)) -> None:
    """
    Verify admin credentials for protected endpoints.
    
    Args:
        credentials: HTTP Basic Auth credentials
        
    Raises:
        HTTPException: 401 if credentials are invalid
    """
    correct_username = get_admin_username()
    correct_password = get_admin_password()
    
    # Use secrets.compare_digest to prevent timing attacks
    if not (
        secrets.compare_digest(credentials.username, correct_username)
        and secrets.compare_digest(credentials.password, correct_password)
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Basic"},
        )


@router.get("/licenses/{license_key}", response_model=LicenseDetailResponse)
def get_license(
    license_key: str,
    db: Session = Depends(get_db),
    _credentials: HTTPBasicCredentials = Security(verify_admin),
) -> LicenseDetailResponse:
    """
    Get license details (admin only).
    
    Args:
        license_key: License key to get details for
        db: Database session
        _credentials: Admin credentials (verified by dependency)
        
    Returns:
        LicenseDetailResponse with license details
        
    Raises:
        HTTPException: 404 if license not found
    """
    license_detail = get_license_details(db, license_key)
    if not license_detail:
        raise HTTPException(status_code=404, detail="License not found")
    return license_detail


@router.post("/licenses/{license_key}/revoke", response_model=dict)
def revoke(
    license_key: str,
    db: Session = Depends(get_db),
    _credentials: HTTPBasicCredentials = Security(verify_admin),
) -> dict:
    """
    Revoke a license (admin only).
    
    Args:
        license_key: License key to revoke
        db: Database session
        _credentials: Admin credentials (verified by dependency)
        
    Returns:
        Success message
        
    Raises:
        HTTPException: 404 if license not found
    """
    success = revoke_license(db, license_key)
    if not success:
        raise HTTPException(status_code=404, detail="License not found")
    return {"message": "License revoked successfully", "license_key": license_key}


@router.post("/licenses/{license_key}/extend", response_model=dict)
def extend(
    license_key: str,
    request: ExtendLicenseRequest,
    db: Session = Depends(get_db),
    _credentials: HTTPBasicCredentials = Security(verify_admin),
) -> dict:
    """
    Extend a license expiration date (admin only).
    
    Args:
        license_key: License key to extend
        request: Extension request with new_expires_at
        db: Database session
        _credentials: Admin credentials (verified by dependency)
        
    Returns:
        Success message
        
    Raises:
        HTTPException: 400 if date format is invalid, 404 if license not found
    """
    try:
        new_expires_at = datetime.fromisoformat(request.new_expires_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {exc}") from exc
    
    success = extend_license(db, license_key, new_expires_at)
    if not success:
        raise HTTPException(status_code=404, detail="License not found")
    return {"message": "License extended successfully", "license_key": license_key, "new_expires_at": request.new_expires_at}

