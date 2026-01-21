"""Screen/display management for EYESY emulator."""
import pygame
from typing import Tuple, Optional


class ScreenManager:
    """Manages pygame display and rendering surfaces."""

    def __init__(self, width: int = 1280, height: int = 720, fullscreen: bool = False):
        self.width = width
        self.height = height
        self._fullscreen = fullscreen
        self._screen: Optional[pygame.Surface] = None
        self._mode_surface: Optional[pygame.Surface] = None

    def init(self) -> pygame.Surface:
        """Initialize pygame display.

        Returns:
            The main display surface
        """
        pygame.init()
        pygame.display.set_caption("EYESY Emulator")

        flags = pygame.DOUBLEBUF
        if self._fullscreen:
            flags |= pygame.FULLSCREEN

        self._screen = pygame.display.set_mode((self.width, self.height), flags)

        # Create a separate surface for mode rendering
        # This allows us to draw UI overlays on top
        self._mode_surface = pygame.Surface((self.width, self.height))

        return self._screen

    @property
    def screen(self) -> Optional[pygame.Surface]:
        """Main display surface."""
        return self._screen

    @property
    def mode_surface(self) -> Optional[pygame.Surface]:
        """Surface that modes draw to."""
        return self._mode_surface

    @property
    def size(self) -> Tuple[int, int]:
        """Screen dimensions."""
        return (self.width, self.height)

    @property
    def fullscreen(self) -> bool:
        """Fullscreen state."""
        return self._fullscreen

    def toggle_fullscreen(self) -> None:
        """Toggle between fullscreen and windowed mode."""
        self._fullscreen = not self._fullscreen

        flags = pygame.DOUBLEBUF
        if self._fullscreen:
            flags |= pygame.FULLSCREEN

        self._screen = pygame.display.set_mode((self.width, self.height), flags)

    def clear(self, color: Tuple[int, int, int] = (0, 0, 0)) -> None:
        """Clear the mode surface."""
        if self._mode_surface:
            self._mode_surface.fill(color)

    def present(self) -> None:
        """Copy mode surface to screen and flip display."""
        if self._screen and self._mode_surface:
            self._screen.blit(self._mode_surface, (0, 0))
            pygame.display.flip()

    def present_with_overlay(self, overlay_surface: Optional[pygame.Surface]) -> None:
        """Copy mode surface to screen, add overlay, and flip display.

        Args:
            overlay_surface: Transparent surface with UI elements
        """
        if self._screen and self._mode_surface:
            self._screen.blit(self._mode_surface, (0, 0))
            if overlay_surface:
                self._screen.blit(overlay_surface, (0, 0))
            pygame.display.flip()

    def quit(self) -> None:
        """Clean up pygame display."""
        pygame.quit()
