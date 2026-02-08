# T - SMPTE Standby — EYESY Mode

## Resume Context

This is an **EYESY OS v2** mode displaying SMPTE color bars test pattern with optional colorizable logo/text overlay, designed for pre-show visual holding. Features upward vertical scroll and trigger-reactive logo growth.

**Status:** Complete, hardware-optimized, ready for live use.

---

## Project Intent

A pre-show test pattern mode that:
- Displays accurate SMPTE color bars (matching emulator's empty state display)
- Vertically scrolls bars upward like an out-of-tune TV (K1 speed control)
- Overlays a colorizable logo (from Logo/ folder) or text (from words.txt)
- Logo/text pops on trigger, decays back smoothly
- CRT scanlines overlay (K5 intensity control)

---

## Architecture

### File Structure
```
T - SMPTE Standby/
├── main.py          # Mode script (do not rename)
├── Logo/            # Drop a single .png here (white-on-transparent recommended)
├── font/            # VCR OSD Mono font (for text fallback)
│   └── VCR_OSD_MONO_1.001.ttf
├── words.txt        # Text lines (used when no logo PNG)
├── claude.md        # This file
└── README.md        # User-facing documentation
```

### Asset Loading Priority
1. Logo PNG in `Logo/` folder → logo mode (colorizable, trigger-reactive)
2. Non-empty `words.txt` → text mode (VCR font, cycles on trigger)
3. Neither → bars-only mode (just SMPTE + scanlines)

### Mode Lifecycle
- `setup(screen, etc)` — Pre-renders SMPTE bars and scanlines. Loads logo or text assets.
- `draw(screen, etc)` — Handle trigger, decay scale, scroll bars, render logo/text directly to screen, apply scanlines.

### Key Components
| Component | Purpose |
|-----------|---------|
| `_build_smpte()` | Pre-renders 1280x720 SMPTE bars surface in setup |
| `_build_scanlines()` | Pre-renders CRT scanline overlay in setup |
| Trigger growth | Scale pop (1.5x) with 0.92 per-frame decay |

---

## Controls

| Knob | Function | Range |
|------|----------|-------|
| Knob 1 | Scroll speed | 0 (static) to 5 px/frame (upward drift) |
| Knob 2 | Logo/text base size | 0.3x to 1.5x |
| Knob 3 | Logo/text color tint | color_picker() |
| Knob 4 | (unused) | Reserved for future use |
| Knob 5 | Scanline intensity | 0 (clean) to max (heavy CRT lines) |

| Trigger | Action |
|---------|--------|
| Audio/MIDI | Logo pops 1.5x, decays back. Text also cycles word. |

---

## Key Globals

| Variable | Purpose |
|----------|---------|
| `smpte_surface` | Pre-rendered SMPTE bars (1280x720) |
| `scanline_surface` | Pre-rendered scanlines (1280x720, SRCALPHA) |
| `logo` | Logo PNG surface (or None) |
| `words` | List of text lines from words.txt |
| `word_index` | Current position in words list |
| `use_text` | Boolean: True = text mode, False = logo mode |
| `font` | VCR OSD Mono font (loaded in setup, text mode only) |
| `scroll_y` | Vertical scroll offset (wraps at screen height) |
| `trigger_scale` | Trigger growth factor (1.0 → decays to 0.0) |

---

## Configuration Constants

| Constant | Value | Purpose |
|----------|-------|---------|
| `TRIGGER_DECAY` | 0.92 | Per-frame scale decay (~28 frames to 10%) |
| `TRIGGER_SCALE_AMOUNT` | 0.5 | Max scale increase (1.0x → 1.5x) |
| `SCROLL_MAX_SPEED` | 5.0 | Max scroll at K1=1 (px/frame) |
| `SCANLINE_SPACING` | 3 | Pixels between scanlines |
| `SCANLINE_BASE_ALPHA` | 80 | Scanline darkness (0-255) |
| `FONT_SIZE` | 48 | Text mode font size (px) |

---

## SMPTE Bar Colors (Reference)

### Top Section (67% height)
| Bar | Color | RGB |
|-----|-------|-----|
| 1 | Gray (75%) | (192, 192, 192) |
| 2 | Yellow | (192, 192, 0) |
| 3 | Cyan | (0, 192, 192) |
| 4 | Green | (0, 192, 0) |
| 5 | Magenta | (192, 0, 192) |
| 6 | Red | (192, 0, 0) |
| 7 | Blue | (0, 0, 192) |

### Middle Section (8% height) — Reverse bars
Blue, Black(19), Magenta, Black(19), Cyan, Black(19), Gray

### Bottom Section (25% height) — PLUGE
-I(0,33,76), White(255), +Q(50,0,106), Black(19), Sub-black(9), Ref-black(19), Super-black(29)

---

## Decisions Log

### 2026-02 — Initial Creation
- SMPTE bars reproduced from emulator's `_draw_smpte_bars()` in `ui/qt_window.py:5334-5408`
- Pre-rendered in setup() for performance (no per-frame bar drawing)
- Scanlines also pre-rendered (every 3px, alpha 80)
- Logo colorization pattern from T - Branded Backdrop (BLEND_RGBA_MULT)
- Text fallback uses words.txt + VCR OSD Mono font (same font as Randumbizer VCR)
- Priority: Logo PNG > words.txt text > bars only

### 2026-02 — Hardware Performance Optimization
- **Removed trail_layer** — Full-screen SRCALPHA surface every frame was killing performance on Pi
- **Removed smoothscale** — Uses fast `pygame.transform.scale` instead
- **Removed ghost transmission effect** — Complex animation was too expensive and looped too frequently
- **Removed jitter effect** — Spring-damped animation removed for simplicity
- **Removed ease-to-rest scroll** — K1=0 now snaps to static instead of easing
- Logo/text now renders directly to screen (no intermediate SRCALPHA layer)
- BLEND_RGBA_MULT applied to intermediate surface sized to logo (not full screen)
- Result: Runs at full 30 FPS on EYESY hardware

---

## Constraints for AI Sessions

When working on this project:

1. **Python 2.7 syntax** — No f-strings, walrus operator, type hints
2. **No pixel-level ops** — pygame.draw.* and blits only
3. **No auto_clear override** — Persist toggle belongs to performer
4. **Pre-render in setup()** — SMPTE bars and scanlines are static, built once
5. **No time.time() in draw()** — Frame counter for any timing needs
6. **No screen.fill() in draw()** — SMPTE bars provide full screen coverage
7. **No full-screen SRCALPHA surfaces** — Performance killer on Pi
8. **No smoothscale** — Use scale instead
9. **BSD 2-Clause license** — Martin Defatte copyright header
