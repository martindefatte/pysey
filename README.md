# EYESY Video Synthesizer Emulator

A macOS desktop application that emulates the [Critter & Guitari EYESY](https://www.critterandguitari.com/eyesy) video synthesizer. Run official EYESY modes on your computer with audio-reactive visuals.

![Platform](https://img.shields.io/badge/platform-macOS%20|%20Linux%20|%20Windows-blue)
![Python](https://img.shields.io/badge/python-3.9+-green)
![License](https://img.shields.io/badge/license-MIT-lightgrey)

## Features

- **Full EYESY compatibility** - Runs official v2.1 and v3.1 modes unmodified
- **Audio reactive** - Responds to microphone, audio interfaces, or system audio
- **Native macOS menus** - DAW-level menu bar access (File, Audio, OS, View, Controllers)
- **Multiple control modes** - Keyboard, mouse, MIDI controllers (including Push 3)
- **Hot reload** - Edit modes and reload without restarting
- **Virtual audio support** - Route Spotify, browsers, DAWs via Loopback/BlackHole
- **Ableton Link support** - Tempo sync with Live and other Link-enabled apps

## System Requirements

- **macOS** 12.0+ (Monterey, Ventura, Sonoma, **Sequoia 15.x supported**)
- **Python** 3.9 or higher
- **Audio** (optional) - Built-in mic, USB interface, or virtual audio device

> **Sequoia Compatibility Note:** This application uses pygame and sounddevice which are fully compatible with macOS Sequoia. On first run, macOS will prompt for microphone permission if you use live audio input.

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/yourusername/eyesy-synth-v2-emulator.git
cd eyesy-synth-v2-emulator
```

### 2. Create a virtual environment (recommended)

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

**Dependencies:**
- `pygame` - Graphics and window management
- `sounddevice` - Audio input (wraps PortAudio)
- `numpy` - Audio buffer processing
- `mido` + `python-rtmidi` - MIDI controller support
- `pyobjc-framework-Cocoa` - Native macOS menus (macOS only)

### 4. Run the emulator

```bash
# Quick start with test signal (no audio hardware needed)
python main.py --test-signal sine

# Or with your microphone
python main.py
```

## Usage

### Basic Commands

```bash
# List available audio input devices
python main.py --list-devices

# Use a specific audio device
python main.py --audio-device "MacBook Pro Microphone"

# Use a virtual audio device (for system audio)
python main.py --audio-device "BlackHole 2ch"

# Start with OS v2.1 instead of v3.1
python main.py --os v2

# Use custom modes directory
python main.py --modes-path /path/to/modes

# Fullscreen mode
python main.py --fullscreen
```

### Native macOS Menus

The emulator provides a full native macOS menu bar with:

- **File**: Open modes folder, reload current mode
- **Audio**: Select input device, test signals, gain control
- **OS Version**: Switch between v2.1 (ETC), v3.1 (Eyesy), and Custom
- **View**: Toggle overlay, mode browser, audio settings, fullscreen
- **Controllers**: Switch between keyboard/mouse/MIDI, Ableton Link settings

Menu shortcuts use standard macOS conventions (Cmd+key).

### Keyboard Controls

| Key | Action | Menu Equivalent |
|-----|--------|-----------------|
| `Tab` | Toggle UI overlay | View → Toggle Overlay |
| `B` | Open mode browser | View → Mode Browser |
| `I` | Open audio input settings | View → Audio Settings |
| `R` | Reload current mode | File → Reload Current Mode |
| `F1` | Switch to OS v2.1 (ETC) | OS Version → v2.1 (ETC) |
| `F2` | Switch to OS v3.1 (Eyesy) | OS Version → v3.1 (Eyesy) |
| `C` | Cycle controller mode | Controllers menu |
| `F` | Toggle fullscreen | View → Toggle Fullscreen |
| `←` / `→` | Previous / Next mode | - |
| `1-5` | Select knob (keyboard mode) | - |
| `↑` / `↓` | Adjust selected knob | - |
| `Space` | Manual trigger | - |
| `Esc` | Quit | EYESY Emulator → Quit |

### MIDI Controller Support

Default CC mapping (matches EYESY hardware):
- **CC 21-25**: Knobs 1-5
- **Any Note On**: Trigger

Supported controllers:
- Generic MIDI (any controller with CC output)
- Ableton Push 3
- Ableton Move

## Using Official EYESY Modes

Clone the official mode repositories:

```bash
# v3.1 modes (recommended)
git clone https://github.com/critterandguitari/EYESY_Modes_OSv3.git modes/v3

# v2.1/pygame modes
git clone https://github.com/critterandguitari/EYESY_Modes_Pygame.git modes/v2
```

Then run:

```bash
python main.py --modes-path modes/v3
```

## Routing System Audio (Spotify, Browser, etc.)

To make visuals react to music playing on your computer:

### Option 1: BlackHole (Free)

1. Install [BlackHole](https://existential.audio/blackhole/)
2. Create a Multi-Output Device in Audio MIDI Setup (your speakers + BlackHole)
3. Set the Multi-Output as your system output
4. Run: `python main.py --audio-device "BlackHole 2ch"`

### Option 2: Loopback (Paid)

1. Install [Loopback](https://rogueamoeba.com/loopback/)
2. Create a virtual device capturing your desired apps
3. Run: `python main.py --audio-device "Loopback Audio"`

## How It Works

### Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                      main.py (CLI)                          │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    Emulator (core/)                         │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐      │
│  │ ScreenManager│  │  ModeLoader  │  │   AudioMgr   │      │
│  └──────────────┘  └──────────────┘  └──────────────┘      │
└─────────────────────────────────────────────────────────────┘
         │                   │                   │
         ▼                   ▼                   ▼
┌──────────────┐    ┌──────────────┐    ┌──────────────┐
│   pygame     │    │  OS Layer    │    │  Ring Buffer │
│   display    │    │ (v2.1/v3.1)  │    │ (lock-free)  │
└──────────────┘    └──────────────┘    └──────────────┘
                           │
                           ▼
                    ┌──────────────┐
                    │    Mode      │
                    │  (draw())   │
                    └──────────────┘
```

### Mode Execution Flow

1. **Audio thread** captures samples → writes to lock-free ring buffer
2. **Main thread** reads 100 samples from buffer → updates OS object
3. **Mode's draw()** function called with OS object
4. Mode reads `eyesy.audio_in`, `eyesy.knob1-5`, calls `pygame.draw.*`
5. Frame presented to screen at 30 FPS

### OS API (What Modes See)

**v3.1 (Eyesy class):**
```python
def draw(eyesy):
    eyesy.knob1 - eyesy.knob5    # 0.0 to 1.0
    eyesy.audio_in               # Left channel (100 samples)
    eyesy.audio_in_r             # Right channel (100 samples)
    eyesy.trig                   # True when trigger fires
    eyesy.color_picker(0.5)      # Returns RGB tuple from palette
    eyesy.auto_clear = False     # Disable screen clearing for trails
```

**v2.1 (ETC class):**
```python
def draw(etc):
    etc.knob1 - etc.knob5        # 0.0 to 1.0
    etc.audio_in                 # Mono (100 samples)
    etc.audio_trig               # True when trigger fires
    etc.color_picker(0.5)        # HSV-based color picker
```

## Writing Your Own Modes

Create a folder in `modes/` with a `main.py`:

```python
# modes/MyMode/main.py
import pygame

def setup(eyesy):
    """Called once when mode loads."""
    pass

def draw(eyesy):
    """Called every frame (30 FPS)."""
    # Get audio level
    level = abs(eyesy.audio_in).mean()

    # Get color from knob
    color = eyesy.color_picker(eyesy.knob1)

    # Draw a circle that pulses with audio
    radius = int(50 + level * 200)
    center = (640, 360)
    pygame.draw.circle(eyesy.screen, color, center, radius)
```

## Troubleshooting

### "No audio input devices found"

```bash
# Check if sounddevice can see your devices
python -c "import sounddevice; print(sounddevice.query_devices())"
```

If empty, install PortAudio:
```bash
brew install portaudio
pip uninstall sounddevice
pip install sounddevice
```

### "Permission denied" for microphone (macOS)

Go to **System Settings → Privacy & Security → Microphone** and enable access for Terminal (or your IDE).

### Modes not loading

- Ensure mode folder contains `main.py` with a `draw()` function
- Check the console for error messages
- Press `R` to reload after fixing errors

### Low frame rate

- Close other GPU-intensive applications
- Try a smaller window: `python main.py --width 854 --height 480`

## Building Standalone App

To create a standalone `.app` that non-developers can double-click to run:

### Option 1: py2app (Recommended for macOS)

py2app provides better native menu integration on macOS:

```bash
# Create virtual environment and install dependencies
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt py2app

# Build the app
python setup.py py2app
```

The app will be created at `dist/EYESY Emulator.app`.

### Option 2: PyInstaller (Cross-platform)

```bash
# Create virtual environment and install dependencies
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt pyinstaller

# Run the build script
python build_app.py
```

The app will be created at `dist/EYESY Emulator.app` (~37 MB).

### Install & Distribute

```bash
# To install locally
cp -r "dist/EYESY Emulator.app" /Applications/

# To distribute as a zip (~15 MB)
cd dist
zip -r "EYESY-Emulator-macOS.zip" "EYESY Emulator.app"
```

### First Launch (Gatekeeper)

Since the app isn't signed with an Apple Developer certificate, users need to:
1. **Unzip** the downloaded file
2. **Drag** `EYESY Emulator.app` to Applications folder
3. **Right-click** the app → select **Open**
4. Click **Open** in the security dialog
5. After the first launch, it will open normally with double-click

### Optional: Create DMG Installer

```bash
# Install create-dmg
brew install create-dmg

# Build app and create DMG
python build_app.py --dmg
```

## Adding New Modes

Modes are Python scripts that generate visuals. There are several ways to add modes:

### Option 1: User Modes Folder (Recommended)

Create a folder at `~/EYESY_Modes/` - the app automatically checks this location:

```bash
mkdir -p ~/EYESY_Modes
```

Then add mode folders there. Each mode is a folder containing a `main.py`:

```
~/EYESY_Modes/
├── MyMode1/
│   └── main.py
├── MyMode2/
│   └── main.py
└── CoolVisuals/
    └── main.py
```

### Option 2: Official EYESY Modes

Download the official Critter & Guitari modes:

```bash
# v3.1 modes (recommended)
git clone https://github.com/critterandguitari/EYESY_Modes_OSv3.git ~/EYESY_Modes

# Or v2.1 modes
git clone https://github.com/critterandguitari/EYESY_Modes_Pygame.git ~/EYESY_Modes
```

### Option 3: Specify Path at Launch (Development)

```bash
python main.py --modes-path /path/to/your/modes
```

### Mode File Structure

Each mode folder must contain a `main.py` with at least a `draw()` function:

```python
# MyMode/main.py
import pygame

def setup(eyesy):
    """Called once when mode loads (optional)."""
    pass

def draw(eyesy):
    """Called every frame (required)."""
    # Access knobs (0.0 to 1.0)
    size = eyesy.knob1 * 100
    hue = eyesy.knob2

    # Get audio (100 samples, -1.0 to 1.0)
    audio_level = abs(eyesy.audio_in).mean()

    # Get color from palette
    color = eyesy.color_picker(hue)

    # Draw with pygame
    pygame.draw.circle(
        eyesy.screen,
        color,
        (640, 360),
        int(size + audio_level * 200)
    )

    # React to trigger
    if eyesy.trig:
        pygame.draw.rect(eyesy.screen, color, (0, 0, 1280, 10))
```

### Mode API Reference

**Knobs (all 0.0 to 1.0):**
- `eyesy.knob1` through `eyesy.knob5`

**Audio:**
- `eyesy.audio_in` - numpy array of 100 samples (left channel)
- `eyesy.audio_in_r` - right channel (v3 only)

**Trigger:**
- `eyesy.trig` - True when audio trigger fires or Space pressed (v3)
- `eyesy.audio_trig` - same but for v2 modes

**Colors:**
- `eyesy.color_picker(value)` - returns RGB tuple from palette
- `eyesy.color_picker_lfo(speed)` - cycling color (v3 only)

**Screen:**
- `eyesy.screen` - pygame Surface (1280x720)
- `eyesy.auto_clear` - set to False for trails/persistence

**Constants:**
- Screen is always 1280x720 pixels
- Frame rate is 30 FPS
- Audio buffer is 100 samples

### Reloading Modes

Press **R** to reload the current mode after editing - no need to restart the app.

## License

MIT License - See LICENSE file for details.

## Acknowledgments

- [Critter & Guitari](https://www.critterandguitari.com/) for creating the EYESY
- Official [EYESY modes](https://github.com/critterandguitari/EYESY_Modes_OSv3) for reference
