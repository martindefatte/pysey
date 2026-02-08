# Randumbizer LFO SWEEP O+-TR — EYESY Mode

## Resume Context

This is an **EYESY OS v2** meta-mode that cycles through installed modes on musical bar divisions, with tempo-synced sine LFO sweeps on all 5 target mode knobs. Based on the Randomizer O+-TR by Critter & Guitari (BSD 3-Clause). No VCR overlay — clean visual output only.

**Status:** Functional, ready for live use.

---

## Project Intent

A musically-synced visual randomizer that:
- Loads and cycles through installed EYESY modes via `sys.modules`
- Switches modes on bar boundaries (4/8/16/32 bars, counted from triggers)
- Sweeps target mode knob values with 5 independent tempo-synced sine LFOs
- Infers PLAY/STOP state from trigger activity (Link, MIDI, or audio)
- Replaces external CC LFO control (Push 3 Standalone crash workaround)

---

## Architecture

### File Structure
```
Randumbizer LFO SWEEP O+-TR/
├── main.py          # Mode script (do not rename)
├── claude.md        # This file
└── README.md        # User-facing documentation
```

### Mode Lifecycle
- `setup(screen, etc)` — Creates veil surface, picks initial random mode.
- `draw(screen, etc)` — Backup state, detect play/stop, estimate BPM, count beats, switch modes, compute LFO phases, inject sine knob values, call target draw(), restore state, apply veil.

### Key Components
| Component | Purpose |
|-----------|---------|
| Sine LFO system | 5 independent oscillators at musical rates with phase offsets |
| BPM estimation | EMA-smoothed beat period from trigger timing |
| State backup/restore | Isolates target mode from corrupting Randumbizer state |
| `sys.modules` loading | Retrieves already-imported modes without setup() |
| Beat counter | Counts triggers for bar-synced mode switching |
| Play/Stop inference | Detects transport state from trigger timing (5s timeout) |
| Self-trigger fallback | Audio onset detection from `etc.audio_in` when engine triggers aren't firing |

### Rendering Order
```
1. Target mode draws to screen          (mode.draw(screen, etc))
2. Restore real knob values
3. Veil overlay (K4 controls trail opacity)
```

---

## LFO Design

### Rates and Offsets
```python
LFO_RATES   = [32, 48, 20, 64, 96]              # beats per full sine cycle
LFO_OFFSETS = [0.0, 1.05, 2.09, 3.14, 4.19]     # radians (~60 deg apart)
```

| Knob | Rate | Bars | Character |
|------|------|------|-----------|
| K1 | 32 beats | 8 bars | Primary parameter sweep |
| K2 | 48 beats | 12 bars | Drifts against K1 (not power of 2) |
| K3 | 20 beats | 5 bars | Fastest, odd relationship |
| K4 | 64 beats | 16 bars | Slow color sweep |
| K5 | 96 beats | 24 bars | Slowest, bg color evolution |

**Why these rates:** LCM(32,48,20,64,96) = 960 beats = 240 bars. At 150 BPM the full pattern takes ~6:24 before repeating — long enough that it never feels repetitive. Non-power-of-2 relationships create polyrhythmic sweeps.

**Phase offsets:** Spread at ~pi/3 (60 deg) intervals. No two knobs peak at the same time, creating constantly shifting parameter relationships.

### BPM Estimation
```python
beat_period = beat_period * 0.7 + new_period * 0.3  # EMA smooth
```
Exponential moving average (70/30 blend) smooths jitter from trigger timing while tracking tempo changes within a few beats. Sanity bounds: 0.15s-2.0s (30-400 BPM).

### Speed Multiplier (K1)
```python
speed_mult = 0.1 + knob1_backup * 1.9  # 0.1x to 2.0x
```
K1 at 0 = glacial evolution (0.1x rate). K1 at center = natural rate (~1.05x). K1 at max = double-time (2.0x).

---

## Controls

| Knob | Function | Range |
|------|----------|-------|
| Knob 1 | LFO speed multiplier | 0.1x (glacial) to 2.0x (double-time) |
| Knob 2 | Trigger injection | Slow to fast audio_trig toggling |
| Knob 3 | Mode switch interval | 4 / 8 / 16 / 32 bars |
| Knob 4 | Trail/veil opacity | 0 (long trails) to 200 alpha (short trails) |
| Knob 5 | Unused | — |

| State | Detection |
|-------|-----------|
| PLAY | Triggers arriving (gap < 5 seconds) |
| STOP | No trigger for 5+ seconds |

---

## Configuration Constants

| Constant | Value | Purpose |
|----------|-------|---------|
| `PLAY_TIMEOUT` | 5.0 | Seconds without trigger before STOP |
| `BAR_DIVISIONS` | [16, 32, 64, 128] | Beat counts for 4/8/16/32 bars |
| `LFO_RATES` | [32, 48, 20, 64, 96] | Beats per full sine cycle per knob |
| `LFO_OFFSETS` | [0.0, 1.05, 2.09, 3.14, 4.19] | Phase offsets in radians |
| `SELF_TRIG_THRESHOLD` | 0.35 | Normalized audio peak to fire self-trigger |
| `SELF_TRIG_REARM` | 0.17 | Re-arm below this level (hysteresis) |
| `SELF_TRIG_COOLDOWN_FRAMES` | 4 | Min frames between self-triggers (~133ms) |
| `SELF_TRIG_ACTIVATE_TIME` | 3.0 | Seconds without engine trigger before fallback activates |

---

## Inherited from Randomizer O+-TR

- **State backup/restore** — knob1-5, xres, yres, mode_root
- **sys.modules loading** — no setup() called on target modes
- **Resource path swap** — `etc.mode_root = etc.MODES_PATH + mode_name + "/"`
- **Safety guards** — min 3 modes, no self-selection, no consecutive repeats
- **Trigger injection** — writes to `etc.audio_trig` on K2 schedule

---

## Decisions Log

### 2026-02 — Created from VCR Randumbizer
- Copied from Randumbizer VCR O+-TR, stripped VCR overlay entirely
- Removed: font loading, SRCALPHA overlay surface, VCR rendering, blink state, accumulated_time, pygame.freetype/os/glob imports
- Kept: KnobCountdown, self-trigger fallback, play/stop detection, bar-synced mode switching, trigger injection, veil

### 2026-02 — Replaced KnobCountdown with Sine LFOs
- Removed KnobCountdown class (random walk interpolator) and all related globals
- Added 5 tempo-synced sine LFOs at musical rates (32, 48, 20, 64, 96 beats)
- BPM estimated from trigger timing via EMA smoothing
- K1 repurposed from "knob drift speed" to "LFO speed multiplier" (0.1x-2.0x)
- Phase offsets at ~pi/3 intervals prevent simultaneous knob peaks
- Initial rates were [16, 24, 10, 32, 48] — doubled to [32, 48, 20, 64, 96] after user feedback that sweeps felt too fast at K1=0
- Initial speed range was 0.25x-4.0x — narrowed to 0.1x-2.0x after iterative tuning with user at 140-170 BPM tempos

---

## Constraints for AI Sessions

When working on this project:

1. **Target OS v2 only** — Uses `etc.mode_names`, `etc.MODES_PATH`, Ableton Link triggers
2. **Preserve Randomizer architecture** — State backup/restore, sys.modules pattern
3. **BSD 3-Clause compliance** — Retain Critter & Guitari copyright and no-endorsement clause
4. **No disk I/O in draw()** — No font, no file loading
5. **Python 2.7 syntax** — No f-strings, no walrus operator, no type hints
6. **Self-trigger reads before K2 injection** — `etc.audio_trig` is read for play/stop detection BEFORE K2 trigger injection modifies it. Do not reorder these blocks.
7. **LFO rates are in beats** — Changing rates changes the musical feel. Non-power-of-2 relationships are intentional for polyrhythmic sweeps.
8. **Dual veil stacking** — This mode's veil (K4) stacks additively with target mode's own veil. This is by design — performer controls trail length.
