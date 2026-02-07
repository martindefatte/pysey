"""EYESY OS v2 hardware connection via SSH/SFTP."""
import csv
import tempfile
from pathlib import Path
from typing import List, Optional

try:
    import paramiko
except ImportError:
    paramiko = None

from .base import ConnectionConfig, HardwareConnection


class V2HardwareConnection(HardwareConnection):
    """v2 hardware connection: Scenes.csv + /Modes/Python/

    File structure on v2 hardware:
        /sdcard/
        ├── Scenes.csv                    # CSV: Mode,K1,K2,K3,K4,K5,Persist
        ├── Grabs/
        ├── Modes/
        │   └── Python/
        │       └── S - Mode Name/
        │           └── main.py
        └── System/
    """

    SCENES_PATH = "/sdcard/Scenes.csv"
    MODES_PATH = "/sdcard/Modes/Python/"
    GRABS_PATH = "/sdcard/Grabs/"

    def __init__(self):
        if paramiko is None:
            raise ImportError(
                "paramiko is required for hardware connection. "
                "Install it with: pip install paramiko"
            )
        self._ssh: Optional[paramiko.SSHClient] = None
        self._sftp: Optional[paramiko.SFTPClient] = None
        self._config: Optional[ConnectionConfig] = None

    @property
    def sftp(self):
        """Access SFTP client for OS detection."""
        return self._sftp

    def connect(self, config: ConnectionConfig) -> bool:
        """Connect to v2 hardware via SSH.

        Args:
            config: Connection configuration.

        Returns:
            True if connection successful.
        """
        try:
            self._ssh = paramiko.SSHClient()
            self._ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self._ssh.connect(
                config.host,
                username=config.username,
                password=config.password,
                timeout=10,
                allow_agent=False,
                look_for_keys=False
            )
            self._sftp = self._ssh.open_sftp()
            self._config = config
            print(f"Connected to {config.host}")
            return True
        except paramiko.AuthenticationException:
            print(f"Authentication failed for {config.username}@{config.host}")
            self._cleanup()
            return False
        except paramiko.SSHException as e:
            print(f"SSH error connecting to {config.host}: {e}")
            self._cleanup()
            return False
        except Exception as e:
            print(f"Connection failed to {config.host}: {e}")
            self._cleanup()
            return False

    def disconnect(self) -> None:
        """Disconnect from hardware."""
        self._cleanup()
        print("Disconnected from hardware")

    def _cleanup(self):
        """Clean up SSH/SFTP connections."""
        if self._sftp:
            try:
                self._sftp.close()
            except Exception:
                pass
            self._sftp = None
        if self._ssh:
            try:
                self._ssh.close()
            except Exception:
                pass
            self._ssh = None
        self._config = None

    def is_connected(self) -> bool:
        """Check if connection is active.

        Returns:
            True if SSH transport is active.
        """
        if self._ssh is None:
            return False
        transport = self._ssh.get_transport()
        return transport is not None and transport.is_active()

    def test_connection(self) -> bool:
        """Test that we can access the modes directory.

        Returns:
            True if we can stat the modes path.
        """
        if not self.is_connected():
            return False
        try:
            self._sftp.stat(self.MODES_PATH)
            return True
        except Exception as e:
            print(f"Test connection failed: {e}")
            return False

    def push_scenes(self, scenes_data: List[dict]) -> bool:
        """Push scenes as v2 CSV format.

        Args:
            scenes_data: List of scene dicts with keys:
                mode, knob1-5, persist

        Returns:
            True if successful.
        """
        if not self.is_connected():
            print("Not connected to hardware")
            return False

        try:
            # Write to temp file
            with tempfile.NamedTemporaryFile(
                mode='w', suffix='.csv', delete=False, newline=''
            ) as f:
                writer = csv.writer(f)
                for scene in scenes_data:
                    row = [
                        scene['mode'],
                        scene['knob1'],
                        scene['knob2'],
                        scene['knob3'],
                        scene['knob4'],
                        scene['knob5'],
                        str(scene['persist'])
                    ]
                    writer.writerow(row)
                temp_path = f.name

            # Upload
            self._sftp.put(temp_path, self.SCENES_PATH)
            Path(temp_path).unlink()
            print(f"Pushed {len(scenes_data)} scenes to {self.SCENES_PATH}")
            return True

        except Exception as e:
            print(f"Failed to push scenes: {e}")
            return False

    def push_mode(self, mode_path: Path, mode_name: str) -> bool:
        """Push a single mode folder to hardware.

        Args:
            mode_path: Local path to mode folder.
            mode_name: Name for mode folder on hardware.

        Returns:
            True if successful.
        """
        if not self.is_connected():
            print("Not connected to hardware")
            return False

        if not mode_path.exists():
            print(f"Mode path does not exist: {mode_path}")
            return False

        try:
            remote_mode_path = f"{self.MODES_PATH}{mode_name}"

            # Create remote directory if needed
            try:
                self._sftp.mkdir(remote_mode_path)
            except IOError:
                pass  # Directory already exists

            # Upload all files recursively
            self._upload_directory(mode_path, remote_mode_path)
            print(f"Pushed mode {mode_name} to hardware")
            return True

        except Exception as e:
            print(f"Failed to push mode {mode_name}: {e}")
            return False

    def _upload_directory(self, local_path: Path, remote_path: str):
        """Recursively upload a directory.

        Args:
            local_path: Local directory path.
            remote_path: Remote directory path.
        """
        for item in local_path.iterdir():
            remote_item = f"{remote_path}/{item.name}"
            if item.is_dir():
                # Create remote directory
                try:
                    self._sftp.mkdir(remote_item)
                except IOError:
                    pass  # Already exists
                self._upload_directory(item, remote_item)
            else:
                # Upload file
                self._sftp.put(str(item), remote_item)

    def list_modes(self) -> List[str]:
        """List mode folders on hardware.

        Returns:
            List of mode folder names, or empty list on error.
        """
        if not self.is_connected():
            return []

        try:
            items = self._sftp.listdir(self.MODES_PATH)
            # Filter to directories only (modes are folders)
            modes = []
            for item in items:
                try:
                    full_path = f"{self.MODES_PATH}{item}"
                    stat = self._sftp.stat(full_path)
                    # Check if directory (mode 16384 bit set)
                    if stat.st_mode & 0o40000:
                        modes.append(item)
                except Exception:
                    pass
            return sorted(modes)
        except Exception as e:
            print(f"Failed to list modes: {e}")
            return []

    def backup_scenes(self, local_path: Path) -> bool:
        """Backup Scenes.csv from hardware.

        Args:
            local_path: Local path to save Scenes.csv.

        Returns:
            True if successful.
        """
        if not self.is_connected():
            print("Not connected to hardware")
            return False

        try:
            local_path.parent.mkdir(parents=True, exist_ok=True)
            self._sftp.get(self.SCENES_PATH, str(local_path))
            print(f"Backed up scenes to {local_path}")
            return True
        except FileNotFoundError:
            print(f"No Scenes.csv found on hardware")
            return False
        except Exception as e:
            print(f"Failed to backup scenes: {e}")
            return False

    def mode_exists(self, mode_name: str) -> bool:
        """Check if a mode exists on hardware.

        Args:
            mode_name: Name of mode folder.

        Returns:
            True if mode folder exists.
        """
        if not self.is_connected():
            return False

        try:
            remote_path = f"{self.MODES_PATH}{mode_name}"
            self._sftp.stat(remote_path)
            return True
        except FileNotFoundError:
            return False
        except Exception:
            return False

    def get_mode_main_py(self, mode_name: str) -> Optional[bytes]:
        """Get the main.py content from a mode on hardware.

        This is useful for computing content hashes without downloading
        the entire mode folder.

        Args:
            mode_name: Name of mode folder on hardware.

        Returns:
            Bytes content of main.py, or None on error.
        """
        if not self.is_connected():
            return None

        try:
            remote_path = f"{self.MODES_PATH}{mode_name}/main.py"
            with self._sftp.file(remote_path, 'rb') as f:
                return f.read()
        except FileNotFoundError:
            print(f"main.py not found for mode: {mode_name}")
            return None
        except Exception as e:
            print(f"Failed to read main.py for {mode_name}: {e}")
            return None

    def backup_mode(self, mode_name: str, local_dir: Path) -> bool:
        """Backup a single mode folder from hardware.

        Args:
            mode_name: Name of mode folder on hardware.
            local_dir: Local directory to save mode into.

        Returns:
            True if successful.
        """
        if not self.is_connected():
            print("Not connected to hardware")
            return False

        try:
            remote_mode_path = f"{self.MODES_PATH}{mode_name}"
            local_mode_path = local_dir / mode_name
            local_mode_path.mkdir(parents=True, exist_ok=True)

            self._download_directory(remote_mode_path, local_mode_path)
            return True

        except Exception as e:
            print(f"Failed to backup mode {mode_name}: {e}")
            return False

    def _download_directory(self, remote_path: str, local_path: Path):
        """Recursively download a directory.

        Args:
            remote_path: Remote directory path.
            local_path: Local directory path.
        """
        local_path.mkdir(parents=True, exist_ok=True)

        for item in self._sftp.listdir(remote_path):
            # Skip Python cache directories and compiled files
            if item == '__pycache__' or item.endswith('.pyc'):
                continue

            remote_item = f"{remote_path}/{item}"
            local_item = local_path / item

            try:
                stat = self._sftp.stat(remote_item)
                # Check if directory (mode bit 0o40000)
                if stat.st_mode & 0o40000:
                    self._download_directory(remote_item, local_item)
                else:
                    self._sftp.get(remote_item, str(local_item))
            except Exception as e:
                print(f"Failed to download {remote_item}: {e}")

    def backup_all_modes(self, local_dir: Path, progress_callback=None) -> int:
        """Backup all modes from hardware.

        Args:
            local_dir: Local directory to save modes into.
            progress_callback: Optional callback(current, total, mode_name) for progress updates.

        Returns:
            Number of modes backed up successfully.
        """
        if not self.is_connected():
            print("Not connected to hardware")
            return 0

        modes = self.list_modes()
        if not modes:
            print("No modes found on hardware")
            return 0

        local_dir.mkdir(parents=True, exist_ok=True)
        backed_up = 0

        for i, mode_name in enumerate(modes):
            if progress_callback:
                progress_callback(i + 1, len(modes), mode_name)

            if self.backup_mode(mode_name, local_dir):
                backed_up += 1
                print(f"Backed up mode: {mode_name}")
            else:
                print(f"Failed to backup mode: {mode_name}")

        return backed_up

    def backup_modes_as_archive(self, local_archive_path: Path, progress_callback=None) -> bool:
        """Backup all modes from hardware as a tar.gz archive.

        This is faster than downloading files individually because:
        1. Single file transfer instead of many
        2. Compression reduces transfer size
        3. Less protocol overhead

        Args:
            local_archive_path: Local path to save the .tar.gz archive.
            progress_callback: Optional callback(status_message) for progress updates.

        Returns:
            True if successful.
        """
        if not self.is_connected():
            print("Not connected to hardware")
            return False

        # Create archive on device
        remote_archive = "/tmp/modes_backup.tar.gz"

        try:
            if progress_callback:
                progress_callback("Creating archive on device...")

            # Create tar.gz archive on the device
            stdin, stdout, stderr = self._ssh.exec_command(
                f'cd /sdcard/Modes && tar -czf {remote_archive} Python/'
            )
            exit_status = stdout.channel.recv_exit_status()

            if exit_status != 0:
                error = stderr.read().decode()
                print(f"Failed to create archive on device: {error}")
                return False

            if progress_callback:
                progress_callback("Downloading archive...")

            # Download the archive
            local_archive_path.parent.mkdir(parents=True, exist_ok=True)
            self._sftp.get(remote_archive, str(local_archive_path))

            if progress_callback:
                progress_callback("Cleaning up...")

            # Clean up remote archive
            self._ssh.exec_command(f'rm -f {remote_archive}')

            print(f"Backed up modes archive to {local_archive_path}")
            return True

        except Exception as e:
            print(f"Failed to backup modes archive: {e}")
            # Try to clean up remote archive
            try:
                self._ssh.exec_command(f'rm -f {remote_archive}')
            except Exception:
                pass
            return False
