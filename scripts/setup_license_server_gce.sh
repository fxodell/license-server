#!/bin/bash
# Automated setup script for license server on Google Compute Engine
# Project: nfm-vpc-host-nonprod
# Usage: ./setup_license_server_gce.sh [PROJECT_ID] [INSTANCE_NAME] [ZONE]

set -e

# Configuration
PROJECT_ID="${1:-nfm-vpc-host-nonprod}"
INSTANCE_NAME="${2:-license-server}"
ZONE="${3:-us-central1-a}"
MACHINE_TYPE="${MACHINE_TYPE:-e2-micro}"
IMAGE_FAMILY="${IMAGE_FAMILY:-ubuntu-2204-lts}"
IMAGE_PROJECT="${IMAGE_PROJECT:-ubuntu-os-cloud}"
BOOT_DISK_SIZE="${BOOT_DISK_SIZE:-20GB}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Script directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}License Server GCE Setup${NC}"
echo -e "${BLUE}Project: $PROJECT_ID${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""

# Check if gcloud is installed
if ! command -v gcloud &> /dev/null; then
    echo -e "${RED}Error: gcloud CLI is not installed.${NC}"
    echo "Install from: https://cloud.google.com/sdk/docs/install"
    exit 1
fi

# Set the project
echo -e "${GREEN}Setting GCP project...${NC}"
gcloud config set project "$PROJECT_ID" --quiet

# Verify project access
if ! gcloud projects describe "$PROJECT_ID" &> /dev/null; then
    echo -e "${RED}Error: Cannot access project $PROJECT_ID${NC}"
    echo "Verify you have access and authentication:"
    echo "  gcloud auth login"
    exit 1
fi

echo -e "${GREEN}✓ Project access verified${NC}"

# Check if instance already exists
if gcloud compute instances describe "$INSTANCE_NAME" --zone="$ZONE" &> /dev/null; then
    echo -e "${YELLOW}Warning: Instance $INSTANCE_NAME already exists in zone $ZONE${NC}"
    read -p "Do you want to delete and recreate it? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo -e "${YELLOW}Deleting existing instance...${NC}"
        gcloud compute instances delete "$INSTANCE_NAME" --zone="$ZONE" --quiet
    else
        echo "Aborting. Use existing instance or delete manually."
        exit 1
    fi
fi

# Step 1: Create GCE instance
echo -e "${GREEN}Step 1: Creating GCE instance...${NC}"
echo "  Instance Name: $INSTANCE_NAME"
echo "  Zone: $ZONE"
echo "  Machine Type: $MACHINE_TYPE"
echo "  Boot Disk: $BOOT_DISK_SIZE"

# Check if setup_gce.sh exists
STARTUP_SCRIPT="$SCRIPT_DIR/setup_gce.sh"
if [ ! -f "$STARTUP_SCRIPT" ]; then
    echo -e "${RED}Error: Startup script not found: $STARTUP_SCRIPT${NC}"
    exit 1
fi

gcloud compute instances create "$INSTANCE_NAME" \
    --project="$PROJECT_ID" \
    --zone="$ZONE" \
    --machine-type="$MACHINE_TYPE" \
    --image-family="$IMAGE_FAMILY" \
    --image-project="$IMAGE_PROJECT" \
    --boot-disk-size="$BOOT_DISK_SIZE" \
    --boot-disk-type=pd-standard \
    --tags=http-server,https-server \
    --metadata-from-file startup-script="$STARTUP_SCRIPT" \
    --scopes=https://www.googleapis.com/auth/cloud-platform \
    --quiet

echo -e "${GREEN}✓ Instance created${NC}"

# Step 2: Configure firewall rules
echo -e "${GREEN}Step 2: Configuring firewall rules...${NC}"

# HTTP firewall rule
if ! gcloud compute firewall-rules describe allow-http --project="$PROJECT_ID" &> /dev/null; then
    echo "  Creating HTTP firewall rule..."
    gcloud compute firewall-rules create allow-http \
        --project="$PROJECT_ID" \
        --allow tcp:80 \
        --source-ranges 0.0.0.0/0 \
        --target-tags http-server \
        --description "Allow HTTP traffic to license server" \
        --quiet
    echo -e "${GREEN}  ✓ HTTP rule created${NC}"
else
    echo -e "${YELLOW}  HTTP firewall rule already exists${NC}"
fi

# HTTPS firewall rule
if ! gcloud compute firewall-rules describe allow-https --project="$PROJECT_ID" &> /dev/null; then
    echo "  Creating HTTPS firewall rule..."
    gcloud compute firewall-rules create allow-https \
        --project="$PROJECT_ID" \
        --allow tcp:443 \
        --source-ranges 0.0.0.0/0 \
        --target-tags https-server \
        --description "Allow HTTPS traffic to license server" \
        --quiet
    echo -e "${GREEN}  ✓ HTTPS rule created${NC}"
else
    echo -e "${YELLOW}  HTTPS firewall rule already exists${NC}"
fi

# License Server API firewall rule (port 8000)
if ! gcloud compute firewall-rules describe allow-license-server-8000 --project="$PROJECT_ID" &> /dev/null; then
    echo "  Creating License Server API firewall rule..."
    gcloud compute firewall-rules create allow-license-server-8000 \
        --project="$PROJECT_ID" \
        --allow tcp:8000 \
        --source-ranges 0.0.0.0/0 \
        --target-tags http-server \
        --description "Allow License Server API port 8000" \
        --quiet
    echo -e "${GREEN}  ✓ License Server API rule created${NC}"
else
    echo -e "${YELLOW}  License Server API firewall rule already exists${NC}"
fi

# Step 3: Wait for startup script to complete
echo -e "${GREEN}Step 3: Waiting for instance startup...${NC}"
echo "  This may take 2-3 minutes..."
sleep 10

# Poll instance status
MAX_WAIT=300  # 5 minutes
ELAPSED=0
while [ $ELAPSED -lt $MAX_WAIT ]; do
    STATUS=$(gcloud compute instances describe "$INSTANCE_NAME" \
        --zone="$ZONE" \
        --format="get(status)" 2>/dev/null || echo "UNKNOWN")
    
    if [ "$STATUS" = "RUNNING" ]; then
        echo -e "${GREEN}  ✓ Instance is running${NC}"
        break
    fi
    
    echo -n "."
    sleep 5
    ELAPSED=$((ELAPSED + 5))
done

if [ "$STATUS" != "RUNNING" ]; then
    echo -e "${RED}  ✗ Instance did not start in time${NC}"
    echo "  Check instance status manually:"
    echo "    gcloud compute instances describe $INSTANCE_NAME --zone=$ZONE"
    exit 1
fi

# Wait a bit more for startup script
echo "  Waiting for startup script to complete..."
sleep 60

# Step 4: Deploy application
echo -e "${GREEN}Step 4: Deploying application...${NC}"

# Check if src directory exists
if [ ! -d "$PROJECT_ROOT/src" ]; then
    echo -e "${RED}Error: src directory not found in $PROJECT_ROOT${NC}"
    exit 1
fi

# Copy application files
echo "  Copying application files..."
gcloud compute scp --zone="$ZONE" --recurse \
    "$PROJECT_ROOT/src/" \
    "$PROJECT_ROOT/pyproject.toml" \
    "$PROJECT_ROOT/requirements.txt" \
    "$INSTANCE_NAME:/tmp/license-server-deploy/" \
    --quiet

# Run deployment commands on instance
echo "  Installing dependencies..."
gcloud compute ssh "$INSTANCE_NAME" --zone="$ZONE" --command "
    set -e
    
    # Move files to application directory
    sudo rm -rf /opt/license-server/*
    sudo cp -r /tmp/license-server-deploy/* /opt/license-server/
    sudo chown -R license-server:license-server /opt/license-server
    
    # Create virtual environment
    cd /opt/license-server
    sudo -u license-server python3.11 -m venv venv
    
    # Install dependencies
    sudo -u license-server /opt/license-server/venv/bin/pip install --upgrade pip --quiet
    sudo -u license-server /opt/license-server/venv/bin/pip install -r requirements.txt --quiet
    sudo -u license-server /opt/license-server/venv/bin/pip install -e . --quiet
    
    # Cleanup
    sudo rm -rf /tmp/license-server-deploy
" --quiet

echo -e "${GREEN}  ✓ Application deployed${NC}"

# Step 5: Create initial configuration
echo -e "${GREEN}Step 5: Creating initial configuration...${NC}"

# Generate secure values
SECRET_KEY=$(openssl rand -hex 32 2>/dev/null || echo "CHANGE_ME_$(date +%s)")
ADMIN_PASSWORD=$(openssl rand -base64 24 2>/dev/null || echo "changeme")

gcloud compute ssh "$INSTANCE_NAME" --zone="$ZONE" --command "
    set -e
    
    # Create .env file
    sudo tee /etc/license-server/.env > /dev/null << 'ENVEOF'
DATABASE_URL=sqlite:///opt/license-server/license.db
SECRET_KEY=$SECRET_KEY
ADMIN_USERNAME=admin
ADMIN_PASSWORD=$ADMIN_PASSWORD
SERVER_PORT=8000
CORS_ORIGINS=*
ENVEOF
    
    sudo chown license-server:license-server /etc/license-server/.env
    sudo chmod 600 /etc/license-server/.env
    
    echo 'Configuration file created'
" --quiet

echo -e "${GREEN}  ✓ Configuration created${NC}"
echo -e "${YELLOW}  ⚠ IMPORTANT: Update /etc/license-server/.env with secure passwords!${NC}"

# Step 6: Start service
echo -e "${GREEN}Step 6: Starting service...${NC}"

gcloud compute ssh "$INSTANCE_NAME" --zone="$ZONE" --command "
    set -e
    
    # Reload systemd
    sudo systemctl daemon-reload
    
    # Start service
    sudo systemctl start license-server
    
    # Enable service
    sudo systemctl enable license-server
    
    # Wait a moment
    sleep 2
    
    # Check status
    sudo systemctl status license-server --no-pager | head -10
" --quiet

echo -e "${GREEN}  ✓ Service started${NC}"

# Get instance IP
EXTERNAL_IP=$(gcloud compute instances describe "$INSTANCE_NAME" \
    --zone="$ZONE" \
    --format="get(networkInterfaces[0].accessConfigs[0].natIP)")

# Step 7: Test health endpoint
echo -e "${GREEN}Step 7: Testing health endpoint...${NC}"
sleep 5

HEALTH_CHECK=$(curl -s -w "%{http_code}" -o /dev/null --max-time 10 \
    "http://$EXTERNAL_IP:8000/api/v1/health" || echo "000")

if [ "$HEALTH_CHECK" = "200" ]; then
    echo -e "${GREEN}  ✓ Health check passed${NC}"
else
    echo -e "${YELLOW}  ⚠ Health check returned status: $HEALTH_CHECK${NC}"
    echo "  Service may still be starting. Check logs:"
    echo "    gcloud compute ssh $INSTANCE_NAME --zone=$ZONE --command 'sudo journalctl -u license-server -n 20'"
fi

# Summary
echo ""
echo -e "${BLUE}========================================${NC}"
echo -e "${GREEN}Setup Complete!${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""
echo -e "${GREEN}Instance Details:${NC}"
echo "  Name: $INSTANCE_NAME"
echo "  Zone: $ZONE"
echo "  External IP: $EXTERNAL_IP"
echo ""
echo -e "${GREEN}Service Endpoints:${NC}"
echo "  Health: http://$EXTERNAL_IP:8000/api/v1/health"
echo "  Activate: http://$EXTERNAL_IP:8000/api/v1/licenses/activate"
echo "  Validate: http://$EXTERNAL_IP:8000/api/v1/licenses/validate"
echo ""
echo -e "${GREEN}Admin Endpoints (HTTP Basic Auth):${NC}"
echo "  Get License: http://$EXTERNAL_IP:8000/api/v1/licenses/{license_key}"
echo "  Revoke: http://$EXTERNAL_IP:8000/api/v1/licenses/{license_key}/revoke"
echo "  Extend: http://$EXTERNAL_IP:8000/api/v1/licenses/{license_key}/extend"
echo ""
echo -e "${YELLOW}Next Steps:${NC}"
echo "1. SSH into instance:"
echo "     gcloud compute ssh $INSTANCE_NAME --zone=$ZONE"
echo ""
echo "2. Update configuration with secure passwords:"
echo "     sudo nano /etc/license-server/.env"
echo "     # Change ADMIN_PASSWORD and SECRET_KEY"
echo ""
echo "3. Restart service:"
echo "     sudo systemctl restart license-server"
echo ""
echo "4. Test endpoints:"
echo "     curl http://$EXTERNAL_IP:8000/api/v1/health"
echo ""
echo "5. View logs:"
echo "     sudo journalctl -u license-server -f"
echo ""
echo -e "${BLUE}Documentation:${NC}"
echo "  See docs/How_To_Server_Side_License_Server.md for detailed instructions"
echo ""

