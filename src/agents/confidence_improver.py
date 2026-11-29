"""
Confidence Improver - Attempts to improve fix confidence through iterative refinement

Strategy:
- Up to 3 refinement attempts
- Abort if confidence decreases for 2 consecutive iterations
- Track improvement history for debugging
"""

import json
import re
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from ..services.ollama_client import OllamaClient


@dataclass
class RefinementResult:
    """Result of a refinement attempt."""
    improved: bool
    original_confidence: int
    final_confidence: int
    refined_fix: Dict[str, Any]
    iterations_attempted: int
    iterations_successful: int
    aborted: bool
    abort_reason: Optional[str]
    history: List[Dict[str, Any]] = field(default_factory=list)
    improvement_notes: List[str] = field(default_factory=list)


class ConfidenceImprover:
    """
    Improves fix confidence through iterative refinement.
    
    Rules:
    - Maximum 3 attempts
    - Abort if confidence decreases 2 consecutive times
    - Track all iterations for debugging
    """
    
    MAX_ATTEMPTS = 3
    CONSECUTIVE_DECREASE_LIMIT = 2
    
    REFINEMENT_PROMPT = """You previously generated a fix with {confidence}% confidence.
We need to improve this to at least {threshold}%.

**Original Issue:**
- Error Type: {error_type}
- Description: {description}
- Root Cause: {root_cause}
- File: {file_path}

**Your Previous Fix:**
```python
{previous_fix}
```

**Previous Confidence Reasoning:** {confidence_reasoning}

**Previous Concerns:** {remaining_concerns}

**Iteration {iteration} of {max_iterations} - Focus:**
{iteration_focus}

**Instructions:**
1. Address the specific concerns mentioned above
2. Add more robust error handling if possible
3. Consider edge cases
4. Be HONEST about confidence - only increase if genuinely more confident

Output ONLY valid JSON:
{{
    "files": [
        {{
            "path": "{file_path}",
            "fixed_code": "COMPLETE fixed file content",
            "changes": "what was improved",
            "line_numbers": "lines modified"
        }}
    ],
    "confidence": <number 0-100>,
    "confidence_reasoning": "specific reasoning for this confidence level",
    "improvements_made": ["list", "of", "improvements"],
    "remaining_concerns": ["list", "of", "remaining", "concerns"],
    "test_suggestions": ["test", "cases"],
    "explanation": "detailed explanation"
}}"""

    ITERATION_FOCUSES = {
        1: """FOCUS: Edge Cases
- What if input is null/None/empty?
- What if input is at boundary values (0, negative, very large)?
- What if there's a type mismatch?
Address these in your improved fix.""",

        2: """FOCUS: Robustness & Error Messages
- Is error handling complete?
- Are error messages helpful for debugging?
- Does the fix follow FastAPI/Python best practices?
Make it production-ready.""",

        3: """FOCUS: Final Review
- Is the fix syntactically correct?
- Does it preserve ALL existing functionality?
- Are there any imports missing?
This is your final attempt - make it count."""
    }

    def __init__(
        self,
        ollama_client: OllamaClient,
        target_confidence: int = 80
    ):
        self.ollama = ollama_client
        self.target_confidence = target_confidence
    
    def improve_fix(
        self,
        original_fix: Dict[str, Any],
        issue: Dict[str, Any],
        current_code: str
    ) -> RefinementResult:
        """
        Attempt to improve a fix through iterative refinement.
        
        Rules:
        - Max 3 attempts
        - Abort if confidence decreases 2 times in a row
        - Stop early if target reached
        
        Args:
            original_fix: The original fix dict
            issue: The issue being fixed
            current_code: Current file content
            
        Returns:
            RefinementResult with improved fix and history
        """
        original_confidence = original_fix.get('confidence', 0)
        
        # If already above target, no refinement needed
        if original_confidence >= self.target_confidence:
            return RefinementResult(
                improved=False,
                original_confidence=original_confidence,
                final_confidence=original_confidence,
                refined_fix=original_fix,
                iterations_attempted=0,
                iterations_successful=0,
                aborted=False,
                abort_reason=None,
                history=[],
                improvement_notes=["Already above target confidence"]
            )
        
        # Initialize tracking
        best_fix = original_fix.copy()
        best_confidence = original_confidence
        history = []
        consecutive_decreases = 0
        iterations_successful = 0
        aborted = False
        abort_reason = None
        
        print(f"\n🔧 Starting confidence improvement: {original_confidence}% → target {self.target_confidence}%")
        
        for iteration in range(1, self.MAX_ATTEMPTS + 1):
            previous_confidence = best_confidence
            
            print(f"\n   📍 Iteration {iteration}/{self.MAX_ATTEMPTS}")
            
            # Get previous fix code
            previous_fix_code = ""
            if best_fix.get('files'):
                previous_fix_code = best_fix['files'][0].get('fixed_code', '')[:3000]
            
            # Build prompt
            prompt = self.REFINEMENT_PROMPT.format(
                confidence=best_confidence,
                threshold=self.target_confidence,
                error_type=issue.get('error_type', 'Unknown'),
                description=issue.get('description', ''),
                root_cause=issue.get('root_cause', ''),
                file_path=issue.get('file', 'unknown'),
                previous_fix=previous_fix_code,
                confidence_reasoning=best_fix.get('confidence_reasoning', 'None provided'),
                remaining_concerns=", ".join(best_fix.get('remaining_concerns', ['None specified'])),
                iteration=iteration,
                max_iterations=self.MAX_ATTEMPTS,
                iteration_focus=self.ITERATION_FOCUSES.get(iteration, "General improvement")
            )
            
            try:
                response = self.ollama.generate(prompt)
                refined = self._parse_response(response)
                
                new_confidence = refined.get('confidence', 0)
                
                # Record history
                history.append({
                    "iteration": iteration,
                    "confidence_before": previous_confidence,
                    "confidence_after": new_confidence,
                    "improvements": refined.get('improvements_made', []),
                    "concerns": refined.get('remaining_concerns', [])
                })
                
                # Check for improvement
                if new_confidence > best_confidence:
                    print(f"      ✅ Improved: {best_confidence}% → {new_confidence}%")
                    best_fix = refined
                    best_confidence = new_confidence
                    consecutive_decreases = 0
                    iterations_successful += 1
                    
                    # Check if target reached
                    if new_confidence >= self.target_confidence:
                        print(f"      🎯 Target reached!")
                        break
                        
                elif new_confidence < previous_confidence:
                    consecutive_decreases += 1
                    print(f"      ⬇️  Decreased: {previous_confidence}% → {new_confidence}% (consecutive: {consecutive_decreases})")
                    
                    # Check abort condition
                    if consecutive_decreases >= self.CONSECUTIVE_DECREASE_LIMIT:
                        aborted = True
                        abort_reason = f"Confidence decreased {consecutive_decreases} consecutive times"
                        print(f"      🛑 Aborting: {abort_reason}")
                        break
                else:
                    print(f"      ➡️  No change: {new_confidence}%")
                    # If no change and we've tried multiple times, may be stuck
                    if iteration >= 2:
                        concerns = refined.get('remaining_concerns', [])
                        if concerns:
                            print(f"      ℹ️  Concerns: {', '.join(concerns[:2])}")
                        
            except Exception as e:
                print(f"      ❌ Error: {e}")
                history.append({
                    "iteration": iteration,
                    "error": str(e)
                })
        
        # Copy over issue reference
        best_fix['issue'] = issue
        
        # Compile improvement notes
        improvement_notes = []
        for h in history:
            if h.get('improvements'):
                improvement_notes.extend(h['improvements'])
        
        improved = best_confidence > original_confidence
        
        # Summary
        print(f"\n   📊 Refinement complete:")
        print(f"      Original: {original_confidence}%")
        print(f"      Final:    {best_confidence}%")
        print(f"      Improved: {'Yes ✅' if improved else 'No ❌'}")
        if aborted:
            print(f"      Aborted:  Yes - {abort_reason}")
        
        return RefinementResult(
            improved=improved,
            original_confidence=original_confidence,
            final_confidence=best_confidence,
            refined_fix=best_fix,
            iterations_attempted=len([h for h in history if 'error' not in h]),
            iterations_successful=iterations_successful,
            aborted=aborted,
            abort_reason=abort_reason,
            history=history,
            improvement_notes=improvement_notes
        )
    
    def _parse_response(self, response: str) -> Dict[str, Any]:
        """Parse LLM response."""
        try:
            return json.loads(response)
        except json.JSONDecodeError:
            pass
        
        # Try to extract JSON
        match = re.search(r'\{[\s\S]*\}', response)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        
        return {
            "confidence": 0,
            "confidence_reasoning": "Could not parse response",
            "files": [],
            "remaining_concerns": ["Failed to parse LLM response"]
        }
    
    def should_attempt_improvement(
        self,
        confidence: int,
        issue: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """
        Determine if improvement should be attempted.
        
        Args:
            confidence: Current confidence
            issue: Issue being fixed
            
        Returns:
            Tuple of (should_attempt, reason)
        """
        # Already high confidence
        if confidence >= self.target_confidence:
            return False, "Already above target confidence"
        
        # Very low confidence might not be improvable
        if confidence < 15:
            return False, "Confidence too low (< 15%) - likely needs human intervention"
        
        # Check if issue type is typically improvable
        improvable_types = [
            'ZeroDivisionError', 'DivisionByZero',
            'NullPointerException', 'AttributeError', 'TypeError',
            'KeyError', 'IndexError', 'ValueError',
            'ValidationError', 'HTTPException'
        ]
        
        error_type = issue.get('error_type', '')
        is_common_error = any(t.lower() in error_type.lower() for t in improvable_types)
        
        if is_common_error:
            return True, f"Common error type ({error_type}) - refinement likely to help"
        
        # Borderline confidence - worth trying
        if 30 <= confidence < self.target_confidence:
            return True, f"Borderline confidence ({confidence}%) - refinement may help"
        
        return True, "Attempting improvement"  # Default to trying
    
    def get_human_suggestions(
        self,
        result: RefinementResult,
        issue: Dict[str, Any]
    ) -> List[str]:
        """
        Get suggestions for human reviewers based on refinement result.
        
        Args:
            result: RefinementResult from improve_fix
            issue: Original issue
            
        Returns:
            List of suggestions
        """
        suggestions = []
        
        if result.aborted:
            suggestions.append(f"⚠️ Refinement aborted: {result.abort_reason}")
            suggestions.append("The fix may be fundamentally incorrect - manual review strongly recommended")
        
        if result.final_confidence < 50:
            suggestions.append("Low confidence suggests the fix may be incomplete or incorrect")
            suggestions.append("Consider checking if the issue was correctly identified")
        
        # Collect remaining concerns from history
        all_concerns = set()
        for h in result.history:
            for concern in h.get('concerns', []):
                all_concerns.add(concern)
        
        for concern in list(all_concerns)[:5]:
            suggestions.append(f"Address: {concern}")
        
        # Type-specific suggestions
        error_type = issue.get('error_type', '').lower()
        
        if 'division' in error_type or 'zero' in error_type:
            suggestions.append("Verify zero check covers all code paths")
        
        if 'null' in error_type or 'none' in error_type or 'attribute' in error_type:
            suggestions.append("Check all possible sources of null values")
        
        if 'index' in error_type or 'key' in error_type:
            suggestions.append("Verify bounds/key validation for all inputs")
        
        return suggestions
