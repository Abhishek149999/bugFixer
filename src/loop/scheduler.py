"""
Loop Scheduler - Runs the loop on a schedule

Supports:
- Interval-based scheduling (every N minutes)
- Cron-like scheduling
- Manual triggering
- Graceful shutdown
"""

import signal
import sys
import time
from datetime import datetime
from typing import Optional, Callable
import schedule
from .executor import LoopExecutor


class LoopScheduler:
    """
    Scheduler that runs the loop executor periodically.
    
    Usage:
        scheduler = LoopScheduler(interval_minutes=5)
        scheduler.start()  # Runs until interrupted
    """
    
    def __init__(
        self,
        executor: Optional[LoopExecutor] = None,
        interval_minutes: int = 5,
        run_immediately: bool = True,
        skip_existing_logs: bool = True
    ):
        """
        Initialize the scheduler.
        
        Args:
            executor: LoopExecutor instance (created if not provided)
            interval_minutes: How often to run the loop
            run_immediately: Run once immediately on start
            skip_existing_logs: Skip existing log content on start
        """
        self.executor = executor or LoopExecutor()
        self.interval_minutes = interval_minutes
        self.run_immediately = run_immediately
        self.skip_existing_logs = skip_existing_logs
        
        self._running = False
        self._setup_signal_handlers()
    
    def _setup_signal_handlers(self):
        """Set up graceful shutdown on SIGINT/SIGTERM."""
        signal.signal(signal.SIGINT, self._handle_shutdown)
        signal.signal(signal.SIGTERM, self._handle_shutdown)
    
    def _handle_shutdown(self, signum, frame):
        """Handle shutdown signals."""
        print("\n\n🛑 Shutdown signal received...")
        self._running = False
    
    def start(self):
        """
        Start the scheduler.
        
        This is a blocking call that runs until interrupted.
        """
        print(f"""
╔══════════════════════════════════════════════════════════════╗
║           🤖 LOOP ENGINEERING AGENT STARTING                 ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║   Interval: Every {self.interval_minutes} minutes{' ' * (36 - len(str(self.interval_minutes)))}║
║   Press Ctrl+C to stop                                       ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
""")
        
        # Ensure system is ready
        if not self.executor.ensure_ready():
            print("❌ System not ready. Exiting.")
            return
        
        # Optionally skip existing logs
        if self.skip_existing_logs:
            print("📄 Skipping existing log content...")
            self.executor.skip_existing_logs()
        
        # Schedule the loop
        schedule.every(self.interval_minutes).minutes.do(self._run_loop)
        
        # Run immediately if configured
        if self.run_immediately:
            print("🚀 Running initial loop iteration...")
            self._run_loop()
        
        print(f"\n⏰ Scheduler started. Next run in {self.interval_minutes} minutes.")
        print("   Watching for errors...\n")
        
        # Main loop
        self._running = True
        while self._running:
            schedule.run_pending()
            time.sleep(10)  # Check every 10 seconds
        
        # Cleanup
        print("\n✅ Scheduler stopped gracefully")
        self._print_final_stats()
    
    def _run_loop(self):
        """Run one loop iteration."""
        if not self._running:
            return
        
        try:
            self.executor.execute_loop()
        except Exception as e:
            print(f"❌ Loop execution error: {e}")
        
        if self._running:
            next_run = datetime.now().strftime('%H:%M:%S')
            print(f"\n⏰ Next run in {self.interval_minutes} minutes (after {next_run})")
    
    def _print_final_stats(self):
        """Print final statistics on shutdown."""
        stats = self.executor.get_stats()
        
        print(f"""
╔══════════════════════════════════════════════════════════════╗
║                    📊 FINAL STATISTICS                       ║
╠══════════════════════════════════════════════════════════════╣
║   Total Runs:              {stats['total_runs']:<30}║
║   Issues Detected:         {stats['issues_detected']:<30}║
║   Fixes Generated:         {stats['fixes_generated']:<30}║
║   PRs Created:             {stats['prs_created']:<30}║
║   PRs Skipped:             {stats['prs_skipped']:<30}║
║   Confidence Improvements: {stats['confidence_improvements']:<30}║
╚══════════════════════════════════════════════════════════════╝
""")
    
    def run_once(self):
        """Run the loop once (for manual triggering)."""
        if not self.executor.ensure_ready():
            print("❌ System not ready")
            return None
        
        return self.executor.execute_loop()
    
    def stop(self):
        """Stop the scheduler."""
        self._running = False


def create_scheduled_runner(
    interval_minutes: int = 5,
    log_file: str = "production.log",
    ollama_model: str = "deepseek-coder:6.7b",
    min_confidence: int = 50,
    target_confidence: int = 80,
    enable_slack: bool = True
) -> LoopScheduler:
    """
    Create a configured scheduler.
    
    Args:
        interval_minutes: How often to run
        log_file: Path to log file to monitor
        ollama_model: LLM model to use
        min_confidence: Minimum confidence to create PR
        target_confidence: Target confidence level
        enable_slack: Enable Slack notifications
        
    Returns:
        Configured LoopScheduler
    """
    executor = LoopExecutor(
        log_file=log_file,
        ollama_model=ollama_model,
        min_confidence=min_confidence,
        target_confidence=target_confidence,
        enable_slack=enable_slack
    )
    
    return LoopScheduler(
        executor=executor,
        interval_minutes=interval_minutes
    )


# Main entry point
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    
    # Create and start scheduler
    scheduler = create_scheduled_runner(
        interval_minutes=2,  # Every 2 minutes for demo
        log_file="production.log"
    )
    
    scheduler.start()
