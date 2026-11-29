"""
Slack Notifier - Send notifications to Slack channels
"""

import os
import json
import requests
from typing import Dict, Any, List, Optional
from datetime import datetime


class SlackNotifier:
    """Send notifications to Slack via webhooks."""
    
    def __init__(self, webhook_url: Optional[str] = None):
        self.webhook_url = webhook_url or os.getenv("SLACK_WEBHOOK_URL")
        
        if not self.webhook_url:
            print("⚠️  Slack webhook URL not configured. Notifications disabled.")
    
    def is_configured(self) -> bool:
        """Check if Slack is configured."""
        return bool(self.webhook_url)
    
    def send_message(self, message: Dict[str, Any]) -> bool:
        """
        Send a message to Slack.
        
        Args:
            message: Slack message payload (blocks format)
            
        Returns:
            True if sent successfully
        """
        if not self.is_configured():
            return False
        
        try:
            response = requests.post(
                self.webhook_url,
                json=message,
                headers={"Content-Type": "application/json"},
                timeout=10
            )
            return response.status_code == 200
        except Exception as e:
            print(f"⚠️  Failed to send Slack notification: {e}")
            return False
    
    def notify_pr_created(
        self,
        pr_url: str,
        title: str,
        confidence: int,
        issue_type: str,
        severity: str,
        file_path: str,
        warnings: List[str] = None,
        summary: str = ""
    ) -> bool:
        """
        Send notification about a created PR.
        
        Args:
            pr_url: URL of the PR
            title: PR title
            confidence: Fix confidence percentage
            issue_type: Type of error fixed
            severity: Issue severity
            file_path: File that was fixed
            warnings: List of warnings
            summary: Brief summary of the fix
            
        Returns:
            True if sent successfully
        """
        # Determine confidence color and emoji
        if confidence >= 80:
            color = "#36a64f"  # Green
            confidence_emoji = "🟢"
            confidence_text = "High"
        elif confidence >= 50:
            color = "#ffc107"  # Yellow
            confidence_emoji = "🟡"
            confidence_text = "Medium"
        else:
            color = "#dc3545"  # Red
            confidence_emoji = "🔴"
            confidence_text = "Low"
        
        # Severity emoji
        severity_emoji = {
            "critical": "🚨",
            "high": "🔴",
            "medium": "🟡",
            "low": "🟢"
        }.get(severity.lower(), "⚪")
        
        # Build message blocks
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "🤖 Automated PR Created",
                    "emoji": True
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*<{pr_url}|{title}>*"
                }
            },
            {
                "type": "section",
                "fields": [
                    {
                        "type": "mrkdwn",
                        "text": f"*Issue Type:*\n`{issue_type}`"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Severity:*\n{severity_emoji} {severity}"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Confidence:*\n{confidence_emoji} {confidence_text} ({confidence}%)"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*File:*\n`{file_path}`"
                    }
                ]
            }
        ]
        
        # Add summary if provided
        if summary:
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Summary:*\n{summary[:500]}"
                }
            })
        
        # Add warnings if any
        if warnings:
            warning_text = "\n".join([f"• {w}" for w in warnings[:5]])
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*⚠️ Warnings:*\n{warning_text}"
                }
            })
        
        # Add action buttons
        blocks.append({
            "type": "actions",
            "elements": [
                {
                    "type": "button",
                    "text": {
                        "type": "plain_text",
                        "text": "📝 Review PR",
                        "emoji": True
                    },
                    "url": pr_url,
                    "style": "primary"
                },
                {
                    "type": "button",
                    "text": {
                        "type": "plain_text",
                        "text": "📁 View Files",
                        "emoji": True
                    },
                    "url": f"{pr_url}/files"
                }
            ]
        })
        
        # Add context (timestamp)
        blocks.append({
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"🕐 Created at {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')} by Loop Engineering"
                }
            ]
        })
        
        message = {
            "blocks": blocks,
            "attachments": [
                {
                    "color": color,
                    "blocks": []
                }
            ]
        }
        
        return self.send_message(message)
    
    def notify_issue_detected(
        self,
        issue_type: str,
        severity: str,
        description: str,
        file_path: str,
        evidence: str = ""
    ) -> bool:
        """
        Send notification about a detected issue (before fix).
        
        Args:
            issue_type: Type of error detected
            severity: Issue severity
            description: Issue description
            file_path: File with the issue
            evidence: Log evidence
            
        Returns:
            True if sent successfully
        """
        severity_emoji = {
            "critical": "🚨",
            "high": "🔴",
            "medium": "🟡",
            "low": "🟢"
        }.get(severity.lower(), "⚪")
        
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"{severity_emoji} Production Issue Detected",
                    "emoji": True
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*{issue_type}*: {description}"
                }
            },
            {
                "type": "section",
                "fields": [
                    {
                        "type": "mrkdwn",
                        "text": f"*File:*\n`{file_path}`"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Severity:*\n{severity_emoji} {severity}"
                    }
                ]
            }
        ]
        
        if evidence:
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Evidence:*\n```{evidence[:300]}```"
                }
            })
        
        blocks.append({
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": "🤖 Loop Engineering is analyzing and generating a fix..."
                }
            ]
        })
        
        return self.send_message({"blocks": blocks})
    
    def notify_fix_skipped(
        self,
        issue_type: str,
        confidence: int,
        reason: str
    ) -> bool:
        """
        Notify that a fix was skipped due to low confidence.
        
        Args:
            issue_type: Type of error
            confidence: Fix confidence
            reason: Why it was skipped
            
        Returns:
            True if sent successfully
        """
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "⏭️ Automated Fix Skipped",
                    "emoji": True
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Issue:* `{issue_type}`\n*Confidence:* 🔴 {confidence}%\n*Reason:* {reason}"
                }
            },
            {
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": "👨‍💻 This issue requires manual intervention."
                    }
                ]
            }
        ]
        
        return self.send_message({"blocks": blocks})
    
    def notify_pr_lifecycle(
        self,
        action: str,  # "merged", "closed", "updated"
        pr_url: str,
        title: str
    ) -> bool:
        """
        Notify about PR lifecycle events.
        
        Args:
            action: What happened to the PR
            pr_url: PR URL
            title: PR title
            
        Returns:
            True if sent successfully
        """
        emoji_map = {
            "merged": "✅",
            "closed": "🔒",
            "updated": "🔄"
        }
        emoji = emoji_map.get(action, "ℹ️")
        
        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"{emoji} *PR {action.title()}:* <{pr_url}|{title}>"
                }
            }
        ]
        
        return self.send_message({"blocks": blocks})
    
    def notify_error(self, error_message: str, context: str = "") -> bool:
        """
        Notify about system errors.
        
        Args:
            error_message: Error description
            context: Additional context
            
        Returns:
            True if sent successfully
        """
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "❌ Loop Engineering Error",
                    "emoji": True
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"```{error_message}```"
                }
            }
        ]
        
        if context:
            blocks.append({
                "type": "context",
                "elements": [
                    {
                        "type": "mrkdwn",
                        "text": f"Context: {context}"
                    }
                ]
            })
        
        return self.send_message({"blocks": blocks})
    
    def send_summary(self, summary: Dict[str, Any]) -> bool:
        """
        Send a summary of loop execution.
        
        Args:
            summary: Summary dict with created, skipped, failed counts
            
        Returns:
            True if sent successfully
        """
        created = len(summary.get('created', []))
        skipped = len(summary.get('skipped', []))
        failed = len(summary.get('failed', []))
        total = summary.get('total', 0)
        
        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": "📊 Loop Execution Summary",
                    "emoji": True
                }
            },
            {
                "type": "section",
                "fields": [
                    {
                        "type": "mrkdwn",
                        "text": f"*Total Issues:*\n{total}"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*PRs Created:*\n✅ {created}"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Skipped (Low Conf):*\n⏭️ {skipped}"
                    },
                    {
                        "type": "mrkdwn",
                        "text": f"*Failed:*\n❌ {failed}"
                    }
                ]
            }
        ]
        
        # List created PRs
        if summary.get('created'):
            pr_list = "\n".join([f"• <{pr['url']}|{pr['confidence']}% confidence>" for pr in summary['created'][:5]])
            blocks.append({
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"*Created PRs:*\n{pr_list}"
                }
            })
        
        return self.send_message({"blocks": blocks})


# Test
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    
    notifier = SlackNotifier()
    
    if notifier.is_configured():
        print("Testing Slack notification...")
        success = notifier.notify_pr_created(
            pr_url="https://github.com/test/repo/pull/1",
            title="🤖 Fix: ZeroDivisionError - Add validation",
            confidence=85,
            issue_type="ZeroDivisionError",
            severity="high",
            file_path="src/demo_api.py",
            warnings=["Medium confidence - requires review"],
            summary="Added check for y == 0 before division"
        )
        print(f"Notification sent: {success}")
    else:
        print("Slack not configured. Set SLACK_WEBHOOK_URL env var.")
