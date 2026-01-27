"""Hardware import dialog for importing scenes and modes from EYESY hardware."""
import tempfile
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import List, Optional, Dict, Set, Callable

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QProgressBar, QLineEdit,
    QCheckBox, QFrame, QMessageBox, QStackedWidget, QWidget,
    QApplication
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor

from core.mode_registry import ModeRegistry
from core.scene_export import import_v2_csv, import_v3_folder
from core.palette_loader import (
    load_palettes, save_palettes, get_default_palettes,
    reconcile_palettes, CosineWavePalette
)
from ui.scene_manager import SceneManager, SceneCollection


class ModeStatus(Enum):
    """Status of a hardware mode compared to local/registry."""
    OFFICIAL = "official"       # Matches fingerprint of downloaded official mode
    MODIFIED = "modified"       # Same name as official, different fingerprint
    CUSTOM = "custom"           # Not found in registry at all
    CONFLICT = "conflict"       # Local Custom/V2 already has this name with different content
    IDENTICAL = "identical"     # Exactly matches local mode (same hash)


@dataclass
class HardwareMode:
    """Represents a mode on hardware with reconciliation status."""
    name: str
    content_hash: str
    status: ModeStatus
    status_detail: str  # Human-readable explanation
    selected: bool = True  # Whether user wants to import this mode
    local_path: Optional[str] = None  # If identical, where it exists locally


class HardwareScanner(QThread):
    """Background thread for scanning hardware modes and computing hashes."""

    progress = pyqtSignal(int, int, str)  # current, total, mode_name
    finished = pyqtSignal(list, object, list)  # List[HardwareMode], SceneCollection, hardware_palettes
    error = pyqtSignal(str)

    def __init__(self, connection, registry: ModeRegistry, modes_base_path: Path,
                 os_version: str = "v2"):
        super().__init__()
        self._connection = connection
        self._registry = registry
        self._modes_base_path = modes_base_path
        self._os_version = os_version
        self._os_folder = "V2" if os_version == "v2" else "V3"

    def run(self):
        try:
            # Download scenes (format depends on OS version)
            if self._os_version == "v2":
                # v2 uses Scenes.csv
                with tempfile.NamedTemporaryFile(suffix='.csv', delete=False) as tmp:
                    tmp_path = Path(tmp.name)

                if not self._connection.backup_scenes(tmp_path):
                    self.error.emit("Failed to download Scenes.csv from hardware.")
                    return

                # Parse CSV
                collection = import_v2_csv(tmp_path, "Imported from Hardware")
                tmp_path.unlink(missing_ok=True)

                if not collection:
                    self.error.emit("No scenes found in Scenes.csv.")
                    return
            else:
                # v3 uses Scenes folder structure
                import shutil
                tmp_dir = Path(tempfile.mkdtemp())
                tmp_path = tmp_dir / "Scenes"

                if not self._connection.backup_scenes(tmp_path):
                    self.error.emit("Failed to download Scenes folder from hardware.")
                    shutil.rmtree(tmp_dir, ignore_errors=True)
                    return

                # Parse folder structure
                collection = import_v3_folder(tmp_path, "Imported from Hardware")
                shutil.rmtree(tmp_dir, ignore_errors=True)

                if not collection:
                    self.error.emit("No scenes found in Scenes folder.")
                    return

            # List all modes on hardware
            hardware_modes = self._connection.list_modes()
            if not hardware_modes:
                self.error.emit("No modes found on hardware.")
                return

            # Get existing local modes (using correct folder for OS version)
            local_os_modes = self._get_local_modes(self._modes_base_path / self._os_folder)
            local_custom_modes = self._get_local_modes(self._modes_base_path / 'Custom' / self._os_folder)

            # Analyze each hardware mode
            results: List[HardwareMode] = []
            total = len(hardware_modes)

            for i, mode_name in enumerate(hardware_modes):
                self.progress.emit(i + 1, total, mode_name)

                # Get main.py content and compute hash
                content = self._connection.get_mode_main_py(mode_name)
                if content is None:
                    continue

                content_hash = ModeRegistry.compute_hash_from_content(content)

                # Determine status
                status, detail, local_path = self._determine_status(
                    mode_name, content_hash, local_os_modes, local_custom_modes
                )

                # Don't select identical or conflict modes by default
                selected = status not in (ModeStatus.IDENTICAL, ModeStatus.CONFLICT)

                results.append(HardwareMode(
                    name=mode_name,
                    content_hash=content_hash,
                    status=status,
                    status_detail=detail,
                    selected=selected,
                    local_path=local_path
                ))

            # Fetch hardware palettes (v3 only)
            hardware_palettes = []
            if self._os_version == "v3":
                try:
                    hardware_palettes = self._connection.get_palettes() or []
                except Exception as e:
                    print(f"Could not fetch hardware palettes: {e}")

            self.finished.emit(results, collection, hardware_palettes)

        except Exception as e:
            self.error.emit(f"Error scanning hardware: {e}")

    def _get_local_modes(self, path: Path) -> Dict[str, str]:
        """Get local modes with their content hashes."""
        modes = {}
        if path.exists():
            for item in path.iterdir():
                if item.is_dir():
                    main_py = item / 'main.py'
                    if main_py.exists():
                        modes[item.name] = ModeRegistry.compute_hash(main_py)
        return modes

    def _determine_status(
        self, name: str, hw_hash: str,
        local_os_modes: Dict[str, str], local_custom: Dict[str, str]
    ) -> tuple:
        """Determine the status of a hardware mode.

        Returns:
            Tuple of (status, detail, local_path)
        """
        os_label = self._os_folder  # "V2" or "V3"

        # Check if identical to local OS mode
        if name in local_os_modes:
            if local_os_modes[name] == hw_hash:
                return (ModeStatus.IDENTICAL, f"Identical to local {os_label} version", f"{os_label}/{name}")
            # Different hash - check if hardware version is a known variant
            known_entry = self._registry.is_known_hash(name, self._os_version, hw_hash)
            if known_entry:
                source_name = "C&G GitHub" if known_entry.source == "cg-github" else "Patchstorage"
                return (ModeStatus.CONFLICT, f"Local {os_label} differs from hardware ({source_name} version)", None)
            else:
                return (ModeStatus.CONFLICT, f"Local {os_label} version differs from hardware", None)

        # Check if identical to local Custom mode
        if name in local_custom:
            if local_custom[name] == hw_hash:
                return (ModeStatus.IDENTICAL, "Identical to local Custom version", f"Custom/{os_label}/{name}")
            # Conflict - local custom exists with different content
            return (ModeStatus.CONFLICT, "Local Custom version differs from hardware", None)

        # No local copy exists - check if hash matches ANY known version
        known_entry = self._registry.is_known_hash(name, self._os_version, hw_hash)
        if known_entry:
            source_name = "C&G GitHub" if known_entry.source == "cg-github" else "Patchstorage"
            return (ModeStatus.OFFICIAL, f"Matches {source_name} version", None)

        # Check if mode name exists in registry (but hash doesn't match any version)
        all_entries = self._registry.get_all_entries_for_mode(name, self._os_version)
        if all_entries:
            # Name is known but this is a different version
            sources = set(e.source for e in all_entries)
            if "cg-github" in sources:
                return (ModeStatus.MODIFIED, "Modified from C&G GitHub version", None)
            elif "patchstorage" in sources:
                return (ModeStatus.MODIFIED, "Modified from Patchstorage version", None)
            else:
                return (ModeStatus.MODIFIED, "Modified version of known mode", None)

        # Check registry for any mode with matching hash (different name, same content)
        hash_match = self._registry.find_by_hash(hw_hash, self._os_version)
        if hash_match:
            return (ModeStatus.IDENTICAL, f"Identical to {hash_match.name}", hash_match.local_path)

        # Completely new/custom mode
        return (ModeStatus.CUSTOM, "Custom mode (not in official sources)", None)


class ModeImporter(QThread):
    """Background thread for downloading and importing selected modes."""

    progress = pyqtSignal(int, int, str)  # current, total, mode_name
    finished = pyqtSignal(dict)  # Results dict
    error = pyqtSignal(str)

    def __init__(self, connection, modes: List[HardwareMode],
                 modes_base_path: Path, registry: ModeRegistry,
                 os_version: str = "v2"):
        super().__init__()
        self._connection = connection
        self._modes = modes
        self._modes_base_path = modes_base_path
        self._registry = registry
        self._os_version = os_version
        self._os_folder = "V2" if os_version == "v2" else "V3"

    def run(self):
        results = {
            'imported_custom': 0,
            'imported_official': 0,
            'skipped': 0,
            'failed': 0,
            'imported_modes': [],
            'os_folder': self._os_folder  # For summary display
        }

        selected = [m for m in self._modes if m.selected and m.status != ModeStatus.IDENTICAL]
        total = len(selected)

        for i, mode in enumerate(selected):
            self.progress.emit(i + 1, total, mode.name)

            try:
                # Determine target path (using correct folder for OS version)
                if mode.status in (ModeStatus.MODIFIED, ModeStatus.CUSTOM, ModeStatus.CONFLICT):
                    target_base = self._modes_base_path / 'Custom' / self._os_folder
                    target_path = f"Custom/{self._os_folder}/{mode.name}"
                else:
                    target_base = self._modes_base_path / self._os_folder
                    target_path = f"{self._os_folder}/{mode.name}"

                target_dir = target_base / mode.name

                # Skip if target already exists (for safety)
                if target_dir.exists():
                    results['skipped'] += 1
                    continue

                # Download mode folder
                target_base.mkdir(parents=True, exist_ok=True)
                if self._connection.backup_mode(mode.name, target_base):
                    # Register in registry
                    self._registry.register_mode(
                        name=mode.name,
                        source="hardware",
                        source_id=None,
                        os_version=self._os_version,
                        local_path=target_path,
                        content_hash=mode.content_hash
                    )

                    if mode.status in (ModeStatus.MODIFIED, ModeStatus.CUSTOM, ModeStatus.CONFLICT):
                        results['imported_custom'] += 1
                    else:
                        results['imported_official'] += 1
                    results['imported_modes'].append(mode.name)
                else:
                    results['failed'] += 1

            except Exception as e:
                print(f"Failed to import {mode.name}: {e}")
                results['failed'] += 1

        # Save registry
        self._registry.save()

        self.finished.emit(results)


class HardwareImportDialog(QDialog):
    """Multi-step wizard for importing scenes and modes from hardware."""

    import_complete = pyqtSignal()  # Emitted when import is done

    def __init__(self, connection, registry: ModeRegistry,
                 modes_base_path: Path, scene_manager: SceneManager,
                 settings, os_version: str = "v2", parent=None):
        super().__init__(parent)
        self._connection = connection
        self._registry = registry
        self._modes_base_path = modes_base_path
        self._scene_manager = scene_manager
        self._settings = settings
        self._os_version = os_version
        self._os_folder = "V2" if os_version == "v2" else "V3"

        self._hardware_modes: List[HardwareMode] = []
        self._collection: Optional[SceneCollection] = None
        self._scanner: Optional[HardwareScanner] = None
        self._importer: Optional[ModeImporter] = None
        self._hardware_palettes: List[dict] = []
        self._scene_palette_indices: Set[int] = set()

        os_label = "v2.3" if os_version == "v2" else "v3.1"
        self.setWindowTitle(f"Import from Hardware (OS {os_label})")
        self.setMinimumSize(600, 500)
        self.resize(700, 600)

        self._setup_ui()
        self._start_scan()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)

        # Stacked widget for wizard steps
        self._stack = QStackedWidget()
        layout.addWidget(self._stack, 1)

        # Step 1: Scanning
        self._setup_scan_page()

        # Step 2: Mode selection
        self._setup_selection_page()

        # Step 3: Collection name
        self._setup_name_page()

        # Step 4: Import progress
        self._setup_progress_page()

        # Step 5: Summary
        self._setup_summary_page()

    def _setup_scan_page(self):
        """Step 1: Scanning hardware."""
        page = QWidget()
        layout = QVBoxLayout(page)

        layout.addStretch()

        self._scan_label = QLabel("Scanning hardware...")
        self._scan_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._scan_label)

        self._scan_progress = QProgressBar()
        self._scan_progress.setTextVisible(True)
        self._scan_progress.setFormat("Scanning: %v/%m")
        layout.addWidget(self._scan_progress)

        self._scan_status = QLabel("")
        self._scan_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._scan_status.setStyleSheet("color: gray;")
        layout.addWidget(self._scan_status)

        layout.addStretch()

        # Cancel button
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        btn_layout.addWidget(cancel_btn)
        layout.addLayout(btn_layout)

        self._stack.addWidget(page)

    def _setup_selection_page(self):
        """Step 2: Mode selection with status badges."""
        page = QWidget()
        layout = QVBoxLayout(page)

        # Summary
        self._selection_summary = QLabel("")
        layout.addWidget(self._selection_summary)

        # Legend - using bright colors for dark background
        legend = QLabel(
            '<span style="color: #50fa7b;">● Official</span> &nbsp; '
            '<span style="color: #ffb86c;">● Modified</span> &nbsp; '
            '<span style="color: #8be9fd;">● Custom</span> &nbsp; '
            '<span style="color: #ff5555;">● Conflict</span> &nbsp; '
            '<span style="color: #6272a4;">● Identical (skip)</span>'
        )
        legend.setStyleSheet("font-size: 11px; margin-bottom: 5px;")
        layout.addWidget(legend)

        # Filter row
        filter_layout = QHBoxLayout()

        # Text filter
        filter_layout.addWidget(QLabel("Filter:"))
        self._filter_text = QLineEdit()
        self._filter_text.setPlaceholderText("Search by name...")
        self._filter_text.setClearButtonEnabled(True)
        self._filter_text.textChanged.connect(self._apply_filters)
        self._filter_text.setMaximumWidth(200)
        filter_layout.addWidget(self._filter_text)

        filter_layout.addSpacing(20)

        # Status filter checkboxes
        filter_layout.addWidget(QLabel("Show:"))

        self._filter_official = QCheckBox("Official")
        self._filter_official.setChecked(True)
        self._filter_official.stateChanged.connect(self._apply_filters)
        self._filter_official.setStyleSheet("color: #50fa7b;")
        filter_layout.addWidget(self._filter_official)

        self._filter_modified = QCheckBox("Modified")
        self._filter_modified.setChecked(True)
        self._filter_modified.stateChanged.connect(self._apply_filters)
        self._filter_modified.setStyleSheet("color: #ffb86c;")
        filter_layout.addWidget(self._filter_modified)

        self._filter_custom = QCheckBox("Custom")
        self._filter_custom.setChecked(True)
        self._filter_custom.stateChanged.connect(self._apply_filters)
        self._filter_custom.setStyleSheet("color: #8be9fd;")
        filter_layout.addWidget(self._filter_custom)

        self._filter_conflict = QCheckBox("Conflict")
        self._filter_conflict.setChecked(True)
        self._filter_conflict.stateChanged.connect(self._apply_filters)
        self._filter_conflict.setStyleSheet("color: #ff5555;")
        filter_layout.addWidget(self._filter_conflict)

        self._filter_identical = QCheckBox("Identical")
        self._filter_identical.setChecked(True)
        self._filter_identical.stateChanged.connect(self._apply_filters)
        self._filter_identical.setStyleSheet("color: #6272a4;")
        filter_layout.addWidget(self._filter_identical)

        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        # Mode list
        self._mode_list = QListWidget()
        self._mode_list.itemChanged.connect(self._on_mode_toggled)
        layout.addWidget(self._mode_list, 1)

        # Selection buttons
        btn_row = QHBoxLayout()
        select_all_btn = QPushButton("Select All")
        select_all_btn.clicked.connect(self._select_all)
        btn_row.addWidget(select_all_btn)

        select_none_btn = QPushButton("Select None")
        select_none_btn.clicked.connect(self._select_none)
        btn_row.addWidget(select_none_btn)

        select_custom_btn = QPushButton("Select Custom/Modified")
        select_custom_btn.clicked.connect(self._select_custom)
        btn_row.addWidget(select_custom_btn)

        btn_row.addStretch()
        layout.addLayout(btn_row)

        # Navigation buttons
        nav_row = QHBoxLayout()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        nav_row.addWidget(cancel_btn)

        nav_row.addStretch()

        self._next_btn = QPushButton("Next →")
        self._next_btn.clicked.connect(self._show_name_page)
        nav_row.addWidget(self._next_btn)

        layout.addLayout(nav_row)

        self._stack.addWidget(page)

    def _setup_name_page(self):
        """Step 3: Collection name input."""
        page = QWidget()
        layout = QVBoxLayout(page)

        layout.addStretch()

        label = QLabel("Enter a name for the imported scene collection:")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label)

        self._name_input = QLineEdit()
        self._name_input.setPlaceholderText("e.g., My Hardware Scenes")
        self._name_input.setMaximumWidth(400)
        self._name_input.setAlignment(Qt.AlignmentFlag.AlignCenter)

        name_layout = QHBoxLayout()
        name_layout.addStretch()
        name_layout.addWidget(self._name_input)
        name_layout.addStretch()
        layout.addLayout(name_layout)

        layout.addStretch()

        # Navigation
        nav_row = QHBoxLayout()
        back_btn = QPushButton("← Back")
        back_btn.clicked.connect(lambda: self._stack.setCurrentIndex(1))
        nav_row.addWidget(back_btn)

        nav_row.addStretch()

        import_btn = QPushButton("Import")
        import_btn.clicked.connect(self._start_import)
        nav_row.addWidget(import_btn)

        layout.addLayout(nav_row)

        self._stack.addWidget(page)

    def _setup_progress_page(self):
        """Step 4: Import progress."""
        page = QWidget()
        layout = QVBoxLayout(page)

        layout.addStretch()

        self._import_label = QLabel("Importing modes...")
        self._import_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._import_label)

        self._import_progress = QProgressBar()
        self._import_progress.setTextVisible(True)
        self._import_progress.setFormat("Importing: %v/%m")
        layout.addWidget(self._import_progress)

        self._import_status = QLabel("")
        self._import_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._import_status.setStyleSheet("color: gray;")
        layout.addWidget(self._import_status)

        layout.addStretch()

        self._stack.addWidget(page)

    def _setup_summary_page(self):
        """Step 5: Import summary."""
        page = QWidget()
        layout = QVBoxLayout(page)

        layout.addStretch()

        self._summary_label = QLabel("")
        self._summary_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._summary_label.setWordWrap(True)
        layout.addWidget(self._summary_label)

        layout.addStretch()

        # Done button
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        done_btn = QPushButton("Done")
        done_btn.clicked.connect(self.accept)
        btn_layout.addWidget(done_btn)
        layout.addLayout(btn_layout)

        self._stack.addWidget(page)

    def _start_scan(self):
        """Start scanning hardware."""
        self._scan_progress.setRange(0, 0)  # Indeterminate
        self._scan_status.setText("Connecting...")

        self._scanner = HardwareScanner(
            self._connection, self._registry, self._modes_base_path,
            os_version=self._os_version
        )
        self._scanner.progress.connect(self._on_scan_progress)
        self._scanner.finished.connect(self._on_scan_finished)
        self._scanner.error.connect(self._on_scan_error)
        self._scanner.start()

    def _on_scan_progress(self, current: int, total: int, mode_name: str):
        if self._scan_progress.maximum() != total:
            self._scan_progress.setRange(0, total)
        self._scan_progress.setValue(current)
        self._scan_status.setText(f"Scanning: {mode_name}")

    def _on_scan_finished(self, modes: List[HardwareMode], collection: SceneCollection,
                          hardware_palettes: list):
        self._hardware_modes = modes
        self._collection = collection
        self._hardware_palettes = hardware_palettes

        # Determine which palette indices are used by scenes (v3 only)
        self._scene_palette_indices = set()
        if self._os_version == "v3":
            for scene in collection.scenes:
                if hasattr(scene, 'fg_palette'):
                    self._scene_palette_indices.add(scene.fg_palette)
                if hasattr(scene, 'bg_palette'):
                    self._scene_palette_indices.add(scene.bg_palette)

        # Set default collection name
        self._name_input.setText(self._settings.import_default_collection_name)

        # Populate mode list
        self._populate_mode_list()

        # Update summary
        total = len(modes)
        identical = sum(1 for m in modes if m.status == ModeStatus.IDENTICAL)
        to_import = sum(1 for m in modes if m.selected)

        summary = f"Found {len(collection.scenes)} scenes using {total} modes. "
        summary += f"{identical} identical to local, {to_import} selected for import."

        # Add palette info for v3
        if self._os_version == "v3" and self._scene_palette_indices:
            custom_palettes = [i for i in self._scene_palette_indices if i >= 12]
            if custom_palettes:
                summary += f"\nScenes use {len(custom_palettes)} custom palette(s) (indices: {', '.join(map(str, sorted(custom_palettes)))})."

        self._selection_summary.setText(summary)

        # Go to selection page
        self._stack.setCurrentIndex(1)

    def _on_scan_error(self, error: str):
        QMessageBox.warning(self, "Scan Error", error)
        self.reject()

    def _populate_mode_list(self):
        """Populate the mode list with status badges."""
        self._mode_list.clear()

        for mode in self._hardware_modes:
            item = QListWidgetItem()
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked if mode.selected else Qt.CheckState.Unchecked)
            item.setData(Qt.ItemDataRole.UserRole, mode)

            # Color based on status - bright colors for dark background
            if mode.status == ModeStatus.OFFICIAL:
                color = "#50fa7b"  # Bright green
                badge = "Official"
            elif mode.status == ModeStatus.MODIFIED:
                color = "#ffb86c"  # Bright orange
                badge = "Modified"
            elif mode.status == ModeStatus.CUSTOM:
                color = "#8be9fd"  # Bright cyan
                badge = "Custom"
            elif mode.status == ModeStatus.CONFLICT:
                color = "#ff5555"  # Bright red
                badge = "Conflict"
            else:  # IDENTICAL
                color = "#6272a4"  # Muted purple-gray
                badge = "Identical"

            item.setText(f"{mode.name}  [{badge}]  - {mode.status_detail}")
            # Use status-specific colors
            item.setForeground(QColor(color))

            self._mode_list.addItem(item)

    def _on_mode_toggled(self, item: QListWidgetItem):
        mode = item.data(Qt.ItemDataRole.UserRole)
        mode.selected = item.checkState() == Qt.CheckState.Checked

    def _select_all(self):
        for i in range(self._mode_list.count()):
            item = self._mode_list.item(i)
            mode = item.data(Qt.ItemDataRole.UserRole)
            if mode.status != ModeStatus.IDENTICAL:
                item.setCheckState(Qt.CheckState.Checked)
                mode.selected = True

    def _select_none(self):
        for i in range(self._mode_list.count()):
            item = self._mode_list.item(i)
            mode = item.data(Qt.ItemDataRole.UserRole)
            item.setCheckState(Qt.CheckState.Unchecked)
            mode.selected = False

    def _select_custom(self):
        for i in range(self._mode_list.count()):
            item = self._mode_list.item(i)
            mode = item.data(Qt.ItemDataRole.UserRole)
            if mode.status in (ModeStatus.MODIFIED, ModeStatus.CUSTOM):
                item.setCheckState(Qt.CheckState.Checked)
                mode.selected = True
            else:
                item.setCheckState(Qt.CheckState.Unchecked)
                mode.selected = False

    def _apply_filters(self):
        """Filter the mode list based on text search and status checkboxes."""
        search_text = self._filter_text.text().lower().strip()

        # Get enabled statuses
        enabled_statuses = set()
        if self._filter_official.isChecked():
            enabled_statuses.add(ModeStatus.OFFICIAL)
        if self._filter_modified.isChecked():
            enabled_statuses.add(ModeStatus.MODIFIED)
        if self._filter_custom.isChecked():
            enabled_statuses.add(ModeStatus.CUSTOM)
        if self._filter_conflict.isChecked():
            enabled_statuses.add(ModeStatus.CONFLICT)
        if self._filter_identical.isChecked():
            enabled_statuses.add(ModeStatus.IDENTICAL)

        # Show/hide items based on filters
        for i in range(self._mode_list.count()):
            item = self._mode_list.item(i)
            mode = item.data(Qt.ItemDataRole.UserRole)

            # Check text filter
            text_match = not search_text or search_text in mode.name.lower()

            # Check status filter
            status_match = mode.status in enabled_statuses

            # Show item if both filters match
            item.setHidden(not (text_match and status_match))

    def _show_name_page(self):
        self._stack.setCurrentIndex(2)

    def _start_import(self):
        """Start importing selected modes."""
        name = self._name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Name Required", "Please enter a collection name.")
            return

        self._collection.name = name
        self._stack.setCurrentIndex(3)

        # Start import
        self._importer = ModeImporter(
            self._connection, self._hardware_modes,
            self._modes_base_path, self._registry,
            os_version=self._os_version
        )
        self._importer.progress.connect(self._on_import_progress)
        self._importer.finished.connect(self._on_import_finished)
        self._importer.error.connect(self._on_import_error)
        self._importer.start()

    def _on_import_progress(self, current: int, total: int, mode_name: str):
        if self._import_progress.maximum() != total:
            self._import_progress.setRange(0, total)
        self._import_progress.setValue(current)
        self._import_status.setText(f"Importing: {mode_name}")

    def _on_import_finished(self, results: dict):
        # Perform palette reconciliation for v3 imports
        palette_result = None
        if self._os_version == "v3" and self._hardware_palettes and self._scene_palette_indices:
            try:
                palette_result = self._reconcile_and_remap_palettes()
            except Exception as e:
                print(f"Warning: Palette reconciliation failed: {e}")
                import traceback
                traceback.print_exc()

        # Save scene collection (save() both adds to manager and persists to disk)
        self._scene_manager.save(self._collection)

        # Build summary
        summary_parts = [
            f"<h3>Import Complete!</h3>",
            f"<p><b>Collection:</b> {self._collection.name} ({len(self._collection.scenes)} scenes)</p>",
            f"<p><b>Modes imported:</b></p>",
            f"<ul>",
        ]

        os_folder = results.get('os_folder', self._os_folder)
        if results['imported_custom'] > 0:
            summary_parts.append(f"<li>{results['imported_custom']} to Custom/{os_folder} (modified/custom)</li>")
        if results['imported_official'] > 0:
            summary_parts.append(f"<li>{results['imported_official']} to {os_folder} (official)</li>")
        if results['skipped'] > 0:
            summary_parts.append(f"<li>{results['skipped']} skipped (already exist)</li>")
        if results['failed'] > 0:
            summary_parts.append(f"<li style='color: red;'>{results['failed']} failed</li>")

        identical = sum(1 for m in self._hardware_modes if m.status == ModeStatus.IDENTICAL)
        if identical > 0:
            summary_parts.append(f"<li style='color: gray;'>{identical} identical (not imported)</li>")

        summary_parts.append("</ul>")

        # Check for missing modes in scenes
        imported_names = set(results['imported_modes'])
        available_modes = self._get_all_available_modes()
        available_modes.update(imported_names)

        missing = set()
        for scene in self._collection.scenes:
            if scene.mode and scene.mode not in available_modes:
                missing.add(scene.mode)

        if missing:
            summary_parts.append("<p style='color: #ffa500;'><b>Missing modes:</b></p><ul>")
            for m in sorted(missing)[:5]:
                summary_parts.append(f"<li>{m}</li>")
            if len(missing) > 5:
                summary_parts.append(f"<li>...and {len(missing) - 5} more</li>")
            summary_parts.append("</ul>")
            summary_parts.append("<p><i>Download missing modes from GitHub or Patchstorage.</i></p>")

        # Add palette reconciliation results for v3
        if palette_result:
            summary_parts.append("<p><b>Palettes:</b></p><ul>")
            if palette_result.imported_count > 0:
                summary_parts.append(f"<li>{palette_result.imported_count} custom palette(s) imported</li>")
            if palette_result.skipped_count > 0:
                summary_parts.append(f"<li>{palette_result.skipped_count} identical palette(s) skipped</li>")
            if palette_result.remapped_count > 0:
                summary_parts.append(f"<li style='color: #ffa500;'>{palette_result.remapped_count} palette(s) remapped to avoid conflicts</li>")
            if palette_result.imported_count == 0 and palette_result.skipped_count == 0 and palette_result.remapped_count == 0:
                summary_parts.append("<li>No custom palettes in imported scenes</li>")
            summary_parts.append("</ul>")

        self._summary_label.setText("".join(summary_parts))
        self._stack.setCurrentIndex(4)
        self.import_complete.emit()

    def _on_import_error(self, error: str):
        QMessageBox.warning(self, "Import Error", error)
        self._stack.setCurrentIndex(1)  # Go back to selection

    def _get_all_available_modes(self) -> Set[str]:
        """Get all available mode names from OS folder and Custom folder."""
        available = set()
        search_paths = [
            self._modes_base_path / self._os_folder,
            self._modes_base_path / 'Custom' / self._os_folder
        ]
        for search_path in search_paths:
            if search_path.exists():
                for item in search_path.iterdir():
                    if item.is_dir() and (item / 'main.py').exists():
                        available.add(item.name)
        return available

    def _reconcile_and_remap_palettes(self):
        """Reconcile hardware palettes with local and remap scene indices.

        Returns:
            PaletteReconciliationResult or None if no reconciliation needed
        """
        # Load local palettes
        system_path = self._modes_base_path / "System"
        local_palettes = load_palettes(system_path)

        # Reconcile with hardware palettes
        result = reconcile_palettes(
            local_palettes,
            self._hardware_palettes,
            self._scene_palette_indices
        )

        # Remap scene palette indices
        if result.index_remap:
            for scene in self._collection.scenes:
                if hasattr(scene, 'fg_palette') and scene.fg_palette in result.index_remap:
                    old_fg = scene.fg_palette
                    scene.fg_palette = result.index_remap[scene.fg_palette]
                    if old_fg != scene.fg_palette:
                        print(f"Scene '{scene.id}': fg_palette remapped {old_fg} → {scene.fg_palette}")

                if hasattr(scene, 'bg_palette') and scene.bg_palette in result.index_remap:
                    old_bg = scene.bg_palette
                    scene.bg_palette = result.index_remap[scene.bg_palette]
                    if old_bg != scene.bg_palette:
                        print(f"Scene '{scene.id}': bg_palette remapped {old_bg} → {scene.bg_palette}")

        # Save merged palettes if any new ones were imported
        if result.imported_count > 0:
            if save_palettes(result.merged_palettes, system_path):
                print(f"Saved {len(result.merged_palettes)} palettes to {system_path / 'palettes.json'}")
            else:
                print("Warning: Failed to save merged palettes")

        return result
