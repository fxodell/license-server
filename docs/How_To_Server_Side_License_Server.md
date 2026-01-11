# How To: Server-Side License Server Setup on Google Compute Engine

This guide provides step-by-step instructions for setting up the license server on Google Compute Engine (GCE) for the `nfm-vpc-host-nonprod` project.

## Table of Contents

1. [Prerequisites](#prerequisites)
2. [Quick Start (Automated)](#quick-start-automated)
3. [Manual Setup Steps](#manual-setup-steps)
4. [Configuration](#configuration)
5. [Testing](#testing)
6. [Maintenance](#maintenance)
7. [Troubleshooting](#troubleshooting)
8. [Cost Estimate](#cost-estimate)

## Prerequisites

### Required Tools

- **gcloud CLI**: Install from [Google Cloud SDK](https://cloud.google.com/sdk/docs/install)
- **Project Access**: Access to GCP project `nfm-vpc-host-nonprod`
- **Authentication**: Authenticated with `gcloud auth login` and project set

### Verify Prerequisites

```bash
# Check gcloud installation
gcloud version

# Check authentication
gcloud auth list

# Set project
gcloud config set project nfm-vpc-host-nonprod

# Verify project access
gcloud projects describe nfm-vpc-host-nonprod
```

## Quick Start (Automated)

### Step 1: Run Automated Setup Script

The automated script creates the GCE instance and sets up the license server:

```bash
# From project root directory
cd scripts

# Run the automated setup (will prompt for confirmation)
./setup_license_server_gce.sh nfm-vpc-host-nonprod
```

**What the script does:**
1. Creates GCE instance (e2-micro, Ubuntu 22.04 LTS)
2. Configures firewall rules (HTTP, HTTPS, SSH)
3. Installs system dependencies (Python 3.11, PostgreSQL, Nginx, etc.)
4. Creates application user and directories
5. Sets up systemd service
6. Deploys license server application
7. Creates initial configuration
8. Starts the service

### Step 2: Configure Environment Variables

SSH into the instance and update the `.env` file:

```bash
# Get instance IP
gcloud compute instances describe license-server \
    --zone=us-central1-a \
    --format="get(networkInterfaces[0].accessConfigs[0].natIP)"

# SSH into instance
gcloud compute ssh license-server --zone=us-central1-a

# Edit environment file
sudo nano /etc/license-server/.env
```

**Required Configuration:**

```env
# Database (SQLite for simple setup, or PostgreSQL for production)
DATABASE_URL=sqlite:///opt/license-server/license.db

# For PostgreSQL (recommended for production):
# DATABASE_URL=postgresql://license_user:secure_password@localhost/license_db

# Secret key for admin authentication (generate with: openssl rand -hex 32)
SECRET_KEY=your-secret-key-here-change-in-production

# Admin credentials (CHANGE IN PRODUCTION!)
ADMIN_USERNAME=admin
ADMIN_PASSWORD=your-secure-admin-password-here

# Server configuration
SERVER_PORT=8000
CORS_ORIGINS=*

# Optional: PostgreSQL settings (if using PostgreSQL)
# POSTGRES_USER=license_user
# POSTGRES_PASSWORD=secure_password
# POSTGRES_DB=license_db
```

**Generate secure values:**

```bash
# Generate SECRET_KEY
openssl rand -hex 32

# Generate secure password
openssl rand -base64 24
```

### Step 3: Restart Service

```bash
# Restart service to apply new configuration
sudo systemctl restart license-server

# Check status
sudo systemctl status license-server

# View logs
sudo journalctl -u license-server -f
```

### Step 4: Test the Installation

```bash
# Test health endpoint (from your local machine or instance)
curl http://<INSTANCE_IP>:8000/api/v1/health

# Expected response:
# {"status":"ok","database":"connected"}
```

## Manual Setup Steps

If you prefer to set up manually or the automated script fails, follow these steps:

### Step 1: Create GCE Instance

```bash
# Set variables
PROJECT_ID="nfm-vpc-host-nonprod"
INSTANCE_NAME="license-server"
ZONE="us-central1-a"
MACHINE_TYPE="e2-micro"

# Create instance
gcloud compute instances create "$INSTANCE_NAME" \
    --project="$PROJECT_ID" \
    --zone="$ZONE" \
    --machine-type="$MACHINE_TYPE" \
    --image-family=ubuntu-2204-lts \
    --image-project=ubuntu-os-cloud \
    --boot-disk-size=20GB \
    --boot-disk-type=pd-standard \
    --tags=http-server,https-server \
    --metadata-from-file startup-script=scripts/setup_gce.sh \
    --scopes=https://www.googleapis.com/auth/cloud-platform
```

### Step 2: Configure Firewall Rules

```bash
# Allow HTTP
gcloud compute firewall-rules create allow-http \
    --project="$PROJECT_ID" \
    --allow tcp:80 \
    --source-ranges 0.0.0.0/0 \
    --target-tags http-server \
    --description "Allow HTTP traffic"

# Allow HTTPS
gcloud compute firewall-rules create allow-https \
    --project="$PROJECT_ID" \
    --allow tcp:443 \
    --source-ranges 0.0.0.0/0 \
    --target-tags https-server \
    --description "Allow HTTPS traffic"
```

### Step 3: Wait for Startup Script

Wait 2-3 minutes for the startup script to complete, then SSH into the instance:

```bash
gcloud compute ssh "$INSTANCE_NAME" --zone="$ZONE"
```

### Step 4: Install Application

```bash
# Switch to application user
sudo su - license-server

# Create application directory (if not exists)
mkdir -p /opt/license-server
cd /opt/license-server

# Copy application files (from your local machine)
# Option A: Using gcloud compute scp
gcloud compute scp --zone=us-central1-a --recurse \
    license_server/src/ \
    license_server/pyproject.toml \
    license_server/requirements.txt \
    license-server:/tmp/license-server-deploy/

# Then on the instance:
sudo cp -r /tmp/license-server-deploy/* /opt/license-server/
sudo chown -R license-server:license-server /opt/license-server

# Option B: Clone from git (if repository is accessible)
# git clone <repository-url> /opt/license-server

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
pip install -e .
```

### Step 5: Configure Environment

```bash
# Create .env file
sudo nano /etc/license-server/.env

# Add configuration (see Configuration section above)
# Save and exit (Ctrl+X, Y, Enter)

# Set permissions
sudo chown license-server:license-server /etc/license-server/.env
sudo chmod 600 /etc/license-server/.env
```

### Step 6: Start Service

```bash
# Reload systemd
sudo systemctl daemon-reload

# Start service
sudo systemctl start license-server

# Enable service (start on boot)
sudo systemctl enable license-server

# Check status
sudo systemctl status license-server
```

## Configuration

### Database Options

#### Option 1: SQLite (Simple, Development)

```env
DATABASE_URL=sqlite:///opt/license-server/license.db
```

**Pros:**
- Simple setup, no additional service
- Good for low-traffic scenarios
- Automatic backups with file system backups

**Cons:**
- Not ideal for high concurrency
- Limited scalability

#### Option 2: PostgreSQL (Recommended for Production)

```bash
# On the instance, install PostgreSQL
sudo apt-get update
sudo apt-get install -y postgresql postgresql-contrib

# Create database and user
sudo -u postgres psql << EOF
CREATE DATABASE license_db;
CREATE USER license_user WITH PASSWORD 'secure_password_here';
GRANT ALL PRIVILEGES ON DATABASE license_db TO license_user;
\q
EOF

# Update .env
DATABASE_URL=postgresql://license_user:secure_password@localhost/license_db
```

**Pros:**
- Better for production workloads
- Better concurrency handling
- Easier backup and replication

### SSL/TLS Setup (Optional but Recommended)

For production, set up HTTPS with Let's Encrypt:

```bash
# Install certbot (already installed by setup script)
sudo certbot --nginx -d your-domain.com

# Or manually configure Nginx reverse proxy
sudo nano /etc/nginx/sites-available/license-server
```

**Nginx Configuration:**

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

### Security Hardening

1. **Change Default Passwords:**
   ```bash
   # Update admin password in .env
   sudo nano /etc/license-server/.env
   ```

2. **Restrict CORS Origins:**
   ```env
   CORS_ORIGINS=https://your-domain.com,https://another-domain.com
   ```

3. **Firewall Rules:**
   - Only allow necessary ports (80, 443, 22)
   - Consider restricting SSH to specific IP ranges

4. **Regular Updates:**
   ```bash
   sudo apt-get update && sudo apt-get upgrade -y
   ```

## Testing

### Test Public Endpoints

```bash
# Health check
curl http://<INSTANCE_IP>:8000/api/v1/health

# Activate license (requires valid license key)
curl -X POST http://<INSTANCE_IP>:8000/api/v1/licenses/activate \
  -H "Content-Type: application/json" \
  -d '{
    "license_key": "GEO-XXXX-XXXX-XXXX-XXXX",
    "machine_id": "test-machine-id"
  }'

# Validate license
curl -X POST http://<INSTANCE_IP>:8000/api/v1/licenses/validate \
  -H "Content-Type: application/json" \
  -d '{
    "license_key": "GEO-XXXX-XXXX-XXXX-XXXX",
    "machine_id": "test-machine-id"
  }'
```

### Test Admin Endpoints

```bash
# Get license details (requires admin authentication)
curl -u admin:password http://<INSTANCE_IP>:8000/api/v1/licenses/GEO-XXXX-XXXX-XXXX-XXXX

# Revoke license
curl -X POST -u admin:password \
  http://<INSTANCE_IP>:8000/api/v1/licenses/GEO-XXXX-XXXX-XXXX-XXXX/revoke

# Extend license
curl -X POST -u admin:password \
  -H "Content-Type: application/json" \
  -d '{"new_expires_at": "2026-12-31T23:59:59Z"}' \
  http://<INSTANCE_IP>:8000/api/v1/licenses/GEO-XXXX-XXXX-XXXX-XXXX/extend
```

### Create Test License

Use Python to create a test license:

```bash
# SSH into instance
gcloud compute ssh license-server --zone=us-central1-a

# Run Python
sudo -u license-server /opt/license-server/venv/bin/python3
```

```python
from license_server.database import SessionLocal
from license_server.services import create_trial_license

db = SessionLocal()
try:
    license_key = create_trial_license(db, days=30)
    print(f"Created trial license: {license_key}")
finally:
    db.close()
```

## Maintenance

### View Logs

```bash
# Service logs
sudo journalctl -u license-server -f

# Application logs (if configured)
tail -f /var/log/license-server/app.log

# Setup logs
cat /var/log/license-server-setup.log
```

### Backup Database

#### SQLite Backup

```bash
# Manual backup
sudo -u license-server cp /opt/license-server/license.db \
    /opt/license-server/license.db.backup.$(date +%Y%m%d)

# Automated daily backup (add to crontab)
sudo crontab -e -u license-server

# Add line:
0 2 * * * cp /opt/license-server/license.db /opt/license-server/backups/license.db.$(date +\%Y\%m\%d)
```

#### PostgreSQL Backup

```bash
# Manual backup
sudo -u postgres pg_dump license_db > /opt/license-server/backups/license_db_$(date +%Y%m%d).sql

# Automated backup script
sudo nano /usr/local/bin/backup-license-db.sh
```

```bash
#!/bin/bash
BACKUP_DIR="/opt/license-server/backups"
DATE=$(date +%Y%m%d_%H%M%S)
sudo -u postgres pg_dump license_db | gzip > "$BACKUP_DIR/license_db_$DATE.sql.gz"
# Keep only last 30 days
find "$BACKUP_DIR" -name "license_db_*.sql.gz" -mtime +30 -delete
```

### Update Application

```bash
# SSH into instance
gcloud compute ssh license-server --zone=us-central1-a

# Stop service
sudo systemctl stop license-server

# Update application files (copy new version)
# ... (copy new files)

# Update dependencies
cd /opt/license-server
sudo -u license-server source venv/bin/activate
sudo -u license-server pip install -r requirements.txt --upgrade
sudo -u license-server pip install -e . --upgrade

# Run database migrations (if using Alembic)
# sudo -u license-server venv/bin/alembic upgrade head

# Start service
sudo systemctl start license-server

# Check status
sudo systemctl status license-server
```

### Restart Service

```bash
sudo systemctl restart license-server
sudo systemctl status license-server
```

## Troubleshooting

### Service Won't Start

```bash
# Check service status
sudo systemctl status license-server

# Check logs
sudo journalctl -u license-server -n 50

# Common issues:
# 1. Missing .env file
# 2. Invalid DATABASE_URL
# 3. Permission issues
# 4. Port already in use
```

### Database Connection Issues

```bash
# Test SQLite database
sudo -u license-server sqlite3 /opt/license-server/license.db ".tables"

# Test PostgreSQL connection
sudo -u postgres psql -d license_db -c "SELECT 1;"

# Check database permissions
sudo -u postgres psql -c "\du"
```

### Port Already in Use

```bash
# Check what's using port 8000
sudo netstat -tlnp | grep 8000

# Change port in .env and restart
sudo nano /etc/license-server/.env
# Set SERVER_PORT=8001
sudo systemctl restart license-server
```

### Cannot Connect from Outside

1. **Check Firewall Rules:**
   ```bash
   gcloud compute firewall-rules list --project=nfm-vpc-host-nonprod
   ```

2. **Check Instance Tags:**
   ```bash
   gcloud compute instances describe license-server \
       --zone=us-central1-a \
       --format="get(tags.items)"
   ```

3. **Verify Service is Running:**
   ```bash
   # On instance
   curl http://localhost:8000/api/v1/health
   ```

## Cost Estimate

### Monthly Costs for License Server

Based on Google Cloud Pricing (as of 2025):

#### e2-micro Instance (Recommended)
- **Instance**: ~$6.11/month (1 vCPU, 1 GB RAM)
- **Disk (20 GB standard)**: ~$3.00/month
- **Network Egress**: ~$0.12/GB (first 1 GB free, typical usage ~$1-2/month)
- **Total**: **~$10-11/month**

#### e2-small Instance (If more resources needed)
- **Instance**: ~$12.21/month (2 vCPU, 2 GB RAM)
- **Disk (20 GB standard)**: ~$3.00/month
- **Network Egress**: ~$1-2/month
- **Total**: **~$16-17/month**

#### Additional Costs (Optional)
- **PostgreSQL (Cloud SQL)**: ~$7-15/month for db-f1-micro
- **Static IP (if reserved)**: ~$1.46/month
- **SSL Certificate**: Free (Let's Encrypt)

### Cost Optimization Tips

1. **Use Preemptible Instances**: 80% discount, but instance can be terminated
2. **Commit to 1-year or 3-year**: Save up to 57% on compute costs
3. **Use Always Free Tier**: e2-micro in us-central1-a may qualify (subject to GCP policy)
4. **Monitor Usage**: Set up billing alerts in GCP Console

### Estimated Annual Cost
- **e2-micro setup**: ~$120-132/year
- **e2-small setup**: ~$192-204/year

## Next Steps

1. **Configure DNS**: Point your domain to the instance IP
2. **Setup SSL**: Configure Let's Encrypt with Certbot
3. **Configure Nginx**: Set up reverse proxy (optional)
4. **Create Initial Licenses**: Use admin endpoints or Python scripts
5. **Setup Monitoring**: Configure uptime monitoring (e.g., UptimeRobot)
6. **Setup Backups**: Configure automated database backups
7. **Document Access**: Share admin credentials securely with team

## Additional Resources

- [License Server README](../license_server/README.md)
- [GCP Documentation](https://cloud.google.com/compute/docs)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)

