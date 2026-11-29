# Oracle Cloud Free Tier Deployment Guide

## Why Oracle Cloud?

Oracle Cloud offers the **most generous free tier** that's perfect for running our Loop Engineering system:

| Resource | Free Tier Allocation | Our Usage |
|----------|---------------------|-----------|
| **Compute** | 4 ARM CPUs, 24GB RAM | ✅ Plenty for Ollama + App |
| **Storage** | 200GB boot volume | ✅ More than enough |
| **Network** | 10TB/month outbound | ✅ Way more than needed |
| **Duration** | **Forever Free** | ✅ No expiration |

**Comparison with other clouds:**
- AWS Free Tier: 1GB RAM, expires after 12 months
- GCP Free Tier: 1GB RAM, limited hours
- Azure Free Tier: 1GB RAM, expires after 12 months
- **Oracle**: 24GB RAM, forever free ✅

---

## Prerequisites

- Credit/Debit card (for verification only - won't be charged)
- Email address
- Phone number

---

## Step 1: Create Oracle Cloud Account

### 1.1 Sign Up

1. Go to: https://www.oracle.com/cloud/free/
2. Click **"Start for free"**
3. Fill in your details:
   - Email address
   - Country
   - First/Last name
4. Verify your email

### 1.2 Complete Registration

1. Set your password
2. Enter phone number and verify via SMS
3. Enter payment info (verification only)
4. Select your **Home Region** (choose closest to you):
   - US East (Ashburn)
   - US West (Phoenix)
   - UK South (London)
   - Germany Central (Frankfurt)
   - etc.

> ⚠️ **Important**: Home region cannot be changed later. Choose wisely!

### 1.3 Wait for Account Activation

- Usually takes 5-15 minutes
- You'll receive an email when ready

---

## Step 2: Create ARM Compute Instance

### 2.1 Navigate to Compute

1. Log into Oracle Cloud Console: https://cloud.oracle.com
2. Click the hamburger menu (☰) → **Compute** → **Instances**
3. Click **"Create Instance"**

### 2.2 Configure Instance

**Name and Compartment:**
```
Name: loop-engineering-server
Compartment: (default)
```

**Placement:**
```
Availability Domain: AD-1 (or any available)
```

**Image and Shape:**
```
Image: Ubuntu 22.04 (Canonical Ubuntu)
Shape: Click "Change Shape"
  → Select "Ampere" (ARM)
  → Shape: VM.Standard.A1.Flex
  → OCPUs: 4
  → Memory: 24 GB
```

> 💡 This is the **free tier** ARM configuration!

**Networking:**
```
Virtual Cloud Network: Create new VCN
  Name: loop-engineering-vcn
Subnet: Create new public subnet
Public IPv4 address: Assign a public IPv4 address ✅
```

**Add SSH Keys:**
```
Option 1: Generate a key pair for me (download and save!)
Option 2: Upload public key files (if you have existing keys)
Option 3: Paste public keys
```

> ⚠️ **Critical**: Save your private key! You cannot retrieve it later.

### 2.3 Create Instance

1. Click **"Create"**
2. Wait 2-5 minutes for provisioning
3. Note the **Public IP Address** when ready

---

## Step 3: Configure Security Rules

### 3.1 Open Required Ports

1. Go to: **Networking** → **Virtual Cloud Networks**
2. Click your VCN (loop-engineering-vcn)
3. Click **Security Lists** → **Default Security List**
4. Click **"Add Ingress Rules"**

**Add these rules:**

| Source CIDR | Protocol | Dest Port | Description |
|-------------|----------|-----------|-------------|
| 0.0.0.0/0 | TCP | 8000 | API Server |
| 0.0.0.0/0 | TCP | 22 | SSH (already exists) |

### 3.2 Configure Ubuntu Firewall

After SSH'ing into your instance:

```bash
# Allow ports through Ubuntu firewall
sudo iptables -I INPUT -p tcp --dport 8000 -j ACCEPT
sudo iptables -I INPUT -p tcp --dport 22 -j ACCEPT

# Save rules to persist across reboots
sudo apt install -y iptables-persistent
sudo netfilter-persistent save
```

---

## Step 4: Connect to Your Instance

### 4.1 SSH Connection

```bash
# Set correct permissions on private key
chmod 400 ~/path/to/your-private-key.key

# Connect to instance
ssh -i ~/path/to/your-private-key.key ubuntu@<YOUR_PUBLIC_IP>
```

**Example:**
```bash
ssh -i ~/.ssh/oracle_key.key ubuntu@129.213.45.123
```

### 4.2 First-Time Setup

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install essential tools
sudo apt install -y git curl wget htop

# Check system resources
free -h    # Should show ~24GB RAM
nproc      # Should show 4 CPUs
df -h      # Should show ~45GB free on /
```

---

## Step 5: Install Dependencies

### 5.1 Install Python 3.11

```bash
# Add Python repository
sudo add-apt-repository ppa:deadsnakes/ppa -y
sudo apt update

# Install Python 3.11
sudo apt install -y python3.11 python3.11-venv python3.11-dev python3-pip

# Verify
python3.11 --version
```

### 5.2 Install Ollama

```bash
# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# Verify installation
ollama --version

# Start Ollama service
sudo systemctl enable ollama
sudo systemctl start ollama

# Check status
sudo systemctl status ollama
```

### 5.3 Pull AI Model

```bash
# Pull DeepSeek Coder (this takes 5-10 minutes)
ollama pull deepseek-coder:6.7b

# Verify model is available
ollama list

# Test the model
ollama run deepseek-coder:6.7b "Write hello world in Python"
```

---

## Step 6: Deploy Application

### 6.1 Clone Repository

```bash
# Create app directory
mkdir -p ~/apps
cd ~/apps

# Clone your repository (or upload files)
git clone https://github.com/YOUR_USERNAME/loop-engineering.git
cd loop-engineering

# Or if uploading manually:
# scp -i key.pem -r ./loop-engineering-project ubuntu@IP:~/apps/
```

### 6.2 Setup Python Environment

```bash
cd ~/apps/loop-engineering

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt
```

### 6.3 Configure Environment

```bash
# Create .env file from template
cp .env.example .env

# Edit with your values
nano .env
```

**Fill in your `.env`:**
```env
# GitHub (Required)
GITHUB_TOKEN=ghp_your_actual_token_here
GITHUB_OWNER=your_github_username
GITHUB_REPO=your_repository_name

# Slack (Optional)
SLACK_WEBHOOK_URL=https://hooks.slack.com/services/xxx/xxx/xxx

# Ollama (default is fine for local)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=deepseek-coder:6.7b

# API
API_HOST=0.0.0.0
API_PORT=8000

# Loop settings
LOOP_INTERVAL_MINUTES=2
MIN_CONFIDENCE_THRESHOLD=50
TARGET_CONFIDENCE_THRESHOLD=80
```

### 6.4 Test Manually

```bash
# Activate venv
source ~/apps/loop-engineering/venv/bin/activate

# Run the application
cd ~/apps/loop-engineering
python -m src.main

# In another terminal, test the API
curl http://localhost:8000/health
```

---

## Step 7: Setup Systemd Services

### 7.1 Create Service File

```bash
sudo nano /etc/systemd/system/loop-engineering.service
```

**Paste this content:**
```ini
[Unit]
Description=Loop Engineering - Autonomous Issue Detection
After=network.target ollama.service
Wants=ollama.service

[Service]
Type=simple
User=ubuntu
Group=ubuntu
WorkingDirectory=/home/ubuntu/apps/loop-engineering
Environment="PATH=/home/ubuntu/apps/loop-engineering/venv/bin:/usr/bin"
EnvironmentFile=/home/ubuntu/apps/loop-engineering/.env
ExecStart=/home/ubuntu/apps/loop-engineering/venv/bin/python -m src.main
Restart=always
RestartSec=10

# Logging
StandardOutput=append:/var/log/loop-engineering/app.log
StandardError=append:/var/log/loop-engineering/error.log

# Security
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/home/ubuntu/apps/loop-engineering

[Install]
WantedBy=multi-user.target
```

### 7.2 Create Log Directory

```bash
sudo mkdir -p /var/log/loop-engineering
sudo chown ubuntu:ubuntu /var/log/loop-engineering
```

### 7.3 Enable and Start Service

```bash
# Reload systemd
sudo systemctl daemon-reload

# Enable service (start on boot)
sudo systemctl enable loop-engineering

# Start service
sudo systemctl start loop-engineering

# Check status
sudo systemctl status loop-engineering
```

### 7.4 Verify Deployment

```bash
# Check if service is running
sudo systemctl status loop-engineering

# Check logs
sudo journalctl -u loop-engineering -f

# Test API externally
curl http://<YOUR_PUBLIC_IP>:8000/health
curl http://<YOUR_PUBLIC_IP>:8000/docs  # Opens Swagger UI
```

---

## Step 8: Setup Monitoring & Maintenance

### 8.1 View Logs

```bash
# Real-time service logs
sudo journalctl -u loop-engineering -f

# Application logs
tail -f /var/log/loop-engineering/app.log

# Error logs
tail -f /var/log/loop-engineering/error.log

# Ollama logs
sudo journalctl -u ollama -f
```

### 8.2 Restart Service

```bash
# Restart
sudo systemctl restart loop-engineering

# Stop
sudo systemctl stop loop-engineering

# Start
sudo systemctl start loop-engineering
```

### 8.3 Update Application

```bash
# Stop service
sudo systemctl stop loop-engineering

# Pull latest code
cd ~/apps/loop-engineering
git pull origin main

# Install any new dependencies
source venv/bin/activate
pip install -r requirements.txt

# Start service
sudo systemctl start loop-engineering
```

### 8.4 Setup Log Rotation

```bash
sudo nano /etc/logrotate.d/loop-engineering
```

**Content:**
```
/var/log/loop-engineering/*.log {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    create 640 ubuntu ubuntu
    postrotate
        systemctl reload loop-engineering > /dev/null 2>&1 || true
    endscript
}
```

---

## Step 9: Domain & SSL (Optional)

### 9.1 Setup Nginx Reverse Proxy

```bash
# Install Nginx
sudo apt install -y nginx

# Configure
sudo nano /etc/nginx/sites-available/loop-engineering
```

**Configuration:**
```nginx
server {
    listen 80;
    server_name your-domain.com;  # Or use IP

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
# Enable site
sudo ln -s /etc/nginx/sites-available/loop-engineering /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### 9.2 Setup SSL with Let's Encrypt

```bash
# Install certbot
sudo apt install -y certbot python3-certbot-nginx

# Get certificate
sudo certbot --nginx -d your-domain.com

# Auto-renewal is configured automatically
```

---

## Quick Reference

### SSH Connection
```bash
ssh -i ~/.ssh/oracle_key.key ubuntu@<PUBLIC_IP>
```

### Service Commands
```bash
sudo systemctl start loop-engineering
sudo systemctl stop loop-engineering
sudo systemctl restart loop-engineering
sudo systemctl status loop-engineering
```

### View Logs
```bash
sudo journalctl -u loop-engineering -f
```

### Test API
```bash
curl http://<PUBLIC_IP>:8000/health
curl http://<PUBLIC_IP>:8000/api/v1/loop/status
curl -X POST http://<PUBLIC_IP>:8000/api/v1/loop/trigger
```

### URLs
- API: `http://<PUBLIC_IP>:8000`
- Swagger UI: `http://<PUBLIC_IP>:8000/docs`
- ReDoc: `http://<PUBLIC_IP>:8000/redoc`

---

## Troubleshooting

### Service won't start
```bash
# Check logs for errors
sudo journalctl -u loop-engineering -n 50

# Check if Ollama is running
sudo systemctl status ollama

# Check if port is in use
sudo lsof -i :8000
```

### Can't connect to API externally
```bash
# Check firewall rules
sudo iptables -L -n

# Check security list in Oracle Console
# Ensure port 8000 is open for ingress

# Check if app is listening
sudo netstat -tlnp | grep 8000
```

### Ollama out of memory
```bash
# Check memory usage
free -h

# Use smaller model if needed
ollama pull deepseek-coder:1.3b
# Update OLLAMA_MODEL in .env
```

### High CPU/Memory
```bash
# Monitor resources
htop

# Check Ollama usage
ollama ps
```

---

## Cost Summary

| Component | Monthly Cost |
|-----------|--------------|
| Oracle Compute (4 CPU, 24GB) | **$0** (Always Free) |
| Oracle Storage (200GB) | **$0** (Always Free) |
| Oracle Network (10TB) | **$0** (Always Free) |
| Ollama LLM | **$0** (Open Source) |
| **Total** | **$0/month** ✅ |

---

## Next Steps

1. ✅ Create Oracle Cloud account
2. ✅ Create ARM instance
3. ✅ Configure security rules
4. ✅ Install dependencies
5. ✅ Deploy application
6. ✅ Setup systemd service
7. ✅ Verify everything works
8. 🎉 Your autonomous agent is running 24/7!

---

**Need help?** Check the logs first:
```bash
sudo journalctl -u loop-engineering -f
```
