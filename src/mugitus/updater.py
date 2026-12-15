"""Application auto-updater for Mugitus."""

from __future__ import annotations

import json
import ssl
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

import certifi

from mugitus._version import __version__
from mugitus.autostart import installed_exe_path, is_frozen

REPO_OWNER = "potykion"
REPO_NAME = "mugitus"
RELEASE_API_URL = f"https://api.github.com/repos/{REPO_OWNER}/{REPO_NAME}/releases/latest"
RELEASE_DOWNLOAD_URL = (
    f"https://github.com/{REPO_OWNER}/{REPO_NAME}/releases/latest/download/mugitus.exe"
)


def _ssl_context() -> ssl.SSLContext:
    """SSL context backed by certifi's CA bundle so HTTPS verification works
    even when the system certificate store is incomplete (common on Windows)."""
    ctx = ssl.create_default_context(cafile=certifi.where())
    return ctx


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
    try:
        req = Request(RELEASE_API_URL, headers={"Accept": "application/vnd.github.v3+json"})
        ctx = _ssl_context()
        with urlopen(req, timeout=10, context=ctx) as response:
            data = json.load(response)
            latest_version = data.get("tag_name", "").lstrip("v")
            if not latest_version:
                raise UpdateError("No version found in release data")
            try:
                newer = is_newer_version(latest_version, __version__)
            except ValueError as exc:
                raise UpdateError(f"Unrecognized release version: {latest_version!r}") from exc
            return newer, latest_version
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

    try:
        req = Request(RELEASE_DOWNLOAD_URL, headers={"User-Agent": "Mugitus-Updater"})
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
            raise UpdateError("Downloaded file is empty")
        return dest
    except URLError as exc:
        if dest.exists():
            dest.unlink(missing_ok=True)
        if isinstance(exc.reason, ssl.SSLCertVerificationError):
            raise UpdateError(
                f"SSL certificate verification failed: {exc.reason}\n"
                "Install system CA certificates or set the SSL_CERT_FILE environment variable."
            ) from exc
        raise UpdateError(f"Download failed: {exc}") from exc


def install_update(downloaded_exe: Path) -> None:
    """Replace the current executable with the downloaded one."""
    if not is_frozen():
        raise UpdateError("Cannot update when running from source")

    target = installed_exe_path()

    # On Windows, we can't replace a running executable directly.
    # Use a batch script to replace after exit.
    if sys.platform == "win32":
        batch_script = target.with_suffix(".bat")
        batch_content = f"""@echo off
:wait
timeout /t 1 /nobreak >nul
del "{target}" 2>nul
if exist "{target}" goto wait
move /y "{downloaded_exe}" "{target}"
start "" "{target}"
del "%~f0"
"""
        batch_script.write_text(batch_content, encoding="utf-8")
        import subprocess

        subprocess.Popen([str(batch_script)], creationflags=subprocess.CREATE_NO_WINDOW)
        sys.exit(0)
    else:
        # For non-Windows (not our target but kept for completeness)
        downloaded_exe.replace(target)
        sys.exit(0)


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
