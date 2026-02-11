# Pysey Video Synthesizer

A macOS desktop application for real-time, audio-reactive visuals. Pysey is compatible with EYESY™ and ETC visual modes by [Critter & Guitari®](https://www.critterandguitari.com/eyesy) — Python scripts that generate live visuals driven by audio input.

![Platform](https://img.shields.io/badge/platform-macOS%20(Apple%20Silicon%20%2B%20Intel)-blue)
![Python](https://img.shields.io/badge/python-3.12+-green)
![License](https://img.shields.io/badge/license-GPL%20v3-blue)

## System Requirements

- **macOS 11+** (Big Sur or later)
- **Apple Silicon or Intel Mac** (universal2 binary — runs natively on both architectures)
- **Audio input** — built-in microphone, USB audio interface, or virtual audio device ([Loopback](https://rogueamoeba.com/loopback/), [BlackHole](https://existential.audio/blackhole/))
- **MIDI controller** (optional) — any class-compliant USB or Bluetooth MIDI device
- **Ableton Link** (optional) — sync triggers to the beat with any Link-enabled app
- **Git** (optional) — required for bulk mode install (included with Xcode Command Line Tools)

## Features

- **Full EYESY compatibility** - Runs official v2.3 and v3.1 modes unmodified
- **Audio reactive** - Responds to microphone, audio interfaces, or system audio
- **Native macOS menus** - Full menu bar with keyboard shortcuts
- **Multiple control modes** - Keyboard, mouse, MIDI controllers
- **Hardware-accurate knobs** - User adjustments always override mode-set values
- **Hot reload** - Edit modes and reload without restarting (Cmd+R)
- **Virtual audio support** - Route Spotify, browsers, DAWs via Loopback/BlackHole
- **GitHub mode browser** - Download official C&G modes directly from the app
- **Patchstorage browser** - Download community-contributed modes from Patchstorage.com
- **Mode Manager** - Browse, search, filter, and remove local modes (Cmd+B)
- **Scene system** - Save and load complete visual states (mode + knobs + persist + palettes)
- **Hardware connection** - Push scenes and modes to real EYESY hardware via SSH
- **On-screen displays** - Status OSD (Tab) and keyboard shortcuts help (?)
- **Syphon output** - Stream to VJ apps (EBOsuite, VideoSync 2, Resolume, VDMX, MadMapper)

### OS v3.1 Exclusive Features

- **Color Palettes** - 12 built-in cosine wave palettes + custom palette editor
- **Stereo Audio** - Separate left/right audio channels (`eyesy.audio_in`, `eyesy.audio_in_r`)
- **Stereo Input Meters** - OSD shows separate L/R input level bars
- **Palette Editor** - Visual tool for creating custom color palettes (Cmd+Shift+P)
- **Configurable MIDI CC** - Customize which CC numbers control each knob
- **MIDI PC Mapping** - Custom Program Change to scene assignments (Scenes > MIDI PC Mapping)

### Both OS Versions

- **MIDI Program Change** - Recall scenes via PC messages (v2: implicit mapping, v3: implicit + explicit)

---

## Quick Start (Terminal)

### 1. Setup (one-time)

```bash
# Clone the repository
git clone https://github.com/yourusername/eyesy-synth-v2-emulator.git
cd eyesy-synth-v2-emulator

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Run Pysey

```bash
# Activate virtual environment (if not already active)
source venv/bin/activate

# Run with your saved audio settings
python main_qt.py

# Run with test signal (no audio hardware needed)
python main_qt.py --test-signal sine

# Run with specific audio device
python main_qt.py --audio-device "Loopback Audio"

# Run with OS v2.3 instead of v3.1
python main_qt.py --os v2

# List available audio devices
python main_qt.py --list-devices
```

### 3. Install Stock Modes (First Run)

On first launch, Pysey shows SMPTE color bars with a prompt to install modes. This recreates the out-of-box hardware experience:

1. **File > Install Stock Modes...** - Downloads all official Critter & Guitari modes for your current OS version
   - v3.1: ~108 modes from [EYESY_Modes_OSv3](https://github.com/critterandguitari/EYESY_Modes_OSv3)
   - v2.3: ~65 modes from [EYESY_Modes_Pygame](https://github.com/critterandguitari/EYESY_Modes_Pygame)
   - Uses `git clone` internally - fast, no API rate limits, gets all files (images, fonts, etc.)

2. Click **Install All** and wait for the clone to complete (~30 seconds)

3. Press **Cmd+B** to open Mode Manager and browse your installed modes

**Note:** Stock modes installer requires Git to be installed. On macOS, Git is included with Xcode Command Line Tools (`xcode-select --install`).

Alternatively, download individual modes via **File > Download Official Modes...** (Cmd+D) or community modes via **File > Browse Patchstorage...** (Cmd+Shift+D).

### 4. All Command-Line Options

```bash
python main_qt.py [OPTIONS]

Options:
  --audio-device, -a NAME   Audio input device name or index
  --modes-path, -p PATH     Path to modes directory
  --os, -o [v2|v3]          OS version to emulate (default: v3)
  --test-signal, -t TYPE    Use test signal: sine, noise, pulse, sweep, silent
  --fullscreen, -f          Start in fullscreen mode
  --width, -W PIXELS        Window width (default: 1280)
  --height, -H PIXELS       Window height (default: 720)
  --fps FPS                 Target frame rate (default: 30)
  --list-devices, -l        List audio devices and exit
  --list-midi, -m           List MIDI devices and exit
  --config, -c PATH         Path to config file
```

---

## Building Standalone App (Terminal)

Build a `.app` bundle that can be distributed to users without Python installed.

### Option 1: py2app (Recommended for macOS)

```bash
# Activate virtual environment
source venv/bin/activate

# Install py2app if not already installed
pip install py2app

# Build the app
python setup.py py2app

# The app is created at:
# dist/Pysey.app
```

### Option 2: PyInstaller (Cross-platform)

```bash
# Activate virtual environment
source venv/bin/activate

# Install PyInstaller if not already installed
pip install pyinstaller

# Run the build script
python build_app.py

# The app is created at:
# dist/Pysey.app
```

### After Building

```bash
# Test the built app
open "dist/Pysey.app"

# Install to Applications folder
cp -r "dist/Pysey.app" /Applications/

# Create distributable zip
cd dist
zip -r "Pysey-macOS.zip" "Pysey.app"
```

### First Launch (Gatekeeper)

Since the app isn't code-signed, users need to:
1. Right-click the app → **Open**
2. Click **Open** in the security dialog
3. After first launch, it opens normally with double-click

### First Launch (Modes Setup)

On first launch, the packaged app automatically:
1. Creates `~/Documents/Pysey Modes/`
2. Copies bundled modes (V2, V3, Custom, Scenes, System)
3. Saves this path to config

This ensures downloaded modes go to a writable location (not the read-only app bundle).

**To change the modes folder later:** File > Set Modes Folder...

---

## Project Structure

```
eyesy-synth-v2-emulator/
├── main_qt.py           # Primary entry point (Qt-based)
├── main.py              # Legacy entry point (pygame fullscreen)
├── core/
│   ├── emulator.py      # Main loop orchestration
│   ├── mode_loader.py   # Dynamic Python module loading
│   ├── mode_registry.py # Mode source tracking and fingerprints
│   ├── scene_export.py  # v2 CSV and v3 folder import/export
│   └── palette_loader.py # Color palette loading (v3)
├── hardware/
│   ├── base.py          # Abstract hardware connection
│   └── v2_connection.py # EYESY v2.3 SSH/SFTP connection
├── os_layer/
│   ├── base.py          # Abstract OS API
│   ├── os_v2.py         # ETC class (v2.3 modes)
│   └── os_v3.py         # Eyesy class (v3.1 modes, palettes, stereo)
├── audio/
│   ├── manager.py       # Audio source coordination
│   └── ring_buffer.py   # Lock-free buffer (real-time safe)
├── controllers/         # Keyboard, mouse, MIDI input
├── ui/
│   ├── qt_window.py     # Main Qt window, menus, Mode Manager
│   ├── github_browser.py # GitHub mode downloader
│   ├── patchstorage_browser.py # Patchstorage community browser
│   ├── scene_manager.py # Scene data models and manager
│   ├── palette_editor.py # Visual palette editor (v3)
│   └── hardware_import_dialog.py # Hardware import wizard
├── config/
│   └── settings.py      # JSON settings persistence
├── docs/                # Documentation
│   ├── hardware-connection.md
│   ├── color-palettes.md
│   ├── midi-configuration.md
│   └── video-resolution.md
├── modes/               # Mode storage
│   ├── V2/              # OS v2.3 modes
│   ├── V3/              # OS v3.1 modes
│   └── Custom/          # User custom modes
├── requirements.txt
├── setup.py             # py2app build config
└── build_app.py         # PyInstaller build script
```

---

## Modes

### Mode Folder Structure

Modes are organized by OS version:

```
modes/
├── V2/                      # OS v2.3 modes (ETC API)
│   ├── S - Audio Waveform/
│   │   └── main.py
│   └── T - Some Effect/
│       └── main.py
├── V3/                      # OS v3.1 modes (Eyesy API)
│   └── S - Circle Grid/
│       └── main.py
└── Custom/
    ├── V2/                  # Your custom v2 modes
    └── V3/                  # Your custom v3 modes
```

### Naming Convention

Official Critter & Guitari modes use:
- `S - ` prefix: Scope/Sound-reactive modes
- `T - ` prefix: Texture/Trail modes
- Example: `S - Audio Waveform`, `T - Ball of Mirrors`

### Download Official Modes

From within the app: **File → Download Modes...**

Or manually:
```bash
# v3.1 modes
git clone https://github.com/critterandguitari/EYESY_Modes_OSv3.git
cp -r EYESY_Modes_OSv3/* modes/V3/

# v2.3 modes
git clone https://github.com/critterandguitari/EYESY_Modes_Pygame.git
cp -r EYESY_Modes_Pygame/* modes/V2/
```

### Write Your Own Mode

Create `modes/V3/S - My Mode/main.py`:

```python
import pygame

def setup(eyesy):
    """Called once when mode loads (optional)."""
    pass

def draw(eyesy):
    """Called every frame at 30 FPS (required)."""
    # Knobs: eyesy.knob1-5 (0.0 to 1.0)
    # Audio: eyesy.audio_in (100 samples, left channel)
    #        eyesy.audio_in_r (100 samples, right channel - v3 only)
    # Trigger: eyesy.trig (bool)
    # Color: eyesy.color_picker(0.5) → (R, G, B) from fg palette
    #        eyesy.color_picker_bg(0.5) → (R, G, B) from bg palette
    #          Convention: knob5=0.0 → black, knob5=1.0 → white
    #        eyesy.color_picker_lfo(speed) → animated color
    # Screen: eyesy.screen (pygame.Surface)
    # Resolution: eyesy.xres, eyesy.yres

    level = abs(eyesy.audio_in).mean()
    color = eyesy.color_picker(eyesy.knob1)
    radius = int(50 + level * 300)

    center_x = eyesy.xres // 2
    center_y = eyesy.yres // 2
    pygame.draw.circle(eyesy.screen, color, (center_x, center_y), radius)
```

Press **Cmd+R** to hot reload after editing.

---

## Keyboard Controls

### Mode Navigation

| Key | Action |
|-----|--------|
| `←` | Previous mode |
| `→` | Next mode |
| `[` | Previous scene in setlist |
| `]` | Next scene in setlist |

### Knob Control

| Key | Action |
|-----|--------|
| `1` | Select knob 1 |
| `2` | Select knob 2 |
| `3` | Select knob 3 |
| `4` | Select knob 4 |
| `5` | Select knob 5 |
| `↑` | Increase selected knob value |
| `↓` | Decrease selected knob value |

### Audio & Trigger

| Key | Action |
|-----|--------|
| `Space` | Fire manual trigger |
| `+` or `=` | Increase input gain (+0.1) |
| `-` | Decrease input gain (-0.1) |

#### About Triggers

Triggers are momentary signals that modes can react to - spawning particles, changing colors, advancing animations, etc. The OSD shows "Trigger: ON" (green) when a trigger fires.

**Trigger Sources** (set via Controls menu):
- **Audio Level** - Fires when audio input exceeds the threshold (reacts to beats/transients)
- **MIDI Note** - Fires on any MIDI note-on message
- **Ableton Link** - Fires once per beat when synced to Link

**Space key** is a manual trigger override that works regardless of which trigger source is selected - useful for testing modes or forcing a trigger on demand.

**Trigger Threshold** (default 10%) controls how loud the audio must be to fire an audio-level trigger. Adjust via Audio Settings (Cmd+I) or by dragging the "Trig Thresh" value in the OSD. The threshold is only active when the trigger source is set to "Audio Level" — it appears greyed out in the OSD and is not interactive when using MIDI or Link triggers, since those sources don't use an audio threshold.

**Input Gain** uses an exponential curve for hardware-like feel: 0-200% display maps to 0-4x actual gain. Adjust via Audio Settings (Cmd+I) with live preview.

### Visual Control

| Key | Action |
|-----|--------|
| `Tab` | Toggle OSD overlay (status info) |
| `?` | Toggle keyboard shortcuts help |
| `P` | Toggle persist/trails (disables screen clear) |
| `Shift+4` | Cycle foreground palette (v3 only) |
| `Shift+5` | Cycle background palette (v3 only) |

**OSD Overlay (Tab):** Shows current mode, knob values, input level, trigger state, gain, MIDI channel, scene, persist status, Link status, and MIDI notes grid.

**Help Overlay (?):** Shows two-column keyboard shortcuts reference. Both overlays can be shown independently.

### Screenshots

| Key | Action |
|-----|--------|
| `S` | Save screenshot to grabs folder |

### Scenes

Scenes store complete visual state: mode + all 5 knobs + persist + palette (v3).

| Key | Action |
|-----|--------|
| `[` | Previous scene in active setlist |
| `]` | Next scene in active setlist |
| `Shift+S` | Save current state as new scene (appends to setlist) |
| `Shift+D` | Delete current scene from setlist |

**Scene Manager:** Access via Scenes menu (Cmd+L) to create setlists, import/export scenes, edit scene settings, and manage scene data.

**OS Version and Scenes:** Scenes are tied to their OS version (v2 or v3). If you create scenes with v3 modes but later switch to v2 mode, those scenes will show "⚠ v3 mode" in the Scene Manager (yellow) indicating they can't be loaded until you switch back to v3. This is different from "⚠ Missing" (red), which means the mode doesn't exist and needs to be downloaded.

### Menu Shortcuts (Cmd+Key)

| Key | Action |
|-----|--------|
| `Cmd+O` | Open modes folder in Finder |
| `Cmd+D` | Download modes from GitHub |
| `Cmd+Shift+D` | Browse Patchstorage community modes |
| `Cmd+R` | Reload current mode (hot reload) |
| `Cmd+Shift+S` | Save screenshot |
| `Cmd+G` | View screen grabs folder |
| `Cmd+I` | Open audio input settings |
| `Cmd+B` | Open Mode Manager |
| `Cmd+F` | Toggle fullscreen |
| `Cmd+L` | Open Scene Manager |
| `Cmd+Shift+P` | Open Palette Editor (v3 only) |

### General

| Key | Action |
|-----|--------|
| `Esc` | Exit fullscreen, or quit if windowed |

---

## Audio Setup

### Using System Audio (Spotify, Browser, etc.)

**Option 1: BlackHole (Free)**
1. Install [BlackHole](https://existential.audio/blackhole/)
2. Create Multi-Output Device in Audio MIDI Setup (speakers + BlackHole)
3. Run: `python main_qt.py --audio-device "BlackHole 2ch"`

**Option 2: Loopback (Paid)**
1. Install [Loopback](https://rogueamoeba.com/loopback/)
2. Create virtual device capturing desired apps
3. Run: `python main_qt.py --audio-device "Loopback Audio"`

### Testing Without Audio

```bash
python main_qt.py --test-signal sine   # Continuous sine wave
python main_qt.py --test-signal pulse  # Rhythmic pulse
python main_qt.py --test-signal noise  # White noise
```

### Using MIDI from Ableton Live (macOS)

Route MIDI from Ableton Live to Pysey using the macOS IAC Driver (Inter-Application Communication).

**Step 1: Enable IAC Driver**

1. Open **Audio MIDI Setup** (Applications > Utilities > Audio MIDI Setup)
2. From the menu: **Window > Show MIDI Studio** (or press Cmd+2)
3. Double-click **IAC Driver** in the MIDI Studio window
4. Check **Device is online**
5. Ensure at least one bus exists (e.g., "Bus 1") - click **+** to add if needed
6. Close the window

**Step 2: Configure Ableton Live**

1. Open Ableton Live **Preferences** (Cmd+,)
2. Go to **Link, Tempo & MIDI** tab
3. Under **MIDI Ports**, find **IAC Driver (Bus 1)**
4. Enable **Track** for Output (sends note/CC data)
5. Optionally enable **Sync** for Output (sends tempo/transport)
6. Create a MIDI track and set its **MIDI To** dropdown to **IAC Driver (Bus 1)**

**Step 3: Configure Pysey**

1. Launch Pysey: `python main_qt.py`
2. Go to **Controllers > MIDI Device** and select **IAC Driver Bus 1**
3. Go to **Controllers > MIDI Channel** and select **Omni** (or match your Ableton track's channel)
4. Press **Tab** to show the OSD - it should display your MIDI device name

**Step 4: Test the Connection**

1. In Ableton, play notes on your MIDI track (or use a clip)
2. The OSD's MIDI notes grid should light up when notes are received
3. To control knobs, map Ableton's MIDI CC to:
   - **CC 21-25** for OS v2 (Knobs 1-5)
   - **CC 20-24** for OS v3 (Knobs 1-5)

**Troubleshooting:**

- If IAC Driver doesn't appear in Pysey, restart the app after enabling IAC in Audio MIDI Setup
- Ensure Ableton's track output is set to IAC, not your audio interface
- Check that the MIDI channel matches (or use Omni in Pysey)

---

## Ableton Link

[Ableton Link](https://www.ableton.com/en/link/) is a protocol for synchronizing tempo across devices and applications on the same network. Over 300 apps support Link, including Ableton Live, Reason, Traktor, and many iOS music apps.

### What Link Does in This App

- **Tempo display** — OSD shows the shared Link tempo (e.g., "Tempo: 120.0 BPM")
- **Beat-synced triggers** — When trigger source is set to "Ableton Link", a trigger fires once per beat, synced to the Link session. Modes react to `eyesy.trig` / `etc.trigger` on each beat.
- **Peer count** — OSD shows how many Link-enabled apps are connected (e.g., "LINK: Yes (2 peers)")

### Setup

1. Enable Link in the emulator:
   - **Controllers > Enable Ableton Link**

2. In Ableton Live (or another Link-enabled app):
   - Open **Preferences > Link, Tempo & MIDI**
   - Enable **Link**
   - Both apps should discover each other automatically on the same network

### Using Link Triggers

To sync visuals to the beat:

1. **Controllers > Trigger Source > Ableton Link**
2. Start playback in your Link-enabled app
3. Modes that respond to triggers will fire once per beat

Press **Tab** to show the OSD — it displays Link status, peer count, and tempo.

### Notes

- Link status persists across sessions (auto-re-enables on next launch if it was on)
- Link works over WiFi or wired LAN — all devices must be on the same network
- Pysey joins the Link session but does not set tempo — it follows the session tempo

**Troubleshooting:** If Link shows 0 peers after a fresh install, go to **System Settings > Privacy & Security > Local Network** and toggle Pysey off then back on to reset the cached permission.

---

## Settings

Settings are saved to: `~/Library/Application Support/Pysey/config.json`

Includes:
- Audio device and gain
- OS version (v2/v3)
- Modes path
- Knob positions
- Trigger threshold
- MIDI device and channel
- Window size
- Active setlist and index
- Hardware connection credentials

Settings persist across sessions.

### Where Are My Files?

| Data | Location |
|------|----------|
| **Config & settings** | `~/Library/Application Support/Pysey/config.json` |
| **Mode registry** | `~/Library/Application Support/Pysey/mode_registry.json` |
| **Downloaded modes** | Inside `modes/V2/` and `modes/V3/` (bundled with app or in your modes folder) |
| **Custom modes** | `modes/Custom/V2/` and `modes/Custom/V3/` |
| **Setlists** | `modes/Scenes/<setlist-name>/scenes.json` |
| **Custom palettes (v3)** | `modes/System/palettes.json` |

**Note for packaged app users:** The app bundle contains a copy of all modes. To use your own modes folder, set the path via command line (`--modes-path`) or by editing config.json.

---

## Hardware Connection

Push scenes and modes to real EYESY hardware via SSH.

### EYESY v2.3

Works out of the box:
1. Connect EYESY to your WiFi network
2. **Hardware > EYESY OS v2.3 > Test Connection**
3. Default: `eyesy.local` with credentials `music`/`music`

### EYESY v3.1

**SSH is disabled by default on v3.** You must enable it first:

1. Connect USB keyboard to EYESY
2. Press `ESC` to exit video, then `Ctrl+Alt+F3` for console
3. Login: `music` / `music`
4. Run:
   ```bash
   sudo mount -o remount,rw /
   sudo systemctl unmask ssh
   sudo systemctl enable ssh
   sudo systemctl start ssh
   sudo reboot
   ```
5. Use IP address (from WiFi menu) instead of `eyesy.local`

See [docs/hardware-connection.md](docs/hardware-connection.md) for full details.

### Flashing EYESY Hardware

To upgrade, downgrade, or restore your EYESY's operating system, you'll need to flash a disk image to its microSD card.

**Download OS Disk Images:**

| Version | Download |
|---------|----------|
| **OS v3.1** (current) | [EYESY_v3.1.img.zip](https://cgdiskimages.nyc3.digitaloceanspaces.com/EYESY_v3.1.img.zip) |
| **OS v2.3** (legacy) | [EYESY-v2.3.img.zip](https://cgdiskimages.nyc3.digitaloceanspaces.com/EYESY-v2.3.img.zip) |

**Requirements:**
- 8GB or larger microSD card
- [Balena Etcher](https://www.balena.io/etcher/) (free flashing tool, macOS/Windows/Linux)

**Steps:**
1. **Back up your modes first** — flashing erases everything on the card
2. Power down EYESY
3. Eject the microSD card from the rear panel (thin slit between MIDI In and HDMI ports — use a pin or paperclip)
4. Insert the card into your computer
5. Open Balena Etcher, select the downloaded `.img.zip` file, select the SD card, and flash
6. When finished, your computer may say "This disk is not readable" — this is normal
7. Reinsert the card into EYESY and power on

See the official manuals for full details: [OS v3 Manual](https://critterandguitari.github.io/cg-docs/EYESY/ey_os_3/) | [OS v2 Manual](https://critterandguitari.github.io/cg-docs/EYESY/ey_os_2/)

---

## Video Output

Pysey can send its visual output to other applications via three methods. Only one can be active at a time.

**Menu:** View > Video Output

| Method | Best For | Appears As |
|--------|----------|------------|
| **Syphon (Pysey)** | VJ apps (Resolume, VDMX, EBOsuite, MadMapper) | "Pysey" Syphon source |
| **NDI (Pysey)** | OBS (with NDI plugin), Resolume, broadcast hardware | "Pysey" NDI source |
| **OBS Virtual Camera (Pysey)** | Zoom, Google Meet, Teams, FaceTime, Discord | "OBS Virtual Camera" device |

All three methods send clean mode video without the OSD overlay. Resolution matches Pysey's current Video Resolution setting. The selected output persists across sessions.

### Syphon

GPU texture sharing for macOS VJ applications.

**Setup:**
1. Enable via **View > Video Output > Syphon (Pysey)**
2. In your VJ app, select "Pysey" as the Syphon source

**Requires:** `pip install syphon-python` (MIT licensed)

| Application | How to Connect |
|-------------|----------------|
| **EBOsuite** | Add eSyphon device or eClip with Syphon input, select "Pysey" |
| **VideoSync 2** | Add "External In" instrument, select "Pysey" Syphon source |
| **Resolume** | Sources > Syphon > Pysey |
| **VDMX** | Add Syphon source, select "Pysey" |
| **MadMapper** | Add Syphon input, select "Pysey" |
| **Simple Syphon Client** | Free test app - [download here](https://github.com/Syphon/Simple-Server/releases) |

### NDI

Network video output for OBS, Resolume, and broadcast hardware. Works over the local network.

**Setup:**
1. Enable via **View > Video Output > NDI (Pysey)**
2. In OBS: add a **NDI Source**, select "Pysey"
3. In Resolume: Sources > NDI > Pysey

**Requires:** `pip install cyndilib` (MIT licensed) and [NDI Tools](https://ndi.video/tools/) installed on the receiving machine.

### OBS Virtual Camera

Exposes Pysey's output as a system webcam, usable by any app that accepts a camera input (Zoom, Google Meet, Teams, FaceTime, Discord, Photo Booth, etc.).

**How it works:** This uses OBS's virtual camera driver as a shared pipe. Pysey writes frames to the "OBS Virtual Camera" device, and any app that accepts a webcam can receive them. The device always appears as **"OBS Virtual Camera"** in receiving apps — this is the name of the driver, not a connection to OBS itself.

**First-time setup:**
1. Install [OBS Studio](https://obsproject.com/) 30+ (provides the virtual camera driver)
2. Launch OBS once, click **Start Virtual Camera**, then **Stop Virtual Camera**, then quit OBS
3. This registers the driver with macOS — you only need to do this once

**Usage:**
1. Enable via **View > Video Output > OBS Virtual Camera (Pysey)**
2. In Zoom/Meet/Teams: select **"OBS Virtual Camera"** as your camera

**Important — shared resource:**
- Only one app can write to the OBS Virtual Camera at a time
- When Pysey's virtual camera is enabled, Pysey owns the output
- When disabled, OBS (or any other app using `pyvirtualcam`) can write to it again
- Disabling in Pysey fully releases the device — no permanent changes are made

**Requires:** `pip install pyvirtualcam` (MIT licensed) and OBS 30+ installed

---

## Documentation

Detailed guides are available in the `docs/` folder:

| Document | Description |
|----------|-------------|
| [Hardware Connection](docs/hardware-connection.md) | Connect to real EYESY hardware, SSH setup for v3 |
| [Color Palettes](docs/color-palettes.md) | v3.1 palette system, palette editor |
| [MIDI Configuration](docs/midi-configuration.md) | MIDI controller setup, CC mapping |
| [Video Resolution](docs/video-resolution.md) | Resolution options and settings |

---

## Troubleshooting

### Modes not loading ("Mode: None")

1. Check console output for "Found X modes"
2. Verify `modes/V2/` or `modes/V3/` folders exist and contain mode folders
3. Each mode folder must have a `main.py` with a `draw()` function
4. Check `~/Library/Application Support/Pysey/config.json` - the `modes_path` may be pointing to an invalid location

### No audio input devices found

```bash
# Check if sounddevice can see devices
python -c "import sounddevice; print(sounddevice.query_devices())"

# If empty, reinstall PortAudio
brew install portaudio
pip uninstall sounddevice && pip install sounddevice
```

### Permission denied for microphone (macOS)

Go to **System Settings → Privacy & Security → Microphone** and enable Terminal.

### PyQt6 not found

```bash
pip install PyQt6
```

---

## Uninstall

### Remove the App

Drag `Pysey.app` from Applications to Trash, then empty Trash.

### Remove User Data (Optional)

To completely remove all Pysey data:

```bash
rm -rf ~/Library/Application\ Support/Pysey/
rm -rf ~/Documents/Pysey\ Modes/
```

To keep your scenes and custom modes for a future reinstall, leave `~/Documents/Pysey Modes/` intact and only remove the settings:

```bash
rm -rf ~/Library/Application\ Support/Pysey/
```

---

## Dependencies

```
pygame>=2.5.0           # Graphics and rendering
PyQt6>=6.5.0            # Window and native menus
sounddevice>=0.4.6      # Audio input (PortAudio)
numpy>=1.24.0           # Audio buffer processing
mido>=1.3.0             # MIDI input
python-rtmidi>=1.5.0    # MIDI backend
```

### Ableton Link Support

Ableton Link is bundled for tempo sync with Ableton Live and other Link-enabled apps.

Enable from the app menu: **Controllers > Enable Ableton Link**

---

## License

**GPL v3** - See [LICENSE](LICENSE) file for details.

This project uses PyQt6 (GPL v3). See [THIRD-PARTY-LICENSES.md](THIRD-PARTY-LICENSES.md) for all dependency licenses and [NOTICE.md](NOTICE.md) for attributions.

EYESY™ is a trademark of Critter & Guitari®. This project is not affiliated with or endorsed by Critter & Guitari.

## Acknowledgments

- [Critter & Guitari](https://www.critterandguitari.com/) for creating the EYESY
- Official [EYESY modes](https://github.com/critterandguitari/EYESY_Modes_OSv3) repositories
- [JetBrains](https://www.jetbrains.com/) for JetBrains Mono font
