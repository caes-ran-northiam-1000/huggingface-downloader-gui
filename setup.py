"""
Setup script for building standalone macOS app using PyInstaller.
"""

APP = ['main.py']
DATA_FILES = [
    'helpers.py',
    'download_worker.py',
    'api_workers.py',
    'main_window.py',
    'settings_dialog.py',
    'search_results_dialog.py',
]

OPTIONS = {
    'argv_emulation': False,
    'iconfile': 'assets/AppIcon.icns',
    'plist': {
        'CFBundleIdentifier': 'com.ramahfd.rama',
        'CFBundleName': 'Rama Hugging Face Downloader',
        'CFBundleDisplayName': 'Rama Hugging Face Downloader',
        'CFBundleShortVersionString': '1.0.0',
        'CFBundleVersion': '1',
        'LSMinimumSystemVersion': '10.15',
        'NSHighResolutionCapable': True,
    },
    'packages': ['PySide6'],
}

setup(
    app=APP,
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
)
