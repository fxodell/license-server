"""Database models and connection management."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from license_server.config import get_database_url

Base = declarative_base()

# Create engine and session factory
engine = create_engine(
    get_database_url(),
    connect_args={"check_same_thread": False} if "sqlite" in get_database_url() else {},
    echo=False,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class License(Base):
    """License table model."""

    __tablename__ = "licenses"

    license_key = Column(String(50), primary_key=True)
    license_type = Column(String(20))  # "trial" or "full"
    expires_at = Column(DateTime, nullable=True)  # None for perpetual licenses
    max_activations = Column(Integer, default=1)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    is_revoked = Column(Boolean, default=False)

    activations = relationship("Activation", back_populates="license", cascade="all, delete-orphan")


class Activation(Base):
    """Activation table model."""

    __tablename__ = "activations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    license_key = Column(String(50), ForeignKey("licenses.license_key"), nullable=False)
    machine_id = Column(String(64), nullable=False)  # SHA-256 hash from client
    activated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)
    expires_at = Column(DateTime, nullable=True)  # From license.expires_at at activation time
    license_type = Column(String(20), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)

    license = relationship("License", back_populates="activations")
    validations = relationship("Validation", back_populates="activation", cascade="all, delete-orphan")


class Validation(Base):
    """Validation table model."""

    __tablename__ = "validations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    license_key = Column(String(50), ForeignKey("licenses.license_key"), nullable=False)
    machine_id = Column(String(64), nullable=False)
    activation_id = Column(Integer, ForeignKey("activations.id"), nullable=False)
    validated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None), nullable=False)
    status = Column(String(20), nullable=False)  # "valid", "expired", "invalid"

    activation = relationship("Activation", back_populates="validations")


def init_db() -> None:
    """Initialize database tables."""
    Base.metadata.create_all(bind=engine)


def get_db():
    """Get database session (dependency for FastAPI)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

