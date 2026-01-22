# --- THEY WANT BLOOD BRAND ---
# EYESY OS v2 Mode
#
# Controls:
#   Knob 1: Font size (20-170)
#   Knob 2: Logo size (0.3x - 1.8x)
#   Knob 3: Logo color tint
#   Knob 4: Text color
#   Knob 5: Background selection + tint
#
# Triggers:
#   Audio trigger or MIDI note: Advance word
#   Logo appears every ~64 audio triggers (beatmatched)
#
# Setup:
#   - Drop font (.ttf/.otf) in /Font
#   - Add phrases to words.txt (one per line)
#   - Add images to /Backgrounds
#   - Add logo PNG to /Logo
# -------------------------------------------------------

import os
import pygame
import pygame.freetype
import random
import glob
import time
import math

# --- Configuration ---
TRAIL_FADE = 25           # Higher = faster fade (1-255), 25 = subtle ghosting
LOGO_TRIGGER_COUNT = 64   # Logo appears every N audio triggers
LOGO_FADE_IN_TIME = 1.0   # seconds
LOGO_HOLD_TIME = 4.0      # seconds
LOGO_FADE_OUT_TIME = 0.8  # seconds

# --- Globals ---
font = None
font_path = None
words = []
word_index = 0
current_word = "..."
last_font_size = 0

backgrounds = []  # Pre-loaded surfaces
logo = None
logo_alpha = 0
logo_state = "hidden"  # "hidden", "fading_in", "holding", "fading_out"
logo_state_start = 0
trigger_count = 0

# Trail layer
trail_layer = None
last_screen_size = (0, 0)


def setup(screen, etc):
    global font, font_path, words, current_word, backgrounds, logo
    global trail_layer, last_screen_size

    # Init freetype
    try:
        pygame.freetype.init()
    except:
        pass

    # Create trail layer
    trail_layer = pygame.Surface((etc.xres, etc.yres), pygame.SRCALPHA)
    last_screen_size = (etc.xres, etc.yres)

    # --- Load font ---
    font_files = sorted(glob.glob(etc.mode_root + '/Font/*.[ot]tf'))
    if font_files:
        font_path = font_files[0]
        print("Font: " + os.path.basename(font_path))
        try:
            font = pygame.freetype.Font(font_path, 80)
        except Exception as e:
            print("Font load failed: " + str(e))
            try:
                font = pygame.freetype.SysFont(None, 80)
            except:
                font = None
    else:
        print("No font found, using default.")
        try:
            font = pygame.freetype.SysFont(None, 80)
        except:
            font = None

    # --- Load words.txt ---
    txt_path = os.path.join(etc.mode_root, 'words.txt')
    try:
        f = open(txt_path, 'r')
        lines = [line.strip() for line in f if line.strip()]
        f.close()
        if lines:
            words[:] = lines
        else:
            words[:] = ["NO", "WORDS", "FOUND"]
        print("Loaded %d words" % len(words))
    except Exception as e:
        print("Error loading words.txt: " + str(e))
        words[:] = ["ERROR", "LOADING", "WORDS"]

    current_word = words[0]

    # --- Pre-load backgrounds ---
    bg_paths = sorted(glob.glob(os.path.join(etc.mode_root, "Backgrounds", "*.*")))
    for path in bg_paths:
        try:
            surf = pygame.image.load(path).convert()
            backgrounds.append(surf)
        except:
            pass
    if backgrounds:
        print("Loaded %d backgrounds" % len(backgrounds))

    # --- Load logo ---
    logo_files = sorted(glob.glob(os.path.join(etc.mode_root, "Logo", "*.png")))
    if logo_files:
        try:
            logo = pygame.image.load(logo_files[0]).convert_alpha()
            print("Logo: " + os.path.basename(logo_files[0]))
        except Exception as e:
            print("Error loading logo: " + str(e))
            logo = None


def draw(screen, etc):
    global font, font_path, words, word_index, current_word, last_font_size
    global backgrounds, logo, logo_alpha, logo_state, logo_state_start
    global trigger_count, trail_layer, last_screen_size

    now = time.time()

    # Recreate trail layer if screen size changed
    if (etc.xres, etc.yres) != last_screen_size:
        trail_layer = pygame.Surface((etc.xres, etc.yres), pygame.SRCALPHA)
        last_screen_size = (etc.xres, etc.yres)

    # --- Background color ---
    # color_picker_bg sets etc.bg_color, doesn't return a value
    try:
        etc.color_picker_bg(etc.knob5)
        bg_color = etc.bg_color
    except:
        bg_color = (0, 0, 0)

    # --- Draw solid background ---
    screen.fill(bg_color)

    # --- Draw background image ---
    if backgrounds:
        idx = int(etc.knob5 * (len(backgrounds) - 1))
        idx = max(0, min(idx, len(backgrounds) - 1))
        bg_surf = backgrounds[idx]
        img_w, img_h = bg_surf.get_size()

        scale = max(float(etc.xres) / float(img_w), float(etc.yres) / float(img_h))
        new_w = int(img_w * scale)
        new_h = int(img_h * scale)
        try:
            scaled = pygame.transform.smoothscale(bg_surf, (new_w, new_h))
        except:
            scaled = pygame.transform.scale(bg_surf, (new_w, new_h))

        rect = scaled.get_rect()
        rect.centerx = etc.xres // 2
        rect.centery = etc.yres // 2
        screen.blit(scaled, rect)

        # Tint overlay
        tint_surface = pygame.Surface((etc.xres, etc.yres), pygame.SRCALPHA)
        tint_surface.fill(bg_color + (255,))
        tint_surface.set_alpha(120)
        try:
            screen.blit(tint_surface, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        except:
            screen.blit(tint_surface, (0, 0))

    # --- Fade trail layer for ghosting effect ---
    fade_surf = pygame.Surface((etc.xres, etc.yres), pygame.SRCALPHA)
    fade_surf.fill((TRAIL_FADE, TRAIL_FADE, TRAIL_FADE, TRAIL_FADE))
    trail_layer.blit(fade_surf, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)

    # --- Font size control ---
    new_font_size = int(20 + etc.knob1 * 150)
    if new_font_size != last_font_size:
        last_font_size = new_font_size
        try:
            if font:
                font.size = new_font_size
            else:
                font = pygame.freetype.Font(font_path, new_font_size)
        except:
            try:
                font = pygame.freetype.Font(font_path, new_font_size)
            except:
                font = None

    # --- Advance word on trigger ---
    triggered = False
    try:
        if etc.audio_trig or etc.midi_note_new:
            word_index = (word_index + 1) % len(words)
            current_word = words[word_index]
            triggered = True
    except:
        pass

    # --- Count triggers for logo ---
    if triggered:
        trigger_count += 1
        if trigger_count >= LOGO_TRIGGER_COUNT and logo_state == "hidden":
            logo_state = "fading_in"
            logo_state_start = now
            trigger_count = 0

    # --- Logo state machine ---
    if logo_state == "fading_in":
        elapsed = now - logo_state_start
        logo_alpha = int(255 * min(elapsed / LOGO_FADE_IN_TIME, 1.0))
        if elapsed >= LOGO_FADE_IN_TIME:
            logo_state = "holding"
            logo_state_start = now
            logo_alpha = 255
    elif logo_state == "holding":
        if now - logo_state_start >= LOGO_HOLD_TIME:
            logo_state = "fading_out"
            logo_state_start = now
    elif logo_state == "fading_out":
        elapsed = now - logo_state_start
        logo_alpha = int(255 * (1.0 - min(elapsed / LOGO_FADE_OUT_TIME, 1.0)))
        if elapsed >= LOGO_FADE_OUT_TIME:
            logo_state = "hidden"
            logo_alpha = 0

    # --- Text color ---
    try:
        color = etc.color_picker(etc.knob4)
    except:
        color = (255, 255, 255)

    # --- Render text onto trail layer ---
    try:
        if font:
            rect = font.get_rect(current_word)
            left = int((etc.xres - rect.width) / 2)
            top = int((etc.yres - rect.height) / 2)
            font.render_to(trail_layer, (left, top), current_word, color)
    except:
        pass

    # --- Render logo onto trail layer ---
    if logo and logo_alpha > 0:
        scale_factor = 0.3 + etc.knob2 * 1.5
        lw = int(logo.get_width() * scale_factor)
        lh = int(logo.get_height() * scale_factor)
        try:
            logo_scaled = pygame.transform.smoothscale(logo, (lw, lh))
        except:
            logo_scaled = pygame.transform.scale(logo, (lw, lh))

        try:
            tint = etc.color_picker(etc.knob3)
        except:
            tint = (255, 255, 255)
        tinted_logo = logo_scaled.copy()
        tint_surface = pygame.Surface(logo_scaled.get_size(), pygame.SRCALPHA)
        tint_surface.fill(tint + (0,))
        try:
            tinted_logo.blit(tint_surface, (0, 0), special_flags=pygame.BLEND_RGBA_ADD)
        except:
            pass

        try:
            tinted_logo.set_alpha(logo_alpha)
        except:
            pass

        rect = tinted_logo.get_rect()
        rect.centerx = etc.xres // 2
        rect.centery = etc.yres // 2
        trail_layer.blit(tinted_logo, rect)

    # --- Composite trail layer onto screen ---
    screen.blit(trail_layer, (0, 0))
