"""Lock-free ring buffer for real-time audio.

This implements a single-producer, single-consumer ring buffer using
atomic operations. The audio callback writes samples, and the main
thread reads them without blocking.

Key real-time audio principles:
- No memory allocation in the audio path
- No locks that could cause priority inversion
- Pre-allocated numpy arrays
- Graceful handling of underruns (return silence, don't block)
"""
import numpy as np
from typing import Optional
import threading


class RingBuffer:
    """Lock-free ring buffer for real-time audio transfer.

    Uses a simple single-producer, single-consumer design with
    atomic read/write indices. Safe for one writer thread and
    one reader thread without locks.
    """

    def __init__(self, capacity: int, channels: int = 2):
        """Initialize ring buffer.

        Args:
            capacity: Number of sample frames to hold
            channels: Number of audio channels (1=mono, 2=stereo)
        """
        # Power of 2 capacity for efficient modulo
        self.capacity = self._next_power_of_2(capacity)
        self.channels = channels
        self.mask = self.capacity - 1

        # Pre-allocated buffer - never reallocated
        self._buffer = np.zeros((self.capacity, channels), dtype=np.float32)

        # Atomic indices (use simple integers, Python GIL makes these atomic)
        self._write_idx = 0
        self._read_idx = 0

        # Peak level tracking for metering (updated by writer)
        self._peak_level = 0.0
        self._peak_decay = 0.95  # Decay factor for peak meter

    def _next_power_of_2(self, n: int) -> int:
        """Round up to next power of 2."""
        n -= 1
        n |= n >> 1
        n |= n >> 2
        n |= n >> 4
        n |= n >> 8
        n |= n >> 16
        return n + 1

    def write(self, samples: np.ndarray) -> int:
        """Write samples to the buffer (called from audio thread).

        This is the producer side - only one thread should call this.

        Args:
            samples: Audio samples, shape (n,) for mono or (n, channels) for multi-channel

        Returns:
            Number of samples actually written
        """
        # Ensure correct shape
        if samples.ndim == 1:
            samples = samples.reshape(-1, 1)
            if self.channels == 2:
                # Duplicate mono to stereo
                samples = np.column_stack([samples, samples])

        n_samples = len(samples)
        if n_samples == 0:
            return 0

        # Update peak level for metering
        peak = np.abs(samples).max()
        self._peak_level = max(peak, self._peak_level * self._peak_decay)

        # Calculate available space
        write_idx = self._write_idx
        read_idx = self._read_idx
        available = self.capacity - (write_idx - read_idx)

        # Don't overflow - drop samples if buffer full
        to_write = min(n_samples, available)
        if to_write == 0:
            return 0

        # Write to buffer (may wrap around)
        start = write_idx & self.mask
        end = (write_idx + to_write) & self.mask

        if end > start:
            # No wrap
            self._buffer[start:start + to_write] = samples[:to_write]
        else:
            # Wrap around
            first_chunk = self.capacity - start
            self._buffer[start:] = samples[:first_chunk]
            self._buffer[:end] = samples[first_chunk:to_write]

        # Update write index (atomic)
        self._write_idx = write_idx + to_write
        return to_write

    def read(self, num_samples: int) -> Optional[np.ndarray]:
        """Read samples from the buffer (called from main thread).

        This is the consumer side - only one thread should call this.

        Args:
            num_samples: Number of samples to read

        Returns:
            Audio samples or None if not enough samples available
        """
        write_idx = self._write_idx
        read_idx = self._read_idx
        available = write_idx - read_idx

        if available < num_samples:
            # Underrun - not enough samples
            return None

        # Read from buffer (may wrap around)
        start = read_idx & self.mask
        end = (read_idx + num_samples) & self.mask

        # Pre-allocate output
        result = np.empty((num_samples, self.channels), dtype=np.float32)

        if end > start:
            # No wrap
            result[:] = self._buffer[start:start + num_samples]
        else:
            # Wrap around
            first_chunk = self.capacity - start
            result[:first_chunk] = self._buffer[start:]
            result[first_chunk:] = self._buffer[:end]

        # Update read index (atomic)
        self._read_idx = read_idx + num_samples
        return result

    def read_available(self) -> Optional[np.ndarray]:
        """Read all available samples."""
        available = self.available
        if available == 0:
            return None
        return self.read(available)

    @property
    def available(self) -> int:
        """Number of samples available to read."""
        return self._write_idx - self._read_idx

    @property
    def free_space(self) -> int:
        """Number of samples that can be written."""
        return self.capacity - self.available

    @property
    def peak_level(self) -> float:
        """Current peak level (0-1) for metering."""
        return min(1.0, self._peak_level)

    def clear(self) -> None:
        """Clear the buffer."""
        self._read_idx = self._write_idx
        self._peak_level = 0.0
