"""
PR Creator Agent - Creates well-documented pull requests for fixes
Includes Slack notifications for team awareness
"""

from datetime import datetime
from typing import Dict, Any, List, Optional
from ..services.github_client import GitHubClient
from ..services.slack_notifier import SlackNotifier
from .code_fixer import FixResult, FixDecision


class PRCreator:
    """Agent that creates and manages pull requests for fixes."""
    
    def __init__(
        self, 
        github_client: GitHubClient,
        slack_notifier: Optional[SlackNotifier] = None
    ):
        self.github = github_client
        self.slack = slack_notifier or SlackNotifier()
    
    def create_pr_for_fix(
        self,
        fix_result: FixResult,
        base_branch: str = "main",
        notify_slack: bool = True
    ) -> Optional[str]:
        """
        Create a pull request for a fix result.
        
        Args:
            fix_result: FixResult from CodeFixer
            base_branch: Branch to merge into
            notify_slack: Whether to send Slack notification
            
        Returns:
            PR URL if created, None otherwise
        """
        if not fix_result.should_create_pr:
            reason = fix_result.decision.value
            print(f"⏭️  Skipping PR creation: {reason}")
            
            # Notify Slack about skipped fix
            if notify_slack and self.slack.is_configured():
                issue = fix_result.fix.get('issue', {})
                self.slack.notify_fix_skipped(
                    issue_type=issue.get('error_type', 'Unknown'),
                    confidence=fix_result.confidence,
                    reason=f"Confidence below threshold ({fix_result.confidence}%)"
                )
            
            return None
        
        fix = fix_result.fix
        issue = fix.get('issue', {})
        
        # Generate branch name
        error_type = issue.get('error_type', 'unknown')
        safe_error_type = error_type.lower().replace(' ', '-').replace(':', '')[:30]
        timestamp = int(datetime.now().timestamp())
        branch_name = f"autofix/{safe_error_type}-{timestamp}"
        
        # Create branch from latest base
        print(f"🌿 Creating branch: {branch_name}")
        if not self.github.create_branch_from_latest(branch_name, base_branch):
            print("❌ Failed to create branch")
            return None
        
        # Commit the fix
        for file_fix in fix.get('files', []):
            path = file_fix.get('path', '')
            content = file_fix.get('fixed_code', '')
            changes = file_fix.get('changes', 'Fix applied')
            
            if path and content:
                commit_msg = f"🤖 Fix: {changes}"
                print(f"📝 Committing: {path}")
                
                if not self.github.update_file_with_retry(
                    path=path,
                    content=content,
                    message=commit_msg,
                    branch=branch_name,
                    base_branch=base_branch
                ):
                    print(f"❌ Failed to commit {path}")
                    return None
        
        # Generate PR content
        title = self._generate_pr_title(fix_result)
        body = self._generate_pr_body(fix_result)
        labels = fix_result.pr_labels
        
        # Create PR
        print(f"📬 Creating PR: {title}")
        pr_url = self.github.create_pull_request(
            title=title,
            body=body,
            head_branch=branch_name,
            base_branch=base_branch,
            labels=labels,
            sync_before_create=True
        )
        
        if pr_url:
            print(f"✅ PR created: {pr_url}")
            
            # Send Slack notification
            if notify_slack and self.slack.is_configured():
                self._notify_pr_created(pr_url, fix_result)
        else:
            print("❌ Failed to create PR")
            
            if notify_slack and self.slack.is_configured():
                self.slack.notify_error(
                    "Failed to create PR",
                    context=f"Issue: {issue.get('error_type', 'Unknown')}"
                )
        
        return pr_url
    
    def _notify_pr_created(self, pr_url: str, fix_result: FixResult):
        """Send Slack notification about created PR."""
        fix = fix_result.fix
        issue = fix.get('issue', {})
        
        self.slack.notify_pr_created(
            pr_url=pr_url,
            title=self._generate_pr_title(fix_result),
            confidence=fix_result.confidence,
            issue_type=issue.get('error_type', 'Unknown'),
            severity=issue.get('severity', 'unknown'),
            file_path=issue.get('file', 'unknown'),
            warnings=fix_result.warnings[:3],  # Top 3 warnings
            summary=fix.get('explanation', '')[:200]
        )
    
    def _generate_pr_title(self, fix_result: FixResult) -> str:
        """Generate PR title."""
        issue = fix_result.fix.get('issue', {})
        error_type = issue.get('error_type', 'Bug')
        description = issue.get('description', 'Fix issue')
        
        # Keep title concise (GitHub recommends < 72 chars)
        if len(description) > 40:
            description = description[:37] + "..."
        
        # Add confidence indicator
        if fix_result.decision == FixDecision.CREATE_PR:
            prefix = "🤖"
        else:
            prefix = "🤖⚠️"
        
        return f"{prefix} Fix: {error_type} - {description}"
    
    def _generate_pr_body(self, fix_result: FixResult) -> str:
        """Generate comprehensive PR body."""
        fix = fix_result.fix
        issue = fix.get('issue', {})
        
        sections = []
        
        # Header
        sections.append("## 🤖 Automated Fix")
        sections.append("")
        sections.append("This PR was automatically generated by the **Loop Engineering** system.")
        sections.append("")
        
        # Confidence Banner
        confidence = fix_result.confidence
        if confidence >= 80:
            sections.append("> 🟢 **High Confidence Fix** - This fix follows standard patterns and is likely correct.")
        elif confidence >= 50:
            sections.append("> 🟡 **Medium Confidence Fix** - Please review carefully before merging.")
        else:
            sections.append("> 🔴 **Low Confidence Fix** - Requires thorough manual review.")
        sections.append("")
        
        # Issue Details
        sections.append("### 🐛 Issue Detected")
        sections.append("")
        sections.append(f"| Property | Value |")
        sections.append(f"|----------|-------|")
        sections.append(f"| **Error Type** | `{issue.get('error_type', 'Unknown')}` |")
        sections.append(f"| **Severity** | {self._severity_badge(issue.get('severity', 'unknown'))} |")
        sections.append(f"| **File** | `{issue.get('file', 'Unknown')}` |")
        sections.append(f"| **Function** | `{issue.get('function', 'Unknown')}` |")
        sections.append(f"| **Confidence** | {confidence}% |")
        sections.append("")
        
        sections.append(f"**Description:** {issue.get('description', 'No description')}")
        sections.append("")
        sections.append(f"**Root Cause:** {issue.get('root_cause', 'Unknown')}")
        sections.append("")
        
        # Evidence
        evidence = issue.get('evidence', '')
        if evidence:
            sections.append("### 📋 Log Evidence")
            sections.append("")
            sections.append("<details>")
            sections.append("<summary>Click to expand log snippet</summary>")
            sections.append("")
            sections.append("```")
            sections.append(evidence[:800])
            sections.append("```")
            sections.append("</details>")
            sections.append("")
        
        # Fix Explanation
        sections.append("### 🛠️ Fix Applied")
        sections.append("")
        sections.append(fix.get('explanation', 'Fix was applied to resolve the issue.'))
        sections.append("")
        
        # Files Changed
        sections.append("### 📁 Files Changed")
        sections.append("")
        for file_fix in fix.get('files', []):
            path = file_fix.get('path', 'unknown')
            changes = file_fix.get('changes', 'Modified')
            line_numbers = file_fix.get('line_numbers', '')
            
            line_info = f" (lines {line_numbers})" if line_numbers else ""
            sections.append(f"- `{path}`{line_info}")
            sections.append(f"  - {changes}")
        sections.append("")
        
        # Confidence Details
        sections.append("### 🎯 Confidence Analysis")
        sections.append("")
        sections.append(f"**Score:** {confidence}%")
        sections.append("")
        
        if fix.get('confidence_reasoning'):
            sections.append(f"**Reasoning:** {fix['confidence_reasoning']}")
            sections.append("")
        
        # Warnings
        if fix_result.warnings:
            sections.append("### ⚠️ Warnings")
            sections.append("")
            for warning in fix_result.warnings:
                sections.append(f"- {warning}")
            sections.append("")
        
        # Potential risks
        risks = fix.get('potential_risks', [])
        if risks and any(r and r.strip() for r in risks):
            sections.append("### 🚨 Potential Risks")
            sections.append("")
            for risk in risks:
                if risk and risk.strip():
                    sections.append(f"- {risk}")
            sections.append("")
        
        # Testing
        sections.append("### ✅ Verification Checklist")
        sections.append("")
        sections.append("Please verify before merging:")
        sections.append("")
        sections.append("- [ ] Code change is correct")
        sections.append("- [ ] No unintended side effects")
        sections.append("- [ ] Edge cases handled")
        sections.append("- [ ] Tests pass (if applicable)")
        sections.append("")
        
        # Test suggestions
        test_suggestions = fix.get('test_suggestions', [])
        if test_suggestions:
            sections.append("**Suggested test cases:**")
            sections.append("")
            for test in test_suggestions:
                sections.append(f"- [ ] {test}")
            sections.append("")
        
        # Alternative approaches
        alternatives = fix.get('alternative_approaches', [])
        if alternatives and any(a and a.strip() for a in alternatives):
            sections.append("### 💡 Alternative Approaches")
            sections.append("")
            for alt in alternatives:
                if alt and alt.strip():
                    sections.append(f"- {alt}")
            sections.append("")
        
        # Footer
        sections.append("---")
        sections.append("")
        sections.append("### ℹ️ Automation Info")
        sections.append("")
        sections.append(f"- **Generated:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
        sections.append(f"- **Confidence:** {confidence}%")
        sections.append(f"- **Decision:** `{fix_result.decision.value}`")
        sections.append("")
        sections.append("⏰ **This PR will be automatically closed after 7 days if not merged.**")
        sections.append("")
        sections.append("---")
        sections.append("")
        sections.append("*Generated by [Loop Engineering](https://github.com/loop-engineering) 🤖*")
        
        return "\n".join(sections)
    
    def _severity_badge(self, severity: str) -> str:
        """Get severity badge."""
        badges = {
            "critical": "🚨 Critical",
            "high": "🔴 High",
            "medium": "🟡 Medium",
            "low": "🟢 Low"
        }
        return badges.get(severity.lower(), f"⚪ {severity}")
    
    def create_prs_for_fixes(
        self,
        fix_results: List[FixResult],
        base_branch: str = "main",
        notify_slack: bool = True
    ) -> Dict[str, Any]:
        """
        Create PRs for multiple fix results.
        
        Args:
            fix_results: List of FixResults
            base_branch: Branch to merge into
            notify_slack: Whether to send Slack notifications
            
        Returns:
            Summary of PR creation
        """
        summary = {
            "total": len(fix_results),
            "created": [],
            "skipped": [],
            "failed": []
        }
        
        for fix_result in fix_results:
            if not fix_result.should_create_pr:
                summary["skipped"].append({
                    "reason": fix_result.decision.value,
                    "confidence": fix_result.confidence,
                    "issue": fix_result.fix.get('issue', {}).get('error_type', 'unknown')
                })
                continue
            
            try:
                pr_url = self.create_pr_for_fix(
                    fix_result, 
                    base_branch,
                    notify_slack=notify_slack
                )
                
                if pr_url:
                    summary["created"].append({
                        "url": pr_url,
                        "confidence": fix_result.confidence,
                        "decision": fix_result.decision.value,
                        "issue": fix_result.fix.get('issue', {}).get('error_type', 'unknown')
                    })
                else:
                    summary["failed"].append({
                        "reason": "PR creation returned None",
                        "issue": fix_result.fix.get('issue', {}).get('error_type', 'unknown')
                    })
                    
            except Exception as e:
                summary["failed"].append({
                    "reason": str(e),
                    "issue": fix_result.fix.get('issue', {}).get('error_type', 'unknown')
                })
        
        # Send summary to Slack
        if notify_slack and self.slack.is_configured() and summary["created"]:
            self.slack.send_summary(summary)
        
        return summary
    
    def print_summary(self, summary: Dict[str, Any]):
        """Print a formatted summary of PR creation."""
        print("\n" + "=" * 60)
        print("📊 PR CREATION SUMMARY")
        print("=" * 60)
        
        print(f"\n📋 Total issues processed: {summary['total']}")
        print(f"✅ PRs created: {len(summary['created'])}")
        print(f"⏭️  Skipped (low confidence): {len(summary['skipped'])}")
        print(f"❌ Failed: {len(summary['failed'])}")
        
        if summary['created']:
            print("\n🎉 Created PRs:")
            for pr in summary['created']:
                confidence_emoji = "🟢" if pr['confidence'] >= 80 else "🟡"
                print(f"   {confidence_emoji} [{pr['confidence']}%] {pr['issue']}")
                print(f"      └─ {pr['url']}")
        
        if summary['skipped']:
            print("\n⏭️  Skipped (confidence too low):")
            for item in summary['skipped']:
                print(f"   🔴 [{item['confidence']}%] {item['issue']}")
        
        if summary['failed']:
            print("\n❌ Failed:")
            for item in summary['failed']:
                print(f"   - {item['issue']}: {item['reason']}")
        
        print("\n" + "=" * 60)
