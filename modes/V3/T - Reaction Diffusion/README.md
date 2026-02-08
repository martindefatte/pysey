# T - Reaction Diffusion

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v3.1
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v2.3 original.

## Concept

Reaction-diffusion systems model how two chemical substances spread and interact, producing the striking organic patterns first predicted by Alan Turing in 1952. The Gray-Scott model used here creates an astonishing variety of forms -- spots, stripes, labyrinths, and pulsating waves -- all emerging from two simple equations. These are the same mathematical processes that create leopard spots, zebra stripes, and the patterns on seashells.

This mode simulates a Gray-Scott reaction-diffusion system on a low-resolution grid, producing slowly evolving Turing patterns that respond to audio input. The feed and kill rates, which determine whether spots, stripes, or labyrinthine structures emerge, are mapped to knobs and modulated by audio energy. An echo system captures reaction snapshots before each reset, keeping the visual space active even without persist enabled.

## How It Works

The simulation runs on a 96x54 grid using two chemical concentrations A and B. Chemical A fills the space (feed) while B is a catalyst that consumes A and reproduces. The Gray-Scott equations govern their interaction: A diffuses faster than B (dA=1.0 vs dB=0.5), A is fed at rate f, and B is killed at rate k+f. The Laplacian (sum of 4 neighbors minus 4x center) handles diffusion.

Each frame, 1-5 simulation steps are computed (Knob 3). Double-buffering prevents read-write conflicts. Row references are cached in local variables to minimize lookups.

Rendering maps chemical B concentration to color using `eyesy.color_picker()` and draws filled circles at each grid cell position. Cells are mapped edge-to-edge across the screen: `CELL_W = 1280 / (W-2)`, mapping interior simulation cells across the full viewport with no gaps.

Every 4 beats (or every 300 frames as fallback), the grid is fully reset and reseeded with fresh chemical B at 15-25 random spots. Before each reset, the current reaction is captured into one of 3 echo surfaces. Echoes fade independently at -0.7 alpha per frame, providing visual continuity between reactions.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Feed Rate (f) | 0.01 - 0.06 | Controls pattern type. ~0.04 = spots, ~0.055 = stripes, ~0.06 = labyrinths. |
| 2 | Kill Rate (k) | 0.04 - 0.07 | Fine-tunes pattern emergence and stability. |
| 3 | Simulation Speed | 1 - 5 steps/frame | More steps = faster evolution but higher CPU cost. |
| 4 | Color | Rainbow via color_picker | Base hue for chemical B visualization. Concentration adds color variation. |
| 5 | Background | Background color | Sets the background color via color_picker_bg. |

## Audio Reactivity

Audio RMS energy modulates the feed rate by up to +0.02, pushing the system between different pattern regimes as volume changes. Kill rate oscillates with time and audio. Trigger events increment a beat counter; every 4 beats the grid resets with fresh seeding. A color offset shifts on each reset for visual variety between successive reactions.

## Echo System

Three echo surfaces capture reaction snapshots before each grid reset. Each echo starts at alpha 220 and fades at -0.7 per frame (~314 frames to fully fade). Echoes use colorkey transparency `(0,0,0)` so only the reaction pattern is visible. This keeps the visual space active between reactions even without persist enabled.

## Persistence

Veil overlay with alpha 10 (very slow fade for rich trail buildup when persist is on). The echo system provides additional visual continuity independent of persist state. A subtle oscillating rotation (`sin(t*0.2)*0.035` radians) is applied to all rendered points.

## Performance Notes

Grid reduced to 96x54 (5,184 cells) for performance. Max 5 simulation steps per frame. Row references cached as local variables. Cell-to-screen mapping uses pre-computed constants. Rendering draws circles with radius 2-6px proportional to B concentration. Echo surface compositing uses `set_alpha()` for efficient blending.

## Tips

- Start with Knob 1 at 0.6 and Knob 2 at 0.5 for classic spot patterns. Slowly increase Knob 1 to transition through stripes to labyrinths.
- Keep Knob 3 (steps) at 0.3-0.5 for a good balance of evolution speed and frame rate.
- The system needs 10-30 seconds to develop visible patterns from initial seeds. Be patient.
- Rhythmic audio with clear transients works best -- each 4th trigger reseeds new growth.
- The echo system means there's always visual content, even without persist.
