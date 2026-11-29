"""
Log Fetcher - Monitors and fetches logs from various sources
"""

import os
import re
from datetime import datetime
from typing import List, Optional, Dict, Any
from pathlib import Path


class LogFetcher:
    """Fetches and filters logs from various sources."""
    
    # Common error patterns
    ERROR_PATTERNS = [
        r'ERROR',
        r'Exception',
        r'Traceback',
        r'Failed',
        r'CRITICAL',
        r'FATAL',
        r'Error:',
        r'error:',
        r'panic:',
        r'undefined',
        r'TypeError',
        r'ValueError',
        r'KeyError',
        r'AttributeError',
        r'NullPointerException',
        r'ZeroDivisionError',
        r'IndexError',
        r'RuntimeError',
    ]
    
    def __init__(
        self,
        log_file: str = "production.log",
        error_patterns: Optional[List[str]] = None
    ):
        self.log_file = Path(log_file)
        self.last_position = 0
        self.error_patterns = error_patterns or self.ERROR_PATTERNS
        self._compiled_patterns = [re.compile(p, re.IGNORECASE) for p in self.error_patterns]
    
    def read_new_lines(self) -> str:
        """
        Read new lines from log file since last check.
        
        Returns:
            New log content as string
        """
        if not self.log_file.exists():
            return ""
        
        try:
            with open(self.log_file, 'r') as f:
                # Check if file was truncated/rotated
                f.seek(0, 2)  # Go to end
                file_size = f.tell()
                
                if file_size < self.last_position:
                    # File was truncated, start from beginning
                    self.last_position = 0
                
                f.seek(self.last_position)
                new_content = f.read()
                self.last_position = f.tell()
                
                return new_content
                
        except Exception as e:
            print(f"⚠️  Error reading log file: {e}")
            return ""
    
    def has_errors(self, content: str) -> bool:
        """
        Check if content contains error patterns.
        
        Args:
            content: Log content to check
            
        Returns:
            True if errors found
        """
        for pattern in self._compiled_patterns:
            if pattern.search(content):
                return True
        return False
    
    def extract_errors(self, content: str) -> List[Dict[str, Any]]:
        """
        Extract error entries from log content.
        
        Args:
            content: Log content to parse
            
        Returns:
            List of error dicts with 'line', 'type', 'context'
        """
        errors = []
        lines = content.split('\n')
        
        for i, line in enumerate(lines):
            for pattern in self._compiled_patterns:
                match = pattern.search(line)
                if match:
                    # Get context (lines around the error)
                    start = max(0, i - 2)
                    end = min(len(lines), i + 5)
                    context = '\n'.join(lines[start:end])
                    
                    errors.append({
                        'line_number': i + 1,
                        'line': line.strip(),
                        'type': match.group(0),
                        'context': context,
                        'timestamp': self._extract_timestamp(line)
                    })
                    break  # One error per line
        
        return errors
    
    def _extract_timestamp(self, line: str) -> Optional[str]:
        """Extract timestamp from log line if present."""
        # Common timestamp patterns
        patterns = [
            r'\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}',  # 2024-01-15 10:30:45
            r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}',  # ISO format
            r'\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}',  # 01/15/2024 10:30:45
        ]
        
        for pattern in patterns:
            match = re.search(pattern, line)
            if match:
                return match.group(0)
        
        return None
    
    def fetch_all(self) -> str:
        """
        Fetch all new logs and return content.
        
        Returns:
            New log content
        """
        return self.read_new_lines()
    
    def fetch_errors(self) -> List[Dict[str, Any]]:
        """
        Fetch and filter only error entries.
        
        Returns:
            List of error entries
        """
        content = self.read_new_lines()
        
        if not content:
            return []
        
        return self.extract_errors(content)
    
    def get_full_log(self, max_lines: int = 1000) -> str:
        """
        Get the full log content (for initial analysis).
        
        Args:
            max_lines: Maximum lines to return
            
        Returns:
            Log content
        """
        if not self.log_file.exists():
            return ""
        
        try:
            with open(self.log_file, 'r') as f:
                lines = f.readlines()
                # Return last N lines
                return ''.join(lines[-max_lines:])
        except Exception as e:
            print(f"⚠️  Error reading log file: {e}")
            return ""
    
    def reset_position(self):
        """Reset read position to start of file."""
        self.last_position = 0
    
    def skip_to_end(self):
        """Skip to end of file (ignore existing content)."""
        if self.log_file.exists():
            self.last_position = self.log_file.stat().st_size


class GitHubActionsLogFetcher:
    """Fetch logs from GitHub Actions runs."""
    
    def __init__(self, github_client):
        self.github = github_client
    
    def fetch_failed_runs(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Fetch recent failed workflow runs.
        
        Args:
            limit: Maximum runs to check
            
        Returns:
            List of failed run info
        """
        try:
            runs = self.github.repo.get_workflow_runs(
                status='failure'
            )
            
            failed = []
            for run in list(runs)[:limit]:
                failed.append({
                    'id': run.id,
                    'name': run.name,
                    'conclusion': run.conclusion,
                    'url': run.html_url,
                    'created_at': run.created_at.isoformat(),
                    'head_branch': run.head_branch,
                })
            
            return failed
            
        except Exception as e:
            print(f"⚠️  Error fetching GitHub Actions logs: {e}")
            return []
    
    def get_run_logs(self, run_id: int) -> Optional[str]:
        """
        Get logs for a specific workflow run.
        
        Args:
            run_id: Workflow run ID
            
        Returns:
            Log content or None
        """
        try:
            run = self.github.repo.get_workflow_run(run_id)
            # Note: GitHub API doesn't directly give logs via PyGithub
            # Would need to use download_logs_url
            return f"Workflow: {run.name}\nStatus: {run.conclusion}\nURL: {run.html_url}"
        except Exception as e:
            print(f"⚠️  Error getting run logs: {e}")
            return None


# Quick test
if __name__ == "__main__":
    # Create a test log file
    test_log = Path("test_production.log")
    test_log.write_text("""
2024-01-15 10:30:45 - INFO - Application started
2024-01-15 10:30:46 - INFO - Processing request
2024-01-15 10:30:47 - ERROR - Division by zero in calculate function
Traceback (most recent call last):
  File "app.py", line 42, in calculate
    result = x / y
ZeroDivisionError: division by zero
2024-01-15 10:30:48 - INFO - Request completed
2024-01-15 10:31:00 - WARNING - High memory usage detected
2024-01-15 10:31:05 - ERROR - Failed to connect to database
""")
    
    fetcher = LogFetcher(str(test_log))
    
    # Test full log
    print("📄 Full log:")
    print(fetcher.get_full_log())
    
    # Test error detection
    fetcher.reset_position()
    content = fetcher.fetch_all()
    print(f"\n🔍 Has errors: {fetcher.has_errors(content)}")
    
    # Test error extraction
    fetcher.reset_position()
    errors = fetcher.fetch_errors()
    print(f"\n⚠️  Found {len(errors)} errors:")
    for error in errors:
        print(f"   - Line {error['line_number']}: {error['type']}")
        print(f"     {error['line'][:60]}...")
    
    # Cleanup
    test_log.unlink()
