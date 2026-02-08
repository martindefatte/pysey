# Branded Backdrop — EYESY Mode

## Resume Context

This is an **EYESY OS v2** mode for live visual performance. It displays cycling text phrases over tinted background images, with an intermittent logo overlay. Designed as a customizable template — replace the assets with your own branding and it works out of the box.

**Status:** Functional, ready for live use.

---

## Project Intent

A branded visual instrument that:
- Displays phrases from `words.txt` on audio/MIDI triggers
- Shows background images selectable via knob
- Periodically fades in a logo, timed to track energy
- Provides subtle text trails for visual continuity
- Runs stable over long performance sessions

---

## Architecture

### File Structure
```
T - Branded Backdrop/
├── main.py          # Mode script (do not rename)
├── words.txt        # Phrases, one per line
├── Font/            # Drop ONE .ttf or .otf here
├── Backgrounds/     # Background images (960x540 JPEG)
├── Logo/            # Single transparent PNG (960x540)
├── claude.md        # This file
└── README.md        # User-facing documentation
```

### Asset Requirements

| Folder | Format | Resolution | Notes |
|--------|--------|------------|-------|
| `Backgrounds/` | JPEG | 960x540 | Any number of files. Sorted alphabetically for knob selection order. |
| `Logo/` | PNG | 960x540 | Transparent background. Only the first file (alphabetically) is used. |
| `Font/` | TTF or OTF | — | Only the first file (alphabetically) is used. |

**Image optimization:** Compress all images with a tool like [ImageOptim](https://imageoptim.com) before deploying. The EYESY pre-loads all backgrounds into memory at startup — large files consume RAM and slow mode loading.

### Mode Lifecycle
- `setup(screen, etc)` — Called once at mode load. Pre-loads all assets (font, backgrounds, logo, words).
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

---

## Customization Guide

1. **Replace `words.txt`** — One phrase per line. These cycle on each audio trigger or MIDI note.
2. **Replace backgrounds** — Drop 960x540 JPEGs into `Backgrounds/`. Compress with ImageOptim. Knob 5 selects between them.
3. **Replace logo** — Drop a single 960x540 transparent PNG into `Logo/`. Compress with ImageOptim.
4. **Replace font** — Drop a single .ttf or .otf into `Font/`. Remove the old font file.
5. **Tune constants** — Edit lines 30-35 in `main.py` to adjust trail fade speed, logo trigger interval, and fade timing.

---

## Decisions Log

### 2024-11 — Initial Development
- Created mode with background selection, word cycling, logo overlay

### 2025-01 — Review and Optimization
- Pre-load backgrounds into memory (was loading from disk every frame)
- Trigger accumulation for logo timing (was random chance)
- Time-based logo fade state machine (was frame-count based)
- Isolated trail layer for text/logo ghosting without background smearing

### 2025-02 — Generalized as Template
- Renamed from brand-specific mode to "Branded Backdrop"
- Documented asset requirements and customization workflow
- Added README for end users

### 2026-02 — Logo Tint Fix
- Fixed Knob 3 logo tint having no visible effect
- Root cause: BLEND_RGBA_ADD on white pixels clamps to 255 (no change)
- Fix: switched to BLEND_RGBA_MULT with full alpha fill — white pixels become tint color, transparent pixels preserved

### 2026-02 — Trigger Sensitivity, Word Cooldown, Text Motion, Visual Overhaul
- **Word cooldown (2s):** Words were cycling too fast in Randumbizer (K2 trigger injection) and during energetic music. Added `WORD_COOLDOWN` — minimum 2 seconds between word changes. Triggers during cooldown still count for logo timing and fire position bumps.
- **Mode-level audio onset detection:** Engine `etc.audio_trig` too insensitive — barely fires even at 200% input gain. Added peak-based onset detection with hysteresis (`ONSET_THRESHOLD=0.15`, `ONSET_REARM=0.08`), always active alongside engine trigger. Gives direct sensitivity control via constants.
- **Text position drift:** Mode was visually static as standalone. Added slow sine-wave drift + spring-damped trigger impulse bumps. Combined with existing trail fade, creates organic streaky motion trails. Considered zoom feedback on trail_layer but rejected — no v2 mode uses it, expensive on full-screen SRCALPHA, drift achieves the goal.
- **Trigger-driven text scale:** On each trigger, text snaps to base size then gradually scales up (to 1.5x). Resets on next trigger for rhythmic pulse. Originally included per-character letter tracking (spacing), but removed — per-character rendering caused punctuation baseline issues (apostrophes at baseline, dashes invisible). Whole-string rendering handles glyph positioning correctly.
- **Beat-synced background cycling:** Removed Knob 5 background selection — was causing frantic flipping in Randumbizer. Background now advances every 8 triggers (`BG_TRIGGER_COUNT`). Knob 5 only controls tint color.
- **Background Ken Burns zoom:** Background slowly zooms from 1.0x to 1.15x (`BG_ZOOM_AMOUNT`) over ~8 seconds, anchored at screen center. Resets when background advances. Replaced initial position-drift approach (looked like sliding, not zooming).
- **Logo Ken Burns zoom:** Logo grows by 2x (`LOGO_ZOOM_AMOUNT=1.0`) over its visible cycle (fade_in + hold + fade_out), anchored at screen center. Elapsed time tracked across all three logo states.

---

## Constraints for AI Sessions

When working on this project:

1. **Target OS v2** — Do not assume v3 features
2. **No disk I/O in draw()** — Pre-load everything in setup()
3. **Preserve .txt format** — Simple plain-text for end-user customization
4. **Minimal changes** — This is production code; surgical edits only
5. **Test assumptions** — Reference official EYESY modes if unsure about API
