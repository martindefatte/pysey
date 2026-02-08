# --- BRANDED BACKDROP ---
# EYESY OS v3 Mode
#
# Controls:
#   Knob 1: Font size (20-170)
#   Knob 2: Logo size (0.3x - 1.8x)
#   Knob 3: Logo color tint
#   Knob 4: Text color
#   Knob 5: Background selection + tint
#
# Triggers:
#   Audio onset, engine trigger, or MIDI note: Advance word (2s cooldown)
#   Position bump on every trigger for visual feedback
#   Logo appears every ~64 triggers (beatmatched)
#
# Motion:
#   Slow sine drift + spring-damped trigger bumps
#
# Setup:
#   - Drop font (.ttf/.otf) in /Font
#   - Add phrases to words.txt (one per line)
#   - Add images to /Backgrounds
#   - Add logo PNG to /Logo
# -------------------------------------------------------

import os
import pygame
import random
import glob
import time
import math

# --- Configuration ---
LOGO_TRIGGER_COUNT = 64   # Logo appears every N audio triggers
LOGO_FADE_IN_TIME = 1.0   # seconds
LOGO_HOLD_TIME = 4.0      # seconds
LOGO_FADE_OUT_TIME = 0.8  # seconds
WORD_COOLDOWN = 2.0       # minimum seconds between word changes
ONSET_THRESHOLD = 0.15    # audio peak to fire onset (0.0-1.0)
ONSET_REARM = 0.08        # peak must drop below this to rearm
DRIFT_AMOUNT_X = 30       # max horizontal drift pixels
DRIFT_AMOUNT_Y = 20       # max vertical drift pixels
BUMP_STRENGTH = 8.0       # trigger impulse magnitude
TRIGGER_SCALE_RATE = 0.015  # scale growth per frame (~2s to max at 30 FPS)
TRIGGER_SCALE_AMOUNT = 0.5  # max scale increase (1.0x -> 1.5x)
BG_TRIGGER_COUNT = 8        # background advances every N triggers
BG_MIN_SECONDS = 6.0        # minimum seconds displayed before bg can change
LOGO_ZOOM_AMOUNT = 1.0      # logo grows by this factor over its cycle (1.0 = 200%)
TEXT_FADE_DELAY = 2.0       # seconds after last trigger before text stops rendering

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
last_word_change = 0
onset_armed = True
bg_index = 0
bg_trigger_count = 0
bg_last_change = 0  # time.time() of last background change
last_trigger_time = 0
last_draw_time = 0  # For detecting mode re-entry

# Motion state
frame_count = 0
bump_x = 0.0
bump_y = 0.0
bump_vx = 0.0
bump_vy = 0.0
trigger_scale = 1.0  # starts at max (no initial growth animation)

# Cached scaled background (avoid smoothscale every frame)
cached_bg_scaled = None
cached_bg_index = -1



def setup(screen, eyesy):
    global font, font_path, words, current_word, backgrounds, logo, bg_index

    # --- Load font ---
    font_files = sorted(glob.glob(eyesy.mode_root + '/Font/*.[ot]tf'))
    if font_files:
        font_path = font_files[0]
        print("Font: " + os.path.basename(font_path))
        try:
            font = pygame.font.Font(font_path, 80)
        except Exception as e:
            print("Font load failed: " + str(e))
            font = pygame.font.Font(None, 80)
    else:
        print("No font found, using default.")
        font = pygame.font.Font(None, 80)

    # --- Load words.txt ---
    txt_path = os.path.join(eyesy.mode_root, 'words.txt')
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
    bg_paths = sorted(glob.glob(os.path.join(eyesy.mode_root, "Backgrounds", "*.*")))
    for path in bg_paths:
        try:
            surf = pygame.image.load(path).convert()
            backgrounds.append(surf)
        except:
            pass
    if backgrounds:
        print("Loaded %d backgrounds" % len(backgrounds))
        bg_index = random.randint(0, len(backgrounds) - 1)

    # --- Load logo ---
    logo_files = sorted(glob.glob(os.path.join(eyesy.mode_root, "Logo", "*.png")))
    if logo_files:
        try:
            logo = pygame.image.load(logo_files[0]).convert_alpha()
            print("Logo: " + os.path.basename(logo_files[0]))
        except Exception as e:
            print("Error loading logo: " + str(e))
            logo = None


def draw(screen, eyesy):
    global font, font_path, words, word_index, current_word, last_font_size
    global backgrounds, logo, logo_alpha, logo_state, logo_state_start
    global trigger_count
    global last_word_change, onset_armed, bg_index, bg_trigger_count, bg_last_change, last_trigger_time
    global frame_count, bump_x, bump_y, bump_vx, bump_vy, trigger_scale
    global last_draw_time, cached_bg_scaled, cached_bg_index

    screen = screen
    now = time.time()

    # --- Randomize background on mode re-entry (gap > 1 second) ---
    if last_draw_time > 0 and now - last_draw_time > 1.0 and backgrounds:
        if len(backgrounds) > 1:
            old_idx = bg_index
            while bg_index == old_idx:
                bg_index = random.randint(0, len(backgrounds) - 1)
        bg_last_change = now
        cached_bg_index = -1  # Force cache refresh
    last_draw_time = now

    # --- Background color ---
    # color_picker_bg sets eyesy.bg_color, doesn't return a value
    try:
        eyesy.color_picker_bg(eyesy.knob5)
        bg_color = eyesy.bg_color
    except:
        bg_color = (0, 0, 0)

    # --- Draw background image with color tint ---
    # Only fill if no backgrounds - the full-screen image covers everything anyway
    # This preserves previous mode content in persist mode until the image is drawn
    if not backgrounds:
        screen.fill(bg_color)

    if backgrounds:
        cur_bg_idx = bg_index % len(backgrounds)

        # Only re-scale if bg_index changed
        if cached_bg_scaled is None or cur_bg_idx != cached_bg_index:
            bg_surf = backgrounds[cur_bg_idx]
            img_w, img_h = bg_surf.get_size()
            scale = max(float(eyesy.xres) / float(img_w), float(eyesy.yres) / float(img_h))
            new_w = int(img_w * scale)
            new_h = int(img_h * scale)
            try:
                cached_bg_scaled = pygame.transform.smoothscale(bg_surf, (new_w, new_h))
            except:
                cached_bg_scaled = pygame.transform.scale(bg_surf, (new_w, new_h))
            cached_bg_index = cur_bg_idx

        # Color multiply tint - use RGB blend (no alpha) for compatibility
        scaled = cached_bg_scaled.copy()
        tint_surface = pygame.Surface(scaled.get_size())
        tint_surface.fill(bg_color)
        try:
            scaled.blit(tint_surface, (0, 0), special_flags=pygame.BLEND_RGB_MULT)
        except:
            pass

        rect = scaled.get_rect()
        rect.centerx = eyesy.xres // 2
        rect.centery = eyesy.yres // 2
        screen.blit(scaled, rect)

    # --- Font size control ---
    new_font_size = int(20 + eyesy.knob1 * 150)
    if new_font_size != last_font_size:
        last_font_size = new_font_size
        try:
            font = pygame.font.Font(font_path, new_font_size)
        except:
            font = pygame.font.Font(None, new_font_size)

    # --- Audio onset detection ---
    try:
        peak = float(max(abs(s) for s in eyesy.audio_in))
    except:
        peak = 0.0

    onset_detected = False
    if onset_armed and peak > ONSET_THRESHOLD:
        onset_detected = True
        onset_armed = False
    elif not onset_armed and peak < ONSET_REARM:
        onset_armed = True

    # --- Combined trigger (engine + MIDI + onset) ---
    any_trigger = False
    try:
        any_trigger = eyesy.trig or eyesy.midi_note_new or onset_detected
    except:
        any_trigger = onset_detected

    if any_trigger:
        last_trigger_time = now

        # Position bump + scale reset (always fires - visual feedback)
        bump_vx += random.uniform(-BUMP_STRENGTH, BUMP_STRENGTH)
        bump_vy += random.uniform(-BUMP_STRENGTH, BUMP_STRENGTH)
        trigger_scale = 0.0

        # Word advance (cooldown gated)
        if now - last_word_change >= WORD_COOLDOWN:
            word_index = (word_index + 1) % len(words)
            current_word = words[word_index]
            last_word_change = now

        # Background timing (trigger count + minimum display time)
        bg_trigger_count += 1
        if bg_trigger_count >= BG_TRIGGER_COUNT and backgrounds and (now - bg_last_change) >= BG_MIN_SECONDS:
            # Pick random next image, can't be the same
            if len(backgrounds) > 1:
                old_idx = bg_index
                while bg_index == old_idx:
                    bg_index = random.randint(0, len(backgrounds) - 1)
            bg_trigger_count = 0
            bg_last_change = now
            cached_bg_index = -1  # Force cache refresh

        # Logo timing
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
            trigger_count = 0  # Reset so it doesn't immediately retrigger

    # --- Text color ---
    try:
        color = eyesy.color_picker(eyesy.knob4)
    except:
        color = (255, 255, 255)

    # --- Text drift + bump decay ---
    frame_count += 1
    dx = math.sin(frame_count * 0.02) * DRIFT_AMOUNT_X
    dy = math.cos(frame_count * 0.015) * DRIFT_AMOUNT_Y

    bump_vx *= 0.9
    bump_vy *= 0.9
    bump_x += bump_vx
    bump_y += bump_vy
    bump_x *= 0.95
    bump_y *= 0.95

    # --- Trigger scale growth ---
    trigger_scale = min(trigger_scale + TRIGGER_SCALE_RATE, 1.0)
    text_scale = 1.0 + trigger_scale * TRIGGER_SCALE_AMOUNT

    # --- Render text directly to screen ---
    text_active = last_trigger_time > 0 and now - last_trigger_time < TEXT_FADE_DELAY
    try:
        if font and text_active:
            text_surf = font.render(current_word, True, color)
            text_rect = text_surf.get_rect()
            sw = int(text_rect.width * text_scale)
            sh = int(text_rect.height * text_scale)
            if sw > 0 and sh > 0:
                scaled_text = pygame.transform.scale(text_surf, (sw, sh))
                left = int((eyesy.xres - sw) / 2 + dx + bump_x)
                top = int((eyesy.yres - sh) / 2 + dy + bump_y)
                screen.blit(scaled_text, (left, top))
    except:
        pass

    # --- Render logo directly to screen ---
    if logo and logo_alpha > 0:
        # Ken Burns zoom: logo grows over its visible cycle
        total_logo_time = LOGO_FADE_IN_TIME + LOGO_HOLD_TIME + LOGO_FADE_OUT_TIME
        if logo_state == "fading_in":
            logo_elapsed = now - logo_state_start
        elif logo_state == "holding":
            logo_elapsed = LOGO_FADE_IN_TIME + (now - logo_state_start)
        else:
            logo_elapsed = LOGO_FADE_IN_TIME + LOGO_HOLD_TIME + (now - logo_state_start)
        logo_zoom = 1.0 + (min(logo_elapsed / total_logo_time, 1.0)) * LOGO_ZOOM_AMOUNT

        scale_factor = (0.3 + eyesy.knob2 * 1.5) * logo_zoom
        lw = int(logo.get_width() * scale_factor)
        lh = int(logo.get_height() * scale_factor)
        try:
            logo_scaled = pygame.transform.smoothscale(logo, (lw, lh))
        except:
            logo_scaled = pygame.transform.scale(logo, (lw, lh))

        try:
            tint = eyesy.color_picker(eyesy.knob3)
        except:
            tint = (255, 255, 255)
        tinted_logo = logo_scaled.copy()
        tint_surface = pygame.Surface(logo_scaled.get_size(), pygame.SRCALPHA)
        tint_surface.fill(tint + (255,))
        try:
            tinted_logo.blit(tint_surface, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        except:
            pass

        try:
            tinted_logo.set_alpha(logo_alpha)
        except:
            pass

        rect = tinted_logo.get_rect()
        rect.centerx = eyesy.xres // 2
        rect.centery = eyesy.yres // 2
        screen.blit(tinted_logo, rect)
