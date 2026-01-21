# CLAUDE.md - AI Session Context

> Read this first when resuming work on this project.

## Project Summary

**EYESY Video Synthesizer Emulator** - A macOS desktop application that emulates the Critter & Guitari EYESY video synthesizer hardware. Runs official EYESY modes (pygame-based Python scripts) with audio-reactive visuals.

## Architecture Decision

**Choice:** Native pygame desktop application
**Rationale:** EYESY modes are pygame Python scripts. A desktop app allows modes to run unmodified without transpilation. Direct system audio access for low-latency reactivity.

**Rejected alternatives:**
- Web app (would require rewriting all modes, browser audio latency issues)
- Electron wrapper (unnecessary complexity, pygame handles display)

## Project Structure

```
eyesy-synth-v2-emulator/
├── main.py              # CLI entry point, Cocoa initialization
├── core/                # Main loop, mode loading, screen management
├── os_layer/            # EYESY OS API (v2.1 ETC, v3.1 Eyesy, Custom stub)
├── audio/               # Real-time audio (lock-free ring buffer, sources)
├── controllers/         # Input handling (keyboard, mouse, MIDI)
├── ui/                  # Overlay components + native macOS menus
│   ├── native_menu.py   # PyObjC NSMenu wrapper for macOS menu bar
│   └── menu_actions.py  # Thread-safe action dispatcher
├── sync/                # Tempo synchronization
│   └── link_manager.py  # Ableton Link integration
├── config/              # Settings persistence
├── modes/               # User modes (3 demos included)
└── setup.py             # py2app build configuration
```

## Key Technical Decisions

### Audio System
- **Lock-free ring buffer** for real-time safety (no allocations in audio callback)
- **sounddevice** library for cross-platform audio input
- Supports system audio via virtual devices (Loopback, BlackHole)
- 100-sample buffer matching EYESY hardware format

### OS Layer Abstraction
- `EyesyOS` base class defines mode API
- `Eyesy` (v3.1): stereo audio, `trig`, `auto_clear`, palette-based colors
- `ETC` (v2.1): mono audio, `audio_trig`, simple HSV color picker
- `CustomOS`: stub for future hybrid features (FFT, beat detection)
- Runtime switching via F1/F2 keys

### Mode Compatibility
- Modes are folders containing `main.py` with `setup()` and `draw()` functions
- Dynamic import with error isolation
- Hot reload support (R key)

### Native macOS Menu System
- **Architecture:** Cocoa NSMenu runs on main thread, pygame runs on render thread
- **Communication:** Thread-safe Queue-based messaging between menu and emulator
- **Pattern:** Menu actions → `MenuActionDispatcher` queue → Emulator processes in main loop
- **Key files:** `ui/native_menu.py` (PyObjC wrapper), `ui/menu_actions.py` (dispatcher)
- **Fallback:** Keyboard shortcuts still work when menus unavailable

## Dependencies

```
pygame>=2.5.0               # Display and graphics
sounddevice>=0.4.6          # Audio input (PortAudio wrapper)
numpy>=1.24.0               # Audio buffer processing
mido>=1.3.0                 # MIDI input
python-rtmidi>=1.5.0        # MIDI backend
pyobjc-framework-Cocoa>=10.0 # Native macOS menus (macOS only)
# aalink (optional)          # Ableton Link support
```

## Platform Compatibility

- **Primary target:** macOS (tested design for Sequoia 15.x)
- **Should work:** Linux, Windows (pygame/sounddevice are cross-platform)
- **Audio permissions:** macOS requires microphone permission for live input

## Non-Goals (Explicit)

- Browser/web deployment
- Mobile support
- Video output/recording (future consideration)
- Network streaming
- Plugin sandboxing beyond Python's import isolation

## Resume Context for Future Sessions

When continuing development:

1. **To add new OS features:** Modify `os_layer/os_custom.py` (stubbed for FFT, beat detection)
2. **To add controller support:** Create new class in `controllers/`, register in `manager.py`
3. **To modify audio pipeline:** `audio/ring_buffer.py` is real-time critical - no allocations
4. **To test:** `python main.py --test-signal sine` runs without audio hardware

## Current State (as of implementation)

- ✅ Core emulator loop functional
- ✅ OS v2.1 and v3.1 implementations complete
- ✅ Audio subsystem with lock-free buffer
- ✅ Keyboard, mouse, MIDI controllers
- ✅ UI overlay with mode browser, audio settings
- ✅ Native macOS menu bar (File, Audio, OS, View, Controllers)
- ✅ Thread-safe menu action dispatcher
- ✅ 3 demo modes included
- ✅ Ableton Link manager (requires aalink library)
- ⏸️ CustomOS advanced features (FFT, beat detection) - stubbed only
- ⏸️ Push 3 / Move mappings - implemented but untested on hardware
- ⏸️ Native preference windows - placeholder implementations

## File Purposes (Quick Reference)

| File | Purpose |
|------|---------|
| `main.py` | CLI argument parsing, Cocoa init, app bootstrap |
| `core/emulator.py` | Main loop, component orchestration, menu handling |
| `core/mode_loader.py` | Dynamic Python module loading |
| `os_layer/base.py` | Abstract API that modes program against |
| `os_layer/os_v3.py` | Primary implementation (Eyesy class) |
| `audio/ring_buffer.py` | Lock-free SPSC queue for audio thread |
| `audio/microphone.py` | sounddevice input wrapper |
| `controllers/manager.py` | Input routing and controller switching |
| `ui/overlay.py` | Composites all UI components |
| `ui/native_menu.py` | PyObjC NSMenu wrapper for macOS menu bar |
| `ui/menu_actions.py` | Thread-safe queue for menu→emulator communication |
| `sync/link_manager.py` | Ableton Link tempo synchronization |
| `setup.py` | py2app build configuration |

## Commands

```bash
# List audio devices
python main.py --list-devices

# Run with test signal (no mic needed)
python main.py --test-signal sine

# Run with specific audio device
python main.py --audio-device "BlackHole 2ch"

# Run with official EYESY modes
python main.py --modes-path ~/EYESY_Modes_OSv3
```

## Building Standalone App

The app can be packaged as a standalone `.app` for non-developers:

### py2app (Recommended for macOS)

Better native menu integration:

```bash
# Setup
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt py2app

# Build
python setup.py py2app
```

### PyInstaller (Cross-platform)

```bash
# Setup
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt pyinstaller

# Build
python build_app.py
```

**Output:** `dist/EYESY Emulator.app` (~37 MB)

**Distribution:**
```bash
cd dist && zip -r "EYESY-Emulator-macOS.zip" "EYESY Emulator.app"
```

**First launch (Gatekeeper bypass):** Right-click → Open → Open

### Build Files

| File | Purpose |
|------|---------|
| `setup.py` | py2app build configuration (recommended) |
| `build_app.py` | PyInstaller build script |
| `EYESY Emulator.spec` | PyInstaller spec (auto-generated) |

### Bundled vs User Data

- **Bundled** (read-only, in app): `modes/`, `config.json`
- **User data** (writable): `~/Library/Application Support/EYESY Emulator/`
- **User modes**: `~/EYESY_Modes/` (auto-detected)

## Adding Modes

### Mode Locations (Priority Order)

1. `--modes-path` CLI argument (highest priority)
2. `~/EYESY_Modes/` (user modes folder)
3. Bundled `modes/` folder (3 demos included)

### Mode Structure

```
ModeName/
└── main.py          # Must have draw(eyesy) function
```

### Minimal Mode Template

```python
import pygame

def setup(eyesy):
    """Optional: called once on load."""
    pass

def draw(eyesy):
    """Required: called every frame at 30 FPS."""
    # Knobs: eyesy.knob1-5 (0.0 to 1.0)
    # Audio: eyesy.audio_in (100 samples, numpy array)
    # Trigger: eyesy.trig (bool)
    # Color: eyesy.color_picker(0.5) → (R, G, B)
    # Screen: eyesy.screen (pygame.Surface, 1280x720)

    level = abs(eyesy.audio_in).mean()
    color = eyesy.color_picker(eyesy.knob1)
    radius = int(50 + level * 300)

    pygame.draw.circle(eyesy.screen, color, (640, 360), radius)
```

### Mode API Quick Reference

| Property | Type | Description |
|----------|------|-------------|
| `knob1`-`knob5` | float | 0.0 to 1.0 |
| `audio_in` | ndarray | 100 samples, left channel |
| `audio_in_r` | ndarray | 100 samples, right channel (v3) |
| `trig` | bool | True on trigger (v3) |
| `audio_trig` | bool | True on trigger (v2) |
| `screen` | Surface | 1280x720 pygame surface |
| `auto_clear` | bool | Set False for trails |
| `color_picker(v)` | method | Returns RGB tuple |

### Hot Reload

Press **R** to reload current mode after editing. No restart needed.
