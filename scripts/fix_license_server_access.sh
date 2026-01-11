#!/bin/bash
# Fix license server access issues
# Usage: ./fix_license_server_access.sh [INSTANCE_NAME] [ZONE] [PROJECT_ID]

set -e

INSTANCE_NAME="${1:-license-server}"
ZONE="${2:-us-central1-a}"
PROJECT_ID="${3:-nfm-vpc-host-nonprod}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}Fixing License Server Access${NC}"
echo -e "${BLUE}========================================${NC}"
echo ""
echo "Instance: $INSTANCE_NAME"
echo "Zone: $ZONE"
echo "Project: $PROJECT_ID"
echo ""

# Step 1: Create GCP firewall rule for port 8000
echo -e "${GREEN}Step 1: Checking firewall rules...${NC}"

if ! gcloud compute firewall-rules describe allow-license-server-8000 --project="$PROJECT_ID" &> /dev/null; then
    echo "  Creating firewall rule for port 8000..."
    gcloud compute firewall-rules create allow-license-server-8000 \
        --project="$PROJECT_ID" \
        --allow tcp:8000 \
        --source-ranges 0.0.0.0/0 \
        --target-tags http-server \
        --description "Allow license server API port 8000" \
        --quiet
    echo -e "${GREEN}  ✓ Firewall rule created${NC}"
else
    echo -e "${YELLOW}  Firewall rule already exists${NC}"
fi

# Step 2: Check and update UFW on instance
echo -e "${GREEN}Step 2: Checking UFW firewall on instance...${NC}"

gcloud compute ssh "$INSTANCE_NAME" --zone="$ZONE" --command "
    set -e
    
    # Check if UFW is active
    if sudo ufw status | grep -q 'Status: active'; then
        echo '  UFW is active, checking port 8000...'
        if ! sudo ufw status | grep -q '8000/tcp'; then
            echo '  Adding UFW rule for port 8000...'
            sudo ufw allow 8000/tcp
            echo '  ✓ UFW rule added'
        else
            echo '  ✓ Port 8000 already allowed in UFW'
        fi
    else
        echo '  UFW is not active (disabled or not configured)'
    fi
" --quiet

# Step 3: Check service status
echo -e "${GREEN}Step 3: Checking service status...${NC}"

gcloud compute ssh "$INSTANCE_NAME" --zone="$ZONE" --command "
    set -e
    
    if sudo systemctl is-active --quiet license-server; then
        echo '  ✓ Service is running'
        sudo systemctl status license-server --no-pager | head -5
    else
        echo '  ✗ Service is not running'
        echo '  Attempting to start service...'
        sudo systemctl start license-server || true
        sleep 2
        if sudo systemctl is-active --quiet license-server; then
            echo '  ✓ Service started successfully'
        else
            echo '  ✗ Service failed to start'
            echo '  Recent logs:'
            sudo journalctl -u license-server -n 20 --no-pager || true
        fi
    fi
" --quiet

# Step 4: Verify service is listening on port 8000
echo -e "${GREEN}Step 4: Verifying service is listening on port 8000...${NC}"

gcloud compute ssh "$INSTANCE_NAME" --zone="$ZONE" --command "
    set -e
    
    if sudo netstat -tlnp 2>/dev/null | grep -q ':8000 ' || sudo ss -tlnp 2>/dev/null | grep -q ':8000 '; then
        echo '  ✓ Service is listening on port 8000'
        sudo netstat -tlnp 2>/dev/null | grep ':8000 ' || sudo ss -tlnp 2>/dev/null | grep ':8000 '
    else
        echo '  ✗ Service is NOT listening on port 8000'
    fi
" --quiet

# Step 5: Test local connectivity
echo -e "${GREEN}Step 5: Testing local connectivity...${NC}"

LOCAL_TEST=$(gcloud compute ssh "$INSTANCE_NAME" --zone="$ZONE" --command "
    curl -s -w '%{http_code}' -o /dev/null --max-time 5 http://localhost:8000/api/v1/health 2>&1 || echo '000'
" --quiet | tail -1)

if [ "$LOCAL_TEST" = "200" ]; then
    echo -e "${GREEN}  ✓ Local health check passed (HTTP 200)${NC}"
elif [ "$LOCAL_TEST" = "000" ]; then
    echo -e "${RED}  ✗ Local health check failed (connection error)${NC}"
else
    echo -e "${YELLOW}  ⚠ Local health check returned HTTP $LOCAL_TEST${NC}"
fi

# Step 6: Get instance IP
EXTERNAL_IP=$(gcloud compute instances describe "$INSTANCE_NAME" \
    --zone="$ZONE" \
    --format="get(networkInterfaces[0].accessConfigs[0].natIP)" 2>/dev/null || echo "")

if [ -n "$EXTERNAL_IP" ]; then
    echo ""
    echo -e "${BLUE}========================================${NC}"
    echo -e "${GREEN}Summary${NC}"
    echo -e "${BLUE}========================================${NC}"
    echo ""
    echo "External IP: $EXTERNAL_IP"
    echo ""
    echo "Test from local machine:"
    echo "  curl http://$EXTERNAL_IP:8000/api/v1/health"
    echo ""
    echo "If still not working, check:"
    echo "  1. Service logs: gcloud compute ssh $INSTANCE_NAME --zone=$ZONE --command 'sudo journalctl -u license-server -n 50'"
    echo "  2. Service status: gcloud compute ssh $INSTANCE_NAME --zone=$ZONE --command 'sudo systemctl status license-server'"
    echo "  3. Network: gcloud compute ssh $INSTANCE_NAME --zone=$ZONE --command 'sudo netstat -tlnp | grep 8000'"
    echo ""
else
    echo -e "${YELLOW}Could not determine external IP${NC}"
fi

