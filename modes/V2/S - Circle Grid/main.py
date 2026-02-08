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

# State
rotation = 0


def setup(screen, etc):
    global rotation
    rotation = 0


def draw(screen, etc):
    global rotation

    # Get parameters
    grid_size = 3 + int(etc.knob1 * 10)  # 3-13 circles per row
    base_radius = 10 + etc.knob2 * 50  # 10-60 base radius
    hue = etc.knob3
    audio_react = etc.knob4 * 2  # 0-2 reactivity
    rotation_speed = (etc.knob5 - 0.5) * 0.1  # -0.05 to 0.05

    # Update rotation
    rotation += rotation_speed

    # Screen dimensions
    width = screen.get_width()
    height = screen.get_height()

    # Calculate grid spacing
    spacing_x = width / (grid_size + 1)
    spacing_y = height / (grid_size + 1)

    # Get audio data (int16 on v2, normalize to 0-1 range)
    audio = etc.audio_in
    audio_level = 0
    if len(audio) > 0:
        for s in audio:
            audio_level += abs(s)
        audio_level = audio_level / (len(audio) * 32767.0)

    # Draw circles
    for row in range(grid_size):
        for col in range(grid_size):
            # Calculate position with rotation
            cx = spacing_x * (col + 1)
            cy = spacing_y * (row + 1)

            # Rotate around center
            dx = cx - width / 2
            dy = cy - height / 2
            dist = math.sqrt(dx * dx + dy * dy)
            angle = math.atan2(dy, dx) + rotation

            px = int(width / 2 + dist * math.cos(angle))
            py = int(height / 2 + dist * math.sin(angle))

            # Calculate radius based on audio (normalize int16)
            index = (row * grid_size + col) % len(audio)
            sample = abs(audio[index]) / 32767.0 if index < len(audio) else 0
            radius = int(base_radius + sample * base_radius * audio_react)

            # Color variation based on position
            circle_hue = (hue + row * 0.05 + col * 0.03) % 1.0
            color = etc.color_picker(circle_hue)

            # Draw circle
            if radius > 0:
                pygame.draw.circle(screen, color, (px, py), radius)

    # Trigger effect: expand all circles briefly
    if etc.audio_trig:
        # Draw a flash ring
        pygame.draw.circle(
            screen,
            etc.color_picker(hue),
            (width // 2, height // 2),
            int(min(width, height) * 0.4),
            3
        )
