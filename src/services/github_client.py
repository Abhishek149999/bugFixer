"""
GitHub Client - Interface for GitHub API operations
Handles PR creation, branch management, sync, and PR lifecycle
"""

import os
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any, Tuple
from github import Github, GithubException
from github.Repository import Repository
from github.PullRequest import PullRequest


class GitHubClient:
    """Client for GitHub API operations."""
    
    def __init__(
        self,
        token: Optional[str] = None,
        owner: Optional[str] = None,
        repo: Optional[str] = None
    ):
        self.token = token or os.getenv("GITHUB_TOKEN")
        self.owner = owner or os.getenv("GITHUB_OWNER")
        self.repo_name = repo or os.getenv("GITHUB_REPO")
        
        if not self.token:
            raise ValueError("GitHub token is required. Set GITHUB_TOKEN env var.")
        if not self.owner or not self.repo_name:
            raise ValueError("GitHub owner and repo are required. Set GITHUB_OWNER and GITHUB_REPO env vars.")
        
        self.github = Github(self.token)
        self._repo: Optional[Repository] = None
    
    @property
    def repo(self) -> Repository:
        """Get the repository object (lazy loaded)."""
        if self._repo is None:
            self._repo = self.github.get_repo(f"{self.owner}/{self.repo_name}")
        return self._repo
    
    def get_file_content(self, path: str, ref: str = "main") -> Optional[str]:
        """
        Get content of a file from the repository.
        
        Args:
            path: File path in repository
            ref: Branch or commit reference
            
        Returns:
            File content as string, or None if not found
        """
        try:
            content = self.repo.get_contents(path, ref=ref)
            if hasattr(content, 'decoded_content'):
                return content.decoded_content.decode('utf-8')
            return None
        except GithubException as e:
            if e.status == 404:
                return None
            raise
    
    def get_branch_sha(self, branch_name: str) -> Optional[str]:
        """Get the latest commit SHA for a branch."""
        try:
            branch = self.repo.get_branch(branch_name)
            return branch.commit.sha
        except GithubException:
            return None
    
    def is_branch_behind(self, feature_branch: str, base_branch: str = "main") -> Tuple[bool, int]:
        """
        Check if feature branch is behind base branch.
        
        Args:
            feature_branch: The branch to check
            base_branch: The base branch to compare against
            
        Returns:
            Tuple of (is_behind, commits_behind_count)
        """
        try:
            comparison = self.repo.compare(feature_branch, base_branch)
            behind_by = comparison.ahead_by  # From feature's perspective, base is "ahead"
            return behind_by > 0, behind_by
        except GithubException:
            return False, 0
    
    def sync_branch_with_base(self, feature_branch: str, base_branch: str = "main") -> bool:
        """
        Sync feature branch with base branch by merging base into feature.
        
        Args:
            feature_branch: Branch to update
            base_branch: Base branch to sync from
            
        Returns:
            True if sync successful or not needed, False on conflict
        """
        try:
            is_behind, commits_behind = self.is_branch_behind(feature_branch, base_branch)
            
            if not is_behind:
                print(f"✅ Branch {feature_branch} is up to date with {base_branch}")
                return True
            
            print(f"🔄 Branch {feature_branch} is {commits_behind} commits behind {base_branch}")
            print(f"   Syncing...")
            
            # Get the latest SHA of base branch
            base_sha = self.get_branch_sha(base_branch)
            feature_sha = self.get_branch_sha(feature_branch)
            
            if not base_sha or not feature_sha:
                print("❌ Could not get branch SHAs")
                return False
            
            # Try to merge base into feature
            try:
                merge_result = self.repo.merge(
                    base=feature_branch,
                    head=base_sha,
                    commit_message=f"🔄 Sync {feature_branch} with {base_branch}"
                )
                print(f"✅ Successfully synced branch: {merge_result.sha[:7]}")
                return True
                
            except GithubException as e:
                if e.status == 409:  # Merge conflict
                    print(f"⚠️  Merge conflict! Cannot auto-sync {feature_branch}")
                    return False
                raise
                
        except GithubException as e:
            print(f"❌ Failed to sync branch: {e}")
            return False
    
    def create_branch(self, branch_name: str, base_branch: str = "main") -> bool:
        """
        Create a new branch from base.
        
        Args:
            branch_name: Name of the new branch
            base_branch: Branch to create from
            
        Returns:
            True if successful
        """
        try:
            # Get base branch SHA
            base = self.repo.get_branch(base_branch)
            base_sha = base.commit.sha
            
            # Create new branch
            self.repo.create_git_ref(
                ref=f"refs/heads/{branch_name}",
                sha=base_sha
            )
            return True
            
        except GithubException as e:
            if e.status == 422:  # Branch already exists
                print(f"⚠️  Branch {branch_name} already exists")
                # Sync it with base to ensure it's up to date
                return self.sync_branch_with_base(branch_name, base_branch)
            raise
    
    def create_branch_from_latest(self, branch_name: str, base_branch: str = "main") -> bool:
        """
        Create a new branch ensuring it's based on the latest base branch.
        If branch exists and is behind, sync it.
        
        Args:
            branch_name: Name of the new branch
            base_branch: Branch to create from
            
        Returns:
            True if successful
        """
        # Check if branch exists
        existing_sha = self.get_branch_sha(branch_name)
        
        if existing_sha:
            # Branch exists - sync with base
            return self.sync_branch_with_base(branch_name, base_branch)
        else:
            # Create new branch from latest base
            return self.create_branch(branch_name, base_branch)
    
    def update_file(
        self,
        path: str,
        content: str,
        message: str,
        branch: str
    ) -> bool:
        """
        Create or update a file in the repository.
        
        Args:
            path: File path
            content: New file content
            message: Commit message
            branch: Branch to commit to
            
        Returns:
            True if successful
        """
        try:
            # Try to get existing file for SHA
            try:
                existing = self.repo.get_contents(path, ref=branch)
                sha = existing.sha
            except GithubException:
                sha = None
            
            if sha:
                # Update existing file
                self.repo.update_file(
                    path=path,
                    message=message,
                    content=content,
                    sha=sha,
                    branch=branch
                )
            else:
                # Create new file
                self.repo.create_file(
                    path=path,
                    message=message,
                    content=content,
                    branch=branch
                )
            
            return True
            
        except GithubException as e:
            print(f"❌ Failed to update file: {e}")
            return False
    
    def update_file_with_retry(
        self,
        path: str,
        content: str,
        message: str,
        branch: str,
        base_branch: str = "main",
        max_retries: int = 3
    ) -> bool:
        """
        Update a file with automatic retry and sync if base is ahead.
        
        Args:
            path: File path
            content: New file content
            message: Commit message
            branch: Branch to commit to
            base_branch: Base branch for sync
            max_retries: Maximum retry attempts
            
        Returns:
            True if successful
        """
        for attempt in range(max_retries):
            try:
                return self.update_file(path, content, message, branch)
            except GithubException as e:
                if e.status == 409:  # Conflict - base might be ahead
                    print(f"⚠️  Conflict detected, syncing branch (attempt {attempt + 1}/{max_retries})")
                    
                    if self.sync_branch_with_base(branch, base_branch):
                        continue  # Retry after sync
                    else:
                        print("❌ Could not resolve conflict")
                        return False
                raise
        
        return False
    
    def create_pull_request(
        self,
        title: str,
        body: str,
        head_branch: str,
        base_branch: str = "main",
        labels: Optional[List[str]] = None,
        reviewers: Optional[List[str]] = None,
        sync_before_create: bool = True
    ) -> Optional[str]:
        """
        Create a pull request.
        
        Args:
            title: PR title
            body: PR description
            head_branch: Source branch
            base_branch: Target branch
            labels: Labels to add
            reviewers: Usernames to request review from
            sync_before_create: Sync head branch with base before creating PR
            
        Returns:
            PR URL if successful, None otherwise
        """
        try:
            # Optionally sync branch before creating PR
            if sync_before_create:
                is_behind, _ = self.is_branch_behind(head_branch, base_branch)
                if is_behind:
                    print(f"🔄 Syncing {head_branch} with {base_branch} before PR creation...")
                    if not self.sync_branch_with_base(head_branch, base_branch):
                        print("⚠️  Could not sync branch - PR may have conflicts")
            
            pr = self.repo.create_pull(
                title=title,
                body=body,
                head=head_branch,
                base=base_branch
            )
            
            # Add labels
            if labels:
                try:
                    pr.add_to_labels(*labels)
                except GithubException:
                    # Labels might not exist - create them
                    for label in labels:
                        try:
                            self.repo.create_label(label, "0E8A16")  # Green color
                            pr.add_to_labels(label)
                        except GithubException:
                            pass
            
            # Request reviewers
            if reviewers:
                try:
                    pr.create_review_request(reviewers=reviewers)
                except GithubException:
                    # User might not have access
                    pass
            
            return pr.html_url
            
        except GithubException as e:
            if e.status == 422:
                # PR might already exist or no diff
                print(f"⚠️  Could not create PR: {e.data.get('errors', [{}])[0].get('message', str(e))}")
            else:
                print(f"❌ Failed to create PR: {e}")
            return None
    
    def update_pr_branch(self, pr_number: int) -> bool:
        """
        Update a PR branch with the latest from base.
        
        Args:
            pr_number: PR number to update
            
        Returns:
            True if successful
        """
        try:
            pr = self.repo.get_pull(pr_number)
            
            # GitHub API method to update branch
            pr.update_branch()
            print(f"✅ Updated PR #{pr_number} branch")
            return True
            
        except GithubException as e:
            if e.status == 422:
                # Already up to date or has conflicts
                print(f"⚠️  Could not update PR #{pr_number}: may have conflicts")
            else:
                print(f"❌ Failed to update PR #{pr_number}: {e}")
            return False
    
    def get_open_auto_prs(self) -> List[PullRequest]:
        """Get all open PRs created by this system."""
        prs = self.repo.get_pulls(state='open')
        
        auto_prs = []
        for pr in prs:
            # Check if it's an automated PR (by label or title)
            labels = [l.name for l in pr.labels]
            if 'automated-fix' in labels or pr.title.startswith('🤖'):
                auto_prs.append(pr)
        
        return auto_prs
    
    def close_stale_prs(self, max_age_days: int = 7) -> List[str]:
        """
        Close PRs older than max_age_days.
        
        Args:
            max_age_days: Maximum PR age in days
            
        Returns:
            List of closed PR URLs
        """
        closed = []
        cutoff = datetime.now() - timedelta(days=max_age_days)
        
        for pr in self.get_open_auto_prs():
            # Check if PR is older than cutoff
            if pr.created_at.replace(tzinfo=None) < cutoff:
                # Add comment explaining closure
                pr.create_issue_comment(
                    f"🤖 **Auto-closing**: This PR has been open for {max_age_days} days "
                    f"without being merged.\n\n"
                    f"The issue may have been resolved by other means, or the fix "
                    f"needs manual attention.\n\n"
                    f"Feel free to reopen if the fix is still needed."
                )
                
                # Close the PR
                pr.edit(state='closed')
                closed.append(pr.html_url)
                print(f"🔒 Closed stale PR: {pr.title}")
        
        return closed
    
    def auto_merge_approved_prs(self) -> List[str]:
        """
        Merge PRs that have been approved.
        Updates branch with base before merging if needed.
        
        Returns:
            List of merged PR URLs
        """
        merged = []
        
        for pr in self.get_open_auto_prs():
            # Check reviews
            reviews = pr.get_reviews()
            approved = any(r.state == 'APPROVED' for r in reviews)
            
            if approved:
                # Check if branch needs update
                if not pr.mergeable:
                    print(f"🔄 PR #{pr.number} needs branch update...")
                    if not self.update_pr_branch(pr.number):
                        print(f"⚠️  Skipping PR #{pr.number} due to conflicts")
                        continue
                    
                    # Refresh PR data
                    pr = self.repo.get_pull(pr.number)
                
                if pr.mergeable:
                    try:
                        pr.merge(
                            merge_method='squash',
                            commit_message=f"🤖 Auto-merged: {pr.title}"
                        )
                        merged.append(pr.html_url)
                        print(f"✅ Auto-merged PR: {pr.title}")
                    except GithubException as e:
                        print(f"⚠️  Could not merge PR {pr.number}: {e}")
        
        return merged
    
    def manage_pr_lifecycle(self, max_age_days: int = 7) -> Dict[str, List[str]]:
        """
        Manage PR lifecycle: sync branches, close stale PRs, merge approved ones.
        
        Args:
            max_age_days: Maximum PR age before auto-close
            
        Returns:
            Dict with 'closed', 'merged', and 'updated' PR info
        """
        result = {
            'closed': [],
            'merged': [],
            'updated': []
        }
        
        # First, try to update all PR branches that are behind
        for pr in self.get_open_auto_prs():
            is_behind, _ = self.is_branch_behind(pr.head.ref, pr.base.ref)
            if is_behind:
                if self.update_pr_branch(pr.number):
                    result['updated'].append(pr.html_url)
        
        # Close stale PRs
        result['closed'] = self.close_stale_prs(max_age_days)
        
        # Merge approved PRs
        result['merged'] = self.auto_merge_approved_prs()
        
        return result
    
    def is_connected(self) -> bool:
        """Check if we can connect to GitHub and access the repo."""
        try:
            _ = self.repo.name
            return True
        except Exception:
            return False
    
    def search_code_in_repo(self, query: str) -> List[Dict[str, Any]]:
        """
        Search for code in the repository.
        
        Args:
            query: Search query (e.g., error type, function name, pattern)
            
        Returns:
            List of matching files with paths
        """
        try:
            # Use GitHub code search API
            search_query = f"{query} repo:{self.owner}/{self.repo_name}"
            results = self.github.search_code(search_query)
            
            matches = []
            for item in results[:10]:  # Limit to 10 results
                matches.append({
                    "path": item.path,
                    "name": item.name,
                    "url": item.html_url
                })
            
            return matches
        except GithubException as e:
            print(f"⚠️  Code search failed: {e}")
            return []
    
    def get_all_files(self, path: str = "", ref: str = "main") -> List[str]:
        """
        Get all file paths in the repository recursively.
        
        Args:
            path: Starting path (empty for root)
            ref: Branch or commit reference
            
        Returns:
            List of file paths
        """
        files = []
        try:
            contents = self.repo.get_contents(path, ref=ref)
            
            while contents:
                file_content = contents.pop(0)
                if file_content.type == "dir":
                    # Recursively get directory contents
                    contents.extend(self.repo.get_contents(file_content.path, ref=ref))
                else:
                    files.append(file_content.path)
            
            return files
        except GithubException as e:
            print(f"⚠️  Failed to list files: {e}")
            return []
    
    def find_file_containing_pattern(self, patterns: List[str], file_extensions: List[str] = None) -> Optional[str]:
        """
        Find a file containing any of the specified patterns.
        
        Args:
            patterns: List of code patterns to search for
            file_extensions: Optional list of extensions to filter (e.g., ['.py'])
            
        Returns:
            File path if found, None otherwise
        """
        file_extensions = file_extensions or ['.py', '.js', '.ts', '.java']
        
        # Get all files
        all_files = self.get_all_files()
        
        # Filter by extension
        candidate_files = [
            f for f in all_files 
            if any(f.endswith(ext) for ext in file_extensions)
        ]
        
        # Search each file for the patterns
        for file_path in candidate_files:
            try:
                content = self.get_file_content(file_path)
                if content:
                    for pattern in patterns:
                        if pattern.lower() in content.lower():
                            return file_path
            except Exception:
                continue
        
        return None


# Quick test
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    
    try:
        client = GitHubClient()
        
        if client.is_connected():
            print(f"✅ Connected to: {client.owner}/{client.repo_name}")
            
            # List open auto PRs
            prs = client.get_open_auto_prs()
            print(f"📋 Open automated PRs: {len(prs)}")
            for pr in prs:
                is_behind, behind_by = client.is_branch_behind(pr.head.ref, pr.base.ref)
                status = f"({behind_by} commits behind)" if is_behind else "(up to date)"
                print(f"   - {pr.title} {status}")
        else:
            print("❌ Could not connect to GitHub")
            
    except ValueError as e:
        print(f"❌ Configuration error: {e}")
