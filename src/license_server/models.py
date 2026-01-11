"""Pydantic models for request/response validation."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class ActivateRequest(BaseModel):
    """Request model for license activation."""

    license_key: str = Field(..., description="License key to activate")
    machine_id: str = Field(..., description="Machine fingerprint ID")


class ValidateRequest(BaseModel):
    """Request model for license validation."""

    license_key: str = Field(..., description="License key to validate")
    machine_id: str = Field(..., description="Machine fingerprint ID")


class LicenseResponse(BaseModel):
    """Response model for license data (matches client LicenseData)."""

    license_key: str
    machine_id: str
    expires_at: str  # ISO 8601 datetime string
    license_type: Literal["trial", "full"]
    activated_at: str  # ISO 8601 datetime string
    last_validated_at: str | None = None  # ISO 8601 datetime string


class HealthResponse(BaseModel):
    """Response model for health check."""

    status: Literal["ok"]
    database: Literal["connected", "disconnected"]


class ErrorResponse(BaseModel):
    """Error response model."""

    detail: str
    error_type: str | None = None


class LicenseDetailResponse(BaseModel):
    """Response model for license details (admin)."""

    license_key: str
    license_type: Literal["trial", "full"]
    expires_at: str | None  # ISO 8601 datetime string
    max_activations: int
    is_revoked: bool
    created_at: str  # ISO 8601 datetime string
    updated_at: str  # ISO 8601 datetime string
    active_activations_count: int
    total_activations_count: int


class ExtendLicenseRequest(BaseModel):
    """Request model for extending license expiration."""

    new_expires_at: str = Field(..., description="New expiration date (ISO 8601 format)")
