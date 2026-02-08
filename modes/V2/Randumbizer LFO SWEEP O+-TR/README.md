# Randumbizer LFO SWEEP O+-TR

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v2.3
**License:** BSD 2-Clause (new code) / BSD 3-Clause (Randomizer base by Critter & Guitari)

## Concept

A Randomizer variant with tempo-synced sine LFO knob sweeps. Cycles through installed EYESY modes on musical bar divisions while 5 independent sine oscillators sweep the target mode's knob values at different musical rates. Clean output — no HUD or text on screen.

Replaces external CC LFO control (workaround for Ableton Push 3 Standalone crashing from constant CC output on Linux).

Based on the [Randomizer O+-TR](https://patchstorage.com/randomizer-o-tr/) by Critter & Guitari.

## Requirements

- At least 3 modes installed in the Pysey/EYESY Python modes folder
- Trigger source set to Ableton Link Quarter Note (recommended), MIDI Clock, or Audio
- **No trigger source?** The mode automatically falls back to audio onset detection after 3 seconds of no triggers.

## Controls

| Knob | Parameter | Description |
|------|-----------|-------------|
| 1 | LFO Speed | Global speed multiplier for all LFO sweeps. Low = glacial evolution (0.1x). High = double-time sweeps (2.0x). |
| 2 | Trigger Injection | How often audio_trig is toggled for target modes. Drives trigger-responsive behaviors in loaded modes. |
| 3 | Mode Switch Interval | Bar division for mode changes: 4 / 8 / 16 / 32 bars. Only switches during PLAY. |
| 4 | Trail Opacity | Veil alpha for persistence. Low = long trails across mode switches. High = short trails. |

## LFO Sweep Design

Five independent sine oscillators sweep the target mode's knob values. Each oscillator runs at a different musical rate with phase offsets so no two knobs peak at the same time:

| Target Knob | Rate (beats) | Bars (4/4) | Phase Offset |
|-------------|-------------|------------|--------------|
| Knob 1 | 32 | 8 bars | 0.00 rad |
| Knob 2 | 48 | 12 bars | 1.05 rad (~60 deg) |
| Knob 3 | 20 | 5 bars | 2.09 rad (~120 deg) |
| Knob 4 | 64 | 16 bars | 3.14 rad (~180 deg) |
| Knob 5 | 96 | 24 bars | 4.19 rad (~240 deg) |

The non-power-of-2 rate relationships create polyrhythmic parameter sweeps. LCM(32,48,20,64,96) = 960 beats = 240 bars before the full pattern repeats. At 150 BPM, that's over 6 minutes of non-repeating knob evolution.

Each sine LFO outputs 0.0 to 1.0 (full knob range), creating smooth sweeps across the entire parameter space of loaded modes.

## Tempo Sync

BPM is estimated from trigger timing using an exponential moving average (70/30 blend). The LFO rates are expressed in beats, so they automatically track tempo changes. Sanity bounds of 30-400 BPM prevent erratic behavior from trigger jitter. Default tempo is 120 BPM until triggers establish the actual tempo.

## Mode Switch Timing

| K3 Position | Bars | At 140 BPM | At 170 BPM |
|-------------|------|-----------|------------|
| 0% - 25% | 4 bars | ~6.9s | ~5.6s |
| 25% - 50% | 8 bars | ~13.7s | ~11.3s |
| 50% - 75% | 16 bars | ~27.4s | ~22.6s |
| 75% - 100% | 32 bars | ~54.9s | ~45.2s |

Mode switching counts quarter-note triggers (4 per bar in 4/4 time). Set your EYESY trigger source to Ableton Link Quarter Note for accurate bar-synced switching.

## How It Works

The mode loads other installed EYESY modes via `sys.modules` and calls their `draw()` function with sine LFO-swept knob values. Mode switches happen on musical bar boundaries, counted from trigger pulses. The Randumbizer's own knob values are backed up before each frame, LFO values are injected into `etc.knob1`-`etc.knob5`, the target mode draws, then real knob values are restored.

Play/Stop state is inferred from trigger activity — when triggers are arriving (from Ableton Link, MIDI, or audio), mode switching and LFO sweeps are active. After ~5 seconds without a trigger, switching pauses.

## Trigger Source Priority

Engine triggers (Ableton Link, MIDI, or audio threshold set in the EYESY/Pysey trigger source setting) always take precedence. If no engine triggers arrive for 3 seconds, the mode activates its own audio onset detection as a fallback. The moment engine triggers resume, the fallback deactivates instantly.

## Tips

- Set trigger source to **Ableton Link Quarter Note** for tempo-synced LFO sweeps and bar-synced mode switching
- K1 around 40-50% gives natural-feeling LFO rates at 140-170 BPM
- K1 near 0 gives very slow, meditative parameter evolution
- K3 at 50-75% (16-32 bars) gives each mode time to develop before switching
- K4 low (long trails) creates visual continuity across mode switches — LFO sweeps create evolving textures over time
- Works best with **persist mode enabled** — trails from previous modes blend with new ones as parameters sweep
