"""Audio level meter UI component."""
import pygame
from typing import Tuple


class AudioMeter:
    """VU-style audio level meter.

    Displays left/right channel levels with peak hold.
    """

    def __init__(
        self,
        x: int = 10,
        y: int = 50,
        width: int = 20,
        height: int = 200,
        stereo: bool = True,
    ):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.stereo = stereo

        # Levels (0-1)
        self._level_l = 0.0
        self._level_r = 0.0
        self._peak_l = 0.0
        self._peak_r = 0.0

        # Peak hold decay
        self._peak_decay = 0.995
        self._peak_hold_frames = 30
        self._peak_hold_counter_l = 0
        self._peak_hold_counter_r = 0

        # Colors
        self.bg_color = (30, 30, 30, 200)
        self.meter_color_low = (0, 200, 0)     # Green
        self.meter_color_mid = (200, 200, 0)   # Yellow
        self.meter_color_high = (200, 0, 0)    # Red
        self.peak_color = (255, 255, 255)

    def update(self, level_l: float, level_r: float = None) -> None:
        """Update meter levels.

        Args:
            level_l: Left channel level (0-1)
            level_r: Right channel level (0-1), uses level_l if None
        """
        if level_r is None:
            level_r = level_l

        self._level_l = min(1.0, level_l)
        self._level_r = min(1.0, level_r)

        # Update peaks with hold
        if self._level_l >= self._peak_l:
            self._peak_l = self._level_l
            self._peak_hold_counter_l = self._peak_hold_frames
        else:
            self._peak_hold_counter_l -= 1
            if self._peak_hold_counter_l <= 0:
                self._peak_l *= self._peak_decay

        if self._level_r >= self._peak_r:
            self._peak_r = self._level_r
            self._peak_hold_counter_r = self._peak_hold_frames
        else:
            self._peak_hold_counter_r -= 1
            if self._peak_hold_counter_r <= 0:
                self._peak_r *= self._peak_decay

    def render(self, surface: pygame.Surface) -> None:
        """Render meter to surface."""
        # Create meter surface
        total_width = self.width * 2 + 4 if self.stereo else self.width
        meter_surface = pygame.Surface((total_width + 4, self.height + 4), pygame.SRCALPHA)
        meter_surface.fill(self.bg_color)

        # Render left channel
        self._render_channel(meter_surface, 2, 2, self._level_l, self._peak_l)

        # Render right channel (if stereo)
        if self.stereo:
            self._render_channel(meter_surface, self.width + 6, 2, self._level_r, self._peak_r)

        surface.blit(meter_surface, (self.x, self.y))

    def _render_channel(
        self,
        surface: pygame.Surface,
        x: int,
        y: int,
        level: float,
        peak: float
    ) -> None:
        """Render a single channel meter."""
        # Background
        pygame.draw.rect(surface, (50, 50, 50), (x, y, self.width, self.height))

        # Level bar (from bottom)
        level_height = int(self.height * level)
        if level_height > 0:
            # Draw gradient segments
            segments = 20
            segment_height = self.height // segments

            for i in range(segments):
                seg_bottom = self.height - (i * segment_height)
                seg_top = seg_bottom - segment_height

                # Check if this segment should be filled
                fill_level = self.height - level_height
                if seg_top >= fill_level:
                    # Determine color based on position
                    ratio = i / segments
                    if ratio < 0.6:
                        color = self.meter_color_low
                    elif ratio < 0.85:
                        color = self.meter_color_mid
                    else:
                        color = self.meter_color_high

                    pygame.draw.rect(
                        surface, color,
                        (x + 1, y + seg_top, self.width - 2, segment_height - 1)
                    )

        # Peak indicator
        peak_y = y + int(self.height * (1 - peak))
        pygame.draw.line(
            surface, self.peak_color,
            (x, peak_y), (x + self.width - 1, peak_y), 2
        )

    def set_position(self, x: int, y: int) -> None:
        """Set meter position."""
        self.x = x
        self.y = y
