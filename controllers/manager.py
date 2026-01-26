"""Controller manager for EYESY emulator.

Handles controller selection, switching, and event routing.
"""
from typing import List, Optional, Dict, Type
import pygame

from .base import ControllerInput, ControllerEvent, EventType
from .keyboard import KeyboardController
from .mouse import MouseController
from .generic_midi import GenericMIDIController, list_midi_inputs, MIDO_AVAILABLE
from .push3 import Push3Controller
from .move import MoveController


# Controller types available
CONTROLLER_TYPES = ["keyboard", "mouse", "midi", "push3", "move"]


class ControllerManager:
    """Manages controller input sources.

    Supports:
    - Multiple active controllers (keyboard always active as fallback)
    - Runtime controller switching
    - Event aggregation from all active controllers
    """

    def __init__(self, screen_width: int = 1280, screen_height: int = 720):
        self._screen_width = screen_width
        self._screen_height = screen_height

        # Create controllers
        self._keyboard = KeyboardController()
        self._mouse = MouseController(screen_width, screen_height)
        self._midi: Optional[GenericMIDIController] = None
        self._push3: Optional[Push3Controller] = None
        self._move: Optional[MoveController] = None

        # Active controller type
        self._active_type = "keyboard"

        # Keyboard is always available as fallback
        self._keyboard.start()

    def set_active_controller(self, controller_type: str) -> bool:
        """Set the active controller type.

        Args:
            controller_type: One of 'keyboard', 'mouse', 'midi', 'push3', 'move'

        Returns:
            True if successfully switched
        """
        controller_type = controller_type.lower()
        if controller_type not in CONTROLLER_TYPES:
            return False

        # Stop current controller (except keyboard)
        self._stop_current()

        self._active_type = controller_type

        if controller_type == "keyboard":
            self._keyboard.start()
        elif controller_type == "mouse":
            self._mouse.start()
        elif controller_type == "midi":
            if self._midi is None and MIDO_AVAILABLE:
                try:
                    self._midi = GenericMIDIController()
                except Exception:
                    return False
            if self._midi:
                self._midi.start()
        elif controller_type == "push3":
            if self._push3 is None and MIDO_AVAILABLE:
                try:
                    self._push3 = Push3Controller()
                except Exception:
                    return False
            if self._push3:
                self._push3.start()
        elif controller_type == "move":
            if self._move is None and MIDO_AVAILABLE:
                try:
                    self._move = MoveController()
                except Exception:
                    return False
            if self._move:
                self._move.start()

        return True

    def _stop_current(self) -> None:
        """Stop current non-keyboard controller."""
        if self._active_type == "mouse":
            self._mouse.stop()
        elif self._active_type == "midi" and self._midi:
            self._midi.stop()
        elif self._active_type == "push3" and self._push3:
            self._push3.stop()
        elif self._active_type == "move" and self._move:
            self._move.stop()

    def cycle_controller(self) -> str:
        """Cycle to the next controller type.

        Returns:
            New active controller type
        """
        current_idx = CONTROLLER_TYPES.index(self._active_type)
        next_idx = (current_idx + 1) % len(CONTROLLER_TYPES)
        next_type = CONTROLLER_TYPES[next_idx]

        if self.set_active_controller(next_type):
            return next_type
        else:
            # If failed (e.g., MIDI not available), try next
            return self.cycle_controller()

    def process_events(self, pygame_events: List[pygame.event.Event]) -> List[ControllerEvent]:
        """Process input events from all active controllers.

        Args:
            pygame_events: Pygame events this frame

        Returns:
            List of controller events
        """
        events = []

        # Keyboard always processes for fallback
        events.extend(self._keyboard.process_events(pygame_events))

        # Active controller
        if self._active_type == "mouse":
            events.extend(self._mouse.process_events(pygame_events))

        return events

    def update(self) -> List[ControllerEvent]:
        """Update controllers and collect events.

        Returns:
            List of controller events
        """
        events = []

        # Update MIDI controllers (they poll, not event-based)
        if self._active_type == "midi" and self._midi:
            events.extend(self._midi.update())
        elif self._active_type == "push3" and self._push3:
            events.extend(self._push3.update())
        elif self._active_type == "move" and self._move:
            events.extend(self._move.update())

        return events

    def get_knob_value(self, index: int) -> float:
        """Get current knob value from active controller.

        Args:
            index: Knob index (1-5)

        Returns:
            Knob value (0.0-1.0)
        """
        controller = self._get_active_controller()
        value = controller.get_knob_display_value(index)
        return value if value is not None else 0.5

    def set_knob_value(self, index: int, value: float) -> None:
        """Set knob value on active controller.

        Args:
            index: Knob index (1-5)
            value: Knob value (0.0-1.0)
        """
        controller = self._get_active_controller()
        if hasattr(controller, 'set_knob_value'):
            controller.set_knob_value(index, value)

    def _get_active_controller(self) -> ControllerInput:
        """Get the currently active controller."""
        if self._active_type == "keyboard":
            return self._keyboard
        elif self._active_type == "mouse":
            return self._mouse
        elif self._active_type == "midi" and self._midi:
            return self._midi
        elif self._active_type == "push3" and self._push3:
            return self._push3
        elif self._active_type == "move" and self._move:
            return self._move
        return self._keyboard  # Fallback

    @property
    def active_type(self) -> str:
        """Currently active controller type."""
        return self._active_type

    @property
    def active_controller(self) -> ControllerInput:
        """Currently active controller instance."""
        return self._get_active_controller()

    @property
    def keyboard(self) -> KeyboardController:
        """Keyboard controller (always available)."""
        return self._keyboard

    @property
    def mouse(self) -> MouseController:
        """Mouse controller."""
        return self._mouse

    @staticmethod
    def list_midi_devices() -> List[str]:
        """List available MIDI input devices."""
        return list_midi_inputs()

    @staticmethod
    def is_midi_available() -> bool:
        """Check if MIDI is available."""
        return MIDO_AVAILABLE

    def set_midi_device(self, port_name: str, cc_map: Optional[Dict[int, int]] = None) -> bool:
        """Set and activate a specific MIDI device by port name.

        Args:
            port_name: MIDI port name to open
            cc_map: Optional custom CC to knob mapping {cc_number: knob_index}

        Returns:
            True if successfully opened
        """
        if not MIDO_AVAILABLE:
            return False

        # Stop existing MIDI if running
        if self._midi:
            self._midi.stop()
            self._midi = None

        try:
            self._midi = GenericMIDIController(port_name=port_name, cc_map=cc_map)
            self._midi.start()
            self._active_type = "midi"
            return self._midi.enabled
        except Exception as e:
            print(f"Failed to open MIDI device '{port_name}': {e}")
            return False

    def set_midi_cc_map(self, cc_mappings: Dict[str, int]) -> None:
        """Set MIDI CC mappings from settings format.

        Args:
            cc_mappings: Dict with keys like 'knob1'-'knob5' and CC values
        """
        if not self._midi:
            return

        # Build CC map from settings format
        cc_map = {}
        for i in range(1, 6):
            key = f"knob{i}"
            cc = cc_mappings.get(key, -1)
            if cc >= 0:
                cc_map[cc] = i

        self._midi._cc_map = cc_map

    def set_midi_channel(self, channel: int) -> None:
        """Set MIDI channel filter.

        Args:
            channel: -1 for omni (all channels), 0-15 for specific channel
        """
        if self._midi:
            self._midi.set_channel(channel)

    @property
    def midi_controller(self) -> Optional[GenericMIDIController]:
        """Current MIDI controller instance (if any)."""
        return self._midi

    def stop_all(self) -> None:
        """Stop all controllers."""
        self._keyboard.stop()
        self._mouse.stop()
        if self._midi:
            self._midi.stop()
        if self._push3:
            self._push3.stop()
        if self._move:
            self._move.stop()
