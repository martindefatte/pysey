"""Base class for audio sources."""
from abc import ABC, abstractmethod
from typing import Optional
import numpy as np


class AudioSource(ABC):
    """Abstract base class for audio input sources.

    Audio sources provide samples to the emulator. They run in a separate
    thread and must be real-time safe (no blocking, no allocations in
    the audio callback path).
    """

    def __init__(self, sample_rate: int = 44100, channels: int = 2):
        self.sample_rate = sample_rate
        self.channels = channels
        self._running = False
        self._gain = 1.0

    @abstractmethod
    def start(self) -> None:
        """Start the audio source."""
        pass

    @abstractmethod
    def stop(self) -> None:
        """Stop the audio source."""
        pass

    @abstractmethod
    def get_samples(self, num_samples: int) -> Optional[np.ndarray]:
        """Get audio samples from the source.

        This should be non-blocking and return None if no samples are available.

        Args:
            num_samples: Number of samples to retrieve

        Returns:
            Numpy array of shape (num_samples, channels) or None
        """
        pass

    @property
    def running(self) -> bool:
        """Whether the source is currently running."""
        return self._running

    @property
    def gain(self) -> float:
        """Input gain multiplier."""
        return self._gain

    @gain.setter
    def gain(self, value: float) -> None:
        """Set input gain (clamped to 0-4 to support exponential curve)."""
        self._gain = max(0.0, min(4.0, value))

    def get_peak_level(self) -> float:
        """Get current peak level (0-1) for metering.

        Override in subclasses for actual metering.
        """
        return 0.0

    @property
    @abstractmethod
    def name(self) -> str:
        """Human-readable source name."""
        pass
