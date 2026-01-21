"""Keyboard controller for EYESY emulator.

Maps keyboard keys to knob control and triggers.
"""
from typing import List, Optional
import pygame

from .base import ControllerInput, ControllerEvent, EventType


class KeyboardController(ControllerInput):
    """Keyboard-based controller.

    Controls:
    - 1-5: Select knob to control
    - Up/Down or [/]: Adjust selected knob
    - Space: Trigger
    - Left/Right: Previous/Next mode (handled by emulator)
    - ,/.: Previous/Next palette
    """

    # Knob adjustment step sizes
    STEP_COARSE = 0.05
    STEP_FINE = 0.01

    def __init__(self):
        super().__init__()
        self._selected_knob = 1  # Currently selected knob (1-5)
        self._knob_values = [0.5, 0.5, 0.5, 0.5, 0.5]  # Track knob state
        self._fine_mode = False  # Shift held for fine adjustment

    def process_events(self, pygame_events: List[pygame.event.Event]) -> List[ControllerEvent]:
        """Process keyboard events."""
        if not self._enabled:
            return []

        events = []

        for event in pygame_events:
            if event.type == pygame.KEYDOWN:
                # Knob selection (1-5)
                if event.key == pygame.K_1:
                    self._selected_knob = 1
                elif event.key == pygame.K_2:
                    self._selected_knob = 2
                elif event.key == pygame.K_3:
                    self._selected_knob = 3
                elif event.key == pygame.K_4:
                    self._selected_knob = 4
                elif event.key == pygame.K_5:
                    self._selected_knob = 5

                # Knob adjustment
                elif event.key in (pygame.K_UP, pygame.K_RIGHTBRACKET):
                    events.append(self._adjust_knob(1))
                elif event.key in (pygame.K_DOWN, pygame.K_LEFTBRACKET):
                    events.append(self._adjust_knob(-1))

                # Trigger
                elif event.key == pygame.K_SPACE:
                    events.append(ControllerEvent(type=EventType.TRIGGER))

                # Mode navigation (these might be handled by emulator directly)
                elif event.key == pygame.K_RIGHT:
                    events.append(ControllerEvent(type=EventType.MODE_NEXT))
                elif event.key == pygame.K_LEFT:
                    events.append(ControllerEvent(type=EventType.MODE_PREV))

                # Palette navigation
                elif event.key == pygame.K_PERIOD:
                    events.append(ControllerEvent(type=EventType.PALETTE_NEXT))
                elif event.key == pygame.K_COMMA:
                    events.append(ControllerEvent(type=EventType.PALETTE_PREV))

                # Fine mode modifier
                elif event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                    self._fine_mode = True

            elif event.type == pygame.KEYUP:
                if event.key in (pygame.K_LSHIFT, pygame.K_RSHIFT):
                    self._fine_mode = False

        return [e for e in events if e is not None]

    def _adjust_knob(self, direction: int) -> ControllerEvent:
        """Adjust the selected knob.

        Args:
            direction: 1 for increase, -1 for decrease

        Returns:
            ControllerEvent for knob change
        """
        step = self.STEP_FINE if self._fine_mode else self.STEP_COARSE
        idx = self._selected_knob - 1

        self._knob_values[idx] = max(0.0, min(1.0,
            self._knob_values[idx] + direction * step))

        return ControllerEvent(
            type=EventType.KNOB_CHANGE,
            knob_index=self._selected_knob,
            knob_value=self._knob_values[idx]
        )

    def update(self) -> List[ControllerEvent]:
        """No continuous updates for keyboard."""
        return []

    @property
    def selected_knob(self) -> int:
        """Currently selected knob (1-5)."""
        return self._selected_knob

    @selected_knob.setter
    def selected_knob(self, value: int) -> None:
        """Set selected knob."""
        self._selected_knob = max(1, min(5, value))

    def get_knob_display_value(self, index: int) -> Optional[float]:
        """Get knob value for display."""
        if 1 <= index <= 5:
            return self._knob_values[index - 1]
        return None

    def set_knob_value(self, index: int, value: float) -> None:
        """Set knob value (for syncing with external state)."""
        if 1 <= index <= 5:
            self._knob_values[index - 1] = max(0.0, min(1.0, value))

    @property
    def name(self) -> str:
        return "Keyboard"
