"""Abstract base class for EYESY OS implementations.

This defines the interface that modes expect when interacting with the EYESY system.
Different OS versions (v2.1, v3.1, custom) implement this interface with their own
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

    # Display constants
    SCREEN_WIDTH = 1280
    SCREEN_HEIGHT = 720

    def __init__(self):
        # Screen surface - modes draw to this
        self._screen: Optional[pygame.Surface] = None

        # Knob values (0.0 to 1.0)
        self._knob1: float = 0.5
        self._knob2: float = 0.5
        self._knob3: float = 0.5
        self._knob4: float = 0.5
        self._knob5: float = 0.5

        # Audio buffer - 100 samples matching EYESY format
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
    @abstractmethod
    def os_name(self) -> str:
        """Human-readable OS name."""
        pass

    @property
    @abstractmethod
    def os_version(self) -> str:
        """OS version string (e.g., 'v2.1', 'v3.1')."""
        pass
