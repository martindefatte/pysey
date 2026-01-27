import pygame.midi
import time

pygame.midi.init()

print("MIDI devices found:")
for i in range(pygame.midi.get_count()):
    print(i, pygame.midi.get_device_info(i))

device_id = None

for i in range(pygame.midi.get_count()):
    interface, name, is_input, is_output, is_opened = pygame.midi.get_device_info(i)
    print(i, interface, name, is_input, is_output)

    if is_input and b"IAC" in name:
        device_id = i
        break


if device_id is None:
    print("❌ No IAC MIDI input found")
    exit()

print("✅ Using IAC device:", device_id)
midi_in = pygame.midi.Input(device_id)


print("✅ Using IAC device:", device_id)

midi_in = pygame.midi.Input(device_id)

print("🎹 Waiting for MIDI notes...")
while True:
    if midi_in.poll():
        events = midi_in.read(10)
        print(events)
    time.sleep(0.01)

