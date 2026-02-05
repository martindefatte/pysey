"""Base class for controller input sources."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import List, Optional, Callable
import pygame


class EventType(Enum):
    """Types of controller events."""
    KNOB_CHANGE = "knob_change"
    TRIGGER = "trigger"
    NOTE_OFF = "note_off"
    MODE_NEXT = "mode_next"
    MODE_PREV = "mode_prev"
    PALETTE_NEXT = "palette_next"
    PALETTE_PREV = "palette_prev"
    PROGRAM_CHANGE = "program_change"  # MIDI PC for scene recall (v3)
    MIDI_CLOCK = "midi_clock"          # MIDI Clock tick (0xF8)
    MIDI_START = "midi_start"          # MIDI Start (0xFA)
    MIDI_STOP = "midi_stop"            # MIDI Stop (0xFC)
    MIDI_CONTINUE = "midi_continue"    # MIDI Continue (0xFB)


@dataclass
class ControllerEvent:
    """A controller input event."""
    type: EventType
    knob_index: Optional[int] = None  # 1-5 for knob events
    knob_value: Optional[float] = None  # 0.0-1.0
    note_number: Optional[int] = None  # 0-127 for MIDI notes
    note_velocity: Optional[int] = None  # 0-127 for note velocity
    program_number: Optional[int] = None  # 0-127 for MIDI Program Change


class ControllerInput(ABC):
    """Abstract base class for controller inputs.

    Controllers translate user input (keyboard, mouse, MIDI) into
    standardized events that control the EYESY emulator.
    """

    def __init__(self):
        self._enabled = False
        self._events: List[ControllerEvent] = []

    @abstractmethod
    def process_events(self, pygame_events: List[pygame.event.Event]) -> List[ControllerEvent]:
        """Process input and return controller events.

        Args:
            pygame_events: List of pygame events to process

        Returns:
            List of ControllerEvent objects
        """
        pass

    @abstractmethod
    def update(self) -> List[ControllerEvent]:
        """Called each frame to update state and generate events.

        Used for continuous input (mouse drag, MIDI polling).

        Returns:
            List of ControllerEvent objects
        """
        pass

    def start(self) -> None:
        """Start the controller."""
        self._enabled = True

    def stop(self) -> None:
        """Stop the controller."""
        self._enabled = False

    @property
    def enabled(self) -> bool:
        """Whether controller is enabled."""
        return self._enabled

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable controller name."""
        pass

    def get_knob_display_value(self, index: int) -> Optional[float]:
        """Get current knob value for display (if controller tracks state).

        Returns None if controller doesn't track knob state.
        """
        return None
