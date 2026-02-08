# --- WORDS ---
# EYESY OS v3 Mode
#
# Controls:
#   Knob 1: Font size (20-170)
#   Knob 2: Trail length (0 = none, full = long trails)
#   Knob 3: Drift speed (0 = centered, full = faster drift)
#   Knob 4: Text color
#   Knob 5: Background color
#
# Triggers:
#   Audio trigger or MIDI note: Advance word
#
# Setup:
#   - Drop font (.ttf/.otf) in /Font
#   - Edit words.txt (one phrase per line)
# -------------------------------------------------------

import os
import pygame
import pygame.freetype
import random
import glob
import math

# --- Globals ---
font = None
font_path = None
words = []
word_index = 0
current_word = "..."
last_font_size = 0
veil = None
last_screen_size = (0, 0)
drift_phase = 0.0


def setup(screen, eyesy):
    global font, font_path, words, current_word
    global veil, last_screen_size

    try:
        pygame.freetype.init()
    except:
        pass

    # Create veil surface for trail fade
    veil = pygame.Surface((eyesy.xres, eyesy.yres))
    last_screen_size = (eyesy.xres, eyesy.yres)

    # --- Load font ---
    font_files = sorted(glob.glob(eyesy.mode_root + '/Font/*.[ot]tf'))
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

    # --- Load word list ---
    txt_path = os.path.join(eyesy.mode_root, 'words.txt')
    try:
        f = open(txt_path, 'r')
        lines = [line.strip() for line in f if line.strip()]
        f.close()
        if lines:
            words = lines
        else:
            words = ["NO", "WORDS", "FOUND"]
        print("Loaded %d words" % len(words))
    except Exception as e:
        print("Error loading words.txt: " + str(e))
        words = ["ERROR", "LOADING", "WORDS"]

    current_word = words[0]


def draw(screen, eyesy):
    global font, font_path, words, word_index, current_word, last_font_size
    global veil, last_screen_size, drift_phase


    # Recreate veil if screen size changed
    if (eyesy.xres, eyesy.yres) != last_screen_size:
        veil = pygame.Surface((eyesy.xres, eyesy.yres))
        last_screen_size = (eyesy.xres, eyesy.yres)

    # --- Colors ---
    eyesy.color_picker_bg(eyesy.knob5)
    bg_color = eyesy.bg_color
    color = eyesy.color_picker(eyesy.knob4)

    # --- Veil fade (draws on top of existing screen content) ---
    # K2 at 0 = fast fade (high alpha), K2 at 1 = slow fade (long trails)
    veil_alpha = int(5 + (1.0 - eyesy.knob2) * 50)
    veil.fill(bg_color)
    veil.set_alpha(veil_alpha)
    screen.blit(veil, (0, 0))

    # --- Font size ---
    new_font_size = int(20 + eyesy.knob1 * 150)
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

    # --- Trigger to advance word ---
    if eyesy.trig or eyesy.midi_note_new:
        word_index = (word_index + 1) % len(words)
        current_word = words[word_index]

    # --- Drift ---
    drift_speed = eyesy.knob3 * 0.04
    drift_phase += drift_speed
    drift_x = int(math.cos(drift_phase * 1.0) * eyesy.xres * 0.15)
    drift_y = int(math.sin(drift_phase * 1.7) * eyesy.yres * 0.1)

    # --- Render text directly onto screen ---
    try:
        if font:
            text_rect = font.get_rect(current_word)
            text_rect.center = (eyesy.xres // 2 + drift_x, eyesy.yres // 2 + drift_y)
            font.render_to(screen, text_rect, current_word, color)
    except:
        pass
