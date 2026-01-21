"""Setlist manager for organizing EYESY modes for live performances."""
import json
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass, field, asdict

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QLineEdit, QInputDialog,
    QFrame, QMessageBox, QSplitter, QWidget, QGroupBox
)
from PyQt6.QtCore import Qt, pyqtSignal


@dataclass
class SetlistItem:
    """A mode entry in a setlist."""
    name: str
    path: str  # Relative path within modes folder


@dataclass
class Setlist:
    """A setlist containing an ordered list of modes."""
    name: str
    os_version: str  # "v2" or "v3"
    items: List[SetlistItem] = field(default_factory=list)

    def to_dict(self) -> Dict:
        """Convert to dictionary for JSON serialization."""
        return {
            'name': self.name,
            'os_version': self.os_version,
            'modes': [{'name': item.name, 'path': item.path} for item in self.items]
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'Setlist':
        """Create from dictionary."""
        items = [SetlistItem(name=m['name'], path=m['path']) for m in data.get('modes', [])]
        return cls(
            name=data['name'],
            os_version=data.get('os_version', 'v3'),
            items=items
        )


class SetlistManager:
    """Manages setlists storage and retrieval."""

    def __init__(self, setlists_path: Path):
        self._path = setlists_path
        self._path.mkdir(parents=True, exist_ok=True)
        self._setlists: Dict[str, Setlist] = {}
        self._active_setlist: Optional[str] = None
        self._load_all()

    def _load_all(self):
        """Load all setlists from disk."""
        self._setlists = {}
        for file in self._path.glob("*.json"):
            try:
                data = json.loads(file.read_text())
                setlist = Setlist.from_dict(data)
                self._setlists[setlist.name] = setlist
            except Exception as e:
                print(f"Error loading setlist {file}: {e}")

        # Create default setlist if none exist
        if not self._setlists:
            default = Setlist(name="Default", os_version="v3")
            self._setlists["Default"] = default
            self.save(default)

    def save(self, setlist: Setlist):
        """Save a setlist to disk."""
        filename = self._safe_filename(setlist.name)
        filepath = self._path / f"{filename}.json"
        filepath.write_text(json.dumps(setlist.to_dict(), indent=2))
        self._setlists[setlist.name] = setlist

    def delete(self, name: str) -> bool:
        """Delete a setlist."""
        if name not in self._setlists:
            return False
        if name == "Default":
            return False  # Can't delete default

        filename = self._safe_filename(name)
        filepath = self._path / f"{filename}.json"
        if filepath.exists():
            filepath.unlink()
        del self._setlists[name]

        if self._active_setlist == name:
            self._active_setlist = None

        return True

    def rename(self, old_name: str, new_name: str) -> bool:
        """Rename a setlist."""
        if old_name not in self._setlists:
            return False
        if new_name in self._setlists:
            return False

        setlist = self._setlists[old_name]

        # Delete old file
        old_filename = self._safe_filename(old_name)
        old_filepath = self._path / f"{old_filename}.json"
        if old_filepath.exists():
            old_filepath.unlink()

        # Update and save with new name
        setlist.name = new_name
        del self._setlists[old_name]
        self.save(setlist)

        if self._active_setlist == old_name:
            self._active_setlist = new_name

        return True

    def get(self, name: str) -> Optional[Setlist]:
        """Get a setlist by name."""
        return self._setlists.get(name)

    def create(self, name: str, os_version: str) -> Setlist:
        """Create a new setlist."""
        setlist = Setlist(name=name, os_version=os_version)
        self.save(setlist)
        return setlist

    @property
    def all_setlists(self) -> List[Setlist]:
        """Get all setlists."""
        return list(self._setlists.values())

    @property
    def active_setlist(self) -> Optional[Setlist]:
        """Get the active setlist."""
        if self._active_setlist:
            return self._setlists.get(self._active_setlist)
        return None

    def set_active(self, name: Optional[str]):
        """Set the active setlist."""
        if name is None or name in self._setlists:
            self._active_setlist = name

    def _safe_filename(self, name: str) -> str:
        """Convert setlist name to safe filename."""
        return "".join(c if c.isalnum() or c in " -_" else "_" for c in name)


class AddModesDialog(QDialog):
    """Dialog for adding modes to a setlist."""

    def __init__(self, available_modes: List, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Add Modes to Setlist")
        self.setMinimumSize(400, 500)

        self._modes = available_modes
        self._selected: List = []

        layout = QVBoxLayout(self)

        # Search
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Search:"))
        self._search = QLineEdit()
        self._search.setPlaceholderText("Filter modes...")
        self._search.textChanged.connect(self._filter)
        search_layout.addWidget(self._search)
        layout.addLayout(search_layout)

        # Mode list
        self._list = QListWidget()
        self._list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self._populate()
        layout.addWidget(self._list, 1)

        # Buttons
        button_layout = QHBoxLayout()
        add_btn = QPushButton("Add Selected")
        add_btn.clicked.connect(self._add_selected)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(add_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)

    def _populate(self):
        """Populate the list."""
        self._list.clear()
        search = self._search.text().lower()

        for mode in self._modes:
            if search and search not in mode.name.lower():
                continue
            item = QListWidgetItem(mode.name)
            item.setData(Qt.ItemDataRole.UserRole, mode)
            self._list.addItem(item)

    def _filter(self):
        """Filter the list."""
        self._populate()

    def _add_selected(self):
        """Add selected modes and close."""
        self._selected = []
        for item in self._list.selectedItems():
            mode = item.data(Qt.ItemDataRole.UserRole)
            self._selected.append(mode)
        self.accept()

    def get_selected(self) -> List:
        """Get selected modes."""
        return self._selected


class SetlistManagerDialog(QDialog):
    """Dialog for managing setlists."""

    setlist_changed = pyqtSignal()  # Emitted when setlists change
    active_setlist_changed = pyqtSignal(str)  # Emitted when active setlist changes

    def __init__(self, setlist_manager: SetlistManager, available_modes: List,
                 os_version: str, parent=None):
        super().__init__(parent)
        self._manager = setlist_manager
        self._available_modes = available_modes
        self._os_version = os_version
        self._current_setlist: Optional[Setlist] = None

        os_label = "V2.1" if os_version == 'v2' else "V3.1"
        self.setWindowTitle(f"Setlist Manager - EYESY OS {os_label}")
        self.setMinimumSize(700, 500)
        self.resize(800, 550)

        self._setup_ui()
        self._load_setlists()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)

        # Splitter for two panels
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left panel - Setlist list
        left_widget = QWidget()
        left_layout = QVBoxLayout(left_widget)
        left_layout.setContentsMargins(0, 0, 10, 0)

        left_label = QLabel("Setlists:")
        left_label.setStyleSheet("font-weight: bold;")
        left_layout.addWidget(left_label)

        self._setlist_list = QListWidget()
        self._setlist_list.currentItemChanged.connect(self._on_setlist_selected)
        left_layout.addWidget(self._setlist_list, 1)

        left_buttons = QHBoxLayout()
        new_btn = QPushButton("New")
        new_btn.clicked.connect(self._new_setlist)
        rename_btn = QPushButton("Rename")
        rename_btn.clicked.connect(self._rename_setlist)
        delete_btn = QPushButton("Delete")
        delete_btn.clicked.connect(self._delete_setlist)
        left_buttons.addWidget(new_btn)
        left_buttons.addWidget(rename_btn)
        left_buttons.addWidget(delete_btn)
        left_layout.addLayout(left_buttons)

        splitter.addWidget(left_widget)

        # Right panel - Modes in setlist
        right_widget = QWidget()
        right_layout = QVBoxLayout(right_widget)
        right_layout.setContentsMargins(10, 0, 0, 0)

        self._modes_label = QLabel("Modes in setlist:")
        self._modes_label.setStyleSheet("font-weight: bold;")
        right_layout.addWidget(self._modes_label)

        self._modes_list = QListWidget()
        self._modes_list.setDragDropMode(QListWidget.DragDropMode.InternalMove)
        self._modes_list.model().rowsMoved.connect(self._on_modes_reordered)
        right_layout.addWidget(self._modes_list, 1)

        right_buttons = QHBoxLayout()
        add_btn = QPushButton("Add...")
        add_btn.clicked.connect(self._add_modes)
        remove_btn = QPushButton("Remove")
        remove_btn.clicked.connect(self._remove_mode)
        up_btn = QPushButton("Move Up")
        up_btn.clicked.connect(self._move_up)
        down_btn = QPushButton("Move Down")
        down_btn.clicked.connect(self._move_down)
        right_buttons.addWidget(add_btn)
        right_buttons.addWidget(remove_btn)
        right_buttons.addStretch()
        right_buttons.addWidget(up_btn)
        right_buttons.addWidget(down_btn)
        right_layout.addLayout(right_buttons)

        splitter.addWidget(right_widget)

        # Set splitter proportions
        splitter.setSizes([250, 450])
        layout.addWidget(splitter, 1)

        # Bottom buttons
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        layout.addWidget(separator)

        bottom_layout = QHBoxLayout()
        self._active_label = QLabel("Active: None")
        bottom_layout.addWidget(self._active_label)
        bottom_layout.addStretch()

        set_active_btn = QPushButton("Set as Active")
        set_active_btn.clicked.connect(self._set_active)
        clear_active_btn = QPushButton("Clear Active")
        clear_active_btn.clicked.connect(self._clear_active)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)

        bottom_layout.addWidget(set_active_btn)
        bottom_layout.addWidget(clear_active_btn)
        bottom_layout.addWidget(close_btn)
        layout.addLayout(bottom_layout)

    def _load_setlists(self):
        """Load setlists into the list."""
        self._setlist_list.clear()

        active = self._manager.active_setlist
        for setlist in self._manager.all_setlists:
            # Only show setlists for current OS version
            if setlist.os_version != self._os_version:
                continue

            item = QListWidgetItem(setlist.name)
            item.setData(Qt.ItemDataRole.UserRole, setlist)

            # Mark active setlist
            if active and setlist.name == active.name:
                item.setText(f"● {setlist.name}")

            self._setlist_list.addItem(item)

        self._update_active_label()

    def _on_setlist_selected(self, current, previous):
        """Handle setlist selection."""
        if current:
            self._current_setlist = current.data(Qt.ItemDataRole.UserRole)
            self._modes_label.setText(f"Modes in \"{self._current_setlist.name}\":")
            self._load_modes()
        else:
            self._current_setlist = None
            self._modes_label.setText("Modes in setlist:")
            self._modes_list.clear()

    def _load_modes(self):
        """Load modes for current setlist."""
        self._modes_list.clear()
        if not self._current_setlist:
            return

        for i, item in enumerate(self._current_setlist.items):
            list_item = QListWidgetItem(f"{i + 1}. {item.name}")
            list_item.setData(Qt.ItemDataRole.UserRole, item)
            self._modes_list.addItem(list_item)

    def _new_setlist(self):
        """Create new setlist."""
        name, ok = QInputDialog.getText(self, "New Setlist", "Setlist name:")
        if ok and name.strip():
            name = name.strip()
            if self._manager.get(name):
                QMessageBox.warning(self, "Error", f"Setlist '{name}' already exists.")
                return
            self._manager.create(name, self._os_version)
            self._load_setlists()
            self.setlist_changed.emit()

    def _rename_setlist(self):
        """Rename selected setlist."""
        if not self._current_setlist:
            return
        if self._current_setlist.name == "Default":
            QMessageBox.warning(self, "Error", "Cannot rename the Default setlist.")
            return

        name, ok = QInputDialog.getText(
            self, "Rename Setlist", "New name:",
            text=self._current_setlist.name
        )
        if ok and name.strip():
            name = name.strip()
            if self._manager.rename(self._current_setlist.name, name):
                self._load_setlists()
                self.setlist_changed.emit()

    def _delete_setlist(self):
        """Delete selected setlist."""
        if not self._current_setlist:
            return
        if self._current_setlist.name == "Default":
            QMessageBox.warning(self, "Error", "Cannot delete the Default setlist.")
            return

        reply = QMessageBox.question(
            self, "Delete Setlist",
            f"Delete setlist '{self._current_setlist.name}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._manager.delete(self._current_setlist.name)
            self._load_setlists()
            self.setlist_changed.emit()

    def _add_modes(self):
        """Add modes to current setlist."""
        if not self._current_setlist:
            return

        dialog = AddModesDialog(self._available_modes, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            for mode in dialog.get_selected():
                # Determine path based on mode location
                mode_path = str(mode.path.parent.relative_to(
                    Path(self._available_modes[0].path).parent.parent.parent
                )) if self._available_modes else mode.name

                item = SetlistItem(name=mode.name, path=mode_path)
                self._current_setlist.items.append(item)

            self._manager.save(self._current_setlist)
            self._load_modes()
            self.setlist_changed.emit()

    def _remove_mode(self):
        """Remove selected mode from setlist."""
        if not self._current_setlist:
            return

        row = self._modes_list.currentRow()
        if row >= 0:
            del self._current_setlist.items[row]
            self._manager.save(self._current_setlist)
            self._load_modes()
            self.setlist_changed.emit()

    def _move_up(self):
        """Move selected mode up."""
        if not self._current_setlist:
            return

        row = self._modes_list.currentRow()
        if row > 0:
            items = self._current_setlist.items
            items[row], items[row - 1] = items[row - 1], items[row]
            self._manager.save(self._current_setlist)
            self._load_modes()
            self._modes_list.setCurrentRow(row - 1)
            self.setlist_changed.emit()

    def _move_down(self):
        """Move selected mode down."""
        if not self._current_setlist:
            return

        row = self._modes_list.currentRow()
        if row >= 0 and row < len(self._current_setlist.items) - 1:
            items = self._current_setlist.items
            items[row], items[row + 1] = items[row + 1], items[row]
            self._manager.save(self._current_setlist)
            self._load_modes()
            self._modes_list.setCurrentRow(row + 1)
            self.setlist_changed.emit()

    def _on_modes_reordered(self):
        """Handle drag-drop reordering."""
        if not self._current_setlist:
            return

        # Rebuild items list from UI order
        new_items = []
        for i in range(self._modes_list.count()):
            item = self._modes_list.item(i)
            setlist_item = item.data(Qt.ItemDataRole.UserRole)
            new_items.append(setlist_item)

        self._current_setlist.items = new_items
        self._manager.save(self._current_setlist)
        self._load_modes()
        self.setlist_changed.emit()

    def _set_active(self):
        """Set current setlist as active."""
        if self._current_setlist:
            self._manager.set_active(self._current_setlist.name)
            self._load_setlists()
            self.active_setlist_changed.emit(self._current_setlist.name)

    def _clear_active(self):
        """Clear active setlist."""
        self._manager.set_active(None)
        self._load_setlists()
        self.active_setlist_changed.emit("")

    def _update_active_label(self):
        """Update the active setlist label."""
        active = self._manager.active_setlist
        if active:
            self._active_label.setText(f"Active: {active.name} ({len(active.items)} modes)")
        else:
            self._active_label.setText("Active: None (showing all modes)")
