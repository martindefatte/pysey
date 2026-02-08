# Pysey Video Synthesizer

A macOS desktop application for real-time, audio-reactive visuals. Pysey is compatible with EYESY™ and ETC visual modes by [Critter & Guitari®](https://www.critterandguitari.com/eyesy) — Python scripts that generate live visuals driven by audio input from a microphone, audio interface, or system audio.

## System Requirements

- **macOS 11+** (Big Sur or later)
- **Apple Silicon or Intel Mac** (universal2 binary — runs natively on both architectures)
- **Audio input** — built-in microphone, USB audio interface, or virtual audio device (Loopback, BlackHole)
- **MIDI controller** (optional) — any class-compliant USB or Bluetooth MIDI device
- **Ableton Link** (optional) — sync triggers to the beat with any Link-enabled app
- **Git** (optional) — required for bulk mode install (included with Xcode Command Line Tools)

## Getting Started

### First Launch (Gatekeeper)

Since the app is not notarized with Apple, macOS will block it on first launch:

1. Right-click (or Control-click) the app → **Open**
2. Click **Open** in the security dialog
3. After the first launch, it opens normally with a double-click

### First Launch (Modes)

On first launch, the app creates a writable modes folder at `~/Documents/Pysey Modes/` and copies the bundled visual modes there.

To install the full set of official modes:
1. **File > Install All Official Modes...**
2. Click **Install All** and wait for the download to complete
3. Press **Cmd+B** to browse your installed modes

### Choosing an Audio Source

Go to **Audio > Audio Input Settings...** (Cmd+I) to select your audio input:

- **Built-in Microphone** — reacts to room audio
- **Audio interface** — plug in a mic or instrument
- **Virtual audio** — route Spotify, browser, or DAW audio using [BlackHole](https://existential.audio/blackhole/) (free) or [Loopback](https://rogueamoeba.com/loopback/) (paid)

## What Is EYESY?

The [EYESY](https://www.critterandguitari.com/eyesy) is a hardware video synthesizer by Critter & Guitari. It listens to audio and generates real-time visuals — think music visualizer you can perform with. It has 5 knobs that control visual parameters, and runs Python scripts called "modes" that define the visuals.

Pysey faithfully recreates that experience on your Mac.

## Features

- **Audio-reactive visuals** — responds to any audio input in real time
- **100+ official modes** — install all Critter & Guitari visual modes
- **Community modes** — download from Patchstorage (File > Browse Patchstorage)
- **5 virtual knobs** — control visual parameters with keyboard (1-5 + arrows) or MIDI
- **MIDI controller support** — connect any MIDI controller for knobs, triggers, and scene recall
- **Scene system** — save and recall complete visual states (mode + knobs + settings)
- **Color palettes** — 12 built-in palettes + custom palette editor (OS v3.1)
- **Ableton Link** — sync triggers to the beat with Ableton Live and 300+ other apps
- **Video output** — Syphon (VJ apps), NDI (network broadcast), OBS Virtual Camera (Zoom, Teams, Meet)
- **Hot reload** — edit mode scripts and reload without restarting (Cmd+R)

## Keyboard Controls

### Essentials

| Key | Action |
|-----|--------|
| `←` / `→` | Previous / next mode |
| `1`-`5` | Select knob |
| `↑` / `↓` | Adjust selected knob |
| `Space` | Fire manual trigger |
| `Tab` | Toggle status overlay (OSD) |
| `?` | Toggle keyboard shortcuts help |
| `P` | Toggle persist/trails |

### Scenes

| Key | Action |
|-----|--------|
| `[` / `]` | Previous / next scene |
| `Shift+S` | Save current state as scene |
| `Shift+D` | Delete current scene |

### Menu Shortcuts

| Key | Action |
|-----|--------|
| `Cmd+B` | Mode Manager |
| `Cmd+D` | Browse official modes |
| `Cmd+Shift+D` | Browse Patchstorage community modes |
| `Cmd+R` | Reload current mode |
| `Cmd+I` | Audio input settings |
| `Cmd+L` | Scene Manager |
| `fn+F` | Toggle fullscreen |

## MIDI Setup

1. Connect your MIDI controller
2. **Controllers > MIDI Device** — select your controller
3. **Controllers > MIDI Channel** — select channel (or Omni for all)

Default knob mappings:
- **OS v2:** CC 21-25 (Knobs 1-5)
- **OS v3:** CC 20-24 (Knobs 1-5)

Customize mappings via **Controllers > MIDI CC Settings...**

## Triggers

Triggers are momentary signals that modes react to — spawning particles, changing colors, advancing animations. Press **Space** to fire a manual trigger at any time.

**Trigger Sources** (set via Controllers > Trigger Source):
- **Audio** — fires when audio input exceeds the trigger threshold
- **LINK Quarter Note** — fires once per beat via Ableton Link
- **LINK Eighth Note** — fires twice per beat via Ableton Link
- **Midi Clock Quarter Note** — fires once per beat via MIDI clock
- **Midi Clock Eighth Note** — fires twice per beat via MIDI clock
- **Midi Notes** — fires on any MIDI note-on message

**Trigger Threshold** controls sensitivity for audio triggers. Adjust via Audio Settings (Cmd+I) or by dragging the "Trig Thresh" value in the OSD overlay. The threshold only applies when the trigger source is "Audio" — it appears greyed out for other trigger sources.

## Ableton Link

Sync visuals to the beat with Ableton Live or other Link-enabled apps:

1. **Controllers > Enable Ableton Link**
2. **Controllers > Trigger Source > LINK Quarter Note** (or Eighth Note)
3. Start playback in your Link-enabled app — triggers fire on the beat

## Video Output

Send Pysey's visuals to other applications. Only one output can be active at a time.

**Menu:** View > Video Output

| Method | Use Case | Device Name in Receiving App |
|--------|----------|------------------------------|
| **Syphon (Pysey)** | VJ apps (Resolume, VDMX, EBOsuite) | "Pysey" |
| **NDI (Pysey)** | OBS (with NDI plugin), broadcast | "Pysey" |
| **OBS Virtual Camera (Pysey)** | Zoom, Google Meet, Teams, Discord | "OBS Virtual Camera" |

**OBS Virtual Camera setup:** Requires [OBS Studio](https://obsproject.com/) 30+ installed. First time only: launch OBS, click Start Virtual Camera, then Stop Virtual Camera, then quit OBS. After that, enable in Pysey and select "OBS Virtual Camera" as your camera in Zoom/Meet/Teams.

**Note:** The OBS Virtual Camera is a shared resource. When enabled in Pysey, Pysey owns the output. When disabled, OBS can use it normally again. No permanent changes are made.

## File Locations

| Data | Location |
|------|----------|
| Modes & scenes | `~/Documents/Pysey Modes/` |
| Settings | `~/Library/Application Support/Pysey/config.json` |
| Screenshots | `~/Documents/Pysey Modes/grabs/` |

## Troubleshooting

**App won't open:** Right-click → Open on first launch (Gatekeeper bypass).

**No audio reactivity:** Check Audio > Audio Input Settings (Cmd+I). Make sure the correct device is selected and the input level bar is moving.

**No modes loaded:** File > Install All Official Modes to download official modes. Or press Cmd+B to check the Mode Manager.

**MIDI not responding:** Check Controllers > MIDI Device is set to your controller, and the channel matches (or use Omni).

**Cloud storage warning:** Do not store the app on iCloud, Dropbox, or other cloud-synced folders. Cloud sync can corrupt the code signature and prevent the app from launching.

## Ableton Live Resources

The included `ableton_live_resources` folder contains an Ableton Live project with pre-configured MIDI CC and Program Change mappings for controlling Pysey. Open it in Ableton Live and route MIDI to Pysey via the macOS IAC Driver.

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

## License

GPL v3 — See the LICENSE file for details.

EYESY™ is a trademark of Critter & Guitari®.
