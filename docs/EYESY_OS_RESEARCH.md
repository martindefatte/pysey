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

Modes written for OS v2.3 will **not run** on OS v3.1 and vice versa due to different API class names and attributes.

| Aspect | OS v2.3 (ETC) | OS v3.1 (Eyesy) |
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
eyesy.color_picker_bg(knob)           # Returns+sets background color from bg palette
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
- Persist toggle state (`auto_clear`)
- Color palette selection (v3 only: `fg_palette`, `bg_palette`)
- Optional knob automation sequence (v3 only)

### Storage Locations

EYESY checks for USB drive on startup:
- **USB present**: Runs from USB (if it has Modes folder)
- **No USB**: Runs from internal SD card

Folder structure:
```
/sdcard/                    (or /usbdrive/)
├── Modes/                  # Visual modes
├── Scenes/                 # Saved scenes
├── Grabs/                  # Screenshots (JPEG, 72 PPI)
└── System/
    ├── config.json         # System config incl. MIDI PC mapping
    └── palettes.json       # Color palettes (v3)
```

---

### v2 Scene Format (Scenes.csv)

Single CSV file at `/sdcard/Scenes/Scenes.csv`

**Format:** No header row, one scene per line:
```
Mode Name,Knob1,Knob2,Knob3,Knob4,Knob5,Persist
```

**Example:**
```csv
S - Oscilloscope,0.511,0.007,0.724,0.842,0.015,False
S - Binary Star,0.330,0.913,0.968,0.661,0.015,False
T - Bits H,0.645,0.535,0.929,0.692,0.015,False
```

**Column Definitions:**
| Position | Field | Type | Range |
|----------|-------|------|-------|
| 1 | Mode name | String | Folder name (e.g., `S - Oscilloscope`) |
| 2 | Knob 1 | Float | 0.0–1.0 |
| 3 | Knob 2 | Float | 0.0–1.0 |
| 4 | Knob 3 | Float | 0.0–1.0 |
| 5 | Knob 4 | Float | 0.0–1.0 |
| 6 | Knob 5 | Float | 0.0–1.0 |
| 7 | Persist | Boolean | `True` or `False` |

**Notes:**
- Scene order = row order (row 1 = Scene 1)
- Mode names must match folder names exactly (with spaces)

---

### v3 Scene Format (Folder-Based)

Each scene is a numbered folder at `/sdcard/Scenes/` or `/usbdrive/Scenes/`

**Folder Structure:**
```
Scenes/
├── scene-0001/
│   ├── scene.json        (required - scene configuration)
│   ├── scene.jpg         (required - 320×240 thumbnail)
│   └── knob_seq.json     (optional - knob automation)
├── scene-0002/
│   └── ...
```

**Folder Naming:** `scene-NNNN` (zero-padded 4-digit number)

> **Note:** The C&G web converter outputs simple numeric folders (`1/`, `2/`, `3/`), but native EYESY creates `scene-NNNN` folders.

#### scene.json Schema

```json
{
    "mode": "S - Mode Name",
    "knob1": 0.5,
    "knob2": 0.5,
    "knob3": 0.5,
    "knob4": 0.5,
    "knob5": 0.5,
    "auto_clear": true,
    "bg_palette": 0,
    "fg_palette": 0
}
```

**Field Definitions:**
| Field | Type | Range | Description |
|-------|------|-------|-------------|
| `mode` | String | — | Mode folder name |
| `knob1`–`knob5` | Float | 0.0–1.0 | Knob positions |
| `auto_clear` | Boolean | — | `true` = clear each frame, `false` = persist/trails |
| `bg_palette` | Integer | ≥ 0 | Background color palette index |
| `fg_palette` | Integer | ≥ 0 | Foreground color palette index |

**In-memory additions** (not saved to JSON, added when loading):
- `name`: folder name (e.g., `"scene-0001"`)
- `thumbnail`: path to `scene.jpg`

**Validation Rules** (from EYESY_OS source):
- `knob1`–`knob5`: must be float 0.0–1.0
- `auto_clear`: must be boolean
- `mode`: must be string
- `bg_palette`, `fg_palette`: must be integer ≥ 0

#### scene.jpg (Thumbnail)

- **Size:** 320×240 pixels
- **Format:** JPEG
- **Created:** Scaled from 1280×720 screen when scene is saved

#### knob_seq.json (Optional Knob Automation)

Records knob movements for playback. Array of frames, each frame is 5 knob values:

```json
[
    [0.20, 0.30, 0.50, 0.10, 0.40],
    [0.21, 0.32, 0.51, 0.12, 0.41],
    [0.22, 0.34, 0.52, 0.14, 0.42]
]
```

- Each inner array: `[knob1, knob2, knob3, knob4, knob5]`
- Values: Float 0.0–1.0
- Playback rate: 1 frame per render cycle (30 FPS)

---

### v2 to v3 Scene Conversion

The C&G Scene Converter (https://critterandguitari.github.io/cg-docs/EYESY/scene_converter/) converts `Scenes.csv` to v3 format.

**Conversion mapping:**
| v2 Field | v3 Field | Notes |
|----------|----------|-------|
| Mode Name | `mode` | Direct copy |
| Knob1–5 | `knob1`–`knob5` | Direct copy |
| Persist | `auto_clear` | **Inverted:** `False` → `false`, `True` → `true` |
| — | `bg_palette` | Set to `0` |
| — | `fg_palette` | Set to `0` |

**Converter output differences from native v3:**
| Aspect | Converter Output | Native v3 |
|--------|------------------|-----------|
| Folder naming | `1/`, `2/`, `3/` | `scene-0001/`, `scene-0002/` |
| Thumbnail | None | `scene.jpg` (320×240) |
| Knob sequence | None | Optional `knob_seq.json` |

---

### MIDI Program Change to Scene Mapping (v3)

MIDI Program Change (PC) messages allow instant scene recall during performance. Each PC number (1-128) can be mapped to a specific scene.

#### Hardware Menu Access

**Shift + OSD → Audio & MIDI Settings → MIDI Program Change Scene Mapping**

The on-screen interface displays:
- List of program numbers (pgm 1 through pgm 128)
- Current scene assignment for each (or "None")
- Scene thumbnail preview on the right side
- Navigation via Scene Forward/Backward buttons
- Save button to persist mappings

#### Storage Format

Stored in `/sdcard/System/config.json`:

```json
{
    "midi_channel": 1,
    "pc_map": {
        "pgm_1": "scene-0001",
        "pgm_2": "scene-0002",
        "pgm_3": "scene-0006",
        "pgm_128": "scene-0042"
    }
}
```

#### Key Format Details

| Aspect | Detail |
|--------|--------|
| Key format | `"pgm_{n}"` where n is 1-indexed (1-128) |
| Value format | Scene folder name string (e.g., `"scene-0001"`) |
| Sparse storage | Only mapped entries exist (unmapped = no key) |
| MIDI PC 0 | Maps to `pgm_1` (1-indexed offset) |
| MIDI PC 127 | Maps to `pgm_128` |

#### Handler Behavior

From EYESY_OS `midi.py`:
```python
def _handle_program_change(eyesy, message):
    if (message.channel + 1) == eyesy.config["midi_channel"]:
        if f"pgm_{message.program + 1}" in eyesy.config["pc_map"]:
            scene = eyesy.config["pc_map"][f"pgm_{message.program + 1}"]
            eyesy.recall_scene_by_name(scene)
```

**Behavior notes:**
- Channel filtering: PC messages only processed if channel matches `midi_channel` config
- Silent failure: Missing `pc_map` entries are ignored (no error)
- Scene recall: Loads mode, knob positions, persist state, and palettes

#### MIDI Connection Types

| Type | Notes |
|------|-------|
| USB-MIDI | Standard USB MIDI devices |
| TRS-MIDI | **Type A adapters only** - Type B will not work |

#### Automatic Cleanup

If a mapped scene is deleted, EYESY automatically removes it from the `pc_map` to prevent orphaned references.

#### USB Drive Portability

When running from USB drive, EYESY uses the `System/config.json` from the USB instead of the SD card. This enables different MIDI mappings per USB drive for different performance setups.

---

### Scene Operations Summary

| Operation | v2 | v3 |
|-----------|----|----|
| Save | Append row to CSV | Create `scene-NNNN/` folder with JSON + thumbnail |
| Load | Parse CSV row | Read `scene.json`, validate, add metadata |
| Update | Rewrite CSV row | Overwrite `scene.json` + thumbnail |
| Delete | Remove CSV row | Delete entire `scene-NNNN/` folder |
| Recall | Set knobs + mode from CSV | Set knobs + mode + palettes, load knob_seq if present |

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

### Current Status (2026-01-24)

**Implemented:**
- OS v2.3 and v3.1 mode compatibility
- Hardware-accurate audio_in scaling (int16 range)
- Hardware-accurate audio decimation (16x averaging)
- Hardware-accurate color_picker (sine-wave algorithm)
- Patchstorage browser with OS detection (`[v2]`/`[v3]` badges)
- Detection caching (persists across sessions)
- Both platform support (ETC + EYESY)
- Scenes system matching hardware terminology
- Hardware connection via SSH/SFTP (v2 complete, v3 stubbed)

**Not Yet Implemented:**
- Color palettes (v3 feature) — `palettes.json` support
- `color_picker_lfo()` function
- Stereo audio (`audio_in_r`) for v3

### Critical Audio Processing Details

**audio_in Data Format:**
- Hardware provides int16 values: -32,768 to +32,767
- Official C&G modes expect this scale and divide by ~90 for screen coordinates
- Example from official mode: `y = etc.audio_in[i] / 90`

**Audio Decimation:**
- Hardware averages every 16 raw audio samples before storing
- Results in 100 samples representing ~50ms of audio
- Provides smoother waveform display matching hardware appearance

**color_picker Algorithm (v2.3):**
- NOT simple HSV rainbow
- Multi-stage algorithm with sine waves and random elements:
  - 0.00-0.02: Random black/white
  - 0.02-0.04: Random greys
  - 0.04-0.16: Specific grey steps
  - 0.16-0.96: Sine-wave rainbow using `sin(c * 2π)`, `sin(c * 4π)`, `sin(c * 8π)`
  - 0.96-0.98: Full random colors
  - 0.98-1.00: Random primary colors (0 or 255 per channel)

---

## User-Provided URLs

<!-- Add additional research URLs below as needed -->


---

*Last updated: 2026-01-24 (Session Part 3)*
