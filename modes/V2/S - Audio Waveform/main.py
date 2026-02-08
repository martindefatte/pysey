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


def setup(screen, etc):
    """Called once when mode is loaded."""
    pass


def draw(screen, etc):
    """Called every frame."""
    # Get parameters from knobs
    # Height divisor: smaller = taller waveform (matching C&G's /90 approach)
    height_div = 30 + (1 - etc.knob1) * 150  # Range: 30-180
    thickness = max(1, int(etc.knob2 * 5))  # 1-5 pixels
    hue = etc.knob3
    y_offset = int((etc.knob4 - 0.5) * 400)  # -200 to +200
    bg_brightness = int(etc.knob5 * 40)  # 0-40

    # Background - only clear if auto_clear is enabled (persist OFF)
    if etc.auto_clear:
        screen.fill((bg_brightness, bg_brightness, bg_brightness))

    # Get screen dimensions
    width = screen.get_width()
    height = screen.get_height()
    center_y = height // 2 + y_offset

    # Get color from color picker
    color = etc.color_picker(hue)

    # Get audio samples (int16 scale: -32768 to 32767 on hardware)
    audio = etc.audio_in

    # Draw waveform
    # Divide audio values to bring into screen coordinate range
    # This matches how official C&G modes handle audio_in
    points = []
    num_samples = len(audio)
    for i in range(num_samples):
        x = int(i * width / num_samples)
        # Divide audio by height_div to convert from int16 scale to pixels
        y = int(center_y - audio[i] / height_div)
        points.append((x, y))

    # Draw as connected lines
    if len(points) >= 2:
        pygame.draw.lines(screen, color, False, points, thickness)

    # Draw center line (subtle)
    pygame.draw.line(
        screen,
        (50, 50, 50),
        (0, center_y),
        (width, center_y),
        1
    )

