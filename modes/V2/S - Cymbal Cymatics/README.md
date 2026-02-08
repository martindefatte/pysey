# S - Cymbal Cymatics

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v2.3
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v3.1 original.

## Concept

Cymbal Cymatics simulates the vibration patterns of a circular plate -- the same physics that governs how cymbals, drum heads, and singing bowls resonate. When a circular plate vibrates, it forms characteristic nodal patterns where certain regions remain still while others oscillate. Sand sprinkled on such a plate collects along these nodal lines, revealing beautiful geometric patterns.

This mode renders these patterns in real time using Bessel functions and polar contour scanning, with audio envelopes controlling the radial mode number (concentric ring count) and the angular mode number (radial line count).

## How It Works

The pattern is based on the circular Chladni equation: `f(r, theta) = J_n(k*r) * cos(m*theta)`, where `J_n` is the Bessel function of the first kind. Bessel functions are pre-computed in `setup()` as a lookup table covering orders 0-8 at 50 radial steps, with bilinear interpolation for fractional orders.

Rather than evaluating every pixel, the mode uses polar contour scanning: 60 radial rings x 120 angular samples. At each point, the Chladni function is evaluated and zero crossings (sign changes between adjacent samples) are detected. Circles are drawn at crossing positions using a dual-pass glow technique: dim larger circles (radius 4) for glow, then bright sharp circles (1-2px + env) for detail.

Pre-computed lookup arrays (cos_theta, sin_theta, cos_angular, bessel_vals, r_vals) eliminate all inner-loop trig and Bessel calls. Three pulsing center circles at different rates add visual focal points.

Mode numbers are spring-interpolated (lerp 0.08) and continuously drift with slow sinusoidal oscillation. The plate center drifts across the screen with audio-modulated offset.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Radial Mode (n) | 1.0-8.0 | Base radial mode number; audio adds to this |
| 2 | Angular Mode (m) | 0.0-8.0 | Base angular mode number; audio adds to this |
| 3 | Sharpness | 2.0-15.0 | Nodal line width: low = soft glow, high = sharp thin lines |
| 4 | Line Color | Palette sweep | Color of the bright nodal lines |
| 5 | Background | Palette sweep | Background color |

## Audio Reactivity

On v2 hardware (mono audio), both the radial and angular mode numbers are driven by the same mono envelope. The visual effect is similar but both modes shift together.

- **Left envelope** (mono) drives the radial mode number: `target_n = knob_n + env_l*1.5 + drift`
- **Right envelope** (mono) drives the angular mode number: `target_m = knob_m + env_r*1.5 + drift`
- **Combined** RMS modulates effective sharpness (+5), plate radius (+60px), and contour point size
- **Plate center** drifts with audio: `cx = 640 + sin(t)*120 + env_l*80`, `cy = 360 + cos(t)*80 + env_r*60`
- **Trigger** snaps to dramatic mode (n=6, m=6), which relaxes back to knob values via spring interpolation

## Persistence

Zoom feedback: previous frame captured, scaled to 1310x738 (~2.3% zoom), alpha 250. Creates subtle expanding tunnel trails that spread nodal patterns outward.

## Performance Notes

Pre-computed Bessel table (orders 0-8, 50 radial steps) with bilinear interpolation. Pre-computed trig arrays for all angular and radial steps eliminate inner-loop math calls. Contour scanning (60 radial x 120 angular = 7,200 evaluations) is much cheaper than full pixel evaluation. Dual-pass circle rendering at detected zero crossings.

> **Hardware Performance:** This mode uses feedback zoom (pygame.transform.scale on a large surface every frame) plus contour scanning (7,200 evaluations). This combination may exceed the 33ms frame budget on Pi CM3+ hardware. If performance is poor, potential optimizations: (1) replace feedback zoom with veil pattern, (2) reduce radial/angular step counts, (3) reduce plate radius. See CLAUDE.md performance optimization patterns.

## Tips

- Start with K1 and K2 at low values (0.1-0.3) for simple, recognizable Chladni patterns
- K3 (sharpness) dramatically changes the feel: low = ethereal glow, high = precise lines
- Radial mode 2-3 with angular mode 3-4 produces classic cymbal vibration patterns
- Feed drums or percussion for dramatic mode-switching; feed ambient for slow morphing
- High-contrast palettes (bright lines on dark background) give the most striking cymatics look
