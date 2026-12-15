from __future__ import annotations

import io
import json
from unittest.mock import patch

import pytest

from mugitus import updater
from mugitus.updater import UpdateError, check_for_update, is_newer_version, parse_version


def _fake_response(payload: dict[str, str]) -> io.BytesIO:
    return io.BytesIO(json.dumps(payload).encode("utf-8"))


def test_parse_version() -> None:
    assert parse_version("v0.1.43") == (0, 1, 43)
    assert parse_version("0.1.0") == (0, 1, 0)


def test_is_newer_version() -> None:
    assert is_newer_version("0.1.44", "0.1.43") is True
    assert is_newer_version("0.1.43", "0.1.43") is False
    assert is_newer_version("0.1.42", "0.1.43") is False
    assert is_newer_version("v0.2.0", "0.1.999") is True


def test_check_for_update_available() -> None:
    with patch.object(updater, "urlopen", return_value=_fake_response({"tag_name": "v999.0.0"})):
        available, latest_version = check_for_update()
    assert available is True
    assert latest_version == "999.0.0"


def test_check_for_update_not_available() -> None:
    with patch.object(updater, "urlopen", return_value=_fake_response({"tag_name": "v0.0.1"})):
        available, latest_version = check_for_update()
    assert available is False
    assert latest_version == "0.0.1"


def test_check_for_update_rejects_non_version_tag() -> None:
    with (
        patch.object(updater, "urlopen", return_value=_fake_response({"tag_name": "latest"})),
        pytest.raises(UpdateError, match="Unrecognized release version"),
    ):
        check_for_update()


def test_check_for_update_missing_tag() -> None:
    with (
        patch.object(updater, "urlopen", return_value=_fake_response({})),
        pytest.raises(UpdateError, match="No version found"),
    ):
        check_for_update()
