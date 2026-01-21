"""
py2app build script for EYESY Emulator.

Usage:
    python setup.py py2app

This creates a standalone macOS .app bundle in the dist/ folder.
py2app provides better PyObjC integration than PyInstaller for native menus.
"""
import sys
from pathlib import Path
from setuptools import setup

# Ensure we're on macOS
if sys.platform != 'darwin':
    print("py2app only works on macOS")
    sys.exit(1)

APP = ['main.py']
APP_NAME = 'EYESY Emulator'

# Data files to include
DATA_FILES = [
    # Include modes directory
    ('modes', [
        'modes/S_AudioWaveform/main.py',
        'modes/S_CircleGrid/main.py',
        'modes/S_ColorBars/main.py',
    ]),
]

# Check which modes exist and add them
modes_dir = Path('modes')
if modes_dir.exists():
    mode_files = []
    for mode_dir in modes_dir.iterdir():
        if mode_dir.is_dir() and (mode_dir / 'main.py').exists():
            mode_files.append(str(mode_dir / 'main.py'))
    if mode_files:
        DATA_FILES = [('modes', mode_files)]

# py2app options
OPTIONS = {
    'argv_emulation': False,  # Don't use argv emulation (conflicts with PyObjC)
    'plist': {
        'CFBundleName': APP_NAME,
        'CFBundleDisplayName': APP_NAME,
        'CFBundleIdentifier': 'com.eyesy.emulator',
        'CFBundleVersion': '1.0.0',
        'CFBundleShortVersionString': '1.0.0',
        'LSMinimumSystemVersion': '10.15',  # macOS Catalina minimum
        'NSHighResolutionCapable': True,
        'NSMicrophoneUsageDescription': 'EYESY Emulator needs microphone access for audio-reactive visuals.',
        'LSApplicationCategoryType': 'public.app-category.music',
        'CFBundleDocumentTypes': [
            {
                'CFBundleTypeName': 'EYESY Mode',
                'CFBundleTypeRole': 'Viewer',
                'LSItemContentTypes': ['public.python-script'],
            }
        ],
    },
    'packages': [
        'pygame',
        'numpy',
        'sounddevice',
        'mido',
        'rtmidi',
        'AppKit',
        'Foundation',
        'objc',
    ],
    'includes': [
        'config',
        'os_layer',
        'audio',
        'controllers',
        'core',
        'ui',
    ],
    'excludes': [
        'tkinter',
        'matplotlib',
        'scipy',
        'PIL',
        'cv2',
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
        'pyobjc-framework-Cocoa>=10.0',
    ],
)
