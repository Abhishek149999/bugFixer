"""
State Manager - Tracks processed issues and prevents duplicates

Features:
- Execution lock (prevent concurrent runs)
- Issue deduplication (don't process same issue twice)
- Cooldown period for issues
- State persistence
"""

import json
import hashlib
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Set
from dataclasses import dataclass, field, asdict
from enum import Enum


class LockStatus(Enum):
    """Lock status for execution."""
    AVAILABLE = "available"
    LOCKED = "locked"


@dataclass
class ProcessedIssue:
    """Record of a processed issue."""
    issue_hash: str
    error_type: str
    file_path: str
    description: str
    processed_at: str
    pr_url: Optional[str] = None
    confidence: int = 0
    status: str = "processed"  # processed, skipped, failed


@dataclass
class ExecutionState:
    """Current execution state."""
    is_running: bool = False
    started_at: Optional[str] = None
    lock_holder: Optional[str] = None


class StateManager:
    """
    Manages loop state to prevent duplicates and concurrent execution.
    
    Features:
    - Execution lock (only one loop at a time)
    - Issue deduplication by content hash
    - Cooldown period (don't retry same issue for X hours)
    - Persistent state across restarts
    """
    
    def __init__(
        self,
        state_file: str = "data/loop_state.json",
        cooldown_hours: int = 24,
        max_history: int = 100
    ):
        self.state_file = Path(state_file)
        self.cooldown_hours = cooldown_hours
        self.max_history = max_history
        
        self._lock = threading.Lock()
        self._execution_lock = threading.Lock()
        self._state = self._load_state()
    
    def _load_state(self) -> Dict[str, Any]:
        """Load state from file."""
        default_state = {
            "processed_issues": {},
            "execution": {
                "is_running": False,
                "started_at": None,
                "lock_holder": None
            },
            "stats": {
                "total_runs": 0,
                "total_issues": 0,
                "total_prs": 0
            }
        }
        
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r') as f:
                    loaded = json.load(f)
                    # Merge with defaults
                    for key in default_state:
                        if key not in loaded:
                            loaded[key] = default_state[key]
                    return loaded
            except Exception as e:
                print(f"⚠️  Error loading state: {e}")
        
        # Create directory if needed
        self.state_file.parent.mkdir(parents=True, exist_ok=True)
        return default_state
    
    def _save_state(self):
        """Save state to file."""
        try:
            with open(self.state_file, 'w') as f:
                json.dump(self._state, f, indent=2)
        except Exception as e:
            print(f"⚠️  Error saving state: {e}")
    
    # ==================== Execution Lock ====================
    
    def acquire_lock(self, holder_id: str = "main") -> bool:
        """
        Try to acquire execution lock.
        
        Args:
            holder_id: Identifier for the lock holder
            
        Returns:
            True if lock acquired, False if already locked
        """
        with self._lock:
            exec_state = self._state["execution"]
            
            if exec_state["is_running"]:
                # Check if lock is stale (> 10 minutes)
                if exec_state["started_at"]:
                    started = datetime.fromisoformat(exec_state["started_at"])
                    if datetime.now() - started > timedelta(minutes=10):
                        print("⚠️  Stale lock detected, forcing release")
                        self._release_lock_internal()
                    else:
                        print(f"⏳ Loop already running (by {exec_state['lock_holder']})")
                        return False
                else:
                    return False
            
            # Acquire lock
            exec_state["is_running"] = True
            exec_state["started_at"] = datetime.now().isoformat()
            exec_state["lock_holder"] = holder_id
            self._save_state()
            
            print(f"🔒 Lock acquired by {holder_id}")
            return True
    
    def release_lock(self):
        """Release execution lock."""
        with self._lock:
            self._release_lock_internal()
    
    def _release_lock_internal(self):
        """Internal lock release (without outer lock)."""
        self._state["execution"]["is_running"] = False
        self._state["execution"]["started_at"] = None
        self._state["execution"]["lock_holder"] = None
        self._save_state()
        print("🔓 Lock released")
    
    def is_locked(self) -> bool:
        """Check if execution is locked."""
        return self._state["execution"]["is_running"]
    
    # ==================== Issue Deduplication ====================
    
    def _hash_issue(self, issue: Dict[str, Any]) -> str:
        """
        Create a hash for an issue to identify duplicates.
        
        Hash is based on:
        - Error type
        - File path
        - Description (normalized)
        """
        content = f"{issue.get('error_type', '')}|{issue.get('file', '')}|{issue.get('description', '')}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]
    
    def should_process_issue(self, issue: Dict[str, Any]) -> tuple[bool, str]:
        """
        Check if an issue should be processed.
        
        Args:
            issue: Issue dict from analyzer
            
        Returns:
            Tuple of (should_process, reason)
        """
        issue_hash = self._hash_issue(issue)
        
        with self._lock:
            processed = self._state["processed_issues"].get(issue_hash)
            
            if not processed:
                return True, "New issue"
            
            # Check cooldown
            processed_at = datetime.fromisoformat(processed["processed_at"])
            cooldown_end = processed_at + timedelta(hours=self.cooldown_hours)
            
            if datetime.now() < cooldown_end:
                remaining = (cooldown_end - datetime.now()).total_seconds() / 3600
                return False, f"In cooldown ({remaining:.1f}h remaining)"
            
            # Cooldown expired, can retry
            return True, f"Cooldown expired (last attempt: {processed_at.strftime('%Y-%m-%d %H:%M')})"
    
    def mark_issue_processed(
        self,
        issue: Dict[str, Any],
        pr_url: Optional[str] = None,
        confidence: int = 0,
        status: str = "processed"
    ):
        """
        Mark an issue as processed.
        
        Args:
            issue: Issue dict
            pr_url: URL of created PR (if any)
            confidence: Fix confidence
            status: Processing status
        """
        issue_hash = self._hash_issue(issue)
        
        with self._lock:
            self._state["processed_issues"][issue_hash] = {
                "issue_hash": issue_hash,
                "error_type": issue.get("error_type", "unknown"),
                "file_path": issue.get("file", "unknown"),
                "description": issue.get("description", "")[:100],
                "processed_at": datetime.now().isoformat(),
                "pr_url": pr_url,
                "confidence": confidence,
                "status": status
            }
            
            # Update stats
            self._state["stats"]["total_issues"] += 1
            if pr_url:
                self._state["stats"]["total_prs"] += 1
            
            # Prune old entries if too many
            self._prune_history()
            
            self._save_state()
    
    def _prune_history(self):
        """Remove old entries if history exceeds max."""
        processed = self._state["processed_issues"]
        
        if len(processed) > self.max_history:
            # Sort by processed_at and keep newest
            sorted_items = sorted(
                processed.items(),
                key=lambda x: x[1].get("processed_at", ""),
                reverse=True
            )
            
            # Keep only max_history items
            self._state["processed_issues"] = dict(sorted_items[:self.max_history])
    
    def filter_new_issues(self, issues: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter issues to only those that should be processed.
        
        Args:
            issues: List of issues from analyzer
            
        Returns:
            Filtered list of new/retryable issues
        """
        new_issues = []
        
        for issue in issues:
            should_process, reason = self.should_process_issue(issue)
            
            if should_process:
                new_issues.append(issue)
                print(f"   ✅ Will process: {issue.get('error_type')} ({reason})")
            else:
                print(f"   ⏭️  Skipping: {issue.get('error_type')} ({reason})")
        
        return new_issues
    
    def get_processed_issues(self) -> List[Dict[str, Any]]:
        """Get list of recently processed issues."""
        with self._lock:
            return list(self._state["processed_issues"].values())
    
    # ==================== Stats ====================
    
    def increment_run_count(self):
        """Increment total run counter."""
        with self._lock:
            self._state["stats"]["total_runs"] += 1
            self._save_state()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get current statistics."""
        with self._lock:
            return {
                **self._state["stats"],
                "processed_issues_count": len(self._state["processed_issues"]),
                "is_locked": self._state["execution"]["is_running"]
            }
    
    # ==================== Context Manager ====================
    
    def execution_context(self, holder_id: str = "main"):
        """
        Context manager for execution lock.
        
        Usage:
            with state_manager.execution_context("loop-1"):
                # Do work
                pass
        """
        return ExecutionContext(self, holder_id)


class ExecutionContext:
    """Context manager for execution lock."""
    
    def __init__(self, manager: StateManager, holder_id: str):
        self.manager = manager
        self.holder_id = holder_id
        self.acquired = False
    
    def __enter__(self):
        self.acquired = self.manager.acquire_lock(self.holder_id)
        if not self.acquired:
            raise RuntimeError("Could not acquire execution lock")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.acquired:
            self.manager.release_lock()
        return False


# Quick test
if __name__ == "__main__":
    manager = StateManager(state_file="test_state.json")
    
    # Test lock
    print("Testing lock...")
    if manager.acquire_lock("test-1"):
        print("Lock acquired!")
        
        # Simulate work
        time.sleep(1)
        
        manager.release_lock()
        print("Lock released!")
    
    # Test deduplication
    print("\nTesting deduplication...")
    test_issue = {
        "error_type": "ZeroDivisionError",
        "file": "demo_api.py",
        "description": "Division by zero in calculate"
    }
    
    should, reason = manager.should_process_issue(test_issue)
    print(f"Should process: {should} ({reason})")
    
    # Mark as processed
    manager.mark_issue_processed(test_issue, pr_url="https://example.com/pr/1")
    
    # Try again
    should, reason = manager.should_process_issue(test_issue)
    print(f"Should process again: {should} ({reason})")
    
    # Cleanup
    Path("test_state.json").unlink(missing_ok=True)
