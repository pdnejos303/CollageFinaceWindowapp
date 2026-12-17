# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec (onedir). Single source of truth for the build: installer/.
# Output: dist/SPVC_Smart_Receipt/SPVC_Smart_Receipt.exe
# Version comes from installer/build.ps1 (-Version) via env SPVC_VERSION (default below).
import os
import re

APP_NAME = 'SPVC_Smart_Receipt'
DEFAULT_VERSION = '2.0.0'

# SPECPATH is the directory containing this spec (installer/); work with absolute paths
# so the build does not depend on the current working directory.
PROJECT_ROOT = os.path.abspath(os.path.join(SPECPATH, '..'))


def _p(*parts):
    return os.path.join(PROJECT_ROOT, *parts)


def _render_version_file():
    version = os.environ.get('SPVC_VERSION', DEFAULT_VERSION).strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+', version):
        raise SystemExit("SPVC_VERSION must look like 2.0.0 (got %r)" % version)
    tuple_str = ', '.join(version.split('.') + ['0'])
    with open(os.path.join(SPECPATH, 'version_info.txt'), 'r', encoding='utf-8') as fh:
        text = fh.read()
    text = text.replace('@VERSION_TUPLE@', tuple_str).replace('@VERSION@', version)
    out_dir = os.path.join(PROJECT_ROOT, 'build')
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, 'version_info_rendered.txt')
    with open(out_path, 'w', encoding='utf-8') as fh:
        fh.write(text)
    return out_path


block_cipher = None

a = Analysis(
    [_p('main.py')],
    pathex=[PROJECT_ROOT],
    binaries=[],
    datas=[
        (_p('ui', 'assets'), 'ui/assets'),
        (_p('data', 'fonts'), 'data/fonts'),
        (_p('data', 'garuda_emblem.png'), 'data'),
    ],
    hiddenimports=[
        'openpyxl',
        'docx',
        'fpdf',
        'customtkinter',
        'PIL',
        'PIL._tkinter_finder',
        'sqlite3',
        'psycopg2',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    icon=_p('ui', 'assets', 'app_icon.ico'),
    version=_render_version_file(),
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
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name=APP_NAME,
)
