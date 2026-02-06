"""
py2app build script for Pysey.

Usage:
    python setup.py py2app

This creates a standalone macOS .app bundle in the dist/ folder.
py2app provides better PyObjC integration than PyInstaller for native menus.
"""
import sys
import os
import site
from pathlib import Path
from setuptools import setup
from version import __version__

# Ensure we're on macOS
if sys.platform != 'darwin':
    print("py2app only works on macOS")
    sys.exit(1)

APP = ['main_qt.py']
APP_NAME = 'Pysey'

# Find PortAudio library for sounddevice (needs to be included as framework)
def find_portaudio():
    """Find the PortAudio library bundled with sounddevice."""
    for sp in site.getsitepackages() + [site.getusersitepackages()]:
        if sp is None:
            continue
        portaudio = Path(sp) / '_sounddevice_data' / 'portaudio-binaries' / 'libportaudio.dylib'
        if portaudio.exists():
            return str(portaudio)
    return None

PORTAUDIO_PATH = find_portaudio()
if PORTAUDIO_PATH:
    print(f"Found PortAudio: {PORTAUDIO_PATH}")
else:
    print("Warning: PortAudio not found, audio input may not work in bundled app")

# Collect all mode files from V2/, V3/, Custom/ subdirectories
def collect_modes():
    """Collect all mode folders maintaining directory structure."""
    data_files = []
    modes_root = Path('modes')

    if not modes_root.exists():
        return data_files

    for category in ['V2', 'V3', 'Custom', 'Scenes', 'System']:
        category_path = modes_root / category
        if not category_path.exists():
            continue

        for item in category_path.rglob('*'):
            if item.is_file():
                # Get relative path from modes/ for destination
                rel_path = item.relative_to(modes_root)
                dest_dir = f'modes/{rel_path.parent}'
                data_files.append((dest_dir, [str(item)]))

    return data_files

# Collect asset files
def collect_assets():
    """Collect fonts and other assets."""
    data_files = []
    assets_root = Path('assets')

    if not assets_root.exists():
        return data_files

    for item in assets_root.rglob('*'):
        if item.is_file():
            rel_path = item.relative_to(assets_root)
            dest_dir = f'assets/{rel_path.parent}'
            if dest_dir == 'assets/.':
                dest_dir = 'assets'
            data_files.append((dest_dir, [str(item)]))

    return data_files

# Collect documentation
def collect_docs():
    """Collect documentation files."""
    data_files = []
    docs_root = Path('docs')

    if not docs_root.exists():
        return data_files

    for item in docs_root.glob('*.md'):
        data_files.append(('docs', [str(item)]))

    return data_files

DATA_FILES = collect_modes() + collect_assets() + collect_docs()

# py2app options
OPTIONS = {
    'argv_emulation': False,  # Don't use argv emulation (conflicts with PyObjC)
    'plist': {
        'CFBundleName': APP_NAME,
        'CFBundleDisplayName': APP_NAME,
        'CFBundleIdentifier': 'com.pysey-synth.pysey',
        'CFBundleVersion': __version__,
        'CFBundleShortVersionString': __version__,
        'NSHumanReadableCopyright': '© 2026 Martin Defatte. Licensed under GPL v3.',
        'LSMinimumSystemVersion': '11.0',  # macOS Big Sur minimum (for Syphon Metal)
        'NSHighResolutionCapable': True,
        'NSMicrophoneUsageDescription': 'Pysey needs microphone access for audio-reactive visuals.',
        'NSLocalNetworkUsageDescription': 'Pysey uses the local network for Ableton Link tempo sync.',
        'LSApplicationCategoryType': 'public.app-category.music',
        'CFBundleDocumentTypes': [
            {
                'CFBundleTypeName': 'Pysey Mode',
                'CFBundleTypeRole': 'Viewer',
                'LSItemContentTypes': ['public.python-script'],
            }
        ],
    },
    'packages': [
        'pygame',
        'numpy',
        'sounddevice',
        '_sounddevice_data',  # Contains PortAudio binaries
        'mido',
        'rtmidi',
        'PyQt6',
        'paramiko',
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
        'hardware',
    ],
    'excludes': [
        'tkinter',
        'matplotlib',
        'scipy',
        'PIL',
        'cv2',
        'IPython',
        'jupyter',
        'notebook',
        'setuptools',
    ],
    'iconfile': 'assets/AppIcon.icns',
    'resources': [],
    'frameworks': [PORTAUDIO_PATH] if PORTAUDIO_PATH else [],
}

# Try to include syphon if available (optional, macOS only)
try:
    import syphon
    OPTIONS['packages'].append('syphon')
except ImportError:
    print("Note: syphon-python not installed, Syphon output will not be available in built app")

# Try to include aalink if available (Ableton Link support)
# aalink is a single .so C extension, not a Python package — must go in frameworks
try:
    import aalink
    OPTIONS['frameworks'].append(aalink.__file__)
    print(f"Found aalink: {aalink.__file__}")
except ImportError:
    print("Note: aalink not installed, Ableton Link will not be available in built app")

setup(
    name=APP_NAME,
    app=APP,
    data_files=DATA_FILES,
    options={'py2app': OPTIONS},
    setup_requires=['py2app'],
)
