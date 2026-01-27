"""Palette Manager for EYESY v3.1 color palettes.

A dialog for viewing, adding, editing, and deleting color palettes.
Palettes 0-42 are built-in (from official C&G firmware) and cannot be modified.
Palettes 43+ are custom and can be renamed, edited, or deleted.
"""
import json
from pathlib import Path
from typing import Optional, List, Callable

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QLinearGradient, QFont
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QWidget, QFileDialog,
    QMessageBox, QInputDialog, QApplication
)

from core.palette_loader import (
    CosineWavePalette, cosine_color, load_palettes, save_palettes,
    get_default_palettes, BUILTIN_PALETTE_COUNT
)


class GradientSwatchWidget(QWidget):
    """Small widget that displays a color gradient swatch."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(120, 24)
        self._palette: Optional[CosineWavePalette] = None

    def set_palette(self, palette: CosineWavePalette):
        """Update the displayed palette."""
        self._palette = palette
        self.update()

    def paintEvent(self, event):
        """Draw the color gradient."""
        painter = QPainter(self)

        w = self.width()
        h = self.height()

        if not self._palette:
            painter.fillRect(self.rect(), QColor(50, 50, 50))
            return

        # Draw gradient by sampling palette at each pixel
        for x in range(w):
            t = x / w
            r, g, b = cosine_color(t, self._palette)
            painter.setPen(QColor(r, g, b))
            painter.drawLine(x, 0, x, h)


class PaletteListItem(QWidget):
    """Custom widget for palette list items with gradient swatch."""

    def __init__(self, index: int, palette: CosineWavePalette, is_builtin: bool, parent=None):
        super().__init__(parent)
        self.index = index
        self.palette = palette
        self.is_builtin = is_builtin

        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(12)

        # Index label
        index_label = QLabel(f"{index:2d}")
        index_label.setFixedWidth(24)
        index_label.setStyleSheet("font-family: monospace;")
        if is_builtin:
            index_label.setStyleSheet("font-family: monospace; color: #888;")
        layout.addWidget(index_label)

        # Gradient swatch
        self._swatch = GradientSwatchWidget()
        self._swatch.set_palette(palette)
        layout.addWidget(self._swatch)

        # Name label
        self._name_label = QLabel(palette.name)
        self._name_label.setMinimumWidth(150)
        if is_builtin:
            self._name_label.setStyleSheet("color: #888;")
        layout.addWidget(self._name_label, 1)

        # Built-in indicator
        if is_builtin:
            builtin_label = QLabel("(built-in)")
            builtin_label.setStyleSheet("color: #666; font-size: 11px;")
            layout.addWidget(builtin_label)

    def update_palette(self, palette: CosineWavePalette):
        """Update the displayed palette."""
        self.palette = palette
        self._name_label.setText(palette.name)
        self._swatch.set_palette(palette)


class PaletteManagerDialog(QDialog):
    """Dialog for managing EYESY v3.1 color palettes."""

    palettes_changed = pyqtSignal()  # Emitted when palettes are modified

    BUILTIN_COUNT = BUILTIN_PALETTE_COUNT  # From official C&G firmware

    def __init__(self, modes_path: Path, parent=None):
        super().__init__(parent)
        self._modes_path = modes_path
        self._system_path = modes_path / "System"
        self._palettes: List[CosineWavePalette] = []
        self._editor_callback: Optional[Callable] = None

        self.setWindowTitle("Palette Manager")
        self.setMinimumSize(500, 450)
        self.resize(550, 500)

        self._setup_ui()
        self._load_palettes()

    def set_editor_callback(self, callback: Callable):
        """Set callback to open palette editor.

        Callback signature: callback(palette: Optional[CosineWavePalette],
                                     on_save: Callable[[CosineWavePalette], None])
        """
        self._editor_callback = callback

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Header
        header = QLabel("Manage your color palettes. Built-in palettes (0-11) cannot be modified.")
        header.setWordWrap(True)
        header.setStyleSheet("color: #aaa; margin-bottom: 8px;")
        layout.addWidget(header)

        # Palette list
        self._list = QListWidget()
        self._list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self._list.itemSelectionChanged.connect(self._on_selection_changed)
        self._list.itemDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self._list, 1)

        # Action buttons row 1
        actions1 = QHBoxLayout()

        self._add_btn = QPushButton("Add")
        self._add_btn.setToolTip("Create a new custom palette")
        self._add_btn.clicked.connect(self._add_palette)
        actions1.addWidget(self._add_btn)

        self._edit_btn = QPushButton("Edit")
        self._edit_btn.setToolTip("Edit selected palette in the editor")
        self._edit_btn.clicked.connect(self._edit_palette)
        self._edit_btn.setEnabled(False)
        actions1.addWidget(self._edit_btn)

        self._rename_btn = QPushButton("Rename")
        self._rename_btn.setToolTip("Rename selected palette")
        self._rename_btn.clicked.connect(self._rename_palette)
        self._rename_btn.setEnabled(False)
        actions1.addWidget(self._rename_btn)

        self._delete_btn = QPushButton("Delete")
        self._delete_btn.setToolTip("Delete selected palette")
        self._delete_btn.clicked.connect(self._delete_palette)
        self._delete_btn.setEnabled(False)
        self._delete_btn.setStyleSheet(
            "QPushButton:enabled { background-color: #c0392b; color: white; border: none; padding: 5px 12px; border-radius: 4px; }"
            "QPushButton:enabled:hover { background-color: #e74c3c; }"
            "QPushButton:enabled:pressed { background-color: #a93226; }"
            "QPushButton:disabled { background-color: #555; color: #888; border: none; padding: 5px 12px; border-radius: 4px; }"
        )
        actions1.addWidget(self._delete_btn)

        actions1.addStretch()
        layout.addLayout(actions1)

        # Action buttons row 2 (Import/Export)
        actions2 = QHBoxLayout()

        import_btn = QPushButton("Import...")
        import_btn.setToolTip("Import palette from JSON file")
        import_btn.clicked.connect(self._import_palette)
        actions2.addWidget(import_btn)

        self._export_btn = QPushButton("Export...")
        self._export_btn.setToolTip("Export selected palette to JSON file")
        self._export_btn.clicked.connect(self._export_palette)
        self._export_btn.setEnabled(False)
        actions2.addWidget(self._export_btn)

        self._duplicate_btn = QPushButton("Duplicate")
        self._duplicate_btn.setToolTip("Create a copy of selected palette")
        self._duplicate_btn.clicked.connect(self._duplicate_palette)
        self._duplicate_btn.setEnabled(False)
        actions2.addWidget(self._duplicate_btn)

        actions2.addStretch()
        layout.addLayout(actions2)

        # Close button
        close_layout = QHBoxLayout()
        close_layout.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        close_layout.addWidget(close_btn)
        layout.addLayout(close_layout)

    def _load_palettes(self):
        """Load palettes from disk."""
        self._palettes = load_palettes(self._system_path)
        # Ensure we have at least the 12 built-ins
        if len(self._palettes) < self.BUILTIN_COUNT:
            self._palettes = get_default_palettes()
        self._populate_list()

    def _populate_list(self):
        """Populate the list widget with palettes."""
        self._list.clear()

        for i, palette in enumerate(self._palettes):
            is_builtin = i < self.BUILTIN_COUNT

            item = QListWidgetItem()
            widget = PaletteListItem(i, palette, is_builtin)
            item.setSizeHint(widget.sizeHint())
            item.setData(Qt.ItemDataRole.UserRole, i)

            self._list.addItem(item)
            self._list.setItemWidget(item, widget)

    def _on_selection_changed(self):
        """Handle selection change."""
        items = self._list.selectedItems()
        if not items:
            self._edit_btn.setEnabled(False)
            self._rename_btn.setEnabled(False)
            self._delete_btn.setEnabled(False)
            self._export_btn.setEnabled(False)
            self._duplicate_btn.setEnabled(False)
            return

        index = items[0].data(Qt.ItemDataRole.UserRole)
        is_custom = index >= self.BUILTIN_COUNT

        # Edit and Export work for any palette
        self._edit_btn.setEnabled(True)
        self._export_btn.setEnabled(True)
        self._duplicate_btn.setEnabled(True)

        # Rename and Delete only for custom palettes
        self._rename_btn.setEnabled(is_custom)
        self._delete_btn.setEnabled(is_custom)

    def _on_double_click(self, item: QListWidgetItem):
        """Handle double-click to edit."""
        self._edit_palette()

    def _get_selected_index(self) -> Optional[int]:
        """Get the selected palette index."""
        items = self._list.selectedItems()
        if not items:
            return None
        return items[0].data(Qt.ItemDataRole.UserRole)

    def _save_palettes(self):
        """Save palettes to disk and emit signal."""
        if save_palettes(self._palettes, self._system_path):
            self.palettes_changed.emit()
        else:
            QMessageBox.warning(self, "Error", "Failed to save palettes.")

    def _add_palette(self):
        """Add a new custom palette via the editor."""
        if not self._editor_callback:
            QMessageBox.warning(self, "Error", "Palette editor not available.")
            return

        def on_save(palette: CosineWavePalette):
            self._palettes.append(palette)
            self._save_palettes()
            self._populate_list()
            # Select the new palette
            self._list.setCurrentRow(len(self._palettes) - 1)

        self._editor_callback(None, on_save)

    def _edit_palette(self):
        """Edit the selected palette in the editor."""
        index = self._get_selected_index()
        if index is None:
            return

        if not self._editor_callback:
            QMessageBox.warning(self, "Error", "Palette editor not available.")
            return

        palette = self._palettes[index]
        is_builtin = index < self.BUILTIN_COUNT

        def on_save(new_palette: CosineWavePalette):
            if is_builtin:
                # For built-in palettes, add as new custom palette
                self._palettes.append(new_palette)
                self._save_palettes()
                self._populate_list()
                self._list.setCurrentRow(len(self._palettes) - 1)
            else:
                # Update existing custom palette
                self._palettes[index] = new_palette
                self._save_palettes()
                self._populate_list()
                self._list.setCurrentRow(index)

        self._editor_callback(palette, on_save)

    def _rename_palette(self):
        """Rename the selected custom palette."""
        index = self._get_selected_index()
        if index is None or index < self.BUILTIN_COUNT:
            return

        palette = self._palettes[index]
        new_name, ok = QInputDialog.getText(
            self, "Rename Palette",
            "Enter new name:",
            text=palette.name
        )

        if ok and new_name.strip():
            self._palettes[index] = CosineWavePalette(
                name=new_name.strip(),
                a=palette.a,
                b=palette.b,
                c=palette.c,
                d=palette.d
            )
            self._save_palettes()
            self._populate_list()
            self._list.setCurrentRow(index)

    def _delete_palette(self):
        """Delete the selected custom palette."""
        index = self._get_selected_index()
        if index is None or index < self.BUILTIN_COUNT:
            return

        palette = self._palettes[index]
        reply = QMessageBox.question(
            self, "Delete Palette",
            f"Delete palette '{palette.name}'?\n\n"
            "This cannot be undone.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            del self._palettes[index]
            self._save_palettes()
            self._populate_list()

    def _import_palette(self):
        """Import palette from a JSON file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Palette",
            "",
            "JSON Files (*.json);;All Files (*)"
        )

        if not file_path:
            return

        try:
            with open(file_path, "r") as f:
                data = json.load(f)

            # Handle both single palette and array format
            if isinstance(data, list):
                if len(data) == 0:
                    raise ValueError("Empty palette array")
                data = data[0]  # Take first palette

            palette = CosineWavePalette(
                name=data.get("name", "Imported"),
                a=tuple(data["a"]),
                b=tuple(data["b"]),
                c=tuple(data["c"]),
                d=tuple(data["d"])
            )

            self._palettes.append(palette)
            self._save_palettes()
            self._populate_list()
            self._list.setCurrentRow(len(self._palettes) - 1)

            QMessageBox.information(
                self, "Imported",
                f"Imported palette '{palette.name}' as palette #{len(self._palettes) - 1}."
            )

        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to import palette: {e}")

    def _export_palette(self):
        """Export the selected palette to a JSON file."""
        index = self._get_selected_index()
        if index is None:
            return

        palette = self._palettes[index]
        default_name = f"{palette.name.replace(' ', '_').lower()}.json"

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Palette",
            default_name,
            "JSON Files (*.json);;All Files (*)"
        )

        if not file_path:
            return

        try:
            data = {
                "name": palette.name,
                "a": list(palette.a),
                "b": list(palette.b),
                "c": list(palette.c),
                "d": list(palette.d)
            }

            with open(file_path, "w") as f:
                json.dump(data, f, indent=2)

            QMessageBox.information(self, "Exported", f"Palette exported to {file_path}")

        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to export palette: {e}")

    def _duplicate_palette(self):
        """Duplicate the selected palette as a new custom palette."""
        index = self._get_selected_index()
        if index is None:
            return

        palette = self._palettes[index]
        new_palette = CosineWavePalette(
            name=f"{palette.name} (copy)",
            a=palette.a,
            b=palette.b,
            c=palette.c,
            d=palette.d
        )

        self._palettes.append(new_palette)
        self._save_palettes()
        self._populate_list()
        self._list.setCurrentRow(len(self._palettes) - 1)
