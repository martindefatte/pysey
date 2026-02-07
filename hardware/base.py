"""Abstract base class for hardware connections."""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional


@dataclass
class ConnectionConfig:
    """Configuration for hardware connection."""
    host: str
    username: str
    password: str
    os_version: str  # "v2" or "v3"


def detect_hardware_os(sftp) -> str:
    """Detect EYESY OS version by probing filesystem layout.

    v2 has /sdcard/Modes/Python/ directory.
    v3 has /sdcard/System/ directory (config.json, palettes.json).

    Args:
        sftp: Connected paramiko SFTPClient.

    Returns:
        "v2", "v3", or "unknown" if neither marker found.
    """
    # Check for v2-specific path
    try:
        sftp.stat("/sdcard/Modes/Python/")
        return "v2"
    except (IOError, OSError):
        pass

    # Check for v3-specific path
    try:
        sftp.stat("/sdcard/System/")
        return "v3"
    except (IOError, OSError):
        pass

    return "unknown"


class HardwareConnection(ABC):
    """Abstract base for EYESY hardware connections.

    Subclasses implement OS-specific connection logic:
    - V2HardwareConnection: Scenes.csv + /Modes/Python/
    - V3HardwareConnection: Scenes/ folder + /Modes/Python/
    """

    @abstractmethod
    def connect(self, config: ConnectionConfig) -> bool:
        """Connect to hardware.

        Args:
            config: Connection configuration with host, credentials, OS version.

        Returns:
            True if connection successful, False otherwise.
        """
        ...

    @abstractmethod
    def disconnect(self) -> None:
        """Disconnect from hardware."""
        ...

    @abstractmethod
    def is_connected(self) -> bool:
        """Check if currently connected.

        Returns:
            True if connected and transport is active.
        """
        ...

    @abstractmethod
    def test_connection(self) -> bool:
        """Quick connection test - verify we can access expected paths.

        Returns:
            True if connected and can access hardware filesystem.
        """
        ...

    @abstractmethod
    def push_scenes(self, scenes_data: Any) -> bool:
        """Push scenes to hardware.

        Args:
            scenes_data: Scene data in format appropriate for OS version.

        Returns:
            True if successful.
        """
        ...

    @abstractmethod
    def push_mode(self, mode_path: Path, mode_name: str) -> bool:
        """Push a single mode folder to hardware.

        Args:
            mode_path: Local path to mode folder.
            mode_name: Name of mode folder on hardware.

        Returns:
            True if successful.
        """
        ...

    @abstractmethod
    def list_modes(self) -> List[str]:
        """List mode folders on hardware.

        Returns:
            List of mode folder names.
        """
        ...

    @abstractmethod
    def backup_scenes(self, local_path: Path) -> bool:
        """Backup scenes from hardware to local path.

        Args:
            local_path: Local path to save backup.

        Returns:
            True if successful.
        """
        ...
