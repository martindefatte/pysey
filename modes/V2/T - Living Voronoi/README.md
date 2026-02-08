# T - Living Voronoi

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v2.3
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v3.1 original.

## Concept

Living Voronoi generates an organic, stained-glass-like mosaic from a set of drifting seed points. A Voronoi diagram partitions the screen into cells, each belonging to its nearest seed. As seeds wander and respond to audio, the cells shift, merge, and split like the surface of a living organism or the patterns on a soap film.

The mode uses a very light veil overlay (alpha 8) for long-lived persistence trails, creating ghostly transitions as cells morph. The combination of geometric precision (Voronoi partitioning) with organic motion (audio-driven drift) produces visuals that feel simultaneously mathematical and alive.

## How It Works

The Voronoi diagram is computed via brute-force nearest-neighbor search at 80x45 pixel resolution (3,600 cells). For each pixel, the algorithm finds the nearest seed and assigns it that seed's cell ID, which maps to a palette color. Border pixels are detected by comparing distances to nearest and second-nearest seeds (threshold controlled by K2). The small surface is scaled up to 1280x720 using `pygame.transform.scale()`.

Seeds have positions and velocities. Audio energy pushes seeds laterally (left energy pushes right, right energy pushes left), while combined energy adds random vertical perturbation. Velocities are damped (0.95 factor). Seeds wrap at screen edges. Seed count adjusts incrementally (up to 30 per frame) for smooth transitions.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Seed Count | 15-40 | Number of Voronoi seed points |
| 2 | Border Visibility | 0-1 | 0 = filled cells only, 1 = prominent cell borders |
| 3 | Drift Speed | 0.1x - 3.0x | Base velocity multiplier for seed movement |
| 4 | Cell Color | Palette sweep | Each cell uses a palette offset based on its seed index |
| 5 | Fade / Background | Alpha + palette | Controls veil alpha and background color |

## Audio Reactivity

Mono audio drives both L/R envelopes (v2 hardware has mono input only):

- **Left envelope** (from mono source) modulates horizontal seed amplitude
- **Right envelope** (from same mono source) modulates vertical seed amplitude
- **Combined energy** adds random vertical perturbation
- **Trigger** scatters all seeds with random position perturbation (up to 200px horizontal, 150px vertical)

## Persistence

Veil overlay with alpha 8 (very long persistence). Creates trailing, ghostly transitions as cells morph over time.

## Performance Notes

Voronoi computed at 80x45 resolution (3,600 pixels). Brute-force nearest-neighbor with up to 50 seeds = 180,000 distance calculations max. PixelArray used for efficient low-res rendering. `pygame.transform.scale()` upsampling is hardware-accelerated.

## Tips

- Low seed counts (15-20) create large, dramatic cells; high counts (35-40) create fine mosaic textures
- Set K2 to ~0.7 for a classic stained-glass look with visible borders
- Audio trigger works beautifully with kick drums for rhythmic cell scattering
- The pixelated upscaling is intentional and part of the visual character
