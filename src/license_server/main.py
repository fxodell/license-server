"""Main FastAPI application entry point."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from license_server.config import get_cors_origins
from license_server.database import init_db
from license_server.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager for startup and shutdown."""
    # Startup: Initialize database
    init_db()
    yield
    # Shutdown: Nothing needed for now


app = FastAPI(
    title="License Server API",
    version="0.1.0",
    description="License activation and validation server for Geo SCADA DB API",
    lifespan=lifespan,
)

# Configure CORS
cors_origins = get_cors_origins()
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(router, prefix="/api/v1", tags=["licenses"])


@app.get("/")
def root() -> dict:
    """Root endpoint."""
    return {
        "name": "License Server API",
        "version": "0.1.0",
        "endpoints": {
            "health": "/api/v1/health",
            "activate": "/api/v1/licenses/activate",
            "validate": "/api/v1/licenses/validate",
            "admin": {
                "get_license": "/api/v1/licenses/{license_key}",
                "revoke": "/api/v1/licenses/{license_key}/revoke",
                "extend": "/api/v1/licenses/{license_key}/extend",
                "note": "Admin endpoints require HTTP Basic Authentication",
            },
        },
    }

