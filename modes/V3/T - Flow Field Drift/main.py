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
import random
import time

# Flow field grid
GRID_W = 22
GRID_H = 13
CELL_SIZE = 60
NUM_PARTICLES = 600

# Spring-damped audio envelope
env = 0.0
vel = 0.0

# Shockwave state
shock = 0

# Flow field time evolution
time_offset = 0.0

# Global rotation angle
rot_angle = 0.0

# Particle state
particles_x = []
particles_y = []
particles_speed = []

# Flow angle grid
flow_angles = None

# Veil surface for persist trails
veil = None

# Trig tables
sin_table = []
cos_table = []


def setup(screen, eyesy):
    global particles_x, particles_y, particles_speed
    global flow_angles, veil
    global sin_table, cos_table

    # Pre-compute trig tables (360 entries)
    sin_table = [0.0] * 360
    cos_table = [0.0] * 360
    for i in range(360):
        rad = i * math.pi / 180.0
        sin_table[i] = math.sin(rad)
        cos_table[i] = math.cos(rad)

    # Initialize flow angle grid
    flow_angles = [[0.0] * GRID_W for _ in range(GRID_H)]

    # Initialize particles with per-particle speed factor
    particles_x = [random.random() * 1280.0 for _ in range(NUM_PARTICLES)]
    particles_y = [random.random() * 720.0 for _ in range(NUM_PARTICLES)]
    particles_speed = [0.7 + random.random() * 0.6 for _ in range(NUM_PARTICLES)]
    # Create veil surface
    veil = pygame.Surface((1280, 720))


def _respawn_edge(idx):
    """Respawn particle at a random screen edge."""
    edge = random.randint(0, 3)
    if edge == 0:  # top
        particles_x[idx] = random.random() * 1280.0
        particles_y[idx] = 0.0
    elif edge == 1:  # bottom
        particles_x[idx] = random.random() * 1280.0
        particles_y[idx] = 719.0
    elif edge == 2:  # left
        particles_x[idx] = 0.0
        particles_y[idx] = random.random() * 720.0
    else:  # right
        particles_x[idx] = 1279.0
        particles_y[idx] = random.random() * 720.0


def _compute_flow_field(noise_scale, z_off):
    """Compute flow angles using layered sine/cosine waves."""
    for y in range(GRID_H):
        row = flow_angles[y]
        for x in range(GRID_W):
            fx = x * 0.3 * noise_scale
            fy = y * 0.4 * noise_scale
            angle = (math.sin(fx + z_off * 0.3) * 2.0 +
                     math.cos(fy + z_off * 0.2) * 2.0 +
                     math.sin(x * 0.1 * noise_scale + y * 0.2 * noise_scale + z_off * 0.15) * 1.5 +
                     math.sin(fx * 0.7 + z_off) * 1.0 +
                     math.cos(fy * 0.5 + z_off * 0.8) * 1.0)
            row[x] = angle


def draw(screen, eyesy):
    global env, vel, shock, time_offset, rot_angle

    t = time.time()

    # Background color
    eyesy.color_picker_bg(eyesy.knob5)

    # -- No veil fade: particles paint the canvas, colors accumulate --
    # The flow field patterns emerge as persistent strokes
    pass

    # -- Audio (normalize int16 to float if needed) --
    rms = 0.0
    audio = eyesy.audio_in
    peak_a = 0.0
    for i in range(0, 100, 10):
        v = audio[i]
        if v < 0:
            v = -v
        if v > peak_a:
            peak_a = v
    if peak_a > 2.0:
        norm = 1.0 / 32767.0
        audio = [s * norm for s in audio]
    for i in range(0, 100, 4):
        s = audio[i]
        rms += s * s
    rms = math.sqrt(rms / 25.0)

    # -- Spring-damped envelope --
    force = rms - env
    vel += force * 0.4
    vel *= 0.85
    env += vel
    if env < 0.0:
        env = 0.0
    elif env > 1.0:
        env = 1.0

    # -- Shockwave from trigger --
    if eyesy.trig:
        shock = 15
    noise_amp = 1.0
    if shock > 0:
        noise_amp = 1.0 + 2.0 * (shock / 15.0)
        shock -= 1

    # -- Knob mappings --
    # K1: density vs size tradeoff (low = fewer/larger, high = more/smaller)
    particle_density = int(300 + eyesy.knob1 * 300)
    base_radius = int(6 + (1.0 - eyesy.knob1) * 6)  # 6-12 inverse of density
    noise_scale = 0.5 + eyesy.knob2 * 2.5
    base_speed = 1.0 + eyesy.knob3 * 4.0
    color_base = eyesy.knob4

    # Adjust particle count toward target
    count = len(particles_x)
    target = max(300, particle_density)
    if target > count:
        for _ in range(min(target - count, 30)):
            nx = random.random() * 1280.0
            ny = random.random() * 720.0
            particles_x.append(nx)
            particles_y.append(ny)
            particles_speed.append(0.7 + random.random() * 0.6)
    elif target < count:
        diff = min(count - target, 30)
        del particles_x[count - diff:]
        del particles_y[count - diff:]
        del particles_speed[count - diff:]

    # -- Flow field evolves continuously with time --
    time_offset += 0.005 + env * 0.04
    field_z = time_offset + math.sin(t * 0.2) * 2.0

    # Recompute flow field with shockwave amplitude
    _compute_flow_field(noise_scale * noise_amp, field_z)

    # -- Speed varies with audio --
    speed_mult = base_speed * (0.7 + env * 1.2)

    # -- Slow global rotation --
    rot_angle += 0.002 + env * 0.003
    cos_r = math.cos(rot_angle)
    sin_r = math.sin(rot_angle)

    # -- Update and draw all particles --
    count = len(particles_x)
    TWO_PI = 6.283185307
    sin_t_color = math.sin(t * 0.3) * 0.1  # Cache outside loop
    for i in range(count):
        px = particles_x[i]
        py = particles_y[i]
        spd = particles_speed[i]

        # Grid cell lookup
        gx = int(px / CELL_SIZE)
        gy = int(py / CELL_SIZE)
        if gx < 0:
            gx = 0
        elif gx >= GRID_W:
            gx = GRID_W - 1
        if gy < 0:
            gy = 0
        elif gy >= GRID_H:
            gy = GRID_H - 1

        angle = flow_angles[gy][gx]

        # Direction from angle
        deg = int(angle * 57.2957795) % 360
        if deg < 0:
            deg += 360
        dx = cos_table[deg] * speed_mult * spd
        dy = sin_table[deg] * speed_mult * spd

        # Update position
        px += dx
        py += dy

        # Respawn at edge if off screen
        if px < -5 or px > 1285 or py < -5 or py > 725:
            _respawn_edge(i)
            px = particles_x[i]
            py = particles_y[i]

        particles_x[i] = px
        particles_y[i] = py

        # Rotate draw position around screen center
        rx = px - 640.0
        ry = py - 360.0
        draw_x = 640.0 + rx * cos_r - ry * sin_r
        draw_y = 360.0 + rx * sin_r + ry * cos_r

        # Distance from center determines particle size (cheap approximation)
        abs_rx = rx if rx > 0 else -rx
        abs_ry = ry if ry > 0 else -ry
        dist = abs_rx + abs_ry  # Manhattan distance, ~1.4x actual
        radius = base_radius + int(dist / 300.0)
        if radius > 14:
            radius = 14

        # -- Color cycling: knob4 dominant + subtle flow angle variation --
        angle_norm = (angle / TWO_PI) % 1.0
        if angle_norm < 0.0:
            angle_norm += 1.0
        color_val = (color_base + angle_norm * 0.25 + sin_t_color + env * 0.15) % 1.0
        color = eyesy.color_picker(color_val)
        # Boost brightness
        color = (min(255, int(color[0] * 1.5)),
                 min(255, int(color[1] * 1.5)),
                 min(255, int(color[2] * 1.5)))

        # Draw particle circle at rotated position
        ix = int(draw_x)
        iy = int(draw_y)
        if -10 <= ix < 1290 and -10 <= iy < 730:
            pygame.draw.circle(screen, color, (ix, iy), radius)
