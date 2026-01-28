"""Main EYESY emulator class.

Orchestrates all components: OS, modes, audio, controllers, and UI.
"""
import subprocess
import sys
import time
import traceback
from typing import Optional, List, TYPE_CHECKING

import pygame

from config import Settings
from os_layer import create_os, EyesyOS, get_os_display_name
from audio import AudioManager
from controllers import ControllerManager, ControllerEvent, EventType
from ui import OverlayManager
from ui.menu_actions import MenuAction, MenuCommand, get_dispatcher

from .mode_loader import ModeLoader, Mode
from .screen_manager import ScreenManager

if TYPE_CHECKING:
    from ui.native_menu import NativeMenuBar


class Emulator:
    """Main EYESY emulator application.

    Coordinates:
    - Screen/display management
    - Mode loading and execution
    - Audio input processing
    - Controller input handling
    - UI overlay rendering
    - OS version switching
    - Native macOS menu integration
    """

    def __init__(self, settings: Settings):
        self.settings = settings

        # Core components
        self.screen_manager = ScreenManager(
            settings.display_width,
            settings.display_height,
            settings.fullscreen
        )
        self.mode_loader = ModeLoader(settings.modes_path)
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
        self.overlay = OverlayManager(
            settings.display_width,
            settings.display_height
        )

        # OS instance
        self._os: Optional[EyesyOS] = None
        self._os_version = settings.os_version

        # Current mode
        self._current_mode: Optional[Mode] = None
        self._mode_initialized = False

        # Frame timing
        self._clock: Optional[pygame.time.Clock] = None
        self._fps = settings.fps
        self._frame_count = 0
        self._last_fps_update = 0.0
        self._measured_fps = 0.0

        # Running state
        self._running = False

        # Native menu reference
        self._native_menu: Optional['NativeMenuBar'] = None
        self._menu_dispatcher = get_dispatcher()

    def set_native_menu(self, menu: 'NativeMenuBar') -> None:
        """Set the native menu bar reference for state updates."""
        self._native_menu = menu
        self._register_menu_handlers()
        self._update_menu_state()

    def _register_menu_handlers(self) -> None:
        """Register handlers for menu actions."""
        d = self._menu_dispatcher

        # File menu
        d.register_handler(MenuAction.OPEN_MODES_FOLDER, self._open_modes_folder)
        d.register_handler(MenuAction.RELOAD_MODE, self._reload_current_mode)
        d.register_handler(MenuAction.SELECT_MODE, self._on_mode_selected)

        # Audio menu
        d.register_handler(MenuAction.SELECT_AUDIO_DEVICE, self._on_audio_device_selected_by_index)
        d.register_handler(MenuAction.SELECT_TEST_SIGNAL, self._on_test_signal_selected)
        d.register_handler(MenuAction.SET_GAIN, self._on_gain_changed)
        d.register_handler(MenuAction.SET_TRIGGER_THRESHOLD, self._on_threshold_changed)

        # OS menu
        d.register_handler(MenuAction.SELECT_OS_VERSION, self._switch_os)

        # View menu
        d.register_handler(MenuAction.TOGGLE_OVERLAY, self.overlay.toggle)
        d.register_handler(MenuAction.TOGGLE_MODE_BROWSER, self._toggle_mode_browser)
        d.register_handler(MenuAction.TOGGLE_AUDIO_SETTINGS, self._toggle_audio_settings)
        d.register_handler(MenuAction.TOGGLE_FULLSCREEN, self._toggle_fullscreen)

        # Controllers menu
        d.register_handler(MenuAction.SELECT_CONTROLLER, self._on_controller_selected)
        d.register_handler(MenuAction.TOGGLE_LINK, self._toggle_link)
        d.register_handler(MenuAction.OPEN_LINK_SETTINGS, self._open_link_settings)
        d.register_handler(MenuAction.OPEN_MIDI_SETTINGS, self._open_midi_settings)

        # App menu
        d.register_handler(MenuAction.OPEN_PREFERENCES, self._open_preferences)
        d.register_handler(MenuAction.QUIT, self._quit)

    def _update_menu_state(self) -> None:
        """Update native menu state from emulator state."""
        if not self._native_menu:
            return

        # Update audio devices
        devices = self.audio_manager.list_devices()
        current_device = getattr(self.audio_manager, '_source', None)
        current_name = current_device.name if current_device else None
        self._native_menu.update_audio_devices(devices, current_name)

        # Update MIDI devices
        midi_devices = self.controller_manager.list_midi_devices()
        self._native_menu.update_midi_devices(midi_devices)

        # Update OS selection
        self._native_menu.update_os_selection(self._os_version)

        # Update controller selection
        current_ctrl = self.controller_manager.active_controller.name.lower()
        self._native_menu.update_controller_selection(current_ctrl)

    def init(self) -> None:
        """Initialize all components."""
        # Initialize display
        self.screen_manager.init()
        self._clock = pygame.time.Clock()

        # Initialize OS
        self._os = create_os(self._os_version)
        self._os.screen = self.screen_manager.mode_surface

        # Initialize UI
        self.overlay.init()
        self._update_overlay_status()

        # Set up mode browser callback
        self.overlay.mode_browser.set_on_select(self._on_mode_selected)

        # Set up audio settings callbacks
        self.overlay.audio_settings.set_on_device_select(self._on_audio_device_selected)
        self.overlay.audio_settings.set_on_gain_change(self._on_gain_changed)
        self.overlay.audio_settings.set_on_threshold_change(self._on_threshold_changed)

        # Initialize controller
        self.controller_manager.set_active_controller(self.settings.controller_type)

        # Sync knob values from settings
        for i in range(1, 6):
            value = self.settings.get_knob(i)
            self._os.set_knob(i, value)
            self.controller_manager.set_knob_value(i, value)

        # Scan for modes
        self.mode_loader.scan_modes()

        # Pre-load all modes for meta-mode support (e.g., Randomizer)
        # Pass screen and OS so setup() can be called to initialize mode globals
        self.mode_loader.preload_all_modes(
            self.screen_manager.mode_surface,
            self._os
        )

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
                # Fall back to test signal
                source = self.audio_manager.create_test_source("sine")
                self.audio_manager.set_source(source)
        else:
            # Use test signal by default
            source = self.audio_manager.create_test_source("sine")
            self.audio_manager.set_source(source)

        self.audio_manager.gain = self.settings.audio_gain
        self.audio_manager.start()

    def _update_overlay_status(self) -> None:
        """Update overlay status bar info."""
        self.overlay.set_os(self._os.os_version if self._os else "")
        self.overlay.set_controller(self.controller_manager.active_controller.name)
        self.overlay.set_mode(
            self._current_mode.name if self._current_mode else "No mode"
        )
        self.overlay.set_audio(
            self.audio_manager.source_name,
            self.audio_manager.peak_level
        )

    def run(self) -> None:
        """Run the main loop."""
        self._running = True
        self._last_fps_update = time.time()

        while self._running:
            # Process native menu actions
            self._process_menu_actions()

            # Handle events
            self._handle_events()

            # Update audio
            self._update_audio()

            # Update controllers
            self._update_controllers()

            # Run mode
            self._run_mode()

            # Render UI overlay
            self._render_overlay()

            # Present frame
            self.screen_manager.present()

            # Frame timing
            self._clock.tick(self._fps)
            self._update_fps()

        self._cleanup()

    def _process_menu_actions(self) -> None:
        """Process any pending menu actions from the queue."""
        commands = self._menu_dispatcher.process_actions()
        for cmd in commands:
            try:
                self._menu_dispatcher.execute(cmd)
            except Exception as e:
                print(f"Menu action error: {e}")
                traceback.print_exc()

    def _handle_events(self) -> None:
        """Handle pygame events."""
        events = pygame.event.get()

        for event in events:
            if event.type == pygame.QUIT:
                self._running = False
                return

            # Let UI handle event first
            if self.overlay.handle_event(event):
                continue

            # Global keyboard shortcuts (not consumed by UI)
            if event.type == pygame.KEYDOWN:
                self._handle_keydown(event)

        # Pass remaining events to controller
        if not self.overlay.has_modal_open():
            controller_events = self.controller_manager.process_events(events)
            self._process_controller_events(controller_events)

    def _handle_keydown(self, event: pygame.event.Event) -> None:
        """Handle global keyboard shortcuts."""
        # Tab: Toggle overlay
        if event.key == pygame.K_TAB:
            self.overlay.toggle()

        # B: Toggle mode browser
        elif event.key == pygame.K_b:
            self._toggle_mode_browser()

        # I: Toggle audio settings
        elif event.key == pygame.K_i:
            self._toggle_audio_settings()

        # R: Reload mode
        elif event.key == pygame.K_r:
            self._reload_current_mode()

        # F1: Switch to OS v2
        elif event.key == pygame.K_F1:
            self._switch_os("v2")

        # F2: Switch to OS v3
        elif event.key == pygame.K_F2:
            self._switch_os("v3")

        # C: Cycle controller
        elif event.key == pygame.K_c:
            new_type = self.controller_manager.cycle_controller()
            self.overlay.set_controller(self.controller_manager.active_controller.name)
            self.overlay.show_knobs = (new_type == "mouse")
            if self._native_menu:
                self._native_menu.update_controller_selection(new_type)

        # F: Toggle fullscreen
        elif event.key == pygame.K_f:
            self._toggle_fullscreen()

        # Escape: Quit
        elif event.key == pygame.K_ESCAPE:
            self._running = False

        # Left/Right: Navigate modes (if no modal)
        elif event.key == pygame.K_LEFT and not self.overlay.has_modal_open():
            self._select_previous_mode()
        elif event.key == pygame.K_RIGHT and not self.overlay.has_modal_open():
            self._select_next_mode()

    def _process_controller_events(self, events: List[ControllerEvent]) -> None:
        """Process controller events."""
        for event in events:
            if event.type == EventType.KNOB_CHANGE:
                if event.knob_index and event.knob_value is not None:
                    self._os.set_knob(event.knob_index, event.knob_value)
                    self.settings.set_knob(event.knob_index, event.knob_value)

            elif event.type == EventType.TRIGGER:
                self._os.trigger = True
                self.audio_manager.fire_manual_trigger()
                self.overlay.virtual_knobs.set_trigger_active(True)

            elif event.type == EventType.MODE_NEXT:
                self._select_next_mode()

            elif event.type == EventType.MODE_PREV:
                self._select_previous_mode()

            elif event.type == EventType.PALETTE_NEXT:
                if hasattr(self._os, 'palette'):
                    self._os.palette = (self._os.palette + 1) % len(self._os.palettes)

            elif event.type == EventType.PALETTE_PREV:
                if hasattr(self._os, 'palette'):
                    self._os.palette = (self._os.palette - 1) % len(self._os.palettes)

    def _update_audio(self) -> None:
        """Update audio and trigger state."""
        # Get audio samples
        samples = self.audio_manager.get_samples()
        self._os.update_audio(samples)

        # Check audio trigger
        if self.audio_manager.trigger:
            self._os.trigger = True
            self.overlay.virtual_knobs.set_trigger_active(True)

        # Update overlay audio info
        self.overlay.set_audio(
            self.audio_manager.source_name,
            self.audio_manager.peak_level
        )

    def _update_controllers(self) -> None:
        """Poll controllers for updates."""
        events = self.controller_manager.update()
        self._process_controller_events(events)

    def _run_mode(self) -> None:
        """Execute the current mode's draw function."""
        if self._current_mode is None or not self._current_mode.is_valid:
            # No valid mode - draw fallback
            self._draw_fallback()
            return

        try:
            # Initialize mode if needed
            if not self._mode_initialized and self._current_mode.setup:
                self._current_mode.setup(self._os)
                self._mode_initialized = True

            # Pre-draw (handle auto_clear)
            self._os.pre_draw()

            # Call mode's draw function
            self._current_mode.draw(self._os)

            # Post-draw
            self._os.post_draw()

            # Reset trigger visual
            self.overlay.virtual_knobs.set_trigger_active(False)
            self.audio_manager.reset_trigger()

        except Exception as e:
            print(f"Mode error: {e}")
            traceback.print_exc()
            self._draw_error(str(e))

    def _draw_fallback(self) -> None:
        """Draw fallback visual when no mode is loaded."""
        surface = self.screen_manager.mode_surface
        surface.fill((20, 20, 40))

        # Draw some basic info
        font = pygame.font.SysFont("monospace", 24)
        text = font.render("EYESY Emulator", True, (100, 100, 150))
        x = (self.screen_manager.width - text.get_width()) // 2
        y = self.screen_manager.height // 2 - 50
        surface.blit(text, (x, y))

        if self.mode_loader.mode_count == 0:
            info = font.render("No modes found. Press 'B' to browse.", True, (80, 80, 120))
        else:
            info = font.render("Press 'B' to select a mode", True, (80, 80, 120))
        x = (self.screen_manager.width - info.get_width()) // 2
        surface.blit(info, (x, y + 40))

    def _draw_error(self, error: str) -> None:
        """Draw error message."""
        surface = self.screen_manager.mode_surface
        surface.fill((40, 0, 0))

        font = pygame.font.SysFont("monospace", 16)
        text = font.render(f"Mode Error: {error[:60]}", True, (255, 100, 100))
        surface.blit(text, (20, 20))

    def _render_overlay(self) -> None:
        """Render UI overlay."""
        knob_values = [self._os.get_knob(i) for i in range(1, 6)]

        # Get audio levels for meters
        # Approximate L/R from the mono level
        level = self.audio_manager.peak_level

        self.overlay.render(
            self.screen_manager.screen,
            knob_values,
            audio_level_l=level,
            audio_level_r=level,
            dragging_knob=self.controller_manager.mouse.dragging_knob,
            selected_knob=self.controller_manager.keyboard.selected_knob
        )

    def _update_fps(self) -> None:
        """Update FPS counter."""
        self._frame_count += 1
        now = time.time()

        if now - self._last_fps_update >= 1.0:
            self._measured_fps = self._frame_count / (now - self._last_fps_update)
            self._frame_count = 0
            self._last_fps_update = now
            self.overlay.set_fps(self._measured_fps)

    # --- Menu action handlers ---

    def _open_modes_folder(self) -> None:
        """Open the modes folder in Finder."""
        modes_path = self.settings.modes_path
        if sys.platform == "darwin":
            subprocess.run(["open", modes_path])
        elif sys.platform == "win32":
            subprocess.run(["explorer", modes_path])
        else:
            subprocess.run(["xdg-open", modes_path])

    def _toggle_mode_browser(self) -> None:
        """Toggle mode browser visibility."""
        self.overlay.mode_browser.toggle(
            self.mode_loader.modes,
            self.mode_loader.current_index
        )

    def _toggle_audio_settings(self) -> None:
        """Toggle audio settings panel."""
        devices = self.audio_manager.list_devices()
        self.overlay.audio_settings.toggle(
            devices,
            0,  # TODO: Track current device index
            self.audio_manager.gain,
            self.audio_manager.trigger_threshold
        )

    def _toggle_fullscreen(self) -> None:
        """Toggle fullscreen mode."""
        self.screen_manager.toggle_fullscreen()
        self._os.screen = self.screen_manager.mode_surface

    def _on_test_signal_selected(self, signal_type: str) -> None:
        """Switch to a test signal source."""
        try:
            self.audio_manager.stop()
            source = self.audio_manager.create_test_source(signal_type)
            self.audio_manager.set_source(source)
            self.audio_manager.start()
            print(f"Switched to test signal: {signal_type}")
        except Exception as e:
            print(f"Failed to switch to test signal: {e}")

    def _on_audio_device_selected_by_index(self, index_or_name) -> None:
        """Select audio device by index or name (from menu)."""
        devices = self.audio_manager.list_devices()

        # Handle both index (int) and name (str)
        device = None
        if isinstance(index_or_name, int):
            for d in devices:
                if d['index'] == index_or_name:
                    device = d
                    break
        else:
            for d in devices:
                if d['name'] == index_or_name:
                    device = d
                    break

        if device:
            try:
                self.audio_manager.stop()
                source = self.audio_manager.create_microphone_source(device['name'])
                self.audio_manager.set_source(source)
                self.audio_manager.start()
                self.settings.audio_device = device['name']
                print(f"Switched to audio device: {device['name']}")
                if self._native_menu:
                    self._native_menu.update_audio_devices(devices, device['name'])
            except Exception as e:
                print(f"Failed to switch audio device: {e}")

    def _on_controller_selected(self, controller: str) -> None:
        """Switch controller type."""
        if controller.startswith("midi:"):
            # MIDI device selection
            # Note: Full implementation in ui/qt_window.py (Qt version)
            midi_name = controller[5:]
            print(f"MIDI device selection: {midi_name}")
        else:
            # Standard controller type
            self.controller_manager.set_active_controller(controller)
            self.overlay.set_controller(self.controller_manager.active_controller.name)
            self.overlay.show_knobs = (controller == "mouse")
            if self._native_menu:
                self._native_menu.update_controller_selection(controller)

    def _toggle_link(self) -> None:
        """Toggle Ableton Link."""
        # Note: Full implementation in ui/qt_window.py (Qt version)
        print("Ableton Link toggle - not implemented in legacy pygame mode")

    def _open_link_settings(self) -> None:
        """Open Ableton Link settings."""
        # Note: Full implementation in ui/qt_window.py (Qt version)
        print("Link settings - not implemented in legacy pygame mode")

    def _open_midi_settings(self) -> None:
        """Open MIDI settings."""
        # Note: Full implementation in ui/qt_window.py (Qt version)
        print("MIDI settings - not implemented in legacy pygame mode")

    def _open_preferences(self) -> None:
        """Open preferences window."""
        # Note: Full implementation in ui/qt_window.py (Qt version)
        print("Preferences - not implemented in legacy pygame mode")

    def _quit(self) -> None:
        """Quit the application."""
        self._running = False

    # --- Existing callbacks (updated for menu compatibility) ---

    def _select_next_mode(self) -> None:
        """Select next mode."""
        mode = self.mode_loader.next_mode()
        if mode:
            self._current_mode = mode
            self._mode_initialized = False
            self.overlay.set_mode(mode.name)

    def _select_previous_mode(self) -> None:
        """Select previous mode."""
        mode = self.mode_loader.previous_mode()
        if mode:
            self._current_mode = mode
            self._mode_initialized = False
            self.overlay.set_mode(mode.name)

    def _reload_current_mode(self) -> None:
        """Reload current mode from disk."""
        mode = self.mode_loader.reload_current()
        if mode:
            self._current_mode = mode
            self._mode_initialized = False
            print(f"Reloaded mode: {mode.name}")

    def _switch_os(self, version: str) -> None:
        """Switch to a different OS version."""
        if version == self._os_version:
            return

        print(f"Switching to OS {version}")
        self._os_version = version
        self.settings.os_version = version

        # Preserve knob values
        knob_values = [self._os.get_knob(i) for i in range(1, 6)]

        # Create new OS instance
        self._os = create_os(version)
        self._os.screen = self.screen_manager.mode_surface

        # Restore knob values
        for i, value in enumerate(knob_values, 1):
            self._os.set_knob(i, value)

        # Reset mode initialization (setup may differ between OS versions)
        self._mode_initialized = False

        self.overlay.set_os(self._os.os_version)

        # Update menu
        if self._native_menu:
            self._native_menu.update_os_selection(version)

    def _on_mode_selected(self, index: int) -> None:
        """Callback when mode is selected from browser."""
        mode = self.mode_loader.select_mode(index)
        if mode:
            self._current_mode = mode
            self._mode_initialized = False
            self.overlay.set_mode(mode.name)

    def _on_audio_device_selected(self, index: int) -> None:
        """Callback when audio device is selected from overlay."""
        devices = self.audio_manager.list_devices()
        if 0 <= index < len(devices):
            device = devices[index]
            try:
                self.audio_manager.stop()
                source = self.audio_manager.create_microphone_source(device['name'])
                self.audio_manager.set_source(source)
                self.audio_manager.start()
                self.settings.audio_device = device['name']
                print(f"Switched to audio device: {device['name']}")
                if self._native_menu:
                    self._native_menu.update_audio_devices(devices, device['name'])
            except Exception as e:
                print(f"Failed to switch audio device: {e}")

    def _on_gain_changed(self, gain: float) -> None:
        """Callback when gain is changed."""
        self.audio_manager.gain = gain
        self.settings.audio_gain = gain

    def _on_threshold_changed(self, threshold: float) -> None:
        """Callback when trigger threshold is changed."""
        self.audio_manager.trigger_threshold = threshold
        self.settings.trigger_threshold = threshold

    def _cleanup(self) -> None:
        """Clean up resources."""
        print("Shutting down...")

        # Stop audio
        self.audio_manager.stop()

        # Stop controllers
        self.controller_manager.stop_all()

        # Save settings
        self.settings.save()

        # Quit pygame
        self.screen_manager.quit()
