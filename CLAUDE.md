# CLAUDE.md - AI Session Context

> **Read this first when resuming work on this project.**

## Project Summary

**EYESY Video Synthesizer Emulator** - A macOS desktop application that emulates the Critter & Guitari EYESY video synthesizer hardware. Runs official EYESY modes (pygame-based Python scripts) with audio-reactive visuals.

**Primary entry point:** `main_qt.py` (Qt-based window with native menus)
**Legacy entry point:** `main.py` (pygame fullscreen, less maintained)

---

## Current State (2026-01-21)

### What Works
- Core emulator loop at 30 FPS
- OS v2.1 (ETC) and v3.1 (Eyesy) mode compatibility
- Audio input via sounddevice (microphone, virtual devices like Loopback/BlackHole)
- Keyboard and mouse controls
- Native macOS menu bar (Qt-based)
- Mode browser and GitHub downloader for official C&G modes
- Settings persistence to `~/Library/Application Support/EYESY Emulator/config.json`
- Ableton Link tempo sync (requires `aalink` library)

### What's Partially Working
- MIDI controller support (implemented but needs hardware testing)
- Push 3 / Move mappings (implemented but untested)
- CustomOS with FFT/beat detection (stubbed only)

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
| Mode Loader | `core/mode_loader.py` | Dynamic Python module loading |
| OS v2.1 | `os_layer/os_v2.py` | ETC class (mono audio, `audio_trig`) |
| OS v3.1 | `os_layer/os_v3.py` | Eyesy class (stereo, `trig`, palettes) |
| Audio | `audio/manager.py` | Coordinates sources, ring buffer |
| Ring Buffer | `audio/ring_buffer.py` | Lock-free SPSC queue (real-time safe) |
| Settings | `config/settings.py` | JSON config with dot-notation access |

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
