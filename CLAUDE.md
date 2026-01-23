# CLAUDE.md - AI Session Context

> **Read this first when resuming work on this project.**

## Project Summary

**EYESY Video Synthesizer Emulator** - A macOS desktop application that emulates the Critter & Guitari EYESY video synthesizer hardware. Runs official EYESY modes (pygame-based Python scripts) with audio-reactive visuals.

**Primary entry point:** `main_qt.py` (Qt-based window with native menus)
**Legacy entry point:** `main.py` (pygame fullscreen, less maintained)

---

## Current State (2026-01-23)

### What Works
- Core emulator loop at 30 FPS
- OS v2.1 (ETC) and v3.1 (Eyesy) mode compatibility
- Meta-modes like Randomizer (dynamically load and execute other modes)
- Audio input via sounddevice (microphone, virtual devices like Loopback/BlackHole)
- Keyboard and mouse controls
- Native macOS menu bar (Qt-based)
- Mode browser and GitHub downloader for official C&G modes (including subdirectories)
- Patchstorage browser for community-contributed modes (auto-detects OS version)
- Settings persistence to `~/Library/Application Support/EYESY Emulator/config.json` (including knob positions)
- Ableton Link tempo sync (requires `aalink` library)
- Python 2 to Python 3 automatic conversion for official v2 modes
- OSD overlay (Tab key) works independently of mode effects

### What's Partially Working
- MIDI controller support (implemented but needs hardware testing)
- Push 3 / Move mappings (implemented but untested)
- CustomOS with FFT/beat detection (stubbed only)
- Ableton Link tempo sync (requires `pip install aalink`, see README)

### Known Issues
- Compiled app (`dist/EYESY Emulator.app`) is outdated - use dev mode
- User config may have stale `modes_path` pointing to old compiled app location

---

## Mode Folder Structure

The emulator expects modes organized by OS version:

```
modes/
├── V2/                      # OS v2.1 modes (ETC API)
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
└── Setlists/                # JSON setlist files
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
| Pygame Widget | `ui/qt_window.py:30-98` | Resizable display with 16:9 aspect ratio |
| Mode Loader | `core/mode_loader.py` | Dynamic Python module loading |
| OS v2.1 | `os_layer/os_v2.py` | ETC class (mono audio, `audio_trig`) |
| OS v3.1 | `os_layer/os_v3.py` | Eyesy class (stereo, `trig`, palettes) |
| Audio | `audio/manager.py` | Coordinates sources, ring buffer |
| Ring Buffer | `audio/ring_buffer.py` | Lock-free SPSC queue (real-time safe) |
| Settings | `config/settings.py` | JSON config with dot-notation access |

### Display Constants
| Constant | Value | Location |
|----------|-------|----------|
| Native resolution | 1280x720 | `PygameWidget.NATIVE_WIDTH/HEIGHT` |
| Aspect ratio | 16:9 | `PygameWidget.ASPECT_RATIO` |
| Frame rate | 30 FPS | `EYESY_FPS` in `config/settings.py` |
| Minimum window | 640x390 | `EyesyMainWindow.setMinimumSize()` |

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

---

## Settings

**User config location:** `~/Library/Application Support/EYESY Emulator/config.json`

```json
{
    "os_version": "v3",           // "v2" or "v3"
    "modes_path": "/path/to/modes",
    "audio": {
        "device": "Loopback Audio",
        "gain": 1.0,
        "trigger_threshold": 0.1
    },
    "knobs": {
        "knob1": 0.5, ...
    }
}
```

**Startup validation:** If saved `modes_path` doesn't have V2/V3 subfolders, falls back to bundled modes.

---

## Recent Changes (Session 2026-01-23)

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
1. **Resizable window with constrained 16:9 aspect ratio** - Window can be resized but is constrained to valid 16:9 sizes using macOS native API (`NSWindow.setContentAspectRatio_()`). This provides smooth resize behavior with no letterboxing or distortion. Requires `pyobjc-framework-Cocoa` (`ui/qt_window.py:1372-1400`).
2. **Native resolution rendering** - Modes always render at 1280x720, then scaled to window size (`ui/qt_window.py:30-75`).
3. **Minimum window size** - 640x390 (half of native + status bar) to prevent unusably small windows.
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
python main_qt.py --os v2            # Force OS v2.1
```

### Common Tasks

| Task | Command/File |
|------|--------------|
| Add new OS feature | Edit `os_layer/os_custom.py` |
| Add controller | Create class in `controllers/`, register in `manager.py` |
| Modify audio pipeline | `audio/ring_buffer.py` (no allocations!) |
| Add UI component | `ui/qt_window.py` or create new in `ui/` |
| Debug modes | Press `R` to hot reload, check console for errors |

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
- Code signing for distribution

---

## Resume Checklist for New Sessions

1. Read this file first
2. Check `~/Library/Application Support/EYESY Emulator/config.json` for current settings
3. Run `python main_qt.py --test-signal sine` to verify app works
4. Check console output for "Found X modes" to verify mode loading
5. If modes not found, check `modes_path` in user config points to valid location with V2/V3 folders
6. Test Tab key toggles OSD on/off cleanly (even on modes with persistence like Color Bars)
7. Test mode switching doesn't carry over persist effects (unless P key is pressed)
