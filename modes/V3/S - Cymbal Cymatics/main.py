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

# Contour scanning constants
CX = 640
CY = 360
PLATE_RADIUS = 340
RADIAL_STEPS = 60
ANGULAR_STEPS = 120

# Global state for smooth interpolation
current_n = 3.0
current_m = 2.0
target_n = 3.0
target_m = 2.0

# Spring-damped audio envelopes
env_l = 0.0
vel_l = 0.0
env_r = 0.0
vel_r = 0.0
env = 0.0
vel = 0.0

# Pre-computed Bessel lookup table
bessel_table = None

# Feedback surface
fb = None

# Trigger edge detection
prev_trig = False


def _bessel_j(n, x):
    """Compute Bessel function J_n(x) using series expansion."""
    if x == 0.0:
        return 1.0 if n == 0 else 0.0
    result = 0.0
    half_x = x * 0.5
    term = 1.0
    for i in range(n):
        term *= half_x / (i + 1)
    result = term
    for k in range(1, 15):
        term *= -(half_x * half_x) / (k * (k + n))
        result += term
        if abs(term) < 1e-10:
            break
    return result


def _compute_bessel_table():
    """Pre-compute Bessel J_n values for orders 0-8 at 50 radial steps."""
    table = []
    for n in range(9):
        row = []
        for k in range(50):
            x = k * 0.3
            row.append(_bessel_j(n, x))
        table.append(row)
    return table


def _bessel_interp(n_float, x):
    """Interpolate Bessel value for non-integer order n."""
    n_low = int(n_float)
    n_high = n_low + 1
    if n_high > 8:
        n_high = 8
    if n_low > 8:
        n_low = 8
    if n_low < 0:
        n_low = 0
    frac = n_float - int(n_float)
    if frac < 0:
        frac = 0.0

    idx_f = x / 0.3
    idx_low = int(idx_f)
    idx_high = idx_low + 1
    if idx_low >= 49:
        idx_low = 49
        idx_high = 49
    if idx_high >= 50:
        idx_high = 49
    idx_frac = idx_f - int(idx_f)

    v00 = bessel_table[n_low][idx_low]
    v01 = bessel_table[n_low][idx_high]
    v10 = bessel_table[n_high][idx_low]
    v11 = bessel_table[n_high][idx_high]

    v0 = v00 + (v01 - v00) * idx_frac
    v1 = v10 + (v11 - v10) * idx_frac

    return v0 + (v1 - v0) * frac


def setup(screen, eyesy):
    global bessel_table, fb
    bessel_table = _compute_bessel_table()
    fb = pygame.Surface((1280, 720))
    fb.fill((0, 0, 0))


def draw(screen, eyesy):
    global current_n, current_m, target_n, target_m
    global env_l, vel_l, env_r, vel_r, env, vel
    global prev_trig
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
    knob_n = eyesy.knob1 * 7.0 + 1.0               # 1-8 radial mode
    knob_m = eyesy.knob2 * 8.0                       # 0-8 angular mode
    base_sharpness = eyesy.knob3 * 13.0 + 2.0       # 2-15 sharpness
    knob4 = eyesy.knob4
    knob5 = eyesy.knob5

    # --- Background ---
    bg = eyesy.color_picker_bg(knob5)

    # --- Continuous mode drift (even without audio) ---
    drift_n = math.sin(t * 0.3) * 0.01
    drift_m = math.cos(t * 0.25) * 0.01

    # --- Stereo-driven mode targets ---
    target_n = knob_n + env_l * 1.5 + drift_n
    target_m = knob_m + env_r * 1.5 + drift_m

    # --- Trigger: snap to dramatic complex pattern (rising edge only) ---
    trig_now = eyesy.trig
    if trig_now and not prev_trig:
        target_n = 6.0
        target_m = 6.0
    prev_trig = trig_now

    # --- Spring-damped interpolation toward targets ---
    current_n += (target_n - current_n) * 0.08
    current_m += (target_m - current_m) * 0.08

    # Clamp
    if current_n < 0.5:
        current_n = 0.5
    if current_n > 8.0:
        current_n = 8.0
    if current_m < 0.0:
        current_m = 0.0
    if current_m > 8.0:
        current_m = 8.0

    # --- Rotation offset: continuous spin ---
    theta_offset = t * 0.6 + env * 0.5

    # --- Sharpness pulses with audio ---
    effective_sharpness = base_sharpness + env * 5.0

    # --- Moving plate center ---
    plate_cx = 640 + int(math.sin(t * 0.15) * 120 + env_l * 80)
    plate_cy = 360 + int(math.cos(t * 0.12) * 80 + env_r * 60)

    # --- Plate radius pulses with audio ---
    plate_r = PLATE_RADIUS + int(env * 60)

    # --- Feedback: zoom and persist ---
    fb.blit(screen, (0, 0))
    zoom_w = 1310
    zoom_h = 738
    zoomed = pygame.transform.scale(fb, (zoom_w, zoom_h))
    zoomed.set_alpha(250)
    screen.fill(bg)
    screen.blit(zoomed, ((1280 - zoom_w) // 2, (720 - zoom_h) // 2))

    # --- Color (more saturated) ---
    color_val = (knob4 + math.sin(t * 1.2) * 0.15 + math.sin(t * 0.3) * 0.1 + env * 0.25) % 1.0
    bright_color = eyesy.color_picker(color_val)
    # Boost brightness
    bright_color = (min(255, int(bright_color[0] * 1.4)),
                    min(255, int(bright_color[1] * 1.4)),
                    min(255, int(bright_color[2] * 1.4)))
    dim_color = (bright_color[0] // 2, bright_color[1] // 2, bright_color[2] // 2)

    # --- Contour point radius from sharpness ---
    point_radius = 1 + int((15.0 - effective_sharpness) / 3.0)
    if point_radius < 1:
        point_radius = 1
    glow_radius = 1 + int(env * 1.5)

    # --- Compute Chladni pattern parameters ---
    k = current_n * 3.14159
    n_val = current_n
    m_val = current_m

    # --- Pre-compute lookup arrays (eliminates all trig/bessel from inner loops) ---
    angle_step = 2.0 * 3.14159 / ANGULAR_STEPS
    n_ang = ANGULAR_STEPS + 1
    n_rad = RADIAL_STEPS

    cos_theta = [math.cos(ai * angle_step) for ai in range(n_ang)]
    sin_theta = [math.sin(ai * angle_step) for ai in range(n_ang)]
    cos_angular = [math.cos(m_val * (ai * angle_step + theta_offset)) for ai in range(n_ang)]
    bessel_vals = [_bessel_interp(n_val, k * ((ri + 1) / float(RADIAL_STEPS))) for ri in range(n_rad)]
    r_vals = [(ri + 1) / float(RADIAL_STEPS) for ri in range(n_rad)]

    # --- Center exclusion zone: keep rays out of the vortex area ---
    excl_r = 150 + int(env * 70)
    excl_r_sq = excl_r * excl_r

    # --- Contour scanning: detect zero crossings ---
    contour_points = []

    # Scan angular direction for each radial ring
    for ri in range(n_rad):
        bv = bessel_vals[ri]
        r_pr = r_vals[ri] * plate_r

        prev_f = None
        for ai in range(n_ang):
            f = bv * cos_angular[ai]

            if prev_f is not None and f * prev_f < 0:
                sx = int(plate_cx + cos_theta[ai] * r_pr)
                sy = int(plate_cy + sin_theta[ai] * r_pr)
                dx = sx - plate_cx
                dy = sy - plate_cy
                if dx * dx + dy * dy > excl_r_sq and 0 <= sx < 1280 and 0 <= sy < 720:
                    contour_points.append((sx, sy))

            prev_f = f

    # Scan radial direction for each angle to catch radial nodal lines
    for ai in range(ANGULAR_STEPS):
        ct = cos_theta[ai]
        st = sin_theta[ai]
        ang = cos_angular[ai]

        prev_f = None
        for ri in range(n_rad):
            f = bessel_vals[ri] * ang

            if prev_f is not None and f * prev_f < 0:
                r_pr = r_vals[ri] * plate_r
                sx = int(plate_cx + ct * r_pr)
                sy = int(plate_cy + st * r_pr)
                dx = sx - plate_cx
                dy = sy - plate_cy
                if dx * dx + dy * dy > excl_r_sq and 0 <= sx < 1280 and 0 <= sy < 720:
                    contour_points.append((sx, sy))

            prev_f = f

    # --- Draw dual-pass glow ---
    # Pass 1: glow (larger, dimmer)
    for pt in contour_points:
        pygame.draw.circle(screen, dim_color, pt, point_radius + 3)

    # Pass 2: bright core
    for pt in contour_points:
        pygame.draw.circle(screen, bright_color, pt, glow_radius)

    # --- Pulsing center circle ---
    center_r = 8 + int(math.sin(t * 1.5) * 12) + int(env * 25)
    if center_r < 3:
        center_r = 3
    center_cv = (color_val + 0.3) % 1.0
    center_col = eyesy.color_picker(center_cv)
    center_col = (min(255, int(center_col[0] * 1.5)),
                  min(255, int(center_col[1] * 1.5)),
                  min(255, int(center_col[2] * 1.5)))
    pygame.draw.circle(screen, center_col, (plate_cx, plate_cy), center_r)

    # --- Second pulsing center circle (different rate, color, phase) ---
    center_r2 = 5 + int(math.sin(t * 2.1 + 2.0) * 10) + int(env_l * 20)
    if center_r2 < 3:
        center_r2 = 3
    center_cv2 = (color_val + 0.55) % 1.0
    center_col2 = eyesy.color_picker(center_cv2)
    center_col2 = (min(255, int(center_col2[0] * 1.5)),
                   min(255, int(center_col2[1] * 1.5)),
                   min(255, int(center_col2[2] * 1.5)))
    pygame.draw.circle(screen, center_col2, (plate_cx, plate_cy), center_r2)

    # --- Third pulsing center circle (slowest, largest swings) ---
    center_r3 = 12 + int(math.sin(t * 0.8 + 4.5) * 18) + int(env_r * 30)
    if center_r3 < 3:
        center_r3 = 3
    center_cv3 = (color_val + 0.15) % 1.0
    center_col3 = eyesy.color_picker(center_cv3)
    center_col3 = (min(255, int(center_col3[0] * 1.5)),
                   min(255, int(center_col3[1] * 1.5)),
                   min(255, int(center_col3[2] * 1.5)))
    pygame.draw.circle(screen, center_col3, (plate_cx, plate_cy), center_r3)
