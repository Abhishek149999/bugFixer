#!/bin/bash

# ===========================================
# Loop Engineering - Server Setup Script
# ===========================================
# Run this script on a fresh Ubuntu 22.04 server
# 
# Usage: 
#   chmod +x setup-server.sh
#   ./setup-server.sh
# ===========================================

set -e  # Exit on error

echo "╔══════════════════════════════════════════════════════════════╗"
echo "║         🚀 Loop Engineering Server Setup                     ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Configuration
APP_DIR="$HOME/apps/loop-engineering"
LOG_DIR="/var/log/loop-engineering"

# ===========================================
# Step 1: System Update
# ===========================================
echo -e "${YELLOW}[1/7] Updating system...${NC}"
sudo apt update && sudo apt upgrade -y
echo -e "${GREEN}✓ System updated${NC}"

# ===========================================
# Step 2: Install Dependencies
# ===========================================
echo -e "${YELLOW}[2/7] Installing dependencies...${NC}"

# Install Python 3.11
sudo add-apt-repository ppa:deadsnakes/ppa -y
sudo apt update
sudo apt install -y python3.11 python3.11-venv python3.11-dev python3-pip

# Install other tools
sudo apt install -y git curl wget htop iptables-persistent

echo -e "${GREEN}✓ Dependencies installed${NC}"
python3.11 --version

# ===========================================
# Step 3: Install Ollama
# ===========================================
echo -e "${YELLOW}[3/7] Installing Ollama...${NC}"

curl -fsSL https://ollama.ai/install.sh | sh

# Enable and start Ollama
sudo systemctl enable ollama
sudo systemctl start ollama

# Wait for Ollama to start
sleep 5

echo -e "${GREEN}✓ Ollama installed${NC}"
ollama --version

# ===========================================
# Step 4: Pull AI Model
# ===========================================
echo -e "${YELLOW}[4/7] Pulling AI model (this may take 5-10 minutes)...${NC}"

ollama pull deepseek-coder:6.7b

echo -e "${GREEN}✓ Model downloaded${NC}"
ollama list

# ===========================================
# Step 5: Configure Firewall
# ===========================================
echo -e "${YELLOW}[5/7] Configuring firewall...${NC}"

# Allow SSH and API port
sudo iptables -I INPUT -p tcp --dport 22 -j ACCEPT
sudo iptables -I INPUT -p tcp --dport 8000 -j ACCEPT
sudo netfilter-persistent save

echo -e "${GREEN}✓ Firewall configured${NC}"

# ===========================================
# Step 6: Setup Application Directory
# ===========================================
echo -e "${YELLOW}[6/7] Setting up application...${NC}"

# Create directories
mkdir -p "$APP_DIR"
mkdir -p "$APP_DIR/logs"
mkdir -p "$APP_DIR/data"
sudo mkdir -p "$LOG_DIR"
sudo chown $USER:$USER "$LOG_DIR"

echo -e "${GREEN}✓ Directories created${NC}"
echo "  App directory: $APP_DIR"
echo "  Log directory: $LOG_DIR"

# ===========================================
# Step 7: Create Systemd Service
# ===========================================
echo -e "${YELLOW}[7/7] Creating systemd service...${NC}"

sudo tee /etc/systemd/system/loop-engineering.service > /dev/null <<EOF
[Unit]
Description=Loop Engineering - Autonomous Issue Detection
After=network.target ollama.service
Wants=ollama.service

[Service]
Type=simple
User=$USER
Group=$USER
WorkingDirectory=$APP_DIR
Environment="PATH=$APP_DIR/venv/bin:/usr/bin"
EnvironmentFile=$APP_DIR/.env
ExecStart=$APP_DIR/venv/bin/python -m src.main
Restart=always
RestartSec=10

# Logging
StandardOutput=append:$LOG_DIR/app.log
StandardError=append:$LOG_DIR/error.log

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload

echo -e "${GREEN}✓ Systemd service created${NC}"

# ===========================================
# Setup Log Rotation
# ===========================================
sudo tee /etc/logrotate.d/loop-engineering > /dev/null <<EOF
$LOG_DIR/*.log {
    daily
    missingok
    rotate 7
    compress
    delaycompress
    notifempty
    create 640 $USER $USER
}
EOF

# ===========================================
# Summary
# ===========================================
echo ""
echo "╔══════════════════════════════════════════════════════════════╗"
echo "║              ✅ Server Setup Complete!                       ║"
echo "╠══════════════════════════════════════════════════════════════╣"
echo "║                                                              ║"
echo "║  Next Steps:                                                 ║"
echo "║                                                              ║"
echo "║  1. Upload your application code to:                        ║"
echo "║     $APP_DIR                                                 ║"
echo "║                                                              ║"
echo "║  2. Setup Python virtual environment:                       ║"
echo "║     cd $APP_DIR                                              ║"
echo "║     python3.11 -m venv venv                                 ║"
echo "║     source venv/bin/activate                                ║"
echo "║     pip install -r requirements.txt                         ║"
echo "║                                                              ║"
echo "║  3. Configure environment:                                  ║"
echo "║     cp .env.example .env                                    ║"
echo "║     nano .env  # Add your secrets                           ║"
echo "║                                                              ║"
echo "║  4. Start the service:                                      ║"
echo "║     sudo systemctl enable loop-engineering                  ║"
echo "║     sudo systemctl start loop-engineering                   ║"
echo "║                                                              ║"
echo "║  5. Check status:                                           ║"
echo "║     sudo systemctl status loop-engineering                  ║"
echo "║     sudo journalctl -u loop-engineering -f                  ║"
echo "║                                                              ║"
echo "╚══════════════════════════════════════════════════════════════╝"
echo ""

# Show system info
echo "System Information:"
echo "  OS: $(lsb_release -d | cut -f2)"
echo "  CPU: $(nproc) cores"
echo "  RAM: $(free -h | awk '/^Mem:/ {print $2}')"
echo "  Disk: $(df -h / | awk 'NR==2 {print $4}') free"
echo "  Python: $(python3.11 --version)"
echo "  Ollama: $(ollama --version)"
echo ""
