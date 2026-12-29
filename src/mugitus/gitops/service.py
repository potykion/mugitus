"""Thin wrapper around system git via subprocess."""

from __future__ import annotations

import codecs
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

# GUI apps on Windows flash a console for every console-subsystem child (git.exe)
# unless CREATE_NO_WINDOW is set. getattr: attribute is Windows-only (mypy on Linux).
_CREATIONFLAGS: int = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


class GitError(Exception):
    def __init__(self, message: str, *, stderr: str = "") -> None:
        super().__init__(message)
        self.stderr = stderr


@dataclass(frozen=True)
class RepoStatus:
    ahead: int
    behind: int
    changed: int
    branch: str | None
    upstream: str | None
    error: str | None = None
    origin: str | None = None


@dataclass(frozen=True)
class GitResult:
    ok: bool
    message: str
    status: RepoStatus | None = None


def is_git_repo(path: Path) -> bool:
    if not path.is_dir():
        return False
    result = _run(["rev-parse", "--is-inside-work-tree"], path, check=False)
    return result.returncode == 0 and result.stdout.strip() == "true"


def remote_origin_url(path: Path) -> str | None:
    """Return the configured `origin` remote URL, if any."""
    result = _run(["remote", "get-url", "origin"], path, check=False)
    if result.returncode != 0:
        return None
    value = result.stdout.strip()
    return value or None


def browse_url_for_remote(url: str) -> str | None:
    """Convert a git remote URL into an https URL suitable for a browser."""
    value = url.strip()
    if not value:
        return None

    if value.startswith("git@") and ":" in value:
        host, repo_path = value.removeprefix("git@").split(":", 1)
        return f"https://{host}/{repo_path.removesuffix('.git')}"

    if value.startswith("ssh://"):
        rest = value.removeprefix("ssh://")
        if "@" in rest:
            rest = rest.split("@", 1)[1]
        return f"https://{rest.removesuffix('.git')}"

    if value.startswith(("http://", "https://")):
        return value.removesuffix(".git")

    return None


RemoteHost = Literal["github", "bitbucket", "other"]

_GITHUB_HOSTS = frozenset({"github.com", "www.github.com"})
_BITBUCKET_HOSTS = frozenset({"bitbucket.org", "www.bitbucket.org"})


def remote_host_kind(url: str) -> RemoteHost | None:
    """Classify the hosting provider of a git remote URL."""
    browse = browse_url_for_remote(url)
    if browse is None:
        return None
    host = (urlsplit(browse).hostname or "").lower()
    if host in _GITHUB_HOSTS:
        return "github"
    if host in _BITBUCKET_HOSTS:
        return "bitbucket"
    return "other"


def fetch_status(path: Path, *, fetch: bool = True) -> RepoStatus:
    """Optionally fetch, then return ahead/behind/changed relative to upstream."""
    try:
        if fetch:
            _run(["fetch", "--prune"], path)
        branch = _run(["rev-parse", "--abbrev-ref", "HEAD"], path).stdout.strip() or None
        changed = _changed_count(path)
        origin = remote_origin_url(path)
        upstream = _upstream(path)
        if upstream is None:
            return RepoStatus(
                ahead=0,
                behind=0,
                changed=changed,
                branch=branch,
                upstream=None,
                error="No upstream branch",
                origin=origin,
            )
        ahead = _count(path, f"{upstream}..HEAD")
        behind = _count(path, f"HEAD..{upstream}")
        return RepoStatus(
            ahead=ahead,
            behind=behind,
            changed=changed,
            branch=branch,
            upstream=upstream,
            origin=origin,
        )
    except GitError as exc:
        return RepoStatus(
            ahead=0,
            behind=0,
            changed=0,
            branch=None,
            upstream=None,
            error=str(exc),
        )


def push(path: Path) -> GitResult:
    try:
        result = _run(["push"], path)
        status = fetch_status(path, fetch=False)
        message = result.stderr.strip() or result.stdout.strip() or "Push completed"
        return GitResult(ok=True, message=message, status=status)
    except GitError as exc:
        return GitResult(ok=False, message=str(exc) or exc.stderr)


def pull(path: Path) -> GitResult:
    try:
        result = _run(["pull", "--ff-only"], path)
        status = fetch_status(path, fetch=False)
        message = _pull_message(result.stdout, result.stderr)
        return GitResult(ok=True, message=message, status=status)
    except GitError as exc:
        return GitResult(ok=False, message=str(exc) or exc.stderr)


def _pull_message(stdout: str, stderr: str) -> str:
    """Summarize pull output without the multi-line diffstat."""
    text = stdout.strip() or stderr.strip()
    if not text:
        return "Pull completed"
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if any("Already up to date" in line for line in lines[:3]):
        return "Already up to date"
    if any(line == "Fast-forward" for line in lines[:3]):
        updating = next((line for line in lines[:3] if line.startswith("Updating ")), "")
        if updating:
            return f"{updating} (fast-forward)"
        return "Fast-forward"
    return lines[0]


def _upstream(path: Path) -> str | None:
    result = _run(["rev-parse", "--abbrev-ref", "@{upstream}"], path, check=False)
    if result.returncode != 0:
        return None
    value = result.stdout.strip()
    return value or None


def _count(path: Path, revision_range: str) -> int:
    output = _run(["rev-list", "--count", revision_range], path).stdout.strip()
    return int(output or "0")


def list_changed_files(path: Path) -> list[str]:
    """Return uncommitted paths, including untracked files."""
    output = _run(["status", "--porcelain", "-uall"], path).stdout
    return [_porcelain_path(line) for line in output.splitlines() if line.strip()]


def delete_working_path(path: Path, relative: str) -> Path:
    """Remove a changed file or directory from the repository work tree."""
    root = path.resolve()
    target = (root / relative).resolve()
    if target == root:
        raise GitError("Refusing to delete the repository root")
    try:
        resolved_relative = target.relative_to(root)
    except ValueError as exc:
        raise GitError(f"Path is outside the repository: {relative}") from exc
    if resolved_relative.parts and resolved_relative.parts[0].lower() == ".git":
        raise GitError("Refusing to delete git metadata")
    if target.is_dir() and not target.is_symlink():
        shutil.rmtree(target)
    elif target.exists() or target.is_symlink():
        target.unlink()
    else:
        raise GitError(f"Path not found: {relative}")
    return target


def _changed_count(path: Path) -> int:
    """Count uncommitted paths, including untracked files."""
    return len(list_changed_files(path))


def _porcelain_path(line: str) -> str:
    """Extract the path from a `git status --porcelain` line."""
    entry = line[3:] if len(line) >= 3 else line.strip()
    if " -> " in entry:
        entry = entry.rsplit(" -> ", 1)[-1]
    if len(entry) >= 2 and entry[0] == '"' and entry[-1] == '"':
        unescaped = codecs.decode(entry[1:-1], "unicode_escape")
        return unescaped.encode("latin-1").decode("utf-8")
    return entry


def _run(
    args: list[str],
    cwd: Path,
    *,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    # A GUI app has no terminal to answer git's fallback credential prompts:
    # fail instead of hanging on stdin when the credential helper fails.
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    try:
        completed = subprocess.run(
            ["git", *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
            stdin=subprocess.DEVNULL,
            env=env,
            creationflags=_CREATIONFLAGS,
        )
    except FileNotFoundError as exc:
        raise GitError("git executable not found on PATH") from exc

    if check and completed.returncode != 0:
        raw = (completed.stderr or completed.stdout or "git command failed").strip()
        raise GitError(_summarize_git_error(raw), stderr=completed.stderr.strip())
    return completed


_MAX_ERROR_LEN = 240
_HTML_MARKERS = (
    "<!doctype html",
    "<html",
    "human verification",
    "awswafcookiedomainlist",
)


def _summarize_git_error(detail: str) -> str:
    """Turn noisy git/helper stderr into a short message safe for the UI."""
    text = detail.strip() or "git command failed"
    lowered = text.casefold()
    if _looks_like_html(lowered):
        if "oauth" in lowered or "bitbucket" in lowered or "human verification" in lowered:
            return (
                "Bitbucket blocked Git login with a browser verification page. "
                "Retry later, or authenticate with a Bitbucket API token or SSH."
            )
        return "The remote server returned a web page instead of a Git response."

    useful = [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not _is_stack_trace_line(line.strip())
    ]
    summary = useful[0] if useful else text.splitlines()[0].strip()
    if len(summary) > _MAX_ERROR_LEN:
        return summary[: _MAX_ERROR_LEN - 3] + "..."
    return summary


def _looks_like_html(lowered: str) -> bool:
    return any(marker in lowered for marker in _HTML_MARKERS)


def _is_stack_trace_line(line: str) -> bool:
    return line.startswith(("at ", "в ", "---", "System.")) or "MoveNext()" in line
