# Key Decisions

## Decision Log

### Decision 1: Architecture Pattern
**Date**: Planning Phase  
**Decision**: Fully autonomous agent (not hybrid, not manual)  
**Rationale**: User wants "real loop engineering" - system that runs 24/7 and responds to issues automatically  
**Alternatives Considered**:
- Manual trigger (too much human intervention)
- Hybrid (limited autonomy)
- Fully autonomous ✅ **CHOSEN**

---

### Decision 2: Cost Model
**Date**: Planning Phase  
**Decision**: 100% Free (using open source + free tiers)  
**Rationale**: User requirement - "it should be free" for trial phase  
**Cost**: $0/month  
**Components**:
- Ollama (free, open source)
- Oracle Cloud Free Tier (free forever)
- Open source Python libraries
- GitHub API (free for public repos)

---

### Decision 3: Programming Language
**Date**: Planning Phase  
**Decision**: Python  
**Rationale**: Best ecosystem for AI/ML work  
**Alternatives Considered**:
- TypeScript (good but fewer AI libraries)
- Go (fast but limited AI support)
- Python ✅ **CHOSEN** (CrewAI, LangChain, rich ecosystem)

---

### Decision 4: LLM Provider
**Date**: Planning Phase  
**Decision**: Ollama (local) with DeepSeek-Coder 6.7B  
**Rationale**: Unlimited free usage, good quality, fits in 8GB RAM  
**Alternatives Considered**:
- Google Gemini (free but rate limited - 1500/day)
- GPT-4 (too expensive)
- OpenRouter (limited free tier)
- Ollama ✅ **CHOSEN**

---

### Decision 5: Agent Framework
**Date**: Planning Phase  
**Decision**: CrewAI  
**Rationale**: Simplifies multi-agent orchestration  
**Alternatives Considered**:
- Custom implementation (too much work)
- LangGraph (too complex)
- AutoGPT (single agent only)
- CrewAI ✅ **CHOSEN** (simple, powerful, multi-agent)

---

### Decision 6: Hosting Platform
**Date**: Planning Phase  
**Decision**: Oracle Cloud Free Tier  
**Rationale**: Only free tier with enough resources (24GB RAM) to run Ollama  
**Specifications**:
- 4 ARM CPUs
- 24GB RAM
- 200GB Storage
- Forever Free ✅

**Alternatives Considered**:
- AWS Free Tier (only 1GB RAM - too small)
- GCP Free Tier (only 1GB RAM - too small)
- Local laptop (not always on)
- GitHub Actions (can't run persistent process)
- Oracle Cloud ✅ **CHOSEN**

---

### Decision 7: Demo Scope
**Date**: Planning Phase  
**Decision**: Single error type, single repo, 5-minute demo  
**Rationale**: Proof of concept before expanding  
**Scope**:
- ✅ Demo API with intentional bug
- ✅ Trigger error endpoint for demo
- ✅ Simple division by zero bug
- ✅ Single repository
- ❌ Multi-repo (future)
- ❌ Multiple error types (future)
- ❌ Complex fixes (future)

---

### Decision 8: PR Lifecycle
**Date**: Planning Phase  
**Decision**: 7-day auto-close, auto-merge on approval  
**Rationale**: User requirement from initial conversation  
**Rules**:
- PR created automatically
- Waits for human review
- Auto-merges if approved
- Auto-closes after 7 days if not merged
- Sends notifications

---

### Decision 9: Learning Module
**Date**: Planning Phase  
**Decision**: Not in MVP, add in Phase 2  
**Rationale**: Focus on core loop first  
**MVP**: ❌ No pattern learning  
**Future**: ✅ Store successful fixes, build pattern database

---

### Decision 10: Log Source
**Date**: Planning Phase  
**Decision**: Start with simple file logging, expand later  
**Rationale**: Simplest to demo, can add CloudWatch later  
**MVP**: File-based logging (production.log)  
**Future**: CloudWatch, Sentry, Datadog, etc.

---

### Decision 11: Monitoring Frequency
**Date**: Planning Phase  
**Decision**: Every 2 minutes  
**Rationale**: Fast enough for demo, not too aggressive  
**Alternatives**:
- Every 15 minutes (too slow for demo)
- Every 30 seconds (too aggressive)
- Every 2 minutes ✅ **CHOSEN** (good balance)

---

### Decision 12: Model Size
**Date**: Planning Phase  
**Decision**: DeepSeek-Coder 6.7B  
**Rationale**: Fits in 8GB RAM (leaves headroom), fast, good quality  
**Resource Usage**:
- Model: ~8GB RAM
- OS + Services: ~4GB RAM
- Buffer: ~12GB RAM
- Total: 24GB ✅ Fits

**Alternatives**:
- 1.3B model (faster but lower quality)
- 13B model (better but needs 16GB RAM)
- 6.7B ✅ **CHOSEN** (best balance)

---

## Open Questions

### Q1: Should we use CrewAI or custom agents?
**Status**: Decided - CrewAI  
**Reason**: Saves implementation time, proven framework

### Q2: What if Oracle Free Tier goes away?
**Mitigation**: 
- Can run on own hardware
- Can move to paid tier (~$15/month)
- Oracle has honored Always Free since 2019

### Q3: What if DeepSeek-Coder quality is insufficient?
**Mitigation**:
- Can upgrade to 13B model (more RAM)
- Can fallback to Gemini free tier
- Can use hybrid approach

### Q4: How to handle secrets in logs?
**Status**: To be decided in implementation  
**Options**:
- Redact before analysis
- Use separate dev environment
- Add secret detection

---

## Future Decisions Needed

### When to expand beyond demo?
**Criteria**:
- Demo successful ✅
- 24-hour stability test passed
- Team approval
- Budget allocated (if moving beyond free tier)

### What error types to support?
**Priority**:
1. Division by zero (MVP) ✅
2. Null pointer errors
3. Type errors
4. API timeout errors
5. Database connection errors

### What repositories to monitor?
**Phase 1**: Single demo repo ✅  
**Phase 2**: Your main project  
**Phase 3**: Multiple repos

---

## Trade-offs Accepted

### Performance vs Cost
**Trade-off**: Using smaller local model vs cloud API  
**Impact**: Slightly slower, slightly lower quality  
**Benefit**: $0 cost, unlimited usage  
**Verdict**: Worth it ✅

### Simplicity vs Features
**Trade-off**: Simple file logging vs full observability  
**Impact**: Limited to single server logs initially  
**Benefit**: Faster to build and demo  
**Verdict**: Worth it for MVP ✅

### Speed vs Reliability
**Trade-off**: 2-minute checks vs real-time  
**Impact**: 2-minute delay to detect issues  
**Benefit**: Less resource usage, simpler  
**Verdict**: Worth it ✅

---

## Principles

### Development Principles
1. **Demo-first**: Build to demonstrate, then productionize
2. **Free-first**: Stay in free tier until proven
3. **Simple-first**: Simplest solution that works
4. **Open-first**: Prefer open source

### Technical Principles
1. **Autonomous**: Minimize human intervention
2. **Observable**: Log everything
3. **Graceful**: Handle failures elegantly
4. **Testable**: Easy to test and demo

### Product Principles
1. **Fast feedback**: Issues → PRs in minutes
2. **Learn**: Get smarter over time
3. **Safe**: Human review before merge
4. **Auditable**: Clear trail of decisions

---

## References

### Inspiration
- Loop engineering video (user mentioned)
- Autonomous agent patterns
- Self-healing systems

### Technologies
- CrewAI: https://www.crewai.com
- Ollama: https://ollama.ai
- DeepSeek-Coder: https://github.com/deepseek-ai/deepseek-coder
- Oracle Cloud: https://www.oracle.com/cloud/free/

---

**Last Updated**: Planning Phase Complete  
**Next Review**: After MVP implementation
