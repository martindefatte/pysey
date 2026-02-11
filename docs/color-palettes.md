# Color Palettes (OS v3.1 Only)

EYESY OS v3.1 introduces a cosine wave color palette system, replacing the fixed color algorithm from v2.

---

## Overview

The palette system provides:
- **12 built-in palettes** matching the hardware presets
- **Foreground and background palettes** for layered effects
- **Animated color sweep** via `color_picker_lfo()`
- **Custom palette editor** for creating your own palettes

> **Note:** Color palettes are only available in OS v3.1 mode. When running v2.3 modes, the classic color_picker algorithm is used.

---

## Using Palettes in Modes

### Basic Color Picking

```python
def draw(eyesy):
    # Get color from foreground palette
    # t ranges from 0.0 to 1.0 across the palette
    color = eyesy.color_picker(eyesy.knob1)

    # Get color from background palette
    bg_color = eyesy.color_picker_bg(eyesy.knob2)

    pygame.draw.circle(eyesy.screen, color, (640, 360), 100)
```

### Animated Color (LFO)

```python
def draw(eyesy):
    # Automatically cycles through palette colors
    # Speed controlled by the parameter (0.0 = stopped, 1.0 = fast)
    color = eyesy.color_picker_lfo(eyesy.knob5)

    pygame.draw.rect(eyesy.screen, color, (0, 0, 1280, 720))
```

---

## Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `Shift+4` | Cycle foreground palette |
| `Shift+5` | Cycle background palette |

These shortcuts work when running v3.1 modes. The current palette names are shown in the OSD (Tab).

---

## Menu Access

**View > Color Palette** (v3 only)

- **Foreground Palette** submenu - Select from 12 palettes
- **Background Palette** submenu - Select from 12 palettes

---

## Built-in Palettes

| Index | Name | Description |
|-------|------|-------------|
| 0 | Original | Legacy v2 algorithm (sine wave rainbow) |
| 1 | Greyscale | Black to white gradient |
| 2 | Red : White | Red to white gradient |
| 3 | Black : Red | Black to red gradient |
| 4 | Orange : White | Orange to white gradient |
| 5 | Black : Orange | Black to orange gradient |
| 6 | Black : Purple | Black to purple gradient |
| 7 | Pink : White | Pink to white gradient |
| 8 | Black : Pink | Black to pink gradient |
| 9 | Dark Blue : Light Blue | Blue gradient |
| 10 | Classic Anaglyph | Red/cyan 3D effect colors |
| 11 | Red : Teal : White | Three-color gradient |

---

## Cosine Wave Formula

Palettes use the same formula as the [C&G Palette Picker](https://critterandguitari.github.io/cg-docs/EYESY/palette_picker/):

```
color[channel] = a[channel] + b[channel] * cos(2π * (c[channel] * t + d[channel]))
```

Where:
- `t` = position in palette (0.0 to 1.0)
- `a` = offset (brightness base)
- `b` = amplitude (color range)
- `c` = frequency (number of color cycles)
- `d` = phase (color shift)

Each channel (R, G, B) has its own set of parameters.

---

## Palette JSON Format

Palettes are stored as JSON with this structure:

```json
{
  "name": "My Palette",
  "a": [0.5, 0.5, 0.5],
  "b": [0.5, 0.5, 0.5],
  "c": [1.0, 1.0, 1.0],
  "d": [0.0, 0.33, 0.67]
}
```

This format is compatible with the official C&G palette picker tool.

---

## Palette Editor

**Menu:** View > Palette Editor... (Cmd+Shift+P)

The palette editor provides a visual tool for creating custom palettes:

### Features

- **Cosine wave visualization** - See the RGB curves as you adjust
- **Gradient preview** - Real-time preview of the resulting palette
- **Channel sliders** - Adjust a, b, c, d parameters for each RGB channel
- **Randomize** - Generate random palette parameters
- **Copy JSON** - Copy palette definition to clipboard
- **Load/Save** - Import and export palette JSON files
- **Apply to Emulator** - Use the palette immediately

### Parameter Ranges

| Parameter | Range | Effect |
|-----------|-------|--------|
| Offset (a) | -0.5 to 1.5 | Base brightness |
| Amplitude (b) | -1.0 to 1.0 | Color intensity range |
| Frequency (c) | 0.0 to 4.0 | Number of color cycles |
| Phase (d) | -1.0 to 1.0 | Color shift |

### Tips

- **Rainbow:** Set all c values to 1.0 and d values to 0.0, 0.33, 0.67
- **Monochrome:** Set one channel's b to 0.5, others to 0
- **High contrast:** Use larger b values (amplitude)
- **Pastel:** Use smaller b values with higher a values

---

## Scenes and Palettes

When saving scenes in v3 mode, the current foreground and background palette indices are stored:

```json
{
  "mode": "S - Circle Grid",
  "knob1": 0.5,
  "knob2": 0.5,
  "knob3": 0.5,
  "knob4": 0.5,
  "knob5": 0.5,
  "auto_clear": true,
  "fg_palette": 2,
  "bg_palette": 1
}
```

Loading a scene restores the palette selections.

---

## v2 vs v3 Color Differences

| Feature | v2.3 | v3.1 |
|---------|------|------|
| Foreground algorithm | Sine wave with grey/random ranges | Cosine wave palettes |
| Background algorithm | Cosine sweep: black(0%) → colors → white(100%) | Palette 0: same cosine sweep; Palettes 1+: cosine wave palettes |
| `color_picker_bg()` | Setter (returns None, sets `etc.bg_color`) | Getter+setter (returns RGB, also sets `eyesy.bg_color`) |
| Palettes | Single built-in | 12 built-in + custom |
| Animated color | Not available | `color_picker_lfo()` |
| Customization | Not possible | Full parameter control |

### Background Color Formula (Original/Palette 0)

Both v2 and v3 (palette 0) use the same cosine-wave formula from C&G hardware:

```python
r = (1 - (cos(val * 3 * pi) * 0.5 + 0.5)) * val
g = (1 - (cos(val * 7 * pi) * 0.5 + 0.5)) * val
b = (1 - (cos(val * 11 * pi) * 0.5 + 0.5)) * val
```

The `* val` multiplier at the end means brightness scales with knob position:
- **val = 0.0 (knob at 0%):** Pure black — all channels multiplied by 0
- **val = 1.0 (knob at 100%):** White (255, 255, 255)
- **Mid-range:** Colorful hues that brighten toward 100%

---

## Resources

- [C&G Palette Picker Tool](https://critterandguitari.github.io/cg-docs/EYESY/palette_picker/)
- [Cosine Gradient Theory](https://iquilezles.org/articles/palettes/)
- [thi.ng/color Cosine Gradients](https://github.com/thi-ng/umbrella/tree/develop/packages/color#cosine-gradients)
