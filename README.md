# 🤖 Loop Engineering

**Autonomous Issue Detection & Resolution System**

An AI-powered agent that monitors your application logs, detects errors, generates code fixes, and creates pull requests automatically.

## ✨ Features

- **🔍 Automatic Monitoring** - Continuously monitors application logs for errors
- **🧠 AI-Powered Analysis** - Uses LLM (Ollama) to understand and diagnose issues
- **🛠️ Code Fix Generation** - Automatically generates code fixes with confidence scoring
- **📝 PR Creation** - Creates well-documented GitHub pull requests
- **🔔 Slack Notifications** - Keeps your team informed in real-time
- **🔄 PR Lifecycle Management** - Auto-merges approved PRs, closes stale ones
- **🚫 Duplicate Prevention** - Hash-based deduplication with cooldown periods
- **⚡ Manual Trigger** - Trigger the loop manually via API when needed

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Your Application                         │
│                   (FastAPI + Endpoints)                      │
└─────────────────────────┬───────────────────────────────────┘
                          │ writes logs
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                   logs/application.log                       │
└─────────────────────────┬───────────────────────────────────┘
                          │ monitors (every 2 min)
                          ▼
┌─────────────────────────────────────────────────────────────┐
│                     Loop Agent                               │
├─────────────────────────────────────────────────────────────┤
│  1. Log Analyzer    - Detects & categorizes errors          │
│  2. Code Fixer      - Generates fixes with confidence       │
│  3. Confidence Loop - Improves low-confidence fixes         │
│  4. PR Creator      - Creates GitHub pull requests          │
│  5. State Manager   - Prevents duplicates                   │
└─────────────────────────┬───────────────────────────────────┘
                          │
              ┌───────────┴───────────┐
              ▼                       ▼
┌─────────────────────┐   ┌─────────────────────┐
│      GitHub         │   │       Slack         │
│   (Pull Requests)   │   │   (Notifications)   │
└─────────────────────┘   └─────────────────────┘
```

## 🚀 Quick Start

### 1. Prerequisites

- Python 3.11+
- [Ollama](https://ollama.ai) installed and running
- GitHub Personal Access Token
- (Optional) Slack Webhook URL

### 2. Setup

```bash
# Clone/Download the project
cd loop-engineering-project

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Pull the AI model (this takes 5-10 minutes)
ollama pull deepseek-coder:6.7b
```

### 3. Configuration

```bash
# Copy the example config
cp .env.example .env

# Edit .env with your values:
# - GITHUB_TOKEN
# - GITHUB_OWNER  
# - GITHUB_REPO
# - SLACK_WEBHOOK_URL (optional)
```

### 4. Run

```bash
# Start both API and Loop Agent
python -m src.main

# Or run separately:
python -m src.main --api    # API only
python -m src.main --loop   # Loop agent only
python -m src.main --once   # Run loop once
```

### 5. Test

Open **Swagger UI**: http://localhost:8000/docs

Try triggering an error:
```bash
# Division by zero
curl "http://localhost:8000/api/v1/calculator/divide?x=10&y=0"

# Or use Swagger UI to test endpoints
```

## 📡 API Endpoints

### Application Endpoints (with intentional bugs for testing)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/v1/calculator/divide` | Division (bug: no zero check) |
| POST | `/api/v1/calculator/calculate` | Calculator operations |
| GET | `/api/v1/users/{id}` | Get user (bug: no bounds check) |
| POST | `/api/v1/users` | Create user (bug: no age validation) |
| GET | `/api/v1/inventory/{id}` | Get item (bug: no key check) |
| POST | `/api/v1/data/process` | Process data (bug: no null check) |

### Loop Control Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/v1/loop/trigger` | **Manually trigger** the loop |
| GET | `/api/v1/loop/status` | Get loop status and stats |
| GET | `/api/v1/loop/history` | Get processed issue history |

## ⚙️ Configuration

All configuration is done via environment variables in `.env`:

```env
# Required
GITHUB_TOKEN=ghp_xxxx
GITHUB_OWNER=your_username
GITHUB_REPO=your_repo

# Optional
SLACK_WEBHOOK_URL=https://hooks.slack.com/...
LOOP_INTERVAL_MINUTES=2
MIN_CONFIDENCE_THRESHOLD=50
TARGET_CONFIDENCE_THRESHOLD=80
ISSUE_COOLDOWN_HOURS=24
PR_MAX_AGE_DAYS=7
```

## 🎯 Confidence Thresholds

| Confidence | Action | PR Labels |
|------------|--------|-----------|
| ≥ 80% | Create PR | `high-confidence`, `automated-fix` |
| 50-79% | Create PR with warning | `needs-careful-review`, `medium-confidence` |
| < 50% | Skip PR creation | - |

If confidence is below target, the system attempts up to **3 refinement iterations** to improve the fix.

## 🔒 Security

- **Secrets**: All sensitive data in `.env` (never committed)
- **State**: Stored in local JSON file (no external database)
- **PRs**: Always require human review before merge
- **Auto-close**: Stale PRs closed after 7 days

## 📁 Project Structure

```
loop-engineering-project/
├── src/
│   ├── api/
│   │   └── application.py    # FastAPI application
│   ├── agents/
│   │   ├── log_analyzer.py   # AI log analysis
│   │   ├── code_fixer.py     # Fix generation
│   │   ├── confidence_improver.py
│   │   └── pr_creator.py     # GitHub PR creation
│   ├── services/
│   │   ├── ollama_client.py  # LLM interface
│   │   ├── github_client.py  # GitHub API
│   │   ├── log_fetcher.py    # Log monitoring
│   │   └── slack_notifier.py # Slack notifications
│   ├── loop/
│   │   ├── executor.py       # Main loop logic
│   │   ├── scheduler.py      # Cron-like scheduling
│   │   └── state_manager.py  # Deduplication
│   └── main.py               # Entry point
├── logs/                     # Application logs
├── data/                     # State persistence
├── .env.example              # Config template
├── requirements.txt          # Dependencies
└── README.md                 # This file
```

## 🤔 FAQ

**Q: How does duplicate prevention work?**
A: Each issue is hashed based on error type + file + description. Processed issues enter a 24-hour cooldown before they can be retried.

**Q: What if the AI generates a bad fix?**
A: Fixes with <50% confidence are skipped. Medium confidence fixes (50-79%) get a warning label. All PRs require human review before merge.

**Q: Can I trigger the loop manually?**
A: Yes! Use `POST /api/v1/loop/trigger` or use Swagger UI.

**Q: What if a loop is already running?**
A: The system uses a lock mechanism. Concurrent executions are prevented, and you'll get a "already running" response.

## 📊 Cost

| Component | Cost |
|-----------|------|
| Ollama (local LLM) | **Free** |
| GitHub API | **Free** |
| Slack API | **Free** |
| Compute (Oracle Free Tier) | **Free** |
| **Total** | **$0/month** |

## 📄 License

MIT License - Use it however you like!

---

**Built with ❤️ using Python, FastAPI, Ollama, and GitHub**
