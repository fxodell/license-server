#!/bin/bash
# Setup script run on GCE instance startup
# This script is executed automatically when the instance starts

set -e

# Log all output
exec > >(tee -a /var/log/license-server-setup.log)
exec 2>&1

echo "=========================================="
echo "License Server Setup Script"
echo "Started at: $(date)"
echo "=========================================="

# Update system packages
echo "Updating system packages..."
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get upgrade -y

# Install Python 3.11 and dependencies
echo "Installing Python 3.11..."
apt-get install -y software-properties-common
add-apt-repository -y ppa:deadsnakes/ppa
apt-get update -y
apt-get install -y python3.11 python3.11-venv python3.11-dev python3-pip

# Install system dependencies
echo "Installing system dependencies..."
apt-get install -y \
    build-essential \
    libpq-dev \
    curl \
    wget \
    git \
    nginx \
    certbot \
    python3-certbot-nginx \
    supervisor

# Create application user
echo "Creating application user..."
if ! id -u license-server &>/dev/null; then
    useradd -m -s /bin/bash -d /home/license-server license-server
    echo "User 'license-server' created"
else
    echo "User 'license-server' already exists"
fi

# Create application directory
echo "Creating application directory..."
mkdir -p /opt/license-server
chown license-server:license-server /opt/license-server

# Create log directory
echo "Creating log directory..."
mkdir -p /var/log/license-server
chown license-server:license-server /var/log/license-server

# Create configuration directory
echo "Creating configuration directory..."
mkdir -p /etc/license-server
chown license-server:license-server /etc/license-server

# Install PostgreSQL (optional - can use SQLite for simpler setup)
# Uncomment if you want to use PostgreSQL
# echo "Installing PostgreSQL..."
# apt-get install -y postgresql postgresql-contrib
# systemctl start postgresql
# systemctl enable postgresql

# Setup Nginx (will be configured by deploy script)
echo "Configuring Nginx..."
systemctl enable nginx
systemctl start nginx

# Setup firewall (UFW)
echo "Configuring firewall..."
ufw --force enable
ufw allow 22/tcp   # SSH
ufw allow 80/tcp   # HTTP
ufw allow 443/tcp  # HTTPS
ufw allow 8000/tcp # License Server API

# Create systemd service file template
echo "Creating systemd service file..."
cat > /etc/systemd/system/license-server.service << 'EOF'
[Unit]
Description=License Server API
After=network.target

[Service]
Type=simple
User=license-server
WorkingDirectory=/opt/license-server
Environment="PATH=/opt/license-server/venv/bin:/usr/local/bin:/usr/bin:/bin"
EnvironmentFile=/etc/license-server/.env
ExecStart=/opt/license-server/venv/bin/uvicorn license_server.main:app \
    --host 0.0.0.0 \
    --port 8000 \
    --workers 2
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal
SyslogIdentifier=license-server

[Install]
WantedBy=multi-user.target
EOF

# Reload systemd
systemctl daemon-reload

echo "=========================================="
echo "Setup completed at: $(date)"
echo "=========================================="
echo ""
echo "Next steps:"
echo "1. Deploy application files to /opt/license-server"
echo "2. Create /etc/license-server/.env with configuration"
echo "3. Start service: systemctl start license-server"
echo "4. Enable service: systemctl enable license-server"

