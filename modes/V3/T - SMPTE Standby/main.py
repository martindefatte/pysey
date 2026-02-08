# --- SMPTE STANDBY ---
# EYESY OS v3 Mode - Pre-show test pattern with logo overlay
#
# Copyright (c) 2026, Martin Defatte
# All rights reserved.
#
# Redistribution and use in source and binary forms, with or without
# modification, are permitted provided that the following conditions are met:
#
# 1. Redistributions of source code must retain the above copyright notice,
#    this list of conditions and the following disclaimer.
#
# 2. Redistributions in binary form must reproduce the above copyright notice,
#    this list of conditions and the following disclaimer in the documentation
#    and/or other materials provided with the distribution.
#
# THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
# AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
# ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
# LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
# CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
# SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
# INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
# CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
# ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
# POSSIBILITY OF SUCH DAMAGE.
#
# Controls:
#   Knob 1: Scroll speed (0 = static, full = fast vertical drift)
#   Knob 2: Logo/text base size (0.3x to 1.5x)
#   Knob 3: Logo/text color tint (color_picker)
#   Knob 4: (unused - reserved for future use)
#   Knob 5: Scanline intensity (0 = clean, full = heavy CRT scanlines)
#
# Triggers:
#   Audio / MIDI: Logo pops to ~1.5x, decays back.
#                 In text mode, also cycles to next word.
# -------------------------------------------------------

import os
import random
import glob
import pygame

# --- Configuration ---
TRIGGER_DECAY = 0.92        # Per-frame decay for trigger growth
TRIGGER_SCALE_AMOUNT = 0.5  # Max scale increase on trigger (1.0x -> 1.5x)
SCROLL_MAX_SPEED = 5.0      # Max scroll speed at K1=1 (pixels per frame)
SCANLINE_SPACING = 3        # Pixels between scanline lines
SCANLINE_BASE_ALPHA = 80    # Scanline line darkness (0-255)
FONT_SIZE = 48              # Text mode font size (px)

# Ghost transmission effect (frame-based with randomness)
GHOST_COOLDOWN_MIN = 450      # ~15 seconds minimum between ghosts
GHOST_COOLDOWN_MAX = 1200     # ~40 seconds maximum between ghosts
GHOST_DURATION_FRAMES = 90    # ~3 seconds for the ghost animation
GHOST_MAX_OFFSET = 50         # Max leftward drift in pixels
GHOST_ALPHA = 35              # Ghost opacity (~14%)

# --- Globals ---
smpte_surface = None
scanline_surface = None
logo = None
words = []
word_index = 0
use_text = False
font = None
scroll_y = 0.0
trigger_scale = 0.0
frame_count = 0
ghost_frame = 0       # 0 = inactive, >0 = frames into ghost animation
next_ghost_at = 0     # frame_count when next ghost should start


def _build_smpte(w, h):
    """Pre-render SMPTE color bars onto a new surface."""
    surf = pygame.Surface((w, h))
    surf.fill((0, 0, 0))

    top_height = int(h * 0.67)
    mid_height = int(h * 0.08)
    bot_height = h - top_height - mid_height

    # Top section: 7 main color bars (75% intensity)
    top_colors = [
        (192, 192, 192),  # Gray
        (192, 192, 0),    # Yellow
        (0, 192, 192),    # Cyan
        (0, 192, 0),      # Green
        (192, 0, 192),    # Magenta
        (192, 0, 0),      # Red
        (0, 0, 192),      # Blue
    ]
    bar_width = w // 7
    for i, color in enumerate(top_colors):
        x = i * bar_width
        bw = bar_width if i < 6 else (w - x)
        pygame.draw.rect(surf, color, (x, 0, bw, top_height))

    # Middle section: reverse bars
    mid_colors = [
        (0, 0, 192),      # Blue
        (19, 19, 19),     # Black
        (192, 0, 192),    # Magenta
        (19, 19, 19),     # Black
        (0, 192, 192),    # Cyan
        (19, 19, 19),     # Black
        (192, 192, 192),  # Gray
    ]
    mid_y = top_height
    for i, color in enumerate(mid_colors):
        x = i * bar_width
        bw = bar_width if i < 6 else (w - x)
        pygame.draw.rect(surf, color, (x, mid_y, bw, mid_height))

    # Bottom section: PLUGE + black reference
    bot_y = top_height + mid_height
    section_width = w // 7

    # -I (dark blue-purple)
    pygame.draw.rect(surf, (0, 33, 76), (0, bot_y, section_width, bot_height))
    # White (100%)
    pygame.draw.rect(surf, (255, 255, 255), (section_width, bot_y, section_width, bot_height))
    # +Q (dark purple)
    pygame.draw.rect(surf, (50, 0, 106), (section_width * 2, bot_y, section_width, bot_height))
    # Main black
    pluge_width = section_width * 4 // 3
    pygame.draw.rect(surf, (19, 19, 19), (section_width * 3, bot_y, pluge_width, bot_height))
    # Sub-black (3.5%)
    sub_black_x = section_width * 3 + pluge_width
    pygame.draw.rect(surf, (9, 9, 9), (sub_black_x, bot_y, pluge_width // 3, bot_height))
    # Reference black (7.5%)
    ref_black_x = sub_black_x + pluge_width // 3
    pygame.draw.rect(surf, (19, 19, 19), (ref_black_x, bot_y, pluge_width // 3, bot_height))
    # Super black (11.5%)
    super_black_x = ref_black_x + pluge_width // 3
    remaining = w - super_black_x
    pygame.draw.rect(surf, (29, 29, 29), (super_black_x, bot_y, remaining, bot_height))

    return surf


def _build_scanlines(w, h):
    """Pre-render CRT scanline overlay."""
    surf = pygame.Surface((w, h), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 0))
    for y in range(0, h, SCANLINE_SPACING):
        pygame.draw.line(surf, (0, 0, 0, SCANLINE_BASE_ALPHA), (0, y), (w, y))
    return surf


def setup(screen, eyesy):
    global smpte_surface, scanline_surface
    global logo, words, word_index, use_text, font

    w = eyesy.xres
    h = eyesy.yres

    # Pre-render SMPTE bars and scanlines
    smpte_surface = _build_smpte(w, h)
    scanline_surface = _build_scanlines(w, h)

    # --- Load logo PNG ---
    logo = None
    use_text = False
    logo_files = sorted(glob.glob(os.path.join(eyesy.mode_root, "Logo", "*.png")))
    if logo_files:
        try:
            logo = pygame.image.load(logo_files[0]).convert_alpha()
            print("SMPTE Standby: Logo loaded - " + os.path.basename(logo_files[0]))
        except Exception as e:
            print("SMPTE Standby: Logo load failed - " + str(e))
            logo = None

    # --- Load words.txt (fallback if no logo) ---
    if logo is None:
        words_path = os.path.join(eyesy.mode_root, "words.txt")
        try:
            f = open(words_path, "r")
            lines = [line.strip() for line in f if line.strip()]
            f.close()
            if lines:
                words[:] = lines
                use_text = True
                word_index = 0
                print("SMPTE Standby: Text mode - %d lines" % len(words))
            else:
                words[:] = []
                use_text = False
                print("SMPTE Standby: No logo, empty words.txt - bars only")
        except Exception as e:
            words[:] = []
            use_text = False
            print("SMPTE Standby: No logo, no words.txt - bars only")

    # --- Load font (for text mode) ---
    font = None
    if use_text:
        font_files = sorted(glob.glob(os.path.join(eyesy.mode_root, "font", "*.[ot]tf")))
        if font_files:
            try:
                font = pygame.font.Font(font_files[0], FONT_SIZE)
                print("SMPTE Standby: Font loaded - " + os.path.basename(font_files[0]))
            except Exception as e:
                print("SMPTE Standby: Font load failed - " + str(e))
                font = pygame.font.Font(None, FONT_SIZE)
        else:
            font = pygame.font.Font(None, FONT_SIZE)


def draw(screen, eyesy):
    global scroll_y, trigger_scale, word_index, frame_count, ghost_frame

    if smpte_surface is None:
        return

    w = eyesy.xres
    h = eyesy.yres
    screen = screen
    frame_count += 1

    # --- Handle trigger ---
    if eyesy.trig:
        trigger_scale = 1.0
        # Cycle text on trigger
        if use_text and words:
            word_index = (word_index + 1) % len(words)

    # --- Decay trigger ---
    trigger_scale *= TRIGGER_DECAY
    if trigger_scale < 0.01:
        trigger_scale = 0.0

    # --- Ghost transmission timing (random intervals) ---
    global next_ghost_at
    if next_ghost_at == 0:
        # Initialize first ghost timing
        next_ghost_at = frame_count + random.randint(GHOST_COOLDOWN_MIN, GHOST_COOLDOWN_MAX)
    if ghost_frame == 0 and frame_count >= next_ghost_at:
        ghost_frame = 1  # Start ghost animation
    if ghost_frame > 0:
        ghost_frame += 1
        if ghost_frame > GHOST_DURATION_FRAMES:
            ghost_frame = 0  # End ghost animation
            # Schedule next ghost at random interval
            next_ghost_at = frame_count + random.randint(GHOST_COOLDOWN_MIN, GHOST_COOLDOWN_MAX)

    # --- Scroll SMPTE bars ---
    scroll_speed = eyesy.knob1 * SCROLL_MAX_SPEED
    if scroll_speed < 0.05:
        # K1 at zero: snap to static
        scroll_y = 0.0
    else:
        # Scroll upward
        scroll_y = (scroll_y - scroll_speed) % float(h)

    # Blit SMPTE bars with seamless vertical wrap
    screen.blit(smpte_surface, (0, int(scroll_y)))
    screen.blit(smpte_surface, (0, int(scroll_y) - h))

    # --- Ghost transmission effect ---
    if ghost_frame > 0:
        # Progress: 0.0 to 1.0 over duration
        progress = float(ghost_frame) / float(GHOST_DURATION_FRAMES)
        # Ease out then back: drift left for first half, return for second half
        if progress < 0.5:
            # Ease out (slow start, accelerate)
            t = progress * 2.0  # 0 to 1 over first half
            ghost_x = int(GHOST_MAX_OFFSET * t * t)  # quadratic ease-in
            ghost_alpha = int(GHOST_ALPHA * (1.0 - t * 0.3))  # slight fade
        else:
            # Ease back (quick return)
            t = (progress - 0.5) * 2.0  # 0 to 1 over second half
            ghost_x = int(GHOST_MAX_OFFSET * (1.0 - t))  # linear return
            ghost_alpha = int(GHOST_ALPHA * 0.7 * (1.0 - t))  # fade to 0
        if ghost_alpha > 0:
            smpte_surface.set_alpha(ghost_alpha)
            screen.blit(smpte_surface, (-ghost_x, int(scroll_y) + 8))
            screen.blit(smpte_surface, (-ghost_x, int(scroll_y) - h + 8))
            smpte_surface.set_alpha(255)

    # --- Get tint color ---
    try:
        tint = eyesy.color_picker(eyesy.knob3)
    except:
        tint = (255, 255, 255)

    # --- Compute scale ---
    base_scale = 0.3 + eyesy.knob2 * 1.2  # 0.3x to 1.5x
    final_scale = base_scale * (1.0 + trigger_scale * TRIGGER_SCALE_AMOUNT)

    # --- Render logo or text directly to screen ---
    if logo is not None:
        lw = int(logo.get_width() * final_scale)
        lh = int(logo.get_height() * final_scale)
        if lw > 0 and lh > 0:
            logo_scaled = pygame.transform.scale(logo, (lw, lh))

            # Colorize: BLEND_RGBA_MULT on intermediate surface
            tint_surf = pygame.Surface(logo_scaled.get_size(), pygame.SRCALPHA)
            tint_surf.fill(tint + (255,))
            logo_scaled.blit(tint_surf, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)

            # Center on screen
            lx = (w - lw) // 2
            ly = (h - lh) // 2
            screen.blit(logo_scaled, (lx, ly))

    elif use_text and font and words:
        current_word = words[word_index]
        try:
            text_surf = font.render(current_word, True, tint)
            text_rect = text_surf.get_rect()
            # Scale text
            tw = int(text_rect.width * final_scale)
            th = int(text_rect.height * final_scale)
            if tw > 0 and th > 0:
                scaled_text = pygame.transform.scale(text_surf, (tw, th))
                tx = (w - tw) // 2
                ty = (h - th) // 2
                screen.blit(scaled_text, (tx, ty))
        except:
            pass

    # --- Scanlines ---
    k5 = eyesy.knob5
    if k5 > 0.01:
        scanline_alpha = int(k5 * 255)
        scanline_surface.set_alpha(scanline_alpha)
        screen.blit(scanline_surface, (0, 0))
