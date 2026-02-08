# T - Branded Backdrop

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v3.1
**License:** BSD 2-Clause (see LICENSE in project root)

Ported from the v2.3 original.

## Concept

Branded Backdrop is a customizable visual instrument for live performance branding. It cycles text phrases over tinted background images, with a logo that periodically fades in on beat accumulation. Drop in your own images, logo, font, and text — the mode handles the rest.

## Quick Start

1. Replace the files in `Backgrounds/` with your own 960x540 JPEGs
2. Replace the file in `Logo/` with your own 960x540 transparent PNG
3. Replace the file in `Font/` with your own .ttf or .otf
4. Edit `words.txt` with your phrases (one per line)
5. Compress all images with [ImageOptim](https://imageoptim.com) or similar
6. Copy the folder to your EYESY or Pysey Modes directory

## Asset Requirements

| Folder | Format | Resolution | Notes |
|--------|--------|------------|-------|
| `Backgrounds/` | JPEG | 960x540 | Any number of files. Knob 5 selects between them (sorted alphabetically). |
| `Logo/` | PNG (transparent) | 960x540 | Only the first file (alphabetically) is used. Must have a transparent background. |
| `Font/` | TTF or OTF | -- | Only the first file (alphabetically) is used. Delete old fonts when replacing. |
| `words.txt` | Plain text | -- | One phrase per line. Blank lines are ignored. |

Images should be 960x540 pixels. The mode scales them to fill the screen, but starting at 960x540 keeps file sizes small and avoids unnecessary scaling artifacts.

Compress images before deploying. The EYESY has 1 GB RAM and pre-loads all backgrounds into memory at startup. Uncompressed or oversized images consume RAM and slow mode loading. Tools like [ImageOptim](https://imageoptim.com) (macOS) or [Squoosh](https://squoosh.app) (web) reduce file size without visible quality loss.

## Controls

| Knob | Parameter | Description |
|------|-----------|-------------|
| 1 | Font Size | Text size from 20 to 170 pixels |
| 2 | Logo Size | Logo scale from 0.3x to 1.8x |
| 3 | Logo Tint | Color tint applied to the logo |
| 4 | Text Color | Color of the cycling text phrases |
| 5 | Background | Selects which background image to display; also tints the overlay |

## Audio / MIDI Reactivity

- **Audio trigger or MIDI note** advances to the next phrase in `words.txt`
- Every **64 triggers**, the logo fades in, holds for 4 seconds, then fades out
- At 140-180 BPM, this means the logo appears roughly every 20-27 seconds

## How It Works

Text and logo are rendered onto a separate trail layer with SRCALPHA transparency. Each frame, the trail layer is faded slightly (subtractive blending), then new text/logo content is drawn on top. The trail layer is composited over the background image, so trails affect only text and logo — backgrounds remain sharp.

The logo uses a time-based state machine with four states: hidden, fading_in (1s), holding (4s), and fading_out (0.8s). These timings can be adjusted by editing the configuration constants at the top of `main.py` (lines 30-35).

## Configuration

Edit these constants in `main.py` to tune the behavior:

```python
TRAIL_FADE = 25           # Higher = faster text fade (1-255)
LOGO_TRIGGER_COUNT = 64   # Triggers before logo appears
LOGO_FADE_IN_TIME = 1.0   # Logo fade-in duration (seconds)
LOGO_HOLD_TIME = 4.0      # Logo hold duration (seconds)
LOGO_FADE_OUT_TIME = 0.8  # Logo fade-out duration (seconds)
```

## Tips

- Name background files with number prefixes (`01-intro.jpg`, `02-verse.jpg`) to control Knob 5 selection order
- Short, punchy phrases work best — they're easier to read at a glance during a performance
- Use high-contrast colors (bright text on dark backgrounds) for readability in venue lighting
- The logo tint (Knob 3) works best with white or light-colored logos — the tint is additive
- For ambient/slow sets, increase `LOGO_TRIGGER_COUNT` so the logo appears less often
