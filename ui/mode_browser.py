"""Mode browser UI component."""
import pygame
from typing import List, Optional, Callable, TYPE_CHECKING, Any

if TYPE_CHECKING:
    from core.mode_loader import Mode


class ModeBrowser:
    """Modal mode browser for selecting EYESY modes.

    Displays a scrollable list of available modes with search.
    """

    def __init__(
        self,
        screen_width: int = 1280,
        screen_height: int = 720,
    ):
        self.screen_width = screen_width
        self.screen_height = screen_height

        # Browser dimensions
        self.width = 400
        self.height = 500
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
        self.error_color = (255, 100, 100)

        # Fonts
        self._font: Optional[pygame.font.Font] = None
        self._title_font: Optional[pygame.font.Font] = None

        # State
        self._visible = False
        self._modes: List[Any] = []  # List of Mode objects
        self._selected_index = 0
        self._scroll_offset = 0
        self._items_visible = 15
        self._item_height = 28

        # Callback
        self._on_select: Optional[Callable[[int], None]] = None

    def init(self) -> None:
        """Initialize fonts."""
        pygame.font.init()
        self._font = pygame.font.SysFont("monospace", 14)
        self._title_font = pygame.font.SysFont("monospace", 16, bold=True)

    def show(self, modes: List[Any], current_index: int = 0) -> None:
        """Show the mode browser.

        Args:
            modes: List of available modes
            current_index: Currently selected mode index
        """
        self._modes = modes
        self._selected_index = current_index
        self._scroll_offset = max(0, current_index - self._items_visible // 2)
        self._visible = True

    def hide(self) -> None:
        """Hide the mode browser."""
        self._visible = False

    def toggle(self, modes: List[Any], current_index: int = 0) -> None:
        """Toggle browser visibility."""
        if self._visible:
            self.hide()
        else:
            self.show(modes, current_index)

    @property
    def visible(self) -> bool:
        """Whether browser is visible."""
        return self._visible

    def set_on_select(self, callback: Callable[[int], None]) -> None:
        """Set callback for when a mode is selected."""
        self._on_select = callback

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
            if event.key == pygame.K_ESCAPE or event.key == pygame.K_b:
                self.hide()
                return True
            elif event.key == pygame.K_UP:
                self._move_selection(-1)
                return True
            elif event.key == pygame.K_DOWN:
                self._move_selection(1)
                return True
            elif event.key == pygame.K_PAGEUP:
                self._move_selection(-self._items_visible)
                return True
            elif event.key == pygame.K_PAGEDOWN:
                self._move_selection(self._items_visible)
                return True
            elif event.key == pygame.K_HOME:
                self._selected_index = 0
                self._scroll_offset = 0
                return True
            elif event.key == pygame.K_END:
                self._selected_index = len(self._modes) - 1
                self._ensure_visible()
                return True
            elif event.key == pygame.K_RETURN:
                self._select_current()
                return True

        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:  # Left click
                # Check if click is inside browser
                if self._point_in_browser(event.pos):
                    # Calculate clicked item
                    rel_y = event.pos[1] - self.y - 40  # Account for header
                    if rel_y >= 0:
                        clicked_item = self._scroll_offset + rel_y // self._item_height
                        if 0 <= clicked_item < len(self._modes):
                            self._selected_index = clicked_item
                            self._select_current()
                    return True
            elif event.button == 4:  # Scroll up
                if self._point_in_browser(event.pos):
                    self._scroll_offset = max(0, self._scroll_offset - 3)
                    return True
            elif event.button == 5:  # Scroll down
                if self._point_in_browser(event.pos):
                    max_scroll = max(0, len(self._modes) - self._items_visible)
                    self._scroll_offset = min(max_scroll, self._scroll_offset + 3)
                    return True

        return False

    def _point_in_browser(self, pos: tuple) -> bool:
        """Check if point is inside browser area."""
        return (self.x <= pos[0] <= self.x + self.width and
                self.y <= pos[1] <= self.y + self.height)

    def _move_selection(self, delta: int) -> None:
        """Move selection by delta items."""
        self._selected_index = max(0, min(len(self._modes) - 1,
                                           self._selected_index + delta))
        self._ensure_visible()

    def _ensure_visible(self) -> None:
        """Ensure selected item is visible."""
        if self._selected_index < self._scroll_offset:
            self._scroll_offset = self._selected_index
        elif self._selected_index >= self._scroll_offset + self._items_visible:
            self._scroll_offset = self._selected_index - self._items_visible + 1

    def _select_current(self) -> None:
        """Select the current mode and close browser."""
        if self._on_select and 0 <= self._selected_index < len(self._modes):
            self._on_select(self._selected_index)
        self.hide()

    def render(self, surface: pygame.Surface) -> None:
        """Render the mode browser."""
        if not self._visible:
            return

        if self._font is None:
            self.init()

        # Create browser surface
        browser_surface = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        browser_surface.fill(self.bg_color)

        # Header
        pygame.draw.rect(browser_surface, self.header_color, (0, 0, self.width, 40))
        title = self._title_font.render(f"Modes ({len(self._modes)})", True, self.text_color)
        browser_surface.blit(title, (10, 10))

        # Help text
        help_text = self._font.render("Enter:Select  Esc:Close", True, self.text_dim_color)
        browser_surface.blit(help_text, (self.width - help_text.get_width() - 10, 12))

        # Mode list
        list_y = 40
        for i in range(self._items_visible):
            mode_idx = self._scroll_offset + i
            if mode_idx >= len(self._modes):
                break

            mode = self._modes[mode_idx]
            item_y = list_y + i * self._item_height

            # Background
            if mode_idx == self._selected_index:
                bg_color = self.item_selected_color
            else:
                bg_color = self.item_color

            pygame.draw.rect(browser_surface, bg_color,
                             (2, item_y, self.width - 4, self._item_height - 2))

            # Mode name
            name_color = self.error_color if mode.error else self.text_color
            name_text = self._font.render(mode.name[:40], True, name_color)
            browser_surface.blit(name_text, (10, item_y + 5))

            # Index number
            idx_text = self._font.render(f"{mode_idx + 1:3d}", True, self.text_dim_color)
            browser_surface.blit(idx_text, (self.width - 40, item_y + 5))

        # Scrollbar
        if len(self._modes) > self._items_visible:
            scrollbar_height = self.height - 40
            thumb_height = max(20, scrollbar_height * self._items_visible // len(self._modes))
            thumb_y = 40 + (scrollbar_height - thumb_height) * self._scroll_offset // (len(self._modes) - self._items_visible)

            pygame.draw.rect(browser_surface, (60, 60, 60),
                             (self.width - 8, 40, 6, scrollbar_height))
            pygame.draw.rect(browser_surface, (120, 120, 120),
                             (self.width - 8, thumb_y, 6, thumb_height))

        # Border
        pygame.draw.rect(browser_surface, (80, 80, 80), (0, 0, self.width, self.height), 2)

        surface.blit(browser_surface, (self.x, self.y))

    @property
    def selected_index(self) -> int:
        """Currently selected mode index."""
        return self._selected_index
