import pygame
import math

smoothed_audio_level = 0.0
frame_toggle = 0

def setup(screen, etc):
    global blue_layer
    width = int(etc.xres)
    height = int(etc.yres)
    blue_layer = pygame.Surface((width, height))
    blue_layer.set_colorkey((0, 0, 0))

def draw(screen, etc):
    global smoothed_audio_level, frame_toggle, blue_layer

    etc.color_picker_bg(etc.knob5)
    width = int(etc.xres)
    height = int(etc.yres)
    t = pygame.time.get_ticks() * 0.001
    frame_toggle = (frame_toggle + 1) % 2

    # --- Params ---
    freq = 2 + etc.knob1 * 10
    base_speed = etc.knob2 * 2
    red_speed = base_speed * 0.95
    blue_speed = base_speed * 1.1
    block = 16

    # --- Audio smoothing ---
    raw_audio = sum(abs(s) for s in etc.audio_in[-10:]) / 10
    target_level = min(raw_audio / 32768.0, 1.0)
    smoothing = 0.05
    smoothed_audio_level = (1 - smoothing) * smoothed_audio_level + smoothing * target_level

    red_distortion_strength = smoothed_audio_level * 1.5
    blue_distortion_strength = smoothed_audio_level * 2.0

    # --- Palette ---
    base_palette_pos = (etc.knob4 + smoothed_audio_level * 1) % 1.0
    red_offset = 0.0
    blue_offset = 0.5
    color_range = 0.1 + etc.knob5 * 0.9

    two_pi = 2 * math.pi
    norm_factor = two_pi / width
    diag_scale = 1 / math.sqrt(2)

    palette_cache = {}
    red_distort_y = {}
    blue_distort_y = {}
    for y in range(0, height, block):
        red_distort_y[y] = math.sin(y * 0.025 + t * red_speed)
        blue_distort_y[y] = math.sin(t * blue_speed + y * 0.02)

    # --- RED LAYER ---
    for x_index, x in enumerate(range(0, width, block)):
        if x_index % 2 != frame_toggle:
            continue
        norm_x = x * norm_factor
        for y in range(0, height, block):
            y_distort = red_distort_y[y]
            phase = freq * (norm_x + y_distort * red_distortion_strength) + t * red_speed
            fade = (math.sin(phase) + 1) / 2
            palette_pos = (base_palette_pos + red_offset + fade * color_range) % 1.0
            palette_pos = round(palette_pos, 2)
            if palette_pos not in palette_cache:
                palette_cache[palette_pos] = etc.color_picker(palette_pos)
            color = palette_cache[palette_pos]
            pygame.draw.rect(screen, color, (int(x), int(y), int(block), int(block)))

    # --- BLUE LAYER ANGLE CONTROL ---
    audio_angle_offset = smoothed_audio_level * etc.knob3 * 30
    base_angle = 45 + 180 * etc.knob3
    final_angle = base_angle + audio_angle_offset
    angle = math.radians(final_angle)
    dx = math.cos(angle)
    dy = math.sin(angle)

    blue_layer.fill((0, 0, 0))
    for x in range(0, width, block):
        x_index = x // block
        if x_index % 2 != frame_toggle:
            continue
        for y in range(0, height, block):
            diag = x * dx + y * dy
            diag_norm = diag * norm_factor
            y_distort = blue_distort_y[y]
            phase = freq * diag_norm + t * blue_speed + y_distort * blue_distortion_strength * two_pi
            fade = (math.sin(phase) + 1) / 2
            palette_pos = (base_palette_pos + blue_offset + fade * color_range) % 1.0
            palette_pos = round(palette_pos, 2)
            if palette_pos not in palette_cache:
                palette_cache[palette_pos] = etc.color_picker(palette_pos)
            color = palette_cache[palette_pos]
            pygame.draw.rect(blue_layer, color, (int(x), int(y), int(block), int(block)))

    screen.blit(blue_layer, (0, 0), special_flags=pygame.BLEND_ADD)
