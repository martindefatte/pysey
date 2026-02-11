"""EYESY OS v3.1 implementation.

This implements the Eyesy class API as used by OSv3 modes.
Features: stereo audio, trig property, auto_clear, cosine palette color picker, color_picker_lfo.
"""
import colorsys
import math
import random
from pathlib import Path
from typing import List, Tuple, Optional
import numpy as np

from .base import EyesyOS

# Import palette_loader directly to avoid circular import through core/__init__.py
import importlib.util
import os as _os
_spec = importlib.util.spec_from_file_location(
    "palette_loader",
    _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "core", "palette_loader.py")
)
_palette_loader = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_palette_loader)
CosineWavePalette = _palette_loader.CosineWavePalette
cosine_color = _palette_loader.cosine_color
get_default_palettes = _palette_loader.get_default_palettes
load_palettes = _palette_loader.load_palettes


class Eyesy(EyesyOS):
    """EYESY OS v3.1 implementation.

    This is the primary mode API class for v3 modes.
    Variable name in modes: typically 'eyesy'
    """

    def __init__(self):
        super().__init__()

        # Stereo audio - v3 specific
        self._audio_in_r: np.ndarray = np.zeros(100, dtype=np.float32)

        # Trigger (v3 uses 'trig' instead of 'audio_trig')
        self._trig: bool = False

        # Mode info (for loading assets from mode folder)
        self._mode_root: str = ""

        # Color palettes (cosine wave format)
        self._palettes: List[CosineWavePalette] = get_default_palettes()
        self._fg_palette_index: int = 0  # Foreground palette (knob 4)
        self._bg_palette_index: int = 0  # Background palette (knob 5)

        # MIDI clock and notes
        self._midi_clk: int = 0
        self._midi_notes: list = [False] * 128

        # Audio peaks
        self._audio_peak: float = 0.0
        self._audio_peak_r: float = 0.0

        # Screenshot surface
        self._lastgrab = None  # pygame.Surface or None

        # Knob sequencer (v3 feature)
        self._knob_seq: List[List[float]] = [[0.5] * 16 for _ in range(5)]
        self._seq_step: int = 0

        # LFO state for color_picker_lfo (v3 hardware behavior)
        self._color_lfo_index: float = 0.0
        self._color_lfo_inc: float = 0.0

    @property
    def audio_in(self) -> list:
        """Left channel audio input buffer (100 samples).

        Returns a Python list of floats to match real EYESY v3 hardware.
        On hardware, audio_in is a Python list from ctypes shared memory.
        numpy.float32 values are rejected by pygame 2.6+ draw functions.
        """
        return self._audio_in.tolist()

    @property
    def audio_in_r(self) -> list:
        """Right channel audio input buffer (100 samples, v3 only).

        Returns a Python list of floats to match real EYESY v3 hardware.
        """
        return self._audio_in_r.tolist()

    def update_audio(self, samples: np.ndarray) -> None:
        """Update audio buffers with new samples.

        Args:
            samples: Audio samples, shape (n,) for mono or (n, 2) for stereo
        """
        if samples.ndim == 1:
            # Mono input - copy to both channels
            if len(samples) >= 100:
                self._audio_in[:] = samples[:100]
                self._audio_in_r[:] = samples[:100]
            else:
                self._audio_in[:len(samples)] = samples
                self._audio_in_r[:len(samples)] = samples
        elif samples.ndim == 2 and samples.shape[1] >= 2:
            # Stereo input
            if samples.shape[0] >= 100:
                self._audio_in[:] = samples[:100, 0]
                self._audio_in_r[:] = samples[:100, 1]
            else:
                n = samples.shape[0]
                self._audio_in[:n] = samples[:, 0]
                self._audio_in_r[:n] = samples[:, 1]

        # Compute peak amplitudes (v3 audio is float -1 to 1)
        self._audio_peak = float(min(1.0, np.abs(self._audio_in).max()))
        self._audio_peak_r = float(min(1.0, np.abs(self._audio_in_r).max()))

    @property
    def audio_peak(self) -> float:
        """Peak amplitude of left channel (0.0-1.0)."""
        return self._audio_peak

    @property
    def audio_peak_r(self) -> float:
        """Peak amplitude of right channel (0.0-1.0)."""
        return self._audio_peak_r

    @property
    def trig(self) -> bool:
        """Trigger state (v3 API)."""
        return self._trig

    @trig.setter
    def trig(self, value: bool) -> None:
        self._trig = value

    @property
    def trigger(self) -> bool:
        """Trigger state (compatibility with base class)."""
        return self._trig

    @trigger.setter
    def trigger(self, value: bool) -> None:
        self._trig = value

    def color_picker(self, value: float, palette: Optional[int] = None) -> Tuple[int, int, int]:
        """Get a color from the foreground palette using cosine wave interpolation.

        Args:
            value: Position in palette (0.0 to 1.0)
            palette: Optional palette index override (uses fg_palette if None)

        Returns:
            RGB tuple (0-255 each)
        """
        pal_idx = palette if palette is not None else self._fg_palette_index
        pal_idx = pal_idx % len(self._palettes)

        # Palette 0 ("Original") uses legacy v2-style algorithm
        if pal_idx == 0:
            return self._color_picker_original(value)

        # All other palettes use cosine wave interpolation
        return cosine_color(value % 1.0, self._palettes[pal_idx])

    def _color_picker_original(self, value: float) -> Tuple[int, int, int]:
        """Legacy v2-style color picker algorithm (for palette 0).

        This matches the original EYESY v2.3 color_picker behavior:
        - 0.00-0.02: Random black/white
        - 0.02-0.04: Random greys
        - 0.04-0.16: Discrete grey steps
        - 0.16-0.96: Sine-wave rainbow
        - 0.96-0.98: Full random colors
        - 0.98-1.00: Random primary colors

        Args:
            value: Position (0.0 to 1.0)

        Returns:
            RGB tuple
        """
        c = float(value) % 1.0

        # 0.00-0.02: Random black or white
        color = (random.randrange(0, 2) * 255,) * 3

        # 0.02-0.04: Random grey
        if c > 0.02:
            rando = random.randrange(0, 255)
            color = (rando, rando, rando)

        # 0.04-0.16: Discrete grey steps
        if c > 0.04:
            color = (50, 50, 50)
        if c > 0.06:
            color = (100, 100, 100)
        if c > 0.08:
            color = (150, 150, 150)
        if c > 0.10:
            color = (150, 150, 150)
        if c > 0.12:
            color = (200, 200, 200)
        if c > 0.14:
            color = (250, 250, 250)

        # 0.16-0.96: Sine-wave rainbow
        if c > 0.16:
            r = math.sin(c * 2 * math.pi) * 0.5 + 0.5
            g = math.sin(c * 4 * math.pi) * 0.5 + 0.5
            b = math.sin(c * 8 * math.pi) * 0.5 + 0.5
            color = (int(r * 255), int(g * 255), int(b * 255))

        # 0.96-0.98: Full random RGB
        if c > 0.96:
            color = (
                random.randrange(0, 255),
                random.randrange(0, 255),
                random.randrange(0, 255)
            )

        # 0.98-1.00: Random primary colors (0 or 255 per channel)
        if c > 0.98:
            r = random.randrange(0, 2) * 255
            g = random.randrange(0, 2) * 255
            b = random.randrange(0, 2) * 255
            color = (r, g, b)

        return color

    def color_picker_lfo(self, knob_val: float, inc_amt: float = 0.1) -> Tuple[int, int, int]:
        """Get an animated color that sweeps through the palette using an LFO.

        This matches EYESY v3.1 hardware behavior:
        - Knob 0.0-0.5: Static color selection (lower half selects hue)
        - Knob 0.5-1.0: LFO animation (upper half controls sweep speed)

        The LFO sweeps up through the palette (0→1), then back down (1→0),
        creating a continuous up-down motion.

        Args:
            knob_val: Knob value (0.0 to 1.0), typically from knob 4
            inc_amt: LFO rate multiplier (default 0.1)

        Returns:
            RGB tuple
        """
        if knob_val <= 0.5:
            # Lower half: static color selection
            # Map 0.0-0.5 to full palette range 0.0-1.0
            return self.color_picker((knob_val * 2) % 1.0)
        else:
            # Upper half: LFO animation
            # Calculate increment based on knob position
            self._color_lfo_inc = (knob_val - 0.5) * 2 * inc_amt

            # Advance LFO index (0 to 2 range for up-down sweep)
            self._color_lfo_index = (self._color_lfo_index + self._color_lfo_inc) % 2.0

            # Convert to palette position (0→1→0 sweep)
            if self._color_lfo_index <= 1.0:
                # Ramping up: 0 to 1
                return self.color_picker(self._color_lfo_index)
            else:
                # Ramping down: 1 to 0
                return self.color_picker(2.0 - self._color_lfo_index)

    def hsv_to_rgb(self, h: float, s: float, v: float) -> Tuple[int, int, int]:
        """Convert HSV to RGB (utility method).

        Args:
            h: Hue (0.0 to 1.0)
            s: Saturation (0.0 to 1.0)
            v: Value (0.0 to 1.0)

        Returns:
            RGB tuple (0-255 each)
        """
        r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
        return (int(r * 255), int(g * 255), int(b * 255))

    @property
    def fg_palette(self) -> int:
        """Current foreground palette index."""
        return self._fg_palette_index

    @fg_palette.setter
    def fg_palette(self, value: int) -> None:
        self._fg_palette_index = value % len(self._palettes)

    @property
    def bg_palette(self) -> int:
        """Current background palette index."""
        return self._bg_palette_index

    @bg_palette.setter
    def bg_palette(self, value: int) -> None:
        self._bg_palette_index = value % len(self._palettes)

    @property
    def palette(self) -> int:
        """Current foreground palette index (alias for fg_palette)."""
        return self._fg_palette_index

    @palette.setter
    def palette(self, value: int) -> None:
        self._fg_palette_index = value % len(self._palettes)

    @property
    def palettes(self) -> List[CosineWavePalette]:
        """All available palettes."""
        return self._palettes

    @property
    def palette_count(self) -> int:
        """Number of available palettes."""
        return len(self._palettes)

    def get_palette_name(self, index: int) -> str:
        """Get the name of a palette by index."""
        idx = index % len(self._palettes)
        return self._palettes[idx].name

    @property
    def midi_clk(self) -> int:
        """MIDI clock tick count."""
        return self._midi_clk

    @midi_clk.setter
    def midi_clk(self, value: int) -> None:
        self._midi_clk = value

    def midi_clk_tick(self) -> None:
        """Increment MIDI clock (wraps 1-24 per quarter note)."""
        self._midi_clk = (self._midi_clk % 24) + 1

    @property
    def midi_notes(self) -> list:
        """MIDI note states (128 bools, True if note held)."""
        return self._midi_notes

    @property
    def lastgrab(self):
        """Last screenshot surface (1280x720), or None."""
        return self._lastgrab

    def set_lastgrab(self, surface) -> None:
        """Store screenshot surface."""
        self._lastgrab = surface.copy()

    @property
    def knob_seq(self) -> List[List[float]]:
        """Knob sequencer data (5 knobs x 16 steps)."""
        return self._knob_seq

    @property
    def seq_step(self) -> int:
        """Current sequencer step."""
        return self._seq_step

    @seq_step.setter
    def seq_step(self, value: int) -> None:
        self._seq_step = value % 16

    def post_draw(self) -> None:
        """Called after mode's draw function."""
        super().post_draw()
        self._trig = False

    # xres/yres inherited from base class

    @property
    def mode_root(self) -> str:
        """Root path of current mode (for loading assets)."""
        return self._mode_root

    @mode_root.setter
    def mode_root(self, value: str) -> None:
        self._mode_root = value

    def color_picker_bg(self, value: float) -> Tuple[int, int, int]:
        """Get background color from the background palette.

        Uses the same cosine wave interpolation as color_picker(),
        but with the background palette index.

        Args:
            value: Position in palette (0.0 to 1.0)

        Returns:
            RGB tuple (also sets self._bg_color)
        """
        pal_idx = self._bg_palette_index % len(self._palettes)

        # Palette 0 uses legacy algorithm (darker background variant)
        if pal_idx == 0:
            color = self._color_picker_bg_original(value)
        else:
            color = cosine_color(value % 1.0, self._palettes[pal_idx])

        self._bg_color = color
        return color

    def _color_picker_bg_original(self, value: float) -> Tuple[int, int, int]:
        """Original EYESY background color picker (for palette 0).

        Uses the cosine-wave formula from C&G hardware
        (EYESY_OS/engines/python/eyesy.py). Produces black at 0.0,
        white at 1.0, with colorful sweep in between.

        Args:
            value: Knob position (0.0 to 1.0)

        Returns:
            RGB tuple
        """
        c = float(value)
        r = (1 - (math.cos(c * 3 * math.pi) * .5 + .5)) * c
        g = (1 - (math.cos(c * 7 * math.pi) * .5 + .5)) * c
        b = (1 - (math.cos(c * 11 * math.pi) * .5 + .5)) * c
        return (int(r * 255), int(g * 255), int(b * 255))

    def cycle_fg_palette(self, direction: int = 1) -> int:
        """Cycle the foreground palette index.

        Args:
            direction: 1 for next, -1 for previous

        Returns:
            New palette index
        """
        self._fg_palette_index = (self._fg_palette_index + direction) % len(self._palettes)
        return self._fg_palette_index

    def cycle_bg_palette(self, direction: int = 1) -> int:
        """Cycle the background palette index.

        Args:
            direction: 1 for next, -1 for previous

        Returns:
            New palette index
        """
        self._bg_palette_index = (self._bg_palette_index + direction) % len(self._palettes)
        return self._bg_palette_index

    def load_palettes_from_path(self, system_path: Path) -> bool:
        """Load palettes from a System folder.

        Args:
            system_path: Path to System folder containing palettes.json

        Returns:
            True if palettes were loaded, False if using defaults
        """
        loaded = load_palettes(system_path)
        if loaded:
            self._palettes = loaded
            # Reset indices if they're now out of bounds
            self._fg_palette_index = self._fg_palette_index % len(self._palettes)
            self._bg_palette_index = self._bg_palette_index % len(self._palettes)
            return True
        return False

    @property
    def os_name(self) -> str:
        return "EYESY"

    @property
    def os_version(self) -> str:
        return "v3.1"
