"""Color Bars

Audio-reactive vertical color bars.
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


def setup(eyesy):
    """Called once when mode is loaded."""
    pass


def draw(eyesy):
    """Called every frame."""
    # Get parameters
    num_bars = 5 + int(eyesy.knob1 * 25)  # 5-30 bars
    bar_width_ratio = 0.5 + eyesy.knob2 * 0.5  # 0.5-1.0 of available space
    base_hue = eyesy.knob3
    hue_spread = eyesy.knob4  # 0-1 spread across bars
    fade_amount = eyesy.knob5  # 0 = no fade, 1 = heavy fade (only visible with persist on)

    # Screen dimensions
    width = eyesy.screen.get_width()
    height = eyesy.screen.get_height()

    # Optional fade effect (only meaningful when persist is on)
    # This lets user control trail decay without mode touching auto_clear
    if fade_amount > 0:
        fade = int(fade_amount * 40)
        fade_surface = pygame.Surface((width, height), pygame.SRCALPHA)
        fade_surface.fill((0, 0, 0, fade))
        eyesy.screen.blit(fade_surface, (0, 0))

    # Calculate bar dimensions
    bar_spacing = width / num_bars
    bar_width = int(bar_spacing * bar_width_ratio)

    # Get audio
    audio = eyesy.audio_in

    # Draw bars
    for i in range(num_bars):
        # Get audio sample for this bar
        sample_idx = int(i * len(audio) / num_bars)
        sample = abs(audio[sample_idx]) if sample_idx < len(audio) else 0

        # Calculate bar height
        bar_height = int(sample * height * 0.9)

        # Calculate position
        x = int(i * bar_spacing + (bar_spacing - bar_width) / 2)
        y = height - bar_height

        # Calculate color
        bar_hue = (base_hue + (i / num_bars) * hue_spread) % 1.0
        color = eyesy.color_picker(bar_hue)

        # Draw bar
        if bar_height > 0:
            pygame.draw.rect(
                eyesy.screen,
                color,
                (x, y, bar_width, bar_height)
            )

    # Trigger effect: flash
    trigger = eyesy.trig if hasattr(eyesy, 'trig') else getattr(eyesy, 'audio_trig', False)
    if trigger:
        flash_color = eyesy.color_picker(base_hue)
        pygame.draw.rect(eyesy.screen, flash_color, (0, 0, width, 10))
        pygame.draw.rect(eyesy.screen, flash_color, (0, height - 10, width, 10))
