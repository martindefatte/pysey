# S - Lissajous Weaver

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v3.1
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v2.3 original.

## Concept

Lissajous figures are the beautiful curves formed when two perpendicular oscillations combine, familiar from oscilloscope displays and physics demonstrations. When the frequency ratio between the two oscillations is a simple fraction (like 2:3 or 3:4), elegant closed curves emerge -- the same ratios that define musical intervals. This mode weaves multiple Lissajous curves together with progressive phase offsets, creating layered tapestries of harmonic geometry.

The connection between visual and musical harmony is central to this mode. Each frequency ratio corresponds to a musical interval: 1:2 is an octave, 2:3 is a perfect fifth, 3:4 is a perfect fourth. As audio triggers advance through the ratio list, you are literally watching the visual shape of musical intervals. The curves rotate slowly in space, revealing new symmetries as they turn.

## How It Works

Each curve is computed parametrically: `x = A*sin(a*t + delta)`, `y = A*sin(b*t)`, where a and b are frequency ratios and delta is a phase offset. 360 points are computed per curve with 4 overlapping curves, giving smooth layered lines. A pre-computed sine table (1000 entries) speeds up the trigonometric lookups.

Frequency ratios interpolate very slowly (lerp factor 0.012, ~80 frames to transition) for smooth organic morphing between shapes. Harmonic drift overlays small sinusoidal perturbations on the ratios for continuous evolution. The entire figure rotates at a slow fixed rate (0.008 + env*0.015 rad/frame).

Audio samples add per-point phase shimmer: each point reads from the audio buffer and the sample value adds a tiny phase perturbation. RMS energy scales the overall amplitude (0.7x-1.3x), making the figure breathe.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Frequency Ratio | 9 presets | Steps through: 1:1, 1:2, 2:3, 3:4, 3:5, 4:5, 5:6, 5:7, 7:8 |
| 2 | Phase Offset | 0 - 2*pi | Phase delta between X and Y oscillations, morphs curve shape |
| 3 | Scale | 0.8x - 1.6x | Overall figure scale factor (0.6x-1.2x viewport coverage) |
| 4 | Color | Rainbow via color_picker | Base hue. Each of the 4 curves is offset for layered color. |
| 5 | Background | Background color | Sets the background color via color_picker_bg. |

## Audio Reactivity

Audio drives three aspects. RMS energy scales the amplitude of all curves (0.7x at silence to 1.3x at full volume), making figures breathe. Individual audio samples modulate the phase of each point along the curve, creating waveform-visible shimmer. Audio triggers (every other beat) advance the frequency ratio and flip rotation direction, allowing rhythmic music to step through different harmonic shapes.

## Persistence

Veil overlay with alpha 15. Creates long, smooth persistence trails when persist is enabled. The low alpha ensures previous modes' visuals remain visible through the veil when persist is on.

## Performance Notes

Pre-computed sine table (1000 entries) eliminates expensive `math.sin()` calls for parametric equations. Only the rotation matrix requires live trig calls (2 per frame). Drawing uses batched `pygame.draw.lines()` with pre-built point lists. Total: ~1440 point transforms + 4 polyline draws per frame.

## Tips

- Knob 2 (phase offset) is the most expressive control -- slowly sweeping it morphs the curve shape continuously.
- The 2:3 ratio (perfect fifth) and 3:4 (perfect fourth) produce the most visually striking figures.
- Feed melodic audio to let triggers step through ratios musically.
- Works beautifully with sustained notes, pads, and slow arpeggios.
