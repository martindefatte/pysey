# S - Audio Waveform

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v3.1
**License:** BSD 2-Clause (see LICENSE in project root)

## Concept

A clean, minimal audio waveform display for OS v3.1. Draws the raw audio input buffer as a connected polyline across the screen, giving a real-time oscilloscope view of whatever audio is feeding the EYESY. The waveform breathes and pulses with the music, providing an immediate visual link between sound and image.

This v3 version adds a trigger flash -- a colored bar at the top of the screen that fires on trigger events, giving visual feedback for beat-synced performances.

## How It Works

Each frame, the mode reads the full `eyesy.audio_in` buffer (float samples, -1.0 to 1.0) and maps each sample to a screen coordinate. The x-axis spans the full screen width, and the y-axis is centered vertically with the audio amplitude scaled by Knob 1. The samples are connected with `pygame.draw.lines()` as a single polyline.

A subtle center line is drawn at 50% opacity to provide a visual reference for the zero crossing. On trigger events (`eyesy.trig`), a 5px colored bar flashes across the top of the screen.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Waveform Height | 100-400 px | Amplitude scaling -- how tall the waveform reaches |
| 2 | Line Thickness | 1-5 px | Thickness of the waveform polyline |
| 3 | Color | Rainbow via color_picker | Hue of the waveform line and trigger flash |
| 4 | Vertical Position | -200 to +200 px | Shifts the waveform center up or down from screen center |
| 5 | Background | 0-40 brightness | Background grayscale brightness via `eyesy.bg_color` |

## Audio Reactivity

The waveform is a direct representation of the audio input -- every sample is visible. V3's float audio range (-1.0 to 1.0) is multiplied by the height scale directly (no int16 division needed). Trigger events produce a top-of-screen color flash for beat feedback.

## Persistence

Background color is set via `eyesy.bg_color` each frame, which the OS uses for clearing when persist is OFF. When persist is ON, previous frames remain and the waveform layers on top.

## Performance Notes

Minimal computation -- one loop over the audio sample buffer, one `pygame.draw.lines()` call, one `pygame.draw.line()` for the center reference, one conditional `pygame.draw.rect()` for trigger flash. Well within the 33ms frame budget.

## Tips

- Use as a diagnostic mode to verify audio input levels and waveform shape.
- The trigger flash (top bar) confirms that triggers are firing -- useful for verifying MIDI clock or Link sync.
- In persist mode, the waveform accumulates into a dense texture that reveals the character of the audio over time.
- Knob 4 (vertical position) lets you place the waveform in the upper or lower third for compositional variety.
