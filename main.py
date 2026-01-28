#!/usr/bin/env python3
"""DEPRECATED: Legacy pygame entry point.

Use main_qt.py instead. This file is maintained for backwards compatibility
but receives less attention than the Qt version.

EYESY Video Synthesizer Emulator - A macOS desktop application that emulates
the EYESY video synthesizer, supporting OS v2.3 and v3.1 behavior.

Usage:
    python main.py                      # Run with default settings
    python main.py --list-devices       # List audio input devices
    python main.py --audio-device NAME  # Use specific audio device
    python main.py --modes-path PATH    # Set modes directory
    python main.py --os v2              # Start with OS v2.3
    python main.py --test-signal sine   # Use test signal instead of mic

Controls:
    Tab         Toggle UI overlay
    B           Mode browser
    I           Audio input settings
    R           Reload current mode
    F1/F2       Switch OS version (v2.3/v3.1)
    C           Cycle controller mode
    F           Toggle fullscreen
    Left/Right  Previous/Next mode
    1-5         Select knob (keyboard mode)
    Up/Down     Adjust knob (keyboard mode)
    Space       Trigger
    ESC         Quit

Native macOS menus are also available via the menu bar.
"""
import argparse
import os
import sys
import warnings
from pathlib import Path
from typing import Optional

# Emit deprecation warning for this legacy entry point
warnings.warn(
    "main.py is deprecated. Use main_qt.py instead for the full-featured Qt version.",
    DeprecationWarning,
    stacklevel=2
)

# Set SDL environment variables BEFORE importing pygame
# This helps with macOS menu bar integration
if sys.platform == "darwin":
    os.environ.setdefault('SDL_VIDEO_MAC_FULLSCREEN_SPACES', '1')
    os.environ.setdefault('SDL_HINT_MAC_CTRL_CLICK_EMULATE_RIGHT_CLICK', '1')


def get_app_path() -> Path:
    """Get the application base path, handling both development and bundled app."""
    if getattr(sys, 'frozen', False):
        # Running as bundled app (PyInstaller)
        # sys._MEIPASS is the temp folder where PyInstaller extracts files
        return Path(sys._MEIPASS)
    else:
        # Running as script
        return Path(__file__).parent.absolute()


def get_user_data_path() -> Path:
    """Get path for user data (writable location for config, custom modes)."""
    if sys.platform == "darwin":
        # macOS: ~/Library/Application Support/EYESY Emulator
        base = Path.home() / "Library" / "Application Support" / "EYESY Emulator"
    elif sys.platform == "win32":
        # Windows: %APPDATA%/EYESY Emulator
        base = Path(os.environ.get("APPDATA", Path.home())) / "EYESY Emulator"
    else:
        # Linux: ~/.config/eyesy-emulator
        base = Path.home() / ".config" / "eyesy-emulator"

    base.mkdir(parents=True, exist_ok=True)
    return base




def create_native_menus():
    """Create native macOS menu bar."""
    if sys.platform != "darwin":
        return None

    try:
        from ui.native_menu import create_native_menu_bar
        return create_native_menu_bar()
    except ImportError as e:
        print(f"Warning: Native menu creation failed: {e}")
        return None
    except Exception as e:
        print(f"Warning: Native menu creation failed: {e}")
        return None


def list_audio_devices() -> None:
    """List available audio input devices and exit."""
    try:
        from audio import AudioManager
        devices = AudioManager.list_devices()

        if not devices:
            print("No audio input devices found.")
            print("Make sure sounddevice is installed: pip install sounddevice")
            return

        print("\nAvailable Audio Input Devices:")
        print("-" * 60)

        for dev in devices:
            default = " (default)" if dev.get('is_default') else ""
            print(f"  [{dev['index']:2d}] {dev['name']}{default}")
            print(f"       Channels: {dev['channels']}, "
                  f"Sample Rate: {dev['sample_rate']:.0f} Hz")

        print("-" * 60)
        print("\nUsage: python main.py --audio-device \"Device Name\"")
        print("       python main.py --audio-device 2  # Use device index")

    except ImportError as e:
        print(f"Error: {e}")
        print("Install required packages: pip install sounddevice numpy")


def list_midi_devices() -> None:
    """List available MIDI input devices."""
    try:
        from controllers import ControllerManager
        devices = ControllerManager.list_midi_devices()

        if not devices:
            print("No MIDI input devices found.")
            return

        print("\nAvailable MIDI Input Devices:")
        print("-" * 60)
        for i, name in enumerate(devices):
            print(f"  [{i:2d}] {name}")
        print("-" * 60)

    except ImportError as e:
        print(f"Error: {e}")
        print("Install required packages: pip install mido python-rtmidi")


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="EYESY Video Synthesizer Emulator",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__
    )

    parser.add_argument(
        "--list-devices", "-l",
        action="store_true",
        help="List available audio input devices and exit"
    )

    parser.add_argument(
        "--list-midi", "-m",
        action="store_true",
        help="List available MIDI input devices and exit"
    )

    parser.add_argument(
        "--audio-device", "-a",
        type=str,
        help="Audio input device name or index"
    )

    parser.add_argument(
        "--modes-path", "-p",
        type=str,
        help="Path to modes directory"
    )

    parser.add_argument(
        "--os", "-o",
        choices=["v2", "v3"],
        default=None,
        help="OS version to emulate (v2 or v3)"
    )

    parser.add_argument(
        "--test-signal", "-t",
        choices=["sine", "noise", "pulse", "sweep", "silent"],
        help="Use test signal instead of audio input"
    )

    parser.add_argument(
        "--fullscreen", "-f",
        action="store_true",
        help="Start in fullscreen mode"
    )

    parser.add_argument(
        "--width", "-W",
        type=int,
        default=None,
        help="Window width (default: 1280)"
    )

    parser.add_argument(
        "--height", "-H",
        type=int,
        default=None,
        help="Window height (default: 720)"
    )

    parser.add_argument(
        "--fps",
        type=int,
        default=None,
        help="Target frame rate (default: 30)"
    )

    parser.add_argument(
        "--config", "-c",
        type=str,
        help="Path to config file"
    )

    parser.add_argument(
        "--no-native-menus",
        action="store_true",
        help="Disable native macOS menus"
    )

    args = parser.parse_args()

    # Handle list commands
    if args.list_devices:
        list_audio_devices()
        return 0

    if args.list_midi:
        list_midi_devices()
        return 0

    # Native menu reference (will be created after pygame init)
    native_menu = None

    # Set up paths for bundled vs development
    app_path = get_app_path()
    user_data_path = get_user_data_path()

    # Change working directory to app path (for bundled app)
    os.chdir(app_path)

    # Load settings from user data path (writable)
    from config import Settings

    if args.config:
        config_path = args.config
    else:
        config_path = user_data_path / "config.json"
        # Copy default config if it doesn't exist
        if not config_path.exists():
            default_config = app_path / "config.json"
            if default_config.exists():
                import shutil
                shutil.copy(default_config, config_path)

    settings = Settings(str(config_path))

    # Set up modes path
    if args.modes_path:
        settings.set("modes_path", args.modes_path)
    elif settings.modes_path == "modes":
        # Use bundled modes if no custom path set
        bundled_modes = app_path / "modes"
        if bundled_modes.exists():
            settings.set("modes_path", str(bundled_modes))

        # Also check for user modes in ~/EYESY_Modes
        user_modes = Path.home() / "EYESY_Modes"
        if user_modes.exists() and not args.modes_path:
            settings.set("modes_path", str(user_modes))

    # Override settings from command line
    if args.audio_device:
        settings.audio_device = args.audio_device

    if args.os:
        settings.os_version = args.os

    if args.fullscreen:
        settings.fullscreen = True

    if args.width:
        settings.set("display.width", args.width)

    if args.height:
        settings.set("display.height", args.height)

    if args.fps:
        settings.set("display.fps", args.fps)

    # Import and run emulator
    try:
        from core import Emulator

        emulator = Emulator(settings)
        emulator.init()

        # Create native menus AFTER pygame init (adds to SDL's menu structure)
        if sys.platform == "darwin" and not args.no_native_menus:
            native_menu = create_native_menus()
            if native_menu:
                # Pass menu reference to emulator for state updates
                emulator.set_native_menu(native_menu)
                print("Native macOS menus enabled")

        # Use test signal if specified
        if args.test_signal:
            from audio import AudioManager
            source = emulator.audio_manager.create_test_source(args.test_signal)
            emulator.audio_manager.set_source(source)
            emulator.audio_manager.start()

        print(f"EYESY Emulator started")
        print(f"  OS: {settings.os_version}")
        print(f"  Modes: {settings.modes_path}")
        print(f"  Audio: {emulator.audio_manager.source_name}")
        print(f"  Resolution: {settings.display_width}x{settings.display_height}")
        print(f"  FPS: {settings.fps}")
        print()
        if native_menu:
            print("Use the menu bar or keyboard shortcuts to control the emulator")
        else:
            print("Press Tab to toggle UI, B for mode browser, ESC to quit")
        print()

        emulator.run()

    except ImportError as e:
        print(f"Error: Missing dependency: {e}")
        print("\nInstall required packages:")
        print("  pip install -r requirements.txt")
        return 1

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
