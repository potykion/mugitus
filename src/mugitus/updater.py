"""Application auto-updater for Mugitus."""

from __future__ import annotations

import contextlib
import json
import os
import ssl
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any, NoReturn
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import certifi

from mugitus._version import __version__
from mugitus.autostart import is_frozen

REPO_OWNER = "potykion"
REPO_NAME = "mugitus"
RELEASE_API_URL = f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/releases/latest"
RELEASE_DOWNLOAD_URL = (
    f"https://github.com/{REPO_OWNER}/{REPO_NAME}/releases/latest/download/mugitus.exe"
)
ASSET_NAME = "mugitus.exe"
UPDATE_SCRIPT_NAME = "mugitus_update.bat"
UPDATE_LOG_NAME = "mugitus_update.log"
UPDATE_SRC_ENV = "MUGITUS_UPDATE_SRC"
UPDATE_DST_ENV = "MUGITUS_UPDATE_DST"
UPDATE_LOG_ENV = "MUGITUS_UPDATE_LOG"
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _ssl_context() -> ssl.SSLContext:
    """SSL context backed by certifi's CA bundle so HTTPS verification works
    even when the system certificate store is incomplete (common on Windows)."""
    ctx = ssl.create_default_context(cafile=certifi.where())
    return ctx


def _token_from_gh_cli() -> str | None:
    """Read a GitHub token from an authenticated `gh` CLI, if installed."""
    try:
        result = subprocess.run(
            ["gh", "auth", "token"],
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    token = result.stdout.strip()
    return token if result.returncode == 0 and token else None


def _token_from_git_credential() -> str | None:
    """Read a GitHub token stored in the system git credential helper."""
    try:
        result = subprocess.run(
            ["git", "credential", "fill"],
            input="protocol=https\nhost=github.com\n\n",
            capture_output=True,
            text=True,
            timeout=5,
            creationflags=_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if result.returncode != 0:
        return None
    for line in result.stdout.splitlines():
        if line.startswith("password="):
            token = line.split("=", 1)[1].strip()
            return token or None
    return None


def _github_token() -> str | None:
    """Resolve a GitHub token so private-repository releases can be accessed."""
    for env_var in ("GITHUB_TOKEN", "GH_TOKEN"):
        token = os.environ.get(env_var, "").strip()
        if token:
            return token
    return _token_from_gh_cli() or _token_from_git_credential()


def _auth_headers(token: str | None) -> dict[str, str]:
    headers = {"User-Agent": "Mugitus-Updater"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _raise_http_error(exc: HTTPError, token: str | None) -> NoReturn:
    if exc.code == 404 and token is None:
        raise UpdateError(
            "Release not found (HTTP 404). The repository may be private; "
            "set GITHUB_TOKEN/GH_TOKEN or sign in with `gh auth login`."
        ) from exc
    raise UpdateError(f"Network error: {exc}") from exc


def _fetch_latest_release(token: str | None) -> dict[str, Any]:
    headers = _auth_headers(token)
    headers["Accept"] = "application/vnd.github.v3+json"
    req = Request(RELEASE_API_URL, headers=headers)
    ctx = _ssl_context()
    with urlopen(req, timeout=10, context=ctx) as response:
        data: dict[str, Any] = json.load(response)
        return data


def _release_asset_url(token: str) -> str:
    data = _fetch_latest_release(token)
    assets: list[dict[str, Any]] = data.get("assets") or []
    if not assets:
        raise UpdateError("Latest release has no downloadable assets")
    asset = next((a for a in assets if a.get("name") == ASSET_NAME), assets[0])
    url = asset.get("url")
    if not isinstance(url, str) or not url:
        raise UpdateError("Latest release asset has no API URL")
    return url


class UpdateError(Exception):
    pass


def parse_version(version: str) -> tuple[int, ...]:
    """Parse version string into tuple of ints for comparison."""
    return tuple(map(int, version.lstrip("v").split(".")))


def is_newer_version(latest: str, current: str) -> bool:
    """Check if latest version is newer than current."""
    return parse_version(latest) > parse_version(current)


def check_for_update() -> tuple[bool, str]:
    """Check GitHub for a newer release.
    Returns (update_available, latest_version)."""
    token = _github_token()
    try:
        data = _fetch_latest_release(token)
        latest_version = str(data.get("tag_name", "")).lstrip("v")
        if not latest_version:
            raise UpdateError("No version found in release data")
        try:
            newer = is_newer_version(latest_version, __version__)
        except ValueError as exc:
            raise UpdateError(f"Unrecognized release version: {latest_version!r}") from exc
        return newer, latest_version
    except HTTPError as exc:
        _raise_http_error(exc, token)
    except URLError as exc:
        if isinstance(exc.reason, ssl.SSLCertVerificationError):
            raise UpdateError(
                f"SSL certificate verification failed: {exc.reason}\n"
                "Install system CA certificates or set the SSL_CERT_FILE environment variable."
            ) from exc
        raise UpdateError(f"Network error: {exc}") from exc
    except (json.JSONDecodeError, KeyError) as exc:
        raise UpdateError(f"Invalid response from GitHub: {exc}") from exc


def download_latest_release(
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> Path:
    """Download the latest release EXE to a temporary file.
    Returns path to downloaded file."""
    temp_dir = Path(tempfile.gettempdir())
    dest = temp_dir / "mugitus_update.exe"
    token = _github_token()

    try:
        if token:
            # Private repositories only serve release assets through the API.
            url = _release_asset_url(token)
            headers = _auth_headers(token)
            headers["Accept"] = "application/octet-stream"
        else:
            url = RELEASE_DOWNLOAD_URL
            headers = _auth_headers(None)
        req = Request(url, headers=headers)
        ctx = _ssl_context()
        with urlopen(req, timeout=60, context=ctx) as response:
            total_size = response.headers.get("Content-Length")
            total_size = int(total_size) if total_size else 0
            downloaded = 0
            chunk_size = 8192

            with open(dest, "wb") as f:
                while True:
                    chunk = response.read(chunk_size)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    if progress_callback and total_size:
                        progress_callback(
                            downloaded,
                            total_size,
                            f"Downloading... ({downloaded}/{total_size} bytes)",
                        )

        if dest.stat().st_size == 0:
            dest.unlink(missing_ok=True)
            raise UpdateError("Downloaded file is empty")
        with open(dest, "rb") as f:
            magic = f.read(2)
        if magic != b"MZ":
            dest.unlink(missing_ok=True)
            raise UpdateError(
                "Downloaded file is not a Windows executable (the release asset looks corrupted)"
            )
        return dest
    except HTTPError as exc:
        if dest.exists():
            dest.unlink(missing_ok=True)
        _raise_http_error(exc, token)
    except URLError as exc:
        if dest.exists():
            dest.unlink(missing_ok=True)
        if isinstance(exc.reason, ssl.SSLCertVerificationError):
            raise UpdateError(
                f"SSL certificate verification failed: {exc.reason}\n"
                "Install system CA certificates or set the SSL_CERT_FILE environment variable."
            ) from exc
        raise UpdateError(f"Download failed: {exc}") from exc
    except json.JSONDecodeError as exc:
        if dest.exists():
            dest.unlink(missing_ok=True)
        raise UpdateError(f"Invalid response from GitHub: {exc}") from exc


def _launch_env() -> dict[str, str]:
    """Environment for the detached updater script.

    The PyInstaller onefile bootloader exports variables such as
    ``_PYI_ARCHIVE_FILE`` / ``_MEIPASS`` so that child processes spawned by
    the frozen app reuse the parent's ``_MEIxxxxxx`` extraction directory.
    The relaunched executable must not inherit them: the parent's temp dir
    is removed when the old process exits, and the new process would fail
    with "Failed to load Python DLL ... python311.dll".
    """
    env = os.environ.copy()
    for key in list(env):
        upper = key.upper()
        if upper.startswith(("_PYI_", "_MEI")):
            env.pop(key)
    return env


def _update_log_path() -> Path:
    return Path(tempfile.gettempdir()) / UPDATE_LOG_NAME


def consume_update_failure() -> str | None:
    """Return the failure note left by the update script, if any, and delete it."""
    path = _update_log_path()
    try:
        note = path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None
    with contextlib.suppress(OSError):
        path.unlink()
    return note or None


# The script is pure ASCII and never contains a path: cmd.exe reads a .bat file
# in the console code page, so a non-ASCII install path baked into it as UTF-8
# (e.g. a Cyrillic Desktop folder like "Рабочий стол") becomes mojibake and the
# move fails silently. Paths are passed via the environment instead - cmd
# expands environment variables as Unicode, so any path survives.
_UPDATE_SCRIPT = f"""@echo off
setlocal
del "%{UPDATE_LOG_ENV}%" >nul 2>&1
cd /d "%~dp0"
set tries=0
:wait
move /y "%{UPDATE_SRC_ENV}%" "%{UPDATE_DST_ENV}%" >nul 2>&1
if not errorlevel 1 goto installed
set /a tries+=1
if %tries% GEQ 60 goto failed
ping -n 2 127.0.0.1 >nul
goto wait
:installed
start "" "%{UPDATE_DST_ENV}%"
goto done
:failed
> "%{UPDATE_LOG_ENV}%" echo Could not replace "%{UPDATE_DST_ENV}%"
>> "%{UPDATE_LOG_ENV}%" echo The file stayed locked for a minute, so the update was not installed.
>> "%{UPDATE_LOG_ENV}%" echo Download the new version manually: https://github.com/{REPO_OWNER}/{REPO_NAME}/releases/latest
start "" "%{UPDATE_DST_ENV}%"
:done
del "%~f0"
"""


def install_update(downloaded_exe: Path) -> None:
    """Replace the current executable with the downloaded one."""
    if not is_frozen():
        raise UpdateError("Cannot update when running from source")

    target = Path(sys.executable).resolve()

    # On Windows, we can't replace a running executable directly.
    # Use a batch script to replace after exit.
    if sys.platform == "win32":
        batch_script = Path(tempfile.gettempdir()) / UPDATE_SCRIPT_NAME
        # Retry the move (instead of deleting the old exe first) so a failed
        # swap never leaves the installation without an executable. "ping" is
        # used for the delay because "timeout" fails without console input.
        batch_script.write_text(_UPDATE_SCRIPT, encoding="ascii")
        env = _launch_env()
        env[UPDATE_SRC_ENV] = str(downloaded_exe)
        env[UPDATE_DST_ENV] = str(target)
        env[UPDATE_LOG_ENV] = str(_update_log_path())
        subprocess.Popen(
            ["cmd", "/c", str(batch_script)],
            env=env,
            creationflags=_NO_WINDOW,
        )
    else:
        # For non-Windows (not our target but kept for completeness)
        downloaded_exe.replace(target)


def run_update_check_and_install(
    progress_callback: Callable[[int, int, str], None] | None = None,
) -> tuple[bool, str]:
    """Run complete update check and install if available.
    Returns (updated, message)."""
    try:
        available, latest_version = check_for_update()
        if not available:
            return False, f"Already on latest version ({__version__})"

        if progress_callback:
            progress_callback(0, 100, f"Downloading version {latest_version}...")

        downloaded = download_latest_release(progress_callback)

        if progress_callback:
            progress_callback(100, 100, "Installing...")

        install_update(downloaded)
        return True, f"Updated to version {latest_version}"
    except UpdateError as exc:
        return False, str(exc)
