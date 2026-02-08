# S - Circle Grid

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v2.3
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v3.1 original.

## Concept

A responsive grid of circles that rotate as a group and react to audio levels. Each circle's size pulses with its corresponding audio sample, creating a distributed visualization across the screen. On trigger, a flash ring appears at the center.

Simple and lightweight -- works well as a subtle background layer in persist mode or as a standalone audio-reactive pattern.

## How It Works

A grid of circles (3x3 to 13x13) is drawn each frame. Each circle's position is computed from grid coordinates rotated around the screen center by a continuously advancing angle (Knob 5). Circle radius is modulated by the audio sample at a corresponding buffer index, scaled by the audio reactivity knob.

Color varies per circle based on grid position, creating a rainbow gradient across the grid.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Grid Size | 3-13 per row | Number of circles in each dimension |
| 2 | Circle Size | 10-60 px | Base radius before audio modulation |
| 3 | Color | Rainbow via color_picker | Base hue, with per-circle position offset |
| 4 | Audio Reactivity | 0-2x | How much audio samples inflate circle radius |
| 5 | Rotation Speed | -0.05 to 0.05 | Grid rotation speed and direction |

## Audio Reactivity

Each circle samples a different position in the audio buffer. The absolute sample value scales the circle radius by the reactivity amount (Knob 4). Trigger events draw a flash ring at screen center.

## Persistence

No veil -- the OS handles clearing when persist is OFF. When persist is ON, circles accumulate on screen. Pairs well with modes that use the veil pattern.

## Performance Notes

At maximum grid size (13x13 = 169 circles), each frame draws 169 circles plus rotation math. Well within the 33ms budget on Pi CM3+.

## Tips

- Low grid size (3-4) with high circle size creates a bold, minimal pattern.
- High grid size (10-13) with small circles creates a fine mesh texture.
- Knob 5 at center (0.5) stops rotation; offset in either direction for CW/CCW spin.
- Works well layered behind other modes in persist mode.
