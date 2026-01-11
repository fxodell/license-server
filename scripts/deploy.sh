#!/bin/bash
# Deploys license server to GCE instance
# Usage: ./deploy.sh [INSTANCE_NAME] [ZONE]

set -e

# Configuration
INSTANCE_NAME="${1:-license-server}"
ZONE="${2:-us-central1-a}"
APP_DIR="/opt/license-server"
REMOTE_USER="license-server"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check if gcloud is installed
if ! command -v gcloud &> /dev/null; then
    echo -e "${RED}Error: gcloud CLI is not installed.${NC}"
    exit 1
fi

# Check if instance exists
if ! gcloud compute instances describe "$INSTANCE_NAME" --zone="$ZONE" &> /dev/null; then
    echo -e "${RED}Error: Instance $INSTANCE_NAME not found in zone $ZONE${NC}"
    echo "Create it first with: ./scripts/create_gce_instance.sh"
    exit 1
fi

echo -e "${GREEN}Deploying license server to $INSTANCE_NAME...${NC}"

# Check if src directory exists
if [ ! -d "src" ]; then
    echo -e "${RED}Error: src directory not found.${NC}"
    echo "This script should be run from the project root."
    exit 1
fi

# Copy application files to instance
echo -e "${GREEN}Copying application files...${NC}"
gcloud compute scp --zone="$ZONE" --recurse \
    src/ \
    pyproject.toml \
    requirements.txt \
    "$INSTANCE_NAME:/tmp/license-server-deploy/"

# Run deployment commands on instance
echo -e "${GREEN}Installing dependencies and setting up service...${NC}"
gcloud compute ssh "$INSTANCE_NAME" --zone="$ZONE" --command "
    set -e
    
    # Move files to application directory
    sudo rm -rf $APP_DIR/*
    sudo cp -r /tmp/license-server-deploy/* $APP_DIR/
    sudo chown -R $REMOTE_USER:$REMOTE_USER $APP_DIR
    
    # Create virtual environment
    cd $APP_DIR
    sudo -u $REMOTE_USER python3.11 -m venv venv
    
    # Install dependencies
    sudo -u $REMOTE_USER $APP_DIR/venv/bin/pip install --upgrade pip
    sudo -u $REMOTE_USER $APP_DIR/venv/bin/pip install -r requirements.txt
    sudo -u $REMOTE_USER $APP_DIR/venv/bin/pip install -e .
    
    # Run database migrations (if using Alembic)
    if [ -f alembic.ini ]; then
        sudo -u $REMOTE_USER $APP_DIR/venv/bin/alembic upgrade head
    fi
    
    # Create .env file if it doesn't exist
    if [ ! -f /etc/license-server/.env ]; then
        SECRET_KEY=\$(openssl rand -hex 32)
        sudo tee /etc/license-server/.env > /dev/null << ENVEOF
DATABASE_URL=sqlite:///opt/license-server/license.db
SECRET_KEY=\$SECRET_KEY
ADMIN_USERNAME=admin
ADMIN_PASSWORD=changeme
SERVER_PORT=8000
CORS_ORIGINS=*
ENVEOF
        sudo chown license-server:license-server /etc/license-server/.env
        sudo chmod 600 /etc/license-server/.env
        echo 'Created /etc/license-server/.env (CHANGE ADMIN_PASSWORD!)'
    fi
    
    # Restart service
    sudo systemctl daemon-reload
    sudo systemctl restart license-server
    sudo systemctl enable license-server
    
    # Check service status
    sleep 2
    sudo systemctl status license-server --no-pager
"

# Get instance IP
EXTERNAL_IP=$(gcloud compute instances describe "$INSTANCE_NAME" \
    --zone="$ZONE" \
    --format="get(networkInterfaces[0].accessConfigs[0].natIP)")

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Deployment completed!${NC}"
echo -e "${GREEN}========================================${NC}"
echo "Instance: $INSTANCE_NAME"
echo "External IP: $EXTERNAL_IP"
echo ""
echo "Service endpoints:"
echo "  Health: http://$EXTERNAL_IP:8000/api/v1/health"
echo "  Activate: http://$EXTERNAL_IP:8000/api/v1/licenses/activate"
echo "  Validate: http://$EXTERNAL_IP:8000/api/v1/licenses/validate"
echo ""
echo "Next steps:"
echo "1. Update /etc/license-server/.env with production settings"
echo "2. Configure Nginx reverse proxy (optional)"
echo "3. Setup SSL certificate with Let's Encrypt"
echo "4. Test endpoints"
echo ""
echo "To view logs:"
echo "  gcloud compute ssh $INSTANCE_NAME --zone=$ZONE --command 'sudo journalctl -u license-server -f'"

