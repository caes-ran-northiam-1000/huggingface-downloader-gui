# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('helpers.py', '.'),
        ('download_worker.py', '.'),
        ('api_workers.py', '.'),
        ('main_window.py', '.'),
        ('settings_dialog.py', '.'),
        ('search_results_dialog.py', '.'),
    ],
    hiddenimports=[
        'PySide6.QtCore',
        'PySide6.QtGui',
        'PySide6.QtWidgets',
        'huggingface_hub',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'torch',
        'torchvision',
        'pandas',
        'numpy',
        'scipy',
        'matplotlib',
        'plotly',
        'pytest',
        'jupyter',
        'IPython',
        'tensorboard',
        'tensorflow',
        'keras',
        'sklearn',
        'scikit-learn',
    ],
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
    name='RamaHuggingFaceDownloader',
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
    name='RamaHuggingFaceDownloader',
)

app = BUNDLE(
    coll,
    name='Rama Hugging Face Downloader.app',
    icon='assets/AppIcon.icns',
    bundle_identifier='com.ramahfd.rama',
    info_plist={
        'CFBundleName': 'Rama Hugging Face Downloader',
        'CFBundleDisplayName': 'Rama Hugging Face Downloader',
        'CFBundleShortVersionString': '1.0.0',
        'CFBundleVersion': '1',
        'LSMinimumSystemVersion': '10.15',
        'NSHighResolutionCapable': True,
    },
)
