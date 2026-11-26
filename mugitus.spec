# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for mugitus one-file Windows build."""

from PyInstaller.utils.hooks import collect_all

alembic_datas, alembic_binaries, alembic_hiddenimports = collect_all("alembic")

a = Analysis(
    ["src/mugitus/__main__.py"],
    pathex=["src"],
    binaries=alembic_binaries,
    datas=alembic_datas
    + [
        ("src/mugitus/alembic", "mugitus/alembic"),
    ],
    hiddenimports=alembic_hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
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
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
