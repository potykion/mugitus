from __future__ import annotations

import io
import json
import subprocess
import tempfile
from email.message import Message
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError
from urllib.request import Request

import pytest

from mugitus import updater
from mugitus.updater import UpdateError, check_for_update, is_newer_version, parse_version


def _fake_response(payload: dict[str, Any]) -> io.BytesIO:
    return io.BytesIO(json.dumps(payload).encode("utf-8"))


class _DownloadResponse(io.BytesIO):
    def __init__(self, data: bytes, content_length: int | None = None) -> None:
        super().__init__(data)
        self.headers = Message()
        if content_length is not None:
            self.headers["Content-Length"] = str(content_length)

    def __enter__(self) -> _DownloadResponse:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()


def test_parse_version() -> None:
    assert parse_version("v0.1.43") == (0, 1, 43)
    assert parse_version("0.1.0") == (0, 1, 0)


def test_is_newer_version() -> None:
    assert is_newer_version("0.1.44", "0.1.43") is True
    assert is_newer_version("0.1.43", "0.1.43") is False
    assert is_newer_version("0.1.42", "0.1.43") is False
    assert is_newer_version("v0.2.0", "0.1.999") is True


def test_check_for_update_available() -> None:
    with (
        patch.object(updater, "_github_token", return_value=None),
        patch.object(updater, "urlopen", return_value=_fake_response({"tag_name": "v999.0.0"})),
    ):
        available, latest_version = check_for_update()
    assert available is True
    assert latest_version == "999.0.0"


def test_check_for_update_not_available() -> None:
    with (
        patch.object(updater, "_github_token", return_value=None),
        patch.object(updater, "urlopen", return_value=_fake_response({"tag_name": "v0.0.1"})),
    ):
        available, latest_version = check_for_update()
    assert available is False
    assert latest_version == "0.0.1"


def test_check_for_update_sends_token_for_private_repo() -> None:
    with (
        patch.object(updater, "_github_token", return_value="secret-token"),
        patch.object(
            updater, "urlopen", return_value=_fake_response({"tag_name": "v999.0.0"})
        ) as mock_urlopen,
    ):
        check_for_update()
    request = mock_urlopen.call_args.args[0]
    assert isinstance(request, Request)
    assert request.get_header("Authorization") == "Bearer secret-token"


def test_check_for_update_hints_on_404_without_token() -> None:
    error = HTTPError(updater.RELEASE_API_URL, 404, "Not Found", Message(), None)
    with (
        patch.object(updater, "_github_token", return_value=None),
        patch.object(updater, "urlopen", side_effect=error),
        pytest.raises(UpdateError, match="may be private"),
    ):
        check_for_update()


def test_check_for_update_rejects_non_version_tag() -> None:
    with (
        patch.object(updater, "_github_token", return_value=None),
        patch.object(updater, "urlopen", return_value=_fake_response({"tag_name": "latest"})),
        pytest.raises(UpdateError, match="Unrecognized release version"),
    ):
        check_for_update()


def test_check_for_update_missing_tag() -> None:
    with (
        patch.object(updater, "_github_token", return_value=None),
        patch.object(updater, "urlopen", return_value=_fake_response({})),
        pytest.raises(UpdateError, match="No version found"),
    ):
        check_for_update()


def test_github_token_prefers_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", " env-token ")
    assert updater._github_token() == "env-token"


def test_download_uses_api_asset_when_token_available(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))
    release = {
        "assets": [
            {
                "name": "mugitus.exe",
                "url": "https://api.github.com/repos/potykion/mugitus/releases/assets/1",
            }
        ]
    }
    download = _DownloadResponse(b"exe-bytes", content_length=9)
    with (
        patch.object(updater, "_github_token", return_value="secret-token"),
        patch.object(
            updater,
            "urlopen",
            side_effect=[_fake_response(release), download],
        ) as mock_urlopen,
    ):
        result = updater.download_latest_release()
    assert result == tmp_path / "mugitus_update.exe"
    assert result.read_bytes() == b"exe-bytes"
    asset_request = mock_urlopen.call_args_list[1].args[0]
    assert isinstance(asset_request, Request)
    assert asset_request.full_url.endswith("/releases/assets/1")
    assert asset_request.get_header("Authorization") == "Bearer secret-token"
    assert asset_request.get_header("Accept") == "application/octet-stream"


def test_install_update_targets_running_exe_without_exiting_worker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys

    target = tmp_path / "mugitus.exe"
    downloaded = tmp_path / "mugitus_update.exe"
    downloaded.write_bytes(b"new")
    monkeypatch.setattr(sys, "executable", str(target))
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))
    with (
        patch.object(updater, "is_frozen", return_value=True),
        patch.object(subprocess, "Popen") as popen,
    ):
        updater.install_update(downloaded)

    popen.assert_called_once()
    batch_script = tmp_path / "mugitus_update.bat"
    assert popen.call_args.args[0] == ["cmd", "/c", str(batch_script)]
    content = batch_script.read_text(encoding="utf-8")
    assert str(target) in content
    assert str(downloaded) in content
    assert 'start "" "' in content


def test_install_update_strips_pyinstaller_env_for_relaunch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys

    target = tmp_path / "mugitus.exe"
    downloaded = tmp_path / "mugitus_update.exe"
    downloaded.write_bytes(b"new")
    monkeypatch.setattr(sys, "executable", str(target))
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(tmp_path))
    monkeypatch.setenv("_PYI_ARCHIVE_FILE", str(target))
    monkeypatch.setenv("_PYI_PARENT_PROCESS_LEVEL", "1")
    monkeypatch.setenv("_MEIPASS2", str(tmp_path / "_MEI00026a502"))
    monkeypatch.setenv("_MEIPASS", str(tmp_path / "_MEI00026a502"))
    monkeypatch.setenv("PATH", r"C:\Windows\System32")
    with (
        patch.object(updater, "is_frozen", return_value=True),
        patch.object(subprocess, "Popen") as popen,
    ):
        updater.install_update(downloaded)

    env = popen.call_args.kwargs["env"]
    assert not any(key.upper().startswith(("_PYI_", "_MEI")) for key in env)
    assert env.get("PATH") == r"C:\Windows\System32"


def test_resolve_token_falls_back_to_gh_cli(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    completed = MagicMock(returncode=0, stdout="gh-token\n")
    with (
        patch.object(subprocess, "run", return_value=completed),
        patch.object(updater, "_token_from_git_credential", return_value=None),
    ):
        assert updater._github_token() == "gh-token"
