"""Ableton Link integration for tempo synchronization.

Ableton Link is a technology that keeps devices in time over a local network,
allowing apps to play in sync without the need for a central clock.

This module provides Link integration for the EYESY emulator, enabling:
- Tempo sync with Ableton Live and other Link-enabled apps
- Beat phase information for beat-synced visuals
- Start/Stop transport sync
- Peer discovery

Dependencies:
    aalink - Python bindings for Ableton Link
    Install with: pip install aalink

Note: aalink requires the Ableton Link SDK to be installed on the system.
On macOS, you may need to install it via Homebrew or build from source.
"""
import asyncio
import threading
import time
from typing import Callable, List, Optional
from dataclasses import dataclass

# Try to import aalink
LINK_AVAILABLE = False
try:
    import aalink
    LINK_AVAILABLE = True
except ImportError:
    pass


@dataclass
class LinkState:
    """Current state of Ableton Link session."""
    enabled: bool = False
    tempo: float = 120.0
    beat: float = 0.0
    phase: float = 0.0  # 0-1 within current beat
    bar_phase: float = 0.0  # 0-1 within current bar (4 beats)
    peers: int = 0
    playing: bool = False


class LinkManager:
    """Manages Ableton Link session for tempo synchronization.

    Provides:
    - Enable/disable Link
    - Tempo reading (from Link network)
    - Beat and phase information
    - Start/Stop sync
    - Peer count monitoring

    Usage:
        link = LinkManager()
        link.enable()

        # In your render loop:
        state = link.get_state()
        if state.phase < 0.5:
            # First half of beat
            ...
    """

    def __init__(self, initial_tempo: float = 120.0, quantum: float = 4.0):
        """Initialize Link manager.

        Args:
            initial_tempo: Starting tempo when Link is first enabled
            quantum: Number of beats per phase cycle (typically 4 for bars)
        """
        self._initial_tempo = initial_tempo
        self._quantum = quantum
        self._link = None
        self._enabled = False

        # Asyncio event loop for aalink (runs in separate thread)
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._loop_thread: Optional[threading.Thread] = None

        # State
        self._state = LinkState()

        # Callbacks
        self._on_tempo_change: Optional[Callable[[float], None]] = None
        self._on_peers_change: Optional[Callable[[int], None]] = None
        self._on_start_stop: Optional[Callable[[bool], None]] = None

    @property
    def available(self) -> bool:
        """Check if Ableton Link is available."""
        return LINK_AVAILABLE

    @property
    def enabled(self) -> bool:
        """Check if Link is currently enabled."""
        return self._enabled

    def _run_event_loop(self) -> None:
        """Run the asyncio event loop in a background thread."""
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()

    def enable(self) -> bool:
        """Enable Ableton Link.

        Returns:
            True if Link was successfully enabled
        """
        if not LINK_AVAILABLE:
            print("Ableton Link not available. Install aalink: pip install aalink")
            return False

        if self._enabled:
            return True

        try:
            # Create a new event loop for aalink
            self._loop = asyncio.new_event_loop()

            # Start the event loop in a background thread
            self._loop_thread = threading.Thread(target=self._run_event_loop, daemon=True)
            self._loop_thread.start()

            # Create Link with tempo and event loop
            self._link = aalink.Link(self._initial_tempo, self._loop)
            self._link.enabled = True
            self._link.start_stop_sync_enabled = True
            self._enabled = True
            print(f"Ableton Link enabled (tempo: {self._initial_tempo} BPM)")
            return True
        except Exception as e:
            print(f"Failed to enable Ableton Link: {e}")
            # Clean up on failure
            if self._loop:
                self._loop.call_soon_threadsafe(self._loop.stop)
                self._loop = None
            self._loop_thread = None
            return False

    def disable(self) -> None:
        """Disable Ableton Link."""
        if self._link:
            self._link.enabled = False
            self._link = None

        # Stop the event loop
        if self._loop:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._loop = None

        # Wait for thread to finish
        if self._loop_thread and self._loop_thread.is_alive():
            self._loop_thread.join(timeout=1.0)
        self._loop_thread = None

        self._enabled = False
        self._state = LinkState()
        print("Ableton Link disabled")

    def toggle(self) -> bool:
        """Toggle Link enabled state.

        Returns:
            New enabled state
        """
        if self._enabled:
            self.disable()
            return False
        else:
            return self.enable()

    def update(self) -> LinkState:
        """Update and return current Link state.

        Should be called once per frame.

        Returns:
            Current LinkState
        """
        if not self._enabled or not self._link:
            return self._state

        try:
            # Get tempo (aalink uses simple properties)
            tempo = self._link.tempo
            if tempo != self._state.tempo and self._on_tempo_change:
                self._on_tempo_change(tempo)
            self._state.tempo = tempo

            # Get beat position
            beat = self._link.beat
            self._state.beat = beat

            # Get phase within beat (aalink provides this directly as 0-1)
            self._state.phase = self._link.phase

            # Calculate bar phase (0-1 over quantum beats)
            self._state.bar_phase = (beat % self._quantum) / self._quantum

            # Get peer count
            peers = self._link.num_peers
            if peers != self._state.peers and self._on_peers_change:
                self._on_peers_change(peers)
            self._state.peers = peers

            # Get playing state
            playing = self._link.playing
            if playing != self._state.playing and self._on_start_stop:
                self._on_start_stop(playing)
            self._state.playing = playing

            self._state.enabled = True

        except Exception as e:
            print(f"Link update error: {e}")

        return self._state

    def get_state(self) -> LinkState:
        """Get current Link state without updating.

        Returns:
            Current LinkState (may be stale if update() not called)
        """
        return self._state

    def set_tempo(self, tempo: float) -> None:
        """Set the Link session tempo.

        Args:
            tempo: New tempo in BPM (20-999)
        """
        if not self._enabled or not self._link:
            return

        tempo = max(20.0, min(999.0, tempo))
        try:
            self._link.tempo = tempo
            self._state.tempo = tempo
        except Exception as e:
            print(f"Failed to set tempo: {e}")

    def request_beat_at_time(self, beat: float, time_micros: int = None) -> None:
        """Request a specific beat position at a given time.

        Used for synchronizing visual events to beats.

        Args:
            beat: Beat number to sync to
            time_micros: Time in microseconds (not used in aalink API)
        """
        if not self._enabled or not self._link:
            return

        try:
            self._link.request_beat(beat)
        except Exception as e:
            print(f"Failed to request beat: {e}")

    def force_beat_at_time(self, beat: float) -> None:
        """Force a beat position now.

        This overrides the current beat position.

        Args:
            beat: Beat number to force
        """
        if not self._enabled or not self._link:
            return

        try:
            self._link.force_beat(beat)
        except Exception as e:
            print(f"Failed to force beat: {e}")

    def set_playing(self, playing: bool) -> None:
        """Set the transport playing state.

        Args:
            playing: True to start, False to stop
        """
        if not self._enabled or not self._link:
            return

        try:
            self._link.playing = playing
            self._state.playing = playing
        except Exception as e:
            print(f"Failed to set playing state: {e}")

    def start(self) -> None:
        """Start transport."""
        self.set_playing(True)

    def stop(self) -> None:
        """Stop transport."""
        self.set_playing(False)

    # Callback registration

    def set_on_tempo_change(self, callback: Optional[Callable[[float], None]]) -> None:
        """Set callback for tempo changes.

        Args:
            callback: Function called with new tempo when it changes
        """
        self._on_tempo_change = callback

    def set_on_peers_change(self, callback: Optional[Callable[[int], None]]) -> None:
        """Set callback for peer count changes.

        Args:
            callback: Function called with new peer count
        """
        self._on_peers_change = callback

    def set_on_start_stop(self, callback: Optional[Callable[[bool], None]]) -> None:
        """Set callback for transport start/stop.

        Args:
            callback: Function called with playing state
        """
        self._on_start_stop = callback

    @property
    def tempo(self) -> float:
        """Current tempo in BPM."""
        return self._state.tempo

    @property
    def beat(self) -> float:
        """Current beat position."""
        return self._state.beat

    @property
    def phase(self) -> float:
        """Current phase within beat (0-1)."""
        return self._state.phase

    @property
    def bar_phase(self) -> float:
        """Current phase within bar (0-1)."""
        return self._state.bar_phase

    @property
    def peers(self) -> int:
        """Number of Link peers."""
        return self._state.peers

    @property
    def playing(self) -> bool:
        """Whether transport is playing."""
        return self._state.playing

    @property
    def quantum(self) -> float:
        """Quantum (beats per bar/cycle)."""
        return self._quantum

    @quantum.setter
    def quantum(self, value: float) -> None:
        """Set quantum."""
        self._quantum = max(1.0, value)


# Convenience function for checking Link availability
def is_link_available() -> bool:
    """Check if Ableton Link is available on this system."""
    return LINK_AVAILABLE
