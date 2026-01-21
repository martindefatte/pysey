"""Microphone/audio device input source using sounddevice.

This supports all audio input devices exposed by the system, including:
- Built-in microphones
- USB audio interfaces
- Virtual audio devices (Loopback, BlackHole, etc.)

For routing system audio (Spotify, browser, etc.) to the emulator,
use a virtual audio device like Loopback or BlackHole.
"""
from typing import Optional, List, Dict, Any, Union
import numpy as np

try:
    import sounddevice as sd
    SOUNDDEVICE_AVAILABLE = True
except ImportError:
    SOUNDDEVICE_AVAILABLE = False

from .base import AudioSource
from .ring_buffer import RingBuffer


def list_audio_devices() -> List[Dict[str, Any]]:
    """List all available audio input devices.

    Returns:
        List of device info dicts with 'name', 'index', 'channels', etc.
    """
    if not SOUNDDEVICE_AVAILABLE:
        return []

    devices = []
    for i, dev in enumerate(sd.query_devices()):
        if dev['max_input_channels'] > 0:
            devices.append({
                'index': i,
                'name': dev['name'],
                'channels': dev['max_input_channels'],
                'sample_rate': dev['default_samplerate'],
                'is_default': i == sd.default.device[0],
            })
    return devices


def get_device_by_name(name: str) -> Optional[int]:
    """Find device index by name (partial match).

    Args:
        name: Device name to search for

    Returns:
        Device index or None if not found
    """
    if not SOUNDDEVICE_AVAILABLE:
        return None

    name_lower = name.lower()
    for i, dev in enumerate(sd.query_devices()):
        if dev['max_input_channels'] > 0 and name_lower in dev['name'].lower():
            return i
    return None


class MicrophoneSource(AudioSource):
    """Audio input from microphone or audio device via sounddevice.

    Uses a lock-free ring buffer for real-time safe audio transfer
    from the audio callback to the main thread.
    """

    def __init__(
        self,
        device: Optional[Union[str, int]] = None,
        sample_rate: int = 44100,
        channels: int = 2,
        buffer_size: int = 512,
    ):
        """Initialize microphone source.

        Args:
            device: Device name (string) or index (int), None for default
            sample_rate: Sample rate in Hz
            channels: Number of channels (1 or 2)
            buffer_size: Audio buffer size in samples
        """
        super().__init__(sample_rate, channels)

        if not SOUNDDEVICE_AVAILABLE:
            raise RuntimeError("sounddevice not available. Install with: pip install sounddevice")

        self.buffer_size = buffer_size
        self._device_id: Optional[int] = None
        self._device_name: str = "Unknown"
        self._stream: Optional[sd.InputStream] = None

        # Lock-free ring buffer - holds ~1 second of audio
        self._ring_buffer = RingBuffer(sample_rate, channels)

        # Track if we need to convert mono to stereo
        self._mono_to_stereo = False
        self._device_channels = channels

        # Resolve device and get its actual channel count
        if device is None:
            self._device_id = None  # Use default
            self._device_name = "Default"
            # Check default device channels
            default_dev = sd.query_devices(sd.default.device[0])
            self._device_channels = min(channels, default_dev['max_input_channels'])
        elif isinstance(device, int):
            self._device_id = device
            devs = sd.query_devices()
            if 0 <= device < len(devs):
                self._device_name = devs[device]['name']
                self._device_channels = min(channels, devs[device]['max_input_channels'])
        elif isinstance(device, str):
            # Check if it's a numeric string (device index)
            if device.isdigit():
                device_index = int(device)
                self._device_id = device_index
                devs = sd.query_devices()
                if 0 <= device_index < len(devs):
                    self._device_name = devs[device_index]['name']
                    self._device_channels = min(channels, devs[device_index]['max_input_channels'])
                else:
                    self._device_name = f"Device {device_index}"
            else:
                # It's a device name
                self._device_id = get_device_by_name(device)
                if self._device_id is None:
                    self._device_name = device
                    print(f"Warning: Device '{device}' not found, using default")
                else:
                    devs = sd.query_devices()
                    self._device_name = devs[self._device_id]['name']
                    self._device_channels = min(channels, devs[self._device_id]['max_input_channels'])

        # Check if we need mono to stereo conversion
        if self._device_channels == 1 and channels == 2:
            self._mono_to_stereo = True
            print(f"Audio: Device is mono, will convert to stereo")

    def _audio_callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info: Any,
        status: sd.CallbackFlags,
    ) -> None:
        """Audio callback - runs in real-time audio thread.

        CRITICAL: This must not block, allocate memory, or do anything
        that could cause priority inversion.
        """
        if status:
            # Log status but don't block
            pass  # Could use a lock-free queue for status messages

        # Apply gain
        samples = indata.copy() * self._gain

        # Convert mono to stereo if needed
        if self._mono_to_stereo and samples.shape[1] == 1:
            samples = np.column_stack((samples, samples))

        self._ring_buffer.write(samples)

    def start(self) -> None:
        """Start audio capture."""
        if self._running:
            return

        try:
            # Use device's actual channel count (may be less than requested)
            self._stream = sd.InputStream(
                device=self._device_id,
                channels=self._device_channels,
                samplerate=self.sample_rate,
                blocksize=self.buffer_size,
                dtype=np.float32,
                callback=self._audio_callback,
            )
            self._stream.start()
            self._running = True
            print(f"Audio: Started capture from '{self._device_name}' ({self._device_channels}ch)")
        except Exception as e:
            print(f"Audio: Failed to start capture: {e}")
            self._running = False

    def stop(self) -> None:
        """Stop audio capture."""
        if self._stream:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        self._running = False
        self._ring_buffer.clear()

    def get_samples(self, num_samples: int) -> Optional[np.ndarray]:
        """Get audio samples from the ring buffer.

        Args:
            num_samples: Number of samples to retrieve

        Returns:
            Numpy array of shape (num_samples, channels) or None
        """
        return self._ring_buffer.read(num_samples)

    def get_latest_samples(self, num_samples: int = 100) -> np.ndarray:
        """Get the most recent samples, discarding older ones.

        This is useful for EYESY's 100-sample buffer model.

        Args:
            num_samples: Number of samples to return

        Returns:
            Numpy array of shape (num_samples, channels), zero-padded if needed
        """
        available = self._ring_buffer.available

        if available >= num_samples:
            # Discard older samples
            discard = available - num_samples
            if discard > 0:
                self._ring_buffer.read(discard)
            result = self._ring_buffer.read(num_samples)
            if result is not None:
                return result

        # Not enough samples - return what we have, zero-padded
        result = np.zeros((num_samples, self.channels), dtype=np.float32)
        if available > 0:
            samples = self._ring_buffer.read(available)
            if samples is not None:
                result[-available:] = samples
        return result

    def get_peak_level(self) -> float:
        """Get current peak level for metering."""
        return self._ring_buffer.peak_level

    @property
    def name(self) -> str:
        return self._device_name

    @property
    def device_name(self) -> str:
        return self._device_name
