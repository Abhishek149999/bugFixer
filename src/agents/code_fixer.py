"""
Code Fixer Agent - Generates code fixes for identified issues
"""

import json
import re
from enum import Enum
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from ..services.ollama_client import OllamaClient
from ..services.github_client import GitHubClient


class FixDecision(Enum):
    """Decision on what to do with a generated fix."""
    CREATE_PR = "create_pr"              # Confidence >= 80%: Create PR automatically
    CREATE_PR_WITH_WARNING = "warning"   # Confidence 50-79%: Create PR with warning label
    SKIP = "skip"                        # Confidence < 50%: Don't create PR
    NEEDS_HUMAN = "needs_human"          # Complex issue, needs manual intervention


@dataclass
class FixResult:
    """Result of fix generation with decision."""
    fix: Dict[str, Any]
    decision: FixDecision
    confidence: int
    warnings: List[str]
    errors: List[str]
    should_create_pr: bool
    
    @property
    def pr_labels(self) -> List[str]:
        """Get labels for PR based on confidence."""
        labels = ["automated-fix"]
        
        if self.decision == FixDecision.CREATE_PR:
            labels.append("high-confidence")
        elif self.decision == FixDecision.CREATE_PR_WITH_WARNING:
            labels.append("needs-careful-review")
            labels.append("medium-confidence")
        
        # Add severity label if available
        severity = self.fix.get('issue', {}).get('severity', '')
        if severity:
            labels.append(f"severity-{severity}")
        
        return labels


class CodeFixer:
    """Agent that generates code fixes for identified issues."""
    
    # Confidence thresholds
    HIGH_CONFIDENCE_THRESHOLD = 80   # >= 80%: Safe to create PR
    MIN_CONFIDENCE_THRESHOLD = 50    # >= 50%: Create PR with warning, < 50%: Skip
    
    SYSTEM_PROMPT = """You are a senior software engineer. Fix the bug and return ONLY valid JSON.

FORMAT (no other text, just this JSON):
{
    "files": [{"path": "file/path.py", "fixed_code": "COMPLETE FILE CONTENT", "changes": "what changed"}],
    "confidence": 75,
    "explanation": "what the fix does"
}

RULES:
- fixed_code = ENTIRE file content, not just changed lines
- confidence: 90-100 simple fix, 70-89 common fix, 50-69 complex, <50 unsure
- Output ONLY the JSON object, nothing else"""

    def __init__(
        self, 
        ollama_client: OllamaClient, 
        github_client: Optional[GitHubClient] = None,
        high_confidence_threshold: int = 80,
        min_confidence_threshold: int = 50
    ):
        self.ollama = ollama_client
        self.github = github_client
        self.HIGH_CONFIDENCE_THRESHOLD = high_confidence_threshold
        self.MIN_CONFIDENCE_THRESHOLD = min_confidence_threshold
    
    def generate_fix(
        self,
        issue: Dict[str, Any],
        current_code: Optional[str] = None,
        file_path: Optional[str] = None
    ) -> FixResult:
        """
        Generate a code fix for an identified issue.
        
        Args:
            issue: Issue dict from LogAnalyzer
            current_code: Current file content (if available)
            file_path: Path to the file (to fetch from GitHub if needed)
            
        Returns:
            FixResult with decision on whether to create PR
        """
        # Try to get current code if not provided
        if not current_code and file_path and self.github:
            current_code = self.github.get_file_content(file_path)
        
        if not current_code:
            return FixResult(
                fix={"issue": issue, "file_path": file_path},
                decision=FixDecision.NEEDS_HUMAN,
                confidence=0,
                warnings=["Could not retrieve current code"],
                errors=["No source code available"],
                should_create_pr=False
            )
        
        prompt = f"""Fix this production issue:

**Issue Details:**
- Error Type: {issue.get('error_type', 'Unknown')}
- Severity: {issue.get('severity', 'Unknown')}
- Description: {issue.get('description', 'No description')}
- File: {issue.get('file', 'Unknown')}
- Function: {issue.get('function', 'Unknown')}
- Root Cause: {issue.get('root_cause', 'Unknown')}
- Suggested Fix: {issue.get('suggested_fix', 'None')}
- Evidence: {issue.get('evidence', 'None')}

**Current Code:**
```python
{current_code}
```

Generate a fix that:
1. Fixes the specific bug mentioned
2. Adds proper error handling
3. Preserves all existing functionality
4. Follows the existing code style
5. Uses FastAPI's HTTPException for error responses where appropriate

IMPORTANT: Be honest about your confidence level. If unsure, score lower.

Respond with ONLY valid JSON containing the complete fixed file."""

        try:
            response = self.ollama.generate(prompt, self.SYSTEM_PROMPT)
            fix = self._parse_response(response)
            
            # Add issue reference to result
            fix['issue'] = issue
            fix['file_path'] = file_path or issue.get('file', 'unknown')
            
            # If we extracted code without a proper path, use the original file path
            if fix.get('files'):
                for f in fix['files']:
                    if f.get('path') == 'extracted' or not f.get('path'):
                        f['path'] = file_path or issue.get('file', 'unknown')
            
            # Validate and decide
            return self._make_decision(fix)
            
        except Exception as e:
            print(f"⚠️  Error generating fix: {e}")
            return FixResult(
                fix={"issue": issue, "file_path": file_path, "error": str(e)},
                decision=FixDecision.SKIP,
                confidence=0,
                warnings=[],
                errors=[f"Fix generation failed: {str(e)}"],
                should_create_pr=False
            )
    
    def _make_decision(self, fix: Dict[str, Any]) -> FixResult:
        """
        Make a decision about the fix based on confidence and validation.
        
        Args:
            fix: Generated fix
            
        Returns:
            FixResult with decision
        """
        confidence = fix.get('confidence', 0)
        warnings = []
        errors = []
        
        # Validate the fix
        validation = self.validate_fix(fix)
        warnings.extend(validation.get('warnings', []))
        errors.extend(validation.get('errors', []))
        
        # Check for potential risks mentioned by LLM
        if fix.get('potential_risks'):
            for risk in fix['potential_risks']:
                if risk and risk.strip():
                    warnings.append(f"Potential risk: {risk}")
        
        # Determine decision based on confidence and validation
        if errors:
            # Has validation errors - skip
            decision = FixDecision.SKIP
            should_create_pr = False
            
        elif confidence >= self.HIGH_CONFIDENCE_THRESHOLD:
            # High confidence - create PR
            decision = FixDecision.CREATE_PR
            should_create_pr = True
            print(f"✅ High confidence fix ({confidence}%) - will create PR")
            
        elif confidence >= self.MIN_CONFIDENCE_THRESHOLD:
            # Medium confidence - create PR with warning
            decision = FixDecision.CREATE_PR_WITH_WARNING
            should_create_pr = True
            warnings.append(f"Medium confidence ({confidence}%) - requires careful review")
            print(f"⚠️  Medium confidence fix ({confidence}%) - will create PR with warnings")
            
        else:
            # Low confidence - skip
            decision = FixDecision.SKIP
            should_create_pr = False
            warnings.append(f"Low confidence ({confidence}%) - PR not created")
            print(f"❌ Low confidence fix ({confidence}%) - skipping PR creation")
        
        # Add confidence reasoning to warnings for transparency
        if fix.get('confidence_reasoning'):
            warnings.append(f"Confidence reasoning: {fix['confidence_reasoning']}")
        
        return FixResult(
            fix=fix,
            decision=decision,
            confidence=confidence,
            warnings=warnings,
            errors=errors,
            should_create_pr=should_create_pr
        )
    
    def generate_fix_from_analysis(
        self,
        analysis: Dict[str, Any],
        file_contents: Optional[Dict[str, str]] = None
    ) -> List[FixResult]:
        """
        Generate fixes for all issues in an analysis result.
        
        Args:
            analysis: Result from LogAnalyzer
            file_contents: Dict mapping file paths to content
            
        Returns:
            List of FixResults
        """
        results = []
        
        if not analysis.get('has_issues'):
            return results
        
        file_contents = file_contents or {}
        
        for issue in analysis.get('issues', []):
            file_path = issue.get('file', 'unknown')
            current_code = file_contents.get(file_path)
            
            # Try to fetch from GitHub if not provided
            if not current_code and self.github and file_path != 'unknown':
                current_code = self.github.get_file_content(file_path)
            
            result = self.generate_fix(issue, current_code, file_path)
            results.append(result)
        
        return results
    
    def _parse_response(self, response: str) -> Dict[str, Any]:
        """Parse LLM response and extract JSON or code."""
        
        # Try direct JSON parse first
        try:
            return json.loads(response.strip())
        except json.JSONDecodeError:
            pass
        
        # Try to extract JSON from ```json blocks
        json_block_match = re.search(r'```json\s*([\s\S]*?)\s*```', response)
        if json_block_match:
            try:
                result = json.loads(json_block_match.group(1))
                print(f"    ✅ Extracted JSON from ```json block")
                # Normalize the response format
                return self._normalize_fix_response(result)
            except json.JSONDecodeError:
                pass
        
        # Try to find any JSON object in the response
        # Look for objects with known keys
        json_patterns = [
            r'\{\s*"files"\s*:\s*\[[\s\S]*?\]\s*,[\s\S]*?\}',  # Full format with files array
            r'\{\s*"fixed_code"\s*:\s*"[\s\S]*?"\s*,\s*"confidence"\s*:\s*\d+\s*\}',  # Simple format
            r'\{\s*"fixed_code"\s*:[\s\S]*?"confidence"\s*:\s*\d+[\s\S]*?\}',  # Flexible simple format
        ]
        
        for pattern in json_patterns:
            match = re.search(pattern, response)
            if match:
                try:
                    result = json.loads(match.group(0))
                    print(f"    ✅ Extracted JSON from response text")
                    return self._normalize_fix_response(result)
                except json.JSONDecodeError:
                    continue
        
        # Try to find ANY valid JSON object
        brace_start = response.find('{')
        if brace_start != -1:
            # Find matching closing brace
            depth = 0
            for i, char in enumerate(response[brace_start:], brace_start):
                if char == '{':
                    depth += 1
                elif char == '}':
                    depth -= 1
                    if depth == 0:
                        try:
                            result = json.loads(response[brace_start:i+1])
                            print(f"    ✅ Extracted JSON object from response")
                            return self._normalize_fix_response(result)
                        except json.JSONDecodeError:
                            break
        
        # Last resort: Extract Python code from ```python blocks
        print(f"⚠️  Could not parse JSON from code fix response")
        print(f"    Attempting to extract fix from code blocks...")
        
        code_blocks = re.findall(r'```python\s*([\s\S]*?)\s*```', response)
        if code_blocks:
            # Use the last/largest code block (usually the most complete)
            best_code = max(code_blocks, key=len)
            
            # Validate Python syntax
            try:
                compile(best_code, '<string>', 'exec')
                print(f"    ✅ Extracted valid Python code ({len(best_code)} chars)")
                return {
                    "files": [{
                        "path": "extracted",
                        "fixed_code": best_code,
                        "changes": "Extracted from code block"
                    }],
                    "confidence": 60,
                    "explanation": "Fix extracted from Python code block"
                }
            except SyntaxError as e:
                print(f"    ⚠️  Extracted code has syntax errors: {e}")
        
        # Complete failure
        return {
            "files": [],
            "confidence": 0,
            "explanation": "Could not parse fix from LLM response",
            "raw_response": response[:500]
        }
    
    def _normalize_fix_response(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Normalize different response formats to standard format."""
        # If it's the simple format (fixed_code, confidence), convert to files format
        if "fixed_code" in result and "files" not in result:
            return {
                "files": [{
                    "path": "extracted",
                    "fixed_code": result["fixed_code"],
                    "changes": result.get("changes", "Fix applied")
                }],
                "confidence": result.get("confidence", 70),
                "explanation": result.get("explanation", "")
            }
        return result
    
    def validate_fix(self, fix: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate a generated fix (basic validation).
        
        Args:
            fix: Fix result to validate
            
        Returns:
            Validation result with warnings and errors
        """
        validation = {
            "valid": True,
            "warnings": [],
            "errors": []
        }
        
        # Check if fix has content
        if not fix.get('files'):
            validation['valid'] = False
            validation['errors'].append("No files in fix")
            return validation
        
        for file_fix in fix.get('files', []):
            # Check for required fields
            if not file_fix.get('fixed_code'):
                validation['valid'] = False
                validation['errors'].append(f"No fixed code for {file_fix.get('path', 'unknown')}")
                continue
            
            fixed_code = file_fix.get('fixed_code', '')
            path = file_fix.get('path', '')
            
            # Syntax check for Python files
            if path.endswith('.py'):
                try:
                    compile(fixed_code, '<string>', 'exec')
                except SyntaxError as e:
                    validation['valid'] = False
                    validation['errors'].append(f"Python syntax error in {path}: {e}")
            
            # Warn about large changes
            original = file_fix.get('original_code', '')
            if original and len(fixed_code) > len(original) * 2:
                validation['warnings'].append(f"Fix is significantly larger than original in {path}")
            
            # Check for removed imports
            if 'import' in original:
                original_imports = set(re.findall(r'^(?:from|import)\s+\S+', original, re.MULTILINE))
                fixed_imports = set(re.findall(r'^(?:from|import)\s+\S+', fixed_code, re.MULTILINE))
                removed = original_imports - fixed_imports
                if removed:
                    validation['warnings'].append(f"Imports may have been removed: {removed}")
        
        return validation
    
    def format_fix_for_commit(self, fix_result: FixResult) -> Dict[str, str]:
        """
        Format fix for committing to GitHub.
        
        Args:
            fix_result: FixResult object
            
        Returns:
            Dict mapping file paths to new content
        """
        changes = {}
        
        for file_fix in fix_result.fix.get('files', []):
            path = file_fix.get('path', '')
            content = file_fix.get('fixed_code', '')
            
            if path and content:
                changes[path] = content
        
        return changes
    
    def get_pr_body_additions(self, fix_result: FixResult) -> str:
        """
        Get additional content for PR body based on fix result.
        
        Args:
            fix_result: FixResult object
            
        Returns:
            Markdown string to add to PR body
        """
        sections = []
        
        # Confidence indicator
        confidence = fix_result.confidence
        if confidence >= self.HIGH_CONFIDENCE_THRESHOLD:
            indicator = "🟢 High"
        elif confidence >= self.MIN_CONFIDENCE_THRESHOLD:
            indicator = "🟡 Medium"
        else:
            indicator = "🔴 Low"
        
        sections.append(f"### 🎯 Fix Confidence: {indicator} ({confidence}%)")
        
        # Confidence reasoning
        if fix_result.fix.get('confidence_reasoning'):
            sections.append(f"\n**Reasoning**: {fix_result.fix['confidence_reasoning']}")
        
        # Warnings
        if fix_result.warnings:
            sections.append("\n### ⚠️ Warnings")
            for warning in fix_result.warnings:
                sections.append(f"- {warning}")
        
        # Potential risks
        risks = fix_result.fix.get('potential_risks', [])
        if risks and any(r.strip() for r in risks):
            sections.append("\n### 🚨 Potential Risks")
            for risk in risks:
                if risk.strip():
                    sections.append(f"- {risk}")
        
        # Test suggestions
        tests = fix_result.fix.get('test_suggestions', [])
        if tests:
            sections.append("\n### ✅ Suggested Tests")
            for test in tests:
                sections.append(f"- {test}")
        
        # Alternative approaches
        alternatives = fix_result.fix.get('alternative_approaches', [])
        if alternatives and any(a.strip() for a in alternatives):
            sections.append("\n### 💡 Alternative Approaches")
            for alt in alternatives:
                if alt.strip():
                    sections.append(f"- {alt}")
        
        return "\n".join(sections)
    
    @staticmethod
    def summarize_results(results: List[FixResult]) -> Dict[str, Any]:
        """
        Summarize multiple fix results.
        
        Args:
            results: List of FixResults
            
        Returns:
            Summary dict
        """
        return {
            "total": len(results),
            "will_create_pr": sum(1 for r in results if r.should_create_pr),
            "high_confidence": sum(1 for r in results if r.decision == FixDecision.CREATE_PR),
            "medium_confidence": sum(1 for r in results if r.decision == FixDecision.CREATE_PR_WITH_WARNING),
            "skipped": sum(1 for r in results if r.decision == FixDecision.SKIP),
            "needs_human": sum(1 for r in results if r.decision == FixDecision.NEEDS_HUMAN),
            "avg_confidence": sum(r.confidence for r in results) / len(results) if results else 0
        }
