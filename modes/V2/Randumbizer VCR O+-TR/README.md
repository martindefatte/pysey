# Randumbizer VCR O+-TR

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v2.3
**License:** BSD 2-Clause (new code) / BSD 3-Clause (Randomizer base by Critter & Guitari)

## Concept

A Randomizer variant with a retro VCR on-screen display overlay. Cycles through installed EYESY modes on musically-synced bar divisions, with a VCR HUD that shows PLAY/STOP state, a running set timer, blinking unset clock, and tape speed indicator. The VCR text always sits above trails and target mode visuals.

Based on the [Randomizer O+-TR](https://patchstorage.com/randomizer-o-tr/) by Critter & Guitari.

## Requirements

- At least 3 modes installed in the Pysey/EYESY Python modes folder
- Trigger source set to Ableton Link Quarter Note (recommended), MIDI Clock, or Audio
- **No trigger source?** The mode automatically falls back to audio onset detection after 3 seconds of no triggers. An "AT" indicator appears on the VCR overlay when this fallback is active.

## Controls

| Knob | Parameter | Description |
|------|-----------|-------------|
| 1 | Knob Drift Speed | How fast randomized knob values evolve. Low = slow, meditative. High = rapid changes. |
| 2 | Trigger Injection | How often audio_trig is toggled for target modes. Drives trigger-responsive behaviors in loaded modes. |
| 3 | Mode Switch Interval | Bar division for mode changes: 4 / 8 / 16 / 32 bars. Only switches during PLAY. |
| 4 | Trail Opacity | Veil alpha for persistence. Low = long trails across mode switches. High = short trails. |

## Mode Switch Timing

| K3 Position | Bars | At 90 BPM | At 170 BPM |
|-------------|------|-----------|------------|
| 0% - 25% | 4 bars | ~10.7s | ~5.6s |
| 25% - 50% | 8 bars | ~21.3s | ~11.3s |
| 50% - 75% | 16 bars | ~42.7s | ~22.6s |
| 75% - 100% | 32 bars | ~85.3s | ~45.2s |

Mode switching counts quarter-note triggers (4 per bar in 4/4 time). Set your EYESY trigger source to Ableton Link Quarter Note for accurate bar-synced switching.

## VCR Overlay

| Position | Element | Description |
|----------|---------|-------------|
| Top-left | PLAY / STOP | Inferred from trigger activity. Triggers arriving = PLAY. No triggers for ~5 seconds = STOP. |
| Top-right | --:-- | Blinking dashes (~1 second on/off). Colon always visible. Classic "clock never set" VCR aesthetic. |
| Bottom-left | SLP | Static tape speed indicator (Super Long Play). Decorative. |
| Bottom-left | AT | Audio Trigger fallback indicator. Appears right of SLP when no engine triggers are arriving and the mode is using audio onset detection instead. Disappears when engine triggers resume. |
| Bottom-right | HH:MM:SS | Set timer. Starts at 00:00:00 on first PLAY. Counts up in real time. Freezes on STOP. Accumulates across PLAY/STOP cycles — never resets unless the mode is reloaded. |

All text has a drop shadow for legibility and sits on semi-transparent black backgrounds.

## How It Works

The mode loads other installed EYESY modes via `sys.modules` and calls their `draw()` function with randomized knob values (smooth random walk via KnobCountdown interpolator). Mode switches happen on musical bar boundaries, counted from trigger pulses.

Play/Stop state is inferred from trigger activity — when triggers are arriving (from Ableton Link, MIDI, or audio), the VCR shows PLAY and the set timer counts up. After ~5 seconds without a trigger, it switches to STOP and the timer freezes. The timer accumulates across multiple PLAY/STOP cycles, so it tracks total performance time.

The rendering order ensures VCR text is always crisp:
1. Target mode draws to screen
2. Veil overlay (trails/persistence) is applied
3. VCR text is drawn to a separate transparent surface and blitted on top

## Trigger Source Priority

Engine triggers (Ableton Link, MIDI, or audio threshold set in the EYESY/Pysey trigger source setting) always take precedence. If no engine triggers arrive for 3 seconds, the mode activates its own audio onset detection as a fallback — you'll see "AT" appear next to "SLP" on the VCR overlay. The moment engine triggers resume, the fallback deactivates instantly and AT disappears.

## Tips

- Set trigger source to **Ableton Link Quarter Note** for bar-synced mode switching
- K3 at 50-75% (16-32 bars) gives each mode time to develop before switching
- K4 low (long trails) creates visual continuity across mode switches
- K1 low (slow drift) lets each mode's parameters evolve gradually
- The set timer accumulates across the entire performance — useful for tracking set length
