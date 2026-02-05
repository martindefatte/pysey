"""Generic MIDI controller for EYESY emulator.

Supports standard CC-based MIDI controllers with configurable mappings.
Default mapping matches EYESY hardware:
- CC 21-25: Knobs 1-5
- Any Note On: Trigger
"""
from typing import List, Optional, Dict
import pygame

try:
    import mido
    MIDO_AVAILABLE = True
except ImportError:
    MIDO_AVAILABLE = False

from .base import ControllerInput, ControllerEvent, EventType


def list_midi_inputs() -> List[str]:
    """List available MIDI input ports."""
    if not MIDO_AVAILABLE:
        return []
    try:
        return mido.get_input_names()
    except Exception:
        return []


class GenericMIDIController(ControllerInput):
    """Generic MIDI controller.

    Default CC mapping (EYESY standard):
    - CC 21: Knob 1
    - CC 22: Knob 2
    - CC 23: Knob 3
    - CC 24: Knob 4
    - CC 25: Knob 5

    Any Note On message fires the trigger.
    """

    # Default CC mappings (EYESY standard)
    DEFAULT_CC_MAP = {
        21: 1,  # CC 21 -> Knob 1
        22: 2,  # CC 22 -> Knob 2
        23: 3,  # CC 23 -> Knob 3
        24: 4,  # CC 24 -> Knob 4
        25: 5,  # CC 25 -> Knob 5
    }

    def __init__(
        self,
        port_name: Optional[str] = None,
        channel: int = -1,
        cc_map: Optional[Dict[int, int]] = None,
    ):
        """Initialize MIDI controller.

        Args:
            port_name: MIDI port name, None for auto-detect
            channel: MIDI channel to listen on (0-15), -1 for omni (all channels)
            cc_map: Custom CC to knob mapping {cc_number: knob_index}
        """
        super().__init__()

        if not MIDO_AVAILABLE:
            raise RuntimeError("mido not available. Install with: pip install mido python-rtmidi")

        self._port_name = port_name
        self._channel = channel  # -1 = omni (all channels), 0-15 = specific channel
        self._cc_map = cc_map or self.DEFAULT_CC_MAP.copy()

        self._port: Optional[mido.ports.BaseInput] = None
        self._knob_values = [0.5, 0.5, 0.5, 0.5, 0.5]

    def start(self) -> None:
        """Start MIDI input."""
        if not MIDO_AVAILABLE:
            return

        try:
            if self._port_name:
                self._port = mido.open_input(self._port_name)
            else:
                # Try to open first available port
                ports = mido.get_input_names()
                if ports:
                    self._port = mido.open_input(ports[0])
                    self._port_name = ports[0]

            if self._port:
                self._enabled = True
                print(f"MIDI: Opened port '{self._port_name}'")
            else:
                print("MIDI: No ports available")
        except Exception as e:
            print(f"MIDI: Failed to open port: {e}")

    def stop(self) -> None:
        """Stop MIDI input."""
        if self._port:
            self._port.close()
            self._port = None
        self._enabled = False

    def process_events(self, pygame_events: List[pygame.event.Event]) -> List[ControllerEvent]:
        """Process any queued MIDI messages."""
        # MIDI is polled in update(), not tied to pygame events
        return []

    def update(self) -> List[ControllerEvent]:
        """Poll MIDI port for messages."""
        if not self._enabled or not self._port:
            return []

        events = []

        # Non-blocking read of all pending messages
        for msg in self._port.iter_pending():
            # Debug: log all incoming messages
            if msg.type == 'program_change':
                print(f"MIDI raw: {msg.type} program={msg.program} channel={msg.channel}, filter_channel={self._channel}")

            # Filter by channel if specified (-1 = omni, accept all)
            if hasattr(msg, 'channel'):
                if self._channel >= 0 and msg.channel != self._channel:
                    if msg.type == 'program_change':
                        print(f"MIDI: PC filtered out (msg ch={msg.channel}, filter ch={self._channel})")
                    continue

            if msg.type == 'control_change':
                # Check if this CC is mapped to a knob
                if msg.control in self._cc_map:
                    knob_index = self._cc_map[msg.control]
                    # Convert 0-127 to 0.0-1.0
                    value = msg.value / 127.0
                    self._knob_values[knob_index - 1] = value

                    events.append(ControllerEvent(
                        type=EventType.KNOB_CHANGE,
                        knob_index=knob_index,
                        knob_value=value
                    ))

            elif msg.type == 'note_on' and msg.velocity > 0:
                # Note on - trigger with note info
                events.append(ControllerEvent(
                    type=EventType.TRIGGER,
                    note_number=msg.note,
                    note_velocity=msg.velocity
                ))

            elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                # Note off
                events.append(ControllerEvent(
                    type=EventType.NOTE_OFF,
                    note_number=msg.note
                ))

            elif msg.type == 'program_change':
                # Program Change - for scene recall
                print(f"MIDI: Received PC {msg.program} (channel {msg.channel})")
                events.append(ControllerEvent(
                    type=EventType.PROGRAM_CHANGE,
                    program_number=msg.program  # 0-127
                ))

            # System real-time messages (no channel, skip channel filter)
            elif msg.type == 'clock':
                events.append(ControllerEvent(type=EventType.MIDI_CLOCK))

            elif msg.type == 'start':
                events.append(ControllerEvent(type=EventType.MIDI_START))

            elif msg.type == 'stop':
                events.append(ControllerEvent(type=EventType.MIDI_STOP))

            elif msg.type == 'continue':
                events.append(ControllerEvent(type=EventType.MIDI_CONTINUE))

        return events

    def set_cc_mapping(self, cc_number: int, knob_index: int) -> None:
        """Set a CC to knob mapping.

        Args:
            cc_number: MIDI CC number (0-127)
            knob_index: Knob index (1-5)
        """
        if 0 <= cc_number <= 127 and 1 <= knob_index <= 5:
            self._cc_map[cc_number] = knob_index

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
    def port_name(self) -> Optional[str]:
        """Connected MIDI port name."""
        return self._port_name

    @property
    def name(self) -> str:
        if self._port_name:
            return f"MIDI ({self._port_name})"
        return "MIDI (Generic)"

    def set_channel(self, channel: int) -> None:
        """Set MIDI channel filter.

        Args:
            channel: -1 for omni (all channels), 0-15 for specific channel
        """
        self._channel = channel

    @property
    def channel(self) -> int:
        """Current MIDI channel filter (-1 = omni)."""
        return self._channel
