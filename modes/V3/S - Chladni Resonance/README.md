# S - Chladni Resonance

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v3.1
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v2.3 original.

## Concept

Chladni figures are the geometric patterns that form when sand is sprinkled on a vibrating plate -- the sand collects along the nodal lines where the plate is still. First demonstrated by Ernst Chladni in the 18th century, these patterns reveal the vibrational modes of physical surfaces and have fascinated physicists and artists ever since. Each combination of mode numbers (n, m) produces a unique geometric design, from simple crosses to intricate lattices.

This mode computes Chladni patterns mathematically and renders them in real-time using zero-crossing contour detection, with mode numbers drifting slowly and responding to audio. The connection to sound is natural -- Chladni patterns are inherently acoustic phenomena. Audio energy literally changes the vibrational complexity of the pattern.

## How It Works

The Chladni equation for a square plate is: `f(x,y) = cos(n*pi*x/L)*cos(m*pi*y/L) - cos(m*pi*x/L)*cos(n*pi*y/L)`. The nodal lines occur where f(x,y) crosses zero. The pattern is evaluated on a 1100x1100 virtual plate sampled at every 6th pixel (~184x184 sample points).

The critical optimization is pre-computing cosine arrays: `cos_xn`, `cos_xm`, `cos_yn`, `cos_ym` are computed once per frame, eliminating ~400K `math.cos()` calls from the inner loops. Zero crossings are detected by scanning horizontally and vertically, checking for sign changes between adjacent samples.

Rendering uses a dual-pass glow technique: a dim, larger-radius pass (5px) for soft glow, then a bright, sharp pass (1-2px + env) on top. Points are rotated around the screen center. Mode numbers drift continuously with slow sinusoidal oscillation plus audio-driven acceleration, and spring-damped smooth interpolation prevents jarring transitions.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Mode N | 1.0 - 11.0 | Base horizontal mode number. Higher = more divisions. |
| 2 | Mode M | 1.0 - 11.0 | Base vertical mode number. Higher = more divisions. |
| 3 | Drift Multiplier | 0.2x - 2.0x | Speed of autonomous mode drift. Low = near-static, high = rapid evolution. |
| 4 | Color | Rainbow via color_picker | Color of the nodal line pattern. |
| 5 | Background | Background color | Sets the background color via color_picker_bg. |

## Audio Reactivity

RMS energy accelerates the autonomous drift of mode numbers n and m, causing the pattern to evolve faster with louder sound. Energy also modulates the global rotation speed and the glow radius of contour points. Trigger events cycle through 14 curated mode pairs (dramatic patterns like (3,7), (5,11), etc.), temporarily blending toward the snap target over 120 frames with max 60% override, then smoothly returning to the knob-controlled drift.

## Persistence

Veil overlay with alpha 15. Creates long, smooth persistence trails when persist is enabled. The low alpha ensures previous modes' visuals remain visible through the veil when persist is on. The contour rendering (circles at zero-crossing positions) naturally creates rich visual density with the veil.

## Performance Notes

Pre-computed cosine arrays reduce the inner loop to pure array lookups (no trig). Scan step of 6 pixels yields ~184x184 sample points (33,856 evaluations). Dual-pass rendering draws circles at detected zero-crossing positions. Row-level pre-computation of rotation components (`py_sin`, `py_cos`) further reduces per-point math. This optimization improved the mode from ~8 FPS to 30+ FPS.

## Tips

- Start with Knob 1 and Knob 2 around 0.15 (n~2.5, m~2.5) for classic Chladni patterns.
- Asymmetric mode pairs (e.g., n=3, m=7) produce the most visually interesting patterns.
- K3 (drift multiplier) controls how much the pattern "wanders" on its own vs staying put.
- Feed rhythmic audio with clear transients to step through the curated mode pair list via triggers.
- When both n and m equal the same value, the pattern becomes zero everywhere. Use different values.
