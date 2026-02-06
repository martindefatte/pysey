"""Circle Grid

A grid of circles that react to audio.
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


def setup(eyesy):
    """Called once when mode is loaded."""
    global rotation
    rotation = 0


def draw(eyesy):
    """Called every frame."""
    global rotation

    # Get parameters
    grid_size = 3 + int(eyesy.knob1 * 10)  # 3-13 circles per row
    base_radius = 10 + eyesy.knob2 * 50  # 10-60 base radius
    hue = eyesy.knob3
    audio_react = eyesy.knob4 * 2  # 0-2 reactivity
    rotation_speed = (eyesy.knob5 - 0.5) * 0.1  # -0.05 to 0.05

    # Update rotation
    rotation += rotation_speed

    # Screen dimensions
    width = eyesy.screen.get_width()
    height = eyesy.screen.get_height()

    # Calculate grid spacing
    spacing_x = width / (grid_size + 1)
    spacing_y = height / (grid_size + 1)

    # Get audio data
    audio = eyesy.audio_in
    audio_level = sum(abs(s) for s in audio) / len(audio) if len(audio) > 0 else 0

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
            index = (row * grid_size + col) % len(audio)
            sample = abs(audio[index]) if index < len(audio) else 0
            radius = int(base_radius + sample * base_radius * audio_react)

            # Color variation based on position
            circle_hue = (hue + row * 0.05 + col * 0.03) % 1.0
            color = eyesy.color_picker(circle_hue)

            # Draw circle
            if radius > 0:
                pygame.draw.circle(eyesy.screen, color, (px, py), radius)

    # Trigger effect: expand all circles briefly
    trigger = eyesy.trig if hasattr(eyesy, 'trig') else getattr(eyesy, 'audio_trig', False)
    if trigger:
        # Draw a flash ring
        pygame.draw.circle(
            eyesy.screen,
            eyesy.color_picker(hue),
            (width // 2, height // 2),
            int(min(width, height) * 0.4),
            3
        )
