"""EYESY OS v2.3 (ETC) implementation.

This implements the ETC class API as used by OSv2/pygame modes.
Features: mono audio, audio_trig property, hardware-matching color pickers.
"""
import math
from typing import Tuple, List
import numpy as np

from .base import EyesyOS


class ETC(EyesyOS):
    """EYESY OS v2.3 (ETC) implementation.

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
        self._mode: str = ""  # Current mode folder name (for meta-modes)
        self._mode_names: List[str] = []  # All mode folder names
        self._modes_path: str = ""  # Base path to modes directory

        # Note: _xres/_yres are initialized by base class __init__

        # MIDI state (v2 API)
        self._midi_note_new: bool = False
        self._midi_note: int = 0
        self._midi_velocity: int = 0
        self._midi_ch: int = 0
        self._midi_clk: int = 0
        self._midi_notes: list = [False] * 128

        # Audio peak
        self._audio_peak: float = 0.0

        # Screenshot surfaces
        self._lastgrab = None        # pygame.Surface or None
        self._lastgrab_thumb = None  # pygame.Surface or None (128x72)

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
    def midi_clk(self) -> int:
        """MIDI clock tick count (1-24 per quarter note)."""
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
    def foot_pressed(self) -> bool:
        """True when foot switch pressed."""
        return self._foot_pressed

    @property
    def foot_released(self) -> bool:
        """True when foot switch released."""
        return self._foot_released

    @property
    def audio_in(self) -> list:
        """Mono audio input buffer (100 samples).

        Returns a Python list of floats (int16-scaled, -32768 to 32767) to match
        real EYESY hardware. On hardware, audio_in is a Python list populated from
        ctypes c_float shared memory. Returning a list (not numpy array) ensures
        arithmetic produces Python floats, which pygame.draw accepts as coordinates.
        numpy.float32 values are rejected by pygame 2.6+ draw functions.
        """
        return self._audio_in.tolist()

    @property
    def audio_peak(self) -> float:
        """Peak amplitude of current audio buffer (0.0-1.0)."""
        return self._audio_peak

    @property
    def lastgrab(self):
        """Last screenshot surface (1280x720), or None."""
        return self._lastgrab

    @property
    def lastgrab_thumb(self):
        """Last screenshot thumbnail (128x72), or None."""
        return self._lastgrab_thumb

    def set_lastgrab(self, surface) -> None:
        """Store screenshot surface and create thumbnail."""
        import pygame
        self._lastgrab = surface.copy()
        self._lastgrab_thumb = pygame.transform.smoothscale(surface, (128, 72))

    def update_audio(self, samples: np.ndarray) -> None:
        """Update audio buffer with new samples.

        Args:
            samples: Audio samples, shape (n,) for mono or (n, 2) for stereo.
                     Input is normalized floats (-1 to 1), converted to int16 scale
                     to match real EYESY hardware behavior.
                     Stereo is mixed to mono for v2.
        """
        # Convert to mono if stereo
        if samples.ndim == 2:
            mono = samples.mean(axis=1)
        else:
            mono = samples

        # Scale from normalized float (-1 to 1) to int16 scale (-32768 to 32767)
        # This matches real EYESY hardware which provides int16-scaled values
        INT16_SCALE = 32767.0
        scaled = mono * INT16_SCALE

        if len(scaled) >= 100:
            self._audio_in[:] = scaled[:100]
        else:
            self._audio_in[:len(scaled)] = scaled

        # Compute peak amplitude (normalize int16 to 0.0-1.0)
        self._audio_peak = float(min(1.0, np.abs(self._audio_in).max() / 32767.0))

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

    def color_picker(self, value: float = None) -> Tuple[int, int, int]:
        """Color picker matching real EYESY v2.3 hardware behavior.

        The color picker has multiple stages based on the input value:
        - 0.00-0.02: Random black or white
        - 0.02-0.04: Random greys
        - 0.04-0.16: Specific grey steps
        - 0.16-0.96: Sine-wave rainbow colors
        - 0.96-0.98: Full random colors
        - 0.98-1.00: Random primary colors

        Args:
            value: Color position (0.0 to 1.0). Defaults to knob4 if not provided.

        Returns:
            RGB tuple
        """
        import random
        import math

        # Default to knob4 if no value provided (some Patchstorage modes call color_picker())
        if value is None:
            value = self._knob4
        c = float(value)

        # All the way down: random black/white
        rando = random.randrange(0, 2)
        color = (rando * 255, rando * 255, rando * 255)

        # Random greys
        if c > 0.02:
            rando = random.randrange(0, 255)
            color = (rando, rando, rando)

        # Grey 1
        if c > 0.04:
            color = (50, 50, 50)

        # Grey 2
        if c > 0.06:
            color = (100, 100, 100)

        # Grey 3
        if c > 0.08:
            color = (150, 150, 150)

        # Grey 4
        if c > 0.10:
            color = (150, 150, 150)

        # Grey 5
        if c > 0.12:
            color = (200, 200, 200)

        # White
        if c > 0.14:
            color = (250, 250, 250)

        # Sine-wave rainbow colors
        if c > 0.16:
            r = math.sin(c * 2 * math.pi) * 0.5 + 0.5
            g = math.sin(c * 4 * math.pi) * 0.5 + 0.5
            b = math.sin(c * 8 * math.pi) * 0.5 + 0.5
            color = (int(r * 255), int(g * 255), int(b * 255))

        # Full random colors
        if c > 0.96:
            color = (random.randrange(0, 255), random.randrange(0, 255), random.randrange(0, 255))

        # Random primary colors
        if c > 0.98:
            r = random.randrange(0, 2) * 255
            g = random.randrange(0, 2) * 255
            b = random.randrange(0, 2) * 255
            color = (r, g, b)

        return color

    def color_picker_bg(self, value: float) -> None:
        """Set background color for screen clear (v2 API).

        This sets the color used when auto_clear fills the screen.
        Modes call this to set a colored background.

        Uses the original EYESY cosine-wave formula from C&G hardware
        (ETC_Mother/etc_system.py). Produces black at 0.0, white at 1.0,
        with colorful sweep in between.

        Args:
            value: Knob position (0.0 to 1.0)
        """
        c = float(value)
        r = (1 - (math.cos(c * 3 * math.pi) * .5 + .5)) * c
        g = (1 - (math.cos(c * 7 * math.pi) * .5 + .5)) * c
        b = (1 - (math.cos(c * 11 * math.pi) * .5 + .5)) * c
        self._bg_color = (int(r * 255), int(g * 255), int(b * 255))

    # xres/yres inherited from base class (settable for meta-modes)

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
        import os
        # If the path doesn't exist, try to find the correct path
        # This handles meta-modes like Randomizer that construct paths
        # assuming all modes are in MODES_PATH, but some may be in Custom/
        if value and not os.path.isdir(value.rstrip('/')):
            # Extract mode name from path (last component)
            mode_name = value.rstrip('/').split('/')[-1]
            # Try to look up the correct path
            if hasattr(self, '_mode_path_lookup') and self._mode_path_lookup:
                correct_path = self._mode_path_lookup(mode_name)
                if correct_path:
                    value = correct_path + '/' if not correct_path.endswith('/') else correct_path
        self._mode_root = value

    @property
    def mode(self) -> str:
        """Current mode folder name (for meta-modes like Randomizer)."""
        return self._mode

    @mode.setter
    def mode(self, value: str) -> None:
        self._mode = value

    @property
    def mode_names(self) -> List[str]:
        """List of all mode folder names (for meta-modes)."""
        return self._mode_names

    @mode_names.setter
    def mode_names(self, value: List[str]) -> None:
        self._mode_names = value

    @property
    def MODES_PATH(self) -> str:
        """Base path to modes directory with trailing slash."""
        return self._modes_path

    @MODES_PATH.setter
    def MODES_PATH(self, value: str) -> None:
        self._modes_path = value

    def get_mode_root(self, mode_name: str) -> str:
        """Get the root path for a mode by name.

        This is used by meta-modes like Randomizer to find the correct
        path for nested modes, which may be in different directories
        (V2/ vs Custom/V2/).

        Args:
            mode_name: The mode folder name

        Returns:
            Path to mode directory with trailing slash, or empty string if not found
        """
        # This is set by the emulator with a lookup function
        if hasattr(self, '_mode_path_lookup') and self._mode_path_lookup:
            path = self._mode_path_lookup(mode_name)
            if path:
                if not path.endswith('/'):
                    path += '/'
                return path
        # Fallback to basic path construction
        return self._modes_path + mode_name + "/"

    def set_mode_path_lookup(self, lookup_func) -> None:
        """Set the function used to look up mode paths by name."""
        self._mode_path_lookup = lookup_func

    def post_draw(self) -> None:
        """Called after mode's draw function."""
        super().post_draw()
        self._audio_trig = False

    @property
    def os_name(self) -> str:
        return "ETC"

    @property
    def os_version(self) -> str:
        return "v2.3"
