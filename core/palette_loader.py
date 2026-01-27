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
import hashlib
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional, Tuple, Dict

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
    """Return built-in default palettes matching EYESY v3 firmware.

    These 43 palettes are from the official C&G EYESY_OS source:
    https://github.com/critterandguitari/EYESY_OS/blob/main/engines/python/color_palettes.py

    Returns:
        List of 43 CosineWavePalette objects
    """
    return [
        CosineWavePalette(name="Original", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(0.500, 0.500, 0.500), d=(0.500, 0.500, 0.500)),
        CosineWavePalette(name="Greyscale", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(0.500, 0.500, 0.500), d=(0.500, 0.500, 0.500)),
        CosineWavePalette(name="Red : White", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(0.000, 0.450, 0.450), d=(0.000, 0.530, 0.530)),
        CosineWavePalette(name="Black : Red", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, -0.500), c=(0.500, 0.000, 0.000), d=(0.500, 0.500, 0.000)),
        CosineWavePalette(name="Orange : White", a=(1.000, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(0.000, 0.250, 0.490), d=(0.000, -1.267, -0.503)),
        CosineWavePalette(name="Black : Orange", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(0.450, 0.250, 0.000), d=(-0.490, 0.503, 0.500)),
        CosineWavePalette(name="Yellow : White", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(0.000, 0.000, 0.500), d=(0.000, 0.000, 0.500)),
        CosineWavePalette(name="Black : Yellow", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, -0.500), c=(0.500, 0.500, 0.000), d=(0.500, 0.500, 0.000)),
        CosineWavePalette(name="Green : White", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(0.500, 0.000, 0.500), d=(0.500, 0.000, 0.500)),
        CosineWavePalette(name="Black : Green", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, -0.500), c=(0.000, 0.500, 0.000), d=(0.500, 0.500, 0.000)),
        CosineWavePalette(name="Light Blue : White", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(0.500, 0.000, 0.000), d=(-0.500, 0.000, 0.000)),
        CosineWavePalette(name="Black : Light Blue", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(0.000, 0.500, 0.500), d=(0.500, 0.500, 0.500)),
        CosineWavePalette(name="Blue : White", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(0.450, 0.450, 0.000), d=(0.530, 0.533, 0.000)),
        CosineWavePalette(name="Black : Blue", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, -0.500), c=(0.000, 0.000, 0.500), d=(0.500, 0.500, 0.000)),
        CosineWavePalette(name="Purple : White", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(0.300, 0.460, 0.000), d=(0.700, 0.523, 0.000)),
        CosineWavePalette(name="Black : Purple", a=(0.500, -0.620, 0.500), b=(0.500, 0.500, 0.500), c=(0.200, 0.000, 0.500), d=(-0.500, 0.000, -0.493)),
        CosineWavePalette(name="Pink : White", a=(0.498, 0.490, 0.498), b=(0.498, 0.498, 0.498), c=(0.000, -0.500, 0.000), d=(-0.003, 0.503, -0.002)),
        CosineWavePalette(name="Black : Pink", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, -0.500), c=(0.500, 0.000, 0.500), d=(0.500, 0.500, 0.000)),
        CosineWavePalette(name="Dark Blue : Light Blue", a=(0.500, 0.500, 0.500), b=(0.498, 0.498, -0.500), c=(0.000, 0.500, 0.000), d=(0.500, 0.500, 0.500)),
        CosineWavePalette(name="Classic Anaglyph", a=(0.000, 0.000, 0.000), b=(1.000, 1.000, 1.000), c=(0.300, 0.250, 0.250), d=(0.870, 0.755, 0.755)),
        CosineWavePalette(name="Red : Teal : White", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(1.000, 0.500, 0.500), d=(0.000, -0.517, -0.517)),
        CosineWavePalette(name="Purple : Teal : Ivory", a=(1.710, 0.500, 0.918), b=(-1.392, 0.510, 0.720), c=(-0.249, 0.359, 0.127), d=(0.088, -0.403, 2.617)),
        CosineWavePalette(name="Deep Myrtle : Electric Purple", a=(0.000, -0.050, 0.000), b=(0.780, 0.630, 1.000), c=(0.300, 0.588, 0.250), d=(0.730, -0.247, 0.755)),
        CosineWavePalette(name="Pansy", a=(0.000, 0.000, 0.000), b=(1.000, 1.000, 1.000), c=(0.250, 0.250, 0.500), d=(0.737, 0.737, 0.737)),
        CosineWavePalette(name="Raw Sienna : Cyan", a=(0.000, 0.288, 0.000), b=(1.000, 1.000, 1.000), c=(0.300, 0.250, 0.250), d=(0.870, 0.755, 0.755)),
        CosineWavePalette(name="Watermelon", a=(2.158, 0.590, 0.918), b=(-1.392, 0.510, 0.720), c=(-0.240, 0.800, 0.127), d=(0.088, -0.362, 2.617)),
        CosineWavePalette(name="Amaranth Purple : Ivory", a=(1.710, 0.500, 0.918), b=(-1.080, 0.510, 0.720), c=(-0.249, 0.359, 0.127), d=(0.088, -0.403, 2.617)),
        CosineWavePalette(name="Amethyst : Malachite", a=(0.510, 0.510, 0.510), b=(0.291, 0.291, 0.291), c=(1.000, -0.770, 0.230), d=(-0.190, -0.247, -0.153)),
        CosineWavePalette(name="Neon Green : Citrine", a=(0.500, 0.740, -1.810), b=(0.450, 0.190, 2.210), c=(-0.310, 0.898, 0.210), d=(-0.632, -0.957, 1.998)),
        CosineWavePalette(name="Apricot : Electric Purple", a=(0.500, 0.280, 0.608), b=(0.500, 0.500, 0.500), c=(0.250, 1.520, 0.250), d=(0.000, 0.000, -0.312)),
        CosineWavePalette(name="Baja", a=(0.498, -0.470, -0.680), b=(0.468, 1.028, 1.620), c=(-1.150, 0.718, 0.450), d=(-0.252, -0.487, 1.817)),
        CosineWavePalette(name="Abajo", a=(0.498, -0.390, -0.680), b=(0.468, 1.028, 1.620), c=(-1.150, 0.558, 0.450), d=(-0.252, -0.487, 1.817)),
        CosineWavePalette(name="Aquamarine : Light Purple", a=(0.340, 0.530, 0.518), b=(-0.240, -0.450, -0.150), c=(-1.552, 0.718, 0.850), d=(0.088, -0.507, 4.557)),
        CosineWavePalette(name="Looking West", a=(0.530, 0.698, -0.640), b=(0.450, 0.210, 1.620), c=(-0.310, 1.840, 0.210), d=(-0.670, -0.742, 1.998)),
        CosineWavePalette(name="Looking West Evening", a=(0.490, 0.358, -1.642), b=(0.450, 0.190, 2.210), c=(-0.310, 1.840, 0.210), d=(-0.632, -0.957, 1.998)),
        CosineWavePalette(name="2090s", a=(1.068, 0.648, 0.718), b=(-1.212, -0.362, 0.068), c=(-0.562, 0.878, 0.280), d=(0.538, -0.527, -0.382)),
        CosineWavePalette(name="Highlights", a=(0.500, 0.500, 0.500), b=(0.500, 0.500, 0.500), c=(1.000, 0.500, 0.500), d=(0.000, 0.000, -0.523)),
        CosineWavePalette(name="Perfume", a=(1.098, 1.170, 0.648), b=(0.500, -0.272, 1.568), c=(-0.492, 0.900, 0.280), d=(-1.250, 0.193, 0.628)),
        CosineWavePalette(name="Gymnopedie No. 3", a=(0.500, 0.530, 0.680), b=(0.498, 0.498, 0.250), c=(0.840, 1.700, 3.440), d=(0.120, 0.583, 0.498)),
        CosineWavePalette(name="Almost Rainbow", a=(1.400, 0.590, 0.770), b=(-1.392, 0.640, 0.720), c=(-1.220, 1.070, 0.127), d=(0.088, -0.362, 2.617)),
        CosineWavePalette(name="KRYCB", a=(-0.212, -0.470, -0.682), b=(3.138, 3.138, 3.138), c=(-0.790, 0.718, 0.428), d=(-0.672, -0.422, 4.557)),
        CosineWavePalette(name="Discrete Variety!", a=(0.000, 0.000, 0.000), b=(1.000, 1.000, 1.000), c=(250.000, 251.000, 252.000), d=(0.000, 0.683, 0.000)),
        CosineWavePalette(name="Palette 1", a=(0.332, 0.347, 0.404), b=(0.944, 0.346, 0.315), c=(0.368, 0.980, 1.422), d=(4.571, 2.412, 4.308)),
    ]


# Number of built-in palettes (user palettes start after this)
BUILTIN_PALETTE_COUNT = 43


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


def compute_palette_fingerprint(palette: CosineWavePalette) -> str:
    """Compute a content-based fingerprint for a palette.

    Uses the ABCD parameters (not name) to create a unique identifier.
    Two palettes with identical colors will have the same fingerprint.

    Args:
        palette: CosineWavePalette object

    Returns:
        16-character hex string (first 16 chars of SHA256)
    """
    # Round to 4 decimal places to avoid float precision issues
    normalized = {
        "a": [round(v, 4) for v in palette.a],
        "b": [round(v, 4) for v in palette.b],
        "c": [round(v, 4) for v in palette.c],
        "d": [round(v, 4) for v in palette.d],
    }
    json_str = json.dumps(normalized, sort_keys=True)
    return hashlib.sha256(json_str.encode()).hexdigest()[:16]


def compute_palette_fingerprint_from_dict(palette_dict: dict) -> str:
    """Compute fingerprint from a palette dictionary (JSON format).

    Args:
        palette_dict: Dict with a, b, c, d keys (from palettes.json)

    Returns:
        16-character hex string
    """
    normalized = {
        "a": [round(float(v), 4) for v in palette_dict.get("a", [0, 0, 0])],
        "b": [round(float(v), 4) for v in palette_dict.get("b", [0, 0, 0])],
        "c": [round(float(v), 4) for v in palette_dict.get("c", [0, 0, 0])],
        "d": [round(float(v), 4) for v in palette_dict.get("d", [0, 0, 0])],
    }
    json_str = json.dumps(normalized, sort_keys=True)
    return hashlib.sha256(json_str.encode()).hexdigest()[:16]


@dataclass
class PaletteReconciliationResult:
    """Result of reconciling palettes between local and hardware."""
    merged_palettes: List[CosineWavePalette]  # Final merged palette list
    index_remap: Dict[int, int]  # Map from hardware index → local index
    imported_count: int  # Number of new palettes added
    skipped_count: int  # Number of identical palettes skipped
    remapped_count: int  # Number of conflicts remapped to new indices


def reconcile_palettes(
    local_palettes: List[CosineWavePalette],
    hardware_palettes: List[dict],
    hardware_scene_palette_indices: set
) -> PaletteReconciliationResult:
    """Reconcile hardware palettes with local palettes.

    Strategy:
    - Palettes 0-11 are built-in defaults, assumed identical
    - For palettes 12+:
      - If fingerprint matches local → skip (use local index)
      - If index doesn't exist locally → import at same index
      - If index exists with different content → append and remap

    Args:
        local_palettes: Current local palette list
        hardware_palettes: List of palette dicts from hardware
        hardware_scene_palette_indices: Set of palette indices used by imported scenes

    Returns:
        PaletteReconciliationResult with merged palettes and remapping info
    """
    # Build fingerprint map for local palettes
    local_fingerprints: Dict[str, int] = {}
    for i, palette in enumerate(local_palettes):
        fp = compute_palette_fingerprint(palette)
        local_fingerprints[fp] = i

    # Start with copy of local palettes
    merged = list(local_palettes)

    index_remap: Dict[int, int] = {}
    imported_count = 0
    skipped_count = 0
    remapped_count = 0

    # Process hardware palettes that are actually used by scenes
    for hw_index in sorted(hardware_scene_palette_indices):
        # Skip built-in palettes - assumed identical
        if hw_index < BUILTIN_PALETTE_COUNT:
            index_remap[hw_index] = hw_index
            continue

        # Check if hardware has this palette defined
        if hw_index >= len(hardware_palettes):
            # Hardware scene references non-existent palette, map to 0
            print(f"Warning: Scene references palette {hw_index} but hardware only has {len(hardware_palettes)}")
            index_remap[hw_index] = 0
            continue

        hw_palette_dict = hardware_palettes[hw_index]
        hw_fingerprint = compute_palette_fingerprint_from_dict(hw_palette_dict)

        # Check if we already have this exact palette locally
        if hw_fingerprint in local_fingerprints:
            # Identical palette exists locally, remap to local index
            local_index = local_fingerprints[hw_fingerprint]
            index_remap[hw_index] = local_index
            if local_index != hw_index:
                remapped_count += 1
            else:
                skipped_count += 1
            continue

        # Check if local has a palette at this index
        if hw_index < len(merged):
            # Conflict: local has different palette at this index
            # Append hardware palette at end and remap
            new_index = len(merged)
            new_palette = CosineWavePalette(
                name=hw_palette_dict.get("name", f"Imported {hw_index}"),
                a=tuple(hw_palette_dict["a"]),
                b=tuple(hw_palette_dict["b"]),
                c=tuple(hw_palette_dict["c"]),
                d=tuple(hw_palette_dict["d"]),
            )
            merged.append(new_palette)
            local_fingerprints[hw_fingerprint] = new_index
            index_remap[hw_index] = new_index
            remapped_count += 1
            imported_count += 1
            print(f"Palette conflict at index {hw_index}: remapped to {new_index}")
        else:
            # No conflict: extend local list to include this palette
            # Fill gaps with defaults if needed
            while len(merged) < hw_index:
                gap_index = len(merged)
                merged.append(CosineWavePalette(
                    name=f"Palette {gap_index}",
                    a=(0.5, 0.5, 0.5),
                    b=(0.5, 0.5, 0.5),
                    c=(1.0, 1.0, 1.0),
                    d=(0.0, 0.0, 0.0),
                ))

            new_palette = CosineWavePalette(
                name=hw_palette_dict.get("name", f"Imported {hw_index}"),
                a=tuple(hw_palette_dict["a"]),
                b=tuple(hw_palette_dict["b"]),
                c=tuple(hw_palette_dict["c"]),
                d=tuple(hw_palette_dict["d"]),
            )
            merged.append(new_palette)
            local_fingerprints[hw_fingerprint] = hw_index
            index_remap[hw_index] = hw_index
            imported_count += 1

    return PaletteReconciliationResult(
        merged_palettes=merged,
        index_remap=index_remap,
        imported_count=imported_count,
        skipped_count=skipped_count,
        remapped_count=remapped_count,
    )


@dataclass
class PalettePushReconciliationResult:
    """Result of reconciling palettes for push to hardware."""
    merged_palettes: List[dict]  # Final palette list to push (dict format for JSON)
    index_remap: Dict[int, int]  # Map from local index → hardware index
    added_count: int  # Number of new palettes added to hardware
    skipped_count: int  # Number of identical palettes (no action needed)
    remapped_count: int  # Number of palettes mapped to different indices


def reconcile_palettes_for_push(
    local_palettes: List[CosineWavePalette],
    hardware_palettes: List[dict],
    scene_palette_indices: set
) -> PalettePushReconciliationResult:
    """Reconcile local palettes for non-destructive push to hardware.

    This is the reverse of reconcile_palettes() - prepares local palettes
    for pushing TO hardware without destroying existing hardware palettes.

    Strategy:
    - Palettes 0-11 are built-in defaults, assumed identical on both sides
    - For local palettes 12+ that are used by scenes:
      - If fingerprint matches hardware → skip (use hardware index)
      - If fingerprint NOT on hardware → append and remap
    - Hardware custom palettes (12+) not in local are preserved

    Args:
        local_palettes: Current local palette list (CosineWavePalette objects)
        hardware_palettes: List of palette dicts from hardware (or None for empty)
        scene_palette_indices: Set of palette indices used by scenes being pushed

    Returns:
        PalettePushReconciliationResult with merged palettes and remapping info
    """
    # Handle None/empty hardware palettes
    if not hardware_palettes:
        hardware_palettes = []

    # Build fingerprint map for hardware palettes
    hardware_fingerprints: Dict[str, int] = {}
    for i, palette_dict in enumerate(hardware_palettes):
        fp = compute_palette_fingerprint_from_dict(palette_dict)
        hardware_fingerprints[fp] = i

    # Start with copy of hardware palettes (preserve all existing)
    merged = list(hardware_palettes)

    # Ensure we have at least the built-in palettes
    while len(merged) < BUILTIN_PALETTE_COUNT:
        # Fill with defaults if hardware has fewer
        defaults = get_default_palettes()
        idx = len(merged)
        merged.append({
            "name": defaults[idx].name if idx < len(defaults) else f"Palette {idx}",
            "a": list(defaults[idx].a) if idx < len(defaults) else [0.5, 0.5, 0.5],
            "b": list(defaults[idx].b) if idx < len(defaults) else [0.5, 0.5, 0.5],
            "c": list(defaults[idx].c) if idx < len(defaults) else [1.0, 1.0, 1.0],
            "d": list(defaults[idx].d) if idx < len(defaults) else [0.0, 0.0, 0.0],
        })

    index_remap: Dict[int, int] = {}
    added_count = 0
    skipped_count = 0
    remapped_count = 0

    # Process local palettes that are used by scenes
    for local_index in sorted(scene_palette_indices):
        # Built-in palettes - assumed identical
        if local_index < BUILTIN_PALETTE_COUNT:
            index_remap[local_index] = local_index
            continue

        # Check if we have this palette locally
        if local_index >= len(local_palettes):
            # Scene references non-existent local palette, map to 0
            print(f"Warning: Scene references palette {local_index} but local only has {len(local_palettes)}")
            index_remap[local_index] = 0
            continue

        local_palette = local_palettes[local_index]
        local_fingerprint = compute_palette_fingerprint(local_palette)

        # Check if hardware already has this exact palette
        if local_fingerprint in hardware_fingerprints:
            # Identical palette exists on hardware, remap to hardware index
            hw_index = hardware_fingerprints[local_fingerprint]
            index_remap[local_index] = hw_index
            if hw_index != local_index:
                remapped_count += 1
                print(f"Palette {local_index} ('{local_palette.name}') → hardware index {hw_index}")
            else:
                skipped_count += 1
            continue

        # Palette not on hardware - append it
        new_index = len(merged)
        new_palette_dict = {
            "name": local_palette.name,
            "a": list(local_palette.a),
            "b": list(local_palette.b),
            "c": list(local_palette.c),
            "d": list(local_palette.d),
        }
        merged.append(new_palette_dict)
        hardware_fingerprints[local_fingerprint] = new_index
        index_remap[local_index] = new_index
        added_count += 1
        print(f"Palette {local_index} ('{local_palette.name}') → new hardware index {new_index}")

    return PalettePushReconciliationResult(
        merged_palettes=merged,
        index_remap=index_remap,
        added_count=added_count,
        skipped_count=skipped_count,
        remapped_count=remapped_count,
    )
