# BSD 2-Clause License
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
# IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
# DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
# FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
# DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
# SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
# CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
# OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
# OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
#
# Author: Martin Defatte
# Website: https://guerrilladigital.cc
# Pysey Video Synthesizer: https://pysey-synth.com

import pygame
import math
import time
import random

# Attractor state
x_l = 0.1
y_l = 0.1
x_r = -0.1
y_r = -0.1

# Trail ring buffers (kept small - feedback persistence handles visual history)
MAX_TRAIL = 800
trail_l_x = [0.0] * MAX_TRAIL
trail_l_y = [0.0] * MAX_TRAIL
trail_r_x = [0.0] * MAX_TRAIL
trail_r_y = [0.0] * MAX_TRAIL
trail_l_idx = 0
trail_r_idx = 0
trail_l_len = 0
trail_r_len = 0

# Spring-damped audio envelopes
env_l = 0.0
vel_l = 0.0
env_r = 0.0
vel_r = 0.0
env = 0.0
vel = 0.0

# Spring-smoothed attractor parameters
c_l_smooth = -0.9
c_r_smooth = -0.9
d_l_smooth = -1.5
d_r_smooth = -1.5

# Global rotation angle
rot_angle = 0.0

# Feedback surface
fb = None

# Sign flip for trigger
c_sign = 1.0


def setup(screen, eyesy):
    global fb
    fb = pygame.Surface((1280, 720))
    fb.fill((0, 0, 0))


def draw(screen, eyesy):
    global x_l, y_l, x_r, y_r
    global trail_l_idx, trail_r_idx, trail_l_len, trail_r_len
    global env_l, vel_l, env_r, vel_r, env, vel
    global c_l_smooth, c_r_smooth, d_l_smooth, d_r_smooth
    global rot_angle, c_sign

    t = time.time()

    # --- Audio: normalize int16 to float if needed ---
    audio_l = eyesy.audio_in
    audio_r = eyesy.audio_in_r
    peak_a = 0.0
    for i in range(0, 100, 10):
        v = audio_l[i]
        if v < 0:
            v = -v
        if v > peak_a:
            peak_a = v
        v = audio_r[i]
        if v < 0:
            v = -v
        if v > peak_a:
            peak_a = v
    if peak_a > 2.0:
        norm = 1.0 / 32767.0
        audio_l = [s * norm for s in audio_l]
        audio_r = [s * norm for s in audio_r]

    # --- Audio: spring-damped envelopes ---
    left_rms = sum(abs(audio_l[i]) for i in range(0, 100, 4)) / 25.0
    right_rms = sum(abs(audio_r[i]) for i in range(0, 100, 4)) / 25.0
    combined = (left_rms + right_rms) * 0.5

    force_l = left_rms - env_l
    vel_l += force_l * 0.4
    vel_l *= 0.85
    env_l += vel_l
    env_l = max(0.0, min(1.0, env_l))

    force_r = right_rms - env_r
    vel_r += force_r * 0.4
    vel_r *= 0.85
    env_r += vel_r
    env_r = max(0.0, min(1.0, env_r))

    force_c = combined - env
    vel += force_c * 0.4
    vel *= 0.85
    env += vel
    env = max(0.0, min(1.0, env))

    # --- Knob mappings ---
    param_a = eyesy.knob1 * 1.5 + 1.0             # 1.0-2.5
    param_b = eyesy.knob2 * 1.5 + 1.0             # 1.0-2.5
    trail_len = int(eyesy.knob3 * 600) + 200        # 200-800
    knob4 = eyesy.knob4
    knob5 = eyesy.knob5

    if trail_len > MAX_TRAIL:
        trail_len = MAX_TRAIL

    # --- Trigger: reset + flip c parameters ---
    if eyesy.trig:
        x_l = (random.random() - 0.5) * 2.0
        y_l = (random.random() - 0.5) * 2.0
        x_r = (random.random() - 0.5) * 2.0
        y_r = (random.random() - 0.5) * 2.0
        c_sign *= -1.0

    # --- Spring-smoothed attractor parameters ---
    # Left: c driven by left audio + cross-coupling from right
    c_l_target = (-0.9 + env_l * 1.5 + env_r * 0.3) * c_sign
    d_l_target = -1.5 + math.sin(t * 0.2) * 0.3
    c_l_smooth += (c_l_target - c_l_smooth) * 0.08
    d_l_smooth += (d_l_target - d_l_smooth) * 0.08

    # Right: d driven by right audio + cross-coupling from left
    c_r_target = -0.9 + math.cos(t * 0.25) * 0.3
    d_r_target = (-1.5 + env_r * 1.5 + env_l * 0.3) * c_sign
    c_r_smooth += (c_r_target - c_r_smooth) * 0.08
    d_r_smooth += (d_r_target - d_r_smooth) * 0.08

    # --- Global rotation ---
    rot_angle += 0.004 + env * 0.02
    cos_a = math.cos(rot_angle)
    sin_a = math.sin(rot_angle)

    # --- Scale breathing ---
    base_scale = 160.0
    scale = base_scale * (1.0 + env * 0.25 + math.sin(t * 0.6) * 0.08)

    # --- Feedback zoom tunnel ---
    fb.blit(screen, (0, 0))
    zoom_w = 1340
    zoom_h = 754
    zoomed = pygame.transform.scale(fb, (zoom_w, zoom_h))
    rot_fb = math.sin(t * 0.15) * 1.5 + env * 2.0
    zoomed = pygame.transform.rotate(zoomed, rot_fb)
    zw = zoomed.get_width()
    zh = zoomed.get_height()
    zoomed.set_alpha(245)
    bg = eyesy.color_picker_bg(knob5)
    screen.fill(bg)
    screen.blit(zoomed, ((1280 - zw) // 2, (720 - zh) // 2))

    # --- Compute new attractor points ---
    points_per_frame = 80

    # Center positions
    left_cx = 420 + int(math.sin(t * 0.15) * 40)
    left_cy = 360 + int(math.cos(t * 0.12) * 30)
    right_cx = 860 + int(math.sin(t * 0.18) * 40)
    right_cy = 360 + int(math.cos(t * 0.14) * 30)

    # Point size
    pt_r = 1 + int(env * 1.5)

    # --- Pre-compute colors (avoid color_picker per point) ---
    sin_t_color = math.sin(t * 0.3) * 0.05
    color_val_l = (knob4 + sin_t_color) % 1.0
    color_val_r = (knob4 + 0.35 + sin_t_color) % 1.0
    col_l = eyesy.color_picker(color_val_l)
    col_r = eyesy.color_picker(color_val_r)

    scale_y = scale * 0.5625

    for _ in range(points_per_frame):
        # Left attractor: Clifford equations
        x_new = math.sin(param_a * y_l) + c_l_smooth * math.cos(param_a * x_l)
        y_new = math.sin(param_b * x_l) + d_l_smooth * math.cos(param_b * y_l)
        x_l = x_new
        y_l = y_new

        # Draw immediately (feedback handles persistence)
        rx = x_l * cos_a - y_l * sin_a
        ry = x_l * sin_a + y_l * cos_a
        px = int(rx * scale + left_cx)
        py = int(ry * scale_y + left_cy)
        if 0 <= px < 1280 and 0 <= py < 720:
            pygame.draw.circle(screen, col_l, (px, py), pt_r)

        # Right attractor: Clifford equations
        x_new = math.sin(param_a * y_r) + c_r_smooth * math.cos(param_a * x_r)
        y_new = math.sin(param_b * x_r) + d_r_smooth * math.cos(param_b * y_r)
        x_r = x_new
        y_r = y_new

        rx = x_r * cos_a - y_r * sin_a
        ry = x_r * sin_a + y_r * cos_a
        px = int(rx * scale + right_cx)
        py = int(ry * scale_y + right_cy)
        if 0 <= px < 1280 and 0 <= py < 720:
            pygame.draw.circle(screen, col_r, (px, py), pt_r)
