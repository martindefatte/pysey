# T - Words

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v3.1
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v2.3 original.

## Concept

Words is a text display mode for live performance. It cycles phrases from a text file on audio triggers or MIDI notes, with adjustable text trails and a slow drifting motion. Drop in your own font and word list -- the mode handles the rest.

## Quick Start

1. Replace the file in `Font/` with your own .ttf or .otf
2. Edit `words.txt` with your phrases (one per line)
3. Copy the folder to your EYESY or Pysey Modes directory

## Asset Requirements

| Folder | Format | Notes |
|--------|--------|-------|
| `Font/` | TTF or OTF | Only the first file (alphabetically) is used. Delete old fonts when replacing. |
| `words.txt` | Plain text | One phrase per line. Blank lines are ignored. |

## Controls

| Knob | Parameter | Description |
|------|-----------|-------------|
| 1 | Font Size | Text size from 20 to 170 pixels |
| 2 | Trail Length | 0 = no trails (fast fade), full = long flowing trails |
| 3 | Drift Speed | 0 = static (centered), full = faster drift |
| 4 | Text Color | Color of the displayed text |
| 5 | Background | Background color |

## Audio / MIDI Reactivity

- **Audio trigger or MIDI note** advances to the next phrase in `words.txt`

## How It Works

Each frame, a veil surface filled with the background color is blitted over the screen at low alpha (controlled by Knob 2), gradually fading previous content. New text is rendered directly onto the screen on top of the veil. This pattern is persist-mode compatible -- when persist is enabled, previous modes' visuals fade naturally through the veil rather than being wiped by a hard `screen.fill()`. At Knob 2 fully down, text fades quickly with no visible trails. As Knob 2 increases, previous words linger longer before fading.

The text drifts on a slow Lissajous-like path (two oscillators at different rates), controlled by Knob 3. This movement separates the current text from its fading trail, making the persistence effect visible. With Knob 3 at zero, text stays centered with no motion.

## Tips

- Short, punchy phrases work best -- they're easier to read at a glance during a performance
- Use high-contrast colors (bright text on dark backgrounds) for readability in venue lighting
- Subtle trail values (Knob 2 around 20-30%) give a brief ghost without clutter
- Pair Knob 2 (trails) with Knob 3 (drift) -- trails are most visible when the text is moving
