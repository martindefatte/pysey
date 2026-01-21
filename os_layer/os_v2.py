"""EYESY OS v2.1 (ETC) implementation.

This implements the ETC class API as used by OSv2/pygame modes.
Features: mono audio, audio_trig property, simple HSV color_picker.
"""
import colorsys
from typing import Tuple
import numpy as np

from .base import EyesyOS


class ETC(EyesyOS):
    """EYESY OS v2.1 (ETC) implementation.

    This is the mode API class for v2/pygame modes.
    Variable name in modes: typically 'etc'
    """

    def __init__(self):
        super().__init__()

        # v2 uses audio_trig instead of trig
        self._audio_trig: bool = False

        # v2 doesn't have auto_clear as a property - it's toggled externally
        self._auto_clear = True

        # Persist mode toggle (external control in v2)
        self._persist: bool = False

        # Mode info (v2 stores this)
        self._mode_name: str = ""
        self._mode_root: str = ""

    @property
    def audio_in(self) -> np.ndarray:
        """Mono audio input buffer (100 samples)."""
        return self._audio_in

    def update_audio(self, samples: np.ndarray) -> None:
        """Update audio buffer with new samples.

        Args:
            samples: Audio samples, shape (n,) for mono or (n, 2) for stereo.
                     Stereo is mixed to mono for v2.
        """
        if samples.ndim == 1:
            # Mono input
            if len(samples) >= 100:
                self._audio_in[:] = samples[:100]
            else:
                self._audio_in[:len(samples)] = samples
        elif samples.ndim == 2:
            # Stereo input - mix to mono
            mono = samples.mean(axis=1)
            if len(mono) >= 100:
                self._audio_in[:] = mono[:100]
            else:
                self._audio_in[:len(mono)] = mono

    @property
    def audio_trig(self) -> bool:
        """Audio trigger state (v2 API)."""
        return self._audio_trig

    @audio_trig.setter
    def audio_trig(self, value: bool) -> None:
        self._audio_trig = value

    @property
    def trigger(self) -> bool:
        """Trigger state (compatibility with base class)."""
        return self._audio_trig

    @trigger.setter
    def trigger(self, value: bool) -> None:
        self._audio_trig = value

    def color_picker(self, value: float) -> Tuple[int, int, int]:
        """Simple HSV-based color picker (v2 style).

        Maps a 0-1 value to hue, with full saturation and value.

        Args:
            value: Hue position (0.0 to 1.0)

        Returns:
            RGB tuple
        """
        # v2's simple color picker just maps value to hue
        h = value % 1.0
        r, g, b = colorsys.hsv_to_rgb(h, 1.0, 1.0)
        return (int(r * 255), int(g * 255), int(b * 255))

    def color_picker_bg(self, value: float) -> Tuple[int, int, int]:
        """Background color picker - darker version.

        Args:
            value: Hue position (0.0 to 1.0)

        Returns:
            RGB tuple
        """
        h = value % 1.0
        r, g, b = colorsys.hsv_to_rgb(h, 0.8, 0.3)
        return (int(r * 255), int(g * 255), int(b * 255))

    @property
    def persist(self) -> bool:
        """Whether to persist previous frame (v2's external toggle)."""
        return self._persist

    @persist.setter
    def persist(self, value: bool) -> None:
        self._persist = value
        # Persist and auto_clear are inverse
        self._auto_clear = not value

    @property
    def mode_name(self) -> str:
        """Current mode name."""
        return self._mode_name

    @mode_name.setter
    def mode_name(self, value: str) -> None:
        self._mode_name = value

    @property
    def mode_root(self) -> str:
        """Root path of current mode."""
        return self._mode_root

    @mode_root.setter
    def mode_root(self, value: str) -> None:
        self._mode_root = value

    def post_draw(self) -> None:
        """Called after mode's draw function."""
        super().post_draw()
        self._audio_trig = False

    @property
    def os_name(self) -> str:
        return "ETC"

    @property
    def os_version(self) -> str:
        return "v2.1"
