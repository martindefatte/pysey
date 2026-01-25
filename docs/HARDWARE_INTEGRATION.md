# EYESY Hardware Web Interface Documentation

## Overview

The EYESY hardware provides a web-based editor accessible at `http://eyesy.local/` (or via IP address). This is a key v2-era developer affordance that enables direct mode editing, file management, and device configuration without SSH.

---

## Interface Layout

### Two Main Views

| View | Purpose |
|------|---------|
| **Editor** | Code editing with syntax highlighting, file browser, console output |
| **Settings** | WiFi configuration, access point setup, video format selection |

### Editor View Components

**Left Sidebar (Control Pane)**
- `Settings` / `Editor` - View toggle
- `Start Video` / `Stop Video` - Engine control
- `Save` / `Reload Mode` - Mode file operations
- `Cut` / `Copy` / `Paste` - Clipboard operations
- `Rename` / `Zip` / `Unzip` / `Delete` - File management
- `Upload` / `New Folder` - File creation
- **File Browser** - Hierarchical folder navigation with checkboxes

**Main Area (Code Pane)**
- Syntax-highlighted Python editor
- Line numbers
- File path shown at top (e.g., `sdcard/Modes/Python/Randomizer 0+-TR/main.py`)

**Bottom Area (Console Pane)**
- Terminal output for debugging
- WebSocket connection status ("connected to websocket server")
- Useful for `print()` statement debugging

### Settings View Components

**WiFi Network (Client Mode)**
- Network Name field
- Password field
- Save button
- Note: Settings take effect after restart

**WiFi Access Point**
- Default network: `EYESY`
- Default password: `coolmusic`
- Enable by holding Shift during boot
- Configurable network name and password

**Composite Video Format**
- NTSC / PAL radio selection
- For non-HDMI output
- Takes effect after restart

---

## File Structure (Hardware SD Card)

```
Home/
├── Grabs/                    # Screenshots (0.jpg, 1.jpg, ...)
├── lost+found/               # System recovery folder
├── Modes/
│   └── Python/               # All Python modes
│       ├── Randomizer 0+-TR/
│       │   ├── main.py
│       │   └── main.pyc
│       ├── S - AA Selector/
│       ├── S - Analog Emulation/
│       ├── S - Aquarium/
│       ├── S - Arcway/
│       ├── S - Arcway Black/
│       ├── S - Big City Scroll/
│       ├── S - Binary Star/
│       ├── S - Bits Horizontal/
│       ├── S - Bits Vertical/
│       ├── S - Breezy Feather LFO/
│       ├── S - Circle Row - LFO/
│       ├── S - Circle Scope - Img/
│       ├── S - Circle Scope Connected/
│       ├── S - Circular Trigon Field/
│       ├── S - Classic Horizontal/
│       ├── S - Classic Vertical/
│       ├── S - Concentric/
│       ├── S - Cone Scope/
│       ├── S - Dancing Circle - Img/
│       └── ... (many more)
├── System/
│   ├── ap.txt                # Access point config
│   ├── shift-params.txt      # Shift button parameters
│   └── wpa_supplicant.conf   # WiFi credentials
└── Scenes.csv                # Scene/preset storage
```

---

## Network Access Methods

### Method 1: Access Point Mode (No existing network needed)
1. Hold **Shift** button during EYESY boot
2. EYESY creates WiFi hotspot: `EYESY` / `coolmusic`
3. Connect computer to this network
4. Browse to `http://192.168.12.1`

### Method 2: Join Existing WiFi Network
1. Connect via Access Point first (or SSH)
2. Enter WiFi credentials in Settings page
3. Restart EYESY (without holding Shift)
4. OSD displays connected network name and IP
5. Browse to `http://eyesy.local/` or displayed IP

**Hardware Limitation:** USB WiFi adapter uses Ralink 5370 chipset - **2.4 GHz networks only**

---

## SSH Access (Section 6.3 - Critical Reference)

### Connection
```bash
ssh music@eyesy.local
```
**Password:** `music`

### WiFi Setup via SSH
```bash
wpa_passphrase "Network Name" "Password" >> /sdcard/System/wpa_supplicant.conf
```

This appends properly formatted credentials to the config file. Network connects on next restart.

### Why This Matters for Emulator Development
- Direct filesystem access for debugging
- Ability to inspect/modify system files
- Understand real hardware file paths (`/sdcard/` mount point)
- Test mode changes without web interface
- Backup and restore configurations

---

## Mode API Reference (from documentation)

### The `etc` Object (OS v2)

| Property/Method | Description |
|-----------------|-------------|
| `etc.audio_in` | 100 most recent audio samples (mono) |
| `etc.knob1` - `etc.knob5` | Float values 0.0-1.0 |
| `etc.midi_notes` | 128-element list for MIDI note states |
| `etc.color_picker(knob)` | Returns color based on knob value |
| `etc.bg_color(knob)` | Returns background color |
| `etc.mode_root` | File path to current mode folder |

### Mode Structure Requirements
- Must have `setup(screen, etc)` function (called once)
- Must have `draw(screen, etc)` function (called every frame)
- Uses pygame to render to `screen` surface

---

## Emulator Codebase Summary

### Project Identity
**EYESY Video Synthesizer Emulator** - macOS desktop app emulating EYESY hardware

### Current Capabilities (Working)
- Dual OS emulation (v2.1 ETC API, v3.1 Eyesy API)
- Audio input (mic, virtual devices like BlackHole/Loopback)
- Lock-free ring buffer for real-time audio
- Mode hot reload (Cmd+R)
- GitHub mode downloader (official C&G repos)
- Patchstorage browser (community modes with OS auto-detection)
- Full scene system matching hardware terminology
- MIDI controller support
- Ableton Link tempo sync (optional)
- Native macOS Qt window with menus

### Architecture
```
main_qt.py (entry)
├── core/emulator.py          # Main orchestrator
├── os_layer/os_v2.py         # ETC class (v2 modes)
├── os_layer/os_v3.py         # Eyesy class (v3 modes)
├── audio/manager.py          # Audio coordination
├── audio/ring_buffer.py      # Lock-free SPSC queue
├── controllers/              # Keyboard, mouse, MIDI
├── ui/qt_window.py           # Main Qt window
├── ui/github_browser.py      # Official mode downloader
├── ui/patchstorage_browser.py # Community mode browser
├── ui/scene_manager.py       # Scene collections
└── config/settings.py        # JSON persistence
```

### What the Emulator Does NOT Have
- **No web interface** - It's a desktop app with Qt menus
- No browser/web editor
- No `eyesy.local` equivalent
- No direct file system browsing UI (only mode folder access)

---

## Key Observations

### Hardware Web Interface Strengths (v2-era)
1. **`eyesy.local` mDNS** - No need to find IP address
2. **Direct code editing** - Edit modes on device, live
3. **Real-time console** - See print() output immediately
4. **WebSocket connection** - Persistent, responsive
5. **Simple file operations** - Upload, zip, unzip built-in
6. **Transparent file structure** - See exactly what's on the device

### What the Emulator Could Learn From This
The hardware web interface provides capabilities the emulator currently lacks:
- Live code editing with save/reload
- Console output viewing
- File upload/management UI
- Settings configuration UI

### Potential Hybrid OS Considerations
Per the think-like-an-eyesy-os-developer skill:
- `eyesy.local` removal in v3 is a regression for developers
- v2 menu UX enabled faster performance interaction
- These are candidates for restoration or redesign in a hybrid approach

---

---

## v2 End-to-End Workflow

**Goal:** Design → Debug in emulator → Export → Load on hardware

### Current Emulator Capabilities
- `export_v2_csv()` creates `Scenes.csv` (mode name, 5 knobs, persist)
- `import_v2_csv()` reads hardware `Scenes.csv`
- No mode bundling yet

### Gap Identified
Export creates Scenes.csv but doesn't package the mode folders. Hardware needs both:
```
/sdcard/
├── Scenes.csv
└── Modes/Python/
    ├── S - Mode A/main.py
    └── S - Mode B/main.py
```

### Next Steps
1. **Test SSH connectivity** — Verify `ssh music@eyesy.local` works
2. **Review scene collection** — Identify modes referenced
3. **Design export bundle** — Package Scenes.csv + mode folders
4. **Implement safe push** — Non-destructive copy to hardware

---

## SSH Test Plan

**Command:** `ssh music@eyesy.local` (password: `music`)

**Success criteria:**
- Connection established
- Can run `ls /sdcard/` to see file structure
- Can disconnect cleanly

**After connectivity confirmed:**
- List current modes: `ls /sdcard/Modes/Python/`
- View current scenes: `cat /sdcard/Scenes.csv`

---

## Hardware Integration Architecture

### Design Principle: v2/v3 Separation

The emulator must support both OS versions with **separate connection handlers** because v2 and v3 have fundamentally different file structures.

### v2 Hardware File Structure
```
/sdcard/
├── Scenes.csv                    # CSV format: Mode,K1,K2,K3,K4,K5,Persist
├── Grabs/                        # Screenshots
├── Modes/
│   └── Python/                   # All modes in one folder
│       ├── S - Mode Name/
│       │   └── main.py
│       └── T - Mode Name/
│           └── main.py
└── System/
    ├── ap.txt
    ├── shift-params.txt
    └── wpa_supplicant.conf
```

### v3 Hardware File Structure (Different!)
```
/sdcard/
├── Scenes/                       # Folder-based, not CSV
│   ├── scene-0001/
│   │   ├── scene.json           # JSON format with palette info
│   │   └── scene.jpg            # 320x240 thumbnail
│   └── scene-0002/
│       └── ...
├── Grabs/
├── Modes/
│   └── Python/                   # Same mode structure
│       └── ...
└── System/
    └── ...
```

### Key v2/v3 Differences

| Aspect | v2 | v3 |
|--------|----|----|
| Scene storage | Single `Scenes.csv` | Folder per scene |
| Scene format | CSV (no header) | JSON (`scene.json`) |
| Scene data | Mode, 5 knobs, persist | Mode, 5 knobs, auto_clear, palettes |
| Thumbnails | None | `scene.jpg` per scene |
| Mode API | `etc` object | `eyesy` object |
| Audio | Mono `audio_in` | Stereo `audio_in` + `audio_in_r` |
| Trigger | `audio_trig` | `trig` |
| Color | `color_picker(knob)` | `color_picker()` + palettes |

### Proposed Architecture

```python
# hardware/base.py
class HardwareConnection(ABC):
    """Abstract base for hardware connections."""

    @abstractmethod
    def connect(self, host: str, username: str, password: str) -> bool: ...

    @abstractmethod
    def push_scenes(self, collection: SceneCollection) -> bool: ...

    @abstractmethod
    def push_modes(self, mode_paths: List[Path]) -> bool: ...

    @abstractmethod
    def pull_scenes(self) -> Optional[SceneCollection]: ...

    @abstractmethod
    def pull_modes(self) -> List[str]: ...

    @abstractmethod
    def disconnect(self) -> None: ...

# hardware/v2_connection.py
class V2HardwareConnection(HardwareConnection):
    """v2 hardware: Scenes.csv + /Modes/Python/"""
    SCENES_PATH = "/sdcard/Scenes.csv"
    MODES_PATH = "/sdcard/Modes/Python/"

# hardware/v3_connection.py
class V3HardwareConnection(HardwareConnection):
    """v3 hardware: Scenes/ folder + /Modes/Python/"""
    SCENES_PATH = "/sdcard/Scenes/"
    MODES_PATH = "/sdcard/Modes/Python/"
```

### Implementation: Paramiko SSH/SFTP

```python
import paramiko

class V2HardwareConnection(HardwareConnection):
    def __init__(self):
        self.ssh = None
        self.sftp = None

    def connect(self, host: str, username: str, password: str) -> bool:
        try:
            self.ssh = paramiko.SSHClient()
            self.ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self.ssh.connect(host, username=username, password=password, timeout=10)
            self.sftp = self.ssh.open_sftp()
            return True
        except Exception as e:
            print(f"Connection failed: {e}")
            return False

    def push_scenes(self, collection: SceneCollection) -> bool:
        # Export to temp CSV, upload to /sdcard/Scenes.csv
        ...

    def push_modes(self, mode_paths: List[Path]) -> bool:
        # Upload each mode folder to /sdcard/Modes/Python/
        ...
```

### Credential Storage

```json
// ~/Library/Application Support/EYESY Emulator/config.json
{
    "hardware": {
        "v2": {
            "host": "eyesy.local",
            "username": "music",
            "password": "music",
            "last_connected": "2026-01-24T16:30:00Z"
        },
        "v3": {
            "host": "eyesy-v3.local",
            "username": "music",
            "password": "music",
            "last_connected": null
        }
    }
}
```

### UI Integration

**Menu: Hardware**
- Connect to v2 Hardware...
- Connect to v3 Hardware...
- ---
- Push Scenes to Hardware
- Push Scenes + Modes to Hardware
- ---
- Pull Scenes from Hardware
- ---
- Hardware Settings...

**Push Workflow:**
1. Validate collection OS version matches target hardware
2. Identify all modes referenced in collection
3. Check which modes already exist on hardware
4. Show confirmation: "Push 5 scenes + 3 new modes?"
5. Upload Scenes.csv (v2) or scene folders (v3)
6. Upload missing mode folders
7. Report success/failure

---

## Hybrid OS Design Considerations

### Philosophy

Per the `think-like-an-eyesy-os-developer` skill, a hybrid OS should:
- Preserve v2's discoverability and developer accessibility
- Combine with v3's performance and robustness
- Question every removed feature before accepting its loss

### v2 Strengths to Preserve

| Feature | Why It Matters |
|---------|----------------|
| `eyesy.local` mDNS | No IP hunting, instant access |
| Web-based code editor | Edit on device, immediate reload |
| WebSocket console | Real-time print() debugging |
| Simple onscreen menu | Clear, discoverable UI |
| Transparent file structure | Users understand what's happening |

### v3 Strengths to Adopt

| Feature | Why It Matters |
|---------|----------------|
| Stereo audio | Richer audio-reactive possibilities |
| Palette system | Coherent color schemes |
| Folder-based scenes | Thumbnails, extensibility |
| Modern Python | f-strings, type hints, performance |

### Features Removed in v3 (Candidates for Restoration)

1. **`eyesy.local` web interface** — Major regression for developers
2. **Onscreen menu clarity** — v3 menus feel less discoverable
3. **Direct SSH workflow documentation** — v2 docs were clearer

### Hybrid OS Exploration Questions

1. Could v3 hardware run a v2-style web interface?
2. Is the web server (Flask/Node?) still present but disabled?
3. Could we create a "developer mode" toggle in v3 settings?
4. What's the performance cost of the web server?

### Emulator's Role in Hybrid Exploration

The emulator can serve as a **design laboratory** for hybrid OS ideas:
- Test v2 features in a v3-compatible architecture
- Prototype new developer affordances
- Validate workflow improvements before suggesting hardware changes

---

## Session Resume Reference

### What Was Accomplished (2026-01-24)

1. **Documented hardware web interface** from screenshots and official docs
2. **Captured SSH access details** (Section 6.3)
3. **Verified network connectivity** to EYESY (`eyesy.local` → `192.168.1.43`)
4. **Designed hardware integration architecture** with v2/v3 separation
5. **Identified gaps** in emulator-to-hardware workflow

### What Remains

1. **Implement hardware connection classes** (`hardware/v2_connection.py`, etc.)
2. **Add Paramiko dependency** to requirements.txt
3. **Create Hardware menu** in Qt window
4. **Build Push Scenes workflow** with mode bundling
5. **Test end-to-end** with real v2 hardware

### Key Files to Reference

| File | Purpose |
|------|---------|
| `core/scene_export.py` | Existing v2 CSV and v3 folder export |
| `ui/scene_manager.py` | Scene/SceneCollection data models |
| `config/settings.py` | Where hardware credentials would go |
| `docs/EYESY_OS_RESEARCH.md` | v2/v3 API differences |

### Dependencies to Add

```
# requirements.txt
paramiko>=3.0.0       # SSH/SFTP for hardware connection
```

---

## Implementation Plan: Hardware Connection Feature

### Overview

Add stored credential support and one-click hardware push capability to the emulator. This enables the workflow: Design in emulator → Export to hardware.

### Files to Create

#### 1. `hardware/__init__.py`
Empty module init.

#### 2. `hardware/base.py`
```python
"""Abstract base class for hardware connections."""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

@dataclass
class ConnectionConfig:
    host: str
    username: str
    password: str
    os_version: str  # "v2" or "v3"

class HardwareConnection(ABC):
    """Abstract base for EYESY hardware connections."""

    @abstractmethod
    def connect(self, config: ConnectionConfig) -> bool: ...

    @abstractmethod
    def disconnect(self) -> None: ...

    @abstractmethod
    def is_connected(self) -> bool: ...

    @abstractmethod
    def push_scenes(self, scenes_data: Any) -> bool: ...

    @abstractmethod
    def push_mode(self, mode_path: Path, mode_name: str) -> bool: ...

    @abstractmethod
    def list_modes(self) -> List[str]: ...

    @abstractmethod
    def test_connection(self) -> bool: ...
```

#### 3. `hardware/v2_connection.py`
```python
"""EYESY OS v2 hardware connection via SSH/SFTP."""
import paramiko
from pathlib import Path
from typing import List, Optional
import tempfile
import csv

from .base import HardwareConnection, ConnectionConfig

class V2HardwareConnection(HardwareConnection):
    """v2 hardware: Scenes.csv + /Modes/Python/"""

    SCENES_PATH = "/sdcard/Scenes.csv"
    MODES_PATH = "/sdcard/Modes/Python/"

    def __init__(self):
        self._ssh: Optional[paramiko.SSHClient] = None
        self._sftp: Optional[paramiko.SFTPClient] = None
        self._config: Optional[ConnectionConfig] = None

    def connect(self, config: ConnectionConfig) -> bool:
        try:
            self._ssh = paramiko.SSHClient()
            self._ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            self._ssh.connect(
                config.host,
                username=config.username,
                password=config.password,
                timeout=10
            )
            self._sftp = self._ssh.open_sftp()
            self._config = config
            return True
        except Exception as e:
            print(f"Connection failed: {e}")
            self._cleanup()
            return False

    def disconnect(self) -> None:
        self._cleanup()

    def _cleanup(self):
        if self._sftp:
            self._sftp.close()
            self._sftp = None
        if self._ssh:
            self._ssh.close()
            self._ssh = None
        self._config = None

    def is_connected(self) -> bool:
        return self._ssh is not None and self._ssh.get_transport() is not None

    def test_connection(self) -> bool:
        """Quick connection test."""
        if not self.is_connected():
            return False
        try:
            self._sftp.stat(self.MODES_PATH)
            return True
        except:
            return False

    def push_scenes(self, scenes_data: List[dict]) -> bool:
        """Push scenes as v2 CSV format."""
        if not self.is_connected():
            return False
        try:
            # Write to temp file
            with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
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
            return True
        except Exception as e:
            print(f"Failed to push scenes: {e}")
            return False

    def push_mode(self, mode_path: Path, mode_name: str) -> bool:
        """Push a single mode folder to hardware."""
        if not self.is_connected():
            return False
        try:
            remote_mode_path = f"{self.MODES_PATH}{mode_name}"

            # Create remote directory
            try:
                self._sftp.mkdir(remote_mode_path)
            except IOError:
                pass  # Already exists

            # Upload all files recursively
            self._upload_directory(mode_path, remote_mode_path)
            return True
        except Exception as e:
            print(f"Failed to push mode {mode_name}: {e}")
            return False

    def _upload_directory(self, local_path: Path, remote_path: str):
        """Recursively upload a directory."""
        for item in local_path.iterdir():
            remote_item = f"{remote_path}/{item.name}"
            if item.is_dir():
                try:
                    self._sftp.mkdir(remote_item)
                except IOError:
                    pass
                self._upload_directory(item, remote_item)
            else:
                self._sftp.put(str(item), remote_item)

    def list_modes(self) -> List[str]:
        """List modes on hardware."""
        if not self.is_connected():
            return []
        try:
            return self._sftp.listdir(self.MODES_PATH)
        except Exception as e:
            print(f"Failed to list modes: {e}")
            return []
```

#### 4. `hardware/v3_connection.py`
Similar structure but with v3-specific paths and scene folder format. (Implement after v2 is working.)

### Files to Modify

#### 1. `config/settings.py`

Add hardware section to `DEFAULT_CONFIG`:
```python
"hardware": {
    "v2": {
        "host": "eyesy.local",
        "username": "music",
        "password": "music"
    },
    "v3": {
        "host": "eyesy.local",
        "username": "music",
        "password": "music"
    }
}
```

Add properties:
```python
@property
def hardware_v2_host(self) -> str:
    return self.get("hardware.v2.host", "eyesy.local")

@hardware_v2_host.setter
def hardware_v2_host(self, value: str) -> None:
    self.set("hardware.v2.host", value)

@property
def hardware_v2_username(self) -> str:
    return self.get("hardware.v2.username", "music")

@hardware_v2_username.setter
def hardware_v2_username(self, value: str) -> None:
    self.set("hardware.v2.username", value)

@property
def hardware_v2_password(self) -> str:
    return self.get("hardware.v2.password", "music")

@hardware_v2_password.setter
def hardware_v2_password(self, value: str) -> None:
    self.set("hardware.v2.password", value)

# Same pattern for v3
```

#### 2. `ui/qt_window.py`

**Add import:**
```python
from hardware.v2_connection import V2HardwareConnection
```

**Add to `__init__`:**
```python
self._v2_connection: Optional[V2HardwareConnection] = None
```

**Add Hardware menu in `_create_menus()`:**
```python
# Hardware menu (after Scenes menu)
hardware_menu = menubar.addMenu("Hardware")

# v2 Hardware submenu
v2_menu = hardware_menu.addMenu("EYESY v2")

v2_settings_action = QAction("Connection Settings...", self)
v2_settings_action.triggered.connect(lambda: self._show_hardware_settings("v2"))
v2_menu.addAction(v2_settings_action)

v2_test_action = QAction("Test Connection", self)
v2_test_action.triggered.connect(lambda: self._test_hardware_connection("v2"))
v2_menu.addAction(v2_test_action)

v2_menu.addSeparator()

v2_push_scenes_action = QAction("Push Scenes to Hardware", self)
v2_push_scenes_action.triggered.connect(lambda: self._push_scenes_to_hardware("v2"))
v2_menu.addAction(v2_push_scenes_action)

v2_push_all_action = QAction("Push Scenes + Modes to Hardware", self)
v2_push_all_action.triggered.connect(lambda: self._push_all_to_hardware("v2"))
v2_menu.addAction(v2_push_all_action)

# v3 Hardware submenu (same structure)
v3_menu = hardware_menu.addMenu("EYESY v3")
# ... similar actions for v3
```

**Add HardwareSettingsDialog class:**
```python
class HardwareSettingsDialog(QDialog):
    """Dialog for configuring hardware connection credentials."""

    def __init__(self, os_version: str, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"EYESY {os_version} Connection Settings")
        self.setModal(True)
        self._os_version = os_version
        self._settings = settings

        layout = QFormLayout(self)

        # Host
        self.host_input = QLineEdit()
        self.host_input.setText(getattr(settings, f"hardware_{os_version}_host"))
        self.host_input.setPlaceholderText("eyesy.local or IP address")
        layout.addRow("Host:", self.host_input)

        # Username
        self.username_input = QLineEdit()
        self.username_input.setText(getattr(settings, f"hardware_{os_version}_username"))
        layout.addRow("Username:", self.username_input)

        # Password
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setText(getattr(settings, f"hardware_{os_version}_password"))
        layout.addRow("Password:", self.password_input)

        # Show password toggle
        show_pw = QCheckBox("Show password")
        show_pw.toggled.connect(lambda checked: self.password_input.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        ))
        layout.addRow("", show_pw)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def get_values(self) -> dict:
        return {
            'host': self.host_input.text().strip(),
            'username': self.username_input.text().strip(),
            'password': self.password_input.text(),
        }
```

**Add handler methods:**
```python
def _show_hardware_settings(self, os_version: str):
    """Show hardware connection settings dialog."""
    dialog = HardwareSettingsDialog(os_version, self.emulator.settings, self)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        values = dialog.get_values()
        setattr(self.emulator.settings, f"hardware_{os_version}_host", values['host'])
        setattr(self.emulator.settings, f"hardware_{os_version}_username", values['username'])
        setattr(self.emulator.settings, f"hardware_{os_version}_password", values['password'])
        self.emulator.settings.save()
        print(f"Hardware {os_version} settings saved")

def _test_hardware_connection(self, os_version: str):
    """Test connection to hardware."""
    from hardware.base import ConnectionConfig
    from hardware.v2_connection import V2HardwareConnection

    settings = self.emulator.settings
    config = ConnectionConfig(
        host=getattr(settings, f"hardware_{os_version}_host"),
        username=getattr(settings, f"hardware_{os_version}_username"),
        password=getattr(settings, f"hardware_{os_version}_password"),
        os_version=os_version
    )

    if os_version == "v2":
        connection = V2HardwareConnection()
    else:
        QMessageBox.information(self, "Not Implemented", "v3 connection not yet implemented")
        return

    if connection.connect(config):
        if connection.test_connection():
            modes = connection.list_modes()
            QMessageBox.information(
                self, "Connection Successful",
                f"Connected to {config.host}\n\nFound {len(modes)} modes on device."
            )
        else:
            QMessageBox.warning(self, "Connection Issue", "Connected but couldn't access /sdcard/")
        connection.disconnect()
    else:
        QMessageBox.warning(self, "Connection Failed", f"Could not connect to {config.host}")

def _push_scenes_to_hardware(self, os_version: str):
    """Push current scene collection to hardware."""
    # Get active collection
    collection = self._scene_manager.active_collection
    if not collection:
        QMessageBox.warning(self, "No Collection", "No scene collection is active.")
        return

    # Validate OS version match
    if collection.os_version != os_version:
        QMessageBox.warning(
            self, "OS Mismatch",
            f"Collection is {collection.os_version} but targeting {os_version} hardware."
        )
        return

    # Confirm
    reply = QMessageBox.question(
        self, "Push Scenes",
        f"Push {len(collection.scenes)} scenes to {os_version} hardware?\n\n"
        f"This will overwrite Scenes.csv on the device.",
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    )
    if reply != QMessageBox.StandardButton.Yes:
        return

    # Connect and push
    # ... (connect, push_scenes, disconnect with error handling)
```

#### 3. `requirements.txt`

Add:
```
paramiko>=3.0.0
```

### Implementation Order

1. **Add Paramiko to requirements.txt** and install
2. **Create `hardware/` module** with base.py and v2_connection.py
3. **Add settings properties** to config/settings.py
4. **Add Hardware menu** to qt_window.py
5. **Add HardwareSettingsDialog** class
6. **Add handler methods** for test/push operations
7. **Test with real hardware**

### Verification Steps

1. Run emulator: `python main_qt.py`
2. Hardware menu should appear in menu bar
3. Open Hardware > EYESY v2 > Connection Settings...
4. Verify default values (eyesy.local, music, music)
5. Click Hardware > EYESY v2 > Test Connection
6. Should show success message with mode count
7. Load a v2 scene collection
8. Click Hardware > EYESY v2 > Push Scenes to Hardware
9. Verify Scenes.csv updated on hardware (via web interface or SSH)

### Error Handling

- Connection timeout (10 seconds)
- Invalid credentials → clear error message
- Network unreachable → suggest checking WiFi
- Permission denied → check username/password
- File not found → check hardware OS version
