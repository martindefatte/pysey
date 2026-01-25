"""Circle Grid

A grid of circles that react to audio.
Compatible with real EYESY hardware (OS v2.3).

Knobs:
- Knob1: Grid size (number of circles)
- Knob2: Circle base size
- Knob3: Color/Hue
- Knob4: Audio reactivity
- Knob5: Rotation
"""
import pygame
import math


# State
rotation = 0


def setup(screen, etc):
    """Called once when mode is loaded."""
    global rotation
    rotation = 0


def draw(screen, etc):
    """Called every frame."""
    global rotation

    # Get parameters
    grid_size = 3 + int(etc.knob1 * 10)  # 3-13 circles per row
    base_radius = 10 + etc.knob2 * 50  # 10-60 base radius
    hue = etc.knob3
    audio_react = etc.knob4 * 2  # 0-2 reactivity
    rotation_speed = (etc.knob5 - 0.5) * 0.1  # -0.05 to 0.05

    # Update rotation
    rotation += rotation_speed

    # Screen dimensions
    width = screen.get_width()
    height = screen.get_height()

    # Calculate grid spacing
    spacing_x = width / (grid_size + 1)
    spacing_y = height / (grid_size + 1)

    # Get audio data (int16 scale: -32768 to 32767 on hardware)
    audio = etc.audio_in

    # Draw circles
    for row in range(grid_size):
        for col in range(grid_size):
            # Calculate position with rotation
            cx = spacing_x * (col + 1)
            cy = spacing_y * (row + 1)

            # Rotate around center
            dx = cx - width / 2
            dy = cy - height / 2
            dist = math.sqrt(dx * dx + dy * dy)
            angle = math.atan2(dy, dx) + rotation

            px = int(width / 2 + dist * math.cos(angle))
            py = int(height / 2 + dist * math.sin(angle))

            # Calculate radius based on audio
            # Normalize from int16 scale to 0-1 range
            index = (row * grid_size + col) % len(audio)
            sample = abs(audio[index]) / 32767.0 if index < len(audio) else 0
            radius = int(base_radius + sample * base_radius * audio_react)

            # Color variation based on position
            circle_hue = (hue + row * 0.05 + col * 0.03) % 1.0
            color = etc.color_picker(circle_hue)

            # Draw circle
            if radius > 0:
                pygame.draw.circle(screen, color, (px, py), radius)

    # Trigger effect: draw a flash ring
    if etc.audio_trig:
        pygame.draw.circle(
            screen,
            etc.color_picker(hue),
            (width // 2, height // 2),
            int(min(width, height) * 0.4),
            3
        )
