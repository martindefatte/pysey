"""Color Bars

Audio-reactive vertical color bars.
Compatible with real EYESY hardware (OS v2.3).

Knobs:
- Knob1: Number of bars
- Knob2: Bar width
- Knob3: Base hue
- Knob4: Hue spread
- Knob5: Fade amount (when persist is on)

Note: Persistence/trails controlled by user via P key (persist toggle),
not by the mode. This matches C&G hardware behavior.
"""
import pygame


def setup(screen, etc):
    """Called once when mode is loaded."""
    pass


def draw(screen, etc):
    """Called every frame."""
    # Get parameters
    num_bars = 5 + int(etc.knob1 * 25)  # 5-30 bars
    bar_width_ratio = 0.5 + etc.knob2 * 0.5  # 0.5-1.0 of available space
    base_hue = etc.knob3
    hue_spread = etc.knob4  # 0-1 spread across bars
    fade_amount = etc.knob5  # 0 = no fade, 1 = heavy fade (only visible with persist on)

    # Screen dimensions
    width = screen.get_width()
    height = screen.get_height()

    # Optional fade effect (only meaningful when persist is on)
    # This lets user control trail decay without mode touching auto_clear
    if fade_amount > 0:
        fade = int(fade_amount * 40)
        fade_surface = pygame.Surface((width, height), pygame.SRCALPHA)
        fade_surface.fill((0, 0, 0, fade))
        screen.blit(fade_surface, (0, 0))

    # Calculate bar dimensions
    bar_spacing = width / num_bars
    bar_width = int(bar_spacing * bar_width_ratio)

    # Get audio (int16 scale: -32768 to 32767 on hardware)
    audio = etc.audio_in

    # Draw bars
    for i in range(num_bars):
        # Get audio sample for this bar
        sample_idx = int(i * len(audio) / num_bars)
        sample = abs(audio[sample_idx]) if sample_idx < len(audio) else 0

        # Convert from int16 scale to normalized (0-1) for height calculation
        # Divide by ~32767 to normalize, similar to how C&G modes divide by 90
        normalized_sample = sample / 32767.0

        # Calculate bar height
        bar_height = int(normalized_sample * height * 0.9)

        # Calculate position
        x = int(i * bar_spacing + (bar_spacing - bar_width) / 2)
        y = height - bar_height

        # Calculate color
        bar_hue = (base_hue + (float(i) / num_bars) * hue_spread) % 1.0
        color = etc.color_picker(bar_hue)

        # Draw bar
        if bar_height > 0:
            pygame.draw.rect(
                screen,
                color,
                (x, y, bar_width, bar_height)
            )

    # Trigger effect: flash
    if etc.audio_trig:
        flash_color = etc.color_picker(base_hue)
        pygame.draw.rect(screen, flash_color, (0, 0, width, 10))
        pygame.draw.rect(screen, flash_color, (0, height - 10, width, 10))
