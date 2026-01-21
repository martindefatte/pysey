#!/usr/bin/env python3
"""Build script to create standalone EYESY Emulator.app for macOS."""
import os
import subprocess
import sys
import shutil
from pathlib import Path


def check_dependencies():
    """Check if build dependencies are installed."""
    try:
        import PyInstaller
        print(f"✓ PyInstaller {PyInstaller.__version__} found")
    except ImportError:
        print("✗ PyInstaller not found. Installing...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pyinstaller"])
        print("✓ PyInstaller installed")


def clean_build():
    """Remove previous build artifacts."""
    dirs_to_remove = ["build", "dist"]
    for d in dirs_to_remove:
        if os.path.exists(d):
            print(f"  Removing {d}/")
            shutil.rmtree(d)

    # Remove spec file if exists
    spec_file = "EYESY Emulator.spec"
    if os.path.exists(spec_file):
        os.remove(spec_file)


def build_app():
    """Build the macOS application bundle."""
    print("\n" + "="*60)
    print("Building EYESY Emulator.app")
    print("="*60 + "\n")

    # Check dependencies
    check_dependencies()

    # Clean previous builds
    print("\nCleaning previous builds...")
    clean_build()

    # Get the project root
    project_root = Path(__file__).parent.absolute()

    # PyInstaller command
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", "EYESY Emulator",
        "--windowed",  # No console window
        "--onedir",    # Directory bundle (faster startup than --onefile)

        # Add icon if it exists
        # "--icon", "assets/icon.icns",

        # Add all data files
        "--add-data", f"modes:modes",
        "--add-data", f"config.json:.",

        # Hidden imports that PyInstaller might miss
        "--hidden-import", "pygame",
        "--hidden-import", "sounddevice",
        "--hidden-import", "numpy",
        "--hidden-import", "mido",
        "--hidden-import", "mido.backends.rtmidi",
        "--hidden-import", "rtmidi",

        # Collect all submodules
        "--collect-submodules", "mido",
        "--collect-submodules", "sounddevice",

        # macOS specific
        "--osx-bundle-identifier", "com.eyesy.emulator",

        # Entry point
        "main.py"
    ]

    print("Running PyInstaller...")
    print(f"Command: {' '.join(cmd)}\n")

    result = subprocess.run(cmd, cwd=project_root)

    if result.returncode != 0:
        print("\n✗ Build failed!")
        return False

    # Post-build: Copy modes to the app bundle
    app_path = project_root / "dist" / "EYESY Emulator.app"
    if app_path.exists():
        print("\n✓ Build successful!")
        print(f"\nApplication created at:")
        print(f"  {app_path}")
        print("\nTo install:")
        print("  1. Drag 'EYESY Emulator.app' to your Applications folder")
        print("  2. Right-click → Open (first time, to bypass Gatekeeper)")
        print("\nTo distribute:")
        print("  zip -r 'EYESY Emulator.zip' 'dist/EYESY Emulator.app'")
        return True
    else:
        print("\n✗ App bundle not found after build")
        return False


def create_dmg():
    """Create a DMG installer (optional, requires create-dmg)."""
    print("\nCreating DMG installer...")

    # Check if create-dmg is available
    if shutil.which("create-dmg") is None:
        print("  create-dmg not found. Install with: brew install create-dmg")
        print("  Skipping DMG creation.")
        return

    cmd = [
        "create-dmg",
        "--volname", "EYESY Emulator",
        "--volicon", "assets/icon.icns" if os.path.exists("assets/icon.icns") else "",
        "--window-pos", "200", "120",
        "--window-size", "600", "400",
        "--icon-size", "100",
        "--icon", "EYESY Emulator.app", "150", "190",
        "--app-drop-link", "450", "190",
        "dist/EYESY Emulator.dmg",
        "dist/EYESY Emulator.app"
    ]

    # Remove empty icon arg if no icon
    cmd = [c for c in cmd if c]

    subprocess.run(cmd)


if __name__ == "__main__":
    if "--clean" in sys.argv:
        clean_build()
        print("Cleaned build artifacts.")
    elif "--dmg" in sys.argv:
        if build_app():
            create_dmg()
    else:
        build_app()
