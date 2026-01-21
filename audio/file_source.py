"""WAV file playback audio source.

Plays back WAV files for testing modes with pre-recorded audio.
Useful for reproducible testing and development without live input.
"""
import wave
from pathlib import Path
from typing import Optional, Tuple
import numpy as np

from .base import AudioSource


class FileSource(AudioSource):
    """Audio source that plays back WAV files.

    Supports:
    - Mono and stereo WAV files
    - 16-bit and 24-bit audio
    - Loop playback
    """

    def __init__(
        self,
        file_path: str,
        loop: bool = True,
    ):
        """Initialize file source.

        Args:
            file_path: Path to WAV file
            loop: Whether to loop playback
        """
        self._file_path = Path(file_path)
        self._loop = loop

        # Will be set when file is loaded
        self._samples: Optional[np.ndarray] = None
        self._position: int = 0
        self._peak = 0.0

        # Load file to get sample rate and channels
        sample_rate, channels = self._load_file()
        super().__init__(sample_rate, channels)

    def _load_file(self) -> Tuple[int, int]:
        """Load WAV file into memory.

        Returns:
            (sample_rate, channels) tuple
        """
        if not self._file_path.exists():
            raise FileNotFoundError(f"WAV file not found: {self._file_path}")

        with wave.open(str(self._file_path), 'rb') as wf:
            sample_rate = wf.getframerate()
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            n_frames = wf.getnframes()

            # Read all frames
            raw_data = wf.readframes(n_frames)

        # Convert to numpy array
        if sample_width == 2:  # 16-bit
            dtype = np.int16
            max_val = 32768.0
        elif sample_width == 3:  # 24-bit
            # Handle 24-bit by converting to 32-bit
            dtype = np.int32
            max_val = 8388608.0
            # Pad 24-bit to 32-bit
            raw_data = self._convert_24bit_to_32bit(raw_data)
        else:
            raise ValueError(f"Unsupported sample width: {sample_width}")

        # Convert to float32 normalized to -1..1
        samples = np.frombuffer(raw_data, dtype=dtype).astype(np.float32)
        samples /= max_val

        # Reshape to (n_frames, channels)
        self._samples = samples.reshape(-1, channels)

        print(f"Audio: Loaded '{self._file_path.name}' "
              f"({n_frames} frames, {channels}ch, {sample_rate}Hz)")

        return sample_rate, channels

    def _convert_24bit_to_32bit(self, data: bytes) -> bytes:
        """Convert 24-bit audio data to 32-bit."""
        # This is a simple conversion - pad each 3-byte sample to 4 bytes
        n_samples = len(data) // 3
        result = bytearray(n_samples * 4)
        for i in range(n_samples):
            # Copy 3 bytes and pad with zero
            result[i * 4:i * 4 + 3] = data[i * 3:i * 3 + 3]
            # Sign extend if negative
            if data[i * 3 + 2] & 0x80:
                result[i * 4 + 3] = 0xFF
        return bytes(result)

    def start(self) -> None:
        """Start playback."""
        self._running = True
        self._position = 0
        print(f"Audio: Started playback of '{self._file_path.name}'")

    def stop(self) -> None:
        """Stop playback."""
        self._running = False

    def get_samples(self, num_samples: int) -> Optional[np.ndarray]:
        """Get samples from the file.

        Args:
            num_samples: Number of samples to retrieve

        Returns:
            Numpy array of shape (num_samples, channels) or None
        """
        if not self._running or self._samples is None:
            return None

        total_frames = len(self._samples)
        result = np.zeros((num_samples, self.channels), dtype=np.float32)

        samples_read = 0
        while samples_read < num_samples:
            # How many samples we can read from current position
            available = min(num_samples - samples_read, total_frames - self._position)

            if available > 0:
                result[samples_read:samples_read + available] = \
                    self._samples[self._position:self._position + available]
                self._position += available
                samples_read += available

            # Handle end of file
            if self._position >= total_frames:
                if self._loop:
                    self._position = 0
                else:
                    self._running = False
                    break

        # Apply gain
        result *= self._gain

        # Update peak
        self._peak = max(0.0, self._peak * 0.95)
        if samples_read > 0:
            self._peak = max(self._peak, np.abs(result[:samples_read]).max())

        return result

    def seek(self, position: int) -> None:
        """Seek to a specific position in the file.

        Args:
            position: Sample position to seek to
        """
        if self._samples is not None:
            self._position = max(0, min(position, len(self._samples) - 1))

    def seek_ratio(self, ratio: float) -> None:
        """Seek to a position as a ratio of file length.

        Args:
            ratio: Position ratio (0.0 to 1.0)
        """
        if self._samples is not None:
            self._position = int(len(self._samples) * max(0.0, min(1.0, ratio)))

    def get_peak_level(self) -> float:
        """Get current peak level."""
        return min(1.0, self._peak)

    @property
    def duration(self) -> float:
        """File duration in seconds."""
        if self._samples is not None:
            return len(self._samples) / self.sample_rate
        return 0.0

    @property
    def position_ratio(self) -> float:
        """Current playback position as ratio (0-1)."""
        if self._samples is not None and len(self._samples) > 0:
            return self._position / len(self._samples)
        return 0.0

    @property
    def name(self) -> str:
        return f"File ({self._file_path.name})"
