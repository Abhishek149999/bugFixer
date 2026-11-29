# Quick Start Guide

## For When You're Ready to Build

This guide gets you from zero to working demo as fast as possible.

---

## Prerequisites

- [ ] GitHub account
- [ ] Python 3.11+ installed
- [ ] Git installed
- [ ] Oracle Cloud account (can create later)

---

## Option 1: Local Development (Fastest to Start)

Perfect for testing and development on your laptop.

### Step 1: Install Ollama (5 minutes)

**macOS:**
```bash
curl -fsSL https://ollama.ai/install.sh | sh
```

**Linux:**
```bash
curl -fsSL https://ollama.ai/install.sh | sh
```

**Windows:**
Download from https://ollama.ai/download

### Step 2: Pull Model (5-10 minutes)

```bash
# This downloads ~4GB
ollama pull deepseek-coder:6.7b

# Test it works
ollama run deepseek-coder:6.7b "Write a Python hello world"
```

### Step 3: Set Up Python Environment (2 minutes)

```bash
# Create project directory
mkdir loop-engineering
cd loop-engineering

# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install crewai langchain-community fastapi uvicorn pygithub schedule
```

### Step 4: Create GitHub Token (2 minutes)

1. Go to: https://github.com/settings/tokens
2. Click "Generate new token (classic)"
3. Select scopes: `repo` (full control)
4. Generate and copy token
5. Save it somewhere safe

### Step 5: Create Demo Repository (2 minutes)

```bash
# Create new repo on GitHub
gh repo create loop-demo --public

# Or manually at: https://github.com/new
```

### Step 6: Set Environment Variables (1 minute)

```bash
# Create .env file
cat > .env <<EOF
GITHUB_TOKEN=ghp_your_token_here
GITHUB_OWNER=your_github_username
GITHUB_REPO=loop-demo
EOF
```

### Step 7: Create Demo API (5 minutes)

Create `demo_api.py`:

```python
from fastapi import FastAPI, HTTPException
import logging

app = FastAPI()

logging.basicConfig(
    filename='production.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

@app.get("/")
def root():
    logging.info("Health check")
    return {"status": "healthy"}

@app.post("/trigger-error")
def trigger_error():
    logging.error("CRITICAL: Division by zero in calculate function")
    result = 10 / 0
    return {"result": result}

@app.get("/api/calculate")
def calculate(x: int, y: int):
    logging.info(f"Calculate: {x}/{y}")
    result = x / y  # BUG: No check for y=0
    return {"result": result}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
```

Test it:
```bash
# Terminal 1: Start API
python demo_api.py

# Terminal 2: Test it
curl http://localhost:8000/
curl -X POST http://localhost:8000/trigger-error  # Should error

# Check logs
cat production.log
```

### Step 8: Create Basic Loop Agent (15 minutes)

Create `loop_agent.py`:

```python
import time
import os
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# Simple version - just detect errors
last_position = 0

def check_logs():
    global last_position
    
    try:
        with open('production.log', 'r') as f:
            f.seek(last_position)
            new_lines = f.readlines()
            last_position = f.tell()
            
            for line in new_lines:
                if 'ERROR' in line or 'CRITICAL' in line:
                    print(f"⚠️  ERROR DETECTED: {line.strip()}")
                    return line
    except FileNotFoundError:
        pass
    
    return None

def main():
    print("🚀 Loop agent started")
    print("Checking logs every 30 seconds...")
    
    while True:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] Checking...")
        error = check_logs()
        
        if error:
            print("🤖 Would analyze and create PR here")
            # Later: call AI agents and create PR
        else:
            print("✅ No issues")
        
        time.sleep(30)

if __name__ == "__main__":
    main()
```

Test it:
```bash
# Terminal 1: API (if not already running)
python demo_api.py

# Terminal 2: Loop agent
python loop_agent.py

# Terminal 3: Trigger error
curl -X POST http://localhost:8000/trigger-error

# You should see "⚠️ ERROR DETECTED" in Terminal 2!
```

**🎉 Basic loop working!**

---

## Option 2: Full System with AI (Complete Demo)

Once basic loop works, add AI agents.

### Step 1: Add CrewAI Agents

Create `loop_agent_full.py` with full implementation (see `plans/03-implementation-plan.md` for complete code).

### Step 2: Test End-to-End

```bash
# 1. Start API
python demo_api.py &

# 2. Start loop
python loop_agent_full.py &

# 3. Trigger error
curl -X POST http://localhost:8000/trigger-error

# 4. Wait 2-3 minutes

# 5. Check for PR
gh pr list
```

---

## Option 3: Deploy to Production (Oracle Cloud)

For 24/7 operation.

### Step 1: Create Oracle Cloud Account

1. Go to: https://www.oracle.com/cloud/free/
2. Sign up (requires credit card but won't charge)
3. Verify email

### Step 2: Create VM Instance

1. Log into Oracle Cloud Console
2. Go to: Compute → Instances → Create Instance
3. Configure:
   - Name: `loop-agent`
   - Image: Ubuntu 22.04
   - Shape: VM.Standard.A1.Flex (ARM)
   - OCPUs: 4
   - Memory: 24 GB
   - Boot volume: 200GB
4. Add SSH key (create if needed: `ssh-keygen`)
5. Create

Wait ~5 minutes for instance to provision.

### Step 3: Configure Security

1. Go to: Networking → Virtual Cloud Networks
2. Select your VCN
3. Go to: Security Lists → Default Security List
4. Add Ingress Rule:
   - Source CIDR: 0.0.0.0/0
   - Destination Port: 8000
   - Description: Demo API
5. Save

### Step 4: Deploy

```bash
# Get instance IP from Oracle Console
export INSTANCE_IP=xxx.xxx.xxx.xxx

# Copy files
scp demo_api.py loop_agent.py requirements.txt ubuntu@$INSTANCE_IP:~/

# SSH in
ssh ubuntu@$INSTANCE_IP

# Install dependencies
sudo apt update
sudo apt install -y python3-pip

# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# Pull model (takes 10 minutes)
ollama pull deepseek-coder:6.7b

# Install Python packages
pip install crewai langchain-community fastapi uvicorn pygithub schedule python-dotenv

# Create .env
cat > .env <<EOF
GITHUB_TOKEN=your_token
GITHUB_OWNER=your_username
GITHUB_REPO=loop-demo
EOF

# Test locally first
python demo_api.py &
curl http://localhost:8000/

# If works, set up systemd (for auto-start)
sudo tee /etc/systemd/system/demo-api.service > /dev/null <<EOF
[Unit]
Description=Demo API
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/home/ubuntu
ExecStart=/usr/bin/python3 demo_api.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl enable demo-api
sudo systemctl start demo-api
sudo systemctl status demo-api
```

### Step 5: Test Production

```bash
# From your laptop
curl http://$INSTANCE_IP:8000/
curl -X POST http://$INSTANCE_IP:8000/trigger-error

# Check logs on server
ssh ubuntu@$INSTANCE_IP "tail -f production.log"
```

**🎉 Running in production!**

---

## Demo Flow (5 Minutes)

Once everything is set up:

```bash
# 1. Show healthy system
curl http://your-ip:8000/
gh pr list  # Should be empty

# 2. Trigger error
curl -X POST http://your-ip:8000/trigger-error

# 3. Show error in logs
ssh server "tail production.log"

# 4. Wait 2-3 minutes (explain what's happening)
# Agent detects → analyzes with AI → generates fix → creates PR

# 5. Show PR created
gh pr list  # New PR appears!

# 6. Show PR details
gh pr view 1 --web

# 7. Explain
# - Auto-merge on approval
# - Auto-close after 7 days
# - Runs 24/7
# - Completely free
```

---

## Troubleshooting

### Ollama not running
```bash
# Check if running
curl http://localhost:11434/api/tags

# Start if not
ollama serve
```

### Model not found
```bash
# Check installed models
ollama list

# Pull if missing
ollama pull deepseek-coder:6.7b
```

### GitHub token issues
```bash
# Test token
gh auth status

# Or
curl -H "Authorization: token $GITHUB_TOKEN" https://api.github.com/user
```

### Port 8000 in use
```bash
# Find what's using it
lsof -i :8000

# Kill it
kill -9 <PID>

# Or use different port
uvicorn demo_api:app --port 8001
```

### Can't connect to Oracle VM
```bash
# Check security list allows port 8000
# Check instance firewall
ssh ubuntu@$INSTANCE_IP "sudo ufw status"

# If firewall enabled, allow port
ssh ubuntu@$INSTANCE_IP "sudo ufw allow 8000"
```

---

## Next Steps

1. ✅ Get basic loop working locally
2. ✅ Add AI agents
3. ✅ Test end-to-end
4. ✅ Deploy to Oracle Cloud
5. ✅ Practice demo
6. 📈 Expand features (see `plans/03-implementation-plan.md`)

---

## Need Help?

- Check `plans/` folder for detailed plans
- Check `docs/` folder for architecture docs
- Check `notes/decisions.md` for rationale

**You got this!** 🚀
