"""Ableton Push 3 controller mapping for EYESY emulator.

Maps Push 3's encoders and pads to EYESY controls.
"""
from typing import List, Optional, Dict
import pygame

try:
    import mido
    MIDO_AVAILABLE = True
except ImportError:
    MIDO_AVAILABLE = False

from .base import ControllerInput, ControllerEvent, EventType


class Push3Controller(ControllerInput):
    """Ableton Push 3 controller mapping.

    Mapping:
    - Top row encoders (CC 71-75): Knobs 1-5
    - Any pad (notes 36-99): Trigger
    - Left/Right arrows: Mode prev/next

    Note: Push 3 can run in standalone or controller mode.
    This assumes controller mode via USB MIDI.
    """

    # Push 3 CC numbers for top row encoders
    ENCODER_CCS = {
        71: 1,  # Encoder 1 -> Knob 1
        72: 2,  # Encoder 2 -> Knob 2
        73: 3,  # Encoder 3 -> Knob 3
        74: 4,  # Encoder 4 -> Knob 4
        75: 5,  # Encoder 5 -> Knob 5
    }

    # Push 3 note numbers for navigation
    NOTE_LEFT = 44   # Left arrow
    NOTE_RIGHT = 45  # Right arrow

    # Pad note range
    PAD_NOTE_MIN = 36
    PAD_NOTE_MAX = 99

    def __init__(self, port_name: Optional[str] = None):
        """Initialize Push 3 controller.

        Args:
            port_name: MIDI port name, None for auto-detect "Ableton Push 3"
        """
        super().__init__()

        if not MIDO_AVAILABLE:
            raise RuntimeError("mido not available")

        self._port_name = port_name
        self._port: Optional[mido.ports.BaseInput] = None

        # Track encoder values (relative encoders need accumulation)
        self._knob_values = [0.5, 0.5, 0.5, 0.5, 0.5]

    def start(self) -> None:
        """Start MIDI input."""
        if not MIDO_AVAILABLE:
            return

        try:
            # Auto-detect Push 3
            if self._port_name is None:
                for name in mido.get_input_names():
                    if "push" in name.lower() and "3" in name:
                        self._port_name = name
                        break

            if self._port_name:
                self._port = mido.open_input(self._port_name)
                self._enabled = True
                print(f"Push 3: Connected to '{self._port_name}'")
            else:
                print("Push 3: Not found")
        except Exception as e:
            print(f"Push 3: Failed to connect: {e}")

    def stop(self) -> None:
        """Stop MIDI input."""
        if self._port:
            self._port.close()
            self._port = None
        self._enabled = False

    def process_events(self, pygame_events: List[pygame.event.Event]) -> List[ControllerEvent]:
        """Push 3 doesn't use pygame events."""
        return []

    def update(self) -> List[ControllerEvent]:
        """Poll MIDI port for messages."""
        if not self._enabled or not self._port:
            return []

        events = []

        for msg in self._port.iter_pending():
            if msg.type == 'control_change':
                if msg.control in self.ENCODER_CCS:
                    knob_index = self.ENCODER_CCS[msg.control]

                    # Push encoders send relative values (centered at 64)
                    # Values 1-63 are clockwise, 65-127 are counter-clockwise
                    if msg.value < 64:
                        delta = msg.value * 0.02  # Clockwise
                    else:
                        delta = (msg.value - 128) * 0.02  # Counter-clockwise

                    idx = knob_index - 1
                    self._knob_values[idx] = max(0.0, min(1.0,
                        self._knob_values[idx] + delta))

                    events.append(ControllerEvent(
                        type=EventType.KNOB_CHANGE,
                        knob_index=knob_index,
                        knob_value=self._knob_values[idx]
                    ))

            elif msg.type == 'note_on' and msg.velocity > 0:
                # Navigation
                if msg.note == self.NOTE_LEFT:
                    events.append(ControllerEvent(type=EventType.MODE_PREV))
                elif msg.note == self.NOTE_RIGHT:
                    events.append(ControllerEvent(type=EventType.MODE_NEXT))
                # Pads trigger
                elif self.PAD_NOTE_MIN <= msg.note <= self.PAD_NOTE_MAX:
                    events.append(ControllerEvent(type=EventType.TRIGGER))

        return events

    def get_knob_display_value(self, index: int) -> Optional[float]:
        """Get knob value for display."""
        if 1 <= index <= 5:
            return self._knob_values[index - 1]
        return None

    def set_knob_value(self, index: int, value: float) -> None:
        """Set knob value (for syncing)."""
        if 1 <= index <= 5:
            self._knob_values[index - 1] = max(0.0, min(1.0, value))

    @property
    def name(self) -> str:
        return "Push 3"
