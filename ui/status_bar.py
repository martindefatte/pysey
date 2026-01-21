"""Status bar UI component for EYESY emulator."""
import pygame
from typing import Optional


class StatusBar:
    """Displays status information at top or bottom of screen.

    Shows: FPS, current mode, OS version, controller type, audio status.
    """

    def __init__(
        self,
        width: int = 1280,
        height: int = 30,
        position: str = "top",
    ):
        self.width = width
        self.height = height
        self.position = position  # "top" or "bottom"

        # Colors
        self.bg_color = (0, 0, 0, 180)  # Semi-transparent black
        self.text_color = (255, 255, 255)
        self.accent_color = (0, 255, 128)  # Green accent

        # Font
        self._font: Optional[pygame.font.Font] = None

        # Status values
        self.fps = 0.0
        self.mode_name = ""
        self.os_version = ""
        self.controller = ""
        self.audio_source = ""
        self.audio_level = 0.0

    def init(self) -> None:
        """Initialize font (call after pygame.init)."""
        pygame.font.init()
        self._font = pygame.font.SysFont("monospace", 14)

    def render(self, surface: pygame.Surface, screen_height: int = 720) -> None:
        """Render status bar to surface.

        Args:
            surface: Surface to render to
            screen_height: Full screen height (for bottom positioning)
        """
        if self._font is None:
            self.init()

        # Calculate position
        if self.position == "top":
            y = 0
        else:
            y = screen_height - self.height

        # Draw background
        bar_surface = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        bar_surface.fill(self.bg_color)

        # Build status text
        left_text = f"FPS: {self.fps:.0f}  |  Mode: {self.mode_name}  |  OS: {self.os_version}"
        right_text = f"Ctrl: {self.controller}  |  Audio: {self.audio_source}"

        # Render left-aligned text
        left_surf = self._font.render(left_text, True, self.text_color)
        bar_surface.blit(left_surf, (10, (self.height - left_surf.get_height()) // 2))

        # Render right-aligned text
        right_surf = self._font.render(right_text, True, self.text_color)
        right_x = self.width - right_surf.get_width() - 10
        bar_surface.blit(right_surf, (right_x, (self.height - right_surf.get_height()) // 2))

        # Draw audio level indicator (small bar)
        level_width = 50
        level_height = 8
        level_x = right_x - level_width - 20
        level_y = (self.height - level_height) // 2

        # Background
        pygame.draw.rect(bar_surface, (50, 50, 50),
                         (level_x, level_y, level_width, level_height))
        # Level
        fill_width = int(level_width * min(1.0, self.audio_level))
        if fill_width > 0:
            color = self.accent_color if self.audio_level < 0.8 else (255, 100, 100)
            pygame.draw.rect(bar_surface, color,
                             (level_x, level_y, fill_width, level_height))

        # Blit to main surface
        surface.blit(bar_surface, (0, y))

    def set_fps(self, fps: float) -> None:
        """Update FPS display."""
        self.fps = fps

    def set_mode(self, name: str) -> None:
        """Update mode name display."""
        self.mode_name = name[:30]  # Truncate long names

    def set_os(self, version: str) -> None:
        """Update OS version display."""
        self.os_version = version

    def set_controller(self, name: str) -> None:
        """Update controller name display."""
        self.controller = name

    def set_audio(self, source: str, level: float) -> None:
        """Update audio status."""
        self.audio_source = source[:20]
        self.audio_level = level
