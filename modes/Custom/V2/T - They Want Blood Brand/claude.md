# They Want Blood Brand — EYESY Mode

## Resume Context

This is an **EYESY OS v2** mode for live visual performance. It displays cycling text phrases over tinted background images, with an intermittent logo overlay. Designed for use with Ableton Push 3 via audio and MIDI, running high-BPM tracks (140-180) with half-time groove.

**Status:** Functional, ready for live testing.

---

## Project Intent

A branded visual instrument for "They Want Blood" that:
- Displays phrases from `words.txt` on audio/MIDI triggers
- Shows background images selectable via knob
- Periodically fades in a logo, timed to track energy
- Provides subtle text trails for visual continuity
- Runs stable over long performance sessions

---

## Architecture

### File Structure
```
T - They Want Blood Brand/
├── main.py          # Active mode (reviewed/optimized)
├── main_save1.py    # Historical backup
├── main_save2.py    # Historical backup
├── main_save3.py    # Historical backup (different approach, incompatible)
├── words.txt        # Phrases, one per line
├── Font/            # Drop .ttf or .otf here
├── Backgrounds/     # Background images (any format)
├── Logo/            # Single .png logo file
└── claude.md        # This file
```

### Mode Lifecycle
- `setup(screen, etc)` — Called once at mode load. Pre-loads all assets.
- `draw(screen, etc)` — Called every frame. Must not block.

### Key Globals
| Variable | Purpose |
|----------|---------|
| `backgrounds` | List of pre-loaded pygame surfaces |
| `trail_layer` | Persistent SRCALPHA surface for text/logo trails |
| `trigger_count` | Accumulator for logo timing |
| `logo_state` | State machine: hidden → fading_in → holding → fading_out |

---

## Controls

| Knob | Function | Range |
|------|----------|-------|
| Knob 1 | Font size | 20–170 |
| Knob 2 | Logo size | 0.3x–1.8x |
| Knob 3 | Logo color tint | Color picker |
| Knob 4 | Text color | Color picker |
| Knob 5 | Background selection + tint | Selects image, tints overlay |

| Trigger | Action |
|---------|--------|
| Audio trigger | Advance word |
| MIDI note | Advance word |
| 64 triggers accumulated | Logo fades in |

---

## Configuration Constants (main.py lines 30-35)

```python
TRAIL_FADE = 25           # Higher = faster fade (1-255)
LOGO_TRIGGER_COUNT = 64   # Logo appears every N triggers
LOGO_FADE_IN_TIME = 1.0   # seconds
LOGO_HOLD_TIME = 4.0      # seconds
LOGO_FADE_OUT_TIME = 0.8  # seconds
```

At 140-180bpm, 64 triggers ≈ 20-27 seconds between logo appearances.

---

## Decisions Log

### 2024-11 — Initial Development
- Created mode with background selection, word cycling, logo overlay
- Multiple save versions created during iteration

### 2025-01 — Review and Optimization

**Problem:** `main.py` loaded background images from disk every frame (line 107 in original). Caused frame drops.

**Solution:** Pre-load all backgrounds into memory at setup. Index into list during draw.

---

**Problem:** Logo timing used `random.random() < 0.01` — unpredictable, not musical.

**Solution:** Trigger accumulation. Logo appears after N audio triggers, creating loose beat-sync.

---

**Problem:** Logo fade used frame counts — varied with frame rate.

**Solution:** Time-based state machine using `time.time()`.

---

**Problem:** User wanted visual trails on text.

**Solution:** Separate `trail_layer` (SRCALPHA surface) that persists between frames. Each frame:
1. Subtract from RGBA values (fade old content)
2. Render new text/logo onto layer
3. Composite onto screen after background

Trails affect text and logo only — backgrounds remain solid.

---

## Rejected Approaches

| Approach | Why Rejected |
|----------|--------------|
| `words.json` instead of `words.txt` | User prefers simpler plain-text format for end-user customization |
| Timer-based background cycling | User prefers knob control for intentional selection |
| Binary logo on/off | Gradual fade is less jarring |
| MIDI clock sync for logo | Added complexity; trigger accumulation achieves similar feel |
| Global trails (affecting everything) | Would make backgrounds smear; isolated to text/logo layer instead |

---

## Performance Context

- **Hardware:** EYESY (Critter & Guitari)
- **OS:** v2 (not v3)
- **Control source:** Ableton Push 3 via audio + MIDI
- **Typical BPM:** 140-180 with half-time groove
- **Control style:** LFOs on Push 3 sending CC to knobs at slow rates; knob5 typically static

---

## Non-Goals

- Desktop pygame application (this is EYESY-specific)
- v3 compatibility (different API assumptions)
- FFT/spectrum visualization
- Complex MIDI mapping beyond note triggers
- Auto-advancement without audio input

---

## Testing Checklist

- [ ] Stable frame rate over 10+ minutes
- [ ] Text trails visible but subtle
- [ ] Logo appears periodically, fades smoothly
- [ ] Word cycling responds to audio transients
- [ ] Knob controls feel responsive
- [ ] Works with different background image counts
- [ ] Graceful behavior with missing assets

---

## Future Considerations

If revisiting this mode:

1. **Trail intensity knob** — Could map trail fade to a knob for live control
2. **Logo trigger threshold** — Could expose `LOGO_TRIGGER_COUNT` to a knob or MIDI CC
3. **MIDI clock sync** — If EYESY v2 exposes `etc.midi_clk`, could implement true bar-synced logo timing
4. **Text position variation** — Slight random offset on each trigger for visual interest

---

## Constraints for AI Sessions

When working on this project:

1. **Target OS v2** — Do not assume v3 features
2. **No disk I/O in draw()** — Pre-load everything in setup()
3. **Preserve .txt format** — User wants simple end-user customization
4. **Minimal changes** — This is production code; surgical edits only
5. **Test assumptions** — Reference official EYESY modes if unsure about API
