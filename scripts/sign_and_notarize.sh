#!/bin/bash
#
# Sign, notarize, and staple Pysey.app for distribution.
#
# Prerequisites:
#   - Apple Developer ID Application certificate installed in Keychain
#   - App-specific password stored in Keychain (see below)
#
# Environment variables required (add to ~/.zshrc):
#   export PYSEY_IDENTITY="Developer ID Application: Your Name (TEAMID)"
#   export PYSEY_KEYCHAIN_PROFILE="pysey-notarize"
#
# Store notarization credentials (one-time):
#   xcrun notarytool store-credentials "pysey-notarize" \
#       --apple-id "your@email.com" \
#       --team-id "TEAMID" \
#       --password "YOUR_APP_SPECIFIC_PASSWORD"
#
# Usage:
#   ./scripts/sign_and_notarize.sh           # Sign + notarize + staple
#   ./scripts/sign_and_notarize.sh --sign-only  # Sign only (skip notarization)
#

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SCRIPT_DIR")"
APP_PATH="$PROJECT_DIR/dist/Pysey.app"
ENTITLEMENTS="$SCRIPT_DIR/entitlements.plist"
IDENTITY="${PYSEY_IDENTITY:?Set PYSEY_IDENTITY env var in ~/.zshrc (see script header)}"
KEYCHAIN_PROFILE="${PYSEY_KEYCHAIN_PROFILE:-pysey-notarize}"
SIGN_ONLY=false

if [[ "${1:-}" == "--sign-only" ]]; then
    SIGN_ONLY=true
fi

# Verify app exists
if [[ ! -d "$APP_PATH" ]]; then
    echo "ERROR: $APP_PATH not found. Run 'python setup.py py2app' first."
    exit 1
fi

# Verify entitlements exist
if [[ ! -f "$ENTITLEMENTS" ]]; then
    echo "ERROR: $ENTITLEMENTS not found."
    exit 1
fi

sign_binary() {
    codesign --force --sign "$IDENTITY" --timestamp --options runtime \
        --entitlements "$ENTITLEMENTS" "$1"
}

echo "=== Signing Pysey.app ==="
echo "Identity: $IDENTITY"
echo "Entitlements: $ENTITLEMENTS"
echo ""

# Step 1: Extract Mach-O binaries from python312.zip to filesystem
# Apple's notarization scanner hangs on signed binaries inside zip archives.
# Extract them to the filesystem where they can be properly signed and verified.
echo "--- Extracting binaries from python312.zip ---"
ZIP_PATH="$APP_PATH/Contents/Resources/lib/python312.zip"
EXTRACT_DIR="$APP_PATH/Contents/Resources/lib/python3.12"
if [[ -f "$ZIP_PATH" ]]; then
    ZIP_TEMP=$(mktemp -d)
    unzip -q "$ZIP_PATH" -d "$ZIP_TEMP"
    ZIP_EXTRACT_COUNT=0
    while IFS= read -r -d '' binary; do
        # Get relative path within the zip
        REL_PATH="${binary#$ZIP_TEMP/}"
        DEST="$EXTRACT_DIR/$REL_PATH"
        mkdir -p "$(dirname "$DEST")"
        cp "$binary" "$DEST"
        ZIP_EXTRACT_COUNT=$((ZIP_EXTRACT_COUNT + 1))
        echo "  Extracted: $REL_PATH"
    done < <(find "$ZIP_TEMP" -type f \( -name "*.so" -o -name "*.dylib" \) -print0)
    if [[ $ZIP_EXTRACT_COUNT -gt 0 ]]; then
        # Remove extracted binaries from the zip
        pushd "$ZIP_TEMP" > /dev/null
        find . -type f \( -name "*.so" -o -name "*.dylib" \) -exec zip -q -d "$ZIP_PATH" {} \;
        popd > /dev/null
        echo "Extracted $ZIP_EXTRACT_COUNT binaries from python312.zip to filesystem."
    else
        echo "No binaries found inside python312.zip."
    fi
    rm -rf "$ZIP_TEMP"
else
    echo "No python312.zip found (skipping)."
fi
echo ""

# Step 2: Remove existing signatures on everything
echo "--- Removing existing signatures ---"
# Remove from all Mach-O binaries, not just .so/.dylib
find "$APP_PATH" -type f \( -name "*.so" -o -name "*.dylib" -o -name "*.o" \) \
    -exec codesign --remove-signature {} \; 2>/dev/null || true
# Remove from framework binaries (no extension)
find "$APP_PATH/Contents/Resources/lib" -path "*/Versions/A/*" -type f ! -name "*.prl" ! -name "*.plist" \
    -exec codesign --remove-signature {} \; 2>/dev/null || true
codesign --remove-signature "$APP_PATH/Contents/Frameworks/Python.framework/Versions/3.12/Python" 2>/dev/null || true
codesign --remove-signature "$APP_PATH/Contents/MacOS/Pysey" 2>/dev/null || true
codesign --remove-signature "$APP_PATH/Contents/MacOS/python" 2>/dev/null || true
codesign --remove-signature "$APP_PATH" 2>/dev/null || true
echo "Done."
echo ""

# Step 3: Sign all .so, .dylib, and .o files
echo "--- Signing .so, .dylib, and .o files ---"
BINARY_COUNT=0
while IFS= read -r -d '' binary; do
    sign_binary "$binary"
    BINARY_COUNT=$((BINARY_COUNT + 1))
done < <(find "$APP_PATH/Contents/Resources" "$APP_PATH/Contents/Frameworks" \
    -type f \( -name "*.so" -o -name "*.dylib" -o -name "*.o" \) -print0 2>/dev/null)
echo "Signed $BINARY_COUNT files."
echo ""

# Step 4: Sign Qt6 framework binaries (Mach-O executables without extensions)
echo "--- Signing Qt6 framework binaries ---"
QT_COUNT=0
QT6_LIB="$APP_PATH/Contents/Resources/lib/python3.12/PyQt6/Qt6/lib"
if [[ -d "$QT6_LIB" ]]; then
    while IFS= read -r -d '' fw_binary; do
        # Only sign actual Mach-O files, skip symlinks
        if [[ ! -L "$fw_binary" ]] && file "$fw_binary" | grep -q "Mach-O"; then
            sign_binary "$fw_binary"
            QT_COUNT=$((QT_COUNT + 1))
        fi
    done < <(find "$QT6_LIB" -path "*/Versions/A/*" -type f -print0)
fi
echo "Signed $QT_COUNT Qt6 framework binaries."
echo ""

# Step 5: Sign Syphon.framework binaries
echo "--- Signing Syphon.framework ---"
SYPHON_COUNT=0
SYPHON_DIR="$APP_PATH/Contents/Resources/lib/python3.12/syphon/libs/Syphon.framework"
if [[ -d "$SYPHON_DIR" ]]; then
    # The framework has a broken structure (copies instead of symlinks).
    # Replace top-level copies with proper symlinks so codesign works.
    # Fix Versions/Current -> A (if it's a directory, not a symlink)
    if [[ -d "$SYPHON_DIR/Versions/Current" ]] && [[ ! -L "$SYPHON_DIR/Versions/Current" ]]; then
        rm -rf "$SYPHON_DIR/Versions/Current"
        ln -s A "$SYPHON_DIR/Versions/Current"
    fi
    # Fix top-level Syphon -> Versions/Current/Syphon (if it's a file, not a symlink)
    if [[ -f "$SYPHON_DIR/Syphon" ]] && [[ ! -L "$SYPHON_DIR/Syphon" ]]; then
        rm "$SYPHON_DIR/Syphon"
        ln -s Versions/Current/Syphon "$SYPHON_DIR/Syphon"
    fi
    # Fix top-level Resources -> Versions/Current/Resources
    if [[ -d "$SYPHON_DIR/Resources" ]] && [[ ! -L "$SYPHON_DIR/Resources" ]]; then
        rm -rf "$SYPHON_DIR/Resources"
        ln -s Versions/Current/Resources "$SYPHON_DIR/Resources"
    fi
    # Fix top-level Headers -> Versions/Current/Headers
    if [[ -d "$SYPHON_DIR/Headers" ]] && [[ ! -L "$SYPHON_DIR/Headers" ]]; then
        rm -rf "$SYPHON_DIR/Headers"
        ln -s Versions/Current/Headers "$SYPHON_DIR/Headers"
    fi
    # Fix top-level Modules -> Versions/Current/Modules
    if [[ -d "$SYPHON_DIR/Modules" ]] && [[ ! -L "$SYPHON_DIR/Modules" ]]; then
        rm -rf "$SYPHON_DIR/Modules"
        ln -s Versions/Current/Modules "$SYPHON_DIR/Modules"
    fi
    # Now sign the actual binary in Versions/A/
    sign_binary "$SYPHON_DIR/Versions/A/Syphon"
    SYPHON_COUNT=1
    # Sign the framework bundle (now has proper structure)
    sign_binary "$SYPHON_DIR"
    SYPHON_COUNT=2
fi
echo "Signed Syphon.framework ($SYPHON_COUNT items)."
echo ""

# Step 6: Sign Python.framework
echo "--- Signing Python.framework ---"
PYTHON_BIN="$APP_PATH/Contents/Frameworks/Python.framework/Versions/3.12/Python"
if [[ -f "$PYTHON_BIN" ]]; then
    sign_binary "$PYTHON_BIN"
    sign_binary "$APP_PATH/Contents/Frameworks/Python.framework"
    echo "Done."
else
    echo "WARNING: Python framework binary not found."
fi
echo ""

# Step 7: Sign all executables in MacOS/ (main executable LAST)
echo "--- Signing executables in MacOS/ ---"
MAIN_EXE="$APP_PATH/Contents/MacOS/Pysey"
for exe in "$APP_PATH/Contents/MacOS/"*; do
    if [[ -f "$exe" ]] && [[ "$exe" != "$MAIN_EXE" ]] && file "$exe" | grep -q "Mach-O"; then
        sign_binary "$exe"
        echo "  Signed: $(basename "$exe")"
    fi
done
sign_binary "$MAIN_EXE"
echo "  Signed: Pysey (main executable)"
echo ""

# Step 8: Sign the app bundle
echo "--- Signing app bundle ---"
sign_binary "$APP_PATH"
echo "Done."
echo ""

# Step 9: Verify
echo "--- Verifying signature ---"
codesign --verify --deep --strict --verbose=2 "$APP_PATH" 2>&1
echo ""
echo "--- Checking hardened runtime ---"
codesign -d --verbose=4 "$APP_PATH" 2>&1 | grep -E "flags|Authority|Timestamp"
echo ""

if $SIGN_ONLY; then
    echo "=== Signing complete (--sign-only mode) ==="
    exit 0
fi

# Step 10: Create DMG for notarization
echo "--- Creating DMG ---"
DMG_PATH="$PROJECT_DIR/dist/Pysey 1.0.0.dmg"
# Copy extras to dist
cp -r "$PROJECT_DIR/ableton_live_resources" "$PROJECT_DIR/dist/" 2>/dev/null || true
cp "$PROJECT_DIR/docs/user-guide.md" "$PROJECT_DIR/dist/README.md" 2>/dev/null || true

rm -f "$DMG_PATH"
hdiutil create -volname "Pysey" \
    -srcfolder "$APP_PATH" \
    -srcfolder "$PROJECT_DIR/dist/README.md" \
    -srcfolder "$PROJECT_DIR/dist/ableton_live_resources" \
    -ov -format UDZO "$DMG_PATH" 2>/dev/null || \
hdiutil create -volname "Pysey" \
    -srcfolder "$APP_PATH" \
    -ov -format UDZO "$DMG_PATH"
echo "Created: $DMG_PATH"
echo ""

# Step 11: Sign the DMG
echo "--- Signing DMG ---"
codesign --force --sign "$IDENTITY" --timestamp "$DMG_PATH"
echo "Done."
echo ""

# Step 12: Submit for notarization
echo "--- Submitting for notarization ---"
echo "This may take several minutes..."
xcrun notarytool submit "$DMG_PATH" \
    --keychain-profile "$KEYCHAIN_PROFILE" \
    --wait
echo ""

# Step 13: Staple the notarization ticket
echo "--- Stapling notarization ticket ---"
xcrun stapler staple "$DMG_PATH"
echo ""

echo "=== Done! ==="
echo "Distributable DMG: $DMG_PATH"
echo ""
echo "Verify with: spctl --assess --type open --context context:primary-signature --verbose=2 '$DMG_PATH'"
