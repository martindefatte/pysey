# --- globals and variables ---

import os
import pygame
import pygame.freetype
import random
import glob
import json

font = None
font_path = None
words = []
word_index = 0
current_word = "..."
font_size = 80
last_font_size = 0

def setup(screen, etc):
    global font, font_path, words, current_word, font_size

    pygame.freetype.init()

    # --- Load font ---
    font_files = sorted(glob.glob(etc.mode_root + '/Font/*.[ot]tf'))
    if len(font_files) > 0:
        font_path = font_files[0]
        print("Loading FreeType font:", os.path.basename(font_path))
        try:
            font = pygame.freetype.Font(font_path, font_size)
        except Exception as e:
            print("Font load failed:", e)
            font = pygame.freetype.SysFont(None, font_size)
    else:
        print("No font found, using default FreeType font.")
        font = pygame.freetype.SysFont(None, font_size)

    # --- Load JSON word list ---
    json_path = os.path.join(etc.mode_root, 'words.json')
    try:
        with open(json_path, 'r') as f:
            data = json.load(f)
            words = data.get("words", [])
            if not words:
                words = ["NO", "WORDS", "FOUND"]
    except Exception as e:
        print("Error loading JSON:", e)
        words = ["ERROR", "LOADING", "WORDS"]

    current_word = words[0]


def draw(screen, etc):
    global font, font_path, words, word_index, current_word, font_size, last_font_size

    # --- Background ---
    etc.color_picker_bg(etc.knob5)
    color = etc.color_picker(etc.knob4)

    # --- Font size ---
    new_font_size = int(20 + etc.knob1 * 150)
    if new_font_size != last_font_size:
        last_font_size = new_font_size
        try:
            font.size = new_font_size
        except Exception:
            font = pygame.freetype.Font(font_path, new_font_size)

    # --- Trigger to advance word ---
    if etc.audio_trig or etc.midi_note_new:
        word_index = (word_index + 1) % len(words)
        current_word = words[word_index]

    # --- Render text (centered) ---
    text_rect = font.get_rect(current_word)
    text_rect.center = (etc.xres // 2, etc.yres // 2)
    font.render_to(screen, text_rect, current_word, color)
