from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from mugitus.gitops.service import (
    GitError,
    browse_url_for_remote,
    delete_working_path,
    fetch_status,
    is_git_repo,
    list_changed_files,
    pull,
    push,
    remote_host_kind,
    remote_origin_url,
)


def test_is_git_repo_false_for_missing(tmp_path: Path) -> None:
    assert is_git_repo(tmp_path / "missing") is False


def test_is_git_repo_true(tmp_path: Path) -> None:
    completed = MagicMock(returncode=0, stdout="true\n", stderr="")
    with patch("mugitus.gitops.service.subprocess.run", return_value=completed):
        assert is_git_repo(tmp_path) is True


def test_run_hides_console_on_windows(tmp_path: Path) -> None:
    completed = MagicMock(returncode=0, stdout="true\n", stderr="")
    with patch("mugitus.gitops.service.subprocess.run", return_value=completed) as run:
        assert is_git_repo(tmp_path) is True

    expected = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    assert run.call_args.kwargs.get("creationflags") == expected


def test_run_disables_interactive_prompts(tmp_path: Path) -> None:
    completed = MagicMock(returncode=0, stdout="true\n", stderr="")
    with patch("mugitus.gitops.service.subprocess.run", return_value=completed) as run:
        assert is_git_repo(tmp_path) is True

    kwargs = run.call_args.kwargs
    assert kwargs.get("stdin") == subprocess.DEVNULL
    assert kwargs.get("env", {}).get("GIT_TERMINAL_PROMPT") == "0"


def test_fetch_status_counts() -> None:
    responses = {
        ("fetch", "--prune"): MagicMock(returncode=0, stdout="", stderr=""),
        ("rev-parse", "--abbrev-ref", "HEAD"): MagicMock(returncode=0, stdout="main\n", stderr=""),
        ("status", "--porcelain", "-uall"): MagicMock(
            returncode=0,
            stdout=" M tracked.txt\n?? new_file.txt\nA  staged.txt\n",
            stderr="",
        ),
        ("remote", "get-url", "origin"): MagicMock(
            returncode=0, stdout="git@github.com:acme/demo.git\n", stderr=""
        ),
        ("rev-parse", "--abbrev-ref", "@{upstream}"): MagicMock(
            returncode=0, stdout="origin/main\n", stderr=""
        ),
        ("rev-list", "--count", "origin/main..HEAD"): MagicMock(
            returncode=0, stdout="2\n", stderr=""
        ),
        ("rev-list", "--count", "HEAD..origin/main"): MagicMock(
            returncode=0, stdout="5\n", stderr=""
        ),
    }

    def fake_run(cmd: list[str], **_kwargs: object) -> MagicMock:
        key = tuple(cmd[1:])
        return responses[key]

    with patch("mugitus.gitops.service.subprocess.run", side_effect=fake_run):
        status = fetch_status(Path("."), fetch=True)

    assert status.ahead == 2
    assert status.behind == 5
    assert status.changed == 3
    assert status.branch == "main"
    assert status.upstream == "origin/main"
    assert status.origin == "git@github.com:acme/demo.git"
    assert status.error is None


def test_remote_origin_url(tmp_path: Path) -> None:
    completed = MagicMock(returncode=0, stdout="https://github.com/acme/demo.git\n", stderr="")
    with patch("mugitus.gitops.service.subprocess.run", return_value=completed):
        assert remote_origin_url(tmp_path) == "https://github.com/acme/demo.git"


def test_browse_url_for_remote() -> None:
    assert browse_url_for_remote("git@github.com:acme/demo.git") == "https://github.com/acme/demo"
    assert (
        browse_url_for_remote("ssh://git@gitlab.com/acme/demo.git")
        == "https://gitlab.com/acme/demo"
    )
    assert (
        browse_url_for_remote("https://github.com/acme/demo.git") == "https://github.com/acme/demo"
    )
    assert browse_url_for_remote("") is None


def test_remote_host_kind() -> None:
    assert remote_host_kind("git@github.com:acme/demo.git") == "github"
    assert remote_host_kind("https://www.github.com/acme/demo") == "github"
    assert remote_host_kind("git@bitbucket.org:acme/demo.git") == "bitbucket"
    assert remote_host_kind("ssh://git@bitbucket.org/acme/demo.git") == "bitbucket"
    assert remote_host_kind("https://gitlab.com/acme/demo.git") == "other"
    assert remote_host_kind("/local/path") is None
    assert remote_host_kind("") is None


def test_push_failure_message() -> None:
    failed = MagicMock(returncode=1, stdout="", stderr="rejected\n")
    with patch("mugitus.gitops.service.subprocess.run", return_value=failed):
        result = push(Path("."))
    assert result.ok is False
    assert "rejected" in result.message


_BITBUCKET_WAF_HTML = """\
fatal: Unknown OAuth error: <!DOCTYPE html>
<html lang="en">
<head>
    <title>Human Verification</title>
    <script type="text/javascript">
    window.awsWafCookieDomainList = ['bitbucket.org'];
    </script>
</head>
</html>
   в Atlassian.Bitbucket.BitbucketHostProvider.<GetRefreshedCredentials>d__15.MoveNext()
"""


def test_bitbucket_waf_html_error_is_summarized() -> None:
    failed = MagicMock(returncode=128, stdout="", stderr=_BITBUCKET_WAF_HTML)
    with patch("mugitus.gitops.service.subprocess.run", return_value=failed):
        status = fetch_status(Path("."), fetch=True)

    assert status.error is not None
    assert "Bitbucket blocked Git login" in status.error
    assert "<html" not in status.error.casefold()
    assert "Human Verification" not in status.error
    assert "awsWafCookieDomainList" not in status.error


def test_generic_html_error_is_summarized() -> None:
    failed = MagicMock(
        returncode=128,
        stdout="",
        stderr="fatal: unable to access remote: <!DOCTYPE html><html><body>blocked</body></html>\n",
    )
    with patch("mugitus.gitops.service.subprocess.run", return_value=failed):
        result = push(Path("."))

    assert result.ok is False
    assert result.message == "The remote server returned a web page instead of a Git response."


def test_long_git_error_is_truncated() -> None:
    failed = MagicMock(returncode=1, stdout="", stderr=("fatal: " + ("x" * 400) + "\n"))
    with patch("mugitus.gitops.service.subprocess.run", return_value=failed):
        result = push(Path("."))

    assert result.ok is False
    assert result.message.endswith("...")
    assert len(result.message) == 240


def test_pull_success() -> None:
    def fake_run(cmd: list[str], **_kwargs: object) -> MagicMock:
        args = tuple(cmd[1:])
        if args == ("pull", "--ff-only"):
            return MagicMock(returncode=0, stdout="Already up to date.\n", stderr="")
        if args == ("rev-parse", "--abbrev-ref", "HEAD"):
            return MagicMock(returncode=0, stdout="main\n", stderr="")
        if args == ("status", "--porcelain", "-uall"):
            return MagicMock(returncode=0, stdout="", stderr="")
        if args == ("remote", "get-url", "origin"):
            return MagicMock(returncode=0, stdout="https://github.com/acme/demo.git\n", stderr="")
        if args == ("rev-parse", "--abbrev-ref", "@{upstream}"):
            return MagicMock(returncode=0, stdout="origin/main\n", stderr="")
        if args[0] == "rev-list":
            return MagicMock(returncode=0, stdout="0\n", stderr="")
        raise AssertionError(args)

    with patch("mugitus.gitops.service.subprocess.run", side_effect=fake_run):
        result = pull(Path("."))
    assert result.ok is True
    assert result.status is not None
    assert result.status.ahead == 0
    assert result.status.changed == 0


def test_pull_message_summarizes_diffstat() -> None:
    diffstat = "\n".join(f" file{i}.py | {i} +{'+-' * (i % 5)}" for i in range(40))

    def fake_run(cmd: list[str], **_kwargs: object) -> MagicMock:
        args = tuple(cmd[1:])
        if args == ("pull", "--ff-only"):
            stdout = f"Updating 1111111..2222222\nFast-forward\n{diffstat}\n"
            return MagicMock(returncode=0, stdout=stdout, stderr="")
        if args == ("rev-parse", "--abbrev-ref", "HEAD"):
            return MagicMock(returncode=0, stdout="main\n", stderr="")
        if args == ("status", "--porcelain", "-uall"):
            return MagicMock(returncode=0, stdout="", stderr="")
        if args == ("remote", "get-url", "origin"):
            return MagicMock(returncode=0, stdout="", stderr="")
        if args == ("rev-parse", "--abbrev-ref", "@{upstream}"):
            return MagicMock(returncode=0, stdout="origin/main\n", stderr="")
        if args[0] == "rev-list":
            return MagicMock(returncode=0, stdout="0\n", stderr="")
        raise AssertionError(args)

    with patch("mugitus.gitops.service.subprocess.run", side_effect=fake_run):
        result = pull(Path("."))
    assert result.ok is True
    assert result.message == "Updating 1111111..2222222 (fast-forward)"
    assert "\n" not in result.message


def test_git_missing_executable(tmp_path: Path) -> None:
    with patch(
        "mugitus.gitops.service.subprocess.run",
        side_effect=FileNotFoundError("git"),
    ):
        status = fetch_status(tmp_path, fetch=False)
    assert status.error is not None
    assert "not found" in status.error


def test_list_changed_files_parses_porcelain() -> None:
    completed = MagicMock(
        returncode=0,
        stdout=(
            " M tracked.txt\n"
            "?? new_file.txt\n"
            "R  old.txt -> renamed.txt\n"
            'A  "path with spaces.txt"\n'
        ),
        stderr="",
    )
    with patch("mugitus.gitops.service.subprocess.run", return_value=completed):
        files = list_changed_files(Path("."))

    assert files == [
        "tracked.txt",
        "new_file.txt",
        "renamed.txt",
        "path with spaces.txt",
    ]


def test_delete_working_path_removes_file_and_directory(tmp_path: Path) -> None:
    target = tmp_path / "sub dir" / "tmp_logs.json"
    target.parent.mkdir()
    target.write_text("{}", encoding="utf-8")
    delete_working_path(tmp_path, "sub dir/tmp_logs.json")
    assert not target.exists()

    extra = tmp_path / "nested"
    extra.mkdir()
    (extra / "file.txt").write_text("x", encoding="utf-8")
    delete_working_path(tmp_path, "nested")
    assert not extra.exists()


def test_delete_working_path_rejects_outside_and_missing(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("keep", encoding="utf-8")

    for relative in ("../outside.txt", ".", ".git/config", "missing.txt"):
        with pytest.raises(GitError):
            delete_working_path(repo, relative)
    assert outside.exists()
