# Ableton Push 3 & Move Controller Support

> **Status: UNTESTED** — Do not document in README until verified on real hardware.

---

## Overview

Dedicated controller classes exist for Push 3 and Move, but neither has been tested on actual hardware. The CC numbers, note ranges, and encoder behavior are based on documentation and assumptions, not real-world verification.

Generic MIDI already handles Push 3 fine (the "They Want Blood Brand" custom mode uses Push 3 via standard MIDI CC), so these dedicated classes are low-priority until someone has hardware to verify them.

---

## Files

| File | Status | Notes |
|------|--------|-------|
| `controllers/push3.py` | Implemented, untested | CC mappings based on docs |
| `controllers/move.py` | **EXPERIMENTAL** | Placeholder CC numbers |
| `controllers/manager.py` | Integrated | Both registered in `CONTROLLER_TYPES` |

---

## Push 3 Implementation

**Encoder mapping:** CC 71-75 → Knobs 1-5 (relative encoding, centered at 64)
- Values 1-63: clockwise (positive delta)
- Values 65-127: counter-clockwise (negative delta)
- 0.02 scaling factor per encoder tick

**Navigation:** Note 44 = prev mode, Note 45 = next mode

**Trigger:** Any pad note 36-99 fires trigger

**Auto-detection:** Scans MIDI input names for "push" and "3"

### What needs verification

- [ ] Are Push 3 encoders actually CC 71-75 in controller mode?
- [ ] Is relative encoding centered at 64 correct?
- [ ] Are pad notes 36-99?
- [ ] Are navigation arrows notes 44-45?
- [ ] Does the auto-detected MIDI port name contain "push" and "3"?
- [ ] Is the 0.02 scaling factor per tick responsive enough?

---

## Move Implementation

**EXPERIMENTAL — All mappings are placeholders.**

**Encoder mapping:** CC 14-18 → Knobs 1-5 (assumed absolute, 0-127)

**Trigger:** Pad notes 36-51 (16 pads, tentative)

**Navigation:** None implemented

**Auto-detection:** Scans MIDI input names for "move"

### What needs verification

- [ ] What CC numbers do Move encoders actually send?
- [ ] Are encoders absolute (0-127) or relative?
- [ ] What note range do Move pads use?
- [ ] Does Move have navigation controls?
- [ ] What is the MIDI port name for auto-detection?

---

## Testing Procedure

1. Connect Push 3 or Move via USB
2. Launch: `python main_qt.py`
3. Controllers > MIDI Device — verify device appears
4. Select the device
5. Use a MIDI monitor app (e.g., MIDI Monitor by Snoize) to log the actual CC/note numbers the device sends
6. Compare against the mappings in the controller files
7. Test: turn encoders → knobs should move in OSD
8. Test: press pads → trigger should flash ON in OSD
9. Test (Push 3 only): press arrows → mode should change

### If mappings are wrong

Update the constants at the top of each controller file:

**Push 3** (`controllers/push3.py`):
```python
ENCODER_CC_START = 71   # First encoder CC number
ENCODER_CC_END = 75     # Last encoder CC number
NAV_LEFT_NOTE = 44
NAV_RIGHT_NOTE = 45
PAD_NOTE_MIN = 36
PAD_NOTE_MAX = 99
```

**Move** (`controllers/move.py`):
```python
ENCODER_CC_START = 14   # PLACEHOLDER
ENCODER_CC_END = 18     # PLACEHOLDER
PAD_NOTE_MIN = 36       # PLACEHOLDER
PAD_NOTE_MAX = 51       # PLACEHOLDER
```

---

## Why Generic MIDI Already Works

Push 3 sends standard MIDI CC messages. The generic MIDI controller path (Controllers > MIDI CC Settings) lets you map any CC to any knob. The dedicated Push3/Move classes add:

- Auto-detection by device name
- Hardware-specific relative encoder math
- Hardcoded navigation button mappings

For most use cases, configuring Push 3 through MIDI CC Settings is equivalent and already verified to work.
