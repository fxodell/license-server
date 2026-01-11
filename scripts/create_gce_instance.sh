#!/bin/bash
# Creates Google Compute Engine instance for license server
# Usage: ./create_gce_instance.sh [PROJECT_ID] [INSTANCE_NAME] [ZONE]

set -e

# Configuration (can be overridden via command line or environment)
PROJECT_ID="${1:-${GCP_PROJECT_ID}}"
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
NC='\033[0m' # No Color

# Check if gcloud is installed
if ! command -v gcloud &> /dev/null; then
    echo -e "${RED}Error: gcloud CLI is not installed.${NC}"
    echo "Install from: https://cloud.google.com/sdk/docs/install"
    exit 1
fi

# Check if PROJECT_ID is set
if [ -z "$PROJECT_ID" ]; then
    echo -e "${RED}Error: PROJECT_ID is required.${NC}"
    echo "Usage: $0 PROJECT_ID [INSTANCE_NAME] [ZONE]"
    echo "Or set GCP_PROJECT_ID environment variable"
    exit 1
fi

echo -e "${GREEN}Creating GCE instance for license server...${NC}"
echo "Project ID: $PROJECT_ID"
echo "Instance Name: $INSTANCE_NAME"
echo "Zone: $ZONE"
echo "Machine Type: $MACHINE_TYPE"
echo ""

# Set the project
gcloud config set project "$PROJECT_ID"

# Check if instance already exists
if gcloud compute instances describe "$INSTANCE_NAME" --zone="$ZONE" &> /dev/null; then
    echo -e "${YELLOW}Warning: Instance $INSTANCE_NAME already exists in zone $ZONE${NC}"
    read -p "Do you want to delete and recreate it? (y/N): " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        echo "Deleting existing instance..."
        gcloud compute instances delete "$INSTANCE_NAME" --zone="$ZONE" --quiet
    else
        echo "Aborting."
        exit 1
    fi
fi

# Create the instance
echo -e "${GREEN}Creating instance...${NC}"
gcloud compute instances create "$INSTANCE_NAME" \
    --project="$PROJECT_ID" \
    --zone="$ZONE" \
    --machine-type="$MACHINE_TYPE" \
    --image-family="$IMAGE_FAMILY" \
    --image-project="$IMAGE_PROJECT" \
    --boot-disk-size="$BOOT_DISK_SIZE" \
    --boot-disk-type=pd-standard \
    --tags=http-server,https-server \
    --metadata-from-file startup-script=scripts/setup_gce.sh \
    --scopes=https://www.googleapis.com/auth/cloud-platform

echo -e "${GREEN}Instance created successfully!${NC}"

# Create firewall rules if they don't exist
echo -e "${GREEN}Setting up firewall rules...${NC}"

if ! gcloud compute firewall-rules describe allow-http --project="$PROJECT_ID" &> /dev/null; then
    echo "Creating HTTP firewall rule..."
    gcloud compute firewall-rules create allow-http \
        --project="$PROJECT_ID" \
        --allow tcp:80 \
        --source-ranges 0.0.0.0/0 \
        --target-tags http-server \
        --description "Allow HTTP traffic to license server"
else
    echo "HTTP firewall rule already exists"
fi

if ! gcloud compute firewall-rules describe allow-https --project="$PROJECT_ID" &> /dev/null; then
    echo "Creating HTTPS firewall rule..."
    gcloud compute firewall-rules create allow-https \
        --project="$PROJECT_ID" \
        --allow tcp:443 \
        --source-ranges 0.0.0.0/0 \
        --target-tags https-server \
        --description "Allow HTTPS traffic to license server"
else
    echo "HTTPS firewall rule already exists"
fi

# Get instance IP
EXTERNAL_IP=$(gcloud compute instances describe "$INSTANCE_NAME" \
    --zone="$ZONE" \
    --format="get(networkInterfaces[0].accessConfigs[0].natIP)")

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Instance created successfully!${NC}"
echo -e "${GREEN}========================================${NC}"
echo "Instance Name: $INSTANCE_NAME"
echo "Zone: $ZONE"
echo "External IP: $EXTERNAL_IP"
echo ""
echo "Next steps:"
echo "1. Wait for instance to finish startup (2-3 minutes)"
echo "2. SSH into instance: gcloud compute ssh $INSTANCE_NAME --zone=$ZONE"
echo "3. Deploy application: ./scripts/deploy.sh"
echo ""
echo "To view instance details:"
echo "  gcloud compute instances describe $INSTANCE_NAME --zone=$ZONE"
echo ""
echo "To view logs:"
echo "  gcloud compute instances get-serial-port-output $INSTANCE_NAME --zone=$ZONE"

