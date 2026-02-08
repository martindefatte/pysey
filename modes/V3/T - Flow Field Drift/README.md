# T - Flow Field Drift

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v3.1
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v2.3 original.

## Concept

Flow fields are invisible vector maps that guide particles along predetermined paths, creating emergent patterns from simple local rules. Inspired by wind maps, ocean currents, and the way smoke curls through air, this mode fills the screen with hundreds of particles drifting through a continuously evolving noise-based vector field. The result is flowing, river-like patterns that shift and swirl with audio input.

The visual effect is meditative and organic -- particles trace out the hidden structure of the field, revealing swirling eddies, parallel streams, and convergence zones. Because the field evolves with audio energy, the flow patterns are never static. Loud sounds warp the field dramatically while quiet passages let particles settle into orderly flows.

Designed as a trail mode (T prefix), particles leave fading traces using a very light veil overlay (alpha 5), creating long-lived trails that reveal the full topology of the field.

## How It Works

The flow field is computed on a 33x19 grid (one cell per ~40 pixels) using layered sine and cosine waves at multiple scales, producing smooth swirling angle patterns without requiring a full Perlin noise implementation. A time offset (modulated by audio and time) shifts wave phases continuously.

Each of 500-1000 particles looks up the flow angle at its grid cell and moves in that direction. Particles wrap at screen edges. A global rotation slowly turns the entire field. Pre-computed sine and cosine lookup tables (360 entries at 1-degree resolution) speed up angle-to-direction conversion. Particle rendering uses trail lines from previous to current position, plus circle at current position (2-5px based on audio).

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Particle Density | 500 - 1000 | Number of drifting particles. More = denser flow visualization. |
| 2 | Noise Scale | 0.5 - 3.0 | Scale of the flow field. Low = broad sweeping flows, high = tight swirls. |
| 3 | Base Speed | 1.0 - 5.0 | Drift speed multiplier. Audio energy adds additional speed. |
| 4 | Color | Rainbow via color_picker | Base hue. Flow angle adds color variation for directional coding. |
| 5 | Background | Background color | Sets the background and trail fade color via color_picker_bg. |

## Audio Reactivity

RMS energy continuously shifts the time offset, causing flow patterns to morph faster with louder sound. Energy also acts as a speed multiplier (0.7x-1.9x). The overall field rotation accumulates faster with audio. Trigger events set a 15-frame shockwave that amplifies flow field noise amplitude, creating dramatic field restructuring.

## Persistence

Veil overlay with alpha 5 (very long-lived trails). Particles also store their previous position and draw a trail line each frame for additional visual density.

## Performance Notes

Flow field recompute: 627 cells with layered trig. Particle updates: 500-1000 iterations with trig table lookups (no live sin/cos). Particle count adjusts incrementally (20 per frame) when knob changes to avoid frame spikes. Pre-computed trig tables (360 entries) eliminate per-particle trig calls.

## Tips

- Low Knob 2 (noise scale ~0.5) creates broad, sweeping river-like flows. High values (~3.0) create tight vortices.
- Rhythmic music creates a beautiful scatter-reform cycle as triggers redistribute particles.
- Try Knob 3 very low with high particle count for a dense, slow-moving texture.
- Ambient and drone music works beautifully -- the flow field morphs smoothly with evolving audio energy.
