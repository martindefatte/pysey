# Building EYESY Emulator

This document covers building the standalone macOS app bundle for distribution.

## Prerequisites

- macOS 11+ (Big Sur or later)
- Python 3.9+
- Virtual environment with all dependencies installed

## Quick Build

```bash
# Activate virtual environment
source venv/bin/activate

# Install py2app if needed
pip install py2app

# Build the app
python setup.py py2app

# CRITICAL: Sign the app (required for macOS 15.x)
codesign --force --deep --sign - "dist/EYESY Emulator.app"

# Verify signature
codesign --verify --deep --strict "dist/EYESY Emulator.app"

# Copy extras and create DMG (NOT zip - signatures don't survive zip)
cp -r ableton_live_resources dist/
cp docs/beta-readme.md dist/README.md
cd dist
hdiutil create -volname "EYESY Emulator" \
  -srcfolder "EYESY Emulator.app" \
  -srcfolder "README.md" \
  -srcfolder "ableton_live_resources" \
  -ov -format UDZO "EYESY Emulator 1.0.0.dmg"
```

**Important:**
- The codesign step is **required** for macOS 15.x (Sequoia)
- Use **DMG**, not ZIP - ad-hoc code signatures don't survive zip extraction on other machines

**Output:**
- `dist/EYESY Emulator.app` (~350MB)
- `dist/EYESY Emulator 1.0.0.zip` (~120MB)

## What Gets Bundled

| Content | Location in Bundle |
|---------|-------------------|
| Python runtime | `Contents/Frameworks/Python3.framework` |
| All Python packages | `Contents/Resources/lib/` |
| PortAudio library | `Contents/Frameworks/libportaudio.dylib` |
| Modes (V2, V3, Custom) | `Contents/Resources/modes/` |
| Scenes | `Contents/Resources/modes/Scenes/` |
| Palettes | `Contents/Resources/modes/System/palettes.json` |
| Fonts | `Contents/Resources/assets/fonts/` |
| Mode database | `Contents/Resources/assets/official_modes_db.json` |
| Documentation | `Contents/Resources/docs/` |

## App Metadata

Configured in `setup.py`:

| Field | Value |
|-------|-------|
| Bundle ID | `com.eyesy.emulator` |
| Version | `1.0.0` (from `version.py`) |
| Min macOS | 11.0 (Big Sur) |
| Category | Music |
| Microphone | Required (usage description included) |

## First Launch Behavior

When a user launches the packaged app for the first time:

1. App detects it's running from a bundle
2. Creates `~/Documents/EYESY Modes/`
3. Copies all bundled modes to this location
4. Updates config to use user-writable path
5. Future downloads go to user's folder

This ensures modes can be added/modified without touching the app bundle.

## Development vs Packaged

| Aspect | Dev Mode | Packaged App |
|--------|----------|--------------|
| Command | `python main_qt.py` | Double-click .app |
| Modes location | `./modes/` (repo) | `~/Documents/EYESY Modes/` |
| Config location | Same | Same |
| First-launch setup | No | Yes (copies modes) |
| `is_packaged_app()` | `False` | `True` |

## Code Signing (Required for macOS 15.x)

**Ad-hoc signing is required** for the app to run on macOS 15.x (Sequoia). Without it, the bundled `.so` files have invalid signatures and the app crashes immediately.

```bash
# Ad-hoc sign (no Developer ID needed)
codesign --force --deep --sign - "dist/EYESY Emulator.app"

# Verify
codesign --verify --deep --strict "dist/EYESY Emulator.app"
```

Users will still need to right-click → Open on first launch (Gatekeeper bypass for ad-hoc signed apps).

### Developer ID Signing (Optional)

For smoother user experience (no Gatekeeper warning):

```bash
# Sign with Developer ID
codesign --force --deep --sign "Developer ID Application: Your Name" "dist/EYESY Emulator.app"

# Notarize (requires Apple Developer account, $99/year)
xcrun notarytool submit "dist/EYESY Emulator 1.0.0.zip" --apple-id "you@example.com" --team-id "TEAMID" --password "app-specific-password"
```

## Architecture

**Current build: ARM64 only (Apple Silicon)**

The app currently requires an Apple Silicon Mac (M1/M2/M3/M4/M5). This is because the Python packages in the venv are ARM64-only.

### Building Universal (Intel + Apple Silicon)

To support Intel Macs, you need Universal Python packages:

1. Download the **universal2 installer** from [python.org](https://www.python.org/downloads/)
2. Create a new venv using that Python
3. Reinstall all packages
4. Rebuild with py2app

```bash
# After installing Universal Python from python.org:
rm -rf venv
/Library/Frameworks/Python.framework/Versions/3.11/bin/python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install py2app
python setup.py py2app
codesign --force --deep --sign - "dist/EYESY Emulator.app"

# Verify it's Universal:
file "dist/EYESY Emulator.app/Contents/MacOS/EYESY Emulator"
# Should show: "Mach-O universal binary with 2 architectures"
```

## Troubleshooting

### PortAudio not found
If you see `OSError: PortAudio library not found`, ensure `_sounddevice_data` is in the packages list and PortAudio is in frameworks in `setup.py`.

### Font not rendering
The `get_asset_path()` function handles font paths for both dev and packaged modes. If fonts fall back to system mono, check that `assets/fonts/` is being bundled.

### Modes not loading
Check that `collect_modes()` in `setup.py` is correctly including all mode folders. The user modes folder should be at `~/Documents/EYESY Modes/`.

## Version Management

Version is centralized in `version.py`:
```python
__version__ = "1.0.0"
```

This is imported by:
- `setup.py` (bundle version)
- `ui/qt_window.py` (About dialog)

To update version, change `version.py` and rebuild.
