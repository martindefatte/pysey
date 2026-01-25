"""Audio Waveform Display

A simple mode that displays the audio waveform.
Compatible with real EYESY hardware (OS v2.3).

Knobs:
- Knob1: Waveform height
- Knob2: Line thickness
- Knob3: Hue (color)
- Knob4: Vertical position
- Knob5: Background brightness
"""
import pygame


def setup(screen, etc):
    """Called once when mode is loaded."""
    pass


def draw(screen, etc):
    """Called every frame."""
    # Get parameters from knobs
    # Height divisor: smaller = taller waveform (matching C&G's /90 approach)
    height_div = 30 + (1 - etc.knob1) * 150  # Range: 30-180
    thickness = max(1, int(etc.knob2 * 5))  # 1-5 pixels
    hue = etc.knob3
    y_offset = int((etc.knob4 - 0.5) * 400)  # -200 to +200
    bg_brightness = int(etc.knob5 * 40)  # 0-40

    # Background - only clear if auto_clear is enabled (persist OFF)
    if etc.auto_clear:
        screen.fill((bg_brightness, bg_brightness, bg_brightness))

    # Get screen dimensions
    width = screen.get_width()
    height = screen.get_height()
    center_y = height // 2 + y_offset

    # Get color from color picker
    color = etc.color_picker(hue)

    # Get audio samples (int16 scale: -32768 to 32767 on hardware)
    audio = etc.audio_in

    # Draw waveform
    # Divide audio values to bring into screen coordinate range
    # This matches how official C&G modes handle audio_in
    points = []
    num_samples = len(audio)
    for i in range(num_samples):
        x = int(i * width / num_samples)
        # Divide audio by height_div to convert from int16 scale to pixels
        y = int(center_y - audio[i] / height_div)
        points.append((x, y))

    # Draw as connected lines
    if len(points) >= 2:
        pygame.draw.lines(screen, color, False, points, thickness)

    # Draw center line (subtle)
    pygame.draw.line(
        screen,
        (50, 50, 50),
        (0, center_y),
        (width, center_y),
        1
    )

    # Flash on trigger
    if etc.audio_trig:
        pygame.draw.rect(screen, color, (0, 0, width, 5))
