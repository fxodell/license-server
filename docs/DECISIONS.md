# Architecture Decisions (ADR)

## 2025-01-XX – License Server: FastAPI Application with SQLAlchemy

**Context:** Need a license activation and validation server for the Geo SCADA DB API client-side license system. The client expects REST API endpoints for activation, validation, and health checks.

**Decision:** 
- Use FastAPI for REST API framework (matches client expectations, async support, automatic OpenAPI docs)
- Use SQLAlchemy ORM for database abstraction (supports SQLite for development, PostgreSQL for production)
- Use Pydantic for request/response validation
- Use HTTP Basic Authentication for admin endpoints (simple, no JWT complexity needed)
- SQLite for development, PostgreSQL for production
- Systemd service for production deployment on GCE

**Consequences:** 
- Fast API development with type safety
- Database-agnostic design (easy to switch from SQLite to PostgreSQL)
- Simple authentication model for admin operations
- Standard Linux service management

## 2025-01-XX – Database Schema: License, Activation, Validation Tables

**Context:** Need to track licenses, machine activations, and validation history.

**Decision:**
- Three tables: `licenses` (license definitions), `activations` (machine activations), `validations` (validation history)
- License key as primary key (unique identifier)
- Activation tracks machine_id + license_key (one activation per machine per license)
- Validation history for auditing
- Automatic table creation on startup (no migration system needed for simple schema)

**Consequences:**
- Simple schema, easy to understand
- Good separation of concerns (license definition vs activation vs validation)
- Validation history enables auditing and debugging
- No migration complexity (tables created automatically)

## 2025-01-XX – Deployment: Google Compute Engine with Systemd Service

**Context:** Need reliable, cost-effective hosting for license server. Must run 24/7.

**Decision:**
- Deploy on Google Compute Engine (GCE) using e2-micro instances (cost-effective)
- Use systemd service for process management (standard Linux service)
- Automated deployment scripts for setup and deployment
- SQLite for simplicity (can upgrade to PostgreSQL if needed)

**Consequences:**
- Low operational cost (e2-micro instances are inexpensive)
- Standard Linux service management (systemctl commands)
- Automated deployment reduces manual setup errors
- SQLite sufficient for low-to-medium traffic (can upgrade later)
