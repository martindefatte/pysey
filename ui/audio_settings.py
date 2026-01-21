"""Audio settings UI component."""
import pygame
from typing import List, Optional, Callable, Dict, Any


class AudioSettings:
    """Modal audio settings panel.

    Allows selection of audio input device and gain adjustment.
    """

    def __init__(
        self,
        screen_width: int = 1280,
        screen_height: int = 720,
    ):
        self.screen_width = screen_width
        self.screen_height = screen_height

        # Panel dimensions
        self.width = 450
        self.height = 350
        self.x = (screen_width - self.width) // 2
        self.y = (screen_height - self.height) // 2

        # Colors
        self.bg_color = (30, 30, 30, 240)
        self.header_color = (50, 50, 50)
        self.item_color = (40, 40, 40)
        self.item_hover_color = (60, 60, 60)
        self.item_selected_color = (0, 100, 80)
        self.text_color = (255, 255, 255)
        self.text_dim_color = (150, 150, 150)
        self.slider_bg_color = (60, 60, 60)
        self.slider_fill_color = (0, 200, 100)

        # Fonts
        self._font: Optional[pygame.font.Font] = None
        self._title_font: Optional[pygame.font.Font] = None

        # State
        self._visible = False
        self._devices: List[Dict[str, Any]] = []
        self._selected_device_index = 0
        self._gain = 1.0
        self._threshold = 0.1
        self._dragging_gain = False
        self._dragging_threshold = False

        # Callbacks
        self._on_device_select: Optional[Callable[[int], None]] = None
        self._on_gain_change: Optional[Callable[[float], None]] = None
        self._on_threshold_change: Optional[Callable[[float], None]] = None

    def init(self) -> None:
        """Initialize fonts."""
        pygame.font.init()
        self._font = pygame.font.SysFont("monospace", 14)
        self._title_font = pygame.font.SysFont("monospace", 16, bold=True)

    def show(
        self,
        devices: List[Dict[str, Any]],
        current_device: int = 0,
        gain: float = 1.0,
        threshold: float = 0.1,
    ) -> None:
        """Show the audio settings panel.

        Args:
            devices: List of audio device info dicts
            current_device: Currently selected device index
            gain: Current gain value
            threshold: Current trigger threshold
        """
        self._devices = devices
        self._selected_device_index = current_device
        self._gain = gain
        self._threshold = threshold
        self._visible = True

    def hide(self) -> None:
        """Hide the panel."""
        self._visible = False
        self._dragging_gain = False
        self._dragging_threshold = False

    def toggle(
        self,
        devices: List[Dict[str, Any]],
        current_device: int = 0,
        gain: float = 1.0,
        threshold: float = 0.1,
    ) -> None:
        """Toggle panel visibility."""
        if self._visible:
            self.hide()
        else:
            self.show(devices, current_device, gain, threshold)

    @property
    def visible(self) -> bool:
        """Whether panel is visible."""
        return self._visible

    def set_on_device_select(self, callback: Callable[[int], None]) -> None:
        """Set callback for device selection."""
        self._on_device_select = callback

    def set_on_gain_change(self, callback: Callable[[float], None]) -> None:
        """Set callback for gain changes."""
        self._on_gain_change = callback

    def set_on_threshold_change(self, callback: Callable[[float], None]) -> None:
        """Set callback for threshold changes."""
        self._on_threshold_change = callback

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Handle input event.

        Args:
            event: Pygame event

        Returns:
            True if event was consumed
        """
        if not self._visible:
            return False

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE or event.key == pygame.K_i:
                self.hide()
                return True
            elif event.key == pygame.K_UP:
                self._selected_device_index = max(0, self._selected_device_index - 1)
                return True
            elif event.key == pygame.K_DOWN:
                self._selected_device_index = min(len(self._devices) - 1,
                                                   self._selected_device_index + 1)
                return True
            elif event.key == pygame.K_RETURN:
                if self._on_device_select:
                    self._on_device_select(self._selected_device_index)
                return True

        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                if self._point_in_panel(event.pos):
                    # Check slider areas
                    rel_x = event.pos[0] - self.x
                    rel_y = event.pos[1] - self.y

                    # Gain slider area
                    if 200 <= rel_y <= 230:
                        self._dragging_gain = True
                        self._update_gain_from_mouse(event.pos[0])
                        return True

                    # Threshold slider area
                    if 260 <= rel_y <= 290:
                        self._dragging_threshold = True
                        self._update_threshold_from_mouse(event.pos[0])
                        return True

                    # Device list area
                    if 50 <= rel_y <= 180:
                        item_idx = (rel_y - 50) // 26
                        if 0 <= item_idx < len(self._devices):
                            self._selected_device_index = item_idx
                            if self._on_device_select:
                                self._on_device_select(self._selected_device_index)
                            return True

                    return True

        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1:
                self._dragging_gain = False
                self._dragging_threshold = False

        elif event.type == pygame.MOUSEMOTION:
            if self._dragging_gain:
                self._update_gain_from_mouse(event.pos[0])
                return True
            if self._dragging_threshold:
                self._update_threshold_from_mouse(event.pos[0])
                return True

        return False

    def _point_in_panel(self, pos: tuple) -> bool:
        """Check if point is inside panel."""
        return (self.x <= pos[0] <= self.x + self.width and
                self.y <= pos[1] <= self.y + self.height)

    def _update_gain_from_mouse(self, mouse_x: int) -> None:
        """Update gain from mouse position."""
        slider_x = self.x + 100
        slider_width = 300
        rel_x = mouse_x - slider_x
        self._gain = max(0.0, min(2.0, rel_x / slider_width * 2.0))
        if self._on_gain_change:
            self._on_gain_change(self._gain)

    def _update_threshold_from_mouse(self, mouse_x: int) -> None:
        """Update threshold from mouse position."""
        slider_x = self.x + 100
        slider_width = 300
        rel_x = mouse_x - slider_x
        self._threshold = max(0.0, min(1.0, rel_x / slider_width))
        if self._on_threshold_change:
            self._on_threshold_change(self._threshold)

    def render(self, surface: pygame.Surface) -> None:
        """Render the settings panel."""
        if not self._visible:
            return

        if self._font is None:
            self.init()

        # Create panel surface
        panel = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        panel.fill(self.bg_color)

        # Header
        pygame.draw.rect(panel, self.header_color, (0, 0, self.width, 40))
        title = self._title_font.render("Audio Settings", True, self.text_color)
        panel.blit(title, (10, 10))

        help_text = self._font.render("Esc:Close", True, self.text_dim_color)
        panel.blit(help_text, (self.width - help_text.get_width() - 10, 12))

        # Device list
        label = self._font.render("Input Device:", True, self.text_color)
        panel.blit(label, (10, 50))

        # Show up to 5 devices
        max_devices = 5
        for i, device in enumerate(self._devices[:max_devices]):
            item_y = 75 + i * 26

            # Background
            if i == self._selected_device_index:
                bg_color = self.item_selected_color
            else:
                bg_color = self.item_color

            pygame.draw.rect(panel, bg_color, (10, item_y, self.width - 20, 24))

            # Device name
            name = device.get('name', 'Unknown')[:45]
            if device.get('is_default'):
                name += " (default)"
            name_text = self._font.render(name, True, self.text_color)
            panel.blit(name_text, (15, item_y + 4))

        # Gain slider
        self._render_slider(panel, "Gain:", 210, self._gain / 2.0, f"{self._gain:.2f}")

        # Threshold slider
        self._render_slider(panel, "Trigger:", 270, self._threshold, f"{self._threshold:.2f}")

        # Border
        pygame.draw.rect(panel, (80, 80, 80), (0, 0, self.width, self.height), 2)

        surface.blit(panel, (self.x, self.y))

    def _render_slider(
        self,
        surface: pygame.Surface,
        label: str,
        y: int,
        value: float,
        value_text: str,
    ) -> None:
        """Render a slider."""
        # Label
        label_surf = self._font.render(label, True, self.text_color)
        surface.blit(label_surf, (10, y))

        # Slider background
        slider_x = 100
        slider_width = 300
        slider_height = 20

        pygame.draw.rect(surface, self.slider_bg_color,
                         (slider_x, y, slider_width, slider_height))

        # Slider fill
        fill_width = int(slider_width * value)
        if fill_width > 0:
            pygame.draw.rect(surface, self.slider_fill_color,
                             (slider_x, y, fill_width, slider_height))

        # Value text
        value_surf = self._font.render(value_text, True, self.text_color)
        surface.blit(value_surf, (slider_x + slider_width + 10, y + 2))

    @property
    def gain(self) -> float:
        """Current gain value."""
        return self._gain

    @property
    def threshold(self) -> float:
        """Current threshold value."""
        return self._threshold

    @property
    def selected_device_index(self) -> int:
        """Currently selected device index."""
        return self._selected_device_index
