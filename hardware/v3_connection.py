"""EYESY OS v3 hardware connection via SSH/SFTP."""
import json
import tempfile
from pathlib import Path
from typing import List, Optional, Any, Callable

try:
    import paramiko
except ImportError:
    paramiko = None

from .base import ConnectionConfig, HardwareConnection


class V3HardwareConnection(HardwareConnection):
    """v3 hardware connection: Scenes/ folder structure + /Modes/ (no Python subfolder)

    File structure on v3 hardware:
        /sdcard/
        ├── Grabs/
        ├── Modes/
        │   └── S - Mode Name/
        │       └── main.py
        ├── Scenes/
        │   ├── scene-0001/
        │   │   ├── scene.json
        │   │   └── scene.jpg
        │   └── scene-0002/
        │       └── ...
        └── System/
            ├── config.json
            └── palettes.json

    Note: Unlike v2 which uses /Modes/Python/, v3 stores modes directly in /Modes/
    """

    SCENES_PATH = "/sdcard/Scenes/"
    MODES_PATH = "/sdcard/Modes/"  # v3 has no Python subfolder
    SYSTEM_PATH = "/sdcard/System/"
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

    def connect(self, config: ConnectionConfig) -> bool:
        """Connect to v3 hardware via SSH.

        v3 uses IP address (not eyesy.local mDNS).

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
            print(f"Connected to v3 hardware at {config.host}")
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
        print("Disconnected from v3 hardware")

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
        """Push scenes as v3 folder structure.

        Creates scene-NNNN/ folders with scene.json inside.

        Args:
            scenes_data: List of scene dicts with keys:
                mode, knob1-5, auto_clear (or persist), fg_palette, bg_palette

        Returns:
            True if successful.
        """
        if not self.is_connected():
            print("Not connected to hardware")
            return False

        try:
            # Ensure Scenes directory exists
            try:
                self._sftp.mkdir(self.SCENES_PATH)
            except IOError:
                pass  # Already exists

            # Clear existing scene folders
            existing = self._list_scene_folders()
            for folder_name in existing:
                remote_folder = f"{self.SCENES_PATH}{folder_name}"
                self._remove_directory(remote_folder)

            # Create new scene folders
            for i, scene in enumerate(scenes_data, 1):
                folder_name = f"scene-{i:04d}"
                remote_folder = f"{self.SCENES_PATH}{folder_name}"

                # Create folder
                self._sftp.mkdir(remote_folder)

                # Build scene.json
                scene_json = {
                    "mode": scene['mode'],
                    "knob1": scene.get('knob1', 0.5),
                    "knob2": scene.get('knob2', 0.5),
                    "knob3": scene.get('knob3', 0.5),
                    "knob4": scene.get('knob4', 0.5),
                    "knob5": scene.get('knob5', 0.5),
                    "auto_clear": scene.get('auto_clear', not scene.get('persist', False)),
                    "fg_palette": scene.get('fg_palette', 0),
                    "bg_palette": scene.get('bg_palette', 0),
                }

                # Write to temp file and upload
                with tempfile.NamedTemporaryFile(
                    mode='w', suffix='.json', delete=False
                ) as f:
                    json.dump(scene_json, f, indent=4)
                    temp_path = f.name

                self._sftp.put(temp_path, f"{remote_folder}/scene.json")
                Path(temp_path).unlink()

            print(f"Pushed {len(scenes_data)} scenes to {self.SCENES_PATH}")
            return True

        except Exception as e:
            print(f"Failed to push scenes: {e}")
            import traceback
            traceback.print_exc()
            return False

    def _list_scene_folders(self) -> List[str]:
        """List existing scene folders.

        Returns:
            List of folder names like ['scene-0001', 'scene-0002']
        """
        try:
            items = self._sftp.listdir(self.SCENES_PATH)
            folders = []
            for item in items:
                full_path = f"{self.SCENES_PATH}{item}"
                try:
                    stat = self._sftp.stat(full_path)
                    if stat.st_mode & 0o40000:  # Is directory
                        folders.append(item)
                except Exception:
                    pass
            return sorted(folders)
        except Exception:
            return []

    def _remove_directory(self, remote_path: str):
        """Recursively remove a remote directory.

        Args:
            remote_path: Remote path to remove.
        """
        try:
            for item in self._sftp.listdir(remote_path):
                full_path = f"{remote_path}/{item}"
                stat = self._sftp.stat(full_path)
                if stat.st_mode & 0o40000:  # Is directory
                    self._remove_directory(full_path)
                else:
                    self._sftp.remove(full_path)
            self._sftp.rmdir(remote_path)
        except Exception as e:
            print(f"Error removing {remote_path}: {e}")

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
            print(f"Pushed mode {mode_name} to v3 hardware")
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
        """Backup all scene folders from hardware.

        Args:
            local_path: Local directory to save scene folders into.

        Returns:
            True if successful.
        """
        if not self.is_connected():
            print("Not connected to hardware")
            return False

        try:
            local_path.mkdir(parents=True, exist_ok=True)

            scene_folders = self._list_scene_folders()
            if not scene_folders:
                print("No scenes found on hardware")
                return True

            for folder_name in scene_folders:
                remote_folder = f"{self.SCENES_PATH}{folder_name}"
                local_folder = local_path / folder_name
                local_folder.mkdir(exist_ok=True)

                self._download_directory(remote_folder, local_folder)

            print(f"Backed up {len(scene_folders)} scenes to {local_path}")
            return True

        except Exception as e:
            print(f"Failed to backup scenes: {e}")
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

    def backup_all_modes(self, local_dir: Path, progress_callback: Callable = None) -> int:
        """Backup all modes from hardware.

        Args:
            local_dir: Local directory to save modes into.
            progress_callback: Optional callback(current, total, mode_name).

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

    # v3-specific methods

    def get_palettes(self) -> Optional[List[dict]]:
        """Download palettes.json from hardware.

        Returns:
            List of palette dictionaries, or None on error.
        """
        if not self.is_connected():
            return None

        try:
            remote_path = f"{self.SYSTEM_PATH}palettes.json"

            with tempfile.NamedTemporaryFile(
                mode='w', suffix='.json', delete=False
            ) as f:
                temp_path = f.name

            self._sftp.get(remote_path, temp_path)

            with open(temp_path, 'r') as f:
                palettes = json.load(f)

            Path(temp_path).unlink()
            return palettes

        except FileNotFoundError:
            print("palettes.json not found on hardware (using defaults)")
            return None
        except Exception as e:
            print(f"Failed to get palettes: {e}")
            return None

    def push_palettes(self, palettes: List[dict]) -> bool:
        """Upload palettes.json to hardware.

        Args:
            palettes: List of palette dictionaries.

        Returns:
            True if successful.
        """
        if not self.is_connected():
            print("Not connected to hardware")
            return False

        try:
            # Ensure System directory exists
            try:
                self._sftp.mkdir(self.SYSTEM_PATH)
            except IOError:
                pass  # Already exists

            # Write to temp file and upload
            with tempfile.NamedTemporaryFile(
                mode='w', suffix='.json', delete=False
            ) as f:
                json.dump(palettes, f, indent=2)
                temp_path = f.name

            remote_path = f"{self.SYSTEM_PATH}palettes.json"
            self._sftp.put(temp_path, remote_path)
            Path(temp_path).unlink()

            print(f"Pushed {len(palettes)} palettes to hardware")
            return True

        except Exception as e:
            print(f"Failed to push palettes: {e}")
            return False

    def get_config(self) -> Optional[dict]:
        """Download System/config.json from hardware.

        Returns:
            Config dictionary, or None on error.
        """
        if not self.is_connected():
            return None

        try:
            remote_path = f"{self.SYSTEM_PATH}config.json"

            with tempfile.NamedTemporaryFile(
                mode='w', suffix='.json', delete=False
            ) as f:
                temp_path = f.name

            self._sftp.get(remote_path, temp_path)

            with open(temp_path, 'r') as f:
                config = json.load(f)

            Path(temp_path).unlink()
            return config

        except FileNotFoundError:
            print("config.json not found on hardware")
            return None
        except Exception as e:
            print(f"Failed to get config: {e}")
            return None

    def push_config(self, config: dict) -> bool:
        """Upload System/config.json to hardware.

        Args:
            config: Config dictionary.

        Returns:
            True if successful.
        """
        if not self.is_connected():
            print("Not connected to hardware")
            return False

        try:
            # Ensure System directory exists
            try:
                self._sftp.mkdir(self.SYSTEM_PATH)
            except IOError:
                pass  # Already exists

            # Write to temp file and upload
            with tempfile.NamedTemporaryFile(
                mode='w', suffix='.json', delete=False
            ) as f:
                json.dump(config, f, indent=2)
                temp_path = f.name

            remote_path = f"{self.SYSTEM_PATH}config.json"
            self._sftp.put(temp_path, remote_path)
            Path(temp_path).unlink()

            print("Pushed config to hardware")
            return True

        except Exception as e:
            print(f"Failed to push config: {e}")
            return False
