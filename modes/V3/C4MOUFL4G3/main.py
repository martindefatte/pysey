import math
import random
import pygame
import os 

# ======== Pure Python Perlin Noise ========
PERM = [] 

def fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)

def lerp(t, a, b):
    return a + t * (b - a)

def grad(hash, x, y, z):
    h = hash & 15
    u = x if h < 8 else y
    v = y if h < 4 else (z if h == 12 or h == 14 else x)
    return ((u if h & 1 == 0 else -u) + (v if h & 2 == 0 else -v))

def perlin_3d(x, y, z): 
    xi = int(x) & 255
    yi = int(y) & 255
    zi = int(z) & 255
    xf = x - int(x)
    yf = y - int(y)
    zf = z - int(z)

    u = fade(xf)
    v = fade(yf)
    w = fade(zf)

    aaa = PERM[PERM[PERM[xi] + yi] + zi]
    aba = PERM[PERM[PERM[xi] + yi + 1] + zi]
    aab = PERM[PERM[PERM[xi] + yi] + zi + 1]
    abb = PERM[PERM[PERM[xi] + yi + 1] + zi + 1]
    baa = PERM[PERM[PERM[xi + 1] + yi] + zi]
    bba = PERM[PERM[PERM[xi + 1] + yi + 1] + zi]
    bab = PERM[PERM[PERM[xi + 1] + yi] + zi + 1]
    bbb = PERM[PERM[PERM[xi + 1] + yi + 1] + zi + 1]

    x1 = lerp(u, grad(aaa, xf, yf, zf), grad(baa, xf - 1, yf, zf))
    x2 = lerp(u, grad(aba, xf, yf - 1, zf), grad(bba, xf - 1, yf - 1, zf))
    y1 = lerp(v, x1, x2)

    x1 = lerp(u, grad(aab, xf, yf, zf - 1), grad(bab, xf - 1, yf, zf - 1))
    x2 = lerp(u, grad(abb, xf, yf - 1, zf - 1), grad(bbb, xf - 1, yf - 1, zf - 1))
    y2 = lerp(v, x1, x2) 

    return (lerp(w, y1, y2) + 1) / 2 # Normalize 0-1


# --- Custom Eyesy-like Color Palettes ---
CUSTOM_EYESY_PALETTES = [
    {'name': 'Default 01: Black-Red-Yellow-White', 'colors': [(0,0,0), (255,0,0), (255,255,0), (255,255,255)]},
    {'name': 'Default 02: Blue-Cyan-Green-Magenta', 'colors': [(0,0,255), (0,255,255), (0,255,0), (255,0,255)]},
    {'name': 'Default 03: Warm-Cool Gradient', 'colors': [(255, 100, 0), (255, 200, 0), (0, 255, 100), (0, 200, 255)]},
    {'name': 'Default 04: Grayscale Spectrum', 'colors': [(50,50,50), (150,150,150), (250,250,250)]},
    {'name': 'Default 05: Red Scale', 'colors': [(10,10,10), (100,0,0), (200,0,0), (255,100,100)]},
    {'name': 'Default 06: Dark Blue Fade', 'colors': [(0,0,0), (0,0,50), (0,0,150), (0,0,255)]},
    {'name': 'Default 07: Pink-Turquoise-Lime', 'colors': [(255,0,127), (0,127,255), (127,255,0)]},
    {'name': 'Default 08: High Contrast B&W', 'colors': [(255,255,255), (0,0,0)]},
    {'name': 'Default 09: Muted Primaries', 'colors': [(100, 0, 0), (0, 100, 0), (0, 0, 100), (100, 100, 0), (0, 100, 100), (100, 0, 100)]},
    {'name': 'Default 10: Fiery Transition', 'colors': [(0,0,0), (50,0,0), (100,50,0), (150,100,0), (200,150,0), (250,200,0)]},
    {'name': 'Default 11: Dark Purple Fade', 'colors': [(0,0,0), (20,0,20), (40,0,40), (80,0,80), (160,0,160), (255,0,255)]},
    {'name': 'Default 12: Subtle Red Fade', 'colors': [(0,0,0), (20,0,0), (40,0,0), (60,0,0), (80,0,0), (100,0,0)]},
    {'name': 'Default 13: Teal Fade', 'colors': [(0, 200, 200), (0, 100, 100), (0, 50, 50), (0, 20, 20), (0, 10, 10), (0,0,0)]},
]

# ======= Globals ========
scroll_offset_x = 0.0 
scroll_offset_y = 0.0
z_offset = 0.0 
scale = 0.1 # Initialize scale with a default value
tile_size = 20 # Initialize tile_size with a default value

last_trigger_time = 0.0 

previous_palette_index = -1 

# Globals for Random Palette Cycling
_in_random_palette_mode = False
_last_random_palette_change_time = 0.0
_current_random_display_index = 0 

# Prioritized movement directions.
DIRECTIONS = [
    (1, 0),   # 1. Pure Left
    (-1, 0),  # 2. Pure Right
    (0, 1),   # 3. Pure Up
    (0, -1),  # 4. Pure Down
    (1, 1),   # 5. Up-Left (Diagonal)
    (-1, -1), # 6. Down-Right (Diagonal)
    (-1, 1),  # 7. Up-Right (Diagonal)
    (1, -1)   # 8. Down-Left (Diagonal)
]
current_direction_index = 0 

# UPDATED: Globals for tracking previous knob states based on NEW assignments
_prev_k1_tile_size_val = -1
_prev_k2_noise_scale_val = -1.0
_prev_k3_scroll_speed_val = -1.0
_prev_k4_z_speed_val = -1.0
KNOB_REPORT_THRESHOLD = 0.01 

# --- NEW GLOBALS FOR OPTION 2 (Precompute to a Surface) ---
pattern_surface = None
needs_redraw = True
last_scroll_offset_x = 0.0
last_scroll_offset_y = 0.0
last_z_offset = 0.0
# ------------------------------------------------------------


# --- NEW: Function to clamp RGB values to 0-255 ---
def clamp_rgb(r, g, b):
    return (max(0, min(r, 255)), max(0, min(g, 255)), max(0, min(b, 255)))

# Function to load palettes from external .txt files
def load_external_palettes(mode_root):
    external_palettes = []
    palettes_dir = os.path.join(mode_root, 'palettes')
    
    if not os.path.exists(palettes_dir):
        return external_palettes

    for filename in os.listdir(palettes_dir):
        if filename.endswith('.txt'): 
            filepath = os.path.join(palettes_dir, filename)
            try:
                with open(filepath, 'r') as f:
                    for line_num, line in enumerate(f):
                        line = line.strip()
                        if not line or line.startswith('#'): 
                            continue

                        parts = line.split('#', 1) 
                        color_data = parts[0].strip()
                        palette_name = ""
                        if len(parts) > 1:
                            palette_name = parts[1].strip()
                        
                        colors = []
                        rgb_strings = color_data.split(';')
                        for rgb_str in rgb_strings:
                            try:
                                rgb_values = [int(x.strip()) for x in rgb_str.split(',')]
                                if len(rgb_values) == 3:
                                    # --- REFINEMENT 1: Clamp RGB values here ---
                                    colors.append(clamp_rgb(*rgb_values))
                                else:
                                    print(f"WARNING: Invalid RGB format in {filename}, line {line_num+1}: '{rgb_str}'. Skipping.")
                            except ValueError:
                                print(f"WARNING: Non-integer RGB value in {filename}, line {line_num+1}: '{rgb_str}'. Skipping.")


                        if colors: 
                            if not palette_name: 
                                base_name = os.path.splitext(filename)[0].replace('_', ' ').title() 
                                palette_name = f"{base_name}_Line_{line_num+1}"
                                if line_num == 0: 
                                    palette_name = base_name

                            external_palettes.append({'name': palette_name, 'colors': colors})

            except Exception as e:
                print(f"Error loading palette file {filename}: {e}")
    return external_palettes


def setup(screen, eyesy):
    global PERM, z_offset, last_trigger_time, CUSTOM_EYESY_PALETTES, previous_palette_index
    global _in_random_palette_mode, _last_random_palette_change_time, _current_random_display_index
    global scroll_offset_x, scroll_offset_y, current_direction_index, scale, tile_size 
    # UPDATED: Initialize previous knob states for NEW assignments
    global _prev_k1_tile_size_val, _prev_k2_noise_scale_val, _prev_k3_scroll_speed_val, _prev_k4_z_speed_val
    # --- NEW: Setup for Option 2 ---
    global pattern_surface, needs_redraw
    # -------------------------------

    PERM = list(range(256))
    random.shuffle(PERM)
    PERM += PERM 

    z_offset = random.random() * 1000
    
    last_trigger_time = 0.0
    
    previous_palette_index = -1 

    _in_random_palette_mode = False
    _last_random_palette_change_time = 0.0
    _current_random_display_index = 0 

    scroll_offset_x = 0.0
    scroll_offset_y = 0.0
    current_direction_index = 0

    # UPDATED: Set initial values for previous knob states to ensure first report
    _prev_k1_tile_size_val = -1
    _prev_k2_noise_scale_val = -1.0
    _prev_k3_scroll_speed_val = -1.0
    _prev_k4_z_speed_val = -1.0

    # --- NEW: Initialize pattern_surface for Option 2 ---
    width, height = screen.get_size()
    pattern_surface = pygame.Surface((width, height))
    needs_redraw = True # Ensure pattern is drawn on first frame
    # ----------------------------------------------------


    print("\n--- STATUS REPORT: EYESY PERLIN FLOW MODE INITIATED ---") 

    original_default_palettes_count = len(CUSTOM_EYESY_PALETTES)
    original_default_palettes = list(CUSTOM_EYESY_PALETTES) 

    CUSTOM_EYESY_PALETTES.clear()

    loaded_external_palettes = load_external_palettes(eyesy.mode_root)
    CUSTOM_EYESY_PALETTES.extend(loaded_external_palettes)
    custom_loaded_count = len(loaded_external_palettes)

    CUSTOM_EYESY_PALETTES.extend(original_default_palettes)

    final_palette_count = len(CUSTOM_EYESY_PALETTES)

    print(f"COMMENCING PALETTE DEPLOYMENT:")
    print(f"  EXTERNAL PALETTES LOADED. ACQUIRED: {custom_loaded_count} UNITS FROM '{os.path.join(eyesy.mode_root, 'palettes')}'")
    print(f"  INTERNAL DEFAULT PALETTES APPENDED: {original_default_palettes_count} UNITS") 
    print(f"TOTAL PALETTES DEPLOYED: {final_palette_count} UNITS. STATUS: OPERATIONAL.\n")

    print("\n--- PALETTE MANIFEST (PMF) V 1.0 INITIATED ---")
    for i, palette_obj in enumerate(CUSTOM_EYESY_PALETTES):
        print(f"  PMF_ENTRY {i:03d}: [LEVELS: {len(palette_obj['colors']):02d}] | NAME: '{palette_obj['name']}'") 
    print("MANIFEST COMPLETE. STANDBY FOR VISUAL DEPLOYMENT.\n")


def draw(screen, eyesy):
    global scroll_offset_x, scroll_offset_y, z_offset, last_trigger_time, previous_palette_index
    global _in_random_palette_mode, _last_random_palette_change_time, _current_random_display_index
    global current_direction_index, scale, tile_size
    global _prev_k1_tile_size_val, _prev_k2_noise_scale_val, _prev_k3_scroll_speed_val, _prev_k4_z_speed_val
    global pattern_surface, needs_redraw, last_scroll_offset_x, last_scroll_offset_y, last_z_offset

    width, height = screen.get_size()

    # === Read Raw Knob Inputs ===
    knob1_raw = eyesy.knob1
    knob2_raw = eyesy.knob2
    knob3_raw = eyesy.knob3
    knob4_raw = eyesy.knob4
    knob5_raw = eyesy.knob5

    # === Map Physical Knob Values to their NEW Assigned Functions ===
    tile_size_knob_val = knob1_raw
    noise_scale_knob_val = knob2_raw
    scroll_speed_knob_val = knob3_raw
    z_evolution_knob_val = knob4_raw
    palette_knob_val = knob5_raw

    # === Get Audio Data ===
    raw_audio_sum = sum(abs(level) for level in eyesy.audio_in)
    audio_level = (raw_audio_sum / len(eyesy.audio_in)) / 32767.0
    is_triggered = eyesy.trig

    # === Map Function Values to Useful Ranges with Audio Reactivity ===

    # Scroll Speed (Knob 3 control)
    base_scroll_speed_magnitude = scroll_speed_knob_val * 0.5
    audio_speed_multiplier = 1 + audio_level * 4.0
    scroll_speed_modulated = base_scroll_speed_magnitude * audio_speed_multiplier

    trigger_cooldown = 0.5
    current_time_seconds = pygame.time.get_ticks() / 1000.0

    if is_triggered and (current_time_seconds - last_trigger_time > trigger_cooldown):
        current_direction_index = (current_direction_index + 1) % len(DIRECTIONS)
        last_trigger_time = current_time_seconds
        current_dir_name = ""
        if DIRECTIONS[current_direction_index] == (1, 0): current_dir_name = "Left ←"
        elif DIRECTIONS[current_direction_index] == (-1, 0): current_dir_name = "Right →"
        elif DIRECTIONS[current_direction_index] == (0, 1): current_dir_name = "Up ↑"
        elif DIRECTIONS[current_direction_index] == (0, -1): current_dir_name = "Down ↓"
        elif DIRECTIONS[current_direction_index] == (1, 1): current_dir_name = "Up-Left ↖"
        elif DIRECTIONS[current_direction_index] == (-1, -1): current_dir_name = "Down-Right ↘"
        elif DIRECTIONS[current_direction_index] == (-1, 1): current_dir_name = "Up-Right ↗"
        elif DIRECTIONS[current_direction_index] == (1, -1): current_dir_name = "Down-Left ↙"
        print(f"// DIRECTION CHANGE // Current Movement: {current_dir_name}\n")

    scroll_speed = scroll_speed_modulated
    
    # === Calculate Base Values from Knobs ===
    # These are the values driven purely by the knobs, before any audio reactivity
    calculated_tile_size = int((1.0 - tile_size_knob_val) * 25) + 10
    calculated_scale = 0.02 + noise_scale_knob_val * 0.2
    calculated_z_evolution_speed = 0.01 + z_evolution_knob_val * 0.09 # Uses original min 0.01

    # === Color Palette Selection Logic (controlled by Knob 5) ===
    random_mode_threshold = 0.97
    random_change_cooldown = 0.2

    # Update _in_random_palette_mode state
    prev_random_mode = _in_random_palette_mode # Store for comparison later
    if palette_knob_val >= random_mode_threshold and not _in_random_palette_mode:
        _in_random_palette_mode = True
        _last_random_palette_change_time = current_time_seconds
        _current_random_display_index = random.randint(0, len(CUSTOM_EYESY_PALETTES) - 1)
        needs_redraw = True # Palette change needs redraw
    elif palette_knob_val < random_mode_threshold and _in_random_palette_mode:
        _in_random_palette_mode = False
        needs_redraw = True # Exiting random mode needs redraw

    if _in_random_palette_mode:
        # === NEW: Apply Audio Reactivity for Scale, Z-Speed, Tile Size when Knob 5 is max ===
        # Tile Size Reactivity
        reactive_tile_size_mod = 1.0 + (audio_level * 0.5) # Louder audio makes tiles larger
        calculated_tile_size = int(calculated_tile_size * reactive_tile_size_mod)
        calculated_tile_size = max(5, min(calculated_tile_size, 50)) # Clamp after reactivity

        # Noise Scale Reactivity
        reactive_scale_mod = 1.0 - (audio_level * 0.1) # Louder audio zooms in slightly (smaller scale)
        calculated_scale = calculated_scale * reactive_scale_mod
        calculated_scale = max(0.005, min(calculated_scale, 0.4)) # Clamp after reactivity

        # Z-Evolution Speed Reactivity
        reactive_z_speed_mod = 1.0 + (audio_level * 2.0) # Louder audio makes Z-evolution faster
        calculated_z_evolution_speed = calculated_z_evolution_speed * reactive_z_speed_mod

        # Continue with random palette logic
        if (current_time_seconds - _last_random_palette_change_time) > random_change_cooldown:
            _current_random_display_index = random.randint(0, len(CUSTOM_EYESY_PALETTES) - 1)
            _last_random_palette_change_time = current_time_seconds
            needs_redraw = True # Random palette change needs redraw
        palette_index = _current_random_display_index
    else:
        # Knob 5 not at max, no extra audio reactivity for these parameters
        new_palette_index = int(palette_knob_val * (len(CUSTOM_EYESY_PALETTES) - 0.001))
        if new_palette_index != previous_palette_index:
            needs_redraw = True # Direct palette change needs redraw
        palette_index = new_palette_index

    # === Assign Final Calculated Values to Globals (with reporting) ===

    # Tile Size (Knob 1 control + optional Knob 5/audio reactivity)
    if calculated_tile_size != _prev_k1_tile_size_val:
        needs_redraw = True
        print(f"// KNOB 1 // Tile Size: {calculated_tile_size}\n")
        _prev_k1_tile_size_val = calculated_tile_size
    tile_size = calculated_tile_size # Always update 'tile_size' for current frame's rendering

    # Noise Scale (Knob 2 control + optional Knob 5/audio reactivity)
    if abs(calculated_scale - _prev_k2_noise_scale_val) > KNOB_REPORT_THRESHOLD:
        needs_redraw = True
        print(f"// KNOB 2 // Noise Scale: {calculated_scale:.3f}\n")
        _prev_k2_noise_scale_val = calculated_scale
    scale = calculated_scale # Always update 'scale' for current frame's rendering

    # Z-Axis Evolution Speed (Knob 4 control + optional Knob 5/audio reactivity)
    if abs(calculated_z_evolution_speed - _prev_k4_z_speed_val) > KNOB_REPORT_THRESHOLD:
        print(f"// KNOB 4 // Z-Evolution Speed: {calculated_z_evolution_speed:.3f}\n")
        _prev_k4_z_speed_val = calculated_z_evolution_speed
    z_evolution_speed = calculated_z_evolution_speed # Always update global for current frame's rendering


    current_palette_obj = CUSTOM_EYESY_PALETTES[palette_index]
    current_palette_colors = current_palette_obj['colors']
    quant_levels = len(current_palette_colors)

    cols = width // tile_size + 1
    rows = height // tile_size + 1

    # --- Precompute to a Surface (Option 2) Logic ---

    # Determine if a redraw of the pattern_surface is needed
    scroll_change = abs(scroll_offset_x - last_scroll_offset_x) > 1.0 or \
                    abs(scroll_offset_y - last_scroll_offset_y) > 1.0
    z_change = abs(z_offset - last_z_offset) > 0.05

    if needs_redraw or scroll_change or z_change:
        pattern_surface.fill((0, 0, 0)) # Clear the hidden surface

        # Recalculate Perlin noise and draw rectangles onto pattern_surface
        for j in range(rows):
            y = j * tile_size
            for i in range(cols):
                x = i * tile_size

                noise_val = perlin_3d((i + scroll_offset_x) * scale, (j + scroll_offset_y) * scale, z_offset * scale)

                level = int(noise_val * quant_levels)
                level = max(0, min(level, quant_levels - 1))
                color = current_palette_colors[level]

                pygame.draw.rect(pattern_surface, color, (x, y, tile_size, tile_size))

        needs_redraw = False
        last_scroll_offset_x = scroll_offset_x
        last_scroll_offset_y = scroll_offset_y
        last_z_offset = z_offset

    # === Scroll and draw just a portion of the pre-rendered surface ===
    screen.fill((0, 0, 0))

    offset_x_pixels = int(scroll_offset_x * tile_size) % width
    offset_y_pixels = int(scroll_offset_y * tile_size) % height

    screen.blit(pattern_surface, (-offset_x_pixels, -offset_y_pixels))

    if offset_x_pixels > 0:
        screen.blit(pattern_surface, (width - offset_x_pixels, -offset_y_pixels))
    if offset_y_pixels > 0:
        screen.blit(pattern_surface, (-offset_x_pixels, height - offset_y_pixels))
    if offset_x_pixels > 0 and offset_y_pixels > 0:
        screen.blit(pattern_surface, (width - offset_x_pixels, height - offset_y_pixels))
    # -----------------------------------------------------------------

    # Apply direction multipliers to scroll offsets
    x_dir_mult, y_dir_mult = DIRECTIONS[current_direction_index]
    scroll_offset_x += scroll_speed * x_dir_mult
    scroll_offset_y += scroll_speed * y_dir_mult

    # REMOVED: scroll_offset_x %= 10000.0 and scroll_offset_y %= 10000.0 (as discussed)

    z_offset += z_evolution_speed
    z_offset %= 4096.0

    # Knob 3 Report: Base Scroll Speed (Physical Knob 3 now controls this)
    if abs(base_scroll_speed_magnitude - _prev_k3_scroll_speed_val) > KNOB_REPORT_THRESHOLD:
        print(f"// KNOB 3 // Base Scroll Speed: {base_scroll_speed_magnitude:.2f}\n")
        _prev_k3_scroll_speed_val = base_scroll_speed_magnitude


    # --- Dynamic Current Palette Report (Knob 5 control) ---
    # Only print palette change status if the random mode changes or palette index changes
    if palette_index != previous_palette_index or (_in_random_palette_mode != prev_random_mode):
        if _in_random_palette_mode:
            # Entering or staying in random mode and palette changed
            print(f"\n// RANDOM PALETTE MODE ACTIVE //")
            if not prev_random_mode: # Only print this detail when *entering* random mode
                print(f"// KNOB 5 // 'THE WORKS' PROTOCOL INITIATED: Full Audio Reactivity & Random Palettes! //")
            print(f"  CS_ID: {palette_index:03d} SELECTED. DEPLOYING {len(current_palette_colors):02d} COLOR LEVELS.")
            print(f"  DESIGNATION: '{current_palette_obj['name']}'")
            print(f"// RANDOM PALETTE SEQUENCE CONTINUES. //\n")
        else:
            # Exiting random mode or direct palette selection
            print(f"\n// RANDOM PALETTE MODE DEACTIVATED //")
            if prev_random_mode: # Only print this detail when *exiting* random mode
                 print(f"// KNOB 5 // 'THE WORKS' PROTOCOL DEACTIVATED: Knob Control Restored. //")
            print(f"  CS_ID: {palette_index:03d} SELECTED. DEPLOYING {len(current_palette_colors):02d} COLOR LEVELS.")
            print(f"  DESIGNATION: '{current_palette_obj['name']}'")
            print(f"// DIRECT PALETTE SELECTION RESTORED. //\n")

        previous_palette_index = palette_index