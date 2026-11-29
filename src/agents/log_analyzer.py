"""
Log Analyzer Agent - Analyzes production logs to identify issues
"""

import json
import re
from typing import Dict, Any, List, Optional
from ..services.ollama_client import OllamaClient


class LogAnalyzer:
    """Agent that analyzes logs and identifies issues."""
    
    SYSTEM_PROMPT = """You are an expert production log analyzer and SRE (Site Reliability Engineer).
Your job is to analyze production logs and identify issues, errors, and anomalies.

When analyzing logs, you should:
1. Identify the specific error type and message
2. Determine the severity (critical, high, medium, low)
3. Find the root cause based on the error trace
4. Identify which file/function is causing the issue
5. Suggest a fix approach

IMPORTANT: You MUST respond with ONLY valid JSON in this exact format:
{
    "has_issues": true/false,
    "issues": [
        {
            "error_type": "ZeroDivisionError",
            "severity": "high",
            "description": "Division by zero error when calculating ratio",
            "file": "src/calculator.py",
            "function": "calculate_ratio",
            "line_hint": "result = x / y",
            "root_cause": "No validation for zero divisor",
            "suggested_fix": "Add check for y == 0 before division",
            "evidence": "Error log line or traceback snippet"
        }
    ],
    "summary": "Brief summary of all issues found"
}

If no issues are found, respond with:
{
    "has_issues": false,
    "issues": [],
    "summary": "No issues detected in logs"
}

ONLY output the JSON, no other text."""

    def __init__(self, ollama_client: OllamaClient):
        self.ollama = ollama_client
    
    def analyze(self, logs: str) -> Dict[str, Any]:
        """
        Analyze logs and identify issues.
        
        Args:
            logs: Log content to analyze
            
        Returns:
            Analysis result with issues found
        """
        if not logs or not logs.strip():
            return {
                "has_issues": False,
                "issues": [],
                "summary": "No logs provided for analysis"
            }
        
        # Truncate very long logs to avoid context limit issues
        max_chars = 8000
        if len(logs) > max_chars:
            logs = logs[-max_chars:]  # Keep the most recent logs
            logs = "...[truncated older logs]...\n" + logs
        
        prompt = f"""Analyze these production logs and identify any issues:

<logs>
{logs}
</logs>

Identify all errors, exceptions, and issues. For each issue, determine:
- Error type
- Severity (critical/high/medium/low)
- Root cause
- File and function involved
- Suggested fix

Respond with ONLY valid JSON."""

        try:
            response = self.ollama.generate(prompt, self.SYSTEM_PROMPT)
            return self._parse_response(response, logs)
        except Exception as e:
            print(f"⚠️  Error during log analysis: {e}")
            return {
                "has_issues": False,
                "issues": [],
                "summary": f"Analysis failed: {str(e)}",
                "error": str(e)
            }
    
    def _extract_file_from_traceback(self, logs: str) -> Optional[str]:
        """
        Extract file path from Python traceback in logs.
        
        Args:
            logs: Log content that may contain tracebacks
            
        Returns:
            File path if found, None otherwise
        """
        # Pattern to match Python traceback file references
        # Matches: File "/path/to/file.py", line 123, in function_name
        # Or: File "path/to/file.py", line 123
        traceback_pattern = r'File\s+"([^"]+\.py)".*line\s+(\d+)'
        
        matches = re.findall(traceback_pattern, logs)
        
        if matches:
            # Return the last match (usually the actual error location, not framework code)
            # Filter out standard library and site-packages
            for file_path, line_num in reversed(matches):
                if 'site-packages' not in file_path and '/lib/python' not in file_path:
                    # Convert absolute path to relative if needed
                    if '/src/' in file_path:
                        idx = file_path.find('/src/')
                        return file_path[idx+1:]  # Remove leading /
                    elif 'src/' in file_path:
                        idx = file_path.find('src/')
                        return file_path[idx:]
                    else:
                        # Return just the filename if we can't determine relative path
                        return file_path.split('/')[-1] if '/' in file_path else file_path
        
        return None
    
    def _resolve_file_path(self, issue: Dict[str, Any], logs: str = "") -> str:
        """
        Resolve the correct file path for an issue.
        
        Priority:
        1. Extract from traceback in evidence/logs (most reliable)
        2. Use AI-suggested path if it looks valid
        3. Return 'unknown' to trigger repo search
        """
        evidence = issue.get("evidence", "")
        
        # First, try to extract from traceback in evidence
        file_from_traceback = self._extract_file_from_traceback(evidence)
        if file_from_traceback:
            return file_from_traceback
        
        # Try from full logs if provided
        if logs:
            file_from_traceback = self._extract_file_from_traceback(logs)
            if file_from_traceback:
                return file_from_traceback
        
        # Use AI-suggested file if it looks like a real path
        suggested_file = issue.get("file", "unknown")
        if suggested_file and suggested_file != "unknown":
            # Check if it looks like a valid path (has directory structure)
            if '/' in suggested_file or suggested_file.endswith('.py'):
                return suggested_file
        
        # Return unknown to trigger dynamic search
        return "unknown"
    
    def _parse_response(self, response: str, original_logs: str = "") -> Dict[str, Any]:
        """Parse LLM response and extract JSON."""
        # Try to find JSON in response
        try:
            # First try direct parse
            result = json.loads(response)
            # Fix file paths for all issues using traceback extraction
            if result.get("issues"):
                for issue in result["issues"]:
                    issue["file"] = self._resolve_file_path(issue, original_logs)
            return result
        except json.JSONDecodeError:
            pass
        
        # Try to extract JSON from response
        json_patterns = [
            r'\{[\s\S]*\}',  # Match outermost braces
            r'```json\s*([\s\S]*?)\s*```',  # Match markdown code block
            r'```\s*([\s\S]*?)\s*```',  # Match any code block
        ]
        
        for pattern in json_patterns:
            match = re.search(pattern, response)
            if match:
                try:
                    json_str = match.group(1) if '```' in pattern else match.group(0)
                    result = json.loads(json_str)
                    # Fix file paths for all issues
                    if result.get("issues"):
                        for issue in result["issues"]:
                            issue["file"] = self._resolve_file_path(issue, original_logs)
                    return result
                except json.JSONDecodeError:
                    continue
        
        # If we can't parse JSON, return a structured response based on text
        print(f"⚠️  Could not parse JSON from LLM response")
        
        # Try to extract key information from text response
        has_issues = any(word in response.lower() for word in ['error', 'issue', 'problem', 'exception'])
        
        return {
            "has_issues": has_issues,
            "issues": [{
                "error_type": "Unknown",
                "severity": "medium",
                "description": response[:500] if has_issues else "No issues found",
                "file": "unknown",
                "function": "unknown",
                "line_hint": "",
                "root_cause": "Could not determine from logs",
                "suggested_fix": "Manual investigation required",
                "evidence": ""
            }] if has_issues else [],
            "summary": response[:200],
            "raw_response": response
        }
    
    def quick_check(self, logs: str) -> bool:
        """
        Quick check if logs contain obvious errors (without LLM).
        
        Args:
            logs: Log content
            
        Returns:
            True if obvious errors found
        """
        error_patterns = [
            r'ERROR',
            r'Exception',
            r'Traceback',
            r'CRITICAL',
            r'FATAL',
            r'panic:',
        ]
        
        for pattern in error_patterns:
            if re.search(pattern, logs, re.IGNORECASE):
                return True
        
        return False
    
    def categorize_severity(self, issues: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Categorize issues by severity.
        
        Args:
            issues: List of issues
            
        Returns:
            Issues grouped by severity
        """
        categorized = {
            "critical": [],
            "high": [],
            "medium": [],
            "low": []
        }
        
        for issue in issues:
            severity = issue.get("severity", "medium").lower()
            if severity in categorized:
                categorized[severity].append(issue)
            else:
                categorized["medium"].append(issue)
        
        return categorized


# Quick test
if __name__ == "__main__":
    from ..services.ollama_client import OllamaClient
    
    # Test with mock logs
    test_logs = """
2024-01-15 10:30:45 - INFO - Application started on port 8000
2024-01-15 10:30:46 - INFO - Processing request GET /api/calculate?x=10&y=0
2024-01-15 10:30:47 - ERROR - Division by zero error in calculate endpoint
Traceback (most recent call last):
  File "demo_api.py", line 25, in calculate
    result = x / y
ZeroDivisionError: division by zero
2024-01-15 10:30:48 - ERROR - Request failed with status 500
2024-01-15 10:31:00 - INFO - Processing request GET /
2024-01-15 10:31:01 - INFO - Health check OK
"""
    
    ollama = OllamaClient()
    
    if ollama.ensure_ready():
        analyzer = LogAnalyzer(ollama)
        
        # Quick check
        print(f"Quick check for errors: {analyzer.quick_check(test_logs)}")
        
        # Full analysis
        print("\nRunning full analysis...")
        result = analyzer.analyze(test_logs)
        
        print(f"\nHas issues: {result.get('has_issues')}")
        print(f"Summary: {result.get('summary')}")
        
        if result.get('issues'):
            print("\nIssues found:")
            for issue in result['issues']:
                print(f"  - {issue.get('error_type')}: {issue.get('description')}")
                print(f"    Severity: {issue.get('severity')}")
                print(f"    File: {issue.get('file')}")
                print(f"    Fix: {issue.get('suggested_fix')}")
    else:
        print("Ollama not ready!")
