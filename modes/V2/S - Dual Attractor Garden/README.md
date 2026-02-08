# S - Dual Attractor Garden

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v2.3
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v3.1 original.

## Concept

Dual Attractor Garden renders two Clifford strange attractors simultaneously, one driven by the left audio channel and one by the right. Each attractor traces its own looping, flower-like trajectory through phase space, and together they create intertwining botanical patterns that bloom and evolve with the music.

The left attractor occupies the left portion of the screen (~420px center) while the right occupies the right (~860px), with deliberate overlap in the center. A zoom-and-rotate feedback system creates spiraling tunnel trails that give the patterns depth and history.

## How It Works

The Clifford attractor is defined by the iterative system:
- `x_new = sin(a * y) + c * cos(a * x)`
- `y_new = sin(b * x) + d * cos(b * y)`

Two independent instances run with shared structural parameters (a, b from knobs) but independent audio-modulated parameters (c for left, d for right). Each frame, 200 new points are computed per attractor and stored in ring buffers of up to 3000 points.

The feedback system captures the previous frame, scales it to 1340x754 (4.7% zoom), rotates it by `sin(t*0.15)*1.5 + env*2.0` degrees, sets alpha to 245, and composites it. This creates spiraling/kaleidoscopic trails that spread outward over time.

Attractor parameters are spring-smoothed (lerp 0.08) with cross-coupling: left audio partially influences right attractor and vice versa. Global rotation accumulates continuously (0.004 + env*0.02 rad/frame). Scale breathes with audio (160px base * (1.0 + env*0.25)).

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Parameter a | 1.0-2.5 | Shapes both attractors' base form (angular frequency) |
| 2 | Parameter b | 1.0-2.5 | Second angular frequency, controls pattern complexity |
| 3 | Trail Length | 500-3000 | Number of points drawn per attractor |
| 4 | Color | Palette sweep | Left attractor color; right uses +0.35 offset |
| 5 | Background | Palette sweep | Background color |

## Audio Reactivity

On v2 hardware (mono audio), the right channel envelope is derived from the mono signal with a slow sinusoidal modulation to maintain visual distinction between the two attractors.

- **Left channel** RMS modulates the left attractor's c parameter: `c_l = (-0.9 + env_l*1.5 + env_r*0.3) * c_sign`
- **Right channel** RMS (derived from mono with sinusoidal offset) modulates the right attractor's d parameter: `d_r = (-1.5 + env_r*1.5 + env_l*0.3) * c_sign`
- **Combined** RMS drives global rotation speed and scale breathing
- **Trigger** resets both attractors to random positions and flips c_sign (inverts parameter polarity)

## Persistence

Zoom-and-rotate feedback: previous frame scaled to 1340x754, rotated by audio-modulated angle, alpha 245. Creates spiraling tunnel trails. Point size: 2-4px based on audio energy. Pre-computed shared values (sin_t_color, scale_y, color bases) cached outside loops.

## Performance Notes

200 points per attractor per frame (400 total math.sin/cos calls). Ring buffers pre-allocated at 3000 elements. Trail drawing: up to 6000 `pygame.draw.circle()` calls at max trail length. Feedback compositing: one scale + one rotate + two blits per frame.

> **Hardware Performance:** This mode uses feedback zoom AND rotate (pygame.transform.scale + pygame.transform.rotate on a large surface every frame), which is the most computationally expensive feedback pattern. This will likely exceed the 33ms frame budget on Pi CM3+ hardware. If performance is poor, potential optimizations: (1) remove the rotate step (keep zoom only), (2) replace feedback with veil pattern, (3) reduce trail length, (4) reduce points per frame. See CLAUDE.md performance optimization patterns.

## Tips

- Parameters a=1.7, b=1.7 (K1 and K2 around 0.47) produce classic flower patterns
- Higher parameter values (near 1.0) create more chaotic, space-filling patterns
- The trigger reset on beat drops causes the attractors to rapidly trace new shapes
