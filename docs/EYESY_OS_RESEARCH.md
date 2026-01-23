# EYESY OS Research Documentation

> **Purpose:** Reference material for understanding EYESY OS versions, mode compatibility, scenes, palettes, and Patchstorage integration. Used to implement features in the EYESY emulator.

---

## Table of Contents
1. [Key Finding: v2/v3 Incompatibility](#key-finding-v2-and-v3-modes-are-not-cross-compatible)
2. [Complete API Reference](#complete-api-reference)
3. [Mode Conversion Guide](#mode-conversion-v2-to-v3)
4. [Scenes (not "Setlists")](#scenes-not-setlists)
5. [Color Palettes (v3 Feature)](#color-palettes-v3-feature)
6. [Patchstorage Integration](#patchstorage-integration)
7. [Official Resources](#official-resources)

---

## Key Finding: v2 and v3 Modes Are NOT Cross-Compatible

Modes written for OS v2.x will **not run** on OS v3.x and vice versa due to different API class names and attributes.

| Aspect | OS v2.x (ETC) | OS v3.x (Eyesy) |
|--------|---------------|-----------------|
| **Class name** | `ETC` | `Eyesy` |
| **Variable in draw()** | `etc` | `eyesy` |
| **Draw signature** | `def draw(screen, etc):` | `def draw(screen, eyesy):` |
| **Trigger attribute** | `etc.audio_trig` | `eyesy.trig` |
| **Python version** | Python 2 | Python 3.11 |
| **Audio channels** | Mono only | Stereo (L/R) |
| **Color system** | Basic HSV picker | Palette-based with LFO |

Running a v2 mode on v3 hardware results in:
```
AttributeError: 'Eyesy' object has no attribute 'audio_trig'
```

---

## Complete API Reference

### OS v2 (ETC Class)

#### Knob Values
```python
etc.knob1  # Float 0.0-1.0, maps to MIDI CC 21
etc.knob2  # Float 0.0-1.0, maps to MIDI CC 22
etc.knob3  # Float 0.0-1.0, maps to MIDI CC 23
etc.knob4  # Float 0.0-1.0, maps to MIDI CC 24
etc.knob5  # Float 0.0-1.0, maps to MIDI CC 25
```

#### Audio Input
```python
etc.audio_in  # List of 100 values, mono (merged L+R)
              # Range: -32,768 to +32,767 (16-bit signed)
```

#### Trigger
```python
etc.audio_trig  # Boolean - fires when:
                # - Audio exceeds ~80% threshold
                # - MIDI clock quarter/eighth notes
                # - MIDI notes received
                # - Hardware Trigger button pressed
```

#### Screen
```python
etc.xres  # Horizontal resolution (float), typically 1280
etc.yres  # Vertical resolution (float), typically 720
```

#### Color Functions
```python
etc.color_picker(knob_value)     # Returns RGB tuple from knob 0-1
etc.bg_color(knob_value)         # Sets background color (v2 naming)
# Note: In v2, this is etc.bg_color(), not etc.color_picker_bg()
```

#### Mode Info
```python
etc.mode       # Current mode name (string)
etc.mode_root  # File path to mode folder (string)
```

#### MIDI
```python
etc.midi_notes     # List of 128 booleans (note on/off states)
etc.midi_note_new  # Boolean - new note received this frame
```

#### Screenshots
```python
etc.lastgrab        # Full-size screenshot surface (1280×720)
etc.lastgrab_thumb  # Thumbnail surface (128×72)
```

### OS v3 (Eyesy Class)

#### Knob Values
```python
eyesy.knob1  # Float 0.0-1.0
eyesy.knob2  # Float 0.0-1.0
eyesy.knob3  # Float 0.0-1.0
eyesy.knob4  # Float 0.0-1.0, typically foreground color
eyesy.knob5  # Float 0.0-1.0, typically background color
```

#### Audio Input (Stereo!)
```python
eyesy.audio_in    # Left channel - List of 100 values
eyesy.audio_in_r  # Right channel - List of 100 values
                  # Range: -32,768 to +32,767 (16-bit signed)
```

#### Trigger
```python
eyesy.trig  # Boolean (NOT audio_trig!)
            # Sources: Audio > -5dB, MIDI Note, MIDI Clock, Button
```

#### Screen
```python
eyesy.xres  # Horizontal resolution
eyesy.yres  # Vertical resolution
```

#### Color Functions
```python
eyesy.color_picker(knob)              # Static color from palette
eyesy.color_picker_bg(knob)           # Sets background color
eyesy.color_picker_lfo(knob, rate=0.1)  # Animated color with LFO
                                        # First half of knob: hue
                                        # Second half: LFO rate
```

#### Persist/Auto-clear
```python
eyesy.auto_clear  # Boolean - Persist toggle state
                  # True = screen clears each frame
                  # False = frames accumulate (trails)
```

#### Mode Info
```python
eyesy.mode       # Current mode name (string)
eyesy.mode_root  # File path to mode folder (string)
```

#### MIDI
```python
eyesy.midi_notes     # List of 128 booleans
eyesy.midi_note_new  # Boolean - new note this frame
```

---

## Mode Conversion (v2 to v3)

### Python Language Changes

| Python 2 | Python 3 | Notes |
|----------|----------|-------|
| `print "text"` | `print("text")` | Function, not statement |
| `5/2 = 2` | `5/2 = 2.5` | Use `//` for integer division |
| `dict.keys()[0]` | `list(dict.keys())[0]` | Views, not lists |

### API Namespace Changes

| v2 (etc) | v3 (eyesy) | Notes |
|----------|------------|-------|
| `etc.` | `eyesy.` | Universal replacement |
| `etc.audio_trig` | `eyesy.trig` | Name shortened |
| `etc.bg_color()` | `eyesy.color_picker_bg()` | Name changed |
| N/A | `eyesy.color_picker_lfo()` | New in v3 |
| N/A | `eyesy.audio_in_r` | Right channel new in v3 |

### Common Migration Errors
- `NameError: name 'etc' is not defined` → Replace with `eyesy`
- `AttributeError: 'Eyesy' object has no attribute 'audio_trig'` → Use `eyesy.trig`
- `TypeError: 'dict_keys' object is not subscriptable` → Wrap in `list()`

---

## Scenes (not "Setlists")

> **Note:** The emulator currently uses "Setlists" terminology, but official EYESY uses "Scenes".

### What Scenes Store
- Mode selection
- All five knob values
- Persist Toggle state
- Color palette selection (v3)

### v2 Scene Storage
- Single file: `Scenes.csv`
- CSV format with comma-separated values
- Location: `/sdcard/Scenes/`

### v3 Scene Storage
- Folder-based structure
- Includes thumbnails
- Optional sequence files (knob automation)
- MIDI Program Change mapping available
- Location: `/sdcard/Scenes/` or USB drive

### Storage Locations
EYESY checks for USB drive on startup:
- **USB present**: Runs from USB (if it has Modes folder)
- **No USB**: Runs from internal SD card

Folder structure:
```
/sdcard/
├── Modes/     # Visual modes
├── Scenes/    # Saved scenes
├── Grabs/     # Screenshots (JPEG, 72 PPI)
└── System/    # Config files (palettes.json, etc.)
```

---

## Color Palettes (v3 Feature)

### Overview
OS v3 introduces a global palette system. All modes share the selected palette, which affects `color_picker()` and `color_picker_bg()` output.

### Palette JSON Format

Location: `/sdcard/System/palettes.json`

```json
[
  {
    "name": "My Palette",
    "a": [0.5, 0.5, 0.5],
    "b": [1, 1, 1],
    "c": [1, 1, 1],
    "d": [0, 0.33, 0.67]
  },
  {
    "name": "Another Palette",
    "a": [0.55, 0.09, 0.09],
    "b": [-0.75, -1.12, -1.46],
    "c": [5, 4.03, 2.71],
    "d": [0, 0.33, 0.67]
  }
]
```

**Critical:** File must be a JSON array `[...]` with multiple palette objects.

### Cosine Wave Parameters

Colors are generated using cosine functions. Each array `[R, G, B]` represents:

| Parameter | Array | Description |
|-----------|-------|-------------|
| Offset | `a` | Base color offset |
| Amplitude | `b` | Color range/intensity |
| Frequency | `c` | Color cycle frequency |
| Phase | `d` | Color cycle phase shift |

Formula (per channel): `color = a + b * cos(2π * (c * t + d))`

### Palette Picker Tool
- URL: https://critterandguitari.github.io/cg-docs/EYESY/palette_picker/
- Visual editor with sliders for all parameters
- "Copy JSON" button for easy export
- Paste into `palettes.json`

### Default Palette
The first palette in OS v3 is the original EYESY (OS v2.3) color palette, which includes built-in color randomization.

---

## Patchstorage Integration

### Platform IDs
| Platform | ID | Notes |
|----------|-----|-------|
| ETC | 662 | All modes are v2 compatible (original hardware) |
| EYESY | 6398 | **Mixed v2/v3** — requires syntax detection |

### API Endpoints
- **Base URL:** `https://patchstorage.com/api/beta`
- **List patches:** `GET /patches?platforms[]={id}&per_page=50&page={n}`
- **Patch details:** `GET /patches/{id}` — includes file download URLs

### State IDs
| State | ID | Display |
|-------|-----|---------|
| Ready to Go | 151 | Normal |
| Work in Progress | 150 | `[WIP]` badge |
| Help Needed | 149 | Not fetched |
| Inactive | 1098 | Not fetched |

### OS Version Detection Logic

Used in emulator's `detect_os_version()` function:

```python
# v2 indicators (ETC API)
", etc)" in content    # Function signature
"(etc)" in content
"(etc," in content
"audio_trig" in content  # v2-specific attribute
"etc." in content        # Class reference

# v3 indicators (Eyesy API)
", eyesy)" in content  # Function signature
"(eyesy)" in content
"(eyesy," in content
"eyesy." in content    # Class reference (but not "etc.")
```

---

## Official Resources

### Documentation
| Resource | URL |
|----------|-----|
| OS v2 Manual | https://critterandguitari.github.io/cg-docs/EYESY/ey_os_2/ |
| OS v3 Manual | https://critterandguitari.github.io/cg-docs/EYESY/ey_os_3/ |
| Mode Conversion Guide | https://critterandguitari.github.io/cg-docs/EYESY/mode_coversion/ |
| Scene Converter | https://critterandguitari.github.io/cg-docs/EYESY/scene_converter/ |
| Palette Picker Tool | https://critterandguitari.github.io/cg-docs/EYESY/palette_picker/ |

### GitHub Repositories
| Repository | Purpose |
|------------|---------|
| [EYESY_OS](https://github.com/critterandguitari/EYESY_OS) | OS source code (v3, `master` branch) |
| [EYESY_Modes_Pygame](https://github.com/critterandguitari/EYESY_Modes_Pygame) | Official v2 modes (~60) |
| [EYESY_Modes_OSv3](https://github.com/critterandguitari/EYESY_Modes_OSv3) | Official v3 modes (~150) |

### GitHub API Endpoints
```
https://api.github.com/repos/critterandguitari/EYESY_OS/contents/engines/python
https://api.github.com/repos/critterandguitari/EYESY_Modes_Pygame/contents
https://api.github.com/repos/critterandguitari/EYESY_Modes_OSv3/contents
```

### Raw File Access
```
# v2 mode example
https://raw.githubusercontent.com/critterandguitari/EYESY_Modes_Pygame/master/S%20-%20Oscilloscope/main.py

# v3 mode example
https://raw.githubusercontent.com/critterandguitari/EYESY_Modes_OSv3/main/S%20-%20Oscilloscope/main.py

# OS v3 engine
https://raw.githubusercontent.com/critterandguitari/EYESY_OS/master/engines/python/eyesy.py
https://raw.githubusercontent.com/critterandguitari/EYESY_OS/master/engines/python/main.py
```

### Community Resources
| Resource | URL |
|----------|-----|
| C&G Main Site | https://www.critterandguitari.com/eyesy |
| C&G Forum | https://forum.critterandguitari.com/ |
| OS v3 Announcement | https://forum.critterandguitari.com/t/new-eyesy-os-v3-0/10911 |
| OS v3 Blog Post | https://www.critterandguitari.com/blog/major-eyesy-os-update |
| Palettes.json Example | https://forum.critterandguitari.com/t/example-for-palettes-json/11203 |
| Patchstorage EYESY | https://patchstorage.com/platform/eyesy/ |
| Patchstorage ETC | https://patchstorage.com/platform/etc/ |

---

## Emulator Implementation Notes

### Current Status (2026-01-23)

**Implemented:**
- OS v2.1 and v3.1 mode compatibility
- Patchstorage browser with OS detection (`[v2]`/`[v3]` badges)
- Detection caching (persists across sessions)
- Both platform support (ETC + EYESY)

**Not Yet Implemented:**
- Color palettes (v3 feature) — `palettes.json` support
- Scenes — currently called "Setlists" in emulator
- Scene storage/loading matching official format
- `color_picker_lfo()` function
- Stereo audio (`audio_in_r`)

### Terminology Alignment Needed
| Emulator | Official | Action |
|----------|----------|--------|
| Setlists | Scenes | Rename to match hardware |

---

## User-Provided URLs

<!-- Add additional research URLs below as needed -->


---

*Last updated: 2026-01-23*
