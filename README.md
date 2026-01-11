# License Server

License activation and validation server for Geo SCADA DB API.

## Overview

This server provides REST API endpoints for license activation and validation. It matches the expectations of the client-side license system in `geo_scada_db_api`.

## Installation

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
# Or for development:
pip install -e ".[dev]"
```

## Configuration

Create a `.env` file in the project root:

```env
DATABASE_URL=sqlite:///license.db
SECRET_KEY=your-secret-key-here
ADMIN_USERNAME=admin
ADMIN_PASSWORD=changeme
SERVER_PORT=8000
CORS_ORIGINS=*
```

**Environment Variables:**
- `DATABASE_URL`: Database connection string (default: `sqlite:///license.db`)
- `SECRET_KEY`: Secret key (optional, not currently used - HTTP Basic Auth is used for admin endpoints)
- `ADMIN_USERNAME`: Admin username (default: `admin`)
- `ADMIN_PASSWORD`: Admin password (required, change in production!)
- `SERVER_PORT`: Server port (default: `8000`)
- `CORS_ORIGINS`: Allowed CORS origins, comma-separated (default: `*`)

## Running

```bash
# Development
uvicorn license_server.main:app --host 0.0.0.0 --port 8000 --reload

# Production
uvicorn license_server.main:app --host 0.0.0.0 --port 8000 --workers 2
```

## API Endpoints

### Public Endpoints

- `GET /api/v1/health` - Health check with database status
- `POST /api/v1/licenses/activate` - Activate license
- `POST /api/v1/licenses/validate` - Validate license

### Admin Endpoints (HTTP Basic Authentication)

- `GET /api/v1/licenses/{license_key}` - Get license details
- `POST /api/v1/licenses/{license_key}/revoke` - Revoke a license
- `POST /api/v1/licenses/{license_key}/extend` - Extend license expiration date

### Request/Response Examples

**Activate License:**
```bash
curl -X POST http://localhost:8000/api/v1/licenses/activate \
  -H "Content-Type: application/json" \
  -d '{
    "license_key": "GEO-XXXX-XXXX-XXXX-XXXX",
    "machine_id": "abc123..."
  }'
```

**Validate License:**
```bash
curl -X POST http://localhost:8000/api/v1/licenses/validate \
  -H "Content-Type: application/json" \
  -d '{
    "license_key": "GEO-XXXX-XXXX-XXXX-XXXX",
    "machine_id": "abc123..."
  }'
```

## Database

The server uses SQLAlchemy ORM and supports SQLite (development) or PostgreSQL (production).

**Tables:**
- `licenses`: License definitions (license_key, license_type, expires_at, max_activations, is_revoked)
- `activations`: Machine activations (license_key, machine_id, activated_at, expires_at, is_active)
- `validations`: Validation history (license_key, machine_id, validated_at, status)

The database is automatically initialized on first startup (tables are created if they don't exist).

## Production Deployment

The server is designed to run as a systemd service on Linux (e.g., Google Compute Engine).

**Service Management:**
```bash
# Start service
sudo systemctl start license-server

# Enable service (start on boot)
sudo systemctl enable license-server

# Check status
sudo systemctl status license-server

# View logs
sudo journalctl -u license-server -f
```

See [docs/How_To_Server_Side_License_Server.md](docs/How_To_Server_Side_License_Server.md) for detailed deployment instructions.

## Development

```bash
# Run tests
pytest

# Format code
black src/

# Lint code
ruff check src/
```

## Documentation

- [Context](docs/CONTEXT.md) - Project context and architecture
- [Decisions](docs/DECISIONS.md) - Architecture decision records
- [Deployment Guide](docs/How_To_Server_Side_License_Server.md) - GCE deployment instructions

## License

Copyright (c) 2025 NFM Consulting LLC. All rights reserved.

