"""Audio Waveform Display

A simple mode that displays the audio waveform.
Knobs:
- Knob1: Waveform height
- Knob2: Line thickness
- Knob3: Hue
- Knob4: Vertical position
- Knob5: Background brightness
"""
import pygame


def setup(eyesy):
    """Called once when mode is loaded."""
    pass


def draw(eyesy):
    """Called every frame."""
    # Get parameters from knobs
    height_scale = 100 + eyesy.knob1 * 300  # 100-400 pixels
    thickness = max(1, int(eyesy.knob2 * 5))  # 1-5 pixels
    hue = eyesy.knob3
    y_offset = int((eyesy.knob4 - 0.5) * 400)  # -200 to +200
    bg_brightness = int(eyesy.knob5 * 40)  # 0-40

    # Background
    eyesy.bg_color = (bg_brightness, bg_brightness, bg_brightness)

    # Get screen dimensions
    width = eyesy.screen.get_width()
    height = eyesy.screen.get_height()
    center_y = height // 2 + y_offset

    # Get color from color picker
    color = eyesy.color_picker(hue)

    # Get audio samples
    audio = eyesy.audio_in

    # Draw waveform
    points = []
    num_samples = len(audio)
    for i in range(num_samples):
        x = int(i * width / num_samples)
        y = int(center_y - audio[i] * height_scale)
        points.append((x, y))

    # Draw as connected lines
    if len(points) >= 2:
        pygame.draw.lines(eyesy.screen, color, False, points, thickness)

    # Draw center line (subtle)
    pygame.draw.line(
        eyesy.screen,
        (50, 50, 50),
        (0, center_y),
        (width, center_y),
        1
    )

    # Flash on trigger
    if eyesy.trig if hasattr(eyesy, 'trig') else getattr(eyesy, 'audio_trig', False):
        pygame.draw.rect(eyesy.screen, color, (0, 0, width, 5))
