#!/usr/bin/env python3
"""
Loop Engineering - Main Entry Point

Modes:
    --api           Run only the API server
    --loop          Run only the loop agent
    --all           Run both API and loop agent (default)
    --once          Run loop once and exit

Usage:
    python -m src.main              # Run API + Loop agent
    python -m src.main --api        # Run only API
    python -m src.main --loop       # Run only loop agent
    python -m src.main --once       # Run loop once
"""

import os
import sys
import argparse
import threading
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(env_path)


def print_banner():
    """Print startup banner."""
    print("""
    ╔══════════════════════════════════════════════════════════════╗
    ║                                                              ║
    ║     🤖 LOOP ENGINEERING                                      ║
    ║     ─────────────────────                                    ║
    ║     Autonomous Issue Detection & Resolution                  ║
    ║                                                              ║
    ║     • Monitors application logs                              ║
    ║     • Detects errors with AI                                 ║
    ║     • Generates code fixes                                   ║
    ║     • Creates pull requests automatically                    ║
    ║     • Notifies team via Slack                                ║
    ║                                                              ║
    ╚══════════════════════════════════════════════════════════════╝
    """)


def check_environment() -> bool:
    """Check required environment variables."""
    required = ["GITHUB_TOKEN", "GITHUB_OWNER", "GITHUB_REPO"]
    missing = [var for var in required if not os.getenv(var)]
    
    if missing:
        print("❌ Missing required environment variables:")
        for var in missing:
            print(f"   - {var}")
        print("\n📋 Setup Instructions:")
        print("   1. Copy .env.example to .env")
        print("   2. Fill in your values")
        print("   3. Never commit .env to version control!")
        return False
    
    # Check optional
    if not os.getenv("SLACK_WEBHOOK_URL"):
        print("ℹ️  Slack notifications disabled (SLACK_WEBHOOK_URL not set)")
    
    return True


def get_config() -> dict:
    """Get configuration from environment variables."""
    return {
        "log_file": os.getenv("LOG_FILE_PATH", "logs/application.log"),
        "state_file": os.getenv("STATE_FILE_PATH", "data/state.json"),
        "ollama_base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
        "ollama_model": os.getenv("OLLAMA_MODEL", "deepseek-coder:6.7b"),
        "min_confidence": int(os.getenv("MIN_CONFIDENCE_THRESHOLD", "50")),
        "target_confidence": int(os.getenv("TARGET_CONFIDENCE_THRESHOLD", "80")),
        "cooldown_hours": int(os.getenv("ISSUE_COOLDOWN_HOURS", "24")),
        "pr_max_age_days": int(os.getenv("PR_MAX_AGE_DAYS", "7")),
        "loop_interval": int(os.getenv("LOOP_INTERVAL_MINUTES", "2")),
        "api_host": os.getenv("API_HOST", "0.0.0.0"),
        "api_port": int(os.getenv("API_PORT", "8000")),
        "enable_slack": bool(os.getenv("SLACK_WEBHOOK_URL")),
    }


def run_api_server(config: dict):
    """Run the FastAPI server."""
    from .api.application import run_server
    run_server(host=config["api_host"], port=config["api_port"])


def run_loop_agent(config: dict, once: bool = False, skip_existing: bool = True):
    """Run the loop agent."""
    from .loop.executor import LoopExecutor
    from .loop.scheduler import LoopScheduler
    
    executor = LoopExecutor(
        log_file=config["log_file"],
        ollama_base_url=config["ollama_base_url"],
        ollama_model=config["ollama_model"],
        min_confidence=config["min_confidence"],
        target_confidence=config["target_confidence"],
        enable_slack=config["enable_slack"],
        cooldown_hours=config["cooldown_hours"],
        pr_max_age_days=config["pr_max_age_days"],
        state_file=config["state_file"]
    )
    
    if not executor.ensure_ready():
        print("❌ Loop agent not ready")
        return None
    
    if once:
        # Run once and exit
        if skip_existing:
            executor.skip_existing_logs()
        result = executor.execute_loop()
        return result
    else:
        # Start scheduler
        scheduler = LoopScheduler(
            executor=executor,
            interval_minutes=config["loop_interval"],
            run_immediately=True,
            skip_existing_logs=skip_existing
        )
        scheduler.start()
        return executor


def run_all(config: dict):
    """Run both API server and loop agent."""
    from .loop.executor import LoopExecutor
    from .loop.scheduler import LoopScheduler
    from .api.application import set_loop_executor
    import uvicorn
    
    # Create executor
    executor = LoopExecutor(
        log_file=config["log_file"],
        ollama_base_url=config["ollama_base_url"],
        ollama_model=config["ollama_model"],
        min_confidence=config["min_confidence"],
        target_confidence=config["target_confidence"],
        enable_slack=config["enable_slack"],
        cooldown_hours=config["cooldown_hours"],
        pr_max_age_days=config["pr_max_age_days"],
        state_file=config["state_file"]
    )
    
    if not executor.ensure_ready():
        print("❌ System not ready")
        return
    
    # Set executor in API for manual triggers
    set_loop_executor(executor)
    
    # Create scheduler
    scheduler = LoopScheduler(
        executor=executor,
        interval_minutes=config["loop_interval"],
        run_immediately=False,  # Don't run immediately, let API start first
        skip_existing_logs=True
    )
    
    # Start loop agent in background thread
    def run_scheduler():
        # Wait a bit for API to start
        import time
        time.sleep(3)
        print("\n🤖 Starting loop agent in background...")
        scheduler.start()
    
    loop_thread = threading.Thread(target=run_scheduler, daemon=True)
    loop_thread.start()
    
    # Run API server in main thread
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║                     🚀 SYSTEM STARTING                       ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║   API Server:    http://{config['api_host']}:{config['api_port']:<24}       ║
║   Swagger UI:    http://{config['api_host']}:{config['api_port']}/docs{' '*19}       ║
║                                                              ║
║   Loop Agent:    Running every {config['loop_interval']} minutes{' '*21}       ║
║   Log File:      {config['log_file']:<40} ║
║                                                              ║
║   Manual Trigger: POST /api/v1/loop/trigger                  ║
║   Loop Status:    GET  /api/v1/loop/status                   ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    from .api.application import app
    uvicorn.run(app, host=config["api_host"], port=config["api_port"], log_level="warning")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Loop Engineering - Autonomous Issue Detection & Resolution",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python -m src.main                    # Run API + Loop agent
  python -m src.main --api              # Run only API server
  python -m src.main --loop             # Run only loop agent  
  python -m src.main --once             # Run loop once and exit
  python -m src.main --read-existing    # Analyze existing logs

Manual Loop Trigger (via API):
  POST http://localhost:8000/api/v1/loop/trigger
        """
    )
    
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument("--api", action="store_true", help="Run only the API server")
    mode_group.add_argument("--loop", action="store_true", help="Run only the loop agent")
    mode_group.add_argument("--once", action="store_true", help="Run loop once and exit")
    mode_group.add_argument("--all", action="store_true", default=True, help="Run both API and loop (default)")
    
    parser.add_argument("--read-existing", action="store_true", help="Analyze existing log content on start")
    parser.add_argument("--clear-history", action="store_true", help="Clear processed issue history")
    parser.add_argument("--reload", action="store_true", help="Auto-reload on file changes (dev mode)")
    
    args = parser.parse_args()
    
    # Print banner
    print_banner()
    
    # Check environment
    if not check_environment():
        sys.exit(1)
    
    # Get config
    config = get_config()
    
    # Ensure directories exist
    Path(config["log_file"]).parent.mkdir(parents=True, exist_ok=True)
    Path(config["state_file"]).parent.mkdir(parents=True, exist_ok=True)
    
    # Clear history if requested
    if args.clear_history:
        state_file = Path(config["state_file"])
        if state_file.exists():
            state_file.unlink()
            print("🗑️  Cleared issue history")
    
    # Determine skip behavior
    skip_existing = not args.read_existing
    
    try:
        if args.api:
            if args.reload:
                # Use uvicorn with reload for development
                import uvicorn
                uvicorn.run("src.api.application:app", host=config["api_host"], port=config["api_port"], reload=True)
            else:
                run_api_server(config)
        elif args.loop:
            run_loop_agent(config, once=False, skip_existing=skip_existing)
        elif args.once:
            result = run_loop_agent(config, once=True, skip_existing=skip_existing)
            if result:
                print(f"\n📊 Result: {result.get('status', 'unknown')}")
                print(f"   Issues found: {result.get('issues_found', 0)}")
                print(f"   New issues: {result.get('issues_new', 0)}")
                print(f"   PRs created: {result.get('prs_created', 0)}")
        else:
            # Default: run all
            if args.reload:
                print("⚠️  --reload only works with --api mode")
                print("   For development, run in two terminals:")
                print("   Terminal 1: python3 -m src.main --api --reload")
                print("   Terminal 2: python3 -m src.main --loop")
                sys.exit(1)
            run_all(config)
            
    except KeyboardInterrupt:
        print("\n\n👋 Shutting down gracefully...")
        sys.exit(0)


if __name__ == "__main__":
    main()
