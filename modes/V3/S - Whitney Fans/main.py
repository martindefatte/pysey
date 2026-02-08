# BSD 2-Clause License
#
# Copyright (c) 2025, Martin Defatte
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
#
# Whitney Fans — John Whitney-inspired dual fan line visualization.
# Two coupled oscillators drive anchor points on Lissajous-like paths.
# Radiating fan lines create harmonic interference patterns with trails.
# Converted from a Processing sketch; uses the cross-version compatibility
# shim for OS v2.3 / v3.1 dual support.

import pygame
import math
import random

# --- Compatibility Shim (v2.3 / v3.1) ---
_compat_v3 = None

def compat_setup(api):
    global _compat_v3
    _compat_v3 = hasattr(api, 'trig')

def compat_trigger(api):
    if _compat_v3:
        return api.trig
    return api.audio_trig

def compat_audio_rms(api):
    if _compat_v3:
        left = 0.0
        right = 0.0
        for i in range(0, 100, 4):
            s = api.audio_in[i]
            left += s * s
            s = api.audio_in_r[i]
            right += s * s
        return math.sqrt(left / 25.0), math.sqrt(right / 25.0)
    else:
        mono = 0.0
        for i in range(0, 100, 4):
            s = api.audio_in[i] / 32767.0
            mono += s * s
        mono = math.sqrt(mono / 25.0)
        return mono, mono
# --- End Shim ---

TWO_PI = math.pi * 2.0

# Coupled oscillator phases
p1 = 0.0
p2 = 0.0

# Base oscillator speeds (slightly different for Whitney-style drift)
S1 = 0.017
S2 = 0.0224

# Smoothed anchor positions (for lerp)
a1sx = 0.0
a1sy = 0.0
a2sx = 0.0
a2sy = 0.0
ANCHOR_SLEW = 0.18

# Audio envelope
env = 0.0
vel = 0.0

# Kick impulses (trigger-driven, slow decay)
speed_kick = 0.0
spread_kick = 0.0
SPEED_KICK_DECAY = 0.965
SPREAD_KICK_DECAY = 0.972

# Smoothed loudness for speed modulation
loud_smooth = 0.0

# Veil surface
veil = None


def setup(screen, api):
    global p1, p2, a1sx, a1sy, a2sx, a2sy, veil

    compat_setup(api)

    xr = int(api.xres)
    yr = int(api.yres)

    # Seed phases randomly for variety on each load
    p1 = random.random() * TWO_PI
    p2 = random.random() * TWO_PI

    # Initial anchor positions
    a1sx = xr * 0.42
    a1sy = yr * 0.46
    a2sx = xr * 0.58
    a2sy = yr * 0.54

    veil = pygame.Surface((xr, yr))


def draw(screen, api):
    global p1, p2, a1sx, a1sy, a2sx, a2sy
    global env, vel, speed_kick, spread_kick, loud_smooth
    global veil

    xr = int(api.xres)
    yr = int(api.yres)

    # --- Background ---
    api.color_picker_bg(api.knob5)

    # --- Veil persistence ---
    veil_alpha = int(5 + api.knob2 * 25)
    veil.fill(api.bg_color)
    veil.set_alpha(veil_alpha)
    screen.blit(veil, (0, 0))

    # --- Audio ---
    rms_l, rms_r = compat_audio_rms(api)
    rms = (rms_l + rms_r) * 0.5

    # Spring-damped envelope
    force = rms - env
    vel += force * 0.4
    vel *= 0.85
    env += vel
    env = max(0.0, min(1.0, env))

    # --- Trigger → kick impulses ---
    if compat_trigger(api):
        speed_kick = min(1.0, speed_kick + 0.45)
        spread_kick = min(1.0, spread_kick + 0.45)

    # Decay kicks
    speed_kick *= SPEED_KICK_DECAY
    spread_kick *= SPREAD_KICK_DECAY

    # Smoothed loudness (for speed modulation)
    loud_smooth += (env - loud_smooth) * 0.09

    # --- Knob parameters ---
    N = int(10 + api.knob1 * 40)               # fan line count: 10-50
    speed_mul_base = 0.5 + api.knob3 * 2.5      # base speed: 0.5x-3.0x
    color_base = api.knob4

    # Speed scales with loudness + kick
    speed_mul = speed_mul_base * (1.0 + 0.9 * loud_smooth + 1.6 * speed_kick)
    speed_mul = min(speed_mul, speed_mul_base * 2.6)

    # --- Coupled phase evolution ---
    # Doubled from original (original was 60fps, EYESY is 30fps)
    p1 = (p1 + S1 * speed_mul) % TWO_PI
    p2 = (p2 + S2 * speed_mul + 0.0032 * math.sin(p1 * 3.0)) % TWO_PI

    # --- Anchor positions (parametric orbits) ---
    # Scale orbit radii relative to screen
    orbit_x = xr * 0.094   # ~120px at 1280
    orbit_y = yr * 0.125    # ~90px at 720
    drift_x = xr * 0.031   # ~40px at 1280
    drift_y = yr * 0.042   # ~30px at 720

    a1x = xr * 0.42 + orbit_x * math.cos(p1) + drift_x * math.cos(p2 * 3.0)
    a1y = yr * 0.46 + orbit_y * math.sin(p1 * 1.3) - drift_y * math.sin(p2 * 2.0)

    a2x = xr * 0.58 + orbit_x * math.cos(p2 * 1.1 + 0.8) - drift_x * 0.875 * math.cos(p1 * 2.7)
    a2y = yr * 0.54 + orbit_y * math.sin(p2 * 1.4 - 0.5) + drift_y * 0.833 * math.sin(p1 * 2.2)

    # Smooth anchor tracking (lerp)
    a1sx += (a1x - a1sx) * ANCHOR_SLEW
    a1sy += (a1y - a1sy) * ANCHOR_SLEW
    a2sx += (a2x - a2sx) * ANCHOR_SLEW
    a2sy += (a2y - a2sy) * ANCHOR_SLEW

    # --- Fan parameters ---
    base_len = min(xr, yr) * 0.47  # ~340px at 720p

    len1 = base_len * (0.78 + 0.38 * math.sin(p1 * 0.9 + 0.2))
    len2 = base_len * 1.06 * (0.78 + 0.38 * math.sin(p2 * 1.1 - 0.4))

    spread1 = 1.222 * (0.72 + 0.55 * spread_kick + 0.18 * env)
    spread2 = 1.361 * (0.72 + 0.55 * spread_kick + 0.18 * env)

    dir1 = p1 + 0.65 * math.sin(p2 * 2.0)
    dir2 = p2 - 0.65 * math.sin(p1 * 2.0)

    # --- Colors ---
    cv1 = (color_base + env * 0.08) % 1.0
    cv2 = (color_base + 0.4 + env * 0.08) % 1.0
    color1 = api.color_picker(cv1)
    color2 = api.color_picker(cv2)

    # Line weight oscillates subtly
    line_w = max(1, int(1.0 + 0.55 * (0.5 + 0.5 * math.sin(dir1 * 1.7))))

    # --- Draw fans ---
    _draw_fan(screen, a1sx, a1sy, dir1, spread1, len1, color1, N, line_w, 0.92)
    _draw_fan(screen, a2sx, a2sy, dir2, spread2, len2, color2, N, line_w, 0.78)

    # --- Connecting line between anchors ---
    mid_color = api.color_picker((color_base + 0.2) % 1.0)
    dim_color = (mid_color[0] // 4, mid_color[1] // 4, mid_color[2] // 4)
    pygame.draw.line(screen, dim_color,
                     (int(a1sx), int(a1sy)), (int(a2sx), int(a2sy)), 1)


def _draw_fan(screen, ax, ay, direction, spread, length, color, n, line_w, sat_scale):
    """Draw a fan of n lines radiating from (ax, ay)."""
    iax = int(ax)
    iay = int(ay)
    n_minus_1 = float(max(n - 1, 1))

    for i in range(n):
        u = (i / n_minus_1) * 2.0 - 1.0   # -1..1 across fan
        ang = direction + u * spread

        x2 = int(ax + math.cos(ang) * length)
        y2 = int(ay + math.sin(ang) * length)

        # Brightness: center of fan is brightest
        bri = 0.5 + 0.5 * (1.0 - abs(u))
        bri *= sat_scale

        lc = (max(0, min(255, int(color[0] * bri))),
              max(0, min(255, int(color[1] * bri))),
              max(0, min(255, int(color[2] * bri))))

        pygame.draw.line(screen, lc, (iax, iay), (x2, y2), line_w)
