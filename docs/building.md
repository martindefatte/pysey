# Building Pysey

This document covers building the standalone macOS app bundle for distribution.

## Prerequisites

- macOS 11+ (Big Sur or later)
- Python 3.12 (universal2 from [python.org](https://www.python.org/downloads/))
- Virtual environment with all dependencies installed as universal2

## Quick Build

```bash
# Activate virtual environment
source venv/bin/activate

# Install py2app if needed
pip install py2app

# Build the app
python setup.py py2app

# CRITICAL: Sign the app (required for macOS 15.x)
codesign --force --deep --sign - "dist/Pysey.app"

# Verify signature
codesign --verify --deep --strict "dist/Pysey.app"

# Copy extras and create DMG (NOT zip - signatures don't survive zip)
cp -r ableton_live_resources dist/
cp docs/user-guide.md dist/README.md
cd dist
hdiutil create -volname "Pysey" \
  -srcfolder "Pysey.app" \
  -srcfolder "README.md" \
  -srcfolder "ableton_live_resources" \
  -ov -format UDZO "Pysey-1.0.0.dmg"
```

**Important:**
- The codesign step is **required** for macOS 15.x (Sequoia)
- Use **DMG**, not ZIP - ad-hoc code signatures don't survive zip extraction on other machines

**Output:**
- `dist/Pysey.app` (~660MB, universal2)
- `dist/Pysey-1.0.0.dmg`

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
| Bundle ID | `com.pysey-synth.pysey` |
| Version | `1.0.0` (from `version.py`) |
| Min macOS | 11.0 (Big Sur) |
| Category | Music |
| Microphone | Required (usage description included) |

## First Launch Behavior

When a user launches the packaged app for the first time:

1. App detects it's running from a bundle
2. Creates `~/Documents/Pysey Modes/`
3. Copies all bundled modes to this location
4. Updates config to use user-writable path
5. Future downloads go to user's folder

This ensures modes can be added/modified without touching the app bundle.

## Development vs Packaged

| Aspect | Dev Mode | Packaged App |
|--------|----------|--------------|
| Command | `python main_qt.py` | Double-click .app |
| Modes location | `./modes/` (repo) | `~/Documents/Pysey Modes/` |
| Config location | Same | Same |
| First-launch setup | No | Yes (copies modes) |
| `is_packaged_app()` | `False` | `True` |

## Code Signing (Required for macOS 15.x)

**Ad-hoc signing is required** for the app to run on macOS 15.x (Sequoia). Without it, the bundled `.so` files have invalid signatures and the app crashes immediately.

```bash
# Ad-hoc sign (no Developer ID needed)
codesign --force --deep --sign - "dist/Pysey.app"

# Verify
codesign --verify --deep --strict "dist/Pysey.app"
```

Users will still need to right-click → Open on first launch (Gatekeeper bypass for ad-hoc signed apps).

### Developer ID Signing (Optional)

For smoother user experience (no Gatekeeper warning):

```bash
# Sign with Developer ID
codesign --force --deep --sign "Developer ID Application: Your Name" "dist/Pysey.app"

# Notarize (requires Apple Developer account, $99/year)
xcrun notarytool submit "dist/Pysey 1.0.0.zip" --apple-id "you@example.com" --team-id "TEAMID" --password "app-specific-password"
```

## Architecture

**Current build: Universal2 (Apple Silicon + Intel)**

The app runs natively on both Apple Silicon (M1/M2/M3/M4/M5) and Intel Macs. The venv uses Python 3.12 from python.org's universal2 installer, and all compiled packages (.so/.dylib) contain both arm64 and x86_64 architectures.

### Recreating the Universal2 Venv

If you need to recreate the venv from scratch:

1. Install python.org universal2 Python 3.12:
   ```bash
   curl -O https://www.python.org/ftp/python/3.12.10/python-3.12.10-macos11.pkg
   sudo installer -pkg python-3.12.10-macos11.pkg -target /
   ```

   **Important:** After installing, run the certificate installer so HTTPS works in dev mode:
   ```bash
   "/Applications/Python 3.12/Install Certificates.command"
   ```
   This installs `certifi` into the system Python and symlinks the CA bundle. The packaged app handles certificates separately (see step 4).

2. Create venv and install delocate:
   ```bash
   rm -rf venv
   /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 -m venv venv
   source venv/bin/activate
   pip install --upgrade pip
   pip install delocate
   ```

3. For packages with separate arm64/x86_64 wheels (pygame, numpy, python-rtmidi, aalink, PyQt6-Qt6, cffi, pyvirtualcam), download both architecture wheels and fuse them:
   ```bash
   pip download --platform macosx_11_0_arm64 --only-binary :all: --python-version 3.12 <pkg>==<version>
   pip download --platform macosx_11_0_x86_64 --platform macosx_10_13_x86_64 --platform macosx_10_9_x86_64 --only-binary :all: --python-version 3.12 <pkg>==<version>
   delocate-merge arm64.whl x86_64.whl -w fused/
   pip install fused/<pkg>.whl
   ```

4. Install remaining packages normally (already universal2 or pure Python):
   ```bash
   pip install PyQt6 sounddevice mido pyobjc-framework-Cocoa paramiko syphon-python cyndilib certifi
   pip install setuptools py2app
   ```
   **Note:** `certifi` is required for HTTPS in the packaged app. python.org's Python uses its own OpenSSL (not the macOS keychain), and the hardcoded cert path doesn't exist inside the app bundle. The app sets `SSL_CERT_FILE` at startup to point to the bundled certifi CA bundle.

5. Verify all .so files are universal2:
   ```bash
   find venv/lib -name "*.so" -exec file {} \; | grep -v "universal"
   # Should return empty except for cyndilib .so files (arm64-only; cannot be
   # fused because both wheels bundle a universal2 libndi.dylib that conflicts
   # during lipo merge). NDI output is optional and degrades gracefully on Intel.
   ```

6. Build:
   ```bash
   rm -rf build dist
   python setup.py py2app
   codesign --force --deep --sign - "dist/Pysey.app"
   file "dist/Pysey.app/Contents/MacOS/Pysey"
   # Should show: "Mach-O universal binary with 2 architectures"
   ```

## Troubleshooting

### PortAudio not found
If you see `OSError: PortAudio library not found`, ensure `_sounddevice_data` is in the packages list and PortAudio is in frameworks in `setup.py`.

### Font not rendering
The `get_asset_path()` function handles font paths for both dev and packaged modes. If fonts fall back to system mono, check that `assets/fonts/` is being bundled.

### Modes not loading
Check that `collect_modes()` in `setup.py` is correctly including all mode folders. The user modes folder should be at `~/Documents/Pysey Modes/`.

## Version Management

Version is centralized in `version.py`:
```python
__version__ = "1.0.0"
```

This is imported by:
- `setup.py` (bundle version)
- `ui/qt_window.py` (About dialog)

To update version, change `version.py` and rebuild.
