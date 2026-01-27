"""Scene manager for organizing EYESY visual states for live performances.

A Scene stores the complete visual state: mode + knobs + persist + palette.
A SceneCollection is an ordered list of scenes (one per band/project).

This replaces the old setlist system which only stored mode names.
"""
import json
import os
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Scene:
    """A single scene entry with complete visual state."""
    id: str                          # Unique ID (e.g., "scene_001")
    mode: str                        # Mode folder name (e.g., "S - Circle Grid")
    mode_path: str                   # Relative path (e.g., "V3/S - Circle Grid")
    knob1: float = 0.5
    knob2: float = 0.5
    knob3: float = 0.5
    knob4: float = 0.5
    knob5: float = 0.5
    persist: bool = False            # True = trails on (auto_clear=False)
    bg_palette: int = 0              # v3 only, ignored for v2
    fg_palette: int = 0              # v3 only, ignored for v2
    notes: str = ""                  # User notes (optional)

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            'id': self.id,
            'mode': self.mode,
            'mode_path': self.mode_path,
            'knob1': self.knob1,
            'knob2': self.knob2,
            'knob3': self.knob3,
            'knob4': self.knob4,
            'knob5': self.knob5,
            'persist': self.persist,
            'bg_palette': self.bg_palette,
            'fg_palette': self.fg_palette,
            'notes': self.notes,
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'Scene':
        """Create from dictionary."""
        return cls(
            id=data.get('id', f"scene_{datetime.now().strftime('%Y%m%d%H%M%S')}"),
            mode=data.get('mode', ''),
            mode_path=data.get('mode_path', ''),
            knob1=float(data.get('knob1', 0.5)),
            knob2=float(data.get('knob2', 0.5)),
            knob3=float(data.get('knob3', 0.5)),
            knob4=float(data.get('knob4', 0.5)),
            knob5=float(data.get('knob5', 0.5)),
            persist=bool(data.get('persist', False)),
            bg_palette=int(data.get('bg_palette', 0)),
            fg_palette=int(data.get('fg_palette', 0)),
            notes=str(data.get('notes', '')),
        )

    @classmethod
    def from_current_state(cls, scene_id: str, mode_name: str, mode_path: str,
                           os_obj) -> 'Scene':
        """Create a scene from the current emulator state.

        Args:
            scene_id: Unique identifier for the scene
            mode_name: Current mode's display name
            mode_path: Current mode's relative path
            os_obj: The OS layer object (ETC or Eyesy) to read state from
        """
        return cls(
            id=scene_id,
            mode=mode_name,
            mode_path=mode_path,
            knob1=os_obj.knob1,
            knob2=os_obj.knob2,
            knob3=os_obj.knob3,
            knob4=os_obj.knob4,
            knob5=os_obj.knob5,
            persist=not os_obj.auto_clear,
            bg_palette=getattr(os_obj, 'bg_palette', 0),
            fg_palette=getattr(os_obj, 'fg_palette', 0),
            notes="",
        )


@dataclass
class SceneCollection:
    """A collection of scenes (one per band/project)."""
    name: str
    os_version: str                  # "v2" or "v3"
    scenes: List[Scene] = field(default_factory=list)
    pc_map: Dict[str, str] = field(default_factory=dict)  # MIDI PC mapping {"pgm_1": "scene_001", ...}

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        data = {
            'version': 3,  # v3 format adds pc_map support
            'name': self.name,
            'os_version': self.os_version,
            'scenes': [scene.to_dict() for scene in self.scenes],
        }
        if self.pc_map:  # Only include if non-empty
            data['pc_map'] = self.pc_map
        return data

    @classmethod
    def from_dict(cls, data: Dict) -> 'SceneCollection':
        """Create from dictionary. Handles v1 (old setlist), v2, and v3 formats."""
        version = data.get('version', 1)

        if version == 1:
            # Old setlist format: modes array with name/path only
            # Convert to scenes with default knob values
            scenes = []
            for i, mode_data in enumerate(data.get('modes', [])):
                scene = Scene(
                    id=f"scene_{i+1:03d}",
                    mode=mode_data.get('name', ''),
                    mode_path=mode_data.get('path', ''),
                    # All knobs default to 0.5
                )
                scenes.append(scene)
            return cls(
                name=data.get('name', 'Imported'),
                os_version=data.get('os_version', 'v3'),
                scenes=scenes,
            )
        else:
            # v2/v3 format: full scene data (v3 adds pc_map)
            scenes = [Scene.from_dict(s) for s in data.get('scenes', [])]
            pc_map = data.get('pc_map', {})
            return cls(
                name=data.get('name', 'Unnamed'),
                os_version=data.get('os_version', 'v3'),
                scenes=scenes,
                pc_map=pc_map,
            )

    def generate_scene_id(self) -> str:
        """Generate a unique scene ID for this collection."""
        existing_ids = {s.id for s in self.scenes}
        counter = len(self.scenes) + 1
        while True:
            new_id = f"scene_{counter:03d}"
            if new_id not in existing_ids:
                return new_id
            counter += 1

    # MIDI Program Change mapping methods

    def get_scene_for_pc(self, program_number: int) -> Optional[Scene]:
        """Get scene for a MIDI Program Change number.

        Args:
            program_number: MIDI PC number (0-127, 0-indexed from MIDI)

        Returns:
            Scene if mapped (explicit or implicit), None if out of range
        """
        # Convert 0-indexed PC to 1-indexed pgm_N key
        pgm_key = f"pgm_{program_number + 1}"

        # Check explicit mapping first
        if pgm_key in self.pc_map:
            scene_id = self.pc_map[pgm_key]
            for scene in self.scenes:
                if scene.id == scene_id:
                    return scene
            return None  # Mapped but scene not found

        # Fall back to implicit mapping (PC N -> Scene N+1)
        if 0 <= program_number < len(self.scenes):
            return self.scenes[program_number]

        return None

    def get_scene_index_for_pc(self, program_number: int) -> int:
        """Get scene index for a MIDI PC number.

        Returns:
            Scene index (0-based), or -1 if not mapped
        """
        pgm_key = f"pgm_{program_number + 1}"

        # Check explicit mapping
        if pgm_key in self.pc_map:
            scene_id = self.pc_map[pgm_key]
            for i, scene in enumerate(self.scenes):
                if scene.id == scene_id:
                    return i
            return -1

        # Implicit mapping
        if 0 <= program_number < len(self.scenes):
            return program_number

        return -1

    def set_pc_mapping(self, program_number: int, scene_id: Optional[str]) -> None:
        """Set or clear PC-to-scene mapping.

        Args:
            program_number: MIDI PC number (0-127)
            scene_id: Scene ID to map to, or None to remove mapping
        """
        pgm_key = f"pgm_{program_number + 1}"
        if scene_id is None:
            self.pc_map.pop(pgm_key, None)
        else:
            self.pc_map[pgm_key] = scene_id

    def get_pc_for_scene(self, scene_id: str) -> Optional[int]:
        """Get explicit PC number mapped to a scene.

        Returns:
            PC number (0-127) if explicitly mapped, None otherwise
        """
        for pgm_key, mapped_id in self.pc_map.items():
            if mapped_id == scene_id:
                try:
                    return int(pgm_key.replace("pgm_", "")) - 1
                except ValueError:
                    pass
        return None

    def clear_all_pc_mappings(self) -> None:
        """Remove all PC mappings."""
        self.pc_map.clear()


class SceneManager:
    """Manages scene collections storage and retrieval.

    Scene collections are stored in folders under modes/Scenes/:
        modes/Scenes/Band A/scenes.json
        modes/Scenes/Band A/scene_001.jpg
        modes/Scenes/Band B/scenes.json
    """

    def __init__(self, scenes_path: Path):
        self._path = scenes_path
        self._path.mkdir(parents=True, exist_ok=True)
        self._collections: Dict[str, SceneCollection] = {}
        self._active_collection: Optional[str] = None
        self._active_scene_index: int = -1
        self._load_all()

    def _load_all(self):
        """Load all scene collections from disk."""
        self._collections = {}

        # Each subdirectory is a collection
        for folder in self._path.iterdir():
            if not folder.is_dir():
                continue

            scenes_file = folder / "scenes.json"
            if not scenes_file.exists():
                continue

            try:
                data = json.loads(scenes_file.read_text())
                collection = SceneCollection.from_dict(data)
                # Use folder name as collection name (in case JSON name differs)
                collection.name = folder.name
                self._collections[collection.name] = collection
            except Exception as e:
                print(f"Error loading scene collection {folder}: {e}")

    def save(self, collection: SceneCollection):
        """Save a scene collection to disk."""
        folder_name = self._safe_filename(collection.name)
        folder_path = self._path / folder_name
        folder_path.mkdir(parents=True, exist_ok=True)

        scenes_file = folder_path / "scenes.json"
        scenes_file.write_text(json.dumps(collection.to_dict(), indent=2))
        self._collections[collection.name] = collection

    def delete(self, name: str) -> bool:
        """Delete a scene collection and all its files."""
        if name not in self._collections:
            return False

        folder_name = self._safe_filename(name)
        folder_path = self._path / folder_name

        if folder_path.exists():
            # Delete all files in the folder
            for file in folder_path.iterdir():
                file.unlink()
            folder_path.rmdir()

        del self._collections[name]

        if self._active_collection == name:
            self._active_collection = None
            self._active_scene_index = -1

        return True

    def rename(self, old_name: str, new_name: str) -> bool:
        """Rename a scene collection."""
        if old_name not in self._collections:
            return False
        if new_name in self._collections:
            return False

        collection = self._collections[old_name]

        # Rename folder
        old_folder = self._path / self._safe_filename(old_name)
        new_folder = self._path / self._safe_filename(new_name)

        if old_folder.exists():
            old_folder.rename(new_folder)

        # Update collection name and save
        collection.name = new_name
        del self._collections[old_name]
        self._collections[new_name] = collection

        # Update scenes.json with new name
        scenes_file = new_folder / "scenes.json"
        scenes_file.write_text(json.dumps(collection.to_dict(), indent=2))

        if self._active_collection == old_name:
            self._active_collection = new_name

        return True

    def get(self, name: str) -> Optional[SceneCollection]:
        """Get a collection by name."""
        return self._collections.get(name)

    def create(self, name: str, os_version: str) -> SceneCollection:
        """Create a new empty scene collection."""
        collection = SceneCollection(name=name, os_version=os_version)
        self.save(collection)
        return collection

    @property
    def all_collections(self) -> List[SceneCollection]:
        """Get all scene collections."""
        return list(self._collections.values())

    @property
    def active_collection(self) -> Optional[SceneCollection]:
        """Get the active collection."""
        if self._active_collection:
            return self._collections.get(self._active_collection)
        return None

    @property
    def active_collection_name(self) -> Optional[str]:
        """Get the active collection name."""
        return self._active_collection

    @property
    def active_scene_index(self) -> int:
        """Get the active scene index (-1 if none)."""
        return self._active_scene_index

    @property
    def active_scene(self) -> Optional[Scene]:
        """Get the currently active scene."""
        collection = self.active_collection
        if collection and 0 <= self._active_scene_index < len(collection.scenes):
            return collection.scenes[self._active_scene_index]
        return None

    def set_active(self, name: Optional[str], scene_index: int = 0):
        """Set the active collection and scene index."""
        if name is None:
            self._active_collection = None
            self._active_scene_index = -1
        elif name in self._collections:
            self._active_collection = name
            collection = self._collections[name]
            if collection.scenes:
                self._active_scene_index = max(0, min(scene_index, len(collection.scenes) - 1))
            else:
                self._active_scene_index = -1

    def set_active_scene_index(self, index: int):
        """Set the active scene index within the current collection."""
        collection = self.active_collection
        if collection and collection.scenes:
            self._active_scene_index = max(0, min(index, len(collection.scenes) - 1))

    def next_scene(self) -> Optional[Scene]:
        """Move to the next scene in the active collection. Wraps around."""
        collection = self.active_collection
        if not collection or not collection.scenes:
            return None

        self._active_scene_index = (self._active_scene_index + 1) % len(collection.scenes)
        return collection.scenes[self._active_scene_index]

    def prev_scene(self) -> Optional[Scene]:
        """Move to the previous scene in the active collection. Wraps around."""
        collection = self.active_collection
        if not collection or not collection.scenes:
            return None

        self._active_scene_index = (self._active_scene_index - 1) % len(collection.scenes)
        return collection.scenes[self._active_scene_index]

    def add_scene(self, collection_name: str, scene: Scene) -> bool:
        """Add a scene to a collection."""
        collection = self._collections.get(collection_name)
        if not collection:
            return False

        collection.scenes.append(scene)
        self.save(collection)
        return True

    def remove_scene(self, collection_name: str, scene_index: int) -> bool:
        """Remove a scene from a collection."""
        collection = self._collections.get(collection_name)
        if not collection or scene_index < 0 or scene_index >= len(collection.scenes):
            return False

        # Get scene ID to delete thumbnail
        scene = collection.scenes[scene_index]
        thumb_path = self.get_thumbnail_path(collection_name, scene.id)
        if thumb_path.exists():
            thumb_path.unlink()

        del collection.scenes[scene_index]
        self.save(collection)

        # Adjust active index if needed
        if self._active_collection == collection_name:
            if self._active_scene_index >= len(collection.scenes):
                self._active_scene_index = max(0, len(collection.scenes) - 1)
            if not collection.scenes:
                self._active_scene_index = -1

        return True

    def update_scene(self, collection_name: str, scene_index: int, scene: Scene) -> bool:
        """Update a scene in a collection."""
        collection = self._collections.get(collection_name)
        if not collection or scene_index < 0 or scene_index >= len(collection.scenes):
            return False

        collection.scenes[scene_index] = scene
        self.save(collection)
        return True

    def move_scene(self, collection_name: str, from_index: int, to_index: int) -> bool:
        """Move a scene within a collection."""
        collection = self._collections.get(collection_name)
        if not collection:
            return False
        if from_index < 0 or from_index >= len(collection.scenes):
            return False
        if to_index < 0 or to_index >= len(collection.scenes):
            return False

        scene = collection.scenes.pop(from_index)
        collection.scenes.insert(to_index, scene)
        self.save(collection)

        # Adjust active index if in this collection
        if self._active_collection == collection_name:
            if self._active_scene_index == from_index:
                self._active_scene_index = to_index
            elif from_index < self._active_scene_index <= to_index:
                self._active_scene_index -= 1
            elif to_index <= self._active_scene_index < from_index:
                self._active_scene_index += 1

        return True

    def get_thumbnail_path(self, collection_name: str, scene_id: str) -> Path:
        """Get the path for a scene's thumbnail image."""
        folder_name = self._safe_filename(collection_name)
        return self._path / folder_name / f"{scene_id}.jpg"

    def save_thumbnail(self, collection_name: str, scene_id: str,
                       pygame_surface) -> bool:
        """Save a thumbnail for a scene.

        Args:
            collection_name: Name of the collection
            scene_id: ID of the scene
            pygame_surface: The pygame surface to save (scaled to 320x180, 16:9)

        Returns:
            True if successful, False otherwise
        """
        import pygame

        try:
            # Scale to thumbnail size (320x180 = 16:9, matching emulator canvas)
            thumb = pygame.Surface((320, 180))
            pygame.transform.scale(pygame_surface, (320, 180), thumb)

            # Save as JPEG
            thumb_path = self.get_thumbnail_path(collection_name, scene_id)
            pygame.image.save(thumb, str(thumb_path))
            return True
        except Exception as e:
            print(f"Error saving thumbnail: {e}")
            return False

    def _safe_filename(self, name: str) -> str:
        """Convert collection name to safe folder name."""
        return "".join(c if c.isalnum() or c in " -_" else "_" for c in name)
