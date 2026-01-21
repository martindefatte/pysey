"""Native macOS menu bar using PyObjC.

Creates native Cocoa NSMenu items that integrate with pygame's SDL menu bar,
providing DAW-level menu access for the EYESY Emulator.
"""
import sys
from typing import Callable, Dict, List, Optional, Any

from .menu_actions import MenuAction, get_dispatcher

# PyObjC imports - only available on macOS
PYOBJC_AVAILABLE = False
NSApp = None
NSMenu = None
NSMenuItem = None
NSOnState = 1
NSOffState = 0

try:
    from AppKit import (
        NSApplication,
        NSMenu as _NSMenu,
        NSMenuItem as _NSMenuItem,
        NSOnState as _NSOnState,
        NSOffState as _NSOffState,
    )
    from Foundation import NSObject
    import objc

    NSApp = NSApplication.sharedApplication()
    NSMenu = _NSMenu
    NSMenuItem = _NSMenuItem
    NSOnState = _NSOnState
    NSOffState = _NSOffState
    PYOBJC_AVAILABLE = True
except ImportError:
    pass

# Global registry for menu actions
_action_registry: Dict[int, tuple] = {}
_tag_counter = 1000


def _get_next_tag() -> int:
    """Get next unique tag."""
    global _tag_counter
    tag = _tag_counter
    _tag_counter += 1
    return tag


if PYOBJC_AVAILABLE:
    # Define the handler class with proper ObjC method
    class _MenuHandler(NSObject):
        @objc.python_method
        def handleAction_(self, sender):
            """Python method to handle menu action."""
            tag = sender.tag()
            if tag in _action_registry:
                action, value = _action_registry[tag]
                print(f"[Menu] {action.name}: {value}")
                get_dispatcher().send_action(action, value)

        # Bridge to ObjC - this is the actual selector that gets called
        def performAction_(self, sender):
            self.handleAction_(sender)

        performAction_ = objc.selector(performAction_, signature=b'v@:@')

    # Create single shared handler instance
    _menu_handler = _MenuHandler.alloc().init()


class NativeMenuBar:
    """Creates and manages native macOS menu items."""

    def __init__(self):
        if not PYOBJC_AVAILABLE:
            raise RuntimeError("PyObjC not available")

        self._main_menu = NSApp.mainMenu()
        if self._main_menu is None:
            self._main_menu = NSMenu.alloc().init()
            NSApp.setMainMenu_(self._main_menu)

        # Track items for updates
        self._os_items: Dict[str, Any] = {}
        self._audio_device_menu = None
        self._midi_device_menu = None
        self._test_signal_items: Dict[str, Any] = {}
        self._controller_items: Dict[str, Any] = {}
        self._link_enable_item = None

        self._build_menus()

    def _make_item(self, title: str, action: Optional[MenuAction] = None,
                   value: Any = None, key: str = "") -> Any:
        """Create a menu item."""
        if action:
            item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                title, "performAction:", key
            )
            tag = _get_next_tag()
            item.setTag_(tag)
            item.setTarget_(_menu_handler)
            _action_registry[tag] = (action, value)
        else:
            item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_(
                title, None, key
            )
        return item

    def _find_window_menu_index(self) -> int:
        """Find where to insert menus (before Window menu)."""
        for i in range(self._main_menu.numberOfItems()):
            if self._main_menu.itemAtIndex_(i).title() == "Window":
                return i
        return self._main_menu.numberOfItems()

    def _build_menus(self):
        """Build all menus."""
        pos = self._find_window_menu_index()

        # Insert in reverse order at same position
        for title, builder in [
            ("Controllers", self._build_controllers),
            ("View", self._build_view),
            ("OS Version", self._build_os),
            ("Audio", self._build_audio),
            ("File", self._build_file),
        ]:
            menu = builder()
            item = NSMenuItem.alloc().init()
            item.setSubmenu_(menu)
            item.setTitle_(title)
            self._main_menu.insertItem_atIndex_(item, pos)

    def _build_file(self) -> Any:
        """Build File menu."""
        menu = NSMenu.alloc().initWithTitle_("File")
        menu.addItem_(self._make_item("Open Modes Folder...", MenuAction.OPEN_MODES_FOLDER, key="o"))
        menu.addItem_(self._make_item("Reload Current Mode", MenuAction.RELOAD_MODE, key="r"))
        return menu

    def _build_audio(self) -> Any:
        """Build Audio menu."""
        menu = NSMenu.alloc().initWithTitle_("Audio")

        # Input Device submenu
        self._audio_device_menu = NSMenu.alloc().initWithTitle_("Input Device")
        device_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Input Device", None, "")
        device_item.setSubmenu_(self._audio_device_menu)
        menu.addItem_(device_item)

        # Test Signal submenu
        signal_menu = NSMenu.alloc().initWithTitle_("Test Signal")
        for sig_type, display in [("sine", "Sine Wave"), ("noise", "Noise"),
                                   ("pulse", "Pulse"), ("sweep", "Sweep"), ("silent", "Silent")]:
            item = self._make_item(display, MenuAction.SELECT_TEST_SIGNAL, sig_type)
            signal_menu.addItem_(item)
            self._test_signal_items[sig_type] = item

        signal_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("Test Signal", None, "")
        signal_item.setSubmenu_(signal_menu)
        menu.addItem_(signal_item)

        menu.addItem_(NSMenuItem.separatorItem())
        menu.addItem_(self._make_item("Audio Settings...", MenuAction.TOGGLE_AUDIO_SETTINGS, key="i"))
        return menu

    def _build_os(self) -> Any:
        """Build OS Version menu."""
        menu = NSMenu.alloc().initWithTitle_("OS Version")
        for os_id, display in [("v3", "EYESY OS v3.1"), ("v2", "EYESY OS v2.1"), ("custom", "Custom")]:
            item = self._make_item(display, MenuAction.SELECT_OS_VERSION, os_id)
            menu.addItem_(item)
            self._os_items[os_id] = item
        self._os_items["v3"].setState_(NSOnState)
        return menu

    def _build_view(self) -> Any:
        """Build View menu."""
        menu = NSMenu.alloc().initWithTitle_("View")
        menu.addItem_(self._make_item("Toggle Overlay", MenuAction.TOGGLE_OVERLAY))
        menu.addItem_(self._make_item("Mode Browser", MenuAction.TOGGLE_MODE_BROWSER, key="b"))
        menu.addItem_(self._make_item("Audio Settings", MenuAction.TOGGLE_AUDIO_SETTINGS, key="i"))
        menu.addItem_(NSMenuItem.separatorItem())
        menu.addItem_(self._make_item("Toggle Fullscreen", MenuAction.TOGGLE_FULLSCREEN, key="f"))
        return menu

    def _build_controllers(self) -> Any:
        """Build Controllers menu."""
        menu = NSMenu.alloc().initWithTitle_("Controllers")

        for ctrl_id, display in [("keyboard", "Keyboard"), ("mouse", "Mouse")]:
            item = self._make_item(display, MenuAction.SELECT_CONTROLLER, ctrl_id)
            menu.addItem_(item)
            self._controller_items[ctrl_id] = item

        # MIDI submenu
        self._midi_device_menu = NSMenu.alloc().initWithTitle_("MIDI Device")
        midi_item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("MIDI Device", None, "")
        midi_item.setSubmenu_(self._midi_device_menu)
        menu.addItem_(midi_item)

        menu.addItem_(NSMenuItem.separatorItem())
        self._link_enable_item = self._make_item("Enable Ableton Link", MenuAction.TOGGLE_LINK)
        menu.addItem_(self._link_enable_item)
        menu.addItem_(self._make_item("Link Settings...", MenuAction.OPEN_LINK_SETTINGS))
        return menu

    def update_audio_devices(self, devices: List[Dict[str, Any]], current: Optional[str] = None):
        """Update audio device submenu."""
        self._audio_device_menu.removeAllItems()
        for dev in devices:
            name = dev.get('name', 'Unknown')
            item = self._make_item(name, MenuAction.SELECT_AUDIO_DEVICE, dev.get('index', name))
            if current and name == current:
                item.setState_(NSOnState)
            self._audio_device_menu.addItem_(item)

    def update_midi_devices(self, devices: List[str], current: Optional[str] = None):
        """Update MIDI device submenu."""
        self._midi_device_menu.removeAllItems()
        if not devices:
            item = NSMenuItem.alloc().initWithTitle_action_keyEquivalent_("No MIDI Devices", None, "")
            item.setEnabled_(False)
            self._midi_device_menu.addItem_(item)
        else:
            for name in devices:
                item = self._make_item(name, MenuAction.SELECT_CONTROLLER, f"midi:{name}")
                if current and name == current:
                    item.setState_(NSOnState)
                self._midi_device_menu.addItem_(item)

    def update_os_selection(self, os_version: str):
        """Update OS selection state."""
        for os_id, item in self._os_items.items():
            item.setState_(NSOnState if os_id == os_version else NSOffState)

    def update_controller_selection(self, controller: str):
        """Update controller selection state."""
        for ctrl_id, item in self._controller_items.items():
            item.setState_(NSOnState if ctrl_id == controller else NSOffState)

    def update_link_state(self, enabled: bool, tempo: float = 120.0, peers: int = 0):
        """Update Link state."""
        if self._link_enable_item:
            self._link_enable_item.setState_(NSOnState if enabled else NSOffState)
            title = f"Ableton Link ({tempo:.1f} BPM, {peers} peers)" if enabled else "Enable Ableton Link"
            self._link_enable_item.setTitle_(title)


def create_native_menu_bar() -> Optional[NativeMenuBar]:
    """Create native menu bar. Call AFTER pygame.init()."""
    if not PYOBJC_AVAILABLE:
        print("PyObjC not available - native menus disabled")
        return None
    if sys.platform != "darwin":
        return None
    try:
        menu = NativeMenuBar()
        NSApp.activateIgnoringOtherApps_(True)
        return menu
    except Exception as e:
        print(f"Failed to create native menus: {e}")
        import traceback
        traceback.print_exc()
        return None
