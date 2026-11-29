# Initial Ideas - Loop Engineering

## Original Concept

User's vision: "I watched video of loop engineering and want to implement it"

### Two Main Use Cases

#### 1. Scheduled Goal-Based Loop
- User sets some goal
- Runs on schedule/hook
- Automatically issues fixes

#### 2. Production Issue Response Loop  
- Production issue occurs
- Loop triggers automatically
- System checks logs (CloudWatch or similar)
- Analyzes logs with AI
- Generates PR with fix
- Dev reviews and approves
- PR auto-merges on approval
- **PR closes after 7 days** if not merged

## Key Requirements from Discussion

1. **Fully autonomous** - Not just Kiro helper, real loop engineering
2. **100% free** (at least for trial/demo)
3. **Production deployment** - Should run in cloud, not just locally
4. **High quality** - Professional, working system
5. **Demonstrable** - Can show in demo (trigger error → auto PR)

## Initial Assumptions (Later Refined)

- ❌ CloudWatch required (actually can start with simpler logs)
- ❌ Must use Kiro (actually can use any LLM)
- ❌ Needs paid compute (Oracle Cloud Free Tier works!)
- ❌ Complex to build (CrewAI makes it simpler)

## Key Insights from Planning

1. **Kiro not always-on issue**: Original concern was Kiro runs in CLI, not 24/7. Solution: Run agent separately with LLM API.

2. **Cost issue**: Solved with:
   - Ollama (local LLM, free unlimited)
   - Oracle Cloud Free Tier (24GB RAM forever free)
   - Open source tools (CrewAI, FastAPI, etc.)

3. **Language choice**: Started with Python, considered TypeScript, back to Python for AI libraries.

4. **Demo-first approach**: Rather than full production system first, build demonstrable POC.

## Evolution of Architecture

**V1**: Kiro-centric → Rejected (Kiro not always-on)  
**V2**: Hybrid (simple rules + on-demand Kiro) → Better but limited  
**V3**: Fully autonomous with cloud LLM → Good but costs money  
**V4**: Fully autonomous with Ollama (local) → **Final choice** ✅

## Next Document
See `02-architecture-options.md` for detailed architectural explorations.
