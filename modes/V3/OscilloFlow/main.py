'''
         Aw, f*ck it, Dude. Let’s go bowling.
\____________   ___________________________________/                     
             \ |      @@@@@@*@@,@@@@@@@@*                                   
              \|   @@(%@@@@@##//@@ @@###@@                 
                  &@@**@@&@@@@@@&@.@@@/@ @.                
                  (@#                   * &                
                 .@@                     *@@               
                 %/  @@@@@@@/   @@@@@@@, @#                
                 ./ @@@@@@@@@  @@@@@@@@@@ @                
                    @@@&&%%@    @@@@@@@@@                  
                    /@...@        @ ,,(@                                                          
                           @@(,@@                          
                         @@@@.@@@@@                        
                        @(        *@                                    
                  @/  @     (@@.     @   @                 
                   #@@*     (@@#      #@@                  
                     @@@( .@@@@@@  .@@@#                   
                       @@@@@@@@@@@@@@,                     
                          @@@@@@@@(    
%
'''
#   OscilloFlow by TRC 2026 / Art by https://github.com/akaienso/fortune-mod-lebowski
import pygame
import math
import random

# Global variables for state
phase = 0.0
env = 0.0
vel = 0.0
last_frame = None

def setup(screen, eyesy):
    global phase, env, vel, last_frame
    phase = 0.0
    env = 0.0
    vel = 0.0
    last_frame = None

def draw(screen, eyesy):
    global phase, env, vel, last_frame

    w = int(eyesy.xres)
    h = int(eyesy.yres)
    cx = w // 2
    cy = h // 2
    max_r = min(w, h) * 0.55

    # --- AUDIO ---
    audio = sum(abs(a) for a in eyesy.audio_in) / len(eyesy.audio_in)
    audio_norm = min(audio / 14000.0, 1.0)

    # Physical envelope (spring system) for smooth movement
    force = audio_norm - env
    vel += force * 0.4
    vel *= 0.85
    env += vel

    # --- CONTROLS ---
    points = int(180 + eyesy.knob1 * 700)
    chaos = eyesy.knob2          # instability/tearing
    spin = eyesy.knob3 * 0.08    # rotation speed
    color = eyesy.color_picker(eyesy.knob4)
    
    # Get current background color
    bg_color = eyesy.color_picker_bg(0) 

    # Feedback Control (Knob 5)
    # Middle is static, left is zoom out, right is zoom in
    zoom = 0.95 + (eyesy.knob5 * 0.1)

    # --- HALL OF MIRRORS EFFECT ---
    if last_frame is not None:
        # Scale the previous frame to create the tunnel
        new_w = int(w * zoom)
        new_h = int(h * zoom)
        
        # Scale the captured surface
        feedback = pygame.transform.scale(last_frame, (new_w, new_h))
        
        # Subtle rotation based on Knob 3 to create a spiral effect
        if abs(spin) > 0.001:
            feedback = pygame.transform.rotate(feedback, spin * 20)
        
        # Center the feedback
        fx = cx - (feedback.get_width() // 2)
        fy = cy - (feedback.get_height() // 2)
        
        # Fill screen with bg_color 
        screen.fill(bg_color)
        
        # Draw the feedback loop back onto the screen
        screen.blit(feedback, (fx, fy))
    else:
        # Initial clear for the very first frame
        screen.fill(bg_color)

    # --- DRAWING NEW GEOMETRY ---
    phase += spin + vel * 0.2
    step = math.tau / points

    prev = None
    for i in range(points + 1):
        a = i * step + phase
        base_r = max_r * (0.2 + 0.8 * env)
        
        # Asymmetric tearing
        tear = (
            math.sin(a * 3 + phase) + 
            math.sin(a * 7 - phase * 1.3)
        ) * chaos * max_r * env * 0.12
        
        # High-frequency ripple
        ripple = math.sin(a * points * 0.08 + phase * 2) * chaos * 40 * env
        
        r = base_r + tear + ripple

        x = cx + math.cos(a) * r
        y = cy + math.sin(a) * r

        if prev:
            pygame.draw.line(screen, color, prev, (int(x), int(y)), 3)
        prev = (int(x), int(y))

    # Store the current screen for the next frame's feedback loop
    last_frame = screen.copy()