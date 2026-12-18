# -*- mode: python ; coding: utf-8 -*-
# PyInstaller spec for PSFree Lapse Loader
# Build: py -m PyInstaller psfree_lapse.spec

import sys
from pathlib import Path

ROOT = Path(SPECPATH)

web_assets = [
    (str(ROOT / "index.html"),   "web"),
    (str(ROOT / "cache.html"),   "web"),
    (str(ROOT / "ps4jb.cache"),  "web"),
    (str(ROOT / "bundle.js"),    "web"),
    (str(ROOT / "bg.jpg"),       "web"),
]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=web_assets,
    hiddenimports=[
        "server",
        "server.interfaces",
        "server.providers",
        "server.transports",
        "PySide6.QtCore",
        "PySide6.QtGui",
        "PySide6.QtWidgets",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["_tkinter", "tkinter"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PSFree_Lapse",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,          # no console window on double-click
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="PSFree_Lapse",
)
