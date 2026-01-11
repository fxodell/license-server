"""Configuration management for license server."""
from __future__ import annotations

import os

from dotenv import load_dotenv

# Load environment variables from .env file if it exists
load_dotenv()


def get_database_url() -> str:
    """Get database connection URL (default: SQLite for development)."""
    return os.getenv(
        "DATABASE_URL",
        "sqlite:///license.db",
    )


def get_secret_key() -> str:
    """Get secret key for JWT authentication (admin endpoints).
    
    Note: Currently not used (HTTP Basic Auth is used instead), but kept for future use.
    """
    return os.getenv("SECRET_KEY", "default-secret-key-change-in-production")


def get_admin_username() -> str:
    """Get admin username (default: admin)."""
    return os.getenv("ADMIN_USERNAME", "admin")


def get_admin_password() -> str:
    """Get admin password (default for development: changeme, change in production!)."""
    return os.getenv("ADMIN_PASSWORD", "changeme")


def get_server_port() -> int:
    """Get server port (default: 8000)."""
    port_str = os.getenv("SERVER_PORT", "8000")
    try:
        return int(port_str)
    except ValueError:
        return 8000


def get_cors_origins() -> list[str]:
    """Get allowed CORS origins (default: all)."""
    origins_str = os.getenv("CORS_ORIGINS", "*")
    if origins_str == "*":
        return ["*"]
    return [origin.strip() for origin in origins_str.split(",")]

