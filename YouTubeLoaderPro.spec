# -*- mode: python ; coding: utf-8 -*-
import os
from PyInstaller.utils.hooks import collect_data_files

extra_binaries = [('ffmpeg.exe', '.'), ('ffprobe.exe', '.')]
if os.path.exists('deno.exe'):
    extra_binaries.append(('deno.exe', '.'))

extra_datas = [
    ('icon.ico', '.'),
    ('ensure_dependencies.py', '.'),
    ('requirements-runtime.txt', '.'),
]
try:
    extra_datas += collect_data_files('yt_dlp_ejs')
except Exception:
    pass


a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=extra_binaries,
    datas=extra_datas,
    hiddenimports=[
        'yt_dlp',
        'yt_dlp_ejs',
        'youtube_transcript_api',
        'pysummarization',
        'ensure_dependencies',
        'updater',
        'version',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'torch',
        'torchaudio',
        'torchvision',
        'whisper',
        'sympy',
        'numba',
        'llvmlite',
        'scipy',
        'matplotlib',
        'pytest',
    ],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='YouTubeLoaderPro',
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
    icon=['icon.ico'],
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    name='YouTubeLoaderPro',
)
