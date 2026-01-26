"""Mode Registry - Tracks mode sources and content fingerprints.

Enables smart mode reconciliation during hardware import by tracking:
- Where each mode came from (cg-github, patchstorage, hardware, local, custom)
- Content fingerprint (SHA256 of main.py) for comparison
- Local path for quick lookup

Storage: ~/Library/Application Support/EYESY Emulator/mode_registry.json
"""
import hashlib
import json
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional


@dataclass
class ModeEntry:
    """Metadata for a tracked mode."""
    name: str                    # Mode folder name, e.g., "S - Circle Grid"
    source: str                  # "cg-github", "patchstorage", "hardware", "local", "custom"
    source_id: Optional[str]     # GitHub path, Patchstorage ID, or None
    os_version: str              # "v2" or "v3"
    content_hash: str            # SHA256 fingerprint of main.py
    local_path: str              # Relative path, e.g., "V2/S - Circle Grid"
    registered_at: str           # ISO timestamp

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> 'ModeEntry':
        """Create from dictionary (JSON deserialization)."""
        return cls(
            name=data['name'],
            source=data['source'],
            source_id=data.get('source_id'),
            os_version=data['os_version'],
            content_hash=data['content_hash'],
            local_path=data['local_path'],
            registered_at=data['registered_at']
        )


class ModeRegistry:
    """Central registry for tracking mode sources and fingerprints.

    The registry enables:
    - Detecting if a hardware mode matches an official version
    - Tracking which modes came from which source
    - Avoiding duplicate imports of identical modes

    Usage:
        registry = ModeRegistry()

        # Register a mode after downloading from GitHub
        registry.register_mode(
            name="S - Circle Grid",
            source="cg-github",
            source_id="S - Circle Grid",
            os_version="v2",
            local_path="V2/S - Circle Grid",
            main_py_path=Path("modes/V2/S - Circle Grid/main.py")
        )

        # Check if a hardware mode matches a known official mode
        entry = registry.get_mode("S - Circle Grid", "v2")
        if entry and entry.content_hash == hardware_hash:
            print("Mode is identical to official version")
    """

    # Default storage location
    DEFAULT_PATH = Path.home() / "Library/Application Support/EYESY Emulator/mode_registry.json"

    # Bundled official modes database (shipped with app)
    BUNDLED_DB_PATH = Path(__file__).parent.parent / "assets" / "official_modes_db.json"

    def __init__(self, registry_path: Optional[Path] = None):
        """Initialize the registry.

        Args:
            registry_path: Path to registry JSON file. Uses default if None.
        """
        self._path = registry_path or self.DEFAULT_PATH
        self._entries: Dict[str, ModeEntry] = {}  # key = "v2:mode_name_lower"
        self._last_sync: Optional[str] = None  # ISO timestamp of last official DB sync
        self._load()
        self._load_bundled_db()

    def _make_key(self, name: str, os_version: str, source: str = None) -> str:
        """Create a unique key for a mode entry.

        For entries with local_path (downloaded modes), key is just os_version:name.
        For reference-only entries (no local_path), key includes source to allow
        multiple versions of the same mode name from different sources.
        """
        if source and source in ('cg-github', 'patchstorage'):
            # Reference entries include source to allow multiple versions
            return f"{source}:{os_version}:{name.lower()}"
        # Local entries use simple key (one local copy per mode name)
        return f"{os_version}:{name.lower()}"

    def _load(self) -> None:
        """Load registry from disk."""
        if not self._path.exists():
            self._entries = {}
            self._last_sync = None
            return

        try:
            with open(self._path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            self._entries = {}
            for key, entry_data in data.get('entries', {}).items():
                try:
                    self._entries[key] = ModeEntry.from_dict(entry_data)
                except (KeyError, TypeError) as e:
                    print(f"Skipping invalid registry entry {key}: {e}")

            self._last_sync = data.get('last_sync')

            print(f"Loaded {len(self._entries)} entries from mode registry")

            # Migrate old "github" source to "cg-github"
            self._migrate_sources()

        except (json.JSONDecodeError, IOError) as e:
            print(f"Error loading mode registry: {e}")
            self._entries = {}
            self._last_sync = None

    def _migrate_sources(self) -> None:
        """Migrate old source names and key formats."""
        source_migrated = 0
        key_migrated = 0
        keys_to_delete = []
        entries_to_add = {}

        for key, entry in list(self._entries.items()):
            # Migrate "github" -> "cg-github"
            if entry.source == "github":
                entry = ModeEntry(
                    name=entry.name,
                    source="cg-github",
                    source_id=entry.source_id,
                    os_version=entry.os_version,
                    content_hash=entry.content_hash,
                    local_path=entry.local_path,
                    registered_at=entry.registered_at
                )
                self._entries[key] = entry
                source_migrated += 1

            # Migrate key format for reference-only entries (no local_path)
            # Old format: "v2:modename" -> New format: "source:v2:modename"
            if entry.local_path is None and entry.source in ('cg-github', 'patchstorage'):
                new_key = self._make_key(entry.name, entry.os_version, entry.source)
                if new_key != key:
                    keys_to_delete.append(key)
                    entries_to_add[new_key] = entry
                    key_migrated += 1

        # Apply key migrations
        for key in keys_to_delete:
            del self._entries[key]
        for key, entry in entries_to_add.items():
            if key not in self._entries:  # Don't overwrite if already exists
                self._entries[key] = entry

        if source_migrated > 0:
            print(f"Migrated {source_migrated} entries from 'github' to 'cg-github'")
        if key_migrated > 0:
            print(f"Migrated {key_migrated} entries to source-specific keys")
        if source_migrated > 0 or key_migrated > 0:
            self.save()

    def _load_bundled_db(self) -> None:
        """Load bundled official modes database.

        Adds official mode hashes from the bundled database. These entries
        have local_path=None (reference only, not downloaded).

        Only adds entries that don't already exist in the registry.
        """
        if not self.BUNDLED_DB_PATH.exists():
            return

        try:
            with open(self.BUNDLED_DB_PATH, 'r', encoding='utf-8') as f:
                data = json.load(f)

            added = 0
            for entry_data in data.get('modes', []):
                try:
                    name = entry_data['name']
                    os_version = entry_data['os_version']
                    source = entry_data.get('source', 'cg-github')

                    # Use source-specific key for reference entries
                    key = self._make_key(name, os_version, source)

                    # Only add if not already in registry
                    if key not in self._entries:
                        self._entries[key] = ModeEntry(
                            name=name,
                            source=source,
                            source_id=entry_data.get('source_id'),
                            os_version=os_version,
                            content_hash=entry_data['content_hash'],
                            local_path=None,  # Reference only
                            registered_at=entry_data.get('registered_at', datetime.now().isoformat())
                        )
                        added += 1
                except (KeyError, TypeError) as e:
                    print(f"Skipping invalid bundled entry: {e}")

            if added > 0:
                print(f"Loaded {added} official mode references from bundled database")

        except (json.JSONDecodeError, IOError) as e:
            print(f"Error loading bundled database: {e}")

    @property
    def last_sync(self) -> Optional[str]:
        """Get timestamp of last official database sync."""
        return self._last_sync

    def save(self) -> bool:
        """Save registry to disk.

        Returns:
            True if successful, False otherwise.
        """
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)

            data = {
                'version': 1,
                'last_sync': self._last_sync,
                'entries': {
                    key: entry.to_dict()
                    for key, entry in self._entries.items()
                }
            }

            with open(self._path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)

            return True

        except IOError as e:
            print(f"Error saving mode registry: {e}")
            return False

    @staticmethod
    def compute_hash(main_py_path: Path) -> str:
        """Compute SHA256 fingerprint of a mode's main.py file.

        Args:
            main_py_path: Path to main.py file.

        Returns:
            Hex string of SHA256 hash, or empty string on error.
        """
        try:
            content = main_py_path.read_bytes()
            return hashlib.sha256(content).hexdigest()
        except IOError as e:
            print(f"Error computing hash for {main_py_path}: {e}")
            return ""

    @staticmethod
    def compute_hash_from_content(content: bytes) -> str:
        """Compute SHA256 fingerprint from raw content.

        Args:
            content: Raw bytes content of main.py.

        Returns:
            Hex string of SHA256 hash.
        """
        return hashlib.sha256(content).hexdigest()

    def register_mode(
        self,
        name: str,
        source: str,
        os_version: str,
        local_path: str,
        main_py_path: Optional[Path] = None,
        content_hash: Optional[str] = None,
        source_id: Optional[str] = None
    ) -> Optional[ModeEntry]:
        """Register or update a mode in the registry.

        Must provide either main_py_path (to compute hash) or content_hash directly.

        Args:
            name: Mode folder name.
            source: Source identifier ("cg-github", "patchstorage", "hardware", "local", "custom").
            os_version: "v2" or "v3".
            local_path: Relative path from modes folder (e.g., "V2/S - Circle Grid").
            main_py_path: Path to main.py (for hash computation).
            content_hash: Pre-computed hash (if main_py_path not provided).
            source_id: Optional source-specific identifier.

        Returns:
            The created/updated ModeEntry, or None on error.
        """
        # Compute hash if not provided
        if content_hash is None:
            if main_py_path is None:
                print("register_mode requires either main_py_path or content_hash")
                return None
            content_hash = self.compute_hash(main_py_path)
            if not content_hash:
                return None

        entry = ModeEntry(
            name=name,
            source=source,
            source_id=source_id,
            os_version=os_version,
            content_hash=content_hash,
            local_path=local_path,
            registered_at=datetime.now().isoformat()
        )

        key = self._make_key(name, os_version)
        self._entries[key] = entry

        return entry

    def get_mode(self, name: str, os_version: str) -> Optional[ModeEntry]:
        """Get registry entry for a mode by name and OS version.

        Checks local entry first, then official sources. Returns the first match.

        Args:
            name: Mode folder name.
            os_version: "v2" or "v3".

        Returns:
            ModeEntry if found, None otherwise.
        """
        # Check local entry first
        local_key = self._make_key(name, os_version)
        entry = self._entries.get(local_key)
        if entry:
            return entry

        # Check source-specific keys
        for source in ('cg-github', 'patchstorage'):
            key = self._make_key(name, os_version, source)
            entry = self._entries.get(key)
            if entry:
                return entry

        return None

    def get_local_mode(self, name: str, os_version: str) -> Optional[ModeEntry]:
        """Get the local registry entry for a mode (not reference entries).

        Args:
            name: Mode folder name.
            os_version: "v2" or "v3".

        Returns:
            ModeEntry if found locally, None otherwise.
        """
        local_key = self._make_key(name, os_version)
        return self._entries.get(local_key)

    def remove_local_mode(self, name: str, os_version: str) -> bool:
        """Remove a local mode entry from the registry.

        Note: This only removes the local entry, not reference entries
        from cg-github or patchstorage sources.

        Args:
            name: Mode folder name.
            os_version: "v2" or "v3".

        Returns:
            True if removed, False if not found.
        """
        local_key = self._make_key(name, os_version)
        if local_key in self._entries:
            del self._entries[local_key]
            return True
        return False

    def get_all_entries_for_mode(self, name: str, os_version: str) -> List[ModeEntry]:
        """Get all registry entries for a mode name (local + all sources).

        Args:
            name: Mode folder name.
            os_version: "v2" or "v3".

        Returns:
            List of all matching ModeEntry objects.
        """
        entries = []

        # Check local entry
        local_key = self._make_key(name, os_version)
        entry = self._entries.get(local_key)
        if entry:
            entries.append(entry)

        # Check source-specific keys
        for source in ('cg-github', 'patchstorage'):
            key = self._make_key(name, os_version, source)
            entry = self._entries.get(key)
            if entry:
                entries.append(entry)

        return entries

    def find_by_hash(self, content_hash: str, os_version: str) -> Optional[ModeEntry]:
        """Find a mode entry by its content hash.

        Args:
            content_hash: SHA256 fingerprint to search for.
            os_version: "v2" or "v3".

        Returns:
            First matching ModeEntry, or None if not found.
        """
        for entry in self._entries.values():
            if entry.os_version == os_version and entry.content_hash == content_hash:
                return entry
        return None

    def find_by_source_id(self, source: str, source_id: str) -> Optional[ModeEntry]:
        """Find a mode entry by source and source_id.

        Args:
            source: Source identifier (e.g., "patchstorage", "cg-github").
            source_id: Source-specific identifier (e.g., Patchstorage patch ID).

        Returns:
            First matching ModeEntry, or None if not found.
        """
        # Use cached index for fast lookup
        if not hasattr(self, '_source_id_index'):
            self._rebuild_source_id_index()

        key = f"{source}:{source_id}"
        return self._source_id_index.get(key)

    def _rebuild_source_id_index(self) -> None:
        """Rebuild the source_id lookup index."""
        self._source_id_index = {}
        for entry in self._entries.values():
            if entry.source_id:
                key = f"{entry.source}:{entry.source_id}"
                self._source_id_index[key] = entry

    def is_official_source(self, name: str, os_version: str) -> bool:
        """Check if a mode is from an official source (GitHub or Patchstorage).

        Args:
            name: Mode folder name.
            os_version: "v2" or "v3".

        Returns:
            True if mode is registered with source "cg-github" or "patchstorage".
        """
        entry = self.get_mode(name, os_version)
        if entry is None:
            return False
        return entry.source in ("cg-github", "patchstorage")

    def is_known_hash(self, name: str, os_version: str, content_hash: str) -> Optional[ModeEntry]:
        """Check if a content hash matches any known version of a mode.

        Checks local copy, cg-github, and patchstorage versions.

        Args:
            name: Mode folder name.
            os_version: "v2" or "v3".
            content_hash: SHA256 fingerprint to check.

        Returns:
            Matching ModeEntry if hash matches any known version, None otherwise.
        """
        for entry in self.get_all_entries_for_mode(name, os_version):
            if entry.content_hash == content_hash:
                return entry
        return None

    def list_modes(self, os_version: Optional[str] = None, source: Optional[str] = None) -> List[ModeEntry]:
        """List modes in the registry with optional filtering.

        Args:
            os_version: Filter by OS version ("v2" or "v3"). None for all.
            source: Filter by source. None for all.

        Returns:
            List of matching ModeEntry objects.
        """
        results = []
        for entry in self._entries.values():
            if os_version and entry.os_version != os_version:
                continue
            if source and entry.source != source:
                continue
            results.append(entry)
        return results

    def remove_mode(self, name: str, os_version: str) -> bool:
        """Remove a mode from the registry.

        Args:
            name: Mode folder name.
            os_version: "v2" or "v3".

        Returns:
            True if removed, False if not found.
        """
        key = self._make_key(name, os_version)
        if key in self._entries:
            del self._entries[key]
            return True
        return False

    def clear(self) -> None:
        """Clear all entries from the registry."""
        self._entries = {}

    def sync_with_filesystem(self, modes_path: Path) -> tuple:
        """Scan filesystem and sync registry with actual mode files.

        This method:
        1. Registers any untracked local modes
        2. Removes registry entries for modes that no longer exist

        Scans V2/, Custom/V2/, V3/, Custom/V3/ folders.

        Args:
            modes_path: Base path to modes folder (contains V2/, V3/, Custom/).

        Returns:
            Tuple of (new_count, removed_count).
        """
        new_count = 0
        removed_count = 0

        # Define folders to scan with their properties
        scan_folders = [
            # (relative_path, os_version, source)
            ("V2", "v2", "local"),
            ("V3", "v3", "local"),
            ("Custom/V2", "v2", "custom"),
            ("Custom/V3", "v3", "custom"),
        ]

        # Build set of all existing mode paths
        existing_paths = set()
        for rel_path, os_version, source in scan_folders:
            folder = modes_path / rel_path
            if not folder.exists():
                continue

            for item in folder.iterdir():
                if not item.is_dir():
                    continue

                main_py = item / "main.py"
                if not main_py.exists():
                    continue

                mode_name = item.name
                local_path = f"{rel_path}/{mode_name}"
                existing_paths.add(local_path)

                # Check if already registered
                existing = self.get_mode(mode_name, os_version)
                if existing is not None:
                    # Already registered, skip
                    continue

                # Compute hash and register
                content_hash = self.compute_hash(main_py)
                if not content_hash:
                    continue

                self.register_mode(
                    name=mode_name,
                    source=source,
                    os_version=os_version,
                    local_path=local_path,
                    content_hash=content_hash,
                    source_id=None
                )
                new_count += 1

        # Remove entries for modes that no longer exist locally
        # Only remove if source is "local" or "custom" (not cg-github/patchstorage downloads)
        keys_to_remove = []
        for key, entry in self._entries.items():
            if entry.source in ("local", "custom"):
                if entry.local_path not in existing_paths:
                    keys_to_remove.append(key)

        for key in keys_to_remove:
            del self._entries[key]
            removed_count += 1

        # Save if any changes
        if new_count > 0 or removed_count > 0:
            self.save()
            if new_count > 0:
                print(f"Registered {new_count} new modes from filesystem")
            if removed_count > 0:
                print(f"Removed {removed_count} stale entries from registry")

        return (new_count, removed_count)

    # Source priority for official references (higher = more authoritative)
    SOURCE_PRIORITY = {
        'cg-github': 100,      # Official C&G GitHub - highest priority
        'patchstorage': 50,    # Community uploads
        'hardware': 25,        # Imported from device
        'local': 10,           # Local files
        'custom': 5,           # Custom folder
    }

    def add_official_reference(
        self,
        name: str,
        source: str,
        os_version: str,
        content_hash: str,
        source_id: Optional[str] = None
    ) -> bool:
        """Add an official mode reference (no local files).

        Used when syncing from GitHub/Patchstorage to add hash references
        for modes that aren't downloaded locally.

        Args:
            name: Mode folder name.
            source: Source identifier ("cg-github" or "patchstorage").
            os_version: "v2" or "v3".
            content_hash: SHA256 fingerprint.
            source_id: Optional source-specific identifier.

        Returns:
            True if newly added, False if entry already exists.
        """
        # Use source-specific key for reference entries
        key = self._make_key(name, os_version, source)
        existing = self._entries.get(key)

        # Don't add if entry already exists with same hash (already synced)
        if existing and existing.content_hash == content_hash:
            return False

        # Check if there's a local copy (different key structure)
        local_key = self._make_key(name, os_version)
        local_entry = self._entries.get(local_key)
        if local_entry and local_entry.local_path:
            # Local copy exists - still add reference but don't count as "new"
            # This allows hash comparison during import
            pass

        self._entries[key] = ModeEntry(
            name=name,
            source=source,
            source_id=source_id,
            os_version=os_version,
            content_hash=content_hash,
            local_path=None,
            registered_at=datetime.now().isoformat()
        )

        # Invalidate index so it gets rebuilt on next lookup
        if hasattr(self, '_source_id_index'):
            del self._source_id_index

        return True

    def update_last_sync(self) -> None:
        """Update the last sync timestamp to now and save."""
        self._last_sync = datetime.now().isoformat()
        self.save()

    def get_official_reference_count(self) -> dict:
        """Get count of official references (no local files) by source.

        Returns:
            Dict with counts, e.g., {"cg-github": 150, "patchstorage": 200}
        """
        counts = {"cg-github": 0, "patchstorage": 0}
        for entry in self._entries.values():
            if entry.local_path is None and entry.source in counts:
                counts[entry.source] += 1
        return counts

    def __len__(self) -> int:
        """Return number of entries in the registry."""
        return len(self._entries)

    def __contains__(self, key: tuple) -> bool:
        """Check if (name, os_version) tuple is in registry."""
        name, os_version = key
        return self._make_key(name, os_version) in self._entries
