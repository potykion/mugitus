"""Git operations."""

from __future__ import annotations

from mugitus.gitops.service import (
    GitError,
    GitResult,
    RepoStatus,
    fetch_status,
    is_git_repo,
    list_changed_files,
    pull,
    push,
)

__all__ = [
    "GitError",
    "GitResult",
    "RepoStatus",
    "fetch_status",
    "is_git_repo",
    "list_changed_files",
    "pull",
    "push",
]
