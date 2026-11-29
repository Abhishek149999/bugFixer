"""
Loop Executor - Main orchestration logic for the autonomous loop

Features:
- Execution lock (prevents concurrent runs)
- Issue deduplication (no duplicate PRs)
- Confidence improvement loop
- Slack notifications
- PR lifecycle management

Flow:
1. Acquire lock
2. Fetch new logs
3. Analyze for issues
4. Filter out already-processed issues
5. Generate fixes (with confidence improvement)
6. Create PRs
7. Notify via Slack
8. Manage PR lifecycle
9. Release lock
"""

from datetime import datetime
from typing import Dict, Any, List, Optional
from ..services.ollama_client import OllamaClient
from ..services.github_client import GitHubClient
from ..services.log_fetcher import LogFetcher
from ..services.slack_notifier import SlackNotifier
from ..agents.log_analyzer import LogAnalyzer
from ..agents.code_fixer import CodeFixer, FixResult, FixDecision
from ..agents.confidence_improver import ConfidenceImprover
from ..agents.pr_creator import PRCreator
from .state_manager import StateManager


class LoopExecutor:
    """
    Main loop executor that orchestrates the entire flow.
    
    Components:
    - StateManager: Prevents duplicates and concurrent runs
    - LogFetcher: Get logs from production
    - LogAnalyzer: AI analysis of logs
    - CodeFixer: Generate fixes
    - ConfidenceImprover: Improve low-confidence fixes
    - PRCreator: Create GitHub PRs
    - SlackNotifier: Team notifications
    """
    
    def __init__(
        self,
        log_file: str = "production.log",
        ollama_base_url: str = "http://localhost:11434",
        ollama_model: str = "deepseek-coder:6.7b",
        min_confidence: int = 50,
        target_confidence: int = 80,
        enable_slack: bool = True,
        pr_max_age_days: int = 7,
        cooldown_hours: int = 24,
        state_file: str = "data/loop_state.json"
    ):
        # Initialize state manager (for locking and deduplication)
        self.state_manager = StateManager(
            state_file=state_file,
            cooldown_hours=cooldown_hours
        )
        
        # Initialize services
        self.ollama = OllamaClient(
            base_url=ollama_base_url,
            model=ollama_model
        )
        self.github = GitHubClient()
        self.log_fetcher = LogFetcher(log_file)
        self.slack = SlackNotifier() if enable_slack else None
        
        # Initialize agents
        self.log_analyzer = LogAnalyzer(self.ollama)
        self.code_fixer = CodeFixer(
            self.ollama,
            self.github,
            high_confidence_threshold=target_confidence,
            min_confidence_threshold=min_confidence
        )
        self.confidence_improver = ConfidenceImprover(
            self.ollama,
            target_confidence=target_confidence
        )
        self.pr_creator = PRCreator(self.github, self.slack)
        
        # Configuration
        self.min_confidence = min_confidence
        self.target_confidence = target_confidence
        self.pr_max_age_days = pr_max_age_days
        
        # State
        self.last_run = None
    
    def ensure_ready(self) -> bool:
        """Ensure all components are ready."""
        print("🔧 Checking system readiness...")
        
        # Check Ollama
        if not self.ollama.ensure_ready():
            print("❌ Ollama not ready")
            return False
        
        # Check GitHub
        if not self.github.is_connected():
            print("❌ GitHub not connected")
            return False
        
        print(f"✅ Connected to GitHub: {self.github.owner}/{self.github.repo_name}")
        
        # Check Slack (optional)
        if self.slack and self.slack.is_configured():
            print("✅ Slack notifications enabled")
        else:
            print("ℹ️  Slack notifications disabled")
        
        return True
    
    def execute_loop(self) -> Dict[str, Any]:
        """
        Execute one iteration of the loop.
        
        Returns:
            Summary of the loop execution
        """
        start_time = datetime.now()
        
        result = {
            "start_time": start_time.isoformat(),
            "issues_found": 0,
            "issues_new": 0,
            "issues_skipped_duplicate": 0,
            "fixes_attempted": 0,
            "prs_created": 0,
            "prs_skipped": 0,
            "errors": [],
            "pr_lifecycle": {}
        }
        
        # Try to acquire lock
        if not self.state_manager.acquire_lock("loop-executor"):
            result["status"] = "skipped_locked"
            result["message"] = "Another loop iteration is already running"
            print("⏭️  Skipping: Another iteration is running")
            return result
        
        try:
            # Increment run count
            self.state_manager.increment_run_count()
            stats = self.state_manager.get_stats()
            
            print(f"\n{'='*60}")
            print(f"🔄 LOOP ITERATION #{stats['total_runs']}")
            print(f"   Started: {start_time.strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"{'='*60}")
            
            # Step 1: Fetch new logs
            print("\n📥 Step 1: Fetching logs...")
            logs = self.log_fetcher.fetch_all()
            
            if not logs:
                print("   No new logs to analyze")
                result["status"] = "no_logs"
                return result
            
            # Quick check for errors
            if not self.log_fetcher.has_errors(logs):
                print("   ✅ No errors detected in logs")
                result["status"] = "no_errors"
                return result
            
            print(f"   Found {len(logs)} characters of new logs")
            print("   ⚠️  Potential errors detected!")
            
            # Step 2: Analyze logs with AI
            print("\n🔍 Step 2: Analyzing logs with AI...")
            analysis = self.log_analyzer.analyze(logs)
            
            if not analysis.get('has_issues'):
                print("   ✅ AI analysis: No actionable issues")
                result["status"] = "no_issues"
                return result
            
            all_issues = analysis.get('issues', [])
            result["issues_found"] = len(all_issues)
            
            print(f"   🐛 Found {len(all_issues)} issue(s)")
            
            # Step 3: Filter out already-processed issues
            print("\n🔎 Step 3: Checking for duplicates...")
            new_issues = self.state_manager.filter_new_issues(all_issues)
            
            result["issues_new"] = len(new_issues)
            result["issues_skipped_duplicate"] = len(all_issues) - len(new_issues)
            
            if not new_issues:
                print("   ⏭️  All issues already processed (in cooldown)")
                result["status"] = "all_duplicates"
                return result
            
            print(f"   📋 {len(new_issues)} new issue(s) to process")
            
            # Notify Slack about detected issues
            if self.slack and self.slack.is_configured():
                for issue in new_issues:
                    self.slack.notify_issue_detected(
                        issue_type=issue.get('error_type', 'Unknown'),
                        severity=issue.get('severity', 'unknown'),
                        description=issue.get('description', ''),
                        file_path=issue.get('file', 'unknown'),
                        evidence=issue.get('evidence', '')[:200]
                    )
            
            # Step 4: Generate fixes for each new issue
            print("\n🛠️  Step 4: Generating fixes...")
            fix_results = []
            
            for i, issue in enumerate(new_issues, 1):
                print(f"\n   [{i}/{len(new_issues)}] Fixing: {issue.get('error_type')}")
                
                # Get current code
                file_path = issue.get('file', '')
                current_code = None
                
                # Try the suggested file path first
                if file_path:
                    print(f"      📂 Trying suggested path: {file_path}")
                    current_code = self.github.get_file_content(file_path)
                    if current_code:
                        print(f"      ✅ Found file at suggested path")
                
                # If not found, search the repo dynamically
                if not current_code:
                    print(f"      🔍 Searching repository for relevant code...")
                    
                    # Build search patterns dynamically from the issue context
                    search_patterns = []
                    
                    # 1. Extract patterns from evidence/logs (most reliable)
                    evidence = issue.get('evidence', '')
                    description = issue.get('description', '')
                    root_cause = issue.get('root_cause', '')
                    combined_text = f"{evidence} {description} {root_cause}"
                    
                    # Extract function/method names mentioned
                    import re
                    func_matches = re.findall(r'\b(?:in |at |function |def |method )(\w+)', combined_text, re.IGNORECASE)
                    search_patterns.extend(func_matches)
                    
                    # Extract variable names that might be unique
                    var_matches = re.findall(r'\b([A-Z][A-Z_]+)\b', combined_text)  # CONSTANTS
                    search_patterns.extend(var_matches)
                    
                    # 2. Use error type to find exception handling or error-prone patterns
                    error_type = issue.get('error_type', '')
                    if error_type:
                        # Search for code that might raise this error
                        search_patterns.append(error_type)
                    
                    # 3. Use function name if available
                    func_name = issue.get('function', '')
                    if func_name and func_name not in ['unknown', 'Unknown', '']:
                        search_patterns.append(f"def {func_name}")
                        search_patterns.append(func_name)
                    
                    # 4. Extract any file paths mentioned in logs
                    path_matches = re.findall(r'(?:File |in |at )"?([^"\s]+\.py)"?', combined_text)
                    for path in path_matches:
                        # Try to find this file in repo
                        if '/' in path:
                            search_patterns.append(path.split('/')[-1].replace('.py', ''))
                    
                    # 5. Look for API endpoints mentioned
                    endpoint_matches = re.findall(r'(?:GET|POST|PUT|DELETE|PATCH)\s+(/[^\s"]+)', combined_text)
                    for endpoint in endpoint_matches:
                        search_patterns.append(f'"{endpoint}"')
                        search_patterns.append(f"'{endpoint}'")
                    
                    # Remove duplicates and empty strings
                    search_patterns = list(set(p for p in search_patterns if p and len(p) > 2))
                    
                    if search_patterns:
                        print(f"      🔎 Dynamic search patterns: {search_patterns[:5]}...")
                        
                        found_path = self.github.find_file_containing_pattern(
                            search_patterns, 
                            file_extensions=['.py', '.js', '.ts', '.java', '.go', '.rb']
                        )
                        
                        if found_path:
                            print(f"      ✅ Found relevant file: {found_path}")
                            file_path = found_path
                            current_code = self.github.get_file_content(file_path)
                            issue['file'] = file_path
                        else:
                            # Last resort: search all Python files for the error type
                            print(f"      🔄 Broadening search to all code files...")
                            found_path = self.github.find_file_containing_pattern(
                                [error_type] if error_type else ['def ', 'class '],
                                file_extensions=['.py']
                            )
                            if found_path:
                                print(f"      ✅ Found potential file: {found_path}")
                                file_path = found_path
                                current_code = self.github.get_file_content(file_path)
                                issue['file'] = file_path
                            else:
                                print(f"      ❌ No matching file found in repository")
                
                if not current_code:
                    print(f"      ⚠️  Could not fetch code for {file_path}")
                    self.state_manager.mark_issue_processed(
                        issue, 
                        status="skipped_no_code"
                    )
                    continue
                
                # Generate initial fix
                fix_result = self.code_fixer.generate_fix(
                    issue=issue,
                    current_code=current_code,
                    file_path=file_path
                )
                
                # Step 5: Attempt confidence improvement if needed
                if fix_result.confidence < self.target_confidence and fix_result.confidence >= 20:
                    should_improve, reason = self.confidence_improver.should_attempt_improvement(
                        fix_result.confidence, issue
                    )
                    
                    if should_improve:
                        print(f"\n      🔧 Attempting confidence improvement...")
                        
                        refinement = self.confidence_improver.improve_fix(
                            original_fix=fix_result.fix,
                            issue=issue,
                            current_code=current_code
                        )
                        
                        if refinement.improved:
                            # Create new FixResult with improved fix
                            new_confidence = refinement.final_confidence
                            
                            if new_confidence >= self.target_confidence:
                                decision = FixDecision.CREATE_PR
                            elif new_confidence >= self.min_confidence:
                                decision = FixDecision.CREATE_PR_WITH_WARNING
                            else:
                                decision = FixDecision.SKIP
                            
                            fix_result = FixResult(
                                fix=refinement.refined_fix,
                                decision=decision,
                                confidence=new_confidence,
                                warnings=fix_result.warnings + refinement.improvement_notes,
                                errors=fix_result.errors,
                                should_create_pr=(new_confidence >= self.min_confidence)
                            )
                
                fix_results.append((issue, fix_result))
                result["fixes_attempted"] += 1
            
            # Step 6: Create PRs
            print("\n📬 Step 5: Creating Pull Requests...")
            
            for issue, fix_result in fix_results:
                if not fix_result.should_create_pr:
                    print(f"   ⏭️  Skipping PR (confidence {fix_result.confidence}%)")
                    self.state_manager.mark_issue_processed(
                        issue,
                        confidence=fix_result.confidence,
                        status="skipped_low_confidence"
                    )
                    result["prs_skipped"] += 1
                    
                    # Notify Slack about skipped fix
                    if self.slack and self.slack.is_configured():
                        self.slack.notify_fix_skipped(
                            issue_type=issue.get('error_type', 'Unknown'),
                            confidence=fix_result.confidence,
                            reason=f"Confidence ({fix_result.confidence}%) below threshold"
                        )
                    continue
                
                # Create PR
                pr_url = self.pr_creator.create_pr_for_fix(
                    fix_result,
                    notify_slack=(self.slack is not None)
                )
                
                if pr_url:
                    result["prs_created"] += 1
                    self.state_manager.mark_issue_processed(
                        issue,
                        pr_url=pr_url,
                        confidence=fix_result.confidence,
                        status="pr_created"
                    )
                else:
                    self.state_manager.mark_issue_processed(
                        issue,
                        confidence=fix_result.confidence,
                        status="pr_failed"
                    )
            
            # Print summary
            print(f"\n   ✅ PRs created: {result['prs_created']}")
            print(f"   ⏭️  PRs skipped: {result['prs_skipped']}")
            
            # Step 7: PR Lifecycle Management
            print("\n🔄 Step 6: Managing PR lifecycle...")
            lifecycle_result = self.github.manage_pr_lifecycle(self.pr_max_age_days)
            result["pr_lifecycle"] = lifecycle_result
            
            if lifecycle_result.get("merged"):
                print(f"   ✅ Auto-merged: {len(lifecycle_result['merged'])} PR(s)")
                for url in lifecycle_result["merged"]:
                    if self.slack and self.slack.is_configured():
                        self.slack.notify_pr_lifecycle("merged", url, "Auto-merged PR")
            
            if lifecycle_result.get("closed"):
                print(f"   🔒 Auto-closed (stale): {len(lifecycle_result['closed'])} PR(s)")
                for url in lifecycle_result["closed"]:
                    if self.slack and self.slack.is_configured():
                        self.slack.notify_pr_lifecycle("closed", url, "Stale PR closed")
            
            if lifecycle_result.get("updated"):
                print(f"   🔄 Synced with base: {len(lifecycle_result['updated'])} PR(s)")
            
            result["status"] = "completed"
            
        except Exception as e:
            print(f"\n❌ Loop error: {e}")
            result["status"] = "error"
            result["errors"].append(str(e))
            
            if self.slack and self.slack.is_configured():
                self.slack.notify_error(str(e), "Loop execution failed")
        
        finally:
            # Always release lock
            self.state_manager.release_lock()
        
        # Finish
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        result["end_time"] = end_time.isoformat()
        result["duration_seconds"] = duration
        
        print(f"\n{'='*60}")
        print(f"✅ Loop completed in {duration:.1f}s")
        print(f"   Issues: {result['issues_new']} new | PRs: {result['prs_created']} | Skipped: {result['prs_skipped']}")
        if result['issues_skipped_duplicate'] > 0:
            print(f"   Duplicates filtered: {result['issues_skipped_duplicate']}")
        print(f"{'='*60}")
        
        self.last_run = end_time
        return result
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cumulative statistics."""
        return self.state_manager.get_stats()
    
    def reset_log_position(self):
        """Reset log fetcher to read from beginning."""
        self.log_fetcher.reset_position()
    
    def skip_existing_logs(self):
        """Skip to end of log file (ignore existing content)."""
        self.log_fetcher.skip_to_end()
    
    def clear_issue_history(self):
        """Clear processed issue history (for testing)."""
        # Create new state manager to reset
        self.state_manager = StateManager(
            state_file=str(self.state_manager.state_file),
            cooldown_hours=self.state_manager.cooldown_hours
        )


# Quick test
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    
    executor = LoopExecutor()
    
    if executor.ensure_ready():
        print("\nSystem ready! Running one loop iteration...")
        result = executor.execute_loop()
        print(f"\nResult: {result['status']}")
    else:
        print("System not ready!")
