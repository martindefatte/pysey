"""Custom OS implementation - template for future development.

This provides a hybrid OS that can be configured with features from both
v2 and v3, plus additional custom features.

TODO: Future features to implement:
- Selectable v2/v3 color picker behavior
- Mono/stereo audio toggle
- FFT spectrum analysis
- Custom trigger sources (beat detection, onset detection)
- Knob smoothing/acceleration curves
- Scene morphing between presets
"""
import colorsys
from typing import Tuple, Optional, List
import numpy as np

from .base import EyesyOS
from .os_v3 import DEFAULT_PALETTES


class CustomOS(EyesyOS):
    """Custom hybrid OS implementation.

    Combines features from v2 and v3 with additional capabilities.
    This is a stub for future development.
    """

    def __init__(self):
        super().__init__()

        # Stereo audio support (configurable)
        self._audio_in_r: np.ndarray = np.zeros(100, dtype=np.float32)
        self._stereo_mode: bool = True

        # Trigger
        self._trig: bool = False

        # Color system - hybrid
        self._color_mode: str = "palette"  # "palette" or "hsv"
        self._palettes: List[List[Tuple[int, int, int]]] = DEFAULT_PALETTES.copy()
        self._palette_index: int = 0

        # TODO: FFT analysis
        self._fft_enabled: bool = False
        self._fft_bins: Optional[np.ndarray] = None

        # TODO: Beat detection
        self._beat_detected: bool = False
        self._bpm: float = 0.0

        # TODO: Knob smoothing
        self._knob_smoothing: float = 0.0  # 0 = instant, 1 = very smooth

    @property
    def audio_in(self) -> np.ndarray:
        """Left channel audio input buffer (100 samples)."""
        return self._audio_in

    @property
    def audio_in_r(self) -> np.ndarray:
        """Right channel audio input buffer (100 samples)."""
        return self._audio_in_r

    def update_audio(self, samples: np.ndarray) -> None:
        """Update audio buffers with new samples."""
        if samples.ndim == 1:
            if len(samples) >= 100:
                self._audio_in[:] = samples[:100]
                if self._stereo_mode:
                    self._audio_in_r[:] = samples[:100]
            else:
                self._audio_in[:len(samples)] = samples
                if self._stereo_mode:
                    self._audio_in_r[:len(samples)] = samples
        elif samples.ndim == 2 and samples.shape[1] >= 2:
            if samples.shape[0] >= 100:
                self._audio_in[:] = samples[:100, 0]
                if self._stereo_mode:
                    self._audio_in_r[:] = samples[:100, 1]
                else:
                    # Mix to mono
                    self._audio_in[:] = (samples[:100, 0] + samples[:100, 1]) / 2
            else:
                n = samples.shape[0]
                self._audio_in[:n] = samples[:, 0]
                if self._stereo_mode:
                    self._audio_in_r[:n] = samples[:, 1]

        # TODO: Run FFT analysis if enabled
        # TODO: Run beat detection

    @property
    def trig(self) -> bool:
        """Trigger state."""
        return self._trig

    @trig.setter
    def trig(self, value: bool) -> None:
        self._trig = value

    # v2 compatibility
    @property
    def audio_trig(self) -> bool:
        return self._trig

    @audio_trig.setter
    def audio_trig(self, value: bool) -> None:
        self._trig = value

    @property
    def trigger(self) -> bool:
        return self._trig

    @trigger.setter
    def trigger(self, value: bool) -> None:
        self._trig = value

    def color_picker(self, value: float, palette: Optional[int] = None) -> Tuple[int, int, int]:
        """Hybrid color picker supporting both modes."""
        if self._color_mode == "hsv":
            # v2-style HSV
            h = value % 1.0
            r, g, b = colorsys.hsv_to_rgb(h, 1.0, 1.0)
            return (int(r * 255), int(g * 255), int(b * 255))
        else:
            # v3-style palette
            pal_idx = palette if palette is not None else self._palette_index
            pal = self._palettes[pal_idx % len(self._palettes)]
            value = value % 1.0
            pos = value * (len(pal) - 1)
            idx = int(pos)
            frac = pos - idx
            if idx >= len(pal) - 1:
                return pal[-1]
            c1 = pal[idx]
            c2 = pal[idx + 1]
            r = int(c1[0] + (c2[0] - c1[0]) * frac)
            g = int(c1[1] + (c2[1] - c1[1]) * frac)
            b = int(c1[2] + (c2[2] - c1[2]) * frac)
            return (r, g, b)

    @property
    def color_mode(self) -> str:
        """Color picker mode: 'palette' or 'hsv'."""
        return self._color_mode

    @color_mode.setter
    def color_mode(self, value: str) -> None:
        if value in ("palette", "hsv"):
            self._color_mode = value

    @property
    def stereo_mode(self) -> bool:
        """Whether stereo audio is enabled."""
        return self._stereo_mode

    @stereo_mode.setter
    def stereo_mode(self, value: bool) -> None:
        self._stereo_mode = value

    # TODO: FFT properties
    @property
    def fft_bins(self) -> Optional[np.ndarray]:
        """FFT frequency bins (if enabled)."""
        return self._fft_bins

    # TODO: Beat detection properties
    @property
    def beat(self) -> bool:
        """True when beat is detected."""
        return self._beat_detected

    @property
    def bpm(self) -> float:
        """Detected BPM."""
        return self._bpm

    def post_draw(self) -> None:
        """Called after mode's draw function."""
        super().post_draw()
        self._trig = False
        self._beat_detected = False

    @property
    def os_name(self) -> str:
        return "Custom"

    @property
    def os_version(self) -> str:
        return "v1.0"
