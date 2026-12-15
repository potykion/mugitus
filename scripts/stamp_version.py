"""Stamp the build version into src/mugitus/_version.py.

Build version scheme: MAJOR.MINOR.PATCH, where MAJOR.MINOR comes from
pyproject.toml [project] version and PATCH is the number of commits
reachable from HEAD (`git rev-list --count HEAD`). Every push to main
therefore gets a unique, monotonically increasing version that matches
the GitHub release tag vMAJOR.MINOR.PATCH created by CI.

In CI the computed version is also appended to $GITHUB_OUTPUT as
`version=...` so later steps/jobs can use it.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION_FILE = ROOT / "src" / "mugitus" / "_version.py"
SEMVER_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def base_version() -> tuple[int, int]:
    with (ROOT / "pyproject.toml").open("rb") as f:
        project = tomllib.load(f)["project"]
    version = str(project["version"])
    match = SEMVER_RE.match(version)
    if match is None:
        raise SystemExit(f"pyproject.toml version is not MAJOR.MINOR.PATCH: {version!r}")
    return int(match.group(1)), int(match.group(2))


def commit_count() -> int:
    result = subprocess.run(
        ["git", "rev-list", "--count", "HEAD"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(f"git rev-list failed: {result.stderr.strip()}")
    return int(result.stdout.strip())


def compute_version() -> str:
    major, minor = base_version()
    return f"{major}.{minor}.{commit_count()}"


def main() -> None:
    dry_run = "--dry-run" in sys.argv[1:]
    version = compute_version()
    if not dry_run:
        VERSION_FILE.write_text(
            f'"""Version information for Mugitus."""\n\n__version__ = "{version}"\n',
            encoding="utf-8",
        )
        github_output = os.environ.get("GITHUB_OUTPUT")
        if github_output:
            with Path(github_output).open("a", encoding="utf-8") as f:
                f.write(f"version={version}\n")
    print(version)


if __name__ == "__main__":
    main()
