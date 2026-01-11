# License Server Context

## What this is
A FastAPI-based license activation and validation server for the Geo SCADA DB API. This server provides REST API endpoints for license management, activation tracking, and validation. It runs as a background systemd service on Google Compute Engine (GCE) instances.

## Architecture

### Application Structure
- **FastAPI application** (`src/license_server/`)
  - `main.py`: FastAPI app entry point
  - `routes.py`: API route handlers
  - `services.py`: Business logic for license operations
  - `database.py`: SQLAlchemy models and database connection
  - `models.py`: Pydantic request/response models
  - `config.py`: Configuration management

### Database Schema
- **licenses**: License definitions (license_key, license_type, expires_at, max_activations, is_revoked)
- **activations**: Machine activations (license_key, machine_id, activated_at, expires_at, is_active)
- **validations**: Validation history (license_key, machine_id, validated_at, status)

### API Endpoints

#### Public Endpoints
- `GET /api/v1/health` - Health check with database status
- `POST /api/v1/licenses/activate` - Activate license for a machine
- `POST /api/v1/licenses/validate` - Validate an activated license

#### Admin Endpoints (HTTP Basic Auth)
- `GET /api/v1/licenses/{license_key}` - Get license details
- `POST /api/v1/licenses/{license_key}/revoke` - Revoke a license
- `POST /api/v1/licenses/{license_key}/extend` - Extend license expiration

## Configuration

Configuration is managed via environment variables (loaded from `.env` file or system environment):

- `DATABASE_URL`: Database connection string (default: `sqlite:///license.db`)
- `SECRET_KEY`: Secret key for JWT (currently not used, HTTP Basic Auth is used instead)
- `ADMIN_USERNAME`: Admin username for HTTP Basic Auth (default: `admin`)
- `ADMIN_PASSWORD`: Admin password (required, change in production)
- `SERVER_PORT`: Server port (default: `8000`)
- `CORS_ORIGINS`: Allowed CORS origins, comma-separated (default: `*`)

## Deployment

### Production Deployment (Google Compute Engine)

The server is designed to run as a systemd service on GCE instances:

1. **Instance Setup**: Automated via `scripts/setup_gce.sh` (runs as startup script)
   - Installs Python 3.11, system dependencies
   - Creates `license-server` user and application directories
   - Configures systemd service (`/etc/systemd/system/license-server.service`)
   - Sets up firewall rules (UFW)

2. **Service Configuration**: Systemd service runs uvicorn with:
   - User: `license-server`
   - Working directory: `/opt/license-server`
   - Environment file: `/etc/license-server/.env`
   - Command: `uvicorn license_server.main:app --host 0.0.0.0 --port 8000 --workers 2`
   - Auto-restart: `Restart=always`

3. **Deployment Scripts**:
   - `scripts/setup_license_server_gce.sh`: Complete automated setup (creates instance + deploys)
   - `scripts/create_gce_instance.sh`: Create GCE instance only
   - `scripts/deploy.sh`: Deploy application to existing instance
   - `scripts/fix_license_server_access.sh`: Troubleshooting script for access issues

See [docs/How_To_Server_Side_License_Server.md](docs/How_To_Server_Side_License_Server.md) for detailed deployment instructions.

## Development

### Running Locally

```bash
# Install dependencies
pip install -r requirements.txt
# Or for development:
pip install -e ".[dev]"

# Set up environment variables (create .env file)
# DATABASE_URL=sqlite:///license.db
# ADMIN_PASSWORD=changeme
# etc.

# Run development server
uvicorn license_server.main:app --host 0.0.0.0 --port 8000 --reload
```

### Testing

```bash
# Run tests
pytest

# Format code
black src/

# Lint code
ruff check src/
```

## Database

The server uses SQLAlchemy ORM and supports:
- **SQLite**: Default for development (file: `license.db`)
- **PostgreSQL**: Recommended for production (configure via `DATABASE_URL`)

The database is automatically initialized on first startup (tables are created if they don't exist).

## License Types

- **trial**: Time-limited licenses (default: 30 days)
- **full**: Commercial licenses (can be perpetual if expires_at is None)

## Security

- HTTP Basic Authentication for admin endpoints
- Parameterized database queries (SQL injection protection)
- CORS configuration for cross-origin requests
- Secure password storage (environment variables, not in code)
- Production recommendations: Use HTTPS (Nginx reverse proxy + Let's Encrypt)

## Background Service Operation

The application runs as a systemd service in production:
- Service name: `license-server`
- Auto-starts on boot: `systemctl enable license-server`
- Auto-restart on failure: `Restart=always` in systemd unit
- Logs: Journald (`journalctl -u license-server`)
- Status: `systemctl status license-server`

## Client Integration

This server is designed to work with the Geo SCADA DB API client-side license system:
- Client activates licenses via `POST /api/v1/licenses/activate`
- Client validates licenses periodically via `POST /api/v1/licenses/validate`
- Client expects responses in specific format (see `models.py::LicenseResponse`)
