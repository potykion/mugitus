# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for mugitus one-file Windows build."""

import re
import tempfile
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

_version_match = re.search(
    r'__version__\s*=\s*"([^"]+)"',
    Path("src/mugitus/_version.py").read_text(encoding="utf-8"),
)
if _version_match is None:
    raise RuntimeError("Could not read __version__ from src/mugitus/_version.py")
APP_VERSION = _version_match.group(1)
_version_parts = [int(part) for part in APP_VERSION.split(".")]
_file_version = tuple((_version_parts + [0, 0, 0, 0])[:4])

# Windows VERSIONINFO so the embedded version is visible in Explorer
# file properties and `dir` output, next to the in-app version label.
version_info_path = Path(tempfile.gettempdir()) / "mugitus_version_info.txt"
version_info_path.write_text(
    f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={_file_version!r},
    prodvers={_file_version!r},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
    ),
  kids=[
    StringFileInfo(
      [
      StringTable(
        '040904B0',
        [StringStruct('FileDescription', 'Mugitus'),
        StringStruct('FileVersion', '{".".join(map(str, _file_version))}'),
        StringStruct('InternalName', 'mugitus'),
        StringStruct('OriginalFilename', 'mugitus.exe'),
        StringStruct('ProductName', 'Mugitus'),
        StringStruct('ProductVersion', '{APP_VERSION}')])
      ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
""",
    encoding="utf-8",
)

# alembic.testing is only used by Alembic's own test suite; collecting it drags
# pytest into the bundle and slows down the Analysis step.
alembic_datas, alembic_binaries, alembic_hiddenimports = collect_all(
    "alembic",
    filter_submodules=lambda name: not name.startswith("alembic.testing"),
)

# env.py / versions are shipped as datas and loaded at runtime by Alembic,
# so PyInstaller cannot discover their imports — list them explicitly.
# PySide6.QtNetwork (QLocalServer/QLocalSocket for the single-instance
# guard) is imported in mugitus.single_instance; list it explicitly so
# Qt6Network.dll is always bundled. PySide6.QtSvg renders the repo row icons
# in mugitus.icons, so Qt6Svg.dll must be bundled as well.
extra_hiddenimports = [
    "logging.config",
    "mugitus.db.models",
    "PySide6.QtNetwork",
    "PySide6.QtSvg",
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
    version=str(version_info_path),
)
