# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for mugitus one-file Windows build."""

from PyInstaller.utils.hooks import collect_all

# alembic.testing is only used by Alembic's own test suite; collecting it drags
# pytest into the bundle and slows down the Analysis step.
alembic_datas, alembic_binaries, alembic_hiddenimports = collect_all(
    "alembic",
    filter_submodules=lambda name: not name.startswith("alembic.testing"),
)

# env.py / versions are shipped as datas and loaded at runtime by Alembic,
# so PyInstaller cannot discover their imports — list them explicitly.
extra_hiddenimports = [
    "logging.config",
    "mugitus.db.models",
]

a = Analysis(
    ["src/mugitus/__main__.py"],
    pathex=["src"],
    binaries=alembic_binaries,
    datas=alembic_datas
    + [
        ("src/mugitus/alembic", "mugitus/alembic"),
        ("src/mugitus/resources", "mugitus/resources"),
    ],
    hiddenimports=[*alembic_hiddenimports, *extra_hiddenimports],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["setuptools", "pkg_resources"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="mugitus",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/mugitus.ico",
)
