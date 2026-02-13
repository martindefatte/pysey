# CLAUDE.md - AI Session Context

> **Read this first when resuming work on this project.**

---

## Operating Skills & Constraints

### Active Skills

The following "think-like" skills are **strict constraints** for all work on this project:

1. **think-like-an-eyesy-os-developer** - OS version fluency (v2/v3/v3.1 tradeoffs), hybrid OS design philosophy, hardware ecosystem integration
2. **think-like-an-eyesy-synth-os-developer-and-mode-designer** - Mode architecture, audio/MIDI reactivity, performance stability, pygame fluency
3. **think-like-an-eyesy-mode-reviewer** - PR review checklist, stability over novelty, documentation standards

### Core Constraints (Non-Negotiable)

- **Do not invent requirements** - Only implement what is explicitly requested
- **Surgical changes only** - Change only the files, functions, or lines specified
- **Preserve existing behavior** - No refactoring, renaming, or cleanup unless instructed
- **Stop and ask** if any requirement, dependency, or constraint is unclear
- **No speculative improvements** - Do not add features, optimize, or "help" beyond the request
- **License awareness** - When proposing new dependencies or third-party code:
  1. Explain the license and its implications (GPL, MIT, BSD, LGPL, etc.)
  2. Present alternatives with their license pros/cons
  3. Let the user decide before integration
  4. Update THIRD-PARTY-LICENSES.md after adding
- **Documentation sync** - When adding or changing user-facing functionality:
  1. Update `docs/user-guide.md` (user guide, copied to dist/ during build)
  2. This file is separate from the dev README.md and ships with the DMG

### Code Work Rules

- Treat this as a continuous, stateful coding session
- Prefer patches, diffs, or targeted edits over full rewrites
- Explain *why* each change is made
- Call out risks, assumptions, or edge cases
- Ask before expanding scope or making consequential decisions

### Project Values

- Stability and clarity over speed
- Incremental progress over broad rewrites
- Long-term maintainability over short-term convenience
- This work may be revisited months or years later

### EYESY-Specific Guidance

**OS Version Awareness:**
- Always identify which OS version (v2.3 or v3.1) a task targets
- Never assume v2 code runs unchanged on v3 or vice versa
- Respect API differences: `etc` vs `eyesy`, `audio_trig` vs `trig`, mono vs stereo

**Mode Design:**
- Modes are instruments, not demos
- Visuals must feel reactive and musical
- Performance stability > visual complexity
- Reference official modes before implementing patterns

**Hardware Integration:**
- v2: SSH enabled by default, `eyesy.local` works, `/sdcard/Modes/Python/`
- v3: SSH disabled by default, IP address only, `/sdcard/Modes/`

---

## Project Summary

**Pysey Video Synthesizer** - A macOS desktop application for real-time, audio-reactive visuals. Compatible with EYESY™ and ETC visual modes by Critter & Guitari. Runs official EYESY modes (pygame-based Python scripts) with audio-reactive visuals.

**Primary entry point:** `main_qt.py` (Qt-based window with native menus)
**Legacy entry point:** `main.py` (pygame fullscreen, less maintained)

### System Requirements

| Requirement | Details |
|-------------|---------|
| **OS** | macOS 11+ (Big Sur or later) |
| **Architecture** | Apple Silicon (M1/M2/M3/M4/M5) or Intel — universal2 binary, runs natively on both |
| **Display** | Any resolution — window is resizable, aspect ratio adapts to selected video resolution (16:9, 4:3, 3:2). Modes render at 1280x720 internally, scaled to fill window. |
| **Audio** | Built-in microphone, USB audio interface, or virtual audio device (Loopback, BlackHole) |
| **MIDI** (optional) | Any class-compliant USB/Bluetooth MIDI controller |
| **Ableton Link** (optional) | Any Link-enabled app on the same network |
| **Syphon** (optional) | macOS 11+ for video output to VJ apps |
| **NDI** (optional) | Network video output via `cyndilib` (OBS, Resolume, broadcast) |
| **Virtual Camera** (optional) | OBS Virtual Camera via `pyvirtualcam` (requires OBS 30+). Shared resource — only one app writes at a time. |
| **Git** (optional) | Required for "Install All Official Modes" (included with Xcode Command Line Tools) |

---

## Building & Distribution

### Current Build: Universal2 (Apple Silicon + Intel)

The app runs natively on both Apple Silicon (M1/M2/M3/M4/M5) and Intel Macs. Built with Python 3.12 from python.org's universal2 installer. All compiled packages (.so/.dylib) contain both arm64 and x86_64 architectures.

**To recreate the universal2 venv:** See `docs/building.md`.

### Code Signing (REQUIRED for macOS 15.x)

**You MUST sign the app after building.** macOS 15.x (Sequoia) enforces strict code signature validation. Without signing, the app crashes immediately with "Code Signature Invalid".

```bash
# After python setup.py py2app:
codesign --force --deep --sign - "dist/Pysey.app"
codesign --verify --deep --strict "dist/Pysey.app"
```

### Full Build Command

**CRITICAL: Always run from the project root directory** (`/Users/martindefatte/Claude/eyesy-synth-v2-emulator`), never from `dist/` or any subdirectory. py2app caches compiled `.pyc` files in `build/` — if you don't delete `build/`, the app will contain stale code and your changes won't appear. The `rm -rf build dist` step is mandatory, not optional.

```bash
cd /Users/martindefatte/Claude/eyesy-synth-v2-emulator
source venv/bin/activate
rm -rf build dist
python setup.py py2app
codesign --force --deep --sign - "dist/Pysey.app"

# Copy extras to dist for inclusion
cp -r ableton_live_resources dist/
cp docs/user-guide.md dist/README.md

# Create DMG (preserves code signatures - ZIP does NOT)
cd dist
hdiutil create -volname "Pysey" \
  -srcfolder "Pysey.app" \
  -srcfolder "README.md" \
  -srcfolder "ableton_live_resources" \
  -ov -format UDZO "Pysey-1.0.0.dmg"
```

### Distribution Status: BLOCKED on Code Signing

**Current state:** Ad-hoc code signing does NOT work for distribution on macOS 15.x (Sequoia).

Even with DMG distribution, when users copy the app to /Applications, macOS quarantines it and Gatekeeper rejects the ad-hoc signature. The app crashes with "Code Signature Invalid" on ANY other machine.

**Required for distribution:** Apple Developer account ($99/year) to:
1. Sign with Developer ID certificate (not ad-hoc)
2. Notarize the app with Apple
3. Staple the notarization ticket

**Temporary workaround** (for testing only):
```bash
xattr -rd com.apple.quarantine "/Applications/Pysey.app"
```

**Pending tasks:**
- [ ] Get Apple Developer account
- [x] Choose final app name (Pysey)
- [x] Create app icon (added 2026-01-30, see `docs/app-icon.md`)
- [ ] Sign with Developer ID and notarize

### Why DMG Instead of ZIP?

Even though we're blocked on signing, always use `.dmg` for distribution, never `.zip`.

Ad-hoc code signatures don't survive zip extraction due to macOS quarantine handling. DMGs at least preserve signatures for local testing.

### Distribution Contents

The final DMG should include:
- `Pysey.app` - The signed application
- `README.md` - Beta tester documentation
- `ableton_live_resources/` - Ableton Live project with CC/PC test patterns

### Architecture: Universal2 (Apple Silicon + Intel)

**Updated (2026-02-06):** Switched from ARM64-only to universal2 build.

**Build environment:**
- Python 3.12.10 from python.org universal2 installer (`/Library/Frameworks/Python.framework/Versions/3.12/`)
- Packages requiring wheel fusing (via `delocate-merge`): pygame, numpy, python-rtmidi, aalink, PyQt6-Qt6, cffi, pyvirtualcam
- One arm64-only dylib: `libmodplug.1.dylib` (MOD music format — no x86_64 version exists upstream, not used by Pysey)

**App bundle size:** ~660MB (up from ~350MB due to dual architecture)

See `docs/building.md` for full venv recreation instructions.

---

## Licensing (Audited 2026-01-30)

**Current License:** GPL v3 (required by PyQt6 dependency)

**Files:**
- `LICENSE` — GPL v3 license text
- `THIRD-PARTY-LICENSES.md` — All dependency and content licenses
- `NOTICE.md` — Critter & Guitari and other attributions

### Full Dependency License Audit

| Package | License | GPL Blocker? | Notes |
|---------|---------|:---:|-------|
| **PyQt6** | GPL-3.0 | **Yes** | Forces entire project to GPL-3.0 |
| **aalink** | GPL-3.0 | **Yes** | Bundled dependency |
| pygame | LGPL-2.1 | No | Share changes to pygame itself only |
| paramiko | LGPL-2.1 | No | Share changes to paramiko itself only |
| numpy | BSD-3-Clause | No | Include copyright notice |
| sounddevice | MIT | No | Include copyright notice |
| mido | MIT | No | Include copyright notice |
| python-rtmidi | MIT | No | Include copyright notice |
| pyobjc-framework-Cocoa | MIT | No | Include copyright notice |
| syphon-python | MIT | No | Include copyright notice |
| cyndilib | MIT | No | NDI video output (optional) |
| pyvirtualcam | MIT | No | Virtual camera output (optional, requires OBS 30+) |
| JetBrains Mono | OFL-1.1 | No | Can bundle; can't sell font standalone |

### EYESY Content Licenses

| Content | License | Source |
|---------|---------|--------|
| EYESY OS firmware (palette defs) | BSD 3-Clause | https://github.com/critterandguitari/EYESY_OS |
| EYESY Modes v3 (official) | BSD 2-Clause | https://github.com/critterandguitari/EYESY_Modes_OSv3 |
| **EYESY Modes v2 (official)** | **No license declared** | https://github.com/critterandguitari/EYESY_Modes_Pygame |

**v2 Modes Warning:** The EYESY_Modes_Pygame repo has no LICENSE file. Under copyright law, no license = All Rights Reserved. The app downloads v2 modes at runtime from C&G's GitHub (user-initiated `git clone`), which avoids bundling, but redistribution rights are ambiguous. Contact C&G for clarification before bundling v2 modes in a distributed app.

### Ableton Link Is GPL v2+ (Dual-Licensed)

The Ableton Link C++ SDK (https://github.com/Ableton/link) is dual-licensed:
- **GPL v2+** for open source use
- **Proprietary license** available by contacting `link-devs@ableton.com`

Every Python Link wrapper (`aalink`, `link-python`, `LinkToPy`, `python-link`) inherits GPL because they statically link to the SDK. **There is no non-GPL Python Link library.** The only path to non-GPL Link support is obtaining a proprietary license from Ableton.

`aalink` project: Created by Artem Popov (https://github.com/artfwo), solo developer, 24 GitHub stars, ~1,465 weekly PyPI downloads. Latest release v0.0.7 (Nov 2024).

### Path to Closed-Source Commercial Distribution

| Step | What | Effort |
|------|------|--------|
| 1. Migrate PyQt6 → PySide6 | LGPL-3.0, allows closed source | Low (see below) |
| 2. Remove aalink | Currently bundled, would need to remove | Low |
| 3. Ableton Link license | Contact `link-devs@ableton.com` for proprietary license | Unknown (Ableton's decision) |
| 4. v2 modes | Contact C&G for redistribution rights, or download-only at runtime | Unknown |

### PyQt6 → PySide6 Migration (Low Effort)

**8 files, ~59 line changes, no logic changes.**

| Change | Count | Method |
|--------|-------|--------|
| `from PyQt6` → `from PySide6` | 31 imports across 8 files | Find/replace |
| `pyqtSignal` → `Signal` | 28 signal definitions | Find/replace |
| Enum patterns (60+ uses) | No change needed | PySide6 backward compatible |
| `exec()` calls (15 uses) | No change needed | Same in PySide6 |
| sip / pyqtSlot / pyqtProperty | Not used in codebase | Nothing to change |

**Files:** `ui/qt_window.py`, `ui/patchstorage_browser.py`, `ui/github_browser.py`, `ui/palette_manager.py`, `ui/palette_editor.py`, `ui/hardware_import_dialog.py`, `ui/sync_official_db_dialog.py`, `ui/setlist_manager.py`

### What GPL-3.0 Actually Requires (Current State)

- You CAN sell GPL software commercially
- You must provide source code to binary recipients (customers), not the general public
- Recipients can redistribute your source and binaries freely
- In practice: once one customer has the source, it can become public

---

## Current State (2026-01-30)

### What Works
- Core emulator loop at 30 FPS
- OS v2.3 (ETC) and v3.1 (Eyesy) mode compatibility
- Meta-modes like Randomizer (dynamically load and execute other modes)
- Audio input via sounddevice (microphone, virtual devices like Loopback/BlackHole)
  - Exponential gain curve (200% = 4x actual) matches hardware sensitivity
- Keyboard controls with comprehensive shortcuts
- **MIDI controller support** - tested with Akai LPK25 and LPD8
  - OS-specific CC mappings (v2: CC 21-25, v3: CC 20-24)
  - Configurable CC assignments via Controllers > MIDI CC Settings
  - **MIDI Program Change** - Scene recall via PC messages (v2: implicit only, v3: implicit + explicit mapping)
- Native macOS menu bar (Qt-based)
- **Install All Official Modes** - One-click install of official C&G firmware modes (File > Install All Official Modes)
  - Uses `git clone` for bulk downloads (no GitHub API rate limiting)
  - Gets all files including images, fonts, and subdirectories
  - Empty state prompt guides first-time users when no modes are loaded
- Mode browser and GitHub downloader for official C&G modes (including subdirectories)
- Patchstorage browser for community-contributed modes (auto-detects OS version)
- Settings persistence to `~/Library/Application Support/Pysey/config.json`
  - Knob positions, window size, MIDI device/channel, trigger source, Link status
- Ableton Link tempo sync
- Python 2 to Python 3 automatic conversion for official v2 modes
- OSD overlay (Tab key) with MIDI device, knob values, and MIDI note visualization
- Help overlay (? key) with keyboard shortcuts reference
- Recent Grabs viewer with selection, deletion, and drag-to-Finder support
- **Hardware connection** - Push scenes and modes to real EYESY hardware via SSH
  - **Non-destructive v3 push** - Append, Merge, or Replace modes for scene pushing
  - **Non-destructive palette push** - Custom palettes automatically synced when pushing scenes
- **Hardware import** - Import scenes and modes from hardware with smart reconciliation
- **Mode Registry** - Tracks mode sources and fingerprints for deduplication
- **Scene editing** - Edit knob values and persist toggle for saved scenes
- **User knob priority** - User adjustments override mode-set knob values (matches hardware)
- **Color Palettes (v3)** - 12 built-in cosine wave palettes, fg/bg palette selection
- **Palette Editor (v3)** - Visual tool for creating custom palettes (Cmd+Shift+P)
- **Palette Manager (v3)** - Manage palette collection: add, rename, delete, import/export (Cmd+Shift+M)
- **Stereo Audio (v3)** - Separate left/right channels (`audio_in`, `audio_in_r`), stereo input meters in OSD
- **Video Resolution** - 5 configurable resolutions (both OS versions). Window aspect ratio adapts automatically (16:9, 4:3, 3:2).
- **Video Output** - Multiple output methods (mutually exclusive, one at a time)
  - **Syphon** - GPU texture sharing for VJ apps (EBOsuite, Resolume, VDMX, MadMapper)
  - **NDI** - Network video for OBS, Resolume, broadcast hardware (requires `cyndilib`)
  - **OBS Virtual Camera** - Appears as "OBS Virtual Camera" in Zoom, Teams, Meet, FaceTime, Discord (requires `pyvirtualcam` + OBS 30+). Shared resource: only one app can write to it at a time. Disabling in Pysey releases it back to OBS.
  - Menu: View > Video Output > Disabled / Syphon (Pysey) / NDI (Pysey) / OBS Virtual Camera (Pysey)

### What's Partially Working
- Push 3 / Move mappings (implemented but untested)
- Ableton Link tempo sync (fully implemented, bundled)

### Hardware Connection Status
- **v2 hardware** - Fully working (SSH enabled by default on device)
- **v3 hardware** - Fully working after enabling SSH (see docs/hardware-connection.md)
  - Tested: connection, list modes (103 found), backup scenes/modes
  - Note: v3 uses `/sdcard/Modes/` not `/sdcard/Modes/Python/`

### Known Issues
- User config may have stale `modes_path` pointing to old compiled app location

### Removed Features
- **Custom OS** - Removed from menus (was stubbed only, not functional). File `os_layer/os_custom.py` deleted in cleanup session. Will revisit after v2/v3 are solid.
- **MouseController** - Removed from ControllerManager initialization. UI was already removed; controller was unreachable. File `controllers/mouse.py` retained but not imported.

### API Gaps vs. Real EYESY Hardware (Resolved 2026-02)

All documented API gaps have been resolved. Properties now match real EYESY hardware behavior.

| Property | OS | Status | Implementation |
|----------|----|--------|----------------|
| `midi_clk` | v2/v3 | **Fixed** | v2: changed from `bool` to `int`, added `midi_clk_tick()`. v3: fixed wrap (1-24). Both increment on MIDI Clock (0xF8). |
| `midi_notes` | v2/v3 | **Fixed** | `list[128]` of bools, updated on note_on/note_off in OS layer |
| `audio_peak` | v2/v3 | **Fixed** | Computed in `update_audio()`. v2: normalized from int16. v3: direct from float buffer. |
| `audio_peak_r` | v3 | **Fixed** | Right channel peak, computed alongside `audio_peak` |
| `lastgrab` | v2/v3 | **Fixed** | `surface.copy()` on S key (screenshot). Stored as pygame.Surface. |
| `lastgrab_thumb` | v2 | **Fixed** | 128x72 thumbnail via `pygame.transform.smoothscale()` |

**MIDI system real-time messages (resolved):**

| MIDI Message | Status | Implementation |
|-------------|--------|----------------|
| Clock (0xF8) | **Fixed** | Increments `midi_clk` 1-24. Fires trigger every 24 ticks (quarter) or 12 ticks (eighth) when MIDI transport playing + trigger_source is `midi_clock_quarter` or `midi_clock_eighth`. |
| Start (0xFA) | **Fixed** | Sets transport playing, resets `midi_clk` to 0 and beat counter |
| Stop (0xFC) | **Fixed** | Sets transport stopped, clock-based triggers cease |
| Continue (0xFB) | **Fixed** | Resumes transport without resetting clock |

**Note:** `audio_peak` exists on both v2 and v3 (originally documented as v3-only, corrected after verifying EYESY API docs).

---

## Mode Folder Structure

The emulator expects modes organized by OS version:

```
modes/
├── V2/                      # OS v2.3 modes (ETC API)
│   ├── S - Mode Name/       # Scope/Sound-reactive modes
│   │   └── main.py
│   └── T - Mode Name/       # Texture/Trail modes
│       └── main.py
├── V3/                      # OS v3.1 modes (Eyesy API)
│   ├── S - Mode Name/
│   │   └── main.py
│   └── T - Mode Name/
│       └── main.py
├── Custom/                  # User custom modes (scanned separately)
│   ├── V2/
│   └── V3/
└── Scenes/                  # Setlists (one folder per band/project)
    ├── Band A/
    │   ├── scenes.json      # All scene data
    │   └── scene_001.jpg    # 320x240 thumbnails
    └── Band B/
        └── scenes.json
```

### Mode Naming Convention (Critter & Guitari Standard)
- `S - ` prefix: Scope/Sound-reactive modes
- `T - ` prefix: Texture/Trail/Time-based modes
- `U - ` prefix: Utility modes (v3 only)
- Example: `S - Audio Waveform`, `T - Ball of Mirrors`

**Important:** The GitHub downloader filters for modes starting with `S -` or `T -`. Local mode loading accepts any folder with `main.py`.

### Modes and auto_clear

Some modes (like `S - Color Bars`) set `eyesy.auto_clear = False` to enable persistence/trail effects. The emulator resets `auto_clear` to match the UI persist state (P key) before each mode's `setup()`, so one mode's setting doesn't affect others.

**If writing modes that use auto_clear:**
- Set it in `setup()` or `draw()` as needed
- The emulator will reset it when switching to another mode
- Use knobs to let users control persistence (see Color Bars for example)

---

## Hardware Connection

Connect to real EYESY hardware to push scenes and modes directly from the emulator.

### Menu: Hardware

The Hardware menu is flat — all actions target the currently loaded OS version. A disabled "Target: EYESY OS vX.X" label at the top shows which hardware is being targeted.

| Menu Item | Description |
|-----------|-------------|
| Target: EYESY OS vX.X | Disabled label showing current target (updates on OS switch) |
| Connection Settings... | Configure host, username, password |
| Test Connection | Verify connectivity and list modes on device |
| Push Scenes to Hardware | Upload scenes to device |
| Push Scenes + Modes to Hardware | Upload scenes and any missing modes |
| Backup Scenes from Hardware | Download scenes from device |
| Backup Scenes + Modes from Hardware | Download scenes and all mode folders |
| Import Scenes from Hardware... | Import scenes only (warns about missing modes) |
| Import Scenes + Modes from Hardware... | Full import with mode reconciliation wizard |
| Open Web Interface | Open device web interface in browser |
| Sync Mode Database... | Sync mode hashes from GitHub and Patchstorage |

### Credentials

Stored in `~/Library/Application Support/Pysey/config.json`:
```json
{
    "hardware": {
        "v2": {
            "host": "eyesy.local",
            "username": "music",
            "password": "music"
        }
    }
}
```

Default EYESY credentials: `music` / `music`

### v2 vs v3 Differences

| Aspect | v2 | v3 |
|--------|----|----|
| SSH | Enabled by default | **Disabled by default** (must enable manually) |
| Hostname | `eyesy.local` (mDNS) | IP address only (from WiFi menu) |
| Modes path | `/sdcard/Modes/Python/` | `/sdcard/Modes/` (no Python subfolder) |
| Scenes storage | `/sdcard/Scenes.csv` | `/sdcard/Scenes/` folder |
| Scene format | CSV (Mode,K1,K2,K3,K4,K5,Persist) | JSON per scene folder |
| Implementation | Complete | Basic (connection + test working) |

**Important:** v3 connection failure shows SSH enablement instructions. See `docs/hardware-connection.md`.

### Files

- `hardware/base.py` - Abstract base class for connections
- `hardware/v2_connection.py` - v2 SSH/SFTP implementation via Paramiko
- `hardware/v3_connection.py` - v3 SSH/SFTP implementation (different modes path)

---

## Hardware Import (New)

Import scenes and modes from EYESY v2.3 hardware into the emulator with intelligent mode reconciliation.

### Menu Items

| Menu Item | Description |
|-----------|-------------|
| Import Scenes from Hardware... | Import scenes only (warns about missing modes) |
| Import Scenes + Modes from Hardware... | Full import with mode reconciliation wizard |

### Mode Reconciliation

When importing modes, the system compares content fingerprints (SHA256 of main.py) to determine:

| Status | Color | Meaning | Action |
|--------|-------|---------|--------|
| **Official** | Green | Matches fingerprint of downloaded official mode | Skip (already have it) |
| **Modified** | Orange | Same name as official, different fingerprint | Import to Custom/V2 |
| **Custom** | Blue | Not found in any official source | Import to Custom/V2 |
| **Conflict** | Red | Local Custom/V2 already has this name | Ask user |
| **Identical** | Gray | Exactly matches local mode | Skip (already have it) |

### Import Workflow

1. Connect to hardware via SSH
2. Download Scenes.csv and scan all modes
3. Compute fingerprints and compare against registry
4. Show selection list with status badges
5. User selects which modes to import
6. Download selected modes to appropriate locations
7. Create setlist in Scene Manager

### Files

- `ui/hardware_import_dialog.py` - Import wizard dialog
- `core/mode_registry.py` - Mode source tracking

---

## Mode Registry

Tracks mode sources and content fingerprints for smart reconciliation.

### Purpose

- Detect if hardware mode matches official version (same fingerprint)
- Track which modes came from GitHub vs Patchstorage vs hardware
- Enable "is this downloaded?" detection without re-downloading
- Recognize official C&G modes during hardware import (even if not downloaded locally)

### Storage

- **User registry**: `~/Library/Application Support/Pysey/mode_registry.json`
- **Bundled DB**: `assets/official_modes_db.json` (173 official C&G mode hashes, shipped with app)

### Data Model

```python
ModeEntry:
    name: str           # "S - Circle Grid"
    source: str         # "cg-github", "patchstorage", "hardware", "local", "custom"
    source_id: str      # GitHub path or Patchstorage ID
    os_version: str     # "v2" or "v3"
    content_hash: str   # SHA256 fingerprint of main.py
    local_path: str     # "V2/S - Circle Grid" or None (reference only)
    registered_at: str  # ISO timestamp
```

### Source Types

| Source | Meaning |
|--------|---------|
| `cg-github` | Critter & Guitari official GitHub repos |
| `patchstorage` | Downloaded from Patchstorage.com |
| `hardware` | Imported from EYESY hardware |
| `local` | Local mode in V2/ or V3/ folders |
| `custom` | Local mode in Custom/V2/ or Custom/V3/ |

### Bundled Official Database

The app ships with pre-computed SHA256 hashes for all 173 official C&G modes (65 v2 + 108 v3). This enables recognizing official modes during hardware import even if they haven't been downloaded locally.

**Location:** `assets/official_modes_db.json` (included in app bundle)

**Loading order:**
1. On startup, `ModeRegistry` loads the bundled DB first
2. Bundled entries have `local_path: null` (reference-only, not downloaded)
3. User's registry from Application Support is loaded next
4. User entries (with `local_path` set) represent actually downloaded modes

**Why this matters for distribution:**
- New users can import from EYESY hardware immediately
- Hardware import recognizes official C&G modes without downloading them first
- Modified modes on hardware are correctly identified (same name, different hash)

**Regenerate bundled database:**
```bash
python scripts/generate_official_db.py
```

**Sync from sources (in app):**
Menu: Hardware > Sync Mode Database...

**When to regenerate:** Before releases, if Critter & Guitari updates their official modes on GitHub.

### Filesystem Sync

The registry automatically syncs with the filesystem to detect new local modes:
- On app startup
- On Cmd+R (Refresh Modes)
- Before hardware import dialogs

Stale entries (modes that no longer exist locally) are automatically removed.

### Integration

- **GitHub browser**: Registers modes after download with `source="cg-github"`
- **Patchstorage browser**: Registers modes after download with `source="patchstorage"`
- **Hardware import**: Compares against registry to detect official/modified/custom
- **Startup**: Loads bundled DB, syncs with filesystem

---

## Knob Behavior (Hardware-Accurate)

The emulator implements hardware-matching knob behavior where user input always takes priority.

### On Real EYESY Hardware
- Modes can only **READ** knob values (`etc.knob1`, `eyesy.knob2`, etc.)
- Modes **CANNOT WRITE** to knobs - writes are ignored
- Physical knob turns always override any software state
- When you adjust a knob, your value persists until you change it again

### Emulator Implementation
- User knob values tracked in `_user_knobs[]` (separate from OS layer)
- At each frame start, user values are applied to OS before mode draws
- Modes can still read knobs normally
- If a mode writes to knobs (like Randomizer does temporarily), those writes only affect the current frame
- Next frame, user values get reapplied

### Why This Matters
Meta-modes like **Randomizer** temporarily modify knob values to pass to child modes. Without user priority:
- Randomizer would overwrite your adjustments every frame
- You couldn't "lock in" knob settings while using Randomizer

With user priority:
- Adjust knobs to your preferred values
- Randomizer's temporary writes don't persist
- Your settings stay stable across mode transitions

### Input Sources That Set User Knobs
| Source | How |
|--------|-----|
| Keyboard | Press 1-5 to select, arrows to adjust |
| OSD | Drag knob bars with mouse |
| MIDI | CC 21-25 messages |
| Scene load | All 5 knobs set from scene data |

---

## Scene System

**Scenes** store complete visual state (mode + knobs + persist + palette). A **Setlist** is an ordered list of scenes, typically one per band or project.

### Scene Data Model
```python
Scene:
    id: str              # e.g., "scene_001"
    mode: str            # Mode folder name ("S - Circle Grid")
    mode_path: str       # Relative path ("V3/S - Circle Grid")
    knob1-5: float       # 0.0 to 1.0
    persist: bool        # True = trails on (auto_clear=False)
    bg_palette: int      # v3 only
    fg_palette: int      # v3 only
    notes: str           # Optional user notes
```

### Storage Format
```
modes/Scenes/
├── Band A/
│   ├── scenes.json      # All scene data
│   ├── scene_001.jpg    # 320x240 thumbnails
│   └── scene_002.jpg
└── Band B/
    └── scenes.json
```

### Key Behaviors

| Action | Behavior |
|--------|----------|
| **Load scene** | Fully restores: switches mode, sets all 5 knobs, sets persist state, sets palette (v3) |
| **Save scene** | Captures current mode + all knobs + persist + palette |
| **Navigate (`[` / `]`)** | Cycles through scenes in active setlist, each scene fully loads |

### Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `[` | Previous scene in active setlist |
| `]` | Next scene in active setlist |
| `Shift+S` | Save current state as new scene (appends to active setlist) |
| `Shift+D` | Delete current scene from active setlist |

**Hardware-matching behavior:** Scene save appends to the list (like the floppy disk button on hardware), and delete removes the current scene. Navigation with `[` and `]` cycles through scenes sequentially.

### Export/Import

| Format | Description |
|--------|-------------|
| **v2 CSV** | `Scenes.csv` - no header, each row: `Mode,K1,K2,K3,K4,K5,Persist` |
| **v3 Folder** | `scene-NNNN/scene.json` + optional `scene.jpg` thumbnail |

**Menu access:** Scenes > Export/Import options

**File:** `core/scene_export.py` contains all import/export functions.

### v2/v3 Mode Separation

Setlists and scenes are labeled with their OS version to prevent accidentally mixing v2 modes into v3 setlists (or vice versa) when exporting to hardware.

**Visual Labels:**
- Setlists show OS badge: `Band A [v3] - 5 scenes`
- Each scene shows OS badge next to mode name: `S - Circle Grid [v3]`
- Color coding matches GitHub/Patchstorage browsers:
  - v2 = sea green (`#2e8b57`)
  - v3 = royal blue (`#4169e1`)

**Validation:**
- When adding a scene with OS mismatch (e.g., v2 mode to v3 setlist), a warning dialog appears
- Warning explains that exported scenes won't find the mode on hardware
- User can choose "Cancel" (safe) or "Yes" (add anyway)

**Disabling Warnings:**
- Menu: **Scenes > Warn on Version Mismatch** (toggle)
- For software-only users who don't plan to export to hardware
- Setting persists across sessions

**Note:** Even with warnings disabled, scenes still show their correct OS version label. A v2 mode added to a v3 setlist will display `[v2]` on that scene.

---

## Menu Structure (7 top-level menus)

```
File
├── Open Modes Folder...              Cmd+O
├── Set Modes Folder...
├── ─────────────────────
├── Browse Official Modes...          Cmd+D
├── Browse Patchstorage...            Cmd+Shift+D
├── ─────────────────────
├── Install All Official Modes...
├── ─────────────────────
├── Reload Current Mode               Cmd+R
├── ─────────────────────
├── Save Screenshot                   Cmd+Shift+S
├── View Recent Grabs...              Cmd+G
└── Open Grabs Folder...

Audio
├── Input Device                    >
├── Test Signal                     >
├── ─────────────────────
└── Audio Settings...                 Cmd+I

View
├── OS Version                      > EYESY OS v3.1 / v2.3
├── ─────────────────────
├── Toggle OSD Overlay (Tab)
├── Mode Manager...                   Cmd+B
├── ─────────────────────
├── Persist (Trails)                  P
├── ─────────────────────
├── Color Palette                   > (v3 only)
├── Palette Editor...                 Cmd+Shift+P (v3 only)
├── Palette Manager...                Cmd+Shift+M (v3 only)
├── ─────────────────────
├── Video Resolution                >
└── Video Output                    > Disabled / Syphon (Pysey) / NDI (Pysey) / OBS Virtual Camera (Pysey)

Controllers
├── MIDI Device                     >
├── MIDI Channel                    >
├── ─────────────────────
├── Trigger Source                  > Audio, LINK Quarter/Eighth, MIDI Clock Quarter/Eighth, MIDI Notes
├── ─────────────────────
├── Enable Ableton Link              (checkable)
├── ─────────────────────
└── MIDI CC Settings...

Scenes
├── Manage Scenes...                  Cmd+L
├── ─────────────────────
├── Active Setlist                  >
├── ─────────────────────
├── Save Current as Scene
├── ─────────────────────
├── MIDI PC Mapping...                Cmd+Shift+N (v3 only)
├── ─────────────────────
└── Warn on Version Mismatch         (checkable)

Hardware
├── Target: EYESY OS vX.X            (disabled label, updates on OS switch)
├── ─────────────────────
├── Connection Settings...
├── Test Connection
├── ─────────────────────
├── Push Scenes to Hardware
├── Push Scenes + Modes to Hardware
├── ─────────────────────
├── Backup Scenes from Hardware
├── Backup Scenes + Modes from Hardware
├── ─────────────────────
├── Import Scenes from Hardware...
├── Import Scenes + Modes from Hardware...
├── ─────────────────────
├── Open Web Interface
├── ─────────────────────
└── Sync Mode Database...

Help
├── About Pysey                       (in macOS app menu)
└── Keyboard Shortcuts (?)
```

---

## Architecture

### Entry Point Flow (main_qt.py)
```
main_qt.py
    ├── Parse CLI args (--audio-device, --os, --test-signal, etc.)
    ├── Load settings from user config or fallback to bundled
    ├── Validate modes_path has V2/V3 structure (falls back if invalid)
    ├── Create QtEmulator
    │   ├── ModeLoader (scans modes/V2 or modes/V3)
    │   ├── AudioManager (ring buffer, sources)
    │   └── ControllerManager
    └── Run Qt event loop with 30 FPS timer
```

### Key Components
| Component | File | Purpose |
|-----------|------|---------|
| Qt Window | `ui/qt_window.py` | Main window, menus, keyboard handling |
| Pygame Widget | `ui/qt_window.py:30-98` | Resizable display, aspect ratio matches video resolution |
| Mode Loader | `core/mode_loader.py` | Dynamic Python module loading |
| OS v2.3 | `os_layer/os_v2.py` | ETC class (mono audio, `audio_trig`) |
| OS v3.1 | `os_layer/os_v3.py` | Eyesy class (stereo, `trig`, palettes) |
| Audio | `audio/manager.py` | Coordinates sources, ring buffer |
| Ring Buffer | `audio/ring_buffer.py` | Lock-free SPSC queue (real-time safe) |
| Settings | `config/settings.py` | JSON config with dot-notation access |

### Display Constants
| Constant | Value | Location |
|----------|-------|----------|
| Native resolution | 1280x720 | `PygameWidget.NATIVE_WIDTH/HEIGHT` |
| Aspect ratio | Matches video resolution (16:9, 4:3, 3:2) | `_update_macos_aspect_ratio()` |
| Frame rate | 30 FPS | `EYESY_FPS` in `config/settings.py` |
| Minimum window | 640 x (640/aspect) + 30 | `_apply_resolution_to_window()` |

### Data Flow
```
Audio Thread (sounddevice callback)
    ↓ write (100 samples)
Lock-free Ring Buffer
    ↓ read (main thread, 30 FPS)
AudioManager.get_samples()
    ↓
OS.update_audio(samples)
    ↓
mode.draw(eyesy)  ← Mode reads eyesy.audio_in, eyesy.knob1-5
    ↓
pygame.draw.* → eyesy.screen
    ↓
Qt paints pygame surface to window
```

### Render Loop Order (important for OSD)
```
1. pre_draw()         - Clears screen if auto_clear=True
2. mode.setup()       - Once per mode load (auto_clear reset beforehand)
3. mode.draw()        - Every frame (may set auto_clear)
4. post_draw()        - Cleanup
5. OSD render         - If visible: solid black bg + text
                      - If just hidden: clear OSD area
6. update_display()   - Blit to Qt window
```

**Key insight:** OSD renders AFTER mode.draw() but modes with `auto_clear=False` can cause previous OSD frames to linger. Solution: OSD uses opaque background and clears its area when hidden.

### Mode Compatibility Layer (Critical)

Modes written for real EYESY hardware expect specific Python types from the API. The emulator must match these types exactly or modes crash with subtle type errors.

**`audio_in` must return Python lists, NOT numpy arrays:**

On real EYESY hardware, `audio_in` is a Python list populated from `ctypes.c_float` shared memory. Arithmetic with `list[i]` produces Python `float`. The emulator stores audio internally as `numpy.float32` arrays (efficient for peak computation), but the `audio_in` property MUST call `.tolist()` to convert to a Python list before returning to modes.

**Why:** `pygame.draw.*` functions (pygame 2.6+) reject `numpy.float32` values in coordinate arguments. They accept Python `float` (float64) and `numpy.float64`, but NOT `numpy.float32`. When modes do `etc.audio_in[i] / 90` and pass the result as a coordinate, `numpy.float32 / int` produces `numpy.float32` which pygame rejects with `TypeError: invalid end_pos argument`.

**Affected files:**
- `os_layer/os_v2.py` — `audio_in` property returns `self._audio_in.tolist()`
- `os_layer/os_v3.py` — `audio_in` and `audio_in_r` properties return `.tolist()`
- `os_layer/base.py` — Internal `_audio_in` stays as `numpy.float32` (used for peak computation)

**Other compatibility layers:**
- `core/mode_loader.py:patch_pygame_gfxdraw()` — Wraps gfxdraw functions to auto-convert float→int (Python 3 `/` division)
- `core/mode_loader.py` — Injects Python 2 builtins (`unichr`, `xrange`, `long`) into mode namespace

**When writing new modes for the emulator:** Do NOT use numpy operations on `audio_in` (e.g., `abs(audio_in)`, `np.array(audio_in).mean()`). Use list comprehensions instead: `sum(abs(s) for s in audio_in) / len(audio_in)`. This ensures compatibility with both the emulator and real hardware.

### Audio Trigger (Hardware-Matching)

The audio trigger matches real EYESY v3 hardware behavior: simple threshold check each frame, no debounce.

**Hardware behavior** (from EYESY_OS source `main.py:268`):
```python
if (eyesy.audio_peak > 20000 or eyesy.audio_peak_r > 20000): eyesy.trig = True
```
Then `clear_flags()` resets `trig = False` after each frame. No cooldown, no hysteresis.

**Emulator implementation** (`audio/manager.py:_update_trigger()`):
- Each frame: if `peak > threshold`, set `trigger = True`
- After mode draws: `reset_trigger()` sets it back to `False`
- Max trigger rate: 30/s (every frame if above threshold)

---

## Installed Modes (User Collection)

Modes in `~/Documents/Pysey Modes/` (the active modes directory). The repo's `modes/` is only used in dev mode. Users install official C&G modes via File > Install Stock Modes.

Sources are tracked in `~/Library/Application Support/Pysey/mode_registry.json`.

### V2 Modes

| Mode | Source | Author/Notes |
|------|--------|-------|
| Randumbizer LFO SWEEP O+-TR | Custom (Martin) | Meta-mode; from eyesy-modes-exploration repo |
| Randumbizer VCR O+-TR | Custom (Martin) | Meta-mode with VCR overlay; from eyesy-modes-exploration repo |
| S - Arcway Black | C&G Official / Hardware | Stock v2 mode |
| S - Audio Waveform | Custom (Martin) | Emulator test/example mode |
| S - Binary Star | C&G Official | Stock v2 mode |
| S - Bouncing Bars LFO | Patchstorage #165388 | |
| S - Chladni Resonance | Custom (Martin) | Physics-based Chladni patterns |
| S - Connected Scope | Patchstorage #165395 | |
| S - Gradient Vortex | Patchstorage #165404 | |
| S - Horizontal + 2xLFO Trails | Patchstorage #179464 | |
| S - Horizontal + LFO Trails | Patchstorage #179461 | |
| S - Lissajous Weaver | Custom (Martin) | Harmonic Lissajous curves |
| S - Strange Attractor | Custom (Martin) | Strange attractor visualization |
| T - Branded Backdrop | Custom (Martin) | Text + logo overlay template |
| T - Flow Field Drift | Custom (Martin) | Particle flow fields |
| T - Fonts Grid | Patchstorage #167658 | |
| T - Reaction Diffusion | Custom (Martin) | Reaction-diffusion pattern |
| T - SMPTE Standby | Custom (Martin) | Pre-show test pattern |
| T - Words | Custom | Text-based mode with fonts |
| T- Trigon Traveller | C&G Official / Hardware | Stock v2 mode (folder has typo "T-" not "T -") |

### V3 Modes

| Mode | Source | Author/Notes |
|------|--------|-------|
| AudioSpiralScope | Patchstorage #190889 | By TRC |
| C4MOUFL4G3 | Patchstorage #186961 | By TRC; Perlin noise camo with custom palettes |
| ColorThing | Patchstorage #191004 | By TRC |
| MetaBlobs | Hardware import | |
| OscilloFlow | Patchstorage #190907 | By TRC |
| S - AA Selector | C&G GitHub | Official stock v3 mode |
| S - Amp Color | C&G GitHub | Official stock v3 mode |
| S - Audio Waveform | Custom (Martin) | Emulator test/example mode |
| S - Circle Grid | Custom (Martin) | Emulator test mode |
| S - Cymbal Cymatics | Custom (Martin) | Stereo cymatic plate patterns |
| S - Dual Attractor Garden | Custom (Martin) | Stereo strange attractors |
| S - Stereo Interference | Custom (Martin) | Stereo interference patterns |
| S - Whitney Fans | Custom (Wavefiler) | wavefiler.bandcamp.com; cross-version compatible |
| T - Barnsley Fern | Custom (Martin) | IFS fractal fern growth |
| T - Living Voronoi | Custom (Martin) | Voronoi mosaic visualization |
| T - Trigon Traveller | C&G GitHub | Official stock v3 mode |

**Official C&G modes:** Users install the full collection (65 v2 + 108 v3) via File > Install Stock Modes. These are cloned from GitHub, not bundled in the repo.

---

## Ableton Link

### Overview

Ableton Link tempo sync is fully implemented and bundled with the application. Gracefully degrades if aalink fails to load.

### Key Files

| File | Purpose | Key Lines |
|------|---------|-----------|
| `sync/link_manager.py` | Core LinkManager class, LinkState dataclass | 67-89 (init), 175-220 (update), 328-366 (properties) |
| `sync/__init__.py` | Exports LinkManager, LINK_AVAILABLE flag | |
| `ui/qt_window.py` | Menu item, toggle, frame update, OSD display, beat triggering | 3714-3718 (menu), 5100-5139 (toggle), 5433-5451 (frame update), 5840-5855 (OSD) |
| `config/settings.py` | `link_enabled` setting (default: false) | 32, 262-268 |

### Features Implemented

| Feature | Status |
|---------|--------|
| Tempo sync (read session BPM) | Done |
| Beat position tracking | Done |
| Phase info (0-1 within beat) | Done |
| Bar phase (0-1 within quantum) | Done |
| Peer count monitoring | Done |
| Transport control (start/stop) | Done |
| Beat-triggered visuals | Done — fires `trigger = True` once per integer beat change |
| Tempo/peers/start-stop callbacks | Implemented in LinkManager but not wired to UI |

### Menu Path

**Controllers > Enable Ableton Link** (checkable menu item)

### Settings Persistence

Stored in config.json under `controller.link_enabled`. Auto-restores on startup (`qt_window.py:6085-6089`).

### Dependency Handling

`aalink` is imported with try/except in `sync/link_manager.py:25-31`. If it fails to load:
- `LINK_AVAILABLE = False`
- Menu item shows informational dialog
- No errors or crashes

### Troubleshooting

If Link shows 0 peers after a fresh install, the fix is: **System Settings > Privacy & Security > Local Network** — toggle Pysey off then back on to reset the cached permission.

---

## Settings

**User config location:** `~/Library/Application Support/Pysey/config.json`

```json
{
    "os_version": "v3",           // "v2" or "v3"
    "modes_path": "/path/to/modes",
    "audio": {
        "device": "Loopback Audio",
        "gain": 1.0,
        "trigger_threshold": 0.1
    },
    "display": {
        "width": 1280,            // Window size persists across restarts
        "height": 720
    },
    "controller": {
        "midi_device": "LPK25",   // Auto-reconnects on startup
        "midi_channel": -1,       // -1 = omni (all channels), 0-15 = specific
        "trigger_source": "audio", // "audio", "link_quarter", "link_eighth", "midi_clock_quarter", "midi_clock_eighth", "midi_notes"
        "link_enabled": false
    },
    "knobs": {
        "knob1": 0.5, ...
    }
}
```

**Startup validation:** If saved `modes_path` doesn't have V2/V3 subfolders, falls back to bundled modes.

**Startup restoration:** MIDI device auto-connects, MIDI channel is set, Link is re-enabled if it was on.

---

## Recent Changes (Session 2026-02-11) - color_picker_bg Hardware-Matching Fix

### Background Color Formula Fix (Critical)

Fixed `color_picker_bg` in both v2 and v3 OS layers to match real EYESY hardware behavior.

**Problem:** The emulator used `colorsys.hsv_to_rgb(h, 0.8, 0.3)` — a simple hue sweep at fixed 30% brightness. This meant background color could never reach true black or white, contradicting the live performance convention where performers depend on K5=0% producing black.

**Root cause:** The original emulator implementation was a simplified approximation. The real C&G hardware (confirmed from `ETC_Mother/etc_system.py` for v2, `EYESY_OS/engines/python/eyesy.py` for v3) uses a cosine-wave formula:

```python
r = (1 - (cos(val * 3 * pi) * 0.5 + 0.5)) * val
g = (1 - (cos(val * 7 * pi) * 0.5 + 0.5)) * val
b = (1 - (cos(val * 11 * pi) * 0.5 + 0.5)) * val
```

The `* val` multiplier means brightness scales with knob position:
- **K5 = 0.0 → BLACK** (0, 0, 0) — all channels multiplied by 0
- **K5 = 1.0 → WHITE** (255, 255, 255) — cosines resolve, channels = 1.0
- Mid-range → colorful hues that brighten toward 100%

**Files modified:**

| File | Changes |
|------|---------|
| `os_layer/os_v2.py` | Replaced `import colorsys` with `import math`; replaced HSV formula with cosine formula in `color_picker_bg()` |
| `os_layer/os_v3.py` | Replaced HSV formula with cosine formula in `_color_picker_bg_original()` |
| `docs/color-palettes.md` | Updated v2 vs v3 comparison table; added background color formula section |
| `docs/EYESY_OS_RESEARCH.md` | Fixed v3 `color_picker_bg` description |
| `README.md` | Added K5 convention note to mode template |

**Verified:** All v2 modes pass (26/26), all v3 modes pass (16/18, 2 pre-existing Randumbizer failures).

---

## Recent Changes (Session 2026-02-07) - Video Output Testing, NDI Fix, Adaptive Window Aspect Ratio

### Video Output Documentation & Menu Rename

Tested all three video output methods (Syphon, NDI, OBS Virtual Camera). Documented behavior in README.md, docs/beta-readme.md, and CLAUDE.md. Renamed "Virtual Camera" menu item to "OBS Virtual Camera (Pysey)" to reduce user confusion — the device always appears as "OBS Virtual Camera" in receiving apps regardless of which app writes to it.

### NDI Orientation Fix

Fixed NDI output being upside down and mirrored. Root cause: `np.flipud(rgb)` was copied from Syphon code path. Syphon uses Metal (bottom-left origin, needs vertical flip). NDI uses top-left origin (same as pygame, no flip needed). Removed the `flipud` call.

### Adaptive Window Aspect Ratio

Window aspect ratio now adapts when changing Video Resolution. Previously hardcoded to 16:9; non-16:9 resolutions (640x480, 720x480, 800x600) caused content clipping.

**Design:** Video Resolution changes window shape only — internal rendering surfaces stay at 1280x720. `paintEvent` scales content to fill the window. `xres`/`yres` updated in OS layer for modes that read them.

**Implementation:**
- `_update_macos_aspect_ratio(width, height)` — parameterized version of old `_setup_macos_aspect_ratio()`, uses `math.gcd` to compute clean ratio, caches NSWindow reference
- `_apply_resolution_to_window(width, height)` — updates minimum sizes, aspect ratio constraint, and resizes window (clamped to screen bounds)
- `_select_resolution()` — no longer recreates pygame surfaces, only updates OS layer and window
- `showEvent()` — reads saved resolution index for correct aspect ratio on startup
- Minimum sizes adapt: 640xN where N = 640/aspect_ratio (e.g., 640x480 for 4:3, 640x390 for 16:9)

**Files modified:**
| File | Changes |
|------|---------|
| `ui/qt_window.py` | Menu rename, NDI fix, aspect ratio system (`_update_macos_aspect_ratio`, `_apply_resolution_to_window`, revised `_select_resolution`, `showEvent`) |
| `README.md` | Video Output section (Syphon, NDI, OBS Virtual Camera) |
| `docs/beta-readme.md` | Video Output section with comparison table |
| `CLAUDE.md` | Updated references throughout (system requirements, menu, specs, resolution docs) |

---

## Recent Changes (Session 2026-02-06) - Universal2 Build, Audio Trigger Fix, Mode Compatibility, Trigger Sources, Menu UX

### Universal2 Build (Python 3.12)

Upgraded from ARM64-only (Python 3.9) to universal2 (Python 3.12). App now runs natively on both Apple Silicon and Intel Macs. See `docs/building.md` for full build instructions.

**Key changes:**
- New venv with python.org universal2 Python 3.12
- Packages fused via `delocate-merge`: pygame, numpy, python-rtmidi, aalink, PyQt6-Qt6, cffi
- Added `certifi` to venv + `SSL_CERT_FILE` env var in `main_qt.py` (python.org Python uses its own OpenSSL, not macOS keychain — without this, HTTPS fails in packaged app)
- Added `'setuptools'` to excludes in `setup.py` (fixes py2app build conflict)
- App bundle: ~660MB universal2

### Audio Trigger (Hardware-Matching)

Replaced broken hysteresis-based trigger with hardware-matching behavior.

**Old (broken):** Level-based hysteresis required audio to drop to `threshold * 0.5` to re-arm. With continuous music, the level never dropped low enough — trigger fired once then got permanently stuck.

**New (matches hardware):** Simple threshold check each frame. If `peak > threshold`, fire. Reset after frame. No cooldown, no hysteresis. Max 30 triggers/s.

**Files:** `audio/manager.py` — `_update_trigger()` simplified, removed `TRIGGER_COOLDOWN_FRAMES` and `_trigger_cooldown` state.

### numpy.float32 / pygame 2.6 Incompatibility (Critical Fix)

**Problem:** `pygame.draw.*` functions in pygame 2.6+ reject `numpy.float32` values in coordinates. Stock EYESY modes do arithmetic with `audio_in[i]` (e.g., `etc.audio_in[i] / 90`) and pass results as draw coordinates. When `audio_in` returned a numpy array, these operations produced `numpy.float32` which pygame rejected with `TypeError: invalid end_pos argument`.

**Root cause:** On numpy 1.x (old venv), arithmetic sometimes promoted to float64. On numpy 2.x, `float32` arithmetic stays `float32`.

**Fix:** Changed `audio_in` property to return `self._audio_in.tolist()` (Python list of float). Matches real EYESY hardware (Python list from ctypes shared memory). Internal numpy buffer preserved for peak computation.

**Tested:** All 35 installed modes pass (20 V2 + 15 V3).

**Files modified:**
- `os_layer/os_v2.py` — `audio_in` returns `.tolist()`
- `os_layer/os_v3.py` — `audio_in` and `audio_in_r` return `.tolist()`
- `modes/V3/S - Circle Grid/main.py` — Fixed `abs(audio_in)` (numpy-specific) to list comprehension

### SSL Certificates for Packaged App

**Problem:** python.org Python 3.12 uses its own OpenSSL with hardcoded cert path (`/Library/Frameworks/Python.framework/...`). This path doesn't exist on other users' machines or inside the app bundle.

**Fix:** Install `certifi` in venv (gets bundled by py2app). Set `SSL_CERT_FILE` env var at startup in `main_qt.py` to point to the bundled CA bundle.

**Files:** `main_qt.py` — Added `certifi` import + `os.environ.setdefault('SSL_CERT_FILE', certifi.where())`

### Trigger Source Expansion (Hardware-Matching)

Expanded trigger source options from 3 to 6, matching EYESY v2.3 hardware. Available for both v2 and v3 OS modes in the emulator.

| Config string | Menu label | Behavior |
|--------------|------------|----------|
| `audio` | Audio | Fires when audio peak > threshold (unchanged) |
| `link_quarter` | LINK Quarter Note | Fires on integer beat changes via Ableton Link |
| `link_eighth` | LINK Eighth Note | Fires on half-beat changes (0, 0.5, 1, 1.5...) |
| `midi_clock_quarter` | Midi Clock Quarter Note | Fires every 24 MIDI clock ticks |
| `midi_clock_eighth` | Midi Clock Eighth Note | Fires every 12 MIDI clock ticks |
| `midi_notes` | Midi Notes | Fires on MIDI note-on events |

**Migration:** Old config values `"midi"` auto-migrate to `"midi_notes"`, `"link"` to `"link_quarter"` in `config/settings.py` getter.

**Key implementation detail:** MIDI clock eighth note uses `count -= 12` (not `count = 0`) to maintain alignment with quarter note boundaries. Link eighth note uses `int(beat * 2)` to detect half-beat crossings.

**Files modified:**
- `config/settings.py` — Updated `trigger_source` property with migration logic
- `ui/qt_window.py` — Menu items (6 options), MIDI note/clock trigger split, Link quarter/eighth modes, OSD display names, tracking resets on source switch

### Menu Bar & UX Improvements

Comprehensive UX audit and menu bar restructuring.

**Menu bar consolidated from 9 to 7 top-level menus:**

| Before | After |
|--------|-------|
| File, Audio, **OS Version**, View, **Video**, Controllers, Scenes, Hardware, Help | File, Audio, View, Controllers, Scenes, Hardware, Help |

- **OS Version** moved into View menu as a submenu (infrequent 2-item radio selection)
- **Video** (Syphon only) merged into View menu as "Video Output" submenu
- **Hardware** flattened — removed v2/v3 submenus, actions use current OS version via `_get_hw_os()`. Disabled "Target: EYESY OS vX.X" label at top updates on OS switch.

**Bug fix:** Ctrl+Shift+M shortcut collision between Palette Manager and MIDI PC Mapping (both v3-only). MIDI PC Mapping changed to Ctrl+Shift+N.

**Naming improvements:**
- "Download Official Modes..." → "Browse Official Modes..." (GitHub browser)
- "Install Stock Modes..." → "Install All Official Modes..." (bulk git clone)
- "Sync Mode Database..." moved from File to Hardware menu

**Scenes menu:** Removed disabled "Navigate: [ previous ] next" hint action.

**Help overlay (? key):** Added Cmd+B (Mode Manager) to NAVIGATION section. Added PALETTES section (v3 only) with Shift+4/5. Overlay height increased to 380px. Palettes section conditionally shown based on OS version.

**Video Output menu items:** "Disabled", "Syphon (Pysey)", "NDI (Pysey)", and "OBS Virtual Camera (Pysey)" — radio selection, one active at a time. The OBS Virtual Camera is a shared macOS resource backed by the OBS Camera Extension driver. Only one app can write to it at a time. When Pysey disables it, the device is released for OBS or other apps to use.

**Files modified:**
- `ui/qt_window.py` — All menu changes, help overlay, `_get_hw_os()` helper
- `docs/beta-readme.md` — Updated menu names, trigger source names, fullscreen shortcut

---

## Recent Changes (Session 2026-01-31) - Domain Update, Dead Code Removal & Performance Audit

### Domain & Bundle ID Update

Updated all references from `guerrilladigital.cc` to `pysey-synth.com` and bundle identifier from `cc.guerrilladigital.pysey` to `com.pysey-synth.pysey`.

**Files modified:**

| File | Change |
|------|--------|
| `ui/qt_window.py:422` | About window URL: `guerrilladigital.cc` → `pysey-synth.com` (UTM params preserved) |
| `setup.py:106` | CFBundleIdentifier: `cc.guerrilladigital.pysey` → `com.pysey-synth.pysey` |
| `docs/building.md:68` | Bundle ID documentation updated |
| `CLAUDE.md` | Website reference updated |

### Dead Code Removal (~1,607 lines)

Removed 5 files from a superseded build/entry system. All functionality exists in the current codebase:

| File Removed | What It Was | Replaced By |
|-------------|-------------|-------------|
| `EYESY Emulator.spec` | Old PyInstaller spec (bundle ID `com.eyesy.emulator`) | `setup.py` (py2app config) |
| `build_app.py` | PyInstaller build script using deprecated `main.py` | `setup.py` + build docs |
| `setup_qt.py` | Incomplete py2app config (missing paramiko, syphon, aalink, icon) | `setup.py` (complete config) |
| `main.py` | Deprecated pygame fullscreen entry point | `main_qt.py` (Qt-based) |
| `core/emulator.py` | Legacy pygame main loop (only used by deprecated `main.py`) | `ui/qt_window.py` render loop |

**Fix required:** `core/__init__.py` imported `Emulator` from deleted `core/emulator.py`. Removed the import and export — `Emulator` was not used by any active code.

**Verified:** No dangling imports or references to deleted files in the active codebase.

### Performance Audit Results

Full audit of render loop, audio callback, MIDI handling, and memory patterns. **No new issues found.** Prior cleanup sessions addressed all critical performance problems:

| Prior Issue | Severity | Status |
|-------------|----------|--------|
| Memory allocation in audio callback | CRITICAL | Fixed (pre-allocated buffers in `audio/microphone.py`) |
| OSD surface recreated every frame (~0.93 MB) | HIGH | Fixed (persistent `_osd_surface`) |
| `inspect.signature()` called every frame | MEDIUM | Fixed (cached in `_mode_draw_needs_screen`) |
| Double-toggle key handlers (P, Tab) | MEDIUM | Fixed (removed duplicate handlers) |

**Current state:** All hot paths (audio callback, render loop, MIDI polling) are clean. No blocking calls in render path. Lock-free ring buffer for audio. Pre-allocation pattern used throughout.

### Files Modified This Session

| File | Changes |
|------|---------|
| `ui/qt_window.py` | About window URL updated to pysey-synth.com |
| `setup.py` | Bundle identifier updated to com.pysey-synth.pysey |
| `docs/building.md` | Bundle ID documentation updated |
| `core/__init__.py` | Removed `Emulator` import/export (referenced deleted `core/emulator.py`) |
| `CLAUDE.md` | Domain reference updated, session changes documented |

### Files Deleted This Session

| File | Reason |
|------|--------|
| `EYESY Emulator.spec` | Superseded by setup.py (py2app) |
| `build_app.py` | Superseded by setup.py + build docs |
| `setup_qt.py` | Superseded by setup.py (complete config) |
| `main.py` | Superseded by main_qt.py |
| `core/emulator.py` | Superseded by ui/qt_window.py render loop |

---

## Recent Changes (Session 2026-01-30) - Documentation, App Icon & First-Run UX

### Ableton Link Documentation

Link was fully implemented but poorly documented. Added comprehensive documentation to both README and CLAUDE.md.

**README.md changes:**
- Added full "Ableton Link" section (after MIDI/Ableton Live section) covering:
  - What Link is and what it does in this app (tempo display, beat-synced triggers, peer count)
  - Setup steps (install aalink, enable in menu, connect with other apps)
  - How to use Link triggers for beat-synced visuals
  - Notes on optional dependency, persistence, networking
- Fixed wrong menu path: "Audio → Ableton Link → Enable" → "Controllers > Enable Ableton Link"

**CLAUDE.md changes:**
- Added dedicated "Ableton Link" section (after Architecture, before Settings) with:
  - Key files table with line numbers (sync/link_manager.py, ui/qt_window.py, config/settings.py)
  - Full feature implementation status table
  - Menu path, settings persistence, optional dependency handling

### App Icon

Added app icon to the project. Icon source: `assets/AppIcon-source.png` (1024x1024).

**What was done:**
1. Generated all 10 required macOS icon sizes (16x16 through 1024x1024) using `sips`
2. Created `assets/AppIcon.iconset/` with properly named PNGs
3. Converted to `assets/AppIcon.icns` (2.3MB) using `iconutil`
4. Updated `setup.py:153` — changed `'iconfile': None` to `'iconfile': 'assets/AppIcon.icns'`

**Files created:**
- `assets/AppIcon-source.png` — master 1024x1024 PNG (user-provided)
- `assets/AppIcon.iconset/` — folder with all 10 required sizes
- `assets/AppIcon.icns` — final macOS icon container

**File modified:**
- `setup.py` — `iconfile` now points to `assets/AppIcon.icns`

### Beta Tester README (Moved to docs/)

The `dist/README.md` (simplified README for beta testers) was lost when `rm -rf dist` ran during rebuild — it was never committed to git since `dist/` is build output.

**Fix:**
- Created `docs/beta-readme.md` as the canonical location (survives rebuilds)
- Updated build steps in `CLAUDE.md` and `docs/building.md` to include `cp docs/user-guide.md dist/README.md`
- Updated documentation sync note in CLAUDE.md Core Constraints to reference `docs/beta-readme.md`

### First-Run Help Overlay

Help overlay (`?` key) now shows automatically on the very first app launch, then never again.

**Implementation:**
- Added `display.help_shown_on_first_run` setting (default: `false`) to `config/settings.py`
- Added property getter/setter following existing pattern (like `syphon_enabled`)
- In `qt_window.py` `start()` method: checks flag → sets `_help_visible = True` → sets flag to `true`

**Files modified:**
- `config/settings.py` — Added `help_shown_on_first_run` to DEFAULT_CONFIG and property accessors
- `ui/qt_window.py` — Added first-run check in `start()` method

**To test:** Delete `~/Library/Application Support/Pysey/config.json`, launch app — help overlay should appear. Quit, relaunch — it should not.

### About Window Icon

Added 128x128 app icon to the top of the About dialog (`ui/qt_window.py:AboutDialog`). Uses `get_asset_path()` to resolve `assets/AppIcon.iconset/icon_128x128.png` in both dev and packaged modes. Gracefully skips if file not found.

### App Rebuild

Rebuilt the app with all changes:
- App icon now appears in Dock and Finder
- DMG includes: signed app, README, Ableton Live resources
- Output: `dist/Pysey-1.0.0.dmg` (161MB)
- Distribution still blocked on Apple Developer account (ad-hoc signing only)

### EYESY Hardware Flashing (from prior session, not yet documented)

Added "Flashing EYESY Hardware" section to README.md with:
- OS v3.1 and v2.3 disk image download links (DigitalOcean CDN)
- Balena Etcher instructions for flashing microSD cards
- Links to official C&G manuals

### Files Modified This Session

| File | Changes |
|------|---------|
| `README.md` | Added Ableton Link section, fixed menu path, added hardware flashing section |
| `CLAUDE.md` | Added Ableton Link section, updated build docs with README copy step, updated doc sync note |
| `docs/building.md` | Added README copy step to build commands |
| `docs/beta-readme.md` | NEW — Beta tester README (canonical location) |
| `docs/app-icon.md` | Created in prior session — macOS icon requirements |
| `assets/AppIcon-source.png` | NEW — 1024x1024 master icon |
| `assets/AppIcon.icns` | NEW — macOS icon container |
| `assets/AppIcon.iconset/` | NEW — 10 icon sizes |
| `setup.py` | Updated iconfile path |
| `config/settings.py` | Added help_shown_on_first_run setting |
| `ui/qt_window.py` | Added first-run help overlay check, app icon in About dialog |

### Pending Tasks (Updated)

- [ ] Get Apple Developer account ($99/year)
- [x] Choose final app name (Pysey)
- [x] Create app icon (see `docs/app-icon.md`)
- [ ] Sign with Developer ID and notarize
- [ ] Test first-run help overlay in packaged app

---

## Recent Changes (Session 2026-01-28) - macOS App Packaging & Distribution

Complete packaging of the application as a distributable macOS `.app` bundle.

### About Window

Added standard macOS About window accessible from the application menu.

**Content:**
- App name: Pysey
- Version: 1.0.0 (centralized in `version.py`)
- Author: Martin Defatte
- Website: pysey-synth.com (with UTM tracking)
- License: GPL v3
- Trademark disclaimer: EYESY™ is a trademark of Critter & Guitari
- Acknowledgments button

**Files:**
- `version.py` (new) - Centralized version constant
- `ui/qt_window.py` - Added `AboutDialog` class, menu wiring

### App Packaging (py2app)

Successfully built and tested standalone macOS app bundle.

**Build command:** `python setup.py py2app`
**Output:** `dist/Pysey.app` (350MB), `dist/Pysey 1.0.0.zip` (120MB)

**Key fixes:**
- Added `get_asset_path()` helper for font/asset loading in packaged app
- Added PortAudio library to Frameworks (required for sounddevice)
- Fixed `get_app_path()` to handle both py2app and PyInstaller

### First-Launch Setup (Packaged App Only)

On first launch, packaged app automatically:
1. Detects it's running from app bundle
2. Creates `~/Documents/Pysey Modes/`
3. Copies bundled modes (V2/, V3/, Custom/, Scenes/, System/)
4. Updates config to use user-writable location
5. Future downloads go to user's folder (not read-only app bundle)

**Dev mode unchanged** - continues using `./modes/` relative to repo.

### Set Modes Folder Menu Item

Added **File > Set Modes Folder...** for users to change modes location via UI.

**Features:**
- Folder picker dialog
- Validates V2/V3 structure (offers to create if missing)
- Rescans modes after changing
- Saves to config

### Persistent Data Locations

| Data | Location |
|------|----------|
| App settings | `~/Library/Application Support/Pysey/config.json` |
| Mode registry | `~/Library/Application Support/Pysey/mode_registry.json` |
| Modes, scenes, palettes | `~/Documents/Pysey Modes/` (packaged) or `./modes/` (dev) |

### Files Modified

| File | Changes |
|------|---------|
| `version.py` | NEW - Centralized `__version__ = "1.0.0"` |
| `setup.py` | Import version, add PortAudio to frameworks, add `_sounddevice_data` package |
| `main_qt.py` | `is_packaged_app()`, `get_user_modes_path()`, `setup_user_modes_folder()`, improved path logic |
| `ui/qt_window.py` | `AboutDialog`, `get_asset_path()`, `_set_modes_folder()`, font path fixes |
| `README.md` | Added "Where Are My Files?" section |
| `CLAUDE.md` | Removed "compiled app outdated" note |

### Distribution

**To build:**
```bash
source venv/bin/activate
python setup.py py2app
cd dist && zip -r "Pysey 1.0.0.zip" "Pysey.app"
```

**For users (unsigned app):**
1. Extract zip
2. Right-click app → Open (Gatekeeper bypass)
3. First launch copies modes to `~/Documents/Pysey Modes/`

---

## Recent Changes (Session 2026-01-27) - Codebase Cleanup & Performance

Comprehensive cleanup session addressing dead code, documentation accuracy, and real-time performance issues.

### Dead Code Removal

| Item | Action | Rationale |
|------|--------|-----------|
| `os_layer/os_custom.py` | **DELETED** (192 lines) | Zero references anywhere in codebase. OS_REGISTRY only includes v2/v3. |
| `MouseController` in manager | **REMOVED** | UI already removed ("Keyboard and Mouse from Controllers menu were confusing"). Controller was initialized but unreachable. |
| Stale TODOs in `emulator.py` | **UPDATED** | Comments said "TODO: Implement X" but X was implemented in qt_window.py. Now accurate. |

### Deprecation Notices Added

| File | Notice |
|------|--------|
| `controllers/move.py` | EXPERIMENTAL warning - placeholder CC mappings not tested with real hardware |
| `main.py` | DEPRECATED notice + `warnings.warn()` - use main_qt.py instead |

### Performance Fixes

**Audio Thread Safety (CRITICAL):**
- `audio/microphone.py` - Pre-allocated callback buffers to eliminate memory allocation in real-time audio thread
- Previous code had comment "must not allocate memory" but did exactly that on lines 161 and 165
- Now uses `np.multiply(..., out=buffer)` for zero-allocation gain application
- Mono-to-stereo conversion uses pre-allocated stereo buffer

**OSD Optimization:**
- Extracted `_init_osd_resources()` method - fonts initialized once, not checked every frame
- Pre-allocated `_osd_surface` - cleared and reused instead of recreated every frame (was ~0.93 MB allocation per frame)

**Mode Introspection Cache:**
- `inspect.signature()` now called once during mode initialization, result cached in `_mode_draw_needs_screen`
- Previously called every frame (30x/second) to determine draw function calling convention

### Documentation Fix

- `README.md` line 7: Fixed license badge from `license-MIT` to `license-GPL%20v3-blue`

### Files Modified

| File | Changes |
|------|---------|
| `os_layer/os_custom.py` | DELETED |
| `README.md` | License badge fix |
| `controllers/manager.py` | Removed MouseController import, init, all references |
| `controllers/__init__.py` | Removed MouseController export |
| `controllers/move.py` | Added EXPERIMENTAL warning docstring |
| `main.py` | Added DEPRECATED notice and warnings.warn() |
| `core/emulator.py` | Updated stale TODOs to reflect Qt implementation |
| `audio/microphone.py` | Pre-allocated `_callback_buffer` and `_stereo_buffer`, rewrote `_audio_callback()` |
| `ui/qt_window.py` | Added `_init_osd_resources()`, `_osd_surface`, `_mode_draw_needs_screen` cache |

---

## Recent Changes (Session 2026-01-27, Continued) - Syphon Video Output

### Syphon Video Output for VJ Apps

Added Syphon video output to stream visuals to professional VJ applications like EBOsuite, VideoSync 2, Resolume, VDMX, and MadMapper.

**Features:**
- Menu: **View > Video Output > Syphon Enabled (Pysey)**
- Server name: "Pysey" (visible in all Syphon clients)
- Sends clean mode output (without OSD overlay)
- Automatic texture recreation on resolution change
- Settings persistence (auto-restores on startup)

**Requirements:**
- macOS 11+ (Big Sur or later)
- Install: `pip install syphon-python`
- syphon-python is MIT licensed (compatible with commercial use)

**Implementation:**
- Uses Metal backend via `SyphonMetalServer`
- Converts pygame surface → numpy RGBA → Metal texture per frame
- Frame sending happens after mode.draw() but before OSD rendering

**Files modified:**

| File | Changes |
|------|---------|
| `ui/qt_window.py` | Added Syphon import, Video menu, `_toggle_syphon()`, `_enable_syphon()`, `_disable_syphon()`, `_send_to_syphon()`, frame sending in `_render_frame()`, cleanup in `closeEvent()`, restore in `start()` |
| `config/settings.py` | Added `video.syphon_enabled` setting with property accessors |
| `requirements.txt` | Added syphon-python (uncommented, now a standard dependency) |

**Using with VJ Apps:**

| App | How to Connect |
|-----|----------------|
| **EBOsuite** | Add eSyphon device or eClip with Syphon input, select "Pysey" |
| **VideoSync 2** | Add "External In" instrument, select "Pysey" Syphon source |
| **Resolume** | Sources > Syphon > Pysey |
| **VDMX** | Add Syphon source, select "Pysey" |
| **MadMapper** | Add Syphon input, select "Pysey" |

### Syphon Disable Crash Fix

Fixed crash when disabling Syphon output.

**Problem:** Race condition between render loop calling `_send_to_syphon()` while `_disable_syphon()` was setting server/texture to None.

**Solution:**
1. Set `_syphon_enabled = False` FIRST to stop render loop from entering send function
2. Store server reference locally before clearing instance variables
3. Stop server after clearing references
4. In `_send_to_syphon()`, capture server/texture references locally at start to avoid mid-function changes

### Syphon Orientation Fix

Fixed Syphon output being upside down.

**Problem:** pygame uses top-left origin, Metal/Syphon uses bottom-left origin.

**Solution:** Apply vertical flip after numpy array conversion:
- `np.flipud(rgb)` - Flip vertically to convert coordinate systems

---

## Recent Changes (Session 2026-01-28) - Python 2 Compatibility & Program Change for v2

### Python 2 to Python 3 Compatibility for Stock Modes

Many official EYESY v2 modes were written for Python 2 and use deprecated syntax/builtins. Added automatic compatibility layer so stock modes run unmodified.

**Problem 1: `unichr is not defined`**
- Python 2's `unichr()` function doesn't exist in Python 3 (use `chr()` instead)
- Fix: Inject Python 2 builtins into mode namespace during loading

**Problem 2: `integer argument expected, got float`**
- Python 3's `/` operator returns float (e.g., `720/2` → `360.0`)
- pygame.gfxdraw functions require integer coordinates
- Fix: Patch pygame.gfxdraw globally to auto-convert floats to ints

**Files modified:**

| File | Changes |
|------|---------|
| `core/mode_loader.py` | Inject Python 2 builtins (`unichr`, `xrange`, `long`, `raw_input`) into mode namespace; Added `patch_pygame_gfxdraw()` function |
| `main_qt.py` | Call `patch_pygame_gfxdraw()` before mode loading |

**Injected builtins:**
```python
module.__dict__['unichr'] = chr
module.__dict__['xrange'] = range
module.__dict__['long'] = int
module.__dict__['raw_input'] = input
```

**gfxdraw patch approach:**
- First attempt: PygameWrapper class injected into module namespace - FAILED (Python's `import pygame` uses sys.modules, not mode namespace)
- Final solution: Patch `pygame.gfxdraw` directly in `sys.modules` with wrapper functions that convert float args to int

### Program Change Scene Recall for v2

Extended MIDI Program Change scene recall to work with OS v2, matching the v3 feature but with hardware-authentic behavior differences.

**v2 vs v3 Behavior:**

| Aspect | v2 | v3 |
|--------|----|----|
| PC Support | Implicit mapping only | Implicit + explicit mapping |
| PC 0 | Recalls Scene 1 | Recalls Scene 1 (or custom if mapped) |
| PC 5 | Recalls Scene 6 | Recalls Scene 6 (or custom if mapped) |
| Configuration | None - automatic | Scenes > MIDI PC Mapping... |
| Hardware match | Yes (implicit only) | Yes (pc_map stored in scene.json) |

**Files modified:**

| File | Changes |
|------|---------|
| `ui/qt_window.py` | `_handle_program_change()` now handles v2 implicit mapping |
| `controllers/generic_midi.py` | Added debug logging for PC messages |

**Implementation note:** v2 handler checks if scene index exists before loading; shows status message if PC number exceeds scene count.

### IAC Driver Documentation

Added comprehensive guide to README.md for routing MIDI from Ableton Live to the emulator via macOS IAC Driver. This is a documentation-only change - mido/rtmidi already supports IAC Driver through CoreMIDI.

**Location:** README.md → "Using MIDI from Ableton Live (macOS)" section under Audio Setup

**Steps documented:**
1. Enable IAC Driver in Audio MIDI Setup
2. Configure Ableton Live to output to IAC
3. Select IAC device in emulator
4. Test with MIDI notes and CC

### Scene Manager: "Wrong OS" vs "Missing" Mode Indicators

Improved Scene Manager to distinguish between modes that are truly missing vs modes that exist but for a different OS version.

**Problem:** When running in v2 mode with scenes that use v3 modes (or vice versa), all those scenes showed "⚠ Missing" even though the modes existed. This was confusing.

**Solution:** Added `_get_mode_status()` method that returns:
- `'available'` - Mode is loaded and ready to use
- `'wrong_os'` - Mode exists in modes folder but for different OS version
- `'missing'` - Mode doesn't exist anywhere

**UI Changes:**
- **Wrong OS modes:** Yellow/orange text with "⚠ v3 mode" or "⚠ v2 mode" indicator
- **Missing modes:** Red text with "⚠ Missing" indicator (unchanged)
- **Banner message:** Now explains both cases separately with appropriate instructions

**"Remove Missing" button:** Only removes truly missing modes, not "wrong OS" modes (those are valid scenes for the other OS).

**Files modified:**
- `ui/qt_window.py` - Added `_get_mode_status()`, updated `_check_missing_modes()`, `_create_scene_widget()`, `_update_scene_buttons()`, `_remove_missing_scenes()`

---

## Recent Changes (Session 2026-01-27, Part 2) - MIDI PC Scene Recall & UI Polish

### MIDI Program Change Scene Recall (v3 only)

Implemented MIDI Program Change (PC) messages for scene recall, matching EYESY v3 hardware behavior.

**Features:**
- PC messages (0-127) recall scenes from active setlist
- Implicit mapping: PC 0 → Scene 1, PC 1 → Scene 2, etc.
- Explicit mapping: Configure custom PC-to-scene assignments
- Configuration dialog: Scenes > MIDI PC Mapping... (Cmd+Shift+M)
- Hardware sync: PC mappings pushed to v3 hardware with scenes

**Files modified:**
| File | Changes |
|------|---------|
| `controllers/base.py` | Added `PROGRAM_CHANGE` event type, `program_number` field |
| `controllers/generic_midi.py` | Handle `program_change` MIDI messages |
| `ui/scene_manager.py` | Added `pc_map` to SceneCollection (class name), helper methods |
| `ui/qt_window.py` | PCMappingDialog, event handling, Scene Manager PC badges |
| `hardware/v3_connection.py` | Push/import pc_map with scene sync |

### Scene Manager PC Integration

- **PC badges**: Scenes with explicit PC mappings show `[PC N]` badge (orange)
- **Context menu**: Right-click scene to assign/change/remove PC mapping
- **Conflict detection**: Warning when reassigning a PC already mapped to another scene

### Mode Manager UI Improvements

Updated Mode Manager to match the cleaner "Download Modes" dialog style:

- **OS Version label**: Now shows "OS Version:" in white + `[v3]` badge in color
- **Mode names**: White text (not colorized by source)
- **Source badges**: Only badges are colorized:
  - `[GitHub]` - light gray (#aaaaaa)
  - `[Patchstorage]` - lavender (#8888ff)
  - `[Custom]` - yellow (#d4a017)
  - `[Error]` - red
- **Color key**: Updated to match new badge colors

### Stereo Input Levels (v3 OSD)

- v3 OSD now shows separate "Input L:" and "Input R:" level bars
- v2 OSD continues showing single "Input Level:" bar
- Independent L/R peak tracking in AudioManager
- OSD height increased for v3 to accommodate extra content

### Bug Fixes

- **HTML entity decoding**: Mode names with `&amp;` now display correctly as `&`
- **Mode Manager color key**: Added key showing source color coding

---

## Recent Changes (Session 2026-01-27) - Stock Modes Installer Improvements

Fixed crashes and improved the Install Stock Modes feature to prevent GitHub API rate limiting.

### Problems Solved

1. **App crash on "Install Stock Modes"** - Missing `QProgressBar` and `QThread` imports caused NameError
2. **GitHub API rate limiting** - Downloading 100+ modes exhausted the 60 requests/hour limit, blocking users for an hour

### Solution: Git Clone Approach

Rewrote the stock modes installer to use `git clone` instead of individual API calls:

| Aspect | Before (API) | After (Git Clone) |
|--------|--------------|-------------------|
| API calls | 1 per mode (~108 for v3) | 0 (git clone is not an API call) |
| Rate limit risk | High (exceeds 60/hour) | None |
| Files downloaded | main.py only (extra files used API) | All files (images, fonts, subdirectories) |
| Speed | Slow (sequential API calls) | Fast (single clone operation) |

### Implementation Details

**New class: `GitCloneWorker`** (`ui/qt_window.py`)
- QThread that clones the C&G GitHub repo to a temp directory
- Copies only mode folders (S -, T -, U - prefixes) to the modes directory
- Skips already-installed modes (non-destructive)
- Registers modes in the mode registry

**Flow:**
1. User clicks "Install Stock Modes..."
2. Dialog shows count of existing modes
3. User clicks "Install All" or "Install Missing"
4. `git clone --depth 1` downloads entire repo to temp directory
5. Mode folders are copied to `modes/V2/` or `modes/V3/`
6. Temp directory is cleaned up
7. Modes are registered and app refreshes

### Files Modified

| File | Changes |
|------|---------|
| `ui/qt_window.py` | Added `GitCloneWorker` class, rewrote `StockModesInstallerDialog`, added `QThread` and `QProgressBar` imports |
| `ui/github_browser.py` | No changes (kept original API approach for individual downloads) |

### GitHub Browser vs Stock Modes Installer

| Feature | GitHub Browser (Cmd+D) | Stock Modes Installer |
|---------|------------------------|----------------------|
| Purpose | Browse and select individual modes | Bulk install all official modes |
| Method | GitHub API (directory listing per mode) | Git clone (single operation) |
| Rate limit | Can hit limit if downloading 60+ modes | No limit |
| Extra files | Yes (uses API to list directory contents) | Yes (git clone gets everything) |

### Known Issues

- **Patchstorage OS cache** - Some modes showing [?] instead of cached [v2]/[v3] badges. Investigation ongoing - cache is being saved correctly but may not be loading properly on dialog open.

---

## Recent Changes (Session 2026-01-26, Part 4) - Non-Destructive Palette Push

Added non-destructive palette push to ensure custom palettes are properly synced when pushing scenes to v3 hardware.

### Problem Solved

When pushing scenes that use custom palettes (index 12+), the palette indices stored in scenes would not match the hardware's palette indices. This could cause scenes to use wrong colors or crash if the palette doesn't exist.

### Solution: Automatic Palette Reconciliation

When pushing scenes to v3 hardware:

1. **Detect custom palette usage** - Check if any scene uses fg_palette or bg_palette >= 12
2. **Download hardware palettes** - Get current palettes.json from device
3. **Compare by fingerprint** - Use SHA256 of ABCD parameters (not name)
4. **Preserve existing** - Hardware's custom palettes are never deleted
5. **Append new** - Local palettes not on hardware are added at the end
6. **Remap indices** - Scene palette indices are updated to match hardware positions
7. **Push merged list** - Upload combined palettes.json to hardware
8. **Push scenes** - Upload scenes with remapped indices

### Behavior Examples

| Local Palette | Hardware Has Same Fingerprint? | Action |
|---------------|-------------------------------|--------|
| Index 12 (custom) | Yes, at index 14 | Scene remapped to use 14 |
| Index 13 (custom) | No | Palette appended, scene remapped |
| Index 0-11 (built-in) | Assumed yes | No action (built-ins match) |

### Files Modified

| File | Changes |
|------|---------|
| `core/palette_loader.py` | Added `PalettePushReconciliationResult`, `reconcile_palettes_for_push()` |
| `ui/qt_window.py` | Added palette reconciliation to `_push_scenes_to_hardware()` and `_push_all_to_hardware()` |

### Success Message

After pushing with custom palettes:
```
Added 2 custom palettes.
Remapped 1 palette indices.
Added 10 scenes.

Device now has 50 scenes.
```

---

## Recent Changes (Session 2026-01-26, Part 3) - Palette Manager

Added Palette Manager for managing custom color palettes (v3 only).

### Palette Manager Features

| Feature | Description |
|---------|-------------|
| **View all palettes** | Lists built-in (0-11) and custom (12+) palettes with gradient swatches |
| **Add** | Opens Palette Editor to create new custom palette |
| **Edit** | Opens selected palette in Editor (built-in palettes create a copy) |
| **Rename** | Rename custom palettes (12+) |
| **Delete** | Delete custom palettes (12+) |
| **Import** | Load palette from .json file into collection |
| **Export** | Save selected palette to .json file |
| **Duplicate** | Create a copy of any palette |

**Menu:** View > Palette Manager... (Cmd+Shift+M) - v3 only

### Palette Storage

- **Location:** `modes/System/palettes.json`
- **Built-in palettes (0-11):** Cannot be modified, always available
- **Custom palettes (12+):** User-created or imported, stored in palettes.json

### Palette Editor Integration

- When opened from Palette Manager, "Save" updates palettes.json
- Standalone Editor (Cmd+Shift+P) has new "Add to Collection" button
- "Add to Collection" saves directly to palettes.json

### Files Created/Modified

| File | Changes |
|------|---------|
| `ui/palette_manager.py` | New file - PaletteManagerDialog with gradient swatches |
| `ui/palette_editor.py` | Added "Add to Collection" button for standalone mode |
| `ui/qt_window.py` | Added Palette Manager menu item, modified editor to accept callbacks |

---

## Recent Changes (Session 2026-01-26, Part 2) - Non-Destructive v3 Scene Push

Implemented non-destructive scene pushing for v3 hardware with three push modes.

### Problem Solved

Previously, pushing scenes to v3 hardware would **delete ALL existing scenes** before uploading. This was destructive and unexpected - users lost their hardware-created scenes.

### New Push Modes

| Mode | Behavior |
|------|----------|
| **Append** (default) | Find max scene number on device, add new scenes after it. Preserves all existing scenes. |
| **Merge** | Uses scene fingerprinting to detect duplicates. Skips scenes that already exist, appends only new ones. |
| **Replace All** | Previous behavior - deletes all existing scenes, uploads fresh. For full sync. |

### Scene Fingerprinting

Scenes are identified by content hash (SHA256 of mode + knobs + palettes + auto_clear). Two scenes with identical parameters are considered duplicates, regardless of folder name.

### New V3ScenePushDialog

When pushing to v3 hardware, a dialog shows:
- Device scene count
- Local scene count
- Push mode selection with previews (e.g., "Append: add as scenes 51-60")
- Warning styling for Replace All option

### Files Modified

| File | Changes |
|------|---------|
| `hardware/v3_connection.py` | Added `PushMode` enum, `compute_scene_fingerprint()`, `get_device_scenes()`, `get_max_scene_number()`, `_upload_scene()`. Refactored `push_scenes()` to accept mode and return detailed result dict. |
| `ui/qt_window.py` | Added `V3ScenePushDialog` class. Updated `_push_scenes_to_hardware()` to use dialog for v3 and show detailed results. |

---

## Recent Changes (Session 2026-01-26) - OS v3.1 Full Implementation

This session completed the full OS v3.1 implementation plan (Phases 1-7).

### Phase 1: Color Palettes (v3 only)

Implemented cosine wave color palette system matching EYESY v3 hardware.

**Features:**
- 12 built-in palettes matching hardware presets
- Foreground and background palette selection
- `color_picker()` uses foreground palette
- `color_picker_bg()` uses background palette
- `color_picker_lfo()` animated color sweep
- Menu: View > Color Palette (v3 only)
- Keyboard shortcuts: Shift+4 (fg palette), Shift+5 (bg palette)

**Files created:**
- `core/palette_loader.py` - Palette loading and cosine color formula

**Files modified:**
- `os_layer/os_v3.py` - Palette integration, color_picker methods
- `ui/qt_window.py` - Palette menus and keyboard handlers

### Phase 2: Stereo Audio (v3 only)

Verified stereo audio support for v3 modes.

**Features:**
- `eyesy.audio_in` - Left channel (100 samples)
- `eyesy.audio_in_r` - Right channel (100 samples)
- Stereo-aware `update_audio()` in OS v3

### Phase 3: v3 Scene Format

Extended scene system with palette support.

**Features:**
- `fg_palette` and `bg_palette` fields in scenes
- Scene export/import preserves palette settings
- v3 folder format support (`scene-NNNN/scene.json`)

**Files modified:**
- `ui/scene_manager.py` - Added palette fields to Scene dataclass
- `core/scene_export.py` - v3 format with palettes

### Phase 4: v3 Hardware Connection

Documented v3 hardware SSH requirements.

**Key finding:** EYESY OS v3.1 has SSH disabled by default. Users must enable it manually via console.

**Files created:**
- `docs/hardware-connection.md` - Full guide including SSH enable steps

### Phase 5: Resolution Options

Added configurable video resolution for both OS versions.

**Features:**
- 5 resolution options: 640x480 (4:3), 720x480 (3:2), 800x600 (4:3), 1280x720 (16:9, default), 1920x1080 (16:9)
- Menu: View > Video Resolution
- Resolution persists across sessions and OS switches
- `eyesy.xres` and `eyesy.yres` reflect current resolution
- Window aspect ratio adapts automatically via `NSWindow.setContentAspectRatio_()`
- Internal rendering surfaces stay at 1280x720; `paintEvent` scales to fill window

**Files modified:**
- `os_layer/base.py` - `SUPPORTED_RESOLUTIONS` constant
- `os_layer/os_v2.py`, `os_layer/os_v3.py` - Resolution support
- `ui/qt_window.py` - Resolution menu and handlers
- `config/settings.py` - `video_resolution_index` setting
- `main_qt.py` - Resolution preservation on OS switch

**Files created:**
- `docs/video-resolution.md` - Resolution documentation

### Phase 6: Palette Editor Tool

Created visual tool for designing custom color palettes.

**Features:**
- Cosine wave visualization (RGB curves)
- Per-channel sliders for a, b, c, d parameters
- Real-time gradient preview
- Randomize, Copy JSON, Load, Save functionality
- Apply directly to emulator

**Menu:** View > Palette Editor... (Cmd+Shift+P)

**Files created:**
- `ui/palette_editor.py` - `PaletteEditorDialog`, `CosineWaveWidget`, `GradientPreviewWidget`

**Files created:**
- `docs/color-palettes.md` - Palette system documentation

### Phase 7: MIDI CC Configuration

Implemented OS-specific MIDI CC settings.

**Features:**
- Separate CC mappings for v2 and v3
- v2 defaults: CC 21-25 (matches hardware)
- v3 defaults: CC 20-24 (configurable)
- v3-only controls: auto_clear, fg_palette, bg_palette CC mappings
- Settings dialog shows OS-specific options
- CC mappings auto-update when switching OS versions

**Menu:** Controllers > MIDI CC Settings...

**Files modified:**
- `config/settings.py` - `midi_cc_v2` and `midi_cc_v3` sections, OS-specific methods
- `ui/qt_window.py` - `MIDICCSettingsDialog` with OS awareness
- `controllers/manager.py` - CC map parameter support

**Files created:**
- `docs/midi-configuration.md` - MIDI setup guide

### Additional: v3 Palette Menu Visibility

Restricted Color Palette menu and Palette Editor to v3 only.

**Implementation:**
- `_palette_menu.menuAction().setVisible(is_v3)` hides menu entirely in v2
- `_palette_editor_action.setVisible(is_v3)` hides menu item in v2

### Additional: Keyboard Shortcut Fix

Fixed Shift+4/Shift+5 palette cycling shortcuts.

**Issue:** Qt sends `Qt.Key.Key_Dollar` for Shift+4, not `Qt.Key.Key_4` with ShiftModifier.

**Fix:** Changed key detection to check for `Qt.Key.Key_Dollar` and `Qt.Key.Key_Percent`.

### v3 Hardware Connection Testing

Tested actual v3 hardware connection and discovered path differences.

**Issue:** v3 uses `/sdcard/Modes/` not `/sdcard/Modes/Python/` like v2.

**Fix:** Updated `hardware/v3_connection.py`:
```python
MODES_PATH = "/sdcard/Modes/"  # v3 has no Python subfolder
```

**Improved error messages:**
- Connection failure for v3 now shows SSH enablement instructions
- Error message uses `setText()` + `setInformativeText()` for better visual hierarchy
- Shows correct modes path for each OS version

### Hardware Backup Improvements

Added filtering to skip Python cache files during backup.

**Files modified:** `hardware/v2_connection.py`, `hardware/v3_connection.py`

**Filter added to `_download_directory()`:**
```python
if item == '__pycache__' or item.endswith('.pyc'):
    continue
```

### Menu Reorganization

Moved "Sync Mode Database..." from Hardware menu to File menu.

**New location:** File menu, after "Browse Patchstorage..."

**Rationale:** Groups all mode download/sync operations together.

### Documentation Updates

Created comprehensive documentation in `docs/` folder:
- `docs/hardware-connection.md` - Hardware SSH setup, v2/v3 differences, CLI commands
- `docs/color-palettes.md` - Palette system, editor, JSON format
- `docs/midi-configuration.md` - MIDI controller setup, CC mapping
- `docs/video-resolution.md` - Resolution options

Updated README.md with new features and documentation links.

---

## Recent Changes (Session 2026-01-25, Part 3)

### Scene Edit Dialog

Added ability to edit saved scene settings directly in Scene Manager without recreating the scene.

**Access:** Scene Manager (Cmd+L) > Select scene > Edit button

**Editable properties:**
- Knob 1-5 values (via sliders)
- Persist toggle (trails on/off)

**Not editable (would change scene identity):**
- Mode selection
- OS version

**Implementation:**
- New `EditSceneDialog` class in `ui/qt_window.py`
- Edit button added to Scene Manager button panel
- Uses existing `SceneManager.update_scene()` method

### User Knob Priority (Hardware-Accurate Behavior)

Implemented hardware-matching behavior where user knob adjustments always take priority over mode-set values.

**On real EYESY hardware:**
- Modes can only READ knob values, not write to them
- Physical knobs always override any software-set values
- When you turn a knob, your value "sticks" until you change it again

**Previous emulator behavior:**
- Modes could write to knobs (e.g., `etc.knob1 = 0.5`)
- Mode writes and user inputs were treated equally
- Randomizer mode would overwrite user adjustments every frame

**New behavior:**
- User knob values tracked separately in `_user_knobs[]`
- At frame start, user values are applied to OS layer before mode draws
- Mode writes only affect the current frame, then get overwritten
- User adjustments persist across mode transitions

**Affected input sources (all now update `_user_knobs`):**
- Keyboard (1-5 + arrow keys)
- OSD knob drag (mouse)
- MIDI CC messages
- Scene loading

**Files modified:** `ui/qt_window.py`

---

## Recent Changes (Session 2026-01-25, Part 2)

### Mode Manager

Replaced the Mode Browser with a full-featured **Mode Manager** for browsing, selecting, and managing local modes.

**Menu:** View > Mode Manager... (Cmd+B)

**Features:**
- OS version indicator (shows current V2/V3)
- Search filter by mode name
- Source filter dropdown: All Sources / C&G GitHub / Patchstorage / Custom
- Multi-select with ExtendedSelection (Shift+click for range, Cmd+click for multiple)
- Source badges with color coding (GitHub=green, Patchstorage=blue, Custom=purple)
- Error indicators (red text with ⚠ for modes that failed to load)
- Selection persistence across filters (tracked by mode index)
- Scene dependency checking before removal

**Buttons:**
| Button | Behavior |
|--------|----------|
| Load: \<mode name\> | Loads selected mode (enabled when exactly 1 selected) |
| Open in Finder | Reveals selected mode folder(s) in Finder |
| Remove X Mode(s) | Deletes with confirmation, warns about scenes using the mode |
| Select All / Select None | Bulk selection helpers |
| Close | Closes dialog |

**Remove button styling:** Red background (#c0392b) with white text for accessibility (not pink text on grey).

**Files modified:**
- `ui/qt_window.py` - `ModeManagerDialog` class (replaced `ModeBrowserDialog`)
- `core/mode_registry.py` - Added `get_local_mode()`, `remove_local_mode()` methods

### Sync Mode Database Dialog UI

Redesigned the Sync Mode Database dialog for cleaner visual hierarchy.

**Changes:**
- Removed QGroupBox containers
- Horizontal stats layout (modes count inline with source name)
- Better spacing (16px between sections, 20px margins)
- Inline speed hints ("— fast" for GitHub, "— slower" for Patchstorage)
- Color feedback after sync (green for success/new modes, red for errors)
- Removed redundant completion popup (status shown inline)

**File modified:** `ui/sync_official_db_dialog.py`

### Patchstorage Browser Fixes

**API reload after download:**
- Previously, downloading a mode triggered a full API reload, clearing the list
- Now updates `is_downloaded` flag locally and calls `_populate_list()` instead of `_fetch_modes()`
- Same fix applied to `_remove_selected()`

**Selection highlight bleeding:**
- Issue: Blue selection background bled into adjacent rows after filtering
- Root cause: `RichTextDelegate.sizeHint()` returned variable heights based on content
- Fix: Changed to fixed row height (26px) for consistent sizing

**Files modified:** `ui/patchstorage_browser.py`

### Scene Manager Missing Mode Warnings

Added visual warnings in Scene Manager when scenes reference modes that have been removed or are not downloaded.

**Features:**
- **Banner warning** at top of dialog summarizing missing modes and affected scene count
- **Individual scene indicators** - Mode name shown in red with "⚠ Missing" badge
- **"Remove Missing" button** - Removes all scenes with missing modes from selected setlist
- Only active when mode list is available (passed from mode_loader)

**Styling:**
- Banner: amber background (#5a3a00) with yellow text (#ffcc00), centered text, compact height
- Missing mode text: coral red (#ff6b6b) with warning indicator
- Remove Missing button: yellow text (#ffcc00) when enabled

**Files modified:** `ui/qt_window.py`
- Added `mode_names` parameter to `SceneManagerDialog`
- Added `_check_missing_modes()` to scan all setlists
- Added `_is_mode_missing()` helper
- Added `_remove_missing_scenes()` to bulk remove broken scenes
- Updated `_create_scene_widget()` to show missing indicator
- Updated `_update_scene_buttons()` to enable Remove Missing button

### Scene Manager Setlist List Fix

Fixed selection highlight not covering full text when setlist names wrap to multiple lines.

**Problem:** Setlists with long names (e.g., "Imported from Hardware [v2] - 100 scenes") would wrap to two lines, but selection highlight only covered the first line.

**Solution:** Created `VariableHeightRichTextDelegate` that calculates item height based on actual text content instead of using fixed row height.

**Files modified:** `ui/qt_window.py`
- Added `VariableHeightRichTextDelegate` class
- Updated setlist list to use variable height delegate
- Enabled word wrap on setlist list

### SMPTE Color Bars Fallback Display

Replaced the plain "Pysey - Press Cmd+B for modes" text on blue background with classic SMPTE color bars test pattern when no mode is loaded or mode has error.

**Pattern drawn with pygame (no external assets):**
- Top section (67%): 7 main color bars - Gray, Yellow, Cyan, Green, Magenta, Red, Blue
- Middle section (8%): Reverse bars - Blue, Black, Magenta, Black, Cyan, Black, Gray
- Bottom section (25%): PLUGE reference pattern with -I, White, +Q, and black level gradients

**Files modified:** `ui/qt_window.py`
- Added `_draw_smpte_bars()` method
- Updated fallback display to call SMPTE bars

### OSD Trigger Threshold

Added Trigger Threshold to the OSD overlay, draggable like Input Gain.

**Display:**
- Shows after "Trigger Src" as "Trig Thresh: XX%"
- Dimmed (gray) when trigger source is not "Audio Level"
- Highlights yellow while dragging
- Values positioned naturally after labels (not column-aligned)

**Mouse interaction:**
- Draggable when trigger source is "Audio Level"
- Cursor changes to vertical resize on hover
- Drag sensitivity: 200px vertical = 0-100% range
- Updates `audio_manager.trigger_threshold` and saves to settings

**Files modified:** `ui/qt_window.py`
- Added `_threshold_rect`, `_hovering_threshold`, `_dragging_threshold` state
- Updated OSD rendering with threshold display
- Updated mouse handlers for threshold dragging

### Audio Settings Dialog Cleanup

Simplified the Audio Settings dialog for visual consistency.

**Changes:**
- Input Gain now uses slider + label (was slider + spinbox with incrementer)
- Both Input Gain and Trigger Threshold use identical layout
- Both display as percentage (e.g., "100%" not "1.00")
- Reduced excess spacing between rows with `setContentsMargins(0, 0, 0, 0)`

**Files modified:** `ui/qt_window.py`
- Simplified `AudioSettingsDialog` gain controls
- Unified callback pattern for gain and threshold

---

## Recent Changes (Session 2026-01-25)

### Hardware Import Feature

Added ability to import scenes and modes from EYESY v2.3 hardware into the emulator.

**New Menu Items (Hardware > EYESY OS v2.3):**
- Import Scenes from Hardware... - Quick import of scenes only
- Import Scenes + Modes from Hardware... - Full import with mode reconciliation wizard

**Mode Registry:**
- New `core/mode_registry.py` - Tracks mode sources and SHA256 fingerprints
- Registers modes when downloading from GitHub/Patchstorage
- Enables detection of official vs modified vs custom modes during hardware import

**Import Workflow:**
1. Connect to hardware via SSH
2. Scan all modes and compute fingerprints
3. Compare against registry to determine status (Official/Modified/Custom/Identical)
4. Show selection wizard with status badges
5. User cherry-picks which modes to import
6. Download to appropriate locations (V2/ for official, Custom/V2/ for modified/custom)
7. Create setlist in Scene Manager

**Files created:**
- `core/mode_registry.py` - Mode tracking and fingerprint comparison
- `ui/hardware_import_dialog.py` - Multi-step import wizard

**Files modified:**
- `ui/qt_window.py` - Import menu items and handlers, registry integration
- `ui/github_browser.py` - Register downloaded modes
- `ui/patchstorage_browser.py` - Register downloaded modes
- `hardware/v2_connection.py` - Added `get_mode_main_py()` for remote content fetch
- `config/settings.py` - Added import preferences

---

## Recent Changes (Session 2026-01-24, Part 3)

### Hardware Compatibility Fixes

Major push to match real EYESY v2.3 hardware behavior through testing with actual device.

**Audio Scaling (Critical Fix):**
- Real hardware provides `audio_in` as int16 values (-32768 to 32767), not normalized floats
- Official C&G modes divide audio by ~90 to get screen coordinates: `y = etc.audio_in[i] / 90`
- Updated `os_layer/os_v2.py` to scale from float to int16 in `update_audio()`
- Updated bundled modes to normalize from int16: `sample / 32767.0`

**Audio Decimation:**
- Hardware averages every 16 samples before storing in 100-sample buffer (~50ms window)
- Added 16x decimation in `audio/manager.py` to match hardware behavior
- Waveform now shows smoother, averaged signal like real hardware

**color_picker (Hardware-Accurate):**
- Old implementation used simple HSV rainbow
- Real hardware uses multi-stage algorithm with sine waves and random elements:
  - 0.00-0.02: Random black/white
  - 0.02-0.16: Grey steps
  - 0.16-0.96: Sine-wave rainbow (`sin(c * 2π)`, `sin(c * 4π)`, `sin(c * 8π)`)
  - 0.96-1.00: Random colors
- Implemented in `os_layer/os_v2.py:162-235`

**Files modified:**
- `os_layer/os_v2.py` - color_picker and update_audio
- `audio/manager.py` - 16x decimation constant and handling
- `audio/microphone.py` - decimation in get_latest_samples
- `modes/V2/S - Audio Waveform/main.py` - v2 API and audio normalization
- `modes/V2/S - Color Bars/main.py` - v2 API and audio normalization
- `modes/V2/S - Circle Grid/main.py` - v2 API and audio normalization

### Persist Toggle Bug Fix

**Problem:** Pressing P to toggle persist appeared to do nothing.

**Root cause:** P key was handled in TWO places:
1. QAction shortcut (line 1568): `self._persist_action.setShortcut(QKeySequence("P"))`
2. keyPressEvent handler: Direct call to `_toggle_persist()`

Both handlers fired on keypress, causing double-toggle that canceled itself out.

**Fix:** Removed duplicate handler in `keyPressEvent()`. P key now handled only via QAction shortcut.

**File modified:** `ui/qt_window.py`

### Hardware Menu Labels

Updated Hardware menu submenus to use actual OS version numbers for clarity:
- "EYESY v2" → "EYESY OS v2.3"
- "EYESY v3" → "EYESY OS v3.1"

### Backup Scenes + Modes from Hardware

Added ability to backup all modes from hardware, not just Scenes.csv.

**New methods in `hardware/v2_connection.py`:**
- `backup_mode(mode_name, local_dir)` - Download single mode folder
- `_download_directory(remote_path, local_path)` - Recursive SFTP download
- `backup_all_modes(local_dir, progress_callback)` - Download all modes with progress

**Menu:** Hardware > EYESY OS v2.3 > Backup Scenes + Modes from Hardware

**Backup location:** `~/Documents/EYESY Backups/<timestamp>/`
- `Scenes_backup_YYYYMMDD_HHMMSS.csv`
- `Modes/Python/<mode folders>`

### Patchstorage Browser Badge Consistency

ETC platform modes now show `[v2]` badge (sea green) for consistency with EYESY platform modes that have detected OS versions.

**File modified:** `ui/patchstorage_browser.py`

### Future: Visual Comparison Testing

User has EYESY v2.3 hardware available for A/B comparison testing. Plan to record videos of emulator vs hardware running same modes to identify remaining visual differences. Key areas to compare:
- Persistence/trail behavior
- color_picker output
- Audio reactivity timing

---

## Recent Changes (Session 2026-01-24, Part 2)

### OSD Overlay Refinements

Refined the OSD color scheme and layout for visual hierarchy and consistency.

**Color scheme:**
| Element | Color |
|---------|-------|
| Labels | White `(255, 255, 255)` |
| Navigation values (Mode, Setlist, Scene) | Cyan `(100, 200, 255)` |
| Settings values (Input Gain, Tempo, OS, etc.) | Green `(0, 255, 0)` |
| Inactive/OFF states | Dark grey `(100, 100, 100)` |

**Knob bars:**
- Fill color unified with text value green
- Selected knob: lighter green `(50, 255, 50)` for accessibility
- Unselected: dimmer green `(0, 180, 0)`

**Input Level bar:**
- Aligned with text labels (x=10)
- Width matched to MIDI notes grid (288px)
- Added 3px spacing below label

### OSD Knob Bar Mouse Interaction

Added click-and-drag functionality to adjust knob values directly on the OSD.

**Features:**
- Click and drag vertically on any knob bar to adjust value
- Cursor changes to vertical resize on hover
- Yellow highlight border while dragging
- Selected knob updates for keyboard control
- Only active when OSD is visible (Tab pressed)

**Implementation:**
- `PygameWidget` mouse event handlers with coordinate transformation
- Hit-test rectangles built during OSD rendering
- Drag sensitivity: 200px vertical = full range (0.0 to 1.0)

### Keyboard Shortcuts Overlay Improvements

Improved legibility and visual balance of the help overlay (? key).

**Typography:**
- Key combos and descriptions: 16pt (was 12pt)
- Section headers: 12pt grey (visual hierarchy)
- Key combos: green, descriptions: white

**Spacing:**
- Key combo spacing: `Shift + S`, `Cmd + R` (not `Shift+S`)
- Added fullscreen shortcuts: `fn + F` (toggle), `Esc` (exit)

**Layout:**
- Box size: 620×320 (balanced with content)
- "Press ? to close" aligned with horizontal rule

### MIDI Channel Dropdown

- Channel 1 labeled as "1 (Hardware Default)" to match EYESY hardware
- Omni remains first for software convenience

### Native macOS Fullscreen

Switched from custom fullscreen toggle to native macOS fullscreen behavior.

**Shortcuts:**
- `fn + F` (or 🌐 + F): Toggle fullscreen
- Green window button: Toggle fullscreen
- `Esc`: Exit fullscreen
- `Cmd + Q`: Quit app (Esc no longer quits)

**Removed:**
- Custom "Toggle Fullscreen" menu item (was Cmd+F, then ⌃⌘F)
- `_is_fullscreen` state variable
- `_toggle_fullscreen()` method

**Files modified:** `ui/qt_window.py`

---

## Recent Changes (Session 2026-01-24)

### v2/v3 Mode Separation in Scene Manager

Added clear labeling and validation to prevent mixing v2 modes into v3 setlists (and vice versa).

**New features:**
1. **Setlist labels** - Show OS version with color: `Band A [v3] - 5 scenes`
2. **Scene labels** - Each scene shows colored OS badge next to mode name
3. **Mismatch validation** - Warning dialog when adding mode to mismatched setlist
4. **New setlist dialog** - Now includes OS version picker (v2/v3)
5. **Warning toggle** - Menu option to disable mismatch warnings for software-only users

**Files modified:**
- `config/settings.py` - Added `scenes.warn_version_mismatch` setting
- `ui/qt_window.py` - Setlist/scene labels, validation dialogs, menu toggle

**Color scheme** (matches GitHub/Patchstorage browsers):
- v2: `#2e8b57` (sea green)
- v3: `#4169e1` (royal blue)

---

## Recent Changes (Session 2026-01-23, Part 3)

### Unified Scene System

Replaced the separate "Setlists" (mode names only) and "Scenes" (temp knob presets) features with a unified **Scene System** that matches EYESY hardware terminology.

**Problems solved:**
- Old setlists only stored mode names (no knobs, persist, palette)
- Old scenes only stored 5 knob values (no mode, lost on quit)
- Neither matched hardware "Scenes" format

**New system:**
- **Scene** = Complete visual state (mode + knobs + persist + palette)
- **Setlist** = Ordered list of scenes (one per band/project)
- Hardware-matching behavior: Shift+S saves (appends), Shift+D deletes
- Navigate scenes with `[` and `]` (each loads full state)
- Settings persistence for active setlist and scene index

**Files created:**
- `ui/scene_manager.py` - Scene, SceneCollection, SceneManager classes
- `core/scene_export.py` - v2 CSV and v3 folder export/import

**Files modified:**
- `config/settings.py` - Added `scenes.active_collection`, `scenes.active_index`
- `ui/qt_window.py` - Replaced setlist menu with Scenes menu, updated keyboard handlers

**Tested:**
- Imported user's v2.3 hardware backup (39 scenes from Scenes.csv)
- Imported C&G-converted v3 folder (39 scenes from scene-NNNN/ structure)

---

## Recent Changes (Session 2026-01-23, Part 2)

### MIDI Controller Support (Now Working)

MIDI support was implemented but had several bugs preventing it from working. All fixed:

1. **Device selection crash** - `_midi_device_actions` dictionary was never initialized. Fixed by initializing it in `_update_midi_menu()` and populating with device actions.

2. **Events not polled** - `controller_manager.update()` was never called in the render loop. Added call in `_render_frame()` with `_process_midi_events()` handler.

3. **Channel "Omni" bug** - Used `0` for omni mode but MIDI channels are 0-indexed, so it only listened to channel 1. Changed to `-1` for true omni (all channels).

4. **Missing event fields** - Added `note_number` and `note_velocity` fields to `ControllerEvent` dataclass. Added `NOTE_OFF` event type.

**Files modified:**
- `controllers/base.py` - Added NOTE_OFF, note_number, note_velocity
- `controllers/generic_midi.py` - Fixed channel logic, added set_channel()
- `controllers/manager.py` - Added set_midi_device(), set_midi_channel()
- `ui/qt_window.py` - Implemented device selection, event polling

**Tested with:** Akai LPK25 (keys), Akai LPD8 (pads)

### Controllers Menu Cleanup

Removed "Keyboard" and "Mouse" from Controllers menu. These were confusing:
- Keyboard shortcuts (1-5, arrows, space) always work regardless of setting
- Mouse controller had no visible UI (virtual knobs were never rendered)

Controllers menu now only shows:
- MIDI Device (submenu)
- MIDI Channel (submenu)
- Trigger Source (submenu)
- Enable Ableton Link

### Settings Persistence (Controller State)

All controller settings now persist across app restarts:

| Setting | Behavior |
|---------|----------|
| MIDI Device | Saved on selection, auto-reconnects on startup |
| MIDI Channel | Saved on selection, restored on startup |
| Trigger Source | Saved on selection (audio/link_quarter/link_eighth/midi_clock_quarter/midi_clock_eighth/midi_notes) |
| Link Enabled | Saved on toggle, re-enables Link on startup |
| Window Size | Saved on resize, restored on startup |

**Implementation:** Added properties to `config/settings.py`, load in `__init__`, save on change, restore in `start()`.

### OSD Improvements

1. **Added MIDI Device display** - Shows "MIDI Device: LPK25" or "None"

2. **Improved knob visualization:**
   - Doubled bar height (60px)
   - Added numeric value below each bar (e.g., "0.50")
   - Increased column spacing for readability
   - Bars aligned with "Knobs:" label on same line
   - Values centered under bars

3. **MIDI notes grid:**
   - Added spacing between label and grid
   - Left-aligned grid with text (x=10)

### Help Overlay Fix

`_render_help()` was defined but never called in render loop. Added call when `_help_visible` is True. Press **?** (Shift+/) to toggle.

Updated help to show **Cmd+R** instead of **R** for reload mode (matches menu shortcut).

### Recent Grabs Viewer Enhancement

Added selection and drag-to-Finder support in the Recent Grabs dialog (File > View Recent Grabs):

| Feature | Description |
|---------|-------------|
| **Selection** | Click thumbnail to select (blue border), Cmd+Click for multi-select |
| **Delete** | "Delete Selected" button removes selected screenshots with confirmation |
| **Drag to Finder** | Drag any thumbnail to Finder to copy the full-resolution PNG file |
| **Visual feedback** | Hover effects, open-hand cursor, instructions hint at top |

**Implementation:**
- `DraggableImageLabel` class - Custom QLabel supporting drag-and-drop with file URLs
- Selection state tracked in `_selected_items` set
- `QDrag` with `QMimeData.setUrls()` for Finder integration

**Files modified:** `ui/qt_window.py` (GrabsViewerDialog class)

### Exponential Audio Gain Curve

Audio input gain now uses an exponential (quadratic) curve to better match hardware feel. The previous linear gain wasn't "hot" enough even at 200%.

| Display | Actual Gain | Notes |
|---------|-------------|-------|
| 0% | 0x | Silent |
| 50% | 0.25x | Quarter volume |
| 100% | 1x | Unity gain |
| 141% | ~2x | Double volume |
| 200% | 4x | Maximum boost |

**Formula:** `actual_gain = (display_percent / 100)²`

**UI improvements:**
- Added QDoubleSpinBox alongside slider for exact value input (e.g., type "175.5%")
- Slider and spinbox stay in sync
- Display range remains 0-200% for intuitive control
- **Live preview:** Gain and threshold changes apply immediately as you adjust sliders
- **Cancel restores:** Original values restored if you cancel the dialog

**Files modified:**
- `audio/manager.py` - Added `display_to_actual_gain()`, stores both display and actual values
- `audio/base.py` - Updated gain clamp to allow 0-4x (was 0-2x)
- `ui/qt_window.py` - Updated `AudioSettingsDialog` with spinbox, live preview, cancel restore

### OSD Trigger Indicator Fix

The "Trigger: ON/OFF" indicator in the OSD now works correctly:

**Problems fixed:**
1. **Always showed OFF** - The OS layer's `post_draw()` was resetting the trigger before the OSD could read it
2. **Too fast to read** - Trigger only lasted one frame (33ms)

**Solution:**
- Save trigger state BEFORE `post_draw()` resets it
- Hold ON state for 300ms so it's readable
- Shows green "ON" when Space is pressed, audio triggers, MIDI notes, or Link beats

**Files modified:** `ui/qt_window.py`

### Custom OS Removed

Removed "Custom" OS option from menus and code. It was stubbed only (no implementation). Will revisit after v2 and v3 are solid.

**Files modified:** `os_layer/factory.py`, `os_layer/__init__.py`, `ui/native_menu.py`, `ui/qt_window.py`, `main.py`, `main_qt.py`, `README.md`

---

## Recent Changes (Session 2026-01-23, Part 1)

### Meta-Mode Support (Randomizer)

Meta-modes like "Randomizer O+-TR 2" dynamically load and execute other modes. This required several fixes:

1. **Call setup() during preload** - `preload_all_modes()` now accepts `screen` and `os_obj` parameters and calls each mode's `setup()` function to initialize global variables. Without this, modes called by Randomizer would crash with `NameError` (e.g., "x110 is not defined").

2. **Save/restore OS state during preload** - `preload_all_modes()` saves and restores `mode_root` and `auto_clear` so that calling setup() on all modes doesn't corrupt state.

3. **Adaptive draw wrappers** - Mode draw functions are wrapped to handle both v2-style `draw(screen, etc)` and v3-style `draw(eyesy)` calling conventions.

4. **pygame.display.set_mode() for image loading** - Added dummy display initialization so `pygame.image.load().convert()` and `.convert_alpha()` work (required by modes that load images in setup).

**Files modified:**
- `core/mode_loader.py:342-429` - `preload_all_modes()` implementation
- `main_qt.py:104-108` - pygame display initialization
- `main_qt.py:161` - pass surface and OS to preload
- `ui/qt_window.py` - pass surface and OS after OS switch and mode refresh

### Randomizer + Persist Behavior

Randomizer has a "veil" effect controlled by **Knob 4** (lines 157-161 of its main.py):
```python
veil = pygame.Surface((1280,720))
veil.set_alpha(int(etc.knob4 * 200))
veil.fill((etc.bg_color[0],etc.bg_color[1],etc.bg_color[2]))
screen.blit(veil, (0,0))
```

**Knob 4 controls trails opacity:**
- **Knob 4 = 0** → veil alpha 0 (transparent) → **full persistence** (modes layer at full brightness)
- **Knob 4 = 1** → veil alpha 200 → **rapid fade** (exponential decay of older content)

**To get dense layered visuals like official Patchstorage screenshots:**
1. Enable Persist (P key)
2. Set Knob 4 to 0 (fully left)

### Color Bars Mode Fix

**Problem:** The bundled Color Bars mode was manipulating `auto_clear` based on Knob 5. When Randomizer randomly selected Color Bars with a low Knob 5 value, it would set `auto_clear = True`, killing persist for all subsequent modes.

**Fix:** Removed `auto_clear` manipulation from Color Bars (V2 and V3). The mode now:
- Leaves persist control to the user (P key)
- Uses Knob 5 for optional fade effect only (visible when persist is on)

**Design principle:** Modes should NOT manipulate `auto_clear`. This matches C&G hardware behavior where persist is user-controlled, not mode-controlled. Modes developed in the emulator should transfer cleanly to real hardware.

**Files modified:**
- `modes/V2/S - Color Bars/main.py`
- `modes/V3/S - Color Bars/main.py`

### Knob Settings Persistence

**Problem:** Knob values were only saved on app exit. If the app crashed or was force-quit, knob positions were lost.

**Fix:** Knob values now update in settings immediately when changed via:
- Keyboard (1-5 to select, Up/Down arrows to adjust)
- Mouse controller (drag knobs)
- MIDI controller events

Settings are written to disk on normal app exit.

**Files modified:**
- `core/emulator.py:355-358` — Added `settings.set_knob()` in `_process_controller_events()`
- `ui/qt_window.py:1649-1660` — Added `settings.set_knob()` in keyboard Up/Down handling

### Typography & OSD Improvements
1. **JetBrains Mono font** - Replaced system monospace font with JetBrains Mono for improved legibility at small sizes. Font bundled in `assets/fonts/` with OFL license (`ui/qt_window.py:1165-1173`).

2. **Separate Help overlay** - Keyboard shortcuts moved from main OSD to dedicated Help overlay:
   - **Tab key**: Main OSD shows status only (mode, knobs, levels, trigger, settings, MIDI notes)
   - **? key**: Help overlay shows two-column keyboard shortcuts reference
   - Both overlays toggle independently
   - Centered on screen, clears properly when hidden (no persistence artifacts)
   - Implementation: `_render_help()` method, `_toggle_help()`, `_help_visible` state (`ui/qt_window.py:1380-1478`)

---

## Recent Changes (Session 2026-01-22)

### Window and Display
1. **Resizable window with adaptive aspect ratio** - Window aspect ratio matches the selected video resolution (16:9, 4:3, or 3:2) using macOS native API (`NSWindow.setContentAspectRatio_()`). Adapts automatically when resolution is changed via View > Video Resolution. Requires `pyobjc-framework-Cocoa`.
2. **Native resolution rendering** - Modes always render at 1280x720, then scaled to fill window (`ui/qt_window.py:30-75`). Video Resolution setting changes window shape only, not rendering surface.
3. **Minimum window size** - Adapts to aspect ratio: 640px wide, height computed from ratio + status bar (e.g., 640x510 for 4:3, 640x390 for 16:9).
4. **Locked FPS to 30** - FPS is now a constant `EYESY_FPS = 30` matching EYESY hardware, not configurable (`config/settings.py:9`, `163-165`). Note: Measured FPS may vary slightly (~31) due to Qt timer precision.
5. **PyObjC dependency** - Added `pyobjc-framework-Cocoa>=10.0` to requirements.txt for macOS native window features.

### Future: Frame Rate Precision for Syphon/OBS Integration

**Problem:** Qt's `QTimer` has ~1ms precision variance, causing measured FPS to waver around 30-31. When piping frames to OBS or other apps expecting exactly 30 FPS via Syphon, this can cause:
- Occasional frame drops (1 per second if producing at 31 FPS)
- Subtle judder in recordings
- Sync drift over long sessions

**Options to revisit:**
1. **High-precision timer with drift compensation** - Track cumulative drift and adjust next frame timing to stay on target average
2. **VSync/display-linked timing** - Sync frame production to display refresh (may require different Qt surface type)
3. **Pull model (Syphon-driven)** - Let receiving app request frames rather than pushing at fixed rate
4. **Accept variance** - For live visuals, ~1 FPS variance is often imperceptible; only matters for recording
5. **Frame timestamping** - Produce frames with timestamps, let receiver handle interpolation/dropping

**Recommendation:** Start with option 1 (drift compensation) when implementing Syphon. If issues persist, explore option 3 (pull model).

### Future: Hardware Scene Export/Import Testing

**Goal:** Verify scenes can round-trip between emulator and real EYESY hardware.

**Test scenarios:**
1. **Export from emulator → load on v2 hardware**
   - Export setlist as v2 CSV (Scenes.csv)
   - Copy to EYESY USB drive
   - Verify scenes load and play correctly

2. **Export from emulator → load on v3 hardware**
   - Export setlist as v3 folder structure
   - Verify folder naming convention works (currently `scene-NNNN/`, may need `1/`, `2/`, `3/`)
   - Verify `scene.json` format is compatible
   - Check if `scene.jpg` thumbnails display (hardware may regenerate)

3. **Export from hardware → import to emulator**
   - Copy Scenes.csv (v2) or Scenes folder (v3) from hardware
   - Import into emulator
   - Verify modes load and knob values match

**Open questions:**
- v3 folder naming: official converter uses `1/`, `2/`, `3/` but hardware may accept `scene-NNNN/`
- Thumbnail size: hardware generates its own, emulator uses 320x180 (16:9)
- Scene numbering: verify alphabetical vs numeric ordering

### OSD Overlay Fixes
1. **Tab key toggle** - Fixed double-toggle bug where Tab was handled by both QAction shortcut and `event()` override. Now handled only in `event()` (`ui/qt_window.py:1336-1341`).
2. **OSD independence from modes** - OSD now renders with solid black background and clears its area when hidden, preventing mode effects (like Color Bars persistence) from causing OSD fade artifacts (`ui/qt_window.py:1103-1112`, `1319-1327`).

### Mode Compatibility Fixes
3. **auto_clear reset on mode switch** - Modes that set `auto_clear=False` (like Color Bars) no longer affect other modes. Reset happens before each mode's `setup()` (`ui/qt_window.py:1054-1056`).
4. **Python 2 to 3 conversion** - Added automatic conversion of Python 2 `print` statements to Python 3 `print()` function calls, allowing official C&G v2 modes to run without modification (`core/mode_loader.py:16-45`).
5. **v3 OS layer additions** - Added missing APIs that official v3 modes expect: `xres`, `yres`, `mode_root`, `color_picker_bg()` (`os_layer/os_v3.py:231-263`).
6. **mode_root wiring** - Set `mode_root` before calling `setup()` so modes can find their assets (`ui/qt_window.py:1051-1052`).

### GitHub Downloader Fix
7. **Recursive subdirectory download** - Fixed downloader to recursively download subdirectories (like `Images/`, `Font/`, `Logo/`). Previously only downloaded files, ignoring folders (`ui/github_browser.py:163-210`).

### Patchstorage Browser (New)
8. **Community mode browser** - New dialog to browse and download modes from Patchstorage.com (`ui/patchstorage_browser.py`). Access via File > Browse Patchstorage... (Cmd+Shift+D).

   **Features:**
   - Browse ETC (v2) and EYESY platforms
   - Local filtering and sorting (only Platform change triggers API call)
   - Sort by downloads, likes, date, or name (local, instant)
   - Search by mode name or author (local, instant)
   - "Include WIP" checkbox - WIP modes shown in yellow with `[WIP]` label
   - "Downloaded" checkbox - downloaded modes shown in gray with `[Downloaded]` label
   - Checkbox states persist across sessions (saved to config)
   - Download count and like indicators
   - Auto-detects OS version (v2/v3) by scanning `main.py` for API signatures
   - Filters out openFrameworks/Lua modes (not compatible with pygame emulator)
   - **Remove Selected** - delete downloaded modes from local storage
     - Detects if modes have been modified (timestamp check)
     - Shows warning listing modified modes before deletion
   - Retry logic with backoff (3 attempts, 1s/2s delays) for transient network errors
   - Improved error messages showing HTTP status codes

   **API Details:**
   - ETC platform ID: 662 (always v2)
   - EYESY platform ID: 6398 (mixed v2/v3, auto-detected)
   - Endpoint: `https://patchstorage.com/api/beta/patches`
   - Uses PHP-style array notation (`platforms[]`, `states[]`) per API spec

### Mode Fixes
8. **Image + Circle mode** - Downloaded missing images from C&G GitHub repo (`modes/V2/T - Image + Circle - Img/Images/`).
9. **They Want Blood Brand** - Fixed `color_picker_bg()` usage (it's a setter, doesn't return a value).

---

## Recent Changes (Session 2026-01-21)

1. **Fixed modes not loading** - User config had stale path pointing to compiled app bundle
2. **Renamed starter modes** to match C&G convention:
   - `S_AudioWaveform` → `S - Audio Waveform`
   - `S_CircleGrid` → `S - Circle Grid`
   - `S_ColorBars` → `S - Color Bars`
3. **Added modes_path validation** in `main_qt.py:328-356` - validates V2/V3 structure exists

---

## Development Quick Reference

### Run in Development
```bash
cd /path/to/eyesy-synth-v2-emulator
source venv/bin/activate
python main_qt.py                    # With saved audio device
python main_qt.py --test-signal sine # No audio hardware needed
python main_qt.py --os v2            # Force OS v2.3
```

### Common Tasks

| Task | Command/File |
|------|--------------|
| Add controller | Create class in `controllers/`, register in `manager.py` |
| Modify audio pipeline | `audio/ring_buffer.py` (no allocations!) |
| Add UI component | `ui/qt_window.py` or create new in `ui/` |
| Debug modes | Press `Cmd+R` to hot reload, check console for errors |

### Testing Without Audio Hardware
```bash
python main_qt.py --test-signal sine   # Sine wave
python main_qt.py --test-signal noise  # White noise
python main_qt.py --test-signal pulse  # Rhythmic pulse
```

---

## Non-Goals (Explicit)

- Browser/web deployment (modes are pygame scripts)
- Mobile support
- Video output/recording (future consideration)
- Network streaming

---

## Resume Checklist for New Sessions

1. Read this file first
2. Check `~/Library/Application Support/Pysey/config.json` for current settings
3. Run `python main_qt.py --test-signal sine` to verify app works
4. Check console output for "Found X modes" to verify mode loading
5. If modes not found, check `modes_path` in user config points to valid location with V2/V3 folders
6. Test Tab key toggles OSD on/off cleanly (even on modes with persistence like Color Bars)
7. Test ? key toggles Help overlay with keyboard shortcuts
8. Test mode switching doesn't carry over persist effects (unless P key is pressed)
9. If MIDI device connected, verify it appears in Controllers > MIDI Device menu
10. Verify settings persist: change window size, restart app, confirm size restored
11. Test Scenes menu: create setlist, save current state as scene, navigate with `[` and `]`
12. Test scene shortcuts: Shift+S to save new scene, Shift+D to delete current scene
