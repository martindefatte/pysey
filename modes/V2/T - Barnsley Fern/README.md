# T - Barnsley Fern

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v2.3
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v3.1 original.

## Concept

Barnsley Fern brings the classic IFS (Iterated Function System) fractal to life as a growing, audio-reactive organism. Up to 3 ferns accumulate on screen point by point, growing from the bottom upward like real plants. Audio energy controls the density and direction of growth, while stereo balance tilts the ferns as if blown by wind.

A zoom feedback system provides always-on persistence, with older points slowly expanding outward. Combined with a knob-controlled fade overlay, this creates a sense of organic growth and decay as new fronds emerge while old ones dissolve and spread.

## How It Works

The Barnsley fern is generated using an Iterated Function System with four affine transforms, each selected probabilistically:

1. **Stem** (1%): Maps to the base, creating the central stem
2. **Main body** (85% - env*12%): Produces the overall fern shape with self-similar branching
3. **Left leaflet** (~7%): Creates the left-side fronds
4. **Right leaflet** (~7%): Creates the right-side fronds

Each frame, 500-3000 points (Knob 1, smoothly interpolated) are computed by iterating the IFS. Points are mapped from IFS coordinate space (x: -3.2 to 3.2, y: -0.5 to 11.0) to screen coordinates, then rotated around the screen center. Up to 3 ferns are rendered at different origins (640, 400, 880 horizontal), controlled by Knob 2 (1-3 ferns).

The curl factor (audio + time driven: `0.6 + sin(t*0.15)*0.4 + env*0.35`) modulates off-diagonal IFS rotation coefficients. Stereo tilt (`sin(t*0.5)*0.1 + (env_r - env_l)*0.4`) shifts the x-translation in the transforms, causing the fern structure to lean toward the louder channel.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Growth Density | 500-3000 points/frame | Points computed per frame (smoothly interpolated) |
| 2 | Fern Count | 1-3 | Number of simultaneous ferns at different positions |
| 3 | Fade Alpha | 3-27 | Fade overlay speed. Low = long persistence, high = fast decay. |
| 4 | Color | Palette sweep | Base color; height adds gradient offset for natural tip coloring |
| 5 | Background | Palette sweep | Background and fade overlay color |

## Audio Reactivity

Audio drives the fern's growth dynamics. On v2 (mono audio), both left and right envelopes receive the same input, so the stereo tilt component `(env_r - env_l) * 0.4` will always be zero. The time-based tilt oscillation `sin(t*0.5)*0.1` still provides gentle swaying motion.

- **Audio RMS** drives global rotation speed, scale breathing, curl intensity, point size (2-4px), and probability shifts (loud audio reduces main body %, increasing leaflet prominence)
- **Trigger** resets all fern IFS states to origin (no screen clear -- feedback naturally fades old patterns)

## Persistence

Zoom feedback: previous frame captured, scaled to 1306x735 (~2% zoom), alpha 225. Combined with a knob3-controlled fade overlay (alpha 3-27). Density changes are smoothly interpolated (0.1 lerp) to prevent brightness fluctuation. Colors are brightened 1.4x for visual punch.

## Performance Notes

IFS computation is lightweight: one random number, probability check, and matrix multiply per point. At 3000 points x 3 ferns = 9000 points max, drawing is the main cost. Pre-cached values (sin_t_color, env_color, inv_fern_y, f_color_off) outside inner loops eliminate redundant per-point calculations.

> **Hardware Performance:** This mode uses feedback zoom (pygame.transform.scale on a large surface every frame), which may exceed the 33ms frame budget on Pi CM3+ hardware. If performance is poor, potential optimizations: (1) replace feedback zoom with veil pattern, (2) reduce feedback surface size, (3) reduce point counts/iterations. See CLAUDE.md performance optimization patterns.

## Tips

- Start with K1 low (~0.2) to watch the fern slowly grow
- K2 at 1 gives one centered fern; K2 at 3 gives a garden of three
- Green-toned palettes with dark backgrounds give a classic botanical look
- The trigger resets growth without clearing -- old ferns fade naturally through the feedback
- Feed a bass-heavy mono mix for dynamic growth response
