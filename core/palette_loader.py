"""Palette loader for EYESY OS v3.1 palettes.json format.

This module handles loading and generating colors from EYESY v3.1 color palettes.
Palettes use cosine wave interpolation for smooth color gradients.

Formula: color[i] = a[i] + b[i] * cos(2*pi * (c[i] * t + d[i]))

Where:
    a = offset (base color)
    b = amplitude (color range)
    c = frequency (color cycle speed)
    d = phase (color offset)
    t = input value (0.0 to 1.0, typically from knob)
"""
import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

# 2 * pi constant
TWO_PI = 2.0 * math.pi


@dataclass
class CosineWavePalette:
    """A palette defined by cosine wave parameters (a, b, c, d)."""
    name: str
    a: Tuple[float, float, float]  # Offset (RGB)
    b: Tuple[float, float, float]  # Amplitude (RGB)
    c: Tuple[float, float, float]  # Frequency (RGB)
    d: Tuple[float, float, float]  # Phase (RGB)


def cosine_color(t: float, palette: CosineWavePalette) -> Tuple[int, int, int]:
    """Generate a color using the cosine wave formula.

    Args:
        t: Position in palette (0.0 to 1.0)
        palette: CosineWavePalette with a, b, c, d parameters

    Returns:
        RGB tuple (0-255 each)
    """
    r = palette.a[0] + palette.b[0] * math.cos(TWO_PI * (palette.c[0] * t + palette.d[0]))
    g = palette.a[1] + palette.b[1] * math.cos(TWO_PI * (palette.c[1] * t + palette.d[1]))
    b = palette.a[2] + palette.b[2] * math.cos(TWO_PI * (palette.c[2] * t + palette.d[2]))

    # Clamp to 0-1 range and convert to 0-255
    r = int(max(0.0, min(1.0, r)) * 255)
    g = int(max(0.0, min(1.0, g)) * 255)
    b = int(max(0.0, min(1.0, b)) * 255)

    return (r, g, b)


def load_palettes(system_path: Path) -> List[CosineWavePalette]:
    """Load palettes from System/palettes.json.

    Args:
        system_path: Path to System folder (e.g., /sdcard/System or modes/System)

    Returns:
        List of CosineWavePalette objects
    """
    palettes_file = system_path / "palettes.json"

    if not palettes_file.exists():
        return get_default_palettes()

    try:
        with open(palettes_file, "r") as f:
            data = json.load(f)

        # Validate format
        if not isinstance(data, list) or len(data) == 0:
            print(f"Invalid palettes.json format, using defaults")
            return get_default_palettes()

        palettes = []
        for i, entry in enumerate(data):
            if not isinstance(entry, dict):
                continue

            # Validate required fields
            if not all(k in entry for k in ["a", "b", "c", "d"]):
                print(f"Palette {i} missing required fields, skipping")
                continue

            # Validate each parameter is a list of 3 numbers
            valid = True
            for k in ["a", "b", "c", "d"]:
                val = entry[k]
                if not isinstance(val, list) or len(val) != 3:
                    valid = False
                    break
                if not all(isinstance(v, (int, float)) for v in val):
                    valid = False
                    break

            if not valid:
                print(f"Palette {i} has invalid parameters, skipping")
                continue

            palettes.append(CosineWavePalette(
                name=entry.get("name", f"Palette {i}"),
                a=tuple(entry["a"]),
                b=tuple(entry["b"]),
                c=tuple(entry["c"]),
                d=tuple(entry["d"])
            ))

        if len(palettes) == 0:
            print("No valid palettes found, using defaults")
            return get_default_palettes()

        return palettes

    except (json.JSONDecodeError, IOError) as e:
        print(f"Error loading palettes.json: {e}, using defaults")
        return get_default_palettes()


def get_default_palettes() -> List[CosineWavePalette]:
    """Return built-in default palettes matching EYESY v3.1 hardware.

    Palette 0 ("Original") triggers legacy v2 algorithm, not cosine interpolation.
    Palettes 1-11 are the named presets from the v3 hardware menu.

    Returns:
        List of 12 CosineWavePalette objects
    """
    return [
        # Palette 0: Original (legacy - triggers v2 algorithm in color_picker)
        # These parameters approximate the v2 rainbow but actual v2 uses different algorithm
        CosineWavePalette(
            name="Original",
            a=(0.5, 0.5, 0.5),
            b=(0.5, 0.5, 0.5),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.33, 0.67)
        ),
        # Palette 1: Greyscale
        CosineWavePalette(
            name="Greyscale",
            a=(0.5, 0.5, 0.5),
            b=(0.5, 0.5, 0.5),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.0, 0.0)
        ),
        # Palette 2: Red : White
        CosineWavePalette(
            name="Red : White",
            a=(0.75, 0.5, 0.5),
            b=(0.25, 0.5, 0.5),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.0, 0.0)
        ),
        # Palette 3: Black : Red
        CosineWavePalette(
            name="Black : Red",
            a=(0.5, 0.0, 0.0),
            b=(0.5, 0.0, 0.0),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.0, 0.0)
        ),
        # Palette 4: Orange : White
        CosineWavePalette(
            name="Orange : White",
            a=(0.75, 0.6, 0.5),
            b=(0.25, 0.4, 0.5),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.0, 0.0)
        ),
        # Palette 5: Black : Orange
        CosineWavePalette(
            name="Black : Orange",
            a=(0.5, 0.325, 0.0),
            b=(0.5, 0.325, 0.0),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.0, 0.0)
        ),
        # Palette 6: Black : Purple
        CosineWavePalette(
            name="Black : Purple",
            a=(0.4, 0.0, 0.5),
            b=(0.4, 0.0, 0.5),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.0, 0.0)
        ),
        # Palette 7: Pink : White
        CosineWavePalette(
            name="Pink : White",
            a=(0.875, 0.6, 0.75),
            b=(0.125, 0.4, 0.25),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.0, 0.0)
        ),
        # Palette 8: Black : Pink
        CosineWavePalette(
            name="Black : Pink",
            a=(0.5, 0.2, 0.4),
            b=(0.5, 0.2, 0.4),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.0, 0.0)
        ),
        # Palette 9: Dark Blue : Light Blue
        CosineWavePalette(
            name="Dark Blue : Light Blue",
            a=(0.0, 0.5, 0.75),
            b=(0.0, 0.5, 0.25),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.0, 0.0)
        ),
        # Palette 10: Classic Anaglyph
        CosineWavePalette(
            name="Classic Anaglyph",
            a=(0.5, 0.25, 0.25),
            b=(0.5, 0.25, 0.25),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.5, 0.5)
        ),
        # Palette 11: Red : Teal : White
        CosineWavePalette(
            name="Red : Teal : White",
            a=(0.5, 0.5, 0.5),
            b=(0.5, 0.5, 0.5),
            c=(1.0, 1.0, 1.0),
            d=(0.0, 0.5, 0.33)
        ),
    ]


def save_palettes(palettes: List[CosineWavePalette], system_path: Path) -> bool:
    """Save palettes to System/palettes.json.

    Args:
        palettes: List of CosineWavePalette objects
        system_path: Path to System folder

    Returns:
        True if successful, False otherwise
    """
    palettes_file = system_path / "palettes.json"

    try:
        system_path.mkdir(parents=True, exist_ok=True)

        data = []
        for p in palettes:
            data.append({
                "name": p.name,
                "a": list(p.a),
                "b": list(p.b),
                "c": list(p.c),
                "d": list(p.d)
            })

        with open(palettes_file, "w") as f:
            json.dump(data, f, indent=2)

        return True

    except IOError as e:
        print(f"Error saving palettes: {e}")
        return False
