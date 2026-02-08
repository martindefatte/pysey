# S - Audio Waveform

**Author:** Martin Defatte
**Website:** [guerrilladigital.cc](https://guerrilladigital.cc)
**Built with:** [Pysey Video Synthesizer](https://pysey-synth.com)
**EYESY OS Version:** v2.3
**License:** BSD 2-Clause (see LICENSE in project root)

## Concept

A clean, minimal audio waveform display. Draws the raw audio input buffer as a connected polyline across the screen, giving a real-time oscilloscope view of whatever audio is feeding the EYESY. The waveform breathes and pulses with the music, providing an immediate visual link between sound and image.

Simple by design -- this mode is useful as a diagnostic tool to verify audio input is working, as a subtle backdrop for layered compositions in persist mode, or as a standalone visualizer when you want the music to speak for itself.

## How It Works

Each frame, the mode reads the full `etc.audio_in` buffer (100 int16 samples) and maps each sample to a screen coordinate. The x-axis spans the full screen width, and the y-axis is centered vertically with the audio amplitude scaled by Knob 1. The samples are connected with `pygame.draw.lines()` as a single polyline.

A subtle center line is drawn at 50% opacity to provide a visual reference for the zero crossing.

## Controls

| Knob | Parameter | Range | Description |
|------|-----------|-------|-------------|
| 1 | Waveform Height | Small to tall | Amplitude scaling -- low values compress the waveform, high values stretch it |
| 2 | Line Thickness | 1-5 px | Thickness of the waveform polyline |
| 3 | Color | Rainbow via color_picker | Hue of the waveform line |
| 4 | Vertical Position | -200 to +200 px | Shifts the waveform center up or down from screen center |
| 5 | Background | 0-40 brightness | Background grayscale brightness (only applied when persist is OFF) |

## Audio Reactivity

The waveform is a direct representation of the audio input -- every sample is visible. Loud signals produce tall waveforms, quiet signals produce thin ones. The mode does not use envelope smoothing or RMS, so transients and waveform shape are faithfully preserved.

## Persistence

Conditional clearing: `screen.fill()` is only called when `etc.auto_clear` is True (persist OFF). When persist is ON, previous frames remain and the waveform draws on top, creating a layered oscilloscope trail effect.

## Performance Notes

Minimal computation -- one loop over 100 audio samples, one `pygame.draw.lines()` call, one `pygame.draw.line()` call for the center reference. Well within the 33ms frame budget on hardware.

## Tips

- Use as a diagnostic mode to verify audio input levels and waveform shape.
- In persist mode, the waveform accumulates into a dense texture that reveals the character of the audio over time.
- Pair with a more complex mode in persist mode -- the waveform provides a subtle audio reference underneath.
- Knob 4 (vertical position) lets you place the waveform in the upper or lower third for compositional variety.
