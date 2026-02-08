# Words — EYESY Mode

## Resume Context

This is an **EYESY OS v2** mode for live visual performance. It displays cycling text phrases on audio/MIDI triggers, with configurable text trails. Designed as a simple, customizable text display — replace the font and word list to suit any performance.

**Status:** Functional, ready for live use.

---

## Project Intent

A minimal text display instrument that:
- Displays phrases from `words.txt` on audio/MIDI triggers
- Provides adjustable text trails via veil fade pattern (persist-compatible)
- Drifts text on a Lissajous-like path to accentuate trails
- Runs stable over long performance sessions

---

## Architecture

### File Structure
```
T - Words/
├── main.py          # Mode script (do not rename)
├── words.txt        # Phrases, one per line
├── Font/            # Drop ONE .ttf or .otf here
├── claude.md        # This file
└── README.md        # User-facing documentation
```

### Asset Requirements

| Folder | Format | Notes |
|--------|--------|-------|
| `Font/` | TTF or OTF | Only the first file (alphabetically) is used. |
| `words.txt` | Plain text | One phrase per line. Blank lines are ignored. |

### Mode Lifecycle
- `setup(screen, etc)` — Called once at mode load. Loads font and word list.
- `draw(screen, etc)` — Called every frame. Must not block.

### Key Globals
| Variable | Purpose |
|----------|---------|
| `words` | List of phrases loaded from words.txt |
| `word_index` | Current position in the word list |
| `veil` | Regular Surface for background fade (persist-compatible) |
| `drift_phase` | Oscillator phase for text drift motion |

---

## Controls

| Knob | Function | Range |
|------|----------|-------|
| Knob 1 | Font size | 20–170 |
| Knob 2 | Trail length | 0 (fast fade) to full (long trails) |
| Knob 3 | Drift speed | 0 (static) to full (faster drift) |
| Knob 4 | Text color | Color picker |
| Knob 5 | Background color | Color picker |

| Trigger | Action |
|---------|--------|
| Audio trigger | Advance word |
| MIDI note | Advance word |

---

## Customization Guide

1. **Replace `words.txt`** — One phrase per line. These cycle on each audio trigger or MIDI note.
2. **Replace font** — Drop a single .ttf or .otf into `Font/`. Remove the old font file.

---

## Decisions Log

### 2024-11 — Initial Development
- Created mode with JSON word list, font loading, trigger-based word cycling

### 2025-02 — Simplification and Enhancement
- Converted from words.json to words.txt (plain text, easier for users)
- Added trail/fade system via SRCALPHA trail layer (Knob 2)
- Added Lissajous drift motion to accentuate trails (Knob 3)
- Added README and claude.md documentation

### 2026-02 — Persist Mode Compatibility
- Replaced `screen.fill(bg_color)` + SRCALPHA `trail_layer` with veil pattern for persist mode compatibility
- Previous approach wiped the screen each frame, destroying previous mode content when persist was enabled
- New approach: `veil.fill(bg); veil.set_alpha(N); screen.blit(veil, (0,0))` — fades gradually instead of hard wipe
- Text now renders directly to `screen` instead of to a separate trail layer
- Renamed `trail_layer` to `veil` (regular Surface, not SRCALPHA)
- Knob 2 still controls trail length via veil alpha (5-55 range)

---

## Constraints for AI Sessions

When working on this project:

1. **Target OS v2** — Do not assume v3 features
2. **No disk I/O in draw()** — Pre-load everything in setup()
3. **Preserve .txt format** — Simple plain-text for end-user customization
4. **Minimal changes** — This is production code; surgical edits only
5. **Test assumptions** — Reference official EYESY modes if unsure about API
