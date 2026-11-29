# Tech Stack Decision

## Final Stack (100% Free)

### Core Technologies
| Component | Choice | Cost | Why |
|-----------|--------|------|-----|
| **Language** | Python 3.11+ | Free | Best AI/ML ecosystem |
| **LLM** | Ollama + DeepSeek-Coder 6.7B | Free | Unlimited, local, code-specialized |
| **Agent Framework** | CrewAI | Free | Multi-agent orchestration made easy |
| **API Framework** | FastAPI | Free | Modern, fast, good for demo |
| **GitHub Integration** | PyGithub | Free | Official Python SDK |
| **Scheduler** | Python `schedule` | Free | Simple cron-like scheduling |
| **Compute** | Oracle Cloud Free Tier | Free Forever | 4 ARM CPUs, 24GB RAM |
| **Storage** | JSON + SQLite | Free | Simple, embedded |

**Total Monthly Cost: $0** ✅

---

## Why Python?

### Pros
✅ CrewAI (best autonomous agent framework)  
✅ Excellent AI/ML library ecosystem  
✅ LangChain, Ollama support out of box  
✅ FastAPI for quick demo API  
✅ PyGithub for GitHub integration  
✅ Easy to prototype and iterate  

### Cons
❌ Slower than Go/Rust (but not critical for this use case)  
❌ More dependencies (but manageable)  

### Alternatives Considered

**TypeScript/Node.js**
- Faster, smaller footprint
- Good GitHub APIs
- BUT: Fewer mature AI agent frameworks
- **Verdict**: Good alternative, but Python better for AI work

**Go**
- Very fast, single binary
- Low memory usage
- BUT: Limited AI libraries
- **Verdict**: Better for production scale, overkill for MVP

**Rust**  
- Most performant
- BUT: Steep learning curve
- **Verdict**: Overkill

---

## Why Ollama?

### Alternatives Compared

| LLM Provider | Free Tier | Limits | Quality | Verdict |
|--------------|-----------|--------|---------|---------|
| **Ollama (local)** | Unlimited | None | ⭐⭐⭐⭐⭐ | ✅ **Winner** |
| Google Gemini | 1500 req/day | Rate limits | ⭐⭐⭐⭐⭐ | Good backup |
| OpenRouter | Limited | Rate limits | ⭐⭐⭐⭐ | Good backup |
| GitHub Models | Preview only | May end | ⭐⭐⭐⭐ | Risky |
| GPT-4 API | $5 minimum | Costs money | ⭐⭐⭐⭐⭐ | Not free |

**Ollama Advantages**:
- ✅ Completely free, no limits
- ✅ Privacy (logs never leave server)
- ✅ Fast (local inference)
- ✅ DeepSeek-Coder excellent for code
- ✅ Can run on Oracle Free Tier (24GB RAM enough)

---

## Why Oracle Cloud Free Tier?

### Alternatives

| Provider | Free Tier | Limits | Verdict |
|----------|-----------|--------|---------|
| **Oracle Cloud** | 4 ARM CPUs, 24GB RAM | Forever | ✅ **Winner** |
| AWS Free Tier | t2.micro (1GB RAM) | 12 months | Too small for Ollama |
| GCP Free Tier | e2-micro (1GB RAM) | Always | Too small |
| Azure Free Tier | B1S (1GB RAM) | 12 months | Too small |
| Render.com | 512MB RAM | Always | Too small |
| Railway | $5 credit | Limited | Not enough |
| GitHub Actions | 2000 min/month | Cron only | No persistent process |

**Oracle is the ONLY truly free option with enough RAM for Ollama** ✅

---

## Why CrewAI?

### Agent Framework Comparison

| Framework | Language | Complexity | Multi-Agent | Verdict |
|-----------|----------|------------|-------------|---------|
| **CrewAI** | Python | Low | ✅ Yes | ✅ **Best** |
| LangGraph | Python | High | ✅ Yes | Too complex |
| AutoGPT | Python | Medium | ❌ No | Single agent |
| Custom | Any | High | Manual | Reinventing wheel |

**CrewAI Advantages**:
```python
# Define agents in ~10 lines each
log_analyzer = Agent(role="Log Analyzer", goal="...", llm=ollama)
code_fixer = Agent(role="Code Fixer", goal="...", llm=ollama)

# Define tasks
tasks = [analyze_task, fix_task, pr_task]

# Run crew
crew = Crew(agents=[...], tasks=tasks)
result = crew.kickoff()  # Magic happens!
```

Much simpler than building custom agent orchestration.

---

## Why DeepSeek-Coder Model?

### Model Comparison (All Free via Ollama)

| Model | Size | RAM | Speed | Code Quality | Verdict |
|-------|------|-----|-------|--------------|---------|
| **DeepSeek-Coder 6.7B** | 3.8GB | 8GB | ⚡⚡⚡ | ⭐⭐⭐⭐⭐ | ✅ **Best balance** |
| Qwen2.5-Coder 7B | 4.7GB | 8GB | ⚡⚡⚡ | ⭐⭐⭐⭐⭐ | Great alternative |
| CodeLlama 13B | 7.4GB | 16GB | ⚡⚡ | ⭐⭐⭐⭐ | Slower, more RAM |
| CodeLlama 34B | 20GB | 32GB+ | ⚡ | ⭐⭐⭐⭐⭐ | Too big |
| Mistral 7B | 4.1GB | 8GB | ⚡⚡⚡ | ⭐⭐⭐ | Not code-specialized |

**DeepSeek-Coder 6.7B**:
- ✅ Fits in 8GB RAM (leaves 16GB for OS + apps)
- ✅ Fast inference (~2 tokens/sec on ARM)
- ✅ Trained specifically on code
- ✅ Good at Python, JavaScript, Go, etc.
- ✅ Can understand logs and generate fixes

---

## Architecture Summary

```
┌─────────────────────────────────────────────────────────────┐
│              ORACLE CLOUD FREE TIER VM                       │
│           Ubuntu 22.04 ARM64, 4 CPU, 24GB RAM                │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  Demo API (FastAPI)          Loop Agent (Python)            │
│  Port 8000                   CrewAI + Ollama                │
│  └─ /trigger-error           └─ Check every 2 min           │
│                                                              │
│  Ollama Server                                              │
│  Port 11434                                                 │
│  └─ deepseek-coder:6.7b (~8GB RAM)                          │
│                                                              │
└───────────────────────┬─────────────────────────────────────┘
                        │
                        │ HTTPS
                        ↓
                ┌───────────────┐
                │    GitHub     │
                │  (PR Creation)│
                └───────────────┘
```

---

## Dependencies

### Python Packages (all free)
```txt
# AI/Agent
crewai==0.1.0
langchain-community==0.0.10
ollama-python==0.1.0  # or use HTTP directly

# API
fastapi==0.104.1
uvicorn==0.24.0

# GitHub
pygithub==2.1.1

# Utilities  
schedule==1.2.0
python-dotenv==1.0.0
```

**Install size**: ~500MB  
**Disk usage**: ~5GB total (including model)

---

## Resource Requirements

### Minimum
- CPU: 2 cores (ARM or x86)
- RAM: 12GB (8GB for model, 4GB for OS/apps)
- Disk: 10GB
- Network: Stable connection for GitHub API

### Recommended (Oracle Free Tier)
- CPU: 4 ARM cores ✅
- RAM: 24GB ✅
- Disk: 200GB ✅
- Network: 10TB/month ✅

---

## Deployment Model

### Development (Your Laptop)
```bash
# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# Pull model
ollama pull deepseek-coder:6.7b

# Run locally
python loop_agent.py
```

### Production (Oracle Cloud)
```bash
# One-time setup
ssh ubuntu@oracle-vm
./deploy.sh  # Installs everything + systemd services

# Runs 24/7 as systemd services
sudo systemctl status loop-agent
```

---

## Why This Stack Beats Alternatives

### vs. Paid LLM APIs (GPT-4, Claude)
- ✅ Ollama is free and unlimited
- ✅ No rate limits
- ✅ Privacy (data stays on your server)
- ❌ Slightly lower quality (but DeepSeek is 90% as good for code)

### vs. GitHub Actions Only
- ✅ True always-on monitoring (not just cron)
- ✅ Persistent state
- ✅ Can run complex models
- ✅ More control

### vs. Serverless (Lambda, etc.)
- ✅ No cold starts
- ✅ Can keep model in memory
- ✅ Better for continuous monitoring
- ❌ Need to manage server (but Oracle handles hardware)

### vs. Enterprise Solutions (DataDog, PagerDuty + Copilot)
- ✅ Completely free
- ✅ Full control and customization
- ✅ Learn the technology
- ❌ You build and maintain (but that's the point!)

---

## Risk Mitigation

### Risk: Oracle Free Tier changes
**Mitigation**: Oracle has committed to "Always Free" tier since 2019. If it changes, can migrate to:
- Run on own hardware
- Use GitHub Actions (limited)
- Paid tier ($15/month still cheap)

### Risk: Ollama model quality
**Mitigation**: Can swap to cloud API as fallback:
```python
if ollama_fails:
    fallback_to_gemini_free_tier()
```

### Risk: Model too large/slow
**Mitigation**: Can use smaller models:
- DeepSeek-Coder 1.3B (2GB RAM, faster)
- Phi-3 Mini (2GB RAM)

---

## Next Steps

1. ✅ Stack decided
2. ⏭️ Write code (demo_api.py, loop_agent.py)
3. ⏭️ Test locally
4. ⏭️ Deploy to Oracle Cloud
5. ⏭️ Demo!

**See**: `03-implementation-plan.md` for next steps
