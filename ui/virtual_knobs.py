"""Virtual knob UI component for mouse control."""
import math
import pygame
from typing import List, Optional, Tuple


class VirtualKnobs:
    """Renders draggable virtual knobs.

    Displays 5 knobs with current values, highlighting the selected one.
    Works with MouseController for drag interaction.
    """

    def __init__(
        self,
        screen_width: int = 1280,
        screen_height: int = 720,
        knob_size: int = 60,
    ):
        self.screen_width = screen_width
        self.screen_height = screen_height
        self.knob_size = knob_size
        self.knob_radius = knob_size // 2

        # Colors
        self.bg_color = (40, 40, 40, 220)
        self.knob_color = (80, 80, 80)
        self.knob_highlight = (100, 100, 100)
        self.indicator_color = (0, 255, 128)
        self.text_color = (255, 255, 255)
        self.label_color = (180, 180, 180)

        # Font
        self._font: Optional[pygame.font.Font] = None
        self._small_font: Optional[pygame.font.Font] = None

        # Trigger button
        self.trigger_size = 50
        self._trigger_center: Tuple[int, int] = (0, 0)
        self._trigger_active = False

        # Knob positions
        self._knob_centers: List[Tuple[int, int]] = []
        self._setup_positions()

        # Selected knob (for keyboard mode)
        self.selected_knob: Optional[int] = None

    def _setup_positions(self) -> None:
        """Set up knob positions."""
        spacing = 80
        y = self.screen_height - 80

        # Center the 5 knobs
        total_width = 5 * self.knob_size + 4 * (spacing - self.knob_size)
        start_x = (self.screen_width - total_width) // 2

        self._knob_centers = []
        for i in range(5):
            x = start_x + i * spacing + self.knob_radius
            self._knob_centers.append((x, y))

        # Trigger button to the right
        self._trigger_center = (
            start_x + 5 * spacing + self.trigger_size // 2 + 20,
            y
        )

    def init(self) -> None:
        """Initialize fonts."""
        pygame.font.init()
        self._font = pygame.font.SysFont("monospace", 12)
        self._small_font = pygame.font.SysFont("monospace", 10)

    def render(
        self,
        surface: pygame.Surface,
        knob_values: List[float],
        dragging_knob: Optional[int] = None,
        show_trigger: bool = True,
    ) -> None:
        """Render knobs to surface.

        Args:
            surface: Surface to render to
            knob_values: List of 5 knob values (0-1)
            dragging_knob: Index of currently dragged knob (1-5) or None
            show_trigger: Whether to show trigger button
        """
        if self._font is None:
            self.init()

        # Draw panel background
        panel_height = 100
        panel_y = self.screen_height - panel_height
        panel_surface = pygame.Surface((self.screen_width, panel_height), pygame.SRCALPHA)
        panel_surface.fill(self.bg_color)

        # Draw knobs
        for i, (cx, cy) in enumerate(self._knob_centers):
            value = knob_values[i] if i < len(knob_values) else 0.5
            is_selected = (self.selected_knob == i + 1)
            is_dragging = (dragging_knob == i + 1)

            self._render_knob(
                panel_surface,
                cx, cy - panel_y,
                value,
                i + 1,
                is_selected or is_dragging
            )

        # Draw trigger button
        if show_trigger:
            self._render_trigger(
                panel_surface,
                self._trigger_center[0],
                self._trigger_center[1] - panel_y
            )

        surface.blit(panel_surface, (0, panel_y))

    def _render_knob(
        self,
        surface: pygame.Surface,
        cx: int,
        cy: int,
        value: float,
        index: int,
        highlighted: bool,
    ) -> None:
        """Render a single knob."""
        # Outer circle
        color = self.knob_highlight if highlighted else self.knob_color
        pygame.draw.circle(surface, color, (cx, cy), self.knob_radius)

        # Value arc (270 degrees range, starting from bottom-left)
        start_angle = math.pi * 0.75  # 135 degrees (bottom-left)
        end_angle = start_angle + value * math.pi * 1.5  # 270 degree range

        # Draw arc as line segments
        arc_radius = self.knob_radius - 5
        prev_point = None
        for a in range(int(start_angle * 100), int(end_angle * 100), 5):
            angle = a / 100
            x = cx + int(arc_radius * math.cos(angle))
            y = cy + int(arc_radius * math.sin(angle))
            if prev_point:
                pygame.draw.line(surface, self.indicator_color, prev_point, (x, y), 3)
            prev_point = (x, y)

        # Center dot
        pygame.draw.circle(surface, self.indicator_color, (cx, cy), 4)

        # Value indicator line
        indicator_angle = start_angle + value * math.pi * 1.5
        ind_x = cx + int((self.knob_radius - 12) * math.cos(indicator_angle))
        ind_y = cy + int((self.knob_radius - 12) * math.sin(indicator_angle))
        pygame.draw.line(surface, self.indicator_color, (cx, cy), (ind_x, ind_y), 2)

        # Label (Knob number)
        label = self._small_font.render(f"K{index}", True, self.label_color)
        surface.blit(label, (cx - label.get_width() // 2, cy - self.knob_radius - 18))

        # Value text
        value_text = self._font.render(f"{value:.2f}", True, self.text_color)
        surface.blit(value_text, (cx - value_text.get_width() // 2, cy + self.knob_radius + 5))

    def _render_trigger(self, surface: pygame.Surface, cx: int, cy: int) -> None:
        """Render trigger button."""
        radius = self.trigger_size // 2
        color = (200, 50, 50) if self._trigger_active else (100, 50, 50)
        pygame.draw.circle(surface, color, (cx, cy), radius)

        # Label
        label = self._font.render("TRIG", True, self.text_color)
        surface.blit(label, (cx - label.get_width() // 2, cy - label.get_height() // 2))

    def set_trigger_active(self, active: bool) -> None:
        """Set trigger button visual state."""
        self._trigger_active = active

    def get_knob_rects(self) -> List[pygame.Rect]:
        """Get knob bounding rectangles for hit testing."""
        rects = []
        for cx, cy in self._knob_centers:
            rects.append(pygame.Rect(
                cx - self.knob_radius,
                cy - self.knob_radius,
                self.knob_size,
                self.knob_size
            ))
        return rects

    def get_trigger_rect(self) -> pygame.Rect:
        """Get trigger button rectangle for hit testing."""
        return pygame.Rect(
            self._trigger_center[0] - self.trigger_size // 2,
            self._trigger_center[1] - self.trigger_size // 2,
            self.trigger_size,
            self.trigger_size
        )
