"""Tests for the bundled SVG icon renderer."""

from __future__ import annotations

import pytest
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from mugitus.icons import IconError, svg_icon


@pytest.fixture
def qt_app(qapp: QApplication) -> QApplication:
    """Make the QApplication dependency explicit for mypy."""
    return qapp


@pytest.mark.parametrize("name", ["github", "bitbucket", "folder", "terminal", "external-link"])
def test_svg_icon_renders(qt_app: QApplication, name: str) -> None:
    icon = svg_icon(name, "#475569")
    assert isinstance(icon, QIcon)
    assert not icon.isNull()
    assert not icon.pixmap(16, 16).isNull()


def test_svg_icon_is_cached(qt_app: QApplication) -> None:
    assert svg_icon("github", "#475569") is svg_icon("github", "#475569")
    assert svg_icon("github", "#475569", 20) is not svg_icon("github", "#475569")


def test_svg_icon_missing_asset(qt_app: QApplication) -> None:
    with pytest.raises(IconError):
        svg_icon("does-not-exist", "#475569")
