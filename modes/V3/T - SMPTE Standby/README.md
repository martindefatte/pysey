# T - SMPTE Standby

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v3.1
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v2.3 original.

## Concept

A retro "off the air" SMPTE color bars test pattern designed to load before a live performance. The vertically scrolling bars recreate the look of an out-of-tune 80s television, with an optional colorizable logo overlay that reacts to audio triggers.

Load this mode while you're setting up your gear — it gives the audience something visually interesting to look at while communicating "the show hasn't started yet."

## Setup

### Logo Mode (Recommended)
Drop a single white-on-transparent PNG into the `Logo/` folder. The logo will be colorizable via Knob 3.

### Text Mode (Fallback)
If no logo PNG is present, the mode reads `words.txt` (one line per entry). Text is rendered in VCR OSD Mono font and cycles on each trigger. Ships with "YOUR LOGO HERE" as default.

### Bars Only
If no logo PNG exists and `words.txt` is empty or missing, the mode shows SMPTE bars with scanlines only — no overlay.

## Controls

| Knob | Parameter | Description |
|------|-----------|-------------|
| 1 | Scroll Speed | Vertical SMPTE scroll (upward). 0 = static full-frame view (no jitter). Full = fast drift (~5 px/frame). |
| 2 | Logo/Text Size | Base scale: 0.3x (small) to 1.5x (large). |
| 3 | Logo/Text Color | Colorize via `color_picker()`. White logo becomes selected color. |
| 4 | Trail Amount | Logo/text trail persistence. 0 = no trails. Full = heavy ghost trails from trigger pops. |
| 5 | Scanline Intensity | CRT scanline overlay with slow downward drift. 0 = clean image. Full = heavy visible scanlines. |

| Trigger | Action |
|---------|--------|
| Audio / MIDI / Link | Logo/text pops to ~1.5x size, decays back over ~1 second. Each growth frame leaves a ghost trail. In text mode, also cycles to the next line. Only reacts when audio signal is present. |
| — | ~25% chance per trigger: SMPTE bars wobble horizontally (~1-3px spring-damped oscillation). Disabled when K1 = 0. |
| — | Every 32 triggers: ghost transmission effect — a faint SMPTE duplicate drifts diagonally (left + down) with eased opacity fade, then snaps back and dissolves. |

## SMPTE Bars

The test pattern reproduces the standard SMPTE color bars:

- **Top 67%:** Gray, Yellow, Cyan, Green, Magenta, Red, Blue (all at 75% intensity)
- **Middle 8%:** Reverse bars — Blue, Black, Magenta, Black, Cyan, Black, Gray
- **Bottom 25%:** PLUGE reference — -I (dark blue), White (100%), +Q (dark purple), black level steps

## Vertical Scroll

K1 controls scroll speed (upward direction). The SMPTE surface is blitted twice (at offset and offset - height) for seamless vertical wrapping. At K1 = 0, scroll eases smoothly to rest for a clean, static full-frame SMPTE view. Jitter is also disabled at K1 = 0 for a perfectly stable image.

## Trigger Effects

Triggers only fire when audio signal is present (`audio_peak > 0.05`). When no audio is playing, the logo/text stays completely at rest.

On each trigger:
1. Logo/text snaps to 1.5x scale (base size x 1.5)
2. Scale decays at 0.92x per frame back toward base size (~28 frames)
3. Each intermediate frame blits the logo at its current size onto the trail layer
4. Previous frames fade based on K4 setting, creating size-ghosting trails
5. ~25% chance: SMPTE bars wobble horizontally (~1-3px) via spring-damped oscillation that settles naturally

## Ghost Transmission

Every 32 triggers, a faint duplicate of the SMPTE bars appears and drifts diagonally down-left (~60px horizontal, ~15px vertical). The ghost starts at ~15% opacity with a quadratic ease-in fade to ~7% at peak drift, then snaps back quickly while fading to 0% opacity. Rendered under the scanlines for an authentic analog broadcast ghost effect.

## Scanlines

CRT scanline overlay with K5-controlled intensity. Scanlines drift slowly downward (0.3 px/frame) for subtle movement even on a static image.

## Persistence

This mode renders SMPTE bars directly to the screen each frame (full coverage), then composites the trail layer on top. The trail layer uses SRCALPHA for per-pixel transparency. K4 at 0 clears the trail layer each frame. K4 > 0 fades trails via BLEND_RGBA_SUB.

## Tips

- **Pre-show holding pattern:** K1 at ~30%, K5 at ~40% for gentle scroll with visible scanlines
- **Static test card:** K1 = 0, K5 = 0 for clean, motionless SMPTE bars with no jitter
- **Dramatic logo pop:** K4 at 60-80% for heavy ghost trails on each trigger hit
- **VHS aesthetic:** K1 at ~15%, K5 at ~60%, K4 at ~40% — scrolling bars with scanlines and logo trails
- **Text countdown:** Put countdown lines in words.txt ("5", "4", "3", "2", "1", "GO") and trigger manually
