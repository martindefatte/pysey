import os
import pygame
import time
import random
import sys

class KnobCountdown:
    def __init__(self, knob):
        self.knob = knob
        self.countdown_value = 0
        self.fake_val = 0
        self.fake_val_old = 1
        self.direction = 1 
        self.dir_counter = 0
        self.dir_counter_max = random.choice([9, 10, 11, 12, 13]) 
        

    def update(self, etc):
        
        if self.fake_val_old != self.fake_val :
            self.dir_counter += 1
            if self.dir_counter >= self.dir_counter_max :
                self.direction = random.choice([-1, 1])  # choose a direction
                self.dir_counter = 0
            self.fake_val_old = self.fake_val

        if self.direction == -1 : 
            self.countdown_value -= .01
            if self.countdown_value <= 0:
                self.countdown_value = self.fake_val
                
        if self.direction == 1 : 
            self.countdown_value += .01
            if self.countdown_value >= 1:
                self.countdown_value = self.fake_val
        
        return self.countdown_value

i = 0
old_i = 0
mode_trigger = False
y = 0
count1 = 0 # knob1 - sets how frequently 'knob' values are randomized
count2 = 0 # knob2 - sets how frequently the audio trigger is set
count3 = 0 # knob3 - sets how frequently the a new mode is chosen
# Knob4 is opacity of trails/veil 
# Knob5 does not control anything

def setup(screen, etc):
    global i, old_i, mode_trigger, y
    global knob1_countdown, knob2_countdown, knob3_countdown, knob4_countdown, knob5_countdown
    i = 0
    old_i = 0
    mode_trigger = False
    y = 0
    
    knob1_countdown = KnobCountdown('knob1')
    knob2_countdown = KnobCountdown('knob2')
    knob3_countdown = KnobCountdown('knob3')
    knob4_countdown = KnobCountdown('knob4')
    knob5_countdown = KnobCountdown('knob5')

def draw(screen, etc):
    global i, old_i, mode_trigger, y, count1, count2, count3
    global knob1_countdown, knob2_countdown, knob3_countdown, knob4_countdown, knob5_countdown
    
    #back up the x & y resolutions
    xres_backup = etc.xres
    yres_backup = etc.yres
    
    #back up knobs
    knob1_backup = etc.knob1
    knob2_backup = etc.knob2
    knob3_backup = etc.knob3
    knob4_backup = etc.knob4
    knob5_backup = etc.knob5
    

    top_mode = etc.mode 
    
    count1max = etc.knob1 * 100 #sets how frequently 'knob' values are randomized
    count2max = etc.knob2 * 100 #sets how frequently the audio trigger is set
    count3max = etc.knob3 * 100 #sets how frequently the a new mode is chosen

#------------Random Mode Selection Begin
    count3 += 1
    if count3 > count3max :
        count3 = 0
        mode_trigger = True

    if mode_trigger and len(etc.mode_names) > 2 : #don't want to run it if there are only this mode + one other (stuck loop)
        i = random.randrange(0, len(etc.mode_names))
        while i == old_i or etc.mode_names[i] == top_mode : #pick again if new random was it was same as current
            i = random.randrange(0, len(etc.mode_names))

    mode_name = etc.mode_names[i]
    while mode_name == top_mode: #check that it isn't going to load itself
        i = random.randrange(0, len(etc.mode_names))
        mode_name = etc.mode_names[i]
    mode = sys.modules[mode_name]
    
    
    mode_root_backup = etc.mode_root #back up the real root mode (this mode)
    etc.mode_root = etc.MODES_PATH + mode_name + "/" #set the 'fake' root mode (the randomly picked mode)
#------------Random Mode Selection End
    

    #use the random knob values
    count1 += 1
    count2 += 1

    
    #etc.audio_trig set. 
    #this is useful for modes that use the audio_trig to resize, reposition, rotate, etc., elements
    if count2 > count2max :
        count2 = 0

        if etc.audio_trig :
            etc.audio_trig = False
        else :
            etc.audio_trig = True
    

    if count1 > count1max :
        knob1_countdown.fake_val = random.uniform(0.0, 1.0)
        knob2_countdown.fake_val = random.uniform(0.0, 1.0)
        knob3_countdown.fake_val = random.uniform(0.0, 1.0)
        knob4_countdown.fake_val = random.uniform(0.0, 1.0)
        knob5_countdown.fake_val = random.uniform(0.0, 1.0)
        count1 = 0
    etc.knob1 = knob1_countdown.update(etc)
    etc.knob2 = knob2_countdown.update(etc)
    etc.knob3 = knob3_countdown.update(etc)
    etc.knob4 = knob4_countdown.update(etc)
    etc.knob5 = knob5_countdown.update(etc)


    #draw the random mode:
    mode.draw(screen, etc)
    

    
    mode_trigger = False
    old_i = i
    
    #restore x & y resolutions
    etc.xres = xres_backup
    etc.yres = yres_backup
    
    #restore knobs
    etc.knob1 = knob1_backup
    etc.knob2 = knob2_backup
    etc.knob3 = knob3_backup
    etc.knob4 = knob4_backup
    etc.knob5 = knob5_backup
    
    #Trails
    veil = pygame.Surface((1280,720))  
    veil.set_alpha(int(etc.knob4 * 200))
    veil.fill((etc.bg_color[0],etc.bg_color[1],etc.bg_color[2])) 
    screen.blit(veil, (0,0))
    
    #restore current mode
    etc.mode_root = mode_root_backup
    