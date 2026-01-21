"""
py2app build script for EYESY Emulator (Qt version).

Usage:
    python setup_qt.py py2app

This creates a standalone macOS .app bundle in the dist/ folder.
Uses PyQt6 for native macOS menus instead of PyObjC.
"""
import sys
from pathlib import Path
from setuptools import setup

# Ensure we're on macOS
if sys.platform != 'darwin':
    print("py2app only works on macOS")
    sys.exit(1)

APP = ['main_qt.py']
APP_NAME = 'EYESY Emulator'

# Check which modes exist and add them
DATA_FILES = []
modes_dir = Path('modes')
if modes_dir.exists():
    mode_dirs = []
    for mode_dir in modes_dir.iterdir():
        if mode_dir.is_dir() and (mode_dir / 'main.py').exists():
            # Include entire mode directory
            mode_files = list(mode_dir.glob('*'))
            mode_dirs.append((f'modes/{mode_dir.name}', [str(f) for f in mode_files if f.is_file()]))
    DATA_FILES = mode_dirs

# Include config.json if it exists
config_path = Path('config.json')
if config_path.exists():
    DATA_FILES.append(('.', ['config.json']))

# py2app options
OPTIONS = {
    'argv_emulation': False,
    'plist': {
        'CFBundleName': APP_NAME,
        'CFBundleDisplayName': APP_NAME,
        'CFBundleIdentifier': 'com.eyesy.emulator',
        'CFBundleVersion': '1.0.0',
        'CFBundleShortVersionString': '1.0.0',
        'LSMinimumSystemVersion': '12.0',  # macOS Monterey minimum (for PyQt6)
        'NSHighResolutionCapable': True,
        'NSMicrophoneUsageDescription': 'EYESY Emulator needs microphone access for audio-reactive visuals.',
        'LSApplicationCategoryType': 'public.app-category.music',
    },
    'packages': [
        'pygame',
        'numpy',
        'sounddevice',
        'mido',
        'rtmidi',
        'PyQt6',
    ],
    'includes': [
        'config',
        'os_layer',
        'audio',
        'controllers',
        'core',
        'ui',
        'sync',
    ],
    'excludes': [
        'tkinter',
        'matplotlib',
        'scipy',
        'PIL',
        'cv2',
        'AppKit',  # Not needed for Qt version
        'Foundation',
        'objc',
    ],
    'iconfile': None,  # TODO: Add app icon
    'resources': [],
    'frameworks': [],
}

setup(
    name=APP_NAME,
    app=APP,
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
    install_requires=[
        'pygame>=2.5.0',
        'sounddevice>=0.4.6',
        'numpy>=1.24.0',
        'mido>=1.3.0',
        'python-rtmidi>=1.5.0',
        'PyQt6>=6.5.0',
    ],
)
