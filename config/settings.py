"""Configuration management for EYESY emulator."""
import json
import os
from pathlib import Path
from typing import Any, Optional

# Fixed frame rate to match EYESY hardware (not configurable)
EYESY_FPS = 30


DEFAULT_CONFIG = {
    "os_version": "v3",
    "modes_path": "modes",
    "audio": {
        "device": None,
        "sample_rate": 44100,
        "buffer_size": 512,
        "gain": 1.0,
        "trigger_threshold": 0.1
    },
    "display": {
        "width": 1280,
        "height": 720,
        "fullscreen": False,
        "fps": 30,
        "help_shown_on_first_run": False
    },
    "controller": {
        "type": "keyboard",
        "midi_device": None,
        "midi_channel": -1,
        "trigger_source": "audio",
        "link_enabled": False,
        # MIDI CC mappings - separate settings for each OS version
        "midi_cc_v2": {
            "knob1": 21,
            "knob2": 22,
            "knob3": 23,
            "knob4": 24,
            "knob5": 25
        },
        "midi_cc_v3": {
            "knob1": 20,
            "knob2": 21,
            "knob3": 22,
            "knob4": 23,
            "knob5": 24,
            "auto_clear": -1,   # -1 = disabled (v3 only)
            "fg_palette": -1,   # -1 = disabled (v3 only)
            "bg_palette": -1    # -1 = disabled (v3 only)
        }
    },
    "knobs": {
        "knob1": 0.5,
        "knob2": 0.5,
        "knob3": 0.5,
        "knob4": 0.5,
        "knob5": 0.5
    },
    "scenes": {
        "active_collection": None,  # Name of active setlist
        "active_index": -1,         # Index of active scene within setlist
        "warn_version_mismatch": True  # Warn when adding v2 mode to v3 setlist or vice versa
    },
    "patchstorage_cache": {},  # Maps mode ID to detected OS version ("v2" or "v3")
    "hardware": {
        "v2": {
            "host": "eyesy.local",
            "username": "music",
            "password": "music"
        },
        "v3": {
            "host": "",
            "username": "music",
            "password": "music"
        }
    },
    "import": {
        "default_collection_name": "Imported from Hardware",
        "auto_skip_identical": True,    # Skip modes that match local/official fingerprint
        "modified_to_custom": True      # Import modified versions to Custom/V2 instead of V2
    },
    "video": {
        "syphon_enabled": False,        # DEPRECATED - kept for migration
        "video_output_method": "disabled"  # "disabled", "syphon", "ndi", "virtualcam"
    }
}


class Settings:
    """Manages application settings with JSON persistence."""

    def __init__(self, config_path: Optional[str] = None):
        if config_path is None:
            config_path = Path(__file__).parent.parent / "config.json"
        self.config_path = Path(config_path)
        self._config = self._load()

    def _load(self) -> dict:
        """Load config from file, falling back to defaults."""
        if self.config_path.exists():
            try:
                with open(self.config_path, 'r') as f:
                    loaded = json.load(f)
                # Merge with defaults to ensure all keys exist
                return self._deep_merge(DEFAULT_CONFIG.copy(), loaded)
            except (json.JSONDecodeError, IOError):
                pass
        return DEFAULT_CONFIG.copy()

    def _deep_merge(self, base: dict, override: dict) -> dict:
        """Recursively merge override into base."""
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        return result

    def save(self) -> None:
        """Save current config to file."""
        with open(self.config_path, 'w') as f:
            json.dump(self._config, f, indent=4)

    def get(self, key: str, default: Any = None) -> Any:
        """Get a config value by dot-notation key (e.g., 'audio.device')."""
        keys = key.split('.')
        value = self._config
        for k in keys:
            if isinstance(value, dict) and k in value:
                value = value[k]
            else:
                return default
        return value

    def set(self, key: str, value: Any) -> None:
        """Set a config value by dot-notation key."""
        keys = key.split('.')
        config = self._config
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]
        config[keys[-1]] = value

    @property
    def os_version(self) -> str:
        return self.get("os_version", "v3")

    @os_version.setter
    def os_version(self, value: str) -> None:
        self.set("os_version", value)

    @property
    def modes_path(self) -> str:
        return self.get("modes_path", "modes")

    @property
    def audio_device(self) -> Optional[str]:
        return self.get("audio.device")

    @audio_device.setter
    def audio_device(self, value: Optional[str]) -> None:
        self.set("audio.device", value)

    @property
    def sample_rate(self) -> int:
        return self.get("audio.sample_rate", 44100)

    @property
    def buffer_size(self) -> int:
        return self.get("audio.buffer_size", 512)

    @property
    def audio_gain(self) -> float:
        return self.get("audio.gain", 1.0)

    @audio_gain.setter
    def audio_gain(self, value: float) -> None:
        self.set("audio.gain", max(0.0, min(2.0, value)))

    @property
    def trigger_threshold(self) -> float:
        return self.get("audio.trigger_threshold", 0.1)

    @trigger_threshold.setter
    def trigger_threshold(self, value: float) -> None:
        self.set("audio.trigger_threshold", max(0.0, min(1.0, value)))

    @property
    def display_width(self) -> int:
        return self.get("display.width", 1280)

    @display_width.setter
    def display_width(self, value: int) -> None:
        self.set("display.width", value)

    @property
    def display_height(self) -> int:
        return self.get("display.height", 720)

    @display_height.setter
    def display_height(self, value: int) -> None:
        self.set("display.height", value)

    @property
    def fullscreen(self) -> bool:
        return self.get("display.fullscreen", False)

    @fullscreen.setter
    def fullscreen(self, value: bool) -> None:
        self.set("display.fullscreen", value)

    @property
    def video_resolution_index(self) -> int:
        """Index into EyesyOS.SUPPORTED_RESOLUTIONS (default 3 = 1280x720)."""
        return self.get("display.video_resolution_index", 3)

    @video_resolution_index.setter
    def video_resolution_index(self, value: int) -> None:
        self.set("display.video_resolution_index", value)

    @property
    def fps(self) -> int:
        # Locked to match EYESY hardware - see EYESY_FPS constant
        return EYESY_FPS

    @property
    def controller_type(self) -> str:
        return self.get("controller.type", "keyboard")

    @controller_type.setter
    def controller_type(self, value: str) -> None:
        self.set("controller.type", value)

    @property
    def midi_device(self) -> Optional[str]:
        return self.get("controller.midi_device")

    @midi_device.setter
    def midi_device(self, value: Optional[str]) -> None:
        self.set("controller.midi_device", value)

    @property
    def midi_channel(self) -> int:
        """MIDI channel: -1 for omni, 0-15 for specific channel."""
        return self.get("controller.midi_channel", -1)

    @midi_channel.setter
    def midi_channel(self, value: int) -> None:
        self.set("controller.midi_channel", value)

    @property
    def trigger_source(self) -> str:
        """Trigger source: 'audio', 'link_quarter', 'link_eighth',
        'midi_clock_quarter', 'midi_clock_eighth', or 'midi_notes'."""
        value = self.get("controller.trigger_source", "audio")
        # Migrate old config values
        if value == "midi":
            value = "midi_notes"
            self.set("controller.trigger_source", value)
        elif value == "link":
            value = "link_quarter"
            self.set("controller.trigger_source", value)
        return value

    @trigger_source.setter
    def trigger_source(self, value: str) -> None:
        self.set("controller.trigger_source", value)

    @property
    def link_enabled(self) -> bool:
        """Whether Ableton Link is enabled."""
        return self.get("controller.link_enabled", False)

    @link_enabled.setter
    def link_enabled(self, value: bool) -> None:
        self.set("controller.link_enabled", value)

    def get_midi_cc(self, name: str, os_version: str) -> int:
        """Get MIDI CC number for a control.

        Args:
            name: Control name ('knob1'-'knob5', 'auto_clear', 'fg_palette', 'bg_palette')
            os_version: 'v2' or 'v3'

        Returns:
            CC number (0-127) or -1 if disabled
        """
        return self.get(f"controller.midi_cc_{os_version}.{name}", -1)

    def set_midi_cc(self, name: str, cc: int, os_version: str) -> None:
        """Set MIDI CC number for a control.

        Args:
            name: Control name
            cc: CC number (0-127) or -1 to disable
            os_version: 'v2' or 'v3'
        """
        self.set(f"controller.midi_cc_{os_version}.{name}", cc)

    def get_all_midi_cc(self, os_version: str) -> dict:
        """Get all MIDI CC mappings for an OS version.

        Args:
            os_version: 'v2' or 'v3'

        Returns:
            Dict of CC mappings
        """
        if os_version == "v3":
            defaults = {
                "knob1": 20, "knob2": 21, "knob3": 22, "knob4": 23, "knob5": 24,
                "auto_clear": -1, "fg_palette": -1, "bg_palette": -1
            }
        else:
            defaults = {
                "knob1": 21, "knob2": 22, "knob3": 23, "knob4": 24, "knob5": 25
            }
        return self.get(f"controller.midi_cc_{os_version}", defaults)

    def set_all_midi_cc(self, mappings: dict, os_version: str) -> None:
        """Set all MIDI CC mappings for an OS version.

        Args:
            mappings: Dict of CC mappings
            os_version: 'v2' or 'v3'
        """
        self.set(f"controller.midi_cc_{os_version}", mappings)

    def reset_midi_cc_to_defaults(self, os_version: str) -> None:
        """Reset MIDI CC mappings to defaults for the given OS version.

        Args:
            os_version: 'v2' for CC 21-25, 'v3' for CC 20-24
        """
        if os_version == "v3":
            defaults = {
                "knob1": 20, "knob2": 21, "knob3": 22, "knob4": 23, "knob5": 24,
                "auto_clear": -1, "fg_palette": -1, "bg_palette": -1
            }
        else:
            defaults = {
                "knob1": 21, "knob2": 22, "knob3": 23, "knob4": 24, "knob5": 25
            }
        self.set(f"controller.midi_cc_{os_version}", defaults)

    def get_knob(self, index: int) -> float:
        """Get knob value (1-5)."""
        return self.get(f"knobs.knob{index}", 0.5)

    def set_knob(self, index: int, value: float) -> None:
        """Set knob value (1-5)."""
        self.set(f"knobs.knob{index}", max(0.0, min(1.0, value)))

    def get_patchstorage_cache(self) -> dict:
        """Get the patchstorage OS detection cache."""
        return self.get("patchstorage_cache", {})

    def get_cached_os(self, mode_id: int) -> Optional[str]:
        """Get cached OS version for a Patchstorage mode ID."""
        cache = self.get_patchstorage_cache()
        return cache.get(str(mode_id))

    def set_cached_os(self, mode_id: int, os_version: str) -> None:
        """Cache detected OS version for a Patchstorage mode ID."""
        cache = self.get_patchstorage_cache()
        cache[str(mode_id)] = os_version
        self.set("patchstorage_cache", cache)

    @property
    def active_scene_collection(self) -> Optional[str]:
        """Get the name of the active setlist."""
        return self.get("scenes.active_collection")

    @active_scene_collection.setter
    def active_scene_collection(self, value: Optional[str]) -> None:
        """Set the active setlist name."""
        self.set("scenes.active_collection", value)

    @property
    def active_scene_index(self) -> int:
        """Get the index of the active scene within the setlist."""
        return self.get("scenes.active_index", -1)

    @active_scene_index.setter
    def active_scene_index(self, value: int) -> None:
        """Set the active scene index."""
        self.set("scenes.active_index", value)

    @property
    def warn_version_mismatch(self) -> bool:
        """Whether to warn when adding a mode to a setlist with different OS version."""
        return self.get("scenes.warn_version_mismatch", True)

    @warn_version_mismatch.setter
    def warn_version_mismatch(self, value: bool) -> None:
        """Set whether to warn on version mismatch."""
        self.set("scenes.warn_version_mismatch", value)

    # Hardware connection settings (v2)
    @property
    def hardware_v2_host(self) -> str:
        """v2 hardware host (eyesy.local or IP)."""
        return self.get("hardware.v2.host", "eyesy.local")

    @hardware_v2_host.setter
    def hardware_v2_host(self, value: str) -> None:
        self.set("hardware.v2.host", value)

    @property
    def hardware_v2_username(self) -> str:
        """v2 hardware SSH username."""
        return self.get("hardware.v2.username", "music")

    @hardware_v2_username.setter
    def hardware_v2_username(self, value: str) -> None:
        self.set("hardware.v2.username", value)

    @property
    def hardware_v2_password(self) -> str:
        """v2 hardware SSH password."""
        return self.get("hardware.v2.password", "music")

    @hardware_v2_password.setter
    def hardware_v2_password(self, value: str) -> None:
        self.set("hardware.v2.password", value)

    # Hardware connection settings (v3)
    @property
    def hardware_v3_host(self) -> str:
        """v3 hardware host (eyesy.local or IP)."""
        return self.get("hardware.v3.host", "eyesy.local")

    @hardware_v3_host.setter
    def hardware_v3_host(self, value: str) -> None:
        self.set("hardware.v3.host", value)

    @property
    def hardware_v3_username(self) -> str:
        """v3 hardware SSH username."""
        return self.get("hardware.v3.username", "music")

    @hardware_v3_username.setter
    def hardware_v3_username(self, value: str) -> None:
        self.set("hardware.v3.username", value)

    @property
    def hardware_v3_password(self) -> str:
        """v3 hardware SSH password."""
        return self.get("hardware.v3.password", "music")

    @hardware_v3_password.setter
    def hardware_v3_password(self, value: str) -> None:
        self.set("hardware.v3.password", value)

    # Import settings
    @property
    def import_default_collection_name(self) -> str:
        """Default name for imported setlists."""
        return self.get("import.default_collection_name", "Imported from Hardware")

    @import_default_collection_name.setter
    def import_default_collection_name(self, value: str) -> None:
        self.set("import.default_collection_name", value)

    @property
    def import_auto_skip_identical(self) -> bool:
        """Whether to automatically skip modes that match local/official fingerprint."""
        return self.get("import.auto_skip_identical", True)

    @import_auto_skip_identical.setter
    def import_auto_skip_identical(self, value: bool) -> None:
        self.set("import.auto_skip_identical", value)

    @property
    def import_modified_to_custom(self) -> bool:
        """Whether to import modified versions to Custom/V2 instead of V2."""
        return self.get("import.modified_to_custom", True)

    @import_modified_to_custom.setter
    def import_modified_to_custom(self, value: bool) -> None:
        self.set("import.modified_to_custom", value)

    # First-run help overlay
    @property
    def help_shown_on_first_run(self) -> bool:
        """Whether the help overlay was shown on first launch."""
        return self.get("display.help_shown_on_first_run", False)

    @help_shown_on_first_run.setter
    def help_shown_on_first_run(self, value: bool) -> None:
        self.set("display.help_shown_on_first_run", value)

    # Video output settings
    @property
    def video_output_method(self) -> str:
        """Active video output method: 'disabled', 'syphon', 'ndi', or 'virtualcam'."""
        method = self.get("video.video_output_method", "disabled")
        # Migrate from old syphon_enabled boolean
        if method == "disabled" and self.get("video.syphon_enabled", False):
            return "syphon"
        return method

    @video_output_method.setter
    def video_output_method(self, value: str) -> None:
        self.set("video.video_output_method", value)
        # Clear old setting on migration
        self.set("video.syphon_enabled", False)

    @property
    def syphon_enabled(self) -> bool:
        """DEPRECATED: Use video_output_method instead. Kept for backward compat."""
        return self.video_output_method == "syphon"

    @syphon_enabled.setter
    def syphon_enabled(self, value: bool) -> None:
        """DEPRECATED: Use video_output_method instead."""
        self.video_output_method = "syphon" if value else "disabled"
