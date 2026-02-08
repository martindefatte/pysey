# Randumbizer VCR O+-TR — EYESY Mode

## Resume Context

This is an **EYESY OS v2** meta-mode that cycles through installed modes on musical bar divisions, with a retro VCR on-screen display overlay. Based on the Randomizer O+-TR by Critter & Guitari (BSD 3-Clause).

**Status:** Functional, ready for live use.

---

## Project Intent

A musically-synced visual randomizer that:
- Loads and cycles through installed EYESY modes via `sys.modules`
- Switches modes on bar boundaries (4/8/16/32 bars, counted from triggers)
- Infers PLAY/STOP state from trigger activity (Link, MIDI, or audio)
- Displays VCR HUD overlay (PLAY/STOP, set timer, blinking clock, tape speed)
- Renders VCR text to a separate SRCALPHA overlay surface for crisp readability above all trails/persistence
- Drifts target mode knob values via KnobCountdown random walk

---

## Architecture

### File Structure
```
Randumbizer VCR O+-TR/
├── main.py          # Mode script (do not rename)
├── font/            # VCR OSD Mono font (VCR_OSD_MONO_1.001.ttf)
├── CLAUDE.md        # This file
└── README.md        # User-facing documentation
```

### Mode Lifecycle
- `setup(screen, etc)` — Loads VCR font, creates veil + SRCALPHA overlay, pre-computes text dimensions, initializes KnobCountdown instances, picks initial random mode.
- `draw(screen, etc)` — Backup state, detect play/stop, count beats, switch modes, inject fake knobs, call target draw(), restore state, apply veil, draw VCR overlay to SRCALPHA surface, blit to screen.

### Key Components
| Component | Purpose |
|-----------|---------|
| `KnobCountdown` | Smooth random walk interpolator for knob values (from Randomizer) |
| State backup/restore | Isolates target mode from corrupting Randomizer state |
| `sys.modules` loading | Retrieves already-imported modes without setup() |
| Beat counter | Counts triggers for bar-synced mode switching |
| Play/Stop inference | Detects transport state from trigger timing (5s timeout) |
| Self-trigger fallback | Audio onset detection from `etc.audio_in` when engine triggers aren't firing |
| SRCALPHA overlay | Separate transparent surface for VCR text, cleared each frame |
| Manual clock shapes | `--:--` drawn with `pygame.draw.rect()` for pixel-perfect VCR alignment |

### Rendering Order
```
1. Target mode draws to screen          (mode.draw(screen, etc))
2. Restore real knob values
3. Veil overlay (K4 controls trail opacity)
4. VCR overlay (SRCALPHA surface, blitted on top)
   a. Clear overlay to transparent
   b. Draw semi-transparent black bg patches (0,0,0,90) behind each element
   c. Render text with drop shadows (+2,+2 black offset)
   d. Clock "--:--" drawn as manual shapes (not font-rendered)
   e. Blit overlay to screen
```

### VCR Overlay Technical Details

**SRCALPHA overlay pattern:** VCR text renders to a `pygame.SRCALPHA` surface (cleared to transparent each frame), then blitted onto the screen. This prevents VCR text from becoming part of the persistent screen content that target modes and veil affect.

**Semi-transparent bg patches:** Each text element has a `(0, 0, 0, 90)` rectangle behind it on the overlay surface. When the overlay is blitted to screen, these cover any old text remnants, preventing digit buildup/ghosting.

**Frame-counted blink:** The `--:--` blink uses a frame counter (toggles every 30 frames) instead of `time.time()`. This is immune to target modes that corrupt time-related state (observed with LFO modes and Trigon Traveler).

**Manual clock shapes:** The `--:--` element is NOT font-rendered. Dashes are thin horizontal `pygame.draw.rect()` rectangles and colon dots are small squares, all manually positioned. Font rendering produced inconsistent character placement that didn't match VCR aesthetics. Current values:
- Dash: 60% of cell width, 4px tall, centered horizontally in cell
- Colon dots: 5x5 squares at 20% and 60% of char height
- Dashes vertically centered between the two colon dots
- Drop shadows on all shapes (+2,+2 black offset)
- Bg box always visible (stays when dashes blink off)

**Accumulated timer:** `accumulated_time` banks elapsed time on each STOP transition. On PLAY, display = `accumulated_time + (now - play_start_time)`. Timer never resets to 00:00:00 unless the mode is reloaded.

---

## Controls

| Knob | Function | Range |
|------|----------|-------|
| Knob 1 | Knob drift speed | Slow (0.1) to fast (1.0) randomization |
| Knob 2 | Trigger injection | Slow to fast audio_trig toggling |
| Knob 3 | Mode switch interval | 4 / 8 / 16 / 32 bars |
| Knob 4 | Trail/veil opacity | 0 (long trails) to 200 alpha (short trails) |
| Knob 5 | Unused | — |

| State | Detection |
|-------|-----------|
| PLAY | Triggers arriving (gap < 5 seconds) |
| STOP | No trigger for 5+ seconds |

---

## VCR Overlay Elements

| Position | Element | Rendering | Behavior |
|----------|---------|-----------|----------|
| Top-left | PLAY / STOP | Font + drop shadow | Transport state from trigger inference |
| Top-right | --:-- | Manual `pygame.draw.rect()` shapes | Dashes blink (frame-counted ~1s), colon always visible, bg box always visible |
| Bottom-left | SLP | Font + drop shadow | Static (Super Long Play tape speed) |
| Bottom-left | AT | Font + drop shadow | Appears right of SLP when self-trigger fallback is active |
| Bottom-right | HH:MM:SS | Font + drop shadow | Set timer, accumulates across PLAY/STOP, never resets |

---

## Configuration Constants

| Constant | Value | Purpose |
|----------|-------|---------|
| `PLAY_TIMEOUT` | 5.0 | Seconds without trigger before STOP |
| `BAR_DIVISIONS` | [16, 32, 64, 128] | Beat counts for 4/8/16/32 bars |
| `VCR_FONT_SIZE` | 40 | Font size in pixels |
| `VCR_MARGIN` | 50 | Pixels from screen edges |
| `VCR_COLOR` | (255, 255, 255) | White text color |
| `SELF_TRIG_THRESHOLD` | 0.35 | Normalized audio peak to fire self-trigger |
| `SELF_TRIG_REARM` | 0.17 | Re-arm below this level (hysteresis) |
| `SELF_TRIG_COOLDOWN_FRAMES` | 4 | Min frames between self-triggers (~133ms) |
| `SELF_TRIG_ACTIVATE_TIME` | 3.0 | Seconds without engine trigger before fallback activates |

---

## Inherited from Randomizer O+-TR

- **KnobCountdown class** — random walk +-0.01/frame, direction flips every 9-13 frames
- **State backup/restore** — knob1-5, xres, yres, mode_root
- **sys.modules loading** — no setup() called on target modes
- **Resource path swap** — `etc.mode_root = etc.MODES_PATH + mode_name + "/"`
- **Safety guards** — min 3 modes, no self-selection, no consecutive repeats
- **Trigger injection** — writes to `etc.audio_trig` on K2 schedule

---

## Decisions Log

### 2025-02 — Initial Development
- Built on Randomizer O+-TR base (Critter & Guitari, BSD 3-Clause)
- Replaced frame-counter mode switching with beat-counted bar divisions
- Added play/stop inference from trigger timing
- Added VCR OSD overlay (PLAY/STOP, set timer, blinking clock, SLP)
- VCR text renders after veil to stay above trails
- Wrapped target mode draw() in try/except for crash resilience

### 2025-02 — Self-Trigger Fallback
- Added audio onset detection from `etc.audio_in` as fallback when `etc.audio_trig` isn't firing
- Hysteresis trigger: fire at 0.35, re-arm at 0.17 (normalized peak from int16 audio)
- Cooldown: 4 frames (~133ms) between self-triggers
- Activates after 3 seconds without engine trigger (before PLAY_TIMEOUT of 5s)
- Deactivates instantly when first engine trigger arrives
- Self-trigger reads `etc.audio_trig` BEFORE K2 trigger injection to avoid false positives
- AT indicator appears bottom-left (next to SLP) when fallback is active
- Zero behavioral change when engine triggers are working (`self_trig_active` stays False)

### 2025-02 — VCR Overlay Refinements
- Switched to SRCALPHA overlay surface (cleared each frame) to prevent text from persisting in target mode trails
- Added semi-transparent black bg patches (0,0,0,90) behind each text element to prevent digit ghosting/buildup
- Added drop shadows (+2,+2 black offset) on all text for legibility
- Switched blink from `time.time()` to frame counter (every 30 frames) — immune to target modes corrupting time state
- Timer accumulates across PLAY/STOP cycles, never resets unless mode reloaded
- PLAY_TIMEOUT increased from 2.0 to 5.0 seconds
- Replaced font-rendered `--:--` with manual `pygame.draw.rect()` shapes — font character positioning didn't match VCR aesthetic, manual placement gives pixel-perfect control

---

## Constraints for AI Sessions

When working on this project:

1. **Target OS v2 only** — Uses `etc.mode_names`, `etc.MODES_PATH`, Ableton Link triggers
2. **Preserve Randomizer architecture** — KnobCountdown, state backup/restore, sys.modules pattern
3. **BSD 3-Clause compliance** — Retain Critter & Guitari copyright and no-endorsement clause
4. **No disk I/O in draw()** — Font loaded in setup()
5. **VCR overlay last** — Must render to SRCALPHA surface after veil, blit on top
6. **Python 2.7 syntax** — No f-strings, no walrus operator, no type hints
7. **Clock is manual shapes** — Do NOT use font rendering for `--:--`. Use `pygame.draw.rect()` for dashes and colon dots.
8. **Frame-counted blink** — Do NOT use `time.time()` for blink. Target modes can corrupt time state.
9. **Timer never resets** — `accumulated_time` banks across PLAY/STOP. Only resets on mode reload.
10. **Bg boxes always visible** — Semi-transparent black patches stay even when dashes blink off.
11. **Self-trigger reads before K2 injection** — `etc.audio_trig` is read for play/stop detection BEFORE K2 trigger injection modifies it. Do not reorder these blocks.
