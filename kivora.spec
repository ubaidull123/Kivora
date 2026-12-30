# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller bundle for Kivora.

The bundle contains:
  - the Python API and document engines
  - the built React frontend in web/
  - Alembic migrations in alembic/
  - pywebview's platform backend
"""

from __future__ import annotations

import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all, collect_data_files, collect_submodules

ROOT = Path(SPECPATH)  # noqa: F821
SRC = ROOT / "src"
WEB_DIST = ROOT / "web" / "dist"

datas = []
binaries = []
hiddenimports = []

# Packages with data files or dynamic imports.
for package in (
    "webview",
    "docx",
    "pptx",
    "openpyxl",
    "nbformat",
    "reportlab",
    "keyring",
    # Windows has no system timezone database; zoneinfo reads this package.
    "tzdata",
):
    package_datas, package_binaries, package_hidden = collect_all(package)
    datas += package_datas
    binaries += package_binaries
    hiddenimports += package_hidden

hiddenimports += collect_submodules("langchain_openai")
hiddenimports += collect_submodules("langchain_core")
hiddenimports += collect_submodules("langsmith")
hiddenimports += collect_submodules("tiktoken_ext")
hiddenimports += collect_submodules("uvicorn")
hiddenimports += collect_submodules("alembic")
hiddenimports += collect_submodules("sqlalchemy.dialects.sqlite")
hiddenimports += [
    "multipart",
    "multipart.multipart",
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.loops.asyncio",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.http.h11_impl",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.protocols.websockets.websockets_impl",
    "uvicorn.lifespan.on",
    "uvicorn.lifespan.off",
    "keyring.backends.macOS",
    "keyring.backends.Windows",
    "keyring.backends.SecretService",
]

# The frontend and migrations are runtime data, not Python modules.
if not (WEB_DIST / "index.html").is_file():
    raise RuntimeError("Build the frontend first with pnpm --dir web build")
datas.append((str(WEB_DIST), "web"))
datas.append((str(ROOT / "alembic"), "alembic"))
datas.append((str(ROOT / "alembic.ini"), "."))
datas.append((str(SRC / "kivora" / "assets"), "kivora/assets"))

a = Analysis(  # noqa: F821
    [str(SRC / "kivora" / "__main__.py")],
    pathex=[str(SRC)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter",
        "matplotlib",
        "pandas",
        "numpy",
        "scipy",
        "IPython",
        "jupyter_client",
        "notebook",
        "pytest",
        "playwright",
        "pyright",
        "ruff",
        "PyInstaller",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821

ICON_ICO = SRC / "kivora" / "assets" / "icon.ico"

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Kivora",
    icon=str(ICON_ICO) if ICON_ICO.is_file() else None,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Kivora",
)

if sys.platform == "darwin":
    app = BUNDLE(  # noqa: F821
        coll,
        name="Kivora.app",
        icon=None,
        bundle_identifier="app.kivora.desktop",
    )
