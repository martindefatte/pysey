# MetaBlobs — the glitch in the fabric of reality where physics, aesthetics, and existential dread collide.
# Are they sentient? Are they simply art?
# Are they plotting to overthrow the laws of geometry itself? No one knows.
# But one thing is certain — MetaBlobs refuse to conform, shimmering between dimensions with a defiant wobble, daring the universe to make sense of them.
#
# Knob 1 = Controls the maximum number of blobs on screen (more = denser visuals)
# Knob 2 = Sets the size (radius) of each blob
# Knob 3 = Blob threshold controls the goopiness (full right = goop, full left = sharp)
# Knob 4 = Selects the metaball field resolution (low values are faster than high values)
# Knob 5 = selects from color scheme from 10 radioactive candy colors
#
import pygame
import random
import math
import colorsys

# Will be set dynamically in setup()
WIDTH, HEIGHT = 1280, 720

# Global for blob list and last used resolution
blobs = []
last_preset_index = -1

def setup(screen, eyesy):
    global blobs, WIDTH, HEIGHT
    WIDTH, HEIGHT = screen.get_size()  # Dynamically adapt to any resolution  # Set to match actual Eyesy output resolution
    blobs = []
    last_preset_index = -1
    WIDTH, HEIGHT = screen.get_size()

    # Optional: preload blobs for testing
    for _ in range(10):
        blobs.append({
            'x': random.uniform(0, WIDTH),
            'y': random.uniform(0, HEIGHT),
            'vx': random.uniform(-1, 1),
            'vy': random.uniform(-1, 1),
            'r': 60
        })

def draw(screen, eyesy):
    global blobs, last_preset_index, WIDTH, HEIGHT

    # === AUDIO INPUT ===
    volume = sum(abs(i) for i in eyesy.audio_in) / len(eyesy.audio_in)

    # Normalize volume for movement and modulation use
    norm_volume = min(1.0, volume / 16000.0)

    # === SPAWN BLOBS ===
    if volume > 4000:
        for _ in range(int(volume / 8000) + 1):
            blobs.append({
                'x': random.uniform(0, WIDTH),
                'y': random.uniform(0, HEIGHT),
                'vx': random.uniform(-2, 2),
                'vy': random.uniform(-2, 2),
                'r': eyesy.knob2 * 60 + 20
            })

    # === KNOB 1: MAX BLOB COUNT ===
    max_blobs = int(eyesy.knob1 * 20) + 5  # Max 25
    blobs = blobs[-max_blobs:]

    # === KNOB 4: RESOLUTION SELECTOR ===
    res_presets = [(48, 27), (64, 36), (80, 45), (96, 54)]
    preset_index = int(eyesy.knob4 * len(res_presets))
    preset_index = min(preset_index, len(res_presets) - 1)
    field_res = res_presets[preset_index]

    if preset_index != last_preset_index:
        last_preset_index = preset_index

    # === CREATE FIELD ===
    field = pygame.Surface(field_res)
    field.lock()

    # === KNOB 3: INVERTED THRESHOLD CONTROL ===
    threshold = (1.0 - eyesy.knob3) * 2 + 0.5
    t = pygame.time.get_ticks() / 1000.0
    audio_mod = min(1.0, volume / 10000.0)
    lfo = 0.5 + 0.5 * math.sin(t * (0.3 + audio_mod * 1.0)) * audio_mod

    # === GRADIENT PRESETS CONTROLLED BY KNOB5 ===
    gradient_presets = [
        # Radioactive candy gradients
        [(20, 0, 50), (200, 50, 100), (255, 255, 0)],             # Atomic Orchid
        [(50, 0, 0), (255, 50, 50), (255, 0, 0)],                 # Warm Red
        [(64, 224, 208), (0, 128, 255), (0, 0, 255)],             # Blue Steel
        [(30, 0, 70), (200, 30, 255), (105, 43, 186)],            # Electric Grape
        [(0, 255, 128), (0, 200, 255), (220, 240, 0)],            # Toxic Slush
        [(255, 60, 120), (255, 180, 80), (240, 240, 200)],        # Hot Lava
        [(0, 255, 0), (180, 255, 0), (255, 0, 255)],              # Sour Voltage
        [(255, 255, 0), (255, 128, 0), (255, 0, 255)],            # Laser Lemonade
        [(0, 255, 128), (255, 0, 100), (255, 255, 180)],          # Acid Pop
        [(60, 0, 60), (255, 0, 128), (196, 53, 196)]              # Raspberry Implosion
    ]

    g_index = int(eyesy.knob5 * len(gradient_presets))
    g_index = min(g_index, len(gradient_presets) - 1)
    gradient_colors = gradient_presets[g_index]

    num_stops = len(gradient_colors)

    for y in range(field_res[1]):
        for x in range(field_res[0]):
            val = 0.0
            px = x * WIDTH / field_res[0]
            py = y * HEIGHT / field_res[1]

            for blob in blobs:
                dx = px - blob['x']
                dy = py - blob['y']
                dist2 = dx * dx + dy * dy + 1
                val += (blob['r'] ** 2) / dist2

            if val > threshold:
                norm_val = min(1.0, (val - threshold) / 2.0)
                norm_val = max(0.0, norm_val)

                # Add LFO modulation to blend amount
                mod_val = (norm_val + lfo * 0.25) % 1.0
                scaled_val = mod_val * (num_stops - 1)
                index = int(scaled_val)
                index = min(index, num_stops - 2)

                t_blend = scaled_val - index
                c1 = gradient_colors[index]
                c2 = gradient_colors[index + 1]

                r = int((1 - t_blend) * c1[0] + t_blend * c2[0])
                g = int((1 - t_blend) * c1[1] + t_blend * c2[1])
                b = int((1 - t_blend) * c1[2] + t_blend * c2[2])

                # Audio brightness boost
                r = min(255, r + int(volume / 256))
                g = min(255, g + int(volume / 512))
                b = min(255, b + int(volume / 1024))

                field.set_at((x, y), (r, g, b))
            else:
                field.set_at((x, y), (0, 0, 0))

    field.unlock()

    # === UPSCALE TO FULL SCREEN ===
    scaled = pygame.transform.scale(field, (WIDTH, HEIGHT))
    screen.blit(scaled, (0, 0))

    # === MOVE BLOBS ===
    # Adjust blob movement speed and radius based on audio volume.
    for blob in blobs:
        # Audio-reactive speed: Higher volume makes blobs move faster.
        # Max speed is controlled by knob2 for more fine-tuned control
        speed_factor = 1.0 + norm_volume * 1.5 # Adjust '1.5' to control how much volume affects speed

        blob['x'] += blob['vx'] * speed_factor
        blob['y'] += blob['vy'] * speed_factor

        # Audio-reactive radius: Blobs pulsate slightly with volume.
        # This modulates the existing radius set by knob2.
        # 'eyesy.knob2 * 60 + 20' is the base radius
        # 'norm_volume * 10' is the pulsation amount. Adjust '10' for more/less pulsation.
        blob['r'] = (eyesy.knob2 * 60 + 20) + (norm_volume * 10) 
        blob['r'] = max(20, blob['r']) # Ensure radius doesn't go too small

        if blob['x'] < 0 or blob['x'] > WIDTH: #
            blob['vx'] *= -1 #
        if blob['y'] < 0 or blob['y'] > HEIGHT: #
            blob['vy'] *= -1 #
