#!/usr/bin/env python3
"""EYESY Video Synthesizer Emulator - Qt Version

A macOS desktop application that emulates the EYESY video synthesizer,
with native macOS menus and proper keyboard handling.

Usage:
    python main_qt.py                      # Run with default settings
    python main_qt.py --list-devices       # List audio input devices
    python main_qt.py --audio-device NAME  # Use specific audio device
    python main_qt.py --modes-path PATH    # Set modes directory
    python main_qt.py --os v2              # Start with OS v2.3
    python main_qt.py --test-signal sine   # Use test signal instead of mic
"""
import argparse
import os
import sys
from pathlib import Path
from typing import Optional

# Set SDL to use dummy video driver (Qt handles display)
# Note: We only set video driver to dummy. Audio uses sounddevice/PortAudio, not SDL.
os.environ['SDL_VIDEODRIVER'] = 'dummy'

# Ensure SSL certificates are available (python.org Python uses its own OpenSSL,
# not the macOS system keychain). Without this, HTTPS requests fail in the
# packaged app where the hardcoded cert path doesn't exist.
try:
    import certifi
    os.environ.setdefault('SSL_CERT_FILE', certifi.where())
except ImportError:
    pass  # Fall back to system certs if certifi not available


def get_app_path() -> Path:
    """Get the application base path, handling both development and bundled app.

    Supports:
    - Development: returns directory containing main_qt.py
    - py2app: returns Contents/Resources/ inside app bundle
    - PyInstaller: returns sys._MEIPASS (extracted temp directory)
    """
    if getattr(sys, 'frozen', False):
        # Bundled app
        if hasattr(sys, '_MEIPASS'):
            # PyInstaller
            return Path(sys._MEIPASS)
        else:
            # py2app - __file__ points to script in Contents/Resources/
            return Path(__file__).parent.absolute()
    else:
        # Development mode
        return Path(__file__).parent.absolute()


def is_packaged_app() -> bool:
    """Check if running as a packaged app (py2app or PyInstaller)."""
    return getattr(sys, 'frozen', False)


def get_user_modes_path() -> Path:
    """Get the default user-writable modes folder location."""
    return Path.home() / "Documents" / "Pysey Modes"


def setup_user_modes_folder(bundled_modes: Path, user_modes: Path) -> bool:
    """Copy bundled modes to user folder on first launch of packaged app.

    Only called for packaged apps when no valid user modes folder exists.
    Returns True if setup was successful.
    """
    import shutil

    print(f"First launch: Setting up user modes folder at {user_modes}")

    try:
        # Create the user modes folder
        user_modes.mkdir(parents=True, exist_ok=True)

        # Copy each subfolder from bundled modes
        for folder in ['V2', 'V3', 'Custom', 'Scenes', 'System']:
            src = bundled_modes / folder
            dst = user_modes / folder
            if src.exists() and not dst.exists():
                print(f"  Copying {folder}/...")
                shutil.copytree(src, dst)

        print(f"  Setup complete: {user_modes}")
        return True

    except Exception as e:
        print(f"  Setup failed: {e}")
        return False


def get_user_data_path() -> Path:
    """Get path for user data (writable location for config, custom modes)."""
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "Pysey"
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home())) / "Pysey"
    else:
        base = Path.home() / ".config" / "pysey"

    # Migrate from old "EYESY Emulator" paths if they exist
    old_config = base.parent / "EYESY Emulator" if sys.platform != "linux" else Path.home() / ".config" / "eyesy-emulator"
    if old_config.exists() and not base.exists():
        old_config.rename(base)
        print(f"Migrated config from {old_config} to {base}")

    old_modes = Path.home() / "Documents" / "EYESY Modes"
    new_modes = Path.home() / "Documents" / "Pysey Modes"
    if old_modes.exists() and not new_modes.exists():
        old_modes.rename(new_modes)
        print(f"Migrated modes from {old_modes} to {new_modes}")

    base.mkdir(parents=True, exist_ok=True)
    return base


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
        print("\nUsage: python main_qt.py --audio-device \"Device Name\"")
        print("       python main_qt.py --audio-device 2  # Use device index")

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


class QtEmulator:
    """Emulator wrapper adapted for Qt rendering."""

    def __init__(self, settings):
        self.settings = settings

        # Initialize pygame for offscreen use
        import pygame
        pygame.init()
        # Initialize a dummy display so convert() and convert_alpha() work
        # This is needed for modes that load images in setup()
        pygame.display.set_mode((settings.display_width, settings.display_height))

        # Core components (skip screen_manager - Qt handles display)
        from core.mode_loader import ModeLoader
        from audio import AudioManager
        from controllers import ControllerManager
        from os_layer import create_os

        self.mode_loader = ModeLoader(settings.modes_path, settings.os_version)
        self.audio_manager = AudioManager(
            sample_rate=settings.sample_rate,
            channels=2,
            buffer_size=settings.buffer_size,
            trigger_threshold=settings.trigger_threshold,
        )
        self.controller_manager = ControllerManager(
            settings.display_width,
            settings.display_height
        )

        # OS instance
        self._os = create_os(settings.os_version)
        self._os_version = settings.os_version

        # Load custom palettes for v3
        if settings.os_version == "v3":
            self._load_custom_palettes()

        # Current mode
        self._current_mode = None
        self._mode_initialized = False

        # Frame timing
        import time
        self._frame_count = 0
        self._last_fps_update = time.time()
        self._measured_fps = 0.0

    def init(self, surface) -> None:
        """Initialize components with the Qt-provided surface."""
        # Set OS screen to the provided surface
        self._os.screen = surface

        # Initialize controller
        self.controller_manager.set_active_controller(self.settings.controller_type)

        # Sync knob values from settings
        for i in range(1, 6):
            value = self.settings.get_knob(i)
            self._os.set_knob(i, value)
            self.controller_manager.set_knob_value(i, value)

        # Patch pygame.gfxdraw for Python 2 compatibility (float to int conversion)
        from core.mode_loader import patch_pygame_gfxdraw, patch_random_module, patch_pygame_draw, patch_imp_module
        patch_pygame_gfxdraw()
        patch_random_module()
        patch_pygame_draw()
        patch_imp_module()

        # Scan for modes
        self.mode_loader.scan_modes()

        # Pre-load all modes for meta-mode support (e.g., Randomizer)
        # Pass surface and OS so setup() can be called to initialize mode globals
        self.mode_loader.preload_all_modes(surface, self._os)

        # Set OS properties for meta-mode support
        self._os.mode_names = self.mode_loader.get_mode_names()
        self._os.MODES_PATH = self.mode_loader.get_modes_path()

        # Set up mode path lookup for meta-modes (handles V2/ vs Custom/V2/)
        if hasattr(self._os, 'set_mode_path_lookup'):
            self._os.set_mode_path_lookup(self.mode_loader.get_mode_path)

        if self.mode_loader.mode_count > 0:
            self.mode_loader.select_mode(0)
            self._current_mode = self.mode_loader.current_mode
            # Set current mode name for meta-modes
            self._os.mode = self._current_mode.name

        # Initialize audio
        self._init_audio()

    def _init_audio(self) -> None:
        """Initialize audio source."""
        device = self.settings.audio_device
        if device:
            try:
                source = self.audio_manager.create_microphone_source(device)
                self.audio_manager.set_source(source)
            except Exception as e:
                print(f"Failed to use device '{device}': {e}")
                source = self.audio_manager.create_test_source("sine")
                self.audio_manager.set_source(source)
        else:
            source = self.audio_manager.create_test_source("sine")
            self.audio_manager.set_source(source)

        self.audio_manager.gain = self.settings.audio_gain
        self.audio_manager.trigger_threshold = self.settings.trigger_threshold
        self.audio_manager.start()

    def _switch_os(self, version: str) -> None:
        """Switch to a different OS version."""
        if version == self._os_version:
            return

        from os_layer import create_os

        print(f"Switching to OS {version}")
        self._os_version = version
        self.settings.os_version = version

        # Preserve knob values, screen, and resolution
        knob_values = [self._os.get_knob(i) for i in range(1, 6)]
        screen = self._os.screen
        xres, yres = self._os.xres, self._os.yres

        # Create new OS instance
        self._os = create_os(version)
        self._os.screen = screen

        # Restore knob values
        for i, value in enumerate(knob_values, 1):
            self._os.set_knob(i, value)

        # Restore resolution
        self._os.set_resolution(xres, yres)

        # Load custom palettes for v3
        if version == "v3":
            self._load_custom_palettes()

        # Set up meta-mode support on new OS instance
        if hasattr(self._os, 'mode_names'):
            self._os.mode_names = self.mode_loader.get_mode_names()
        if hasattr(self._os, 'MODES_PATH'):
            self._os.MODES_PATH = self.mode_loader.get_modes_path()
        if hasattr(self._os, 'set_mode_path_lookup'):
            self._os.set_mode_path_lookup(self.mode_loader.get_mode_path)

        # Reset mode initialization
        self._mode_initialized = False

    def _load_custom_palettes(self) -> None:
        """Load custom palettes from modes/System/palettes.json if available."""
        if not hasattr(self._os, 'load_palettes_from_path'):
            return

        from pathlib import Path
        # Use settings.modes_path (base folder), not mode_loader.get_modes_path() (OS subfolder)
        system_path = Path(self.settings.modes_path) / "System"
        # Always try to load - the loader will use defaults if file not found
        self._os.load_palettes_from_path(system_path)
        print(f"Palette count: {self._os.palette_count}")

    def update_fps(self) -> None:
        """Update FPS counter."""
        import time
        self._frame_count += 1
        now = time.time()

        if now - self._last_fps_update >= 1.0:
            self._measured_fps = self._frame_count / (now - self._last_fps_update)
            self._frame_count = 0
            self._last_fps_update = now


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="EYESY Video Synthesizer Emulator (Qt)",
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

    args = parser.parse_args()

    # Handle list commands
    if args.list_devices:
        list_audio_devices()
        return 0

    if args.list_midi:
        list_midi_devices()
        return 0

    # Set up paths
    app_path = get_app_path()
    user_data_path = get_user_data_path()
    os.chdir(app_path)

    # Load settings
    from config import Settings

    if args.config:
        config_path = args.config
    else:
        config_path = user_data_path / "config.json"
        if not config_path.exists():
            default_config = app_path / "config.json"
            if default_config.exists():
                import shutil
                shutil.copy(default_config, config_path)

    settings = Settings(str(config_path))

    # Set up modes path
    # Validate that modes_path has the expected V2/V3 structure
    def is_valid_modes_path(path: Path, os_version: str) -> bool:
        """Check if path has the expected OS-specific subfolder."""
        if not path.exists():
            return False
        os_folder = "V2" if os_version == "v2" else "V3"
        return (path / os_folder).exists()

    if args.modes_path:
        settings.set("modes_path", args.modes_path)
    else:
        saved_path = Path(settings.modes_path)
        os_version = args.os or settings.os_version
        bundled_modes = app_path / "modes"
        user_modes = get_user_modes_path()
        path_was_corrected = False

        print(f"Config: modes_path = {saved_path}")
        print(f"Config: os_version = {os_version}")
        print(f"Running as: {'packaged app' if is_packaged_app() else 'dev mode'}")

        # For packaged apps: set up user modes folder on first launch
        if is_packaged_app():
            # Resolve saved path to absolute for proper comparison
            saved_path_resolved = saved_path.resolve() if saved_path.exists() else saved_path
            bundled_modes_resolved = bundled_modes.resolve() if bundled_modes.exists() else bundled_modes
            is_using_bundled = str(saved_path_resolved).startswith(str(bundled_modes_resolved.parent))

            # Check if we already have a valid user modes folder
            if is_valid_modes_path(user_modes, os_version):
                print(f"  -> Using user modes: {user_modes}")
                settings.set("modes_path", str(user_modes))
                path_was_corrected = True
            # Check if saved path points to a valid external location (not bundled)
            elif is_valid_modes_path(saved_path, os_version) and not is_using_bundled:
                print(f"  -> Using saved external path: {saved_path}")
                # Keep saved path, it's valid and external
            else:
                # First launch or invalid path: set up user modes folder
                if is_valid_modes_path(bundled_modes, os_version):
                    if setup_user_modes_folder(bundled_modes, user_modes):
                        settings.set("modes_path", str(user_modes))
                        path_was_corrected = True
                    else:
                        # Setup failed, fall back to bundled (read-only, downloads won't work)
                        print(f"  -> Falling back to bundled modes (read-only)")
                        settings.set("modes_path", str(bundled_modes))
                        path_was_corrected = True
                else:
                    print(f"  -> Warning: No valid modes path found")
        else:
            # Dev mode: use existing logic (unchanged)
            if not is_valid_modes_path(saved_path, os_version):
                print(f"  -> Invalid (missing {os_version.upper()} folder)")
                # Saved path invalid, try bundled/local modes
                if is_valid_modes_path(bundled_modes, os_version):
                    print(f"  -> Using local: {bundled_modes}")
                    settings.set("modes_path", str(bundled_modes))
                    path_was_corrected = True
                else:
                    print(f"  -> Warning: No valid modes path found for OS {os_version}")
            else:
                print(f"  -> Valid")

            # Check for legacy user modes folder (~/EYESY_Modes)
            legacy_user_modes = Path.home() / "EYESY_Modes"
            if is_valid_modes_path(legacy_user_modes, os_version):
                print(f"  -> Legacy user modes found, using: {legacy_user_modes}")
                settings.set("modes_path", str(legacy_user_modes))
                path_was_corrected = True

        # Save immediately if we corrected the path (don't wait for app close)
        if path_was_corrected:
            settings.save()
            print(f"  -> Saved corrected config to {config_path}")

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

    # Run Qt application
    try:
        from ui.qt_window import run_qt_app

        # Create emulator (Qt version)
        emulator = QtEmulator(settings)

        # Use test signal if specified
        if args.test_signal:
            emulator.audio_manager.stop()
            source = emulator.audio_manager.create_test_source(args.test_signal)
            emulator.audio_manager.set_source(source)
            emulator.audio_manager.start()

        print(f"Pysey started")
        print(f"  OS: {settings.os_version}")
        print(f"  Modes: {settings.modes_path}")
        print(f"  Audio: {emulator.audio_manager.source_name}")
        print(f"  Resolution: {settings.display_width}x{settings.display_height}")
        print(f"  FPS: {settings.fps}")
        print()
        print("Use the menu bar to control the emulator")
        print("  Cmd+B: Mode Browser")
        print("  Cmd+I: Audio Settings")
        print("  Cmd+R: Reload Mode")
        print("  Cmd+F: Fullscreen")
        print("  Esc: Exit fullscreen or quit")
        print()

        return run_qt_app(emulator)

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


if __name__ == "__main__":
    sys.exit(main())
