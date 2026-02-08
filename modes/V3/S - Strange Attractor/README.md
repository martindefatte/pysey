# S - Strange Attractor

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v3.1
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v2.3 original.

## Concept

The Lorenz attractor is one of the most iconic images in chaos theory -- a system of three simple differential equations that produces endlessly complex, never-repeating trajectories. Discovered by Edward Lorenz in 1963 while modeling atmospheric convection, its distinctive butterfly-shaped orbits have become a symbol of deterministic chaos.

This mode renders the Lorenz attractor as a flowing trail of connected points, projected from 3D space onto the screen. The classic double-lobe butterfly shape emerges organically as the system evolves. Audio input perturbs the attractor's control parameters, causing the orbits to expand, contract, and destabilize in response to sound.

The result is a living mathematical organism that breathes with your music. Quiet passages produce tight, orderly spirals while loud transients fling the trajectory into wild excursions across the phase space. The z-depth of the attractor path maps to color, giving a sense of three-dimensional structure on the flat screen.

## How It Works

The Lorenz system is integrated numerically using Euler's method with a small timestep (dt=0.005). Each frame, 50-300 new integration steps are computed, and the resulting 3D coordinates are stored in a pre-allocated ring buffer of up to 4000 points. The trail is rendered as connected line segments batched into 100-point segments for `pygame.draw.lines()` efficiency, with segments colored based on z-depth position.

The 3D-to-2D projection uses rotation around the Z-axis (continuous rotation controlled by Knob 1) and a pitch tilt for depth. The three Lorenz parameters (sigma, rho, beta) are drift-modulated over time, with rho also driven by audio energy and trigger spikes.

A veil overlay (alpha 20) provides gradual trail fade when persist is enabled. The attractor head is drawn as a larger circle (3-7px based on audio) for visual emphasis.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Rotation + Zoom | 0.003-0.021 rad/frame, 0.6-2.6x zoom | Combined rotation speed and scale factor |
| 2 | Line Width | 1-2 px | Thickness of the trail line segments |
| 3 | Trail Length | 500-4000 points | Number of visible trail points. Short = comet, long = full structure. |
| 4 | Color | Rainbow via color_picker | Base hue of the trail. Z-depth adds a color offset for 3D appearance. |
| 5 | Background | Background color | Sets the background color via color_picker_bg. |

## Audio Reactivity

Audio drives this mode in several ways. RMS energy modulates sigma (wing spread: 10 + drift + env*3) and rho (intensity: 28 + drift + env*20), causing the attractor lobes to expand with volume. Trigger events add a +20 spike to rho that decays (0.85x per frame) over ~10 frames, briefly destabilizing the orbit and sending the trajectory on wild excursions. Audio energy maps to the attractor head size (3-7px) and modulates the scale factor for breathing.

## Persistence

Veil overlay with alpha 20. Trail data stored in a pre-allocated 4000-element ring buffer (`trail_x`, `trail_y`, `trail_z` lists). Segments are batched into groups of 100 points for efficient polyline rendering.

## Performance Notes

Pre-allocated ring buffer avoids allocation during draw. Trail rendering uses batched `pygame.draw.lines()` calls (100 points per batch). Integration is simple arithmetic (50-300 iterations). The 3D rotation requires only 2 sin/cos calls per frame. Total frame budget stays within 33ms at maximum settings.

## Tips

- Start with Knob 1 at 0.33 (moderate rotation/zoom), Knob 3 at 0.7 for the classic Lorenz butterfly.
- Percussive audio (drums, clicks) creates dramatic orbital destabilization via the trigger.
- Low Knob 3 (short trail) creates a comet-like effect.
- Works well with both electronic beats and ambient/drone textures.
