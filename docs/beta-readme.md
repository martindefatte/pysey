# Pysey Video Synthesizer

A macOS desktop application for real-time, audio-reactive visuals. Pysey is compatible with EYESY™ and ETC visual modes by [Critter & Guitari®](https://www.critterandguitari.com/eyesy) — Python scripts that generate live visuals driven by audio input from a microphone, audio interface, or system audio.

## System Requirements

- **macOS 11+** (Big Sur or later)
- **Apple Silicon Mac** (M1/M2/M3/M4 or later) — Intel Macs are not currently supported

## Getting Started

### First Launch (Gatekeeper)

Since the app is not notarized with Apple, macOS will block it on first launch:

1. Right-click (or Control-click) the app → **Open**
2. Click **Open** in the security dialog
3. After the first launch, it opens normally with a double-click

### First Launch (Modes)

On first launch, the app creates a writable modes folder at `~/Documents/Pysey Modes/` and copies the bundled visual modes there.

To install the full set of official modes:
1. **File > Install Stock Modes...**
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
- **Syphon output** — stream visuals to VJ apps (EBOsuite, Resolume, VDMX, etc.)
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
| `Cmd+D` | Download official modes |
| `Cmd+Shift+D` | Browse Patchstorage community modes |
| `Cmd+R` | Reload current mode |
| `Cmd+I` | Audio input settings |
| `Cmd+L` | Scene Manager |
| `Cmd+F` | Toggle fullscreen |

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

**Trigger Sources** (set via Controllers menu):
- **Audio Level** — fires when audio input exceeds the trigger threshold
- **MIDI Note** — fires on any MIDI note-on message
- **Ableton Link** — fires once per beat when synced to Link

**Trigger Threshold** controls sensitivity for audio-level triggers. Adjust via Audio Settings (Cmd+I) or by dragging the "Trig Thresh" value in the OSD overlay. The threshold only applies when the trigger source is "Audio Level" — it appears greyed out and is not adjustable when using MIDI or Link triggers.

## Ableton Link

Sync visuals to the beat with Ableton Live or other Link-enabled apps:

1. **Controllers > Enable Ableton Link**
2. **Controllers > Trigger Source > Ableton Link**
3. Start playback in your Link-enabled app — triggers fire once per beat

## File Locations

| Data | Location |
|------|----------|
| Modes & scenes | `~/Documents/Pysey Modes/` |
| Settings | `~/Library/Application Support/Pysey/config.json` |
| Screenshots | `~/Documents/Pysey Modes/grabs/` |

## Troubleshooting

**App won't open:** Right-click → Open on first launch (Gatekeeper bypass).

**No audio reactivity:** Check Audio > Audio Input Settings (Cmd+I). Make sure the correct device is selected and the input level bar is moving.

**No modes loaded:** File > Install Stock Modes to download official modes. Or press Cmd+B to check the Mode Manager.

**MIDI not responding:** Check Controllers > MIDI Device is set to your controller, and the channel matches (or use Omni).

**Cloud storage warning:** Do not store the app on iCloud, Dropbox, or other cloud-synced folders. Cloud sync can corrupt the code signature and prevent the app from launching.

## Ableton Live Resources

The included `ableton_live_resources` folder contains an Ableton Live project with pre-configured MIDI CC and Program Change mappings for controlling Pysey. Open it in Ableton Live and route MIDI to Pysey via the macOS IAC Driver.

## License

GPL v3 — See the LICENSE file for details.

EYESY™ is a trademark of Critter & Guitari®.
