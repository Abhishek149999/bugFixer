# Implementation Plan

## Timeline: 3-5 Days to Working Demo

### Phase 1: Local Development (Days 1-2)
Build and test everything on your laptop first.

**Day 1 Morning** (3 hours)
- [ ] Install Ollama locally
- [ ] Pull DeepSeek-Coder model
- [ ] Test Ollama API
- [ ] Create demo_api.py (FastAPI with intentional bugs)
- [ ] Test demo API runs

**Day 1 Afternoon** (3 hours)
- [ ] Install CrewAI and dependencies
- [ ] Create basic log analyzer agent
- [ ] Test agent can read logs
- [ ] Test agent can call Ollama
- [ ] Verify JSON output parsing

**Day 2 Morning** (3 hours)
- [ ] Create code fixer agent
- [ ] Create PR creator agent
- [ ] Wire agents together in CrewAI
- [ ] Test full crew execution

**Day 2 Afternoon** (3 hours)
- [ ] Implement GitHub integration (PyGithub)
- [ ] Test PR creation locally
- [ ] Create loop scheduler
- [ ] Test end-to-end: error → log → analyze → fix → PR

**Deliverable**: Working system on laptop ✅

---

### Phase 2: Oracle Cloud Setup (Day 3)

**Morning** (2 hours)
- [ ] Create Oracle Cloud account
- [ ] Create ARM VM instance (4 CPU, 24GB RAM)
- [ ] Configure security group (open port 8000)
- [ ] Set up SSH access
- [ ] SSH into instance and update

**Afternoon** (3 hours)
- [ ] Install Ollama on VM
- [ ] Pull DeepSeek-Coder model
- [ ] Install Python and dependencies
- [ ] Test Ollama works on VM
- [ ] Clone/copy code to VM

**Evening** (1 hour)
- [ ] Create systemd services
- [ ] Start services
- [ ] Test services running
- [ ] Test from external IP

**Deliverable**: System running in production ✅

---

### Phase 3: Testing & Polish (Day 4)

**Morning** (2 hours)
- [ ] Test multiple error scenarios
- [ ] Verify PR creation works reliably
- [ ] Check PR descriptions are good
- [ ] Test 7-day auto-close logic
- [ ] Test auto-merge on approval

**Afternoon** (2 hours)
- [ ] Add error handling
- [ ] Add logging/monitoring
- [ ] Create deployment script
- [ ] Write documentation

**Evening** (1 hour)
- [ ] Practice demo flow
- [ ] Time the demo (should be ~5 min)
- [ ] Create demo script/talking points

**Deliverable**: Production-ready demo ✅

---

### Phase 4: Demo Preparation (Day 5)

**Morning** (2 hours)
- [ ] Create demo presentation slides (optional)
- [ ] Record demo video (backup if live demo fails)
- [ ] Test demo flow 3 times
- [ ] Prepare for Q&A

**Afternoon** (1 hour)
- [ ] Final system check
- [ ] Ensure all services running
- [ ] Have fallback plan ready

**Deliverable**: Ready to demo! ✅

---

## Detailed Component Implementation

### Component 1: Demo API (demo_api.py)

**Purpose**: Simulated "production" application with intentional bugs

**Features**:
- Health check endpoint (/)
- Trigger error endpoint (/trigger-error) for demo
- Calculate endpoint (/api/calculate) with division by zero bug
- Logs all activity to production.log

**Time**: 1 hour

**Code skeleton**:
```python
from fastapi import FastAPI, HTTPException
import logging

app = FastAPI()

# Configure logging
logging.basicConfig(
    filename='production.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

@app.get("/")
def root():
    return {"status": "healthy"}

@app.post("/trigger-error")
def trigger_error():
    # Intentional bug for demo
    result = 10 / 0
    return {"result": result}

@app.get("/api/calculate")
def calculate(x: int, y: int):
    # BUG: No check for y=0
    result = x / y
    return {"result": result}
```

---

### Component 2: Ollama Client (services/ollama_client.py)

**Purpose**: Wrapper around Ollama HTTP API

**Features**:
- Chat with model
- Check if model exists
- Pull model if needed

**Time**: 30 minutes

**Code skeleton**:
```python
import requests

class OllamaClient:
    def __init__(self, base_url="http://localhost:11434", model="deepseek-coder:6.7b"):
        self.base_url = base_url
        self.model = model
    
    def generate(self, prompt: str, system: str = None) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        
        response = requests.post(
            f"{self.base_url}/api/chat",
            json={"model": self.model, "messages": messages, "stream": False}
        )
        
        return response.json()["message"]["content"]
```

---

### Component 3: Log Analyzer Agent (agents/log_analyzer.py)

**Purpose**: Analyze logs and identify issues

**Features**:
- Read production.log
- Identify errors/exceptions
- Extract relevant context
- Return structured JSON

**Time**: 2 hours

**System prompt**:
```
You are an expert log analyzer. Analyze production logs and identify issues.

Output ONLY valid JSON:
{
  "hasIssues": boolean,
  "issues": [
    {
      "type": "error_type",
      "severity": "high|medium|low",
      "description": "what went wrong",
      "evidence": "relevant log excerpt",
      "suggestedFix": "how to fix"
    }
  ]
}
```

---

### Component 4: Code Fixer Agent (agents/code_fixer.py)

**Purpose**: Generate code fixes for identified issues

**Features**:
- Fetch current code from GitHub
- Understand the bug
- Generate fixed version
- Return with explanation

**Time**: 2 hours

**System prompt**:
```
You are a senior software engineer. Fix bugs in code.

Output ONLY valid JSON:
{
  "files": [
    {
      "path": "file.py",
      "content": "complete fixed code",
      "explanation": "what changed"
    }
  ],
  "confidence": 0-100,
  "testPlan": "how to test"
}
```

---

### Component 5: PR Manager (agents/pr_manager.py)

**Purpose**: Create and manage GitHub PRs

**Features**:
- Create branch
- Commit changes
- Create PR with description
- Add labels
- Check PR age and auto-close
- Auto-merge on approval

**Time**: 2 hours

---

### Component 6: Loop Executor (loop/executor.py)

**Purpose**: Orchestrate the full loop

**Flow**:
```
1. Fetch new logs
2. Check for errors
3. If errors:
   a. Analyze with log_analyzer agent
   b. Generate fix with code_fixer agent
   c. Create PR with pr_manager
4. Manage PR lifecycle
```

**Time**: 1 hour

---

### Component 7: Scheduler (loop/scheduler.py)

**Purpose**: Run loop on schedule

**Features**:
- Schedule.every(2).minutes.do(run_loop)
- Run immediately on start
- Graceful error handling

**Time**: 30 minutes

---

## File Structure

```
loop-engineering-project/
├── README.md
├── requirements.txt
├── .env.example
├── deploy.sh
│
├── demo_api.py              # The "production" app
│
├── loop_agent.py            # Main entry point
│
├── agents/
│   ├── __init__.py
│   ├── log_analyzer.py      # CrewAI agent
│   ├── code_fixer.py        # CrewAI agent
│   └── pr_creator.py        # CrewAI agent
│
├── services/
│   ├── __init__.py
│   ├── ollama_client.py     # Ollama wrapper
│   ├── log_fetcher.py       # Read logs
│   └── github_client.py     # GitHub API wrapper
│
├── loop/
│   ├── __init__.py
│   ├── executor.py          # Main loop logic
│   └── scheduler.py         # Cron scheduler
│
├── config/
│   ├── config.yaml          # Configuration
│   └── prompts/             # Agent prompts
│       ├── analyze_logs.txt
│       ├── fix_code.txt
│       └── create_pr.txt
│
├── data/
│   ├── learning.db          # Learning/patterns (future)
│   └── production.log       # Log file
│
└── tests/
    ├── test_agents.py
    └── test_loop.py
```

---

## Testing Strategy

### Unit Tests
- Test each agent independently
- Mock Ollama responses
- Mock GitHub API

### Integration Tests
- Test full loop with fake logs
- Test PR creation on test repo
- Test error handling

### End-to-End Test
```bash
# 1. Start demo API
python demo_api.py &

# 2. Start loop agent
python loop_agent.py &

# 3. Trigger error
curl -X POST http://localhost:8000/trigger-error

# 4. Wait 2-3 minutes

# 5. Check PR was created
gh pr list

# 6. Verify PR content
gh pr view 1
```

---

## Deployment Checklist

### Prerequisites
- [ ] Oracle Cloud account created
- [ ] ARM VM instance created (4 CPU, 24GB RAM)
- [ ] SSH access configured
- [ ] Security group allows port 8000
- [ ] GitHub Personal Access Token created
- [ ] GitHub repository created

### Deployment Steps
1. [ ] SSH into VM
2. [ ] Install Ollama: `curl -fsSL https://ollama.ai/install.sh | sh`
3. [ ] Pull model: `ollama pull deepseek-coder:6.7b` (10 min)
4. [ ] Install Python: `sudo apt install python3-pip`
5. [ ] Clone repo: `git clone <your-repo>`
6. [ ] Install deps: `pip install -r requirements.txt`
7. [ ] Set environment variables in `.env`
8. [ ] Run deploy script: `./deploy.sh`
9. [ ] Check services: `sudo systemctl status loop-agent`
10. [ ] Test endpoint: `curl http://<vm-ip>:8000/`

---

## Demo Script

### Setup (Before Demo)
```bash
# Ensure system is running
ssh oracle-vm "sudo systemctl status loop-agent demo-api"

# Clear old PRs
gh pr list --state all | grep "Auto-fix" | awk '{print $1}' | xargs -I {} gh pr close {}

# Clear logs
ssh oracle-vm "echo '' > production.log"
```

### During Demo (5 minutes)

**[0:00] Introduction** (30 sec)
- "I built an autonomous agent that monitors production, detects issues, and automatically creates PRs to fix them"
- "Let me show you how it works"

**[0:30] Show Current State** (30 sec)
```bash
# Show system is healthy
curl http://vm-ip:8000/
# Response: {"status": "healthy"}

# Show no current issues
gh pr list
# Response: No pull requests
```

**[1:00] Trigger Error** (30 sec)
```bash
# Trigger production error
curl -X POST http://vm-ip:8000/trigger-error
# Response: 500 Internal Server Error
```

**[1:30] Show Logs** (30 sec)
```bash
# Show error in logs
ssh vm "tail -20 production.log"
# Shows: ERROR: ZeroDivisionError...
```

**[2:00] Explain What Happens Next** (1 min)
- "Now the loop agent runs every 2 minutes"
- "It will: 1) detect the error, 2) analyze with AI, 3) generate a fix, 4) create a PR"
- "Let's watch the agent logs"

**[3:00] Show Agent Working** (1 min)
```bash
# Watch agent logs (streaming)
ssh vm "sudo journalctl -u loop-agent -f"

# See output:
# "🔄 Checking for issues..."
# "⚠️  ERROR DETECTED!"
# "🤖 Activating AI agents..."
# "🔍 Analyzing logs..."
# "🛠️  Generating fix..."
# "📝 Creating PR..."
# "✅ PR created: https://github.com/..."
```

**[4:00] Show Created PR** (1 min)
```bash
# List PRs
gh pr list
# Shows new PR!

# View PR in browser
gh pr view 1 --web

# Show:
# - Clear title: "🤖 Auto-fix: Division by zero error"
# - Detailed description with analysis
# - Actual code fix
# - Test plan
```

**[5:00] Conclusion** (30 sec)
- "The PR is now ready for review"
- "Team can approve and it auto-merges"
- "Or it auto-closes after 7 days"
- "System runs 24/7, completely free, fully autonomous"

**Questions?**

---

## Fallback Plans

### If live demo fails:
1. **Pre-recorded video** - Show video of working demo
2. **Show existing PR** - Have a PR already created beforehand
3. **Walk through code** - Show and explain the code instead

### If Ollama is slow:
- Use smaller model (deepseek-coder:1.3b loads faster)
- Pre-warm the model before demo
- Have response pre-generated as backup

### If network fails:
- Run everything locally (laptop)
- Use `localhost` instead of VM
- Still works, just not "in production"

---

## Success Criteria

### MVP Complete When:
- [ ] Can trigger error via API
- [ ] Agent detects error within 5 minutes
- [ ] Agent analyzes logs correctly
- [ ] Agent generates valid fix
- [ ] PR is created automatically
- [ ] PR has good description
- [ ] PR contains working fix
- [ ] Can demonstrate end-to-end

### Production Ready When:
- [ ] All MVP criteria met
- [ ] Runs reliably for 24 hours
- [ ] Handles errors gracefully
- [ ] Logs are useful for debugging
- [ ] PR auto-close after 7 days works
- [ ] Auto-merge on approval works
- [ ] Documentation complete
- [ ] Deployment script works

---

## Next Phase (Future Enhancements)

After basic demo works:

### Learning Module
- Store successful fixes
- Build pattern database
- Auto-apply known patterns before calling AI

### Multi-Source Monitoring
- AWS CloudWatch
- Sentry
- Datadog
- Custom webhooks

### Advanced PR Management
- Run tests in PR
- Request specific reviewers based on file
- Auto-rollback if merged PR causes issues

### Notifications
- Slack alerts
- Email notifications
- Dashboard

### Metrics
- Issues detected vs fixed
- PR merge rate
- Time to fix
- Agent performance

---

## Estimated Effort

| Phase | Time | Cumulative |
|-------|------|------------|
| Day 1: Local dev (API + agents) | 6 hours | 6 hours |
| Day 2: Integration + testing | 6 hours | 12 hours |
| Day 3: Oracle setup + deploy | 6 hours | 18 hours |
| Day 4: Testing + polish | 5 hours | 23 hours |
| Day 5: Demo prep | 3 hours | 26 hours |

**Total: ~26 hours = 3-4 working days** ✅

---

## Next Steps

When ready to start implementation:
1. Read this plan thoroughly
2. Set up local environment (Ollama, Python, etc.)
3. Start with Day 1 tasks
4. Follow the plan but adapt as needed
5. Ask for help when stuck!

**Ready to code!** 🚀
