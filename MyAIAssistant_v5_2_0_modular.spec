# -*- mode: python ; coding: utf-8 -*-
"""Spec для модульной версии My AI Assistant 5.2.0-alpha1."""

from PyInstaller.utils.hooks import collect_all

datas = [('assets/alex.ico', 'assets')]
binaries = []
hiddenimports = ['myai', 'pypdf', 'docx', 'openpyxl']
for package in ('PySide6', 'shiboken6', 'sounddevice', 'vosk'):
    tmp_ret = collect_all(package)
    datas += tmp_ret[0]
    binaries += tmp_ret[1]
    hiddenimports += tmp_ret[2]

a = Analysis(
    ['my_ai_assistant_v5_2_0_modular.py'],
    pathex=['.'],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='MyAIAssistant',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['assets/alex.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='MyAIAssistant',
)
