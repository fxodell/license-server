# License Server Troubleshooting Guide

## Health Endpoint Not Accessible

If `http://<IP>:8000/api/v1/health` is not accessible, check the following:

### 1. Check GCP Firewall Rules

The GCP firewall rule for port 8000 must be created:

```bash
# Check if firewall rule exists
gcloud compute firewall-rules list --project=nfm-vpc-host-nonprod | grep 8000

# Create firewall rule if missing
gcloud compute firewall-rules create allow-license-server-8000 \
    --project=nfm-vpc-host-nonprod \
    --allow tcp:8000 \
    --source-ranges 0.0.0.0/0 \
    --target-tags http-server \
    --description "Allow License Server API port 8000"
```

### 2. Check Instance Tags

The instance must have the `http-server` tag:

```bash
# Check instance tags
gcloud compute instances describe license-server \
    --zone=us-central1-a \
    --format="get(tags.items)"

# Add http-server tag if missing
gcloud compute instances add-tags license-server \
    --zone=us-central1-a \
    --tags http-server
```

### 3. Check UFW Firewall on Instance

Port 8000 must be allowed in UFW:

```bash
# SSH into instance
gcloud compute ssh license-server --zone=us-central1-a

# Check UFW status
sudo ufw status

# Allow port 8000 if not already allowed
sudo ufw allow 8000/tcp
sudo ufw reload
```

### 4. Check Service Status

Verify the service is running:

```bash
# SSH into instance
gcloud compute ssh license-server --zone=us-central1-a

# Check service status
sudo systemctl status license-server

# If not running, start it
sudo systemctl start license-server

# Check logs for errors
sudo journalctl -u license-server -n 50
```

### 5. Check Service is Listening on Port 8000

Verify the service is listening on the correct port:

```bash
# SSH into instance
gcloud compute ssh license-server --zone=us-central1-a

# Check if port 8000 is listening
sudo netstat -tlnp | grep 8000
# or
sudo ss -tlnp | grep 8000
```

### 6. Test Local Connectivity

Test if the service responds locally:

```bash
# SSH into instance
gcloud compute ssh license-server --zone=us-central1-a

# Test health endpoint locally
curl http://localhost:8000/api/v1/health
```

If this works but external access doesn't, the issue is with firewall rules.

## Quick Fix Script

Use the automated fix script:

```bash
cd /opt/license-server/scripts
./fix_license_server_access.sh [INSTANCE_NAME] [ZONE] [PROJECT_ID]
```

This script will:
1. Create GCP firewall rule for port 8000
2. Update UFW to allow port 8000
3. Check and restart service if needed
4. Verify service is listening on port 8000
5. Test local connectivity

## Common Issues

### Connection Timeout

**Symptoms:** `curl` times out when accessing `http://<IP>:8000/api/v1/health`

**Causes:**
- GCP firewall rule missing or not applied
- UFW blocking port 8000
- Service not running
- Wrong instance IP address

**Solution:**
1. Run the fix script: `./scripts/fix_license_server_access.sh`
2. Verify firewall rules: `gcloud compute firewall-rules list`
3. Check service status: `sudo systemctl status license-server`

### Service Not Running

**Symptoms:** Service shows as inactive or failed

**Causes:**
- Missing configuration file (`/etc/license-server/.env`)
- Invalid DATABASE_URL
- Permission issues
- Port already in use

**Solution:**
```bash
# Check logs
sudo journalctl -u license-server -n 50

# Check configuration
sudo cat /etc/license-server/.env

# Check port availability
sudo netstat -tlnp | grep 8000

# Restart service
sudo systemctl restart license-server
```

### Database Connection Errors

**Symptoms:** Health endpoint returns `"database": "disconnected"`

**Causes:**
- Database file doesn't exist (SQLite)
- Database permissions incorrect
- PostgreSQL not running

**Solution:**
```bash
# For SQLite
sudo -u license-server sqlite3 /opt/license-server/license.db ".tables"

# If missing, initialize
sudo -u license-server python3 -c "from license_server.database import init_db; init_db()"

# Check file permissions
ls -la /opt/license-server/license.db
```

### Permission Errors

**Symptoms:** Service fails to start with permission denied

**Causes:**
- Wrong file ownership
- Missing directories
- Wrong user in systemd service

**Solution:**
```bash
# Check ownership
sudo ls -la /opt/license-server/

# Fix ownership
sudo chown -R license-server:license-server /opt/license-server
sudo chown license-server:license-server /etc/license-server/.env

# Check service user
sudo systemctl cat license-server | grep User=
```

## Getting Help

If issues persist:

1. Collect service logs:
   ```bash
   sudo journalctl -u license-server -n 100 > license-server-logs.txt
   ```

2. Check system resources:
   ```bash
   free -h
   df -h
   top -bn1 | head -20
   ```

3. Verify network connectivity:
   ```bash
   ping -c 3 8.8.8.8
   curl -I https://www.google.com
   ```

