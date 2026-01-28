"""EXPERIMENTAL: Ableton Move controller support.

WARNING: This module has placeholder CC mappings that have NOT been tested
with real hardware. Do not use in production until verified.

Maps Move's encoders and pads to EYESY controls.
"""
from typing import List, Optional
import pygame

try:
    import mido
    MIDO_AVAILABLE = True
except ImportError:
    MIDO_AVAILABLE = False

from .base import ControllerInput, ControllerEvent, EventType


class MoveController(ControllerInput):
    """Ableton Move controller mapping.

    Mapping (tentative - adjust based on actual Move MIDI spec):
    - Encoders: Knobs 1-5 (CC TBD)
    - Pads: Trigger
    """

    # Move CC numbers (placeholder - adjust based on actual device)
    ENCODER_CCS = {
        14: 1,  # Encoder -> Knob 1
        15: 2,  # Encoder -> Knob 2
        16: 3,  # Encoder -> Knob 3
        17: 4,  # Encoder -> Knob 4
        18: 5,  # Encoder -> Knob 5
    }

    # Pad note range (placeholder)
    PAD_NOTE_MIN = 36
    PAD_NOTE_MAX = 51

    def __init__(self, port_name: Optional[str] = None):
        """Initialize Move controller.

        Args:
            port_name: MIDI port name, None for auto-detect
        """
        super().__init__()

        if not MIDO_AVAILABLE:
            raise RuntimeError("mido not available")

        self._port_name = port_name
        self._port: Optional[mido.ports.BaseInput] = None
        self._knob_values = [0.5, 0.5, 0.5, 0.5, 0.5]

    def start(self) -> None:
        """Start MIDI input."""
        if not MIDO_AVAILABLE:
            return

        try:
            # Auto-detect Move
            if self._port_name is None:
                for name in mido.get_input_names():
                    if "move" in name.lower():
                        self._port_name = name
                        break

            if self._port_name:
                self._port = mido.open_input(self._port_name)
                self._enabled = True
                print(f"Move: Connected to '{self._port_name}'")
            else:
                print("Move: Not found")
        except Exception as e:
            print(f"Move: Failed to connect: {e}")

    def stop(self) -> None:
        """Stop MIDI input."""
        if self._port:
            self._port.close()
            self._port = None
        self._enabled = False

    def process_events(self, pygame_events: List[pygame.event.Event]) -> List[ControllerEvent]:
        """Move doesn't use pygame events."""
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

                    # Check if relative or absolute encoder
                    # Assuming absolute 0-127 for now
                    value = msg.value / 127.0
                    self._knob_values[knob_index - 1] = value

                    events.append(ControllerEvent(
                        type=EventType.KNOB_CHANGE,
                        knob_index=knob_index,
                        knob_value=value
                    ))

            elif msg.type == 'note_on' and msg.velocity > 0:
                if self.PAD_NOTE_MIN <= msg.note <= self.PAD_NOTE_MAX:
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
        return "Move"
