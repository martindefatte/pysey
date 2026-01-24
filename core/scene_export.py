"""Scene export/import functions for EYESY hardware compatibility.

Exports scene collections to:
- v2 format: Single Scenes.csv file
- v3 format: Folder structure with scene-NNNN/scene.json + scene.jpg

Imports scenes from:
- v2 format: Scenes.csv
- v3 format: Folder structure (official or converter output)
"""
import csv
import json
import shutil
from pathlib import Path
from typing import List, Optional

from ui.scene_manager import Scene, SceneCollection


def export_v2_csv(collection: SceneCollection, output_path: Path) -> bool:
    """Export a scene collection to v2 Scenes.csv format.

    Format (no header):
        Mode Name,Knob1,Knob2,Knob3,Knob4,Knob5,Persist

    Args:
        collection: The SceneCollection to export
        output_path: Path to write the Scenes.csv file

    Returns:
        True if successful, False otherwise
    """
    try:
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', newline='') as f:
            writer = csv.writer(f)
            for scene in collection.scenes:
                # Skip placeholder scenes (empty mode)
                if not scene.mode:
                    continue

                # v2 format: Mode,K1,K2,K3,K4,K5,Persist
                # Persist is "True" or "False" (scene.persist is bool)
                row = [
                    scene.mode,
                    scene.knob1,
                    scene.knob2,
                    scene.knob3,
                    scene.knob4,
                    scene.knob5,
                    str(scene.persist)  # "True" or "False"
                ]
                writer.writerow(row)

        print(f"Exported {len(collection.scenes)} scenes to {output_path}")
        return True

    except Exception as e:
        print(f"Error exporting v2 CSV: {e}")
        return False


def export_v3_folder(collection: SceneCollection, output_path: Path,
                     thumbnails_path: Optional[Path] = None) -> bool:
    """Export a scene collection to v3 folder format.

    Creates:
        output_path/
        ├── scene-0001/
        │   ├── scene.json
        │   └── scene.jpg (if thumbnail available)
        ├── scene-0002/
        │   └── ...

    Args:
        collection: The SceneCollection to export
        output_path: Directory to create the scene folders in
        thumbnails_path: Optional path to folder containing thumbnails
                        (named {scene_id}.jpg)

    Returns:
        True if successful, False otherwise
    """
    try:
        output_path.mkdir(parents=True, exist_ok=True)

        scene_num = 1
        for scene in collection.scenes:
            # Skip placeholder scenes
            if not scene.mode:
                continue

            # Create scene folder
            folder_name = f"scene-{scene_num:04d}"
            scene_folder = output_path / folder_name
            scene_folder.mkdir(exist_ok=True)

            # Write scene.json
            scene_json = {
                "mode": scene.mode,
                "knob1": scene.knob1,
                "knob2": scene.knob2,
                "knob3": scene.knob3,
                "knob4": scene.knob4,
                "knob5": scene.knob5,
                "auto_clear": not scene.persist,  # v3 uses auto_clear (inverted)
                "bg_palette": scene.bg_palette,
                "fg_palette": scene.fg_palette,
            }

            json_path = scene_folder / "scene.json"
            with open(json_path, 'w') as f:
                json.dump(scene_json, f, indent=4)

            # Copy thumbnail if available
            if thumbnails_path:
                thumb_src = thumbnails_path / f"{scene.id}.jpg"
                if thumb_src.exists():
                    thumb_dst = scene_folder / "scene.jpg"
                    shutil.copy2(thumb_src, thumb_dst)

            scene_num += 1

        print(f"Exported {scene_num - 1} scenes to {output_path}")
        return True

    except Exception as e:
        print(f"Error exporting v3 folder: {e}")
        import traceback
        traceback.print_exc()
        return False


def import_v2_csv(csv_path: Path, collection_name: str = "Imported") -> Optional[SceneCollection]:
    """Import scenes from a v2 Scenes.csv file.

    Expected format (no header):
        Mode Name,Knob1,Knob2,Knob3,Knob4,Knob5,Persist

    Args:
        csv_path: Path to the Scenes.csv file
        collection_name: Name for the imported collection

    Returns:
        SceneCollection with imported scenes, or None on error
    """
    try:
        if not csv_path.exists():
            print(f"CSV file not found: {csv_path}")
            return None

        scenes = []
        with open(csv_path, 'r', newline='') as f:
            reader = csv.reader(f)
            for row_num, row in enumerate(reader, 1):
                if len(row) < 7:
                    print(f"Skipping row {row_num}: not enough columns ({len(row)})")
                    continue

                try:
                    mode_name = row[0]
                    knob1 = float(row[1])
                    knob2 = float(row[2])
                    knob3 = float(row[3])
                    knob4 = float(row[4])
                    knob5 = float(row[5])
                    persist = row[6].lower() == 'true'

                    scene = Scene(
                        id=f"scene_{row_num:03d}",
                        mode=mode_name,
                        mode_path=f"V2/{mode_name}",  # Assume v2 path
                        knob1=knob1,
                        knob2=knob2,
                        knob3=knob3,
                        knob4=knob4,
                        knob5=knob5,
                        persist=persist,
                        bg_palette=0,
                        fg_palette=0,
                    )
                    scenes.append(scene)

                except (ValueError, IndexError) as e:
                    print(f"Skipping row {row_num}: parse error ({e})")
                    continue

        collection = SceneCollection(
            name=collection_name,
            os_version="v2",
            scenes=scenes
        )

        print(f"Imported {len(scenes)} scenes from {csv_path}")
        return collection

    except Exception as e:
        print(f"Error importing v2 CSV: {e}")
        import traceback
        traceback.print_exc()
        return None


def import_v3_folder(folder_path: Path, collection_name: str = "Imported") -> Optional[SceneCollection]:
    """Import scenes from a v3 folder structure.

    Handles both:
    - Native v3 format: scene-0001/, scene-0002/, etc.
    - Converter output: 1/, 2/, 3/, etc.

    Args:
        folder_path: Path to the Scenes folder
        collection_name: Name for the imported collection

    Returns:
        SceneCollection with imported scenes, or None on error
    """
    try:
        if not folder_path.exists():
            print(f"Folder not found: {folder_path}")
            return None

        scenes = []

        # Find all scene folders (sorted numerically)
        scene_folders = []
        for item in folder_path.iterdir():
            if not item.is_dir():
                continue
            # Check for scene.json
            if not (item / "scene.json").exists():
                continue

            # Extract number for sorting
            folder_name = item.name
            if folder_name.startswith("scene-"):
                # Native format: scene-0001
                try:
                    num = int(folder_name.replace("scene-", ""))
                    scene_folders.append((num, item))
                except ValueError:
                    continue
            else:
                # Converter format: 1, 2, 3, etc.
                try:
                    num = int(folder_name)
                    scene_folders.append((num, item))
                except ValueError:
                    continue

        # Sort by number
        scene_folders.sort(key=lambda x: x[0])

        for scene_num, folder in scene_folders:
            json_path = folder / "scene.json"
            try:
                with open(json_path, 'r') as f:
                    data = json.load(f)

                scene = Scene(
                    id=f"scene_{scene_num:03d}",
                    mode=data.get('mode', ''),
                    mode_path=f"V3/{data.get('mode', '')}",  # Assume v3 path
                    knob1=float(data.get('knob1', 0.5)),
                    knob2=float(data.get('knob2', 0.5)),
                    knob3=float(data.get('knob3', 0.5)),
                    knob4=float(data.get('knob4', 0.5)),
                    knob5=float(data.get('knob5', 0.5)),
                    persist=not data.get('auto_clear', True),  # Invert
                    bg_palette=int(data.get('bg_palette', 0)),
                    fg_palette=int(data.get('fg_palette', 0)),
                )
                scenes.append(scene)

            except (json.JSONDecodeError, KeyError, ValueError) as e:
                print(f"Skipping {folder.name}: parse error ({e})")
                continue

        collection = SceneCollection(
            name=collection_name,
            os_version="v3",
            scenes=scenes
        )

        print(f"Imported {len(scenes)} scenes from {folder_path}")
        return collection

    except Exception as e:
        print(f"Error importing v3 folder: {e}")
        import traceback
        traceback.print_exc()
        return None


def detect_scene_format(path: Path) -> Optional[str]:
    """Detect whether a path contains v2 or v3 scene format.

    Args:
        path: Path to check (file or folder)

    Returns:
        "v2" if Scenes.csv, "v3" if folder with scene.json, None if unknown
    """
    if path.is_file():
        if path.suffix.lower() == '.csv':
            return "v2"
    elif path.is_dir():
        # Check for scene folders
        for item in path.iterdir():
            if item.is_dir() and (item / "scene.json").exists():
                return "v3"
    return None
