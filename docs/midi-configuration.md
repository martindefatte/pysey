# MIDI Configuration Guide

Control the EYESY emulator with MIDI controllers for hands-on knob manipulation and trigger control.

---

## Quick Start

1. Connect your MIDI controller
2. **Controllers > MIDI Device** > Select your device
3. Turn knobs on your controller - the emulator responds!

---

## MIDI Device Selection

**Menu:** Controllers > MIDI Device

Lists all available MIDI input devices. Select your controller to activate it.

The selected device persists across sessions - it will auto-reconnect on next launch.

---

## MIDI Channel

**Menu:** Controllers > MIDI Channel

| Option | Behavior |
|--------|----------|
| Omni (All) | Responds to all MIDI channels |
| 1 (Hardware Default) | Channel 1 only (matches EYESY hardware default) |
| 2-16 | Specific channel only |

**Tip:** Use Omni for simple setups. Use a specific channel when multiple devices share a MIDI bus.

---

## MIDI CC Settings

**Menu:** Controllers > MIDI CC Settings...

Configure which MIDI CC (Control Change) numbers map to which knobs.

### OS-Specific Settings

The emulator maintains **separate CC settings for each OS version**. This allows you to:
- Use different CC mappings for v2 and v3 modes
- Match your hardware's actual CC configuration
- Switch between OS versions without losing your mappings

### Default CC Mappings

| Knob | v2.3 Default | v3.1 Default |
|------|--------------|--------------|
| Knob 1 | CC 21 | CC 20 |
| Knob 2 | CC 22 | CC 21 |
| Knob 3 | CC 23 | CC 22 |
| Knob 4 | CC 24 | CC 23 |
| Knob 5 | CC 25 | CC 24 |

### v3-Only CC Options

When editing v3.1 settings, additional CC mappings are available:

| Control | Default | Description |
|---------|---------|-------------|
| Auto Clear | -1 (disabled) | Toggle persist/trails via MIDI |
| FG Palette | -1 (disabled) | Cycle foreground palette |
| BG Palette | -1 (disabled) | Cycle background palette |

Set to -1 to disable, or 0-127 for a specific CC number.

### Reset to Defaults

Click "Reset to Defaults" in the MIDI CC Settings dialog to restore the factory CC mappings for the current OS version.

---

## Trigger Source

**Menu:** Controllers > Trigger Source

| Source | Behavior |
|--------|----------|
| Audio Level | Triggers when audio exceeds threshold |
| MIDI Note | Triggers on any MIDI note-on message |
| Ableton Link | Triggers once per beat (requires Link enabled) |

**Space bar** always fires a manual trigger regardless of selected source.

---

## MIDI Notes Display

The OSD (Tab key) shows a grid of MIDI notes received:
- Notes light up when pressed
- Useful for verifying your controller is connected
- Shows note numbers visually

---

## Ableton Link

**Menu:** Controllers > Enable Ableton Link

Syncs the emulator's trigger to Ableton Live or other Link-enabled applications.

When enabled:
- Trigger fires once per beat
- Tempo shown in OSD
- Works across devices on the same network

**Requires:** `pip install aalink`

---

## Hardware Matching

### Developing for Real EYESY

When developing modes in the emulator to deploy on real hardware:

1. **Match CC settings** - Set your emulator CCs to match your hardware config
2. **Use same MIDI channel** - Typically channel 1 for EYESY hardware
3. **Test trigger source** - Hardware defaults to audio trigger

### Importing from Hardware

When importing from v3 hardware, the emulator can read the device's CC configuration from `/sdcard/System/config.json` and apply it automatically.

---

## Supported Controllers

The emulator works with any class-compliant MIDI controller. Tested with:

- **Akai LPD8** - 8 pads + 8 knobs
- **Akai LPK25** - 25-key keyboard
- **Generic MIDI keyboards**
- **Ableton Push 3** (basic support)
- **Ableton Move** (basic support)

### Controller Tips

- Map your controller's knobs to CC 20-24 (v3) or CC 21-25 (v2)
- Use pads/keys for MIDI note triggers
- Consider a controller with at least 5 knobs for full control

---

## Troubleshooting

### Controller Not Listed

1. Check the controller is powered on and connected
2. **Controllers > MIDI Device** > Refresh by opening menu again
3. Verify with: `python main_qt.py --list-midi`

### Knobs Not Responding

1. Check MIDI channel matches (try Omni first)
2. Verify CC numbers in **Controllers > MIDI CC Settings...**
3. Check OSD - MIDI notes grid should show activity

### Wrong Knobs Moving

Your controller's CC numbers don't match. Either:
- Reconfigure your controller to send the expected CCs
- Adjust **Controllers > MIDI CC Settings...** to match your controller

### No Trigger from Notes

1. Set trigger source to "MIDI Note"
2. Verify notes appear in OSD MIDI grid
3. Check MIDI channel setting

---

## MIDI Program Change (v3 only)

**Menu:** Scenes > MIDI PC Mapping... (Cmd+Shift+M)

MIDI Program Change (PC) messages recall scenes from the active collection, matching EYESY v3 hardware behavior.

### How Scene Recall Works

| Mapping Type | Behavior |
|--------------|----------|
| **Implicit** | PC 0 → Scene 1, PC 1 → Scene 2, etc. (first 128 scenes) |
| **Explicit** | Custom mapping: PC 42 → "My Favorite Scene" |

Explicit mappings take priority. If you assign PC 5 to Scene #20, receiving PC 5 will always load Scene #20, not Scene #6 (which is what implicit mapping would select).

### Configuring PC Mappings

1. Open **Scenes > MIDI PC Mapping...** (Cmd+Shift+M)
2. Select the scene collection to configure
3. Assign PC numbers (1-128) to scenes in the dropdown
4. Click "Save" to confirm

**Clearing mappings:**
- Set a scene's PC dropdown to "—" to remove its explicit mapping
- Click "Clear All" to remove all explicit mappings from the collection

### Scene Manager Integration

Scenes with explicit PC mappings show an orange `[PC N]` badge in the Scene Manager:

```
♦ S - Circle Grid [v3] [PC 1]
♦ S - Audio Waveform [v3] [PC 42]
♦ T - Ball of Mirrors [v3]        ← no explicit mapping
```

**Context menu:** Right-click a scene to quickly assign, change, or remove its PC mapping.

### Hardware Sync

When pushing scenes to v3 hardware:
- PC mappings are included in the scene data
- Hardware receives the same PC-to-scene associations
- Scenes without explicit mappings use implicit (PC = scene number - 1)

### Limitations

- PC messages use numbers 0-127 (displayed as 1-128 in UI)
- Only the first 128 scenes can be recalled implicitly
- Collections with more than 128 scenes require explicit mappings for scenes 129+
- v2 hardware does not support MIDI PC scene recall

---

## Example: Akai LPD8 Setup

The LPD8 has 8 pads and 8 knobs. Default Program 1 sends:
- Knobs: CC 1-8
- Pads: Notes 36-43

To use with EYESY emulator:

**Option A: Reconfigure LPD8**
Use Akai's editor to set knobs 1-5 to CC 20-24 (v3) or CC 21-25 (v2).

**Option B: Reconfigure Emulator**
1. **Controllers > MIDI CC Settings...**
2. Set Knob 1-5 to CC 1-5
3. Click OK

Now your LPD8 knobs control EYESY knobs!
