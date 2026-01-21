"""Thread-safe menu action dispatcher.

Provides queue-based communication between Cocoa menus (main thread)
and pygame emulator (render thread).
"""
from dataclasses import dataclass
from enum import Enum, auto
from queue import Queue, Empty
from typing import Any, Callable, Dict, List, Optional


class MenuAction(Enum):
    """Menu action types."""
    # File menu
    OPEN_MODES_FOLDER = auto()
    RELOAD_MODE = auto()
    SELECT_MODE = auto()

    # Audio menu
    SELECT_AUDIO_DEVICE = auto()
    SELECT_TEST_SIGNAL = auto()
    SET_GAIN = auto()
    SET_TRIGGER_THRESHOLD = auto()

    # OS menu
    SELECT_OS_VERSION = auto()

    # View menu
    TOGGLE_OVERLAY = auto()
    TOGGLE_MODE_BROWSER = auto()
    TOGGLE_AUDIO_SETTINGS = auto()
    TOGGLE_FULLSCREEN = auto()

    # Controllers menu
    SELECT_CONTROLLER = auto()
    TOGGLE_LINK = auto()
    OPEN_LINK_SETTINGS = auto()
    OPEN_MIDI_SETTINGS = auto()

    # App menu
    OPEN_PREFERENCES = auto()
    QUIT = auto()


@dataclass
class MenuCommand:
    """A command from the menu system."""
    action: MenuAction
    value: Any = None  # Action-specific payload


class MenuActionDispatcher:
    """Thread-safe dispatcher for menu actions.

    Cocoa menus put commands in the queue, and the emulator
    processes them in its main loop.
    """

    def __init__(self):
        self._action_queue: Queue[MenuCommand] = Queue()
        self._state_queue: Queue[Dict[str, Any]] = Queue()

        # Current state (updated by emulator, read by menus)
        self._current_state: Dict[str, Any] = {
            'current_mode': None,
            'current_os': 'v3',
            'current_audio_device': None,
            'audio_devices': [],
            'midi_devices': [],
            'controllers': [],
            'current_controller': None,
            'overlay_visible': True,
            'fullscreen': False,
            'link_enabled': False,
            'link_tempo': 120.0,
            'link_peers': 0,
            'gain': 1.0,
            'trigger_threshold': 0.1,
        }

        # Action handlers (set by emulator)
        self._handlers: Dict[MenuAction, Callable] = {}

    def send_action(self, action: MenuAction, value: Any = None) -> None:
        """Send an action from menu to emulator (thread-safe)."""
        self._action_queue.put(MenuCommand(action, value))

    def process_actions(self) -> List[MenuCommand]:
        """Process all pending actions (called by emulator in main loop).

        Returns:
            List of commands to process
        """
        commands = []
        while True:
            try:
                cmd = self._action_queue.get_nowait()
                commands.append(cmd)
            except Empty:
                break
        return commands

    def update_state(self, **kwargs) -> None:
        """Update state from emulator (thread-safe)."""
        self._current_state.update(kwargs)
        # Put state update in queue for menu system
        self._state_queue.put(dict(self._current_state))

    def get_state(self) -> Dict[str, Any]:
        """Get current state (for menu system)."""
        # Drain state queue to get latest
        latest = None
        while True:
            try:
                latest = self._state_queue.get_nowait()
            except Empty:
                break
        if latest:
            self._current_state.update(latest)
        return dict(self._current_state)

    def register_handler(self, action: MenuAction, handler: Callable) -> None:
        """Register a handler for an action."""
        self._handlers[action] = handler

    def execute(self, command: MenuCommand) -> None:
        """Execute a command using registered handler."""
        handler = self._handlers.get(command.action)
        if handler:
            if command.value is not None:
                handler(command.value)
            else:
                handler()


# Global dispatcher instance
_dispatcher: Optional[MenuActionDispatcher] = None


def get_dispatcher() -> MenuActionDispatcher:
    """Get the global menu action dispatcher."""
    global _dispatcher
    if _dispatcher is None:
        _dispatcher = MenuActionDispatcher()
    return _dispatcher
