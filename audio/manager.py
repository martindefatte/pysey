"""Audio manager - coordinates audio sources and provides samples to OS."""
from typing import Optional, List, Dict, Any, Union
import numpy as np

from .base import AudioSource
from .microphone import MicrophoneSource, list_audio_devices, SOUNDDEVICE_AVAILABLE
from .test_signal import TestSignalSource
from .file_source import FileSource


class AudioManager:
    """Manages audio input and provides samples to the emulator.

    Handles:
    - Audio source selection and switching
    - Sample retrieval matching EYESY's 100-sample buffer model
    - Trigger detection based on audio level
    - Audio metering

    Gain uses an exponential curve to match hardware feel:
    - Display: 0-200% (what user sees in UI)
    - Actual: quadratic curve where 200% = 4x actual gain
    - Formula: actual_gain = (display_percent / 100)²

    This gives more headroom in the upper range, matching how
    audio taper potentiometers work on real hardware.
    """

    def __init__(
        self,
        sample_rate: int = 44100,
        channels: int = 2,
        buffer_size: int = 512,
        trigger_threshold: float = 0.1,
    ):
        self.sample_rate = sample_rate
        self.channels = channels
        self.buffer_size = buffer_size
        self.trigger_threshold = trigger_threshold

        self._source: Optional[AudioSource] = None
        self._display_gain: float = 1.0  # Display value (0.0-2.0 = 0-200%)
        self._actual_gain: float = 1.0   # Actual multiplier after curve

        # Pre-allocated buffer for EYESY-style 100 samples
        self._audio_buffer = np.zeros((100, channels), dtype=np.float32)

        # Trigger state
        self._trigger_armed = True  # Ready to trigger
        self._trigger_fired = False

        # Peak level for metering
        self._peak_level = 0.0
        self._peak_level_l = 0.0  # Left channel peak (v3 stereo)
        self._peak_level_r = 0.0  # Right channel peak (v3 stereo)

    def set_source(self, source: AudioSource) -> None:
        """Set the active audio source.

        Args:
            source: AudioSource instance to use
        """
        # Stop current source
        if self._source and self._source.running:
            self._source.stop()

        self._source = source
        self._source.gain = self._actual_gain

    def start(self) -> None:
        """Start audio capture."""
        if self._source:
            self._source.start()

    def stop(self) -> None:
        """Stop audio capture."""
        if self._source:
            self._source.stop()

    @staticmethod
    def display_to_actual_gain(display_value: float) -> float:
        """Convert display gain (0-2.0) to actual gain using exponential curve.

        Args:
            display_value: Display value (0.0-2.0 representing 0-200%)

        Returns:
            Actual gain multiplier (0.0-4.0)

        The quadratic curve gives:
        - 0% display → 0x actual
        - 50% display → 0.25x actual
        - 100% display → 1x actual
        - 141% display → ~2x actual
        - 200% display → 4x actual
        """
        return display_value ** 2

    @property
    def gain(self) -> float:
        """Audio input gain (display value 0.0-2.0 = 0-200%)."""
        return self._display_gain

    @property
    def actual_gain(self) -> float:
        """Actual gain multiplier after exponential curve (0.0-4.0)."""
        return self._actual_gain

    @gain.setter
    def gain(self, value: float) -> None:
        """Set audio input gain (display value).

        Args:
            value: Display value (0.0-2.0 representing 0-200%)
        """
        self._display_gain = max(0.0, min(2.0, value))
        self._actual_gain = self.display_to_actual_gain(self._display_gain)
        if self._source:
            self._source.gain = self._actual_gain

    # Decimation factor to match EYESY hardware behavior
    # Hardware averages every 16 samples before storing in buffer
    DECIMATION_FACTOR = 16

    def get_samples(self) -> np.ndarray:
        """Get audio samples in EYESY format (100 samples with hardware-matching decimation).

        The real EYESY hardware averages every 16 raw samples to produce each
        of its 100 buffer entries. This creates a smoothed/decimated waveform
        showing ~50ms of audio instead of high-frequency raw samples.

        Returns:
            Numpy array of shape (100, channels)
        """
        if not self._source or not self._source.running:
            # Return silence
            self._audio_buffer.fill(0)
            return self._audio_buffer

        # Get samples from source with decimation to match hardware
        if isinstance(self._source, MicrophoneSource):
            # Microphone source has decimation built in
            samples = self._source.get_latest_samples(100, self.DECIMATION_FACTOR)
        else:
            # Other sources (test signals): generate more samples and decimate
            raw_samples = self._source.get_samples(100 * self.DECIMATION_FACTOR)
            if raw_samples is not None and len(raw_samples) >= 100 * self.DECIMATION_FACTOR:
                # Reshape and average every DECIMATION_FACTOR samples
                reshaped = raw_samples.reshape(100, self.DECIMATION_FACTOR, self.channels)
                samples = reshaped.mean(axis=1).astype(np.float32)
            else:
                samples = raw_samples

        if samples is not None:
            self._audio_buffer[:] = samples
        else:
            # Underrun - keep previous buffer (gradual decay might be better)
            self._audio_buffer *= 0.9

        # Update peak level (mono - max across all channels)
        self._peak_level = max(0.0, self._peak_level * 0.9)
        self._peak_level = max(self._peak_level, np.abs(self._audio_buffer).max())

        # Update stereo peak levels (L/R separate for v3 OSD)
        self._peak_level_l = max(0.0, self._peak_level_l * 0.9)
        self._peak_level_r = max(0.0, self._peak_level_r * 0.9)
        if self._audio_buffer.ndim == 2 and self._audio_buffer.shape[1] >= 2:
            # Stereo buffer
            self._peak_level_l = max(self._peak_level_l, np.abs(self._audio_buffer[:, 0]).max())
            self._peak_level_r = max(self._peak_level_r, np.abs(self._audio_buffer[:, 1]).max())
        else:
            # Mono buffer - both channels same
            mono_peak = np.abs(self._audio_buffer).max()
            self._peak_level_l = max(self._peak_level_l, mono_peak)
            self._peak_level_r = max(self._peak_level_r, mono_peak)

        # Check trigger
        self._update_trigger()

        return self._audio_buffer

    def _update_trigger(self) -> None:
        """Update trigger state based on audio level."""
        peak = np.abs(self._audio_buffer).max()

        if self._trigger_armed and peak > self.trigger_threshold:
            # Trigger!
            self._trigger_fired = True
            self._trigger_armed = False
        elif not self._trigger_armed and peak < self.trigger_threshold * 0.5:
            # Re-arm when level drops below hysteresis threshold
            self._trigger_armed = True
            self._trigger_fired = False
        else:
            self._trigger_fired = False

    @property
    def trigger(self) -> bool:
        """Whether audio trigger fired this frame."""
        return self._trigger_fired

    def fire_manual_trigger(self) -> None:
        """Fire a manual trigger (from keyboard/MIDI)."""
        self._trigger_fired = True

    def reset_trigger(self) -> None:
        """Reset trigger state after frame."""
        self._trigger_fired = False

    @property
    def peak_level(self) -> float:
        """Current peak level (0-1) for metering."""
        return min(1.0, self._peak_level)

    @property
    def peak_level_l(self) -> float:
        """Current left channel peak level (0-1) for stereo metering."""
        return min(1.0, self._peak_level_l)

    @property
    def peak_level_r(self) -> float:
        """Current right channel peak level (0-1) for stereo metering."""
        return min(1.0, self._peak_level_r)

    @property
    def running(self) -> bool:
        """Whether audio is running."""
        return self._source is not None and self._source.running

    @property
    def source_name(self) -> str:
        """Name of current audio source."""
        if self._source:
            return self._source.name
        return "None"

    # Factory methods for creating sources

    def create_microphone_source(
        self,
        device: Optional[Union[str, int]] = None,
    ) -> MicrophoneSource:
        """Create a microphone source.

        Args:
            device: Device name or index, None for default

        Returns:
            MicrophoneSource instance
        """
        return MicrophoneSource(
            device=device,
            sample_rate=self.sample_rate,
            channels=self.channels,
            buffer_size=self.buffer_size,
        )

    def create_test_source(
        self,
        signal_type: str = "sine",
        frequency: float = 440.0,
    ) -> TestSignalSource:
        """Create a test signal source.

        Args:
            signal_type: Type of test signal
            frequency: Base frequency

        Returns:
            TestSignalSource instance
        """
        return TestSignalSource(
            sample_rate=self.sample_rate,
            channels=self.channels,
            signal_type=signal_type,
            frequency=frequency,
        )

    def create_file_source(
        self,
        file_path: str,
        loop: bool = True,
    ) -> FileSource:
        """Create a file playback source.

        Args:
            file_path: Path to WAV file
            loop: Whether to loop

        Returns:
            FileSource instance
        """
        return FileSource(file_path=file_path, loop=loop)

    @staticmethod
    def list_devices() -> List[Dict[str, Any]]:
        """List available audio input devices."""
        return list_audio_devices()

    @staticmethod
    def is_available() -> bool:
        """Check if audio input is available."""
        return SOUNDDEVICE_AVAILABLE
