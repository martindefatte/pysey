"""EYESY OS v3.1 implementation.

This implements the Eyesy class API as used by OSv3 modes.
Features: stereo audio, trig property, auto_clear, palette-based color picker, color_picker_lfo.
"""
import colorsys
import math
from typing import List, Tuple, Optional
import numpy as np

from .base import EyesyOS


# Default color palettes matching EYESY v3
DEFAULT_PALETTES = [
    # Palette 0: Rainbow
    [(255, 0, 0), (255, 127, 0), (255, 255, 0), (0, 255, 0),
     (0, 0, 255), (75, 0, 130), (148, 0, 211)],
    # Palette 1: Warm
    [(255, 0, 0), (255, 69, 0), (255, 140, 0), (255, 165, 0),
     (255, 215, 0), (255, 255, 0), (255, 250, 205)],
    # Palette 2: Cool
    [(0, 0, 128), (0, 0, 255), (0, 128, 255), (0, 255, 255),
     (0, 255, 128), (0, 128, 128), (0, 64, 128)],
    # Palette 3: Earth
    [(101, 67, 33), (139, 90, 43), (160, 82, 45), (210, 180, 140),
     (139, 119, 101), (85, 107, 47), (34, 139, 34)],
    # Palette 4: Neon
    [(255, 0, 255), (0, 255, 255), (255, 255, 0), (0, 255, 0),
     (255, 0, 128), (128, 0, 255), (255, 128, 0)],
    # Palette 5: Grayscale
    [(0, 0, 0), (42, 42, 42), (85, 85, 85), (128, 128, 128),
     (170, 170, 170), (213, 213, 213), (255, 255, 255)],
    # Palette 6: Pastel
    [(255, 182, 193), (255, 218, 185), (255, 255, 186), (186, 255, 201),
     (186, 225, 255), (218, 186, 255), (255, 186, 243)],
    # Palette 7: Cyberpunk
    [(0, 0, 0), (255, 0, 128), (0, 255, 255), (255, 255, 0),
     (128, 0, 255), (0, 255, 0), (255, 0, 255)],
]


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

        # Color palettes
        self._palettes: List[List[Tuple[int, int, int]]] = DEFAULT_PALETTES.copy()
        self._palette_index: int = 0

        # MIDI clock
        self._midi_clk: int = 0

        # Knob sequencer (v3 feature)
        self._knob_seq: List[List[float]] = [[0.5] * 16 for _ in range(5)]
        self._seq_step: int = 0

        # LFO state for color_picker_lfo
        self._lfo_phase: float = 0.0

    @property
    def audio_in(self) -> np.ndarray:
        """Left channel audio input buffer (100 samples)."""
        return self._audio_in

    @property
    def audio_in_r(self) -> np.ndarray:
        """Right channel audio input buffer (100 samples, v3 only)."""
        return self._audio_in_r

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
        """Get a color from the current palette.

        Args:
            value: Position in palette (0.0 to 1.0), wraps around
            palette: Optional palette index override

        Returns:
            RGB tuple
        """
        pal_idx = palette if palette is not None else self._palette_index
        pal = self._palettes[pal_idx % len(self._palettes)]

        # Map value to palette with interpolation
        value = value % 1.0
        pos = value * (len(pal) - 1)
        idx = int(pos)
        frac = pos - idx

        if idx >= len(pal) - 1:
            return pal[-1]

        # Interpolate between adjacent colors
        c1 = pal[idx]
        c2 = pal[idx + 1]
        r = int(c1[0] + (c2[0] - c1[0]) * frac)
        g = int(c1[1] + (c2[1] - c1[1]) * frac)
        b = int(c1[2] + (c2[2] - c1[2]) * frac)
        return (r, g, b)

    def color_picker_lfo(self, speed: float = 1.0, palette: Optional[int] = None) -> Tuple[int, int, int]:
        """Get a color that cycles through the palette over time.

        Args:
            speed: LFO speed multiplier
            palette: Optional palette index override

        Returns:
            RGB tuple
        """
        self._lfo_phase = (self._lfo_phase + speed * 0.01) % 1.0
        return self.color_picker(self._lfo_phase, palette)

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
    def palette(self) -> int:
        """Current palette index."""
        return self._palette_index

    @palette.setter
    def palette(self, value: int) -> None:
        self._palette_index = value % len(self._palettes)

    @property
    def palettes(self) -> List[List[Tuple[int, int, int]]]:
        """All available palettes."""
        return self._palettes

    @property
    def midi_clk(self) -> int:
        """MIDI clock tick count."""
        return self._midi_clk

    @midi_clk.setter
    def midi_clk(self, value: int) -> None:
        self._midi_clk = value

    def midi_clk_tick(self) -> None:
        """Increment MIDI clock."""
        self._midi_clk += 1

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

    # v2-compatible APIs (official v3 modes use these)
    @property
    def xres(self) -> int:
        """Screen width in pixels."""
        return self.SCREEN_WIDTH

    @property
    def yres(self) -> int:
        """Screen height in pixels."""
        return self.SCREEN_HEIGHT

    @property
    def mode_root(self) -> str:
        """Root path of current mode (for loading assets)."""
        return self._mode_root

    @mode_root.setter
    def mode_root(self, value: str) -> None:
        self._mode_root = value

    def color_picker_bg(self, value: float) -> None:
        """Set background color for screen clear (v2-compatible API).

        Args:
            value: Hue position (0.0 to 1.0)
        """
        h = value % 1.0
        r, g, b = colorsys.hsv_to_rgb(h, 0.8, 0.3)
        self._bg_color = (int(r * 255), int(g * 255), int(b * 255))

    @property
    def os_name(self) -> str:
        return "EYESY"

    @property
    def os_version(self) -> str:
        return "v3.1"
