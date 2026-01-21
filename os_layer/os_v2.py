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

        # MIDI state (v2 API)
        self._midi_note_new: bool = False
        self._midi_note: int = 0
        self._midi_velocity: int = 0
        self._midi_ch: int = 0
        self._midi_clk: bool = False

        # Foot switch
        self._foot_pressed: bool = False
        self._foot_released: bool = False

    # MIDI properties (v2 API)
    @property
    def midi_note_new(self) -> bool:
        """True when a new MIDI note was received this frame."""
        return self._midi_note_new

    @midi_note_new.setter
    def midi_note_new(self, value: bool) -> None:
        self._midi_note_new = value

    @property
    def midi_note(self) -> int:
        """Last MIDI note number (0-127)."""
        return self._midi_note

    @midi_note.setter
    def midi_note(self, value: int) -> None:
        self._midi_note = value

    @property
    def midi_velocity(self) -> int:
        """Last MIDI note velocity (0-127)."""
        return self._midi_velocity

    @midi_velocity.setter
    def midi_velocity(self, value: int) -> None:
        self._midi_velocity = value

    @property
    def midi_ch(self) -> int:
        """MIDI channel (0-15)."""
        return self._midi_ch

    @midi_ch.setter
    def midi_ch(self, value: int) -> None:
        self._midi_ch = value

    @property
    def midi_clk(self) -> bool:
        """True when MIDI clock tick received."""
        return self._midi_clk

    @midi_clk.setter
    def midi_clk(self, value: bool) -> None:
        self._midi_clk = value

    @property
    def foot_pressed(self) -> bool:
        """True when foot switch pressed."""
        return self._foot_pressed

    @property
    def foot_released(self) -> bool:
        """True when foot switch released."""
        return self._foot_released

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

    def color_picker_bg(self, value: float) -> None:
        """Set background color for screen clear (v2 API).

        This sets the color used when auto_clear fills the screen.
        Modes call this to set a colored background.

        Args:
            value: Hue position (0.0 to 1.0)
        """
        h = value % 1.0
        r, g, b = colorsys.hsv_to_rgb(h, 0.8, 0.3)
        self._bg_color = (int(r * 255), int(g * 255), int(b * 255))

    @property
    def xres(self) -> int:
        """Screen width in pixels (v2 API)."""
        return self.SCREEN_WIDTH

    @property
    def yres(self) -> int:
        """Screen height in pixels (v2 API)."""
        return self.SCREEN_HEIGHT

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
