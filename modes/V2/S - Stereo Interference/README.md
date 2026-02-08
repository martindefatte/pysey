# S - Stereo Interference

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v2.3
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v3.1 original.

## Concept

Stereo Interference visualizes the spatial relationship between left and right audio channels as two overlapping sets of concentric wavy rings. Each set is displaced by the energy in its corresponding stereo channel. When audio is centered, the ring sets align. When the mix is panned or channels differ in intensity, the sets shift apart, creating natural moire interference patterns.

The moire effect is entirely emergent -- no interference calculation is performed. It arises from the visual overlap of two regular patterns at slightly different positions, producing hypnotic beating and wavering that mirrors the stereo field. This makes the mode especially compelling with stereo-panned instruments, ping-pong delays, or wide stereo recordings.

## How It Works

Two sets of concentric rings are drawn, each with 30-60 rings (Knob 1). Each ring is a 64-segment polyline with sinusoidal wave modulation that creates wavy, organic contours rather than perfect circles. The left set shifts rightward with left channel energy; the right set shifts leftward with right channel energy. Audio samples add per-ring ripple offsets for waveform-reactive texture.

The right ring set uses complementary palette colors (offset +0.5 from left) and opposite rotation direction for visual distinction. Both sets slowly rotate over time, with trigger events flipping the rotation direction.

Pre-computed segment trig arrays (8 arrays: cos_seg, sin_seg, cos_seg_l, sin_seg_l, cos_seg_r, sin_seg_r, cos_2seg, sin_2seg) eliminate ~23K trig calls from the inner loops. The wave modulation per ring uses the angle addition formula: `sin(phase + 2*angle) = sin(phase)*cos(2*angle) + cos(phase)*sin(2*angle)`.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Ring Count | 30-60 per set | Number of concentric rings drawn per grid set |
| 2 | Veil Alpha | 10-50 | Trail fade speed. Low = long persistence, high = fast fade |
| 3 | Sensitivity | 0.5x - 4.5x | How much audio energy displaces ring sets apart |
| 4 | Line Color | Palette sweep | Left set color; right set uses complementary offset (+0.5) |
| 5 | Background | Palette sweep | Background color and veil fill color |

## Audio Reactivity

On v2 hardware (mono audio), the right channel envelope is derived from the mono signal with a slow sinusoidal modulation to preserve the dual-ring visual separation.

- **Left channel** RMS shifts the left ring set rightward (up to sensitivity * 200px)
- **Right channel** RMS (derived from mono with sinusoidal modulation) shifts the right ring set leftward
- **Combined** RMS modulates wave amplitude (10-50px) and line width (1-3px)
- **Per-sample ripple:** 10 audio samples modulate individual ring spacing offsets (right set uses shifted sample indices for visual difference)
- **Trigger** flips the rotation direction of both ring sets

## Persistence

Veil overlay with knob2-controlled alpha (10-50). The user can dial in trail length from very long persistence (knob2 low) to fast fade (knob2 high).

## Performance Notes

Pre-computed segment arrays (8 arrays of 65 values each) eliminate all inner-loop trig calls. Each ring requires only one `math.sin()` and one `math.cos()` for the phase term. Drawing uses `pygame.draw.lines()` for each ring (65-point polylines). At 60 rings x 2 sets = 120 polyline draws per frame.

## Tips

- Start with K3 (sensitivity) around 0.5 and increase to find the sweet spot for your audio source
- Stereo-panned synthesizer patches or ping-pong delays produce the most dramatic interference
- Low ring counts (30) create bold, slow-moving moire; high counts (60) create fine shimmer
- Monochrome palettes emphasize the interference pattern; colorful palettes add visual richness
