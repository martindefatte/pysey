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

# IFS state (multiple fern origins)
fern_x = [0.0, 0.0, 0.0]
fern_y = [0.0, 0.0, 0.0]

# Spring-damped audio envelopes
env_l = 0.0
vel_l = 0.0
env_r = 0.0
vel_r = 0.0
env = 0.0
vel = 0.0

# Global rotation angle
rot_angle = 0.0

# Feedback surface
fb = None

# Smoothed density
prev_density = 1000

# Fern coordinate ranges
FERN_X_MIN = -3.2
FERN_X_MAX = 3.2
FERN_Y_MIN = -0.5
FERN_Y_MAX = 11.0


def setup(screen, eyesy):
    global fb
    fb = pygame.Surface((1280, 720))
    fb.fill((0, 0, 0))


def draw(screen, eyesy):
    global fern_x, fern_y
    global env_l, vel_l, env_r, vel_r, env, vel
    global rot_angle, prev_density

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
    target_density = int(eyesy.knob1 * 2500) + 500  # 500-3000 points per frame
    density = prev_density + int((target_density - prev_density) * 0.1)
    prev_density = density
    fern_count = int(eyesy.knob2 * 2) + 1          # 1-3 ferns
    fade_alpha = int(eyesy.knob3 * 24) + 3          # 3-27 fade alpha
    knob4 = eyesy.knob4
    knob5 = eyesy.knob5

    # --- Trigger: reset fern positions ---
    if eyesy.trig:
        for f in range(3):
            fern_x[f] = 0.0
            fern_y[f] = 0.0

    # --- Global rotation ---
    rot_angle += 0.005 + env * 0.02
    cos_rot = math.cos(rot_angle)
    sin_rot = math.sin(rot_angle)

    # --- Scale oscillation (breathing) ---
    base_sx = 1280.0 / (FERN_X_MAX - FERN_X_MIN)
    base_sy = 720.0 / (FERN_Y_MAX - FERN_Y_MIN)
    scale_mod = 1.05 + math.sin(t * 0.4) * 0.1 + env * 0.15
    sx = base_sx * scale_mod
    sy = base_sy * scale_mod

    # --- Stereo tilt ---
    tilt = math.sin(t * 0.5) * 0.1 + (env_r - env_l) * 0.4

    # --- Audio-driven probabilities ---
    p2 = 0.85 - env * 0.12
    p_remaining = 1.0 - 0.01 - p2
    p3 = 0.01 + p2 + p_remaining * 0.5
    # p4 gets the rest (implicit)

    # --- Feedback zoom ---
    fb.blit(screen, (0, 0))
    zoom_w = 1306
    zoom_h = 735
    zoomed = pygame.transform.scale(fb, (zoom_w, zoom_h))
    zoomed.set_alpha(225)
    bg = eyesy.color_picker_bg(knob5)
    screen.fill(bg)
    screen.blit(zoomed, (-(zoom_w - 1280) // 2, -(zoom_h - 720) // 2))

    # --- IFS transform coefficients ---
    # Curl morphs more dramatically: slow drift + strong audio response
    curl = 0.6 + math.sin(t * 0.15) * 0.4 + env * 0.35

    # Main body: audio widens the branching angle
    f2_a = 0.85
    f2_b = 0.04 * curl + env_l * 0.03
    f2_c = -0.04 * curl - env_r * 0.03
    f2_d = 0.85
    f2_tx = tilt * 0.15
    f2_ty = 1.6

    # Left leaflet: left audio drives splay
    f3_a = 0.2 + env_l * 0.08
    f3_b = -0.26 * curl
    f3_c = 0.23 * curl
    f3_d = 0.22 + env_l * 0.06
    f3_tx = tilt * 0.1
    f3_ty = 1.6

    # Right leaflet: right audio drives splay
    f4_a = -0.15 - env_r * 0.08
    f4_b = 0.28 * curl
    f4_c = 0.26 * curl
    f4_d = 0.24 + env_r * 0.06
    f4_tx = tilt * 0.1
    f4_ty = 0.44

    # --- Fern rendering origins ---
    origins = [
        (640, 700),
        (400, 700),
        (880, 700),
    ]

    # Center of rotation (middle of screen)
    rcx = 640.0
    rcy = 360.0

    points_per_fern = max(50, density // fern_count)
    pt_size_body = 2 + int(env * 2)
    sin_t_color = math.sin(t * 0.3) * 0.1
    env_color = env * 0.05
    inv_fern_y = 1.0 / FERN_Y_MAX if FERN_Y_MAX > 0 else 0.0

    for f in range(fern_count):
        x = fern_x[f]
        y = fern_y[f]
        ox, oy = origins[f]
        f_color_off = knob4 + sin_t_color + env_color + f * 0.15

        for _ in range(points_per_fern):
            r = random.random()

            if r < 0.01:
                # f1: stem
                x_new = 0.0
                y_new = 0.16 * y
                pt_size = 2
            elif r < 0.01 + p2:
                # f2: main body
                x_new = f2_a * x + f2_b * y + f2_tx
                y_new = f2_c * x + f2_d * y + f2_ty
                pt_size = pt_size_body
            elif r < p3:
                # f3: left leaflet
                x_new = f3_a * x + f3_b * y + f3_tx
                y_new = f3_c * x + f3_d * y + f3_ty
                pt_size = 3
            else:
                # f4: right leaflet
                x_new = f4_a * x + f4_b * y + f4_tx
                y_new = f4_c * x + f4_d * y + f4_ty
                pt_size = 3

            x = x_new
            y = y_new

            # Map to screen coordinates (before rotation)
            raw_px = (x - FERN_X_MIN) * sx + (ox - 640)
            raw_py = 720 - (y - FERN_Y_MIN) * sy + (oy - 700)

            # Apply global rotation around screen center
            dx = raw_px - rcx
            dy = raw_py - rcy
            rpx = int(dx * cos_rot - dy * sin_rot + rcx)
            rpy = int(dx * sin_rot + dy * cos_rot + rcy)

            if 0 <= rpx < 1280 and 0 <= rpy < 720:
                color_val = (f_color_off + y * inv_fern_y * 0.3) % 1.0
                col = eyesy.color_picker(color_val)
                col = (min(255, int(col[0] * 1.4)),
                       min(255, int(col[1] * 1.4)),
                       min(255, int(col[2] * 1.4)))
                pygame.draw.circle(screen, col, (rpx, rpy), pt_size)

        fern_x[f] = x
        fern_y[f] = y
