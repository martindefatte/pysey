"""Test signal generator for debugging without audio hardware.

Generates various test signals (sine, noise, etc.) for testing
mode behavior without requiring a microphone.
"""
import math
from typing import Optional
import numpy as np

from .base import AudioSource


class TestSignalSource(AudioSource):
    """Generates test signals for debugging.

    Available signals:
    - sine: Pure sine wave at configurable frequency
    - noise: White noise
    - pulse: Periodic pulse/click (good for testing triggers)
    - sweep: Frequency sweep
    - silent: No signal (for testing without audio)
    """

    SIGNAL_TYPES = ["sine", "noise", "pulse", "sweep", "silent"]

    def __init__(
        self,
        sample_rate: int = 44100,
        channels: int = 2,
        signal_type: str = "sine",
        frequency: float = 440.0,
    ):
        """Initialize test signal source.

        Args:
            sample_rate: Sample rate in Hz
            channels: Number of channels
            signal_type: Type of signal to generate
            frequency: Base frequency for sine/pulse/sweep
        """
        super().__init__(sample_rate, channels)
        self.signal_type = signal_type
        self.frequency = frequency

        # Phase accumulator for continuous signals
        self._phase = 0.0
        self._sweep_phase = 0.0

        # Pulse state
        self._pulse_counter = 0
        self._pulse_interval = int(sample_rate / 2)  # 2 Hz

        # Peak tracking
        self._peak = 0.0

    def start(self) -> None:
        """Start signal generation."""
        self._running = True
        self._phase = 0.0
        print(f"Audio: Started test signal ({self.signal_type})")

    def stop(self) -> None:
        """Stop signal generation."""
        self._running = False
        self._phase = 0.0

    def get_samples(self, num_samples: int) -> Optional[np.ndarray]:
        """Generate test signal samples.

        Args:
            num_samples: Number of samples to generate

        Returns:
            Numpy array of shape (num_samples, channels)
        """
        if not self._running:
            return None

        samples = np.zeros((num_samples, self.channels), dtype=np.float32)

        if self.signal_type == "sine":
            samples = self._generate_sine(num_samples)
        elif self.signal_type == "noise":
            samples = self._generate_noise(num_samples)
        elif self.signal_type == "pulse":
            samples = self._generate_pulse(num_samples)
        elif self.signal_type == "sweep":
            samples = self._generate_sweep(num_samples)
        # silent: leave as zeros

        # Apply gain
        samples *= self._gain

        # Update peak
        self._peak = max(0.0, self._peak * 0.95)
        if len(samples) > 0:
            self._peak = max(self._peak, np.abs(samples).max())

        return samples

    def _generate_sine(self, num_samples: int) -> np.ndarray:
        """Generate sine wave."""
        phase_inc = 2 * math.pi * self.frequency / self.sample_rate
        phases = self._phase + np.arange(num_samples) * phase_inc
        self._phase = (self._phase + num_samples * phase_inc) % (2 * math.pi)

        # Sine wave with some amplitude variation for visual interest
        amplitude = 0.5 + 0.3 * np.sin(phases * 0.1)
        wave = amplitude * np.sin(phases)

        # Duplicate to stereo if needed
        if self.channels == 2:
            return np.column_stack([wave, wave]).astype(np.float32)
        return wave.reshape(-1, 1).astype(np.float32)

    def _generate_noise(self, num_samples: int) -> np.ndarray:
        """Generate white noise."""
        noise = np.random.uniform(-0.5, 0.5, (num_samples, self.channels))
        return noise.astype(np.float32)

    def _generate_pulse(self, num_samples: int) -> np.ndarray:
        """Generate periodic pulses (good for trigger testing)."""
        samples = np.zeros((num_samples, self.channels), dtype=np.float32)

        for i in range(num_samples):
            self._pulse_counter += 1
            if self._pulse_counter >= self._pulse_interval:
                self._pulse_counter = 0
                # Sharp pulse with decay
                samples[i:min(i + 100, num_samples), :] = 0.8

        return samples

    def _generate_sweep(self, num_samples: int) -> np.ndarray:
        """Generate frequency sweep."""
        # Sweep from 100Hz to 2000Hz over ~2 seconds
        sweep_rate = 0.5 / self.sample_rate
        samples = np.zeros((num_samples, self.channels), dtype=np.float32)

        for i in range(num_samples):
            # Exponential sweep
            freq = 100 * (20 ** self._sweep_phase)
            phase_inc = 2 * math.pi * freq / self.sample_rate
            self._phase += phase_inc
            samples[i, :] = 0.5 * math.sin(self._phase)

            self._sweep_phase += sweep_rate
            if self._sweep_phase >= 1.0:
                self._sweep_phase = 0.0

        return samples.astype(np.float32)

    def get_peak_level(self) -> float:
        """Get current peak level."""
        return min(1.0, self._peak)

    def set_signal_type(self, signal_type: str) -> None:
        """Change the signal type."""
        if signal_type in self.SIGNAL_TYPES:
            self.signal_type = signal_type
            self._phase = 0.0
            self._sweep_phase = 0.0
            self._pulse_counter = 0

    @property
    def name(self) -> str:
        return f"Test Signal ({self.signal_type})"
