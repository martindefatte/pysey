"""UI overlay manager for EYESY emulator.

Coordinates all UI components and handles overlay visibility.
"""
import pygame
from typing import Optional, List

from .status_bar import StatusBar
from .audio_meter import AudioMeter
from .virtual_knobs import VirtualKnobs
from .mode_browser import ModeBrowser
from .audio_settings import AudioSettings


class OverlayManager:
    """Manages all UI overlay components.

    Handles:
    - Status bar (always visible when overlay is on)
    - Audio meters
    - Virtual knobs (mouse controller mode)
    - Mode browser (modal)
    - Audio settings (modal)
    """

    def __init__(self, screen_width: int = 1280, screen_height: int = 720):
        self.screen_width = screen_width
        self.screen_height = screen_height

        # Overlay visibility
        self._visible = True

        # Components
        self.status_bar = StatusBar(screen_width, 30, "top")
        self.audio_meter = AudioMeter(10, 50, 20, 150, stereo=True)
        self.virtual_knobs = VirtualKnobs(screen_width, screen_height)
        self.mode_browser = ModeBrowser(screen_width, screen_height)
        self.audio_settings = AudioSettings(screen_width, screen_height)

        # Overlay surface (for transparency)
        self._surface: Optional[pygame.Surface] = None

        # Virtual knobs visibility (separate from main overlay)
        self._show_knobs = True

    def init(self) -> None:
        """Initialize all components."""
        self._surface = pygame.Surface(
            (self.screen_width, self.screen_height),
            pygame.SRCALPHA
        )
        self.status_bar.init()
        self.audio_meter  # No init needed
        self.virtual_knobs.init()
        self.mode_browser.init()
        self.audio_settings.init()

    @property
    def visible(self) -> bool:
        """Whether main overlay is visible."""
        return self._visible

    def toggle(self) -> None:
        """Toggle overlay visibility."""
        self._visible = not self._visible

    def show(self) -> None:
        """Show overlay."""
        self._visible = True

    def hide(self) -> None:
        """Hide overlay."""
        self._visible = False

    @property
    def show_knobs(self) -> bool:
        """Whether virtual knobs are shown."""
        return self._show_knobs

    @show_knobs.setter
    def show_knobs(self, value: bool) -> None:
        self._show_knobs = value

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Handle input event for UI components.

        Args:
            event: Pygame event

        Returns:
            True if event was consumed by UI
        """
        # Modal components take priority
        if self.mode_browser.visible:
            return self.mode_browser.handle_event(event)

        if self.audio_settings.visible:
            return self.audio_settings.handle_event(event)

        return False

    def has_modal_open(self) -> bool:
        """Check if any modal is open."""
        return self.mode_browser.visible or self.audio_settings.visible

    def render(
        self,
        screen: pygame.Surface,
        knob_values: List[float],
        audio_level_l: float = 0.0,
        audio_level_r: float = 0.0,
        dragging_knob: Optional[int] = None,
        selected_knob: Optional[int] = None,
    ) -> None:
        """Render overlay to screen.

        Args:
            screen: Target surface
            knob_values: List of 5 knob values
            audio_level_l: Left channel audio level
            audio_level_r: Right channel audio level
            dragging_knob: Currently dragged knob index
            selected_knob: Currently selected knob index (keyboard mode)
        """
        if self._surface is None:
            self.init()

        # Clear overlay surface
        self._surface.fill((0, 0, 0, 0))

        # Render components based on visibility
        if self._visible:
            # Status bar (always when overlay visible)
            self.status_bar.render(self._surface, self.screen_height)

            # Audio meter
            self.audio_meter.update(audio_level_l, audio_level_r)
            self.audio_meter.render(self._surface)

            # Virtual knobs
            if self._show_knobs:
                self.virtual_knobs.selected_knob = selected_knob
                self.virtual_knobs.render(
                    self._surface,
                    knob_values,
                    dragging_knob,
                    show_trigger=True
                )

        # Modal components (always rendered if visible)
        self.mode_browser.render(self._surface)
        self.audio_settings.render(self._surface)

        # Blit overlay to screen
        screen.blit(self._surface, (0, 0))

    # Convenience methods to update status bar
    def set_fps(self, fps: float) -> None:
        self.status_bar.set_fps(fps)

    def set_mode(self, name: str) -> None:
        self.status_bar.set_mode(name)

    def set_os(self, version: str) -> None:
        self.status_bar.set_os(version)

    def set_controller(self, name: str) -> None:
        self.status_bar.set_controller(name)

    def set_audio(self, source: str, level: float) -> None:
        self.status_bar.set_audio(source, level)
