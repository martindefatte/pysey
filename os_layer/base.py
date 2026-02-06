"""Abstract base class for EYESY OS implementations.

This defines the interface that modes expect when interacting with the EYESY system.
Different OS versions (v2.3, v3.1, custom) implement this interface with their own
specific behavior.
"""
from abc import ABC, abstractmethod
from typing import List, Tuple, Optional
import numpy as np
import pygame


class EyesyOS(ABC):
    """Abstract base class defining the EYESY mode API.

    Modes receive an instance of this class and use its attributes
    and methods to access audio, controls, and rendering surfaces.
    """

    # Default display constants (can be changed via resolution setting)
    SCREEN_WIDTH = 1280
    SCREEN_HEIGHT = 720

    # Supported resolutions (width, height, label)
    SUPPORTED_RESOLUTIONS = [
        (640, 480, "640x480 (4:3)"),
        (720, 480, "720x480 (3:2)"),
        (800, 600, "800x600 (4:3)"),
        (1280, 720, "1280x720 (16:9) - Default"),
        (1920, 1080, "1920x1080 (16:9)"),
    ]

    def __init__(self):
        # Screen surface - modes draw to this
        self._screen: Optional[pygame.Surface] = None

        # Resolution (can be changed via settings)
        self._xres: int = self.SCREEN_WIDTH
        self._yres: int = self.SCREEN_HEIGHT

        # Knob values (0.0 to 1.0)
        self._knob1: float = 0.5
        self._knob2: float = 0.5
        self._knob3: float = 0.5
        self._knob4: float = 0.5
        self._knob5: float = 0.5

        # Audio buffer - 100 samples matching EYESY format
        # IMPORTANT: Internal buffer is numpy.float32 for efficient peak computation,
        # but subclass audio_in properties MUST return .tolist() (Python list of float).
        # pygame 2.6+ rejects numpy.float32 in draw coordinates, and real EYESY
        # hardware returns Python lists from ctypes shared memory. See CLAUDE.md
        # "Mode Compatibility Layer" section.
        self._audio_in: np.ndarray = np.zeros(100, dtype=np.float32)

        # Trigger state
        self._trigger: bool = False

        # Auto-clear flag (v3 feature, but defined in base for compatibility)
        self._auto_clear: bool = True

        # Color palette index (v3 feature)
        self._color_index: int = 0

        # Frame counter
        self._frame_count: int = 0

        # Background color for auto-clear
        self._bg_color: Tuple[int, int, int] = (0, 0, 0)

    @property
    def screen(self) -> pygame.Surface:
        """The pygame surface modes draw to."""
        return self._screen

    @screen.setter
    def screen(self, surface: pygame.Surface) -> None:
        self._screen = surface

    # Knob properties - all OS versions have these
    @property
    def knob1(self) -> float:
        return self._knob1

    @knob1.setter
    def knob1(self, value: float) -> None:
        self._knob1 = max(0.0, min(1.0, value))

    @property
    def knob2(self) -> float:
        return self._knob2

    @knob2.setter
    def knob2(self, value: float) -> None:
        self._knob2 = max(0.0, min(1.0, value))

    @property
    def knob3(self) -> float:
        return self._knob3

    @knob3.setter
    def knob3(self, value: float) -> None:
        self._knob3 = max(0.0, min(1.0, value))

    @property
    def knob4(self) -> float:
        return self._knob4

    @knob4.setter
    def knob4(self, value: float) -> None:
        self._knob4 = max(0.0, min(1.0, value))

    @property
    def knob5(self) -> float:
        return self._knob5

    @knob5.setter
    def knob5(self, value: float) -> None:
        self._knob5 = max(0.0, min(1.0, value))

    def set_knob(self, index: int, value: float) -> None:
        """Set knob value by index (1-5)."""
        if index == 1:
            self.knob1 = value
        elif index == 2:
            self.knob2 = value
        elif index == 3:
            self.knob3 = value
        elif index == 4:
            self.knob4 = value
        elif index == 5:
            self.knob5 = value

    def get_knob(self, index: int) -> float:
        """Get knob value by index (1-5)."""
        if index == 1:
            return self.knob1
        elif index == 2:
            return self.knob2
        elif index == 3:
            return self.knob3
        elif index == 4:
            return self.knob4
        elif index == 5:
            return self.knob5
        return 0.5

    # Resolution properties
    @property
    def xres(self) -> int:
        """Screen width in pixels."""
        return self._xres

    @xres.setter
    def xres(self, value: int) -> None:
        self._xres = value

    @property
    def yres(self) -> int:
        """Screen height in pixels."""
        return self._yres

    @yres.setter
    def yres(self, value: int) -> None:
        self._yres = value

    def set_resolution(self, width: int, height: int) -> None:
        """Set the display resolution.

        Args:
            width: Screen width in pixels
            height: Screen height in pixels
        """
        self._xres = width
        self._yres = height
        # Update class constants for compatibility
        EyesyOS.SCREEN_WIDTH = width
        EyesyOS.SCREEN_HEIGHT = height

    @property
    @abstractmethod
    def audio_in(self) -> np.ndarray:
        """Audio input buffer (left channel or mono)."""
        pass

    @abstractmethod
    def update_audio(self, samples: np.ndarray) -> None:
        """Update audio buffer with new samples."""
        pass

    @property
    @abstractmethod
    def trigger(self) -> bool:
        """Returns True when audio trigger fires or manual trigger pressed."""
        pass

    @trigger.setter
    @abstractmethod
    def trigger(self, value: bool) -> None:
        pass

    @abstractmethod
    def color_picker(self, value: float) -> Tuple[int, int, int]:
        """Convert a 0-1 value to an RGB color."""
        pass

    @property
    def auto_clear(self) -> bool:
        """Whether screen auto-clears each frame."""
        return self._auto_clear

    @auto_clear.setter
    def auto_clear(self, value: bool) -> None:
        self._auto_clear = value

    @property
    def bg_color(self) -> Tuple[int, int, int]:
        """Background color for auto-clear."""
        return self._bg_color

    @bg_color.setter
    def bg_color(self, value: Tuple[int, int, int]) -> None:
        self._bg_color = value

    def clear_screen(self) -> None:
        """Fill screen with background color."""
        if self._screen:
            self._screen.fill(self._bg_color)

    def pre_draw(self) -> None:
        """Called before mode's draw function. Handle auto-clear."""
        if self._auto_clear and self._screen:
            self._screen.fill(self._bg_color)

    def post_draw(self) -> None:
        """Called after mode's draw function."""
        self._frame_count += 1
        # Reset trigger after frame
        self._trigger = False

    @property
    def frame_count(self) -> int:
        """Number of frames rendered."""
        return self._frame_count

    @property
    def fg_palette(self) -> int:
        """Foreground palette index (v3 only, returns 0 for v2)."""
        return 0

    @property
    def bg_palette(self) -> int:
        """Background palette index (v3 only, returns 0 for v2)."""
        return 0

    @property
    def palette_count(self) -> int:
        """Number of available palettes (v3 only, returns 1 for v2)."""
        return 1

    def get_palette_name(self, index: int) -> str:
        """Get palette name by index (v3 only, returns 'Default' for v2)."""
        return "Default"

    @property
    @abstractmethod
    def os_name(self) -> str:
        """Human-readable OS name."""
        pass

    @property
    @abstractmethod
    def os_version(self) -> str:
        """OS version string (e.g., 'v2.3', 'v3.1')."""
        pass
