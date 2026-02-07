#!/usr/bin/env python3
"""
EYESY Mode Compatibility Test Harness

Tests all installed V2 modes for Python 3 / pygame 2.x compatibility.
Loads each mode, runs setup() and draw() for several frames, captures any errors.

Usage:
    python test_all_modes.py [--frames N] [--output FILE]
"""

import os
import sys
import argparse
import traceback
import time
import inspect
from pathlib import Path
from datetime import datetime

# Add project to path
sys.path.insert(0, str(Path(__file__).parent))

# Set SDL to use dummy video driver
os.environ['SDL_VIDEODRIVER'] = 'dummy'

import pygame
import numpy as np

# Apply Python 2 compatibility patches
from core.mode_loader import patch_pygame_gfxdraw, patch_random_module, patch_pygame_draw, patch_imp_module
patch_pygame_gfxdraw()
patch_random_module()
patch_pygame_draw()
patch_imp_module()

from core.mode_loader import ModeLoader
from os_layer.os_v2 import ETC
from os_layer.os_v3 import Eyesy


class TestResult:
    PASS = "PASS"
    FAIL_LOAD = "FAIL_LOAD"
    FAIL_SETUP = "FAIL_SETUP"
    FAIL_DRAW = "FAIL_DRAW"


def test_mode(mode, screen, os_obj, num_frames=30):
    """Test a single mode, returns (result, error_message)."""

    # Check if mode loaded successfully
    if mode.error:
        return TestResult.FAIL_LOAD, mode.error

    if not mode.draw:
        return TestResult.FAIL_LOAD, "No draw() function"

    # Set mode root (folder, not file)
    os_obj.mode_root = str(mode.path.parent)

    # Reset OS state
    os_obj.auto_clear = True
    os_obj.bg_color = (0, 0, 0)

    # Test setup() - detect v2 vs v3 signature
    if mode.setup:
        try:
            sig = inspect.signature(mode.setup)
            if len(sig.parameters) == 1:
                # v3 style: setup(eyesy)
                os_obj._screen = screen
                mode.setup(os_obj)
            else:
                # v2 style: setup(screen, etc)
                mode.setup(screen, os_obj)
        except Exception as e:
            return TestResult.FAIL_SETUP, f"{type(e).__name__}: {e}\n{traceback.format_exc()}"

    # Test draw() for multiple frames
    for frame in range(num_frames):
        # Simulate audio input (numpy array like real audio manager provides)
        os_obj._audio_in = np.zeros(100, dtype=np.float32)
        os_obj.audio_trig = (frame == 0)  # Trigger on first frame
        os_obj.midi_note_new = False

        # Vary knobs slightly
        for i in range(1, 6):
            os_obj.set_knob(i, 0.5 + (frame % 10) * 0.01)

        try:
            # Clear screen if auto_clear
            if os_obj.auto_clear:
                screen.fill(os_obj.bg_color)

            # Call draw - detect v2 vs v3 signature
            draw_sig = inspect.signature(mode.draw)
            if len(draw_sig.parameters) == 1:
                # v3 style: draw(eyesy)
                os_obj._screen = screen
                mode.draw(os_obj)
            else:
                # v2 style: draw(screen, etc)
                mode.draw(screen, os_obj)

        except Exception as e:
            return TestResult.FAIL_DRAW, f"Frame {frame}: {type(e).__name__}: {e}\n{traceback.format_exc()}"

    return TestResult.PASS, None


def main():
    parser = argparse.ArgumentParser(description="Test EYESY modes for compatibility")
    parser.add_argument("--frames", type=int, default=30, help="Frames to test per mode")
    parser.add_argument("--output", type=str, default=None, help="Output report file")
    parser.add_argument("--modes-path", type=str, default=None, help="Path to modes folder")
    parser.add_argument("--os", type=str, default="v2", choices=["v2", "v3"], help="OS version (v2 or v3)")
    args = parser.parse_args()

    # Initialize pygame
    pygame.init()
    pygame.display.set_mode((1280, 720))
    screen = pygame.Surface((1280, 720))

    # Create OS object based on version
    os_version = args.os
    if os_version == "v2":
        os_obj = ETC()
    else:
        os_obj = Eyesy()
    os_obj.xres = 1280
    os_obj.yres = 720

    # Find modes path
    if args.modes_path:
        modes_path = Path(args.modes_path)
    else:
        # Default to user's Pysey Modes
        modes_path = Path.home() / "Documents" / "Pysey Modes"

    if not modes_path.exists():
        print(f"Modes path not found: {modes_path}")
        sys.exit(1)

    # Initialize mode loader
    mode_loader = ModeLoader(modes_path, os_version=os_version)
    mode_loader.scan_modes()

    print(f"Found {mode_loader.mode_count} {os_version.upper()} modes")
    print(f"Testing with {args.frames} frames per mode\n")

    # Test results
    results = {
        TestResult.PASS: [],
        TestResult.FAIL_LOAD: [],
        TestResult.FAIL_SETUP: [],
        TestResult.FAIL_DRAW: [],
    }

    modes = mode_loader.modes

    for i, mode in enumerate(modes):
        print(f"[{i+1}/{len(modes)}] {mode.name}...", end=" ", flush=True)

        # Load the mode if not already loaded
        if not mode.module:
            mode_loader.load_mode(mode)

        result, error = test_mode(mode, screen, os_obj, args.frames)
        results[result].append((mode.name, error))

        if result == TestResult.PASS:
            print("PASS")
        else:
            print(f"{result}")
            if error:
                # Print first line of error
                first_line = error.split('\n')[0][:60]
                print(f"    {first_line}")

    # Summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"PASS:       {len(results[TestResult.PASS])}")
    print(f"FAIL_LOAD:  {len(results[TestResult.FAIL_LOAD])}")
    print(f"FAIL_SETUP: {len(results[TestResult.FAIL_SETUP])}")
    print(f"FAIL_DRAW:  {len(results[TestResult.FAIL_DRAW])}")
    print(f"TOTAL:      {len(modes)}")

    # Generate report
    report = []
    report.append(f"# EYESY {os_version.upper()} Mode Compatibility Report")
    report.append(f"Generated: {datetime.now().isoformat()}")
    report.append(f"Modes tested: {len(modes)}")
    report.append(f"Frames per mode: {args.frames}")
    report.append("")
    report.append("## Summary")
    report.append(f"- PASS: {len(results[TestResult.PASS])}")
    report.append(f"- FAIL_LOAD: {len(results[TestResult.FAIL_LOAD])}")
    report.append(f"- FAIL_SETUP: {len(results[TestResult.FAIL_SETUP])}")
    report.append(f"- FAIL_DRAW: {len(results[TestResult.FAIL_DRAW])}")
    report.append("")

    if results[TestResult.FAIL_LOAD]:
        report.append("## Load Failures")
        for name, error in results[TestResult.FAIL_LOAD]:
            report.append(f"\n### {name}")
            report.append("```")
            report.append(error or "Unknown error")
            report.append("```")

    if results[TestResult.FAIL_SETUP]:
        report.append("\n## Setup Failures")
        for name, error in results[TestResult.FAIL_SETUP]:
            report.append(f"\n### {name}")
            report.append("```")
            report.append(error or "Unknown error")
            report.append("```")

    if results[TestResult.FAIL_DRAW]:
        report.append("\n## Draw Failures")
        for name, error in results[TestResult.FAIL_DRAW]:
            report.append(f"\n### {name}")
            report.append("```")
            report.append(error or "Unknown error")
            report.append("```")

    if results[TestResult.PASS]:
        report.append("\n## Passing Modes")
        for name, _ in sorted(results[TestResult.PASS]):
            report.append(f"- {name}")

    report_text = "\n".join(report)

    # Output report
    if args.output:
        with open(args.output, 'w') as f:
            f.write(report_text)
        print(f"\nReport saved to: {args.output}")
    else:
        print("\n" + report_text)

    pygame.quit()

    # Exit with error code if any failures
    total_failures = len(results[TestResult.FAIL_LOAD]) + len(results[TestResult.FAIL_SETUP]) + len(results[TestResult.FAIL_DRAW])
    sys.exit(1 if total_failures > 0 else 0)


if __name__ == "__main__":
    main()
