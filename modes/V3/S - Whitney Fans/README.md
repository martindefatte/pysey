# S - Whitney Fans

**Author:** Wavefiler
**Website:** [wavefiler.bandcamp.com](https://wavefiler.bandcamp.com)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v2.3 / v3.1 (cross-version compatible)
**License:** BSD 2-Clause (see LICENSE in project root)

## Concept

Whitney Fans recreates the harmonic motion art of John Whitney using two sets of radiating line fans. Each fan is anchored to a point that orbits on a coupled Lissajous-like path, creating the characteristic Whitney drift where two oscillators at slightly different speeds produce slowly evolving symmetric patterns that never quite repeat.

Converted from a Processing sketch ("Whitney-ish Double Fan Lines") to the EYESY platform using the cross-version compatibility shim for dual v2.3 / v3.1 support.

## How It Works

Two coupled oscillators (p1, p2) advance at slightly different speeds (ratio ~1:1.32). p2 is weakly coupled to p1 via `sin(p1*3)`, creating the harmonic relationship that defines Whitney-style motion. Each oscillator drives an anchor point on a parametric orbit:

```
anchor1: center (42%, 46%) + 120px cos/sin orbit + 40px drift from p2
anchor2: center (58%, 54%) + 120px cos/sin orbit + 35px drift from p1
```

Fan lines radiate from each anchor across a spread angle. Lines at the center of the fan are brighter than lines at the edges. A subtle connecting line between the two anchor points shows their relationship.

Anchor positions are smoothed via lerp (slew rate 0.18) to prevent abrupt jumps. Fan lengths oscillate sinusoidally with the phase for breathing movement.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Fan Density | 10-50 lines | Number of lines per fan |
| 2 | Trail Length | 5-30 alpha | Veil opacity; lower = longer, more flowing trails |
| 3 | Speed | 0.5x-3.0x | Base oscillator speed; controls the Whitney tempo |
| 4 | Line Color | Palette sweep | Fan 1 color; Fan 2 is offset by ~144 degrees |
| 5 | Background | Palette sweep | Background color |

## Audio Reactivity

- **Combined RMS** drives a spring-damped envelope that modulates fan spread (opening wider with volume) and speed (faster with louder audio)
- **Smoothed loudness** feeds into the speed multiplier for gradual tempo changes
- **Trigger** fires impulse kicks to both speed and spread that decay slowly (speed decay 0.965/frame, spread decay 0.972/frame), creating sustained visual gestures rather than instant flashes

## Persistence

Veil overlay with K2-controlled alpha (5-30). Lower values produce long, flowing trails that show the fans' orbital history. The original Processing sketch used alpha 14 for film-like persistence.

## Cross-Version Compatibility

This mode uses the inline compatibility shim and runs on both EYESY OS v2.3 and v3.1 without modification. On v2, stereo audio is duplicated from the mono input. The mode file can be copied directly to either the V2 or V3 Pysey Modes folder.

## Tips

- Start with K3 low (0.2-0.3) for slow, meditative Whitney-style motion
- K2 at 0.1-0.2 gives long flowing trails that trace the orbital paths
- Feed ambient or drone music for slowly evolving patterns; feed percussion for spread kicks
- High K1 (dense fans) + low K2 (long trails) creates rich interference textures
- K3 at high values with trigger input produces dramatic tempo bursts that decay into calm
