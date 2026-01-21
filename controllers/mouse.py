"""Mouse controller with virtual knobs for EYESY emulator.

Provides draggable virtual knobs controlled by mouse.
"""
from typing import List, Optional, Tuple
import pygame

from .base import ControllerInput, ControllerEvent, EventType


class MouseController(ControllerInput):
    """Mouse-based controller with virtual knobs.

    Click and drag knobs vertically to adjust values.
    Click trigger button to fire trigger.
    """

    def __init__(self, screen_width: int = 1280, screen_height: int = 720):
        super().__init__()
        self._screen_width = screen_width
        self._screen_height = screen_height

        # Knob state
        self._knob_values = [0.5, 0.5, 0.5, 0.5, 0.5]
        self._dragging_knob: Optional[int] = None
        self._drag_start_y: int = 0
        self._drag_start_value: float = 0.0

        # Knob positions (will be set by UI)
        self._knob_rects: List[pygame.Rect] = []
        self._trigger_rect: Optional[pygame.Rect] = None

        # Default knob layout (bottom of screen)
        self._setup_default_layout()

    def _setup_default_layout(self) -> None:
        """Set up default knob positions."""
        knob_size = 60
        spacing = 80
        y = self._screen_height - 100

        # Center the knobs
        total_width = 5 * knob_size + 4 * (spacing - knob_size)
        start_x = (self._screen_width - total_width) // 2

        self._knob_rects = []
        for i in range(5):
            x = start_x + i * spacing
            self._knob_rects.append(pygame.Rect(x, y, knob_size, knob_size))

        # Trigger button to the right
        self._trigger_rect = pygame.Rect(
            start_x + 5 * spacing + 20, y, knob_size, knob_size
        )

    def set_knob_positions(self, rects: List[pygame.Rect]) -> None:
        """Set custom knob positions."""
        self._knob_rects = rects

    def set_trigger_position(self, rect: pygame.Rect) -> None:
        """Set trigger button position."""
        self._trigger_rect = rect

    def process_events(self, pygame_events: List[pygame.event.Event]) -> List[ControllerEvent]:
        """Process mouse events."""
        if not self._enabled:
            return []

        events = []

        for event in pygame_events:
            if event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:  # Left click
                    pos = event.pos

                    # Check knobs
                    for i, rect in enumerate(self._knob_rects):
                        if rect.collidepoint(pos):
                            self._dragging_knob = i + 1
                            self._drag_start_y = pos[1]
                            self._drag_start_value = self._knob_values[i]
                            break

                    # Check trigger
                    if self._trigger_rect and self._trigger_rect.collidepoint(pos):
                        events.append(ControllerEvent(type=EventType.TRIGGER))

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1:
                    self._dragging_knob = None

            elif event.type == pygame.MOUSEMOTION:
                if self._dragging_knob is not None:
                    # Vertical drag to adjust knob
                    dy = self._drag_start_y - event.pos[1]  # Up = increase
                    sensitivity = 0.005  # Adjust for feel
                    new_value = self._drag_start_value + dy * sensitivity
                    new_value = max(0.0, min(1.0, new_value))

                    idx = self._dragging_knob - 1
                    if self._knob_values[idx] != new_value:
                        self._knob_values[idx] = new_value
                        events.append(ControllerEvent(
                            type=EventType.KNOB_CHANGE,
                            knob_index=self._dragging_knob,
                            knob_value=new_value
                        ))

        return events

    def update(self) -> List[ControllerEvent]:
        """No continuous updates needed."""
        return []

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
    def knob_rects(self) -> List[pygame.Rect]:
        """Get knob rectangles for rendering."""
        return self._knob_rects

    @property
    def trigger_rect(self) -> Optional[pygame.Rect]:
        """Get trigger button rectangle for rendering."""
        return self._trigger_rect

    @property
    def dragging_knob(self) -> Optional[int]:
        """Currently dragging knob index (1-5) or None."""
        return self._dragging_knob

    @property
    def name(self) -> str:
        return "Mouse"
