"""Palette Editor for EYESY v3.1 cosine wave palettes.

A visual tool for creating and editing color palettes using the same
cosine wave formula as the C&G palette picker tool.

Formula: color[i] = a[i] + b[i] * cos(2*pi * (c[i] * t + d[i]))
"""
import json
import math
import random
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen, QBrush, QLinearGradient, QFont
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QSlider, QLineEdit, QPushButton, QWidget,
    QGroupBox, QFileDialog, QApplication, QMessageBox
)

from core.palette_loader import CosineWavePalette, cosine_color, load_palettes, save_palettes


class CosineWaveWidget(QWidget):
    """Widget that displays the RGB cosine wave curves."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(400, 150)
        self._palette = None

    def set_palette(self, palette: CosineWavePalette):
        """Update the displayed palette."""
        self._palette = palette
        self.update()

    def paintEvent(self, event):
        """Draw the RGB cosine wave curves."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Background
        painter.fillRect(self.rect(), QColor(30, 30, 30))

        # Draw grid
        pen = QPen(QColor(60, 60, 60))
        painter.setPen(pen)

        w = self.width()
        h = self.height()

        # Horizontal lines at 0, 0.5, 1.0
        for y_val in [0.0, 0.5, 1.0]:
            y = int(h - y_val * h)
            painter.drawLine(0, y, w, y)

        # Vertical lines
        for x_val in [0.0, 0.25, 0.5, 0.75, 1.0]:
            x = int(x_val * w)
            painter.drawLine(x, 0, x, h)

        if not self._palette:
            return

        # Draw each channel's cosine curve
        channels = [
            (self._palette.a[0], self._palette.b[0], self._palette.c[0], self._palette.d[0], QColor(255, 80, 80)),  # R
            (self._palette.a[1], self._palette.b[1], self._palette.c[1], self._palette.d[1], QColor(80, 255, 80)),  # G
            (self._palette.a[2], self._palette.b[2], self._palette.c[2], self._palette.d[2], QColor(80, 80, 255)),  # B
        ]

        two_pi = 2.0 * math.pi

        for a, b, c, d, color in channels:
            pen = QPen(color, 2)
            painter.setPen(pen)

            prev_x, prev_y = None, None

            for i in range(w):
                t = i / w
                val = a + b * math.cos(two_pi * (c * t + d))
                val = max(0.0, min(1.0, val))  # Clamp

                x = i
                y = int(h - val * h)

                if prev_x is not None:
                    painter.drawLine(prev_x, prev_y, x, y)

                prev_x, prev_y = x, y


class GradientPreviewWidget(QWidget):
    """Widget that displays the color gradient preview."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(400, 40)
        self.setMaximumHeight(50)
        self._palette = None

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
            painter.fillRect(self.rect(), QColor(30, 30, 30))
            return

        # Draw gradient by sampling palette at each pixel
        for x in range(w):
            t = x / w
            r, g, b = cosine_color(t, self._palette)
            painter.setPen(QColor(r, g, b))
            painter.drawLine(x, 0, x, h)


class ChannelSliders(QWidget):
    """Widget with sliders for one color channel (R, G, or B)."""

    valueChanged = pyqtSignal()

    def __init__(self, channel_name: str, color: QColor, parent=None):
        super().__init__(parent)
        self._channel_name = channel_name
        self._color = color

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        # Channel label
        label = QLabel(channel_name)
        label.setStyleSheet(f"color: {color.name()}; font-weight: bold; min-width: 20px;")
        layout.addWidget(label)

        # Parameter sliders: a (offset), b (amplitude), c (frequency), d (phase)
        self._sliders = {}

        params = [
            ("a", "Offset", -0.5, 1.5, 0.5),
            ("b", "Amp", -1.0, 1.0, 0.5),
            ("c", "Freq", 0.0, 4.0, 1.0),
            ("d", "Phase", -1.0, 1.0, 0.0),
        ]

        for param, tooltip, min_val, max_val, default in params:
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setMinimum(int(min_val * 100))
            slider.setMaximum(int(max_val * 100))
            slider.setValue(int(default * 100))
            slider.setMinimumWidth(80)
            slider.setToolTip(f"{tooltip} ({min_val:.1f} to {max_val:.1f})")
            slider.valueChanged.connect(self._on_value_changed)

            value_label = QLabel(f"{default:.2f}")
            value_label.setMinimumWidth(40)
            value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

            self._sliders[param] = (slider, value_label)

            layout.addWidget(slider)
            layout.addWidget(value_label)

    def _on_value_changed(self):
        """Handle slider value change."""
        # Update labels
        for param, (slider, label) in self._sliders.items():
            val = slider.value() / 100.0
            label.setText(f"{val:.2f}")
        self.valueChanged.emit()

    def get_values(self) -> tuple:
        """Get current (a, b, c, d) values."""
        return tuple(slider.value() / 100.0 for slider, _ in self._sliders.values())

    def set_values(self, a: float, b: float, c: float, d: float):
        """Set (a, b, c, d) values."""
        values = [a, b, c, d]
        for i, (param, (slider, label)) in enumerate(self._sliders.items()):
            slider.blockSignals(True)
            slider.setValue(int(values[i] * 100))
            label.setText(f"{values[i]:.2f}")
            slider.blockSignals(False)


class PaletteEditorDialog(QDialog):
    """Dialog for creating and editing EYESY v3.1 color palettes."""

    def __init__(self, parent=None, initial_palette: Optional[CosineWavePalette] = None,
                 manager_mode: bool = False):
        """Initialize palette editor.

        Args:
            parent: Parent widget
            initial_palette: Palette to edit, or None for default
            manager_mode: If True, opened from Palette Manager (shows Save/Cancel).
                         If False, standalone mode (shows Add to Collection/Close).
        """
        super().__init__(parent)
        self.setWindowTitle("Palette Editor")
        self.setMinimumSize(500, 450)

        # Store the result palette
        self._result_palette = None
        self._manager_mode = manager_mode

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Palette name
        name_layout = QHBoxLayout()
        name_layout.addWidget(QLabel("Name:"))
        self._name_edit = QLineEdit()
        self._name_edit.setPlaceholderText("My Palette")
        name_layout.addWidget(self._name_edit)
        layout.addLayout(name_layout)

        # Cosine wave visualization
        self._wave_widget = CosineWaveWidget()
        layout.addWidget(self._wave_widget)

        # Gradient preview
        self._gradient_widget = GradientPreviewWidget()
        layout.addWidget(self._gradient_widget)

        # Channel sliders
        sliders_group = QGroupBox("Parameters")
        sliders_layout = QVBoxLayout(sliders_group)
        sliders_layout.setSpacing(4)

        # Header row
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.addWidget(QLabel(""))  # Channel placeholder
        header_layout.addStretch()
        for label in ["Offset (a)", "Amplitude (b)", "Frequency (c)", "Phase (d)"]:
            lbl = QLabel(label)
            lbl.setStyleSheet("color: #888; font-size: 10px;")
            lbl.setMinimumWidth(120)
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            header_layout.addWidget(lbl)
        sliders_layout.addLayout(header_layout)

        self._channel_widgets = {}
        for name, color in [("R", QColor(255, 80, 80)), ("G", QColor(80, 255, 80)), ("B", QColor(80, 80, 255))]:
            channel = ChannelSliders(name, color)
            channel.valueChanged.connect(self._update_preview)
            self._channel_widgets[name] = channel
            sliders_layout.addWidget(channel)

        layout.addWidget(sliders_group)

        # Action buttons
        buttons_layout = QHBoxLayout()

        randomize_btn = QPushButton("Randomize")
        randomize_btn.clicked.connect(self._randomize)
        buttons_layout.addWidget(randomize_btn)

        copy_json_btn = QPushButton("Copy JSON")
        copy_json_btn.clicked.connect(self._copy_json)
        buttons_layout.addWidget(copy_json_btn)

        buttons_layout.addStretch()

        import_btn = QPushButton("Import...")
        import_btn.setToolTip("Load a palette from a JSON file")
        import_btn.clicked.connect(self._load_from_file)
        buttons_layout.addWidget(import_btn)

        # "Add to Collection" only shown in standalone mode
        if not manager_mode:
            add_to_collection_btn = QPushButton("Add to Collection")
            add_to_collection_btn.setToolTip("Save this palette and add to the Color Palette menu")
            add_to_collection_btn.clicked.connect(self._add_to_collection)
            buttons_layout.addWidget(add_to_collection_btn)

        layout.addLayout(buttons_layout)

        # Dialog buttons - different based on mode
        dialog_buttons = QHBoxLayout()
        dialog_buttons.addStretch()

        if manager_mode:
            # Manager mode: Save and Cancel
            cancel_btn = QPushButton("Cancel")
            cancel_btn.clicked.connect(self.reject)
            dialog_buttons.addWidget(cancel_btn)

            save_btn = QPushButton("Save")
            save_btn.clicked.connect(self._apply_palette)
            save_btn.setDefault(True)
            dialog_buttons.addWidget(save_btn)
        else:
            # Standalone mode: just Close
            close_btn = QPushButton("Close")
            close_btn.clicked.connect(self.reject)
            dialog_buttons.addWidget(close_btn)

        layout.addLayout(dialog_buttons)

        # Initialize with palette
        if initial_palette:
            self._set_palette(initial_palette)
        else:
            # Default: rainbow
            self._set_palette(CosineWavePalette(
                name="Custom",
                a=(0.5, 0.5, 0.5),
                b=(0.5, 0.5, 0.5),
                c=(1.0, 1.0, 1.0),
                d=(0.0, 0.33, 0.67)
            ))

    def _set_palette(self, palette: CosineWavePalette):
        """Set the palette values in the editor."""
        self._name_edit.setText(palette.name)

        self._channel_widgets["R"].set_values(palette.a[0], palette.b[0], palette.c[0], palette.d[0])
        self._channel_widgets["G"].set_values(palette.a[1], palette.b[1], palette.c[1], palette.d[1])
        self._channel_widgets["B"].set_values(palette.a[2], palette.b[2], palette.c[2], palette.d[2])

        self._update_preview()

    def _get_current_palette(self) -> CosineWavePalette:
        """Build palette from current slider values."""
        r = self._channel_widgets["R"].get_values()
        g = self._channel_widgets["G"].get_values()
        b = self._channel_widgets["B"].get_values()

        return CosineWavePalette(
            name=self._name_edit.text() or "Custom",
            a=(r[0], g[0], b[0]),
            b=(r[1], g[1], b[1]),
            c=(r[2], g[2], b[2]),
            d=(r[3], g[3], b[3])
        )

    def _update_preview(self):
        """Update the wave and gradient previews."""
        palette = self._get_current_palette()
        self._wave_widget.set_palette(palette)
        self._gradient_widget.set_palette(palette)

    def _randomize(self):
        """Generate random palette parameters."""
        palette = CosineWavePalette(
            name="Random",
            a=(random.uniform(0.0, 1.0), random.uniform(0.0, 1.0), random.uniform(0.0, 1.0)),
            b=(random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5)),
            c=(random.uniform(0.5, 2.0), random.uniform(0.5, 2.0), random.uniform(0.5, 2.0)),
            d=(random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5))
        )
        self._set_palette(palette)

    def _copy_json(self):
        """Copy palette as JSON to clipboard."""
        palette = self._get_current_palette()
        data = {
            "name": palette.name,
            "a": list(palette.a),
            "b": list(palette.b),
            "c": list(palette.c),
            "d": list(palette.d)
        }
        json_str = json.dumps(data, indent=2)

        clipboard = QApplication.clipboard()
        clipboard.setText(json_str)

        QMessageBox.information(self, "Copied", "Palette JSON copied to clipboard.")

    def _load_from_file(self):
        """Load palette from JSON file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Load Palette",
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
                name=data.get("name", "Loaded"),
                a=tuple(data["a"]),
                b=tuple(data["b"]),
                c=tuple(data["c"]),
                d=tuple(data["d"])
            )
            self._set_palette(palette)

        except Exception as e:
            QMessageBox.warning(self, "Error", f"Failed to load palette: {e}")

    def _add_to_collection(self):
        """Add palette to the palette collection (palettes.json)."""
        # Get modes_path from app settings
        app = QApplication.instance()
        if not hasattr(app, 'settings'):
            QMessageBox.warning(
                self, "Error",
                "Cannot access settings. Please use the Palette Manager instead."
            )
            return

        modes_path = Path(app.settings.modes_path)
        system_path = modes_path / "System"

        # Load existing palettes
        palettes = load_palettes(system_path)

        # Add new palette
        new_palette = self._get_current_palette()
        palettes.append(new_palette)

        # Save
        if save_palettes(palettes, system_path):
            new_index = len(palettes) - 1

            # Refresh the main window's palette menus
            self._refresh_main_window_palettes()

            QMessageBox.information(
                self, "Added to Collection",
                f"Palette '{new_palette.name}' added as palette #{new_index}.\n\n"
                "Select it from View > Color Palette > Foreground Palette to use it."
            )
        else:
            QMessageBox.warning(self, "Error", "Failed to save palette to collection.")

    def _refresh_main_window_palettes(self):
        """Find main window and refresh palette menus."""
        # Find main window via QApplication
        app = QApplication.instance()
        if app is None:
            return

        for widget in app.topLevelWidgets():
            if hasattr(widget, 'emulator') and hasattr(widget, '_update_palette_menus'):
                # Found main window - reload palettes and refresh menus
                if hasattr(widget.emulator, '_load_custom_palettes'):
                    widget.emulator._load_custom_palettes()
                widget._update_palette_menus()
                print(f"Refreshed palette menus")
                break

    def _apply_palette(self):
        """Apply the palette and close dialog."""
        self._result_palette = self._get_current_palette()
        self.accept()

    def get_palette(self) -> Optional[CosineWavePalette]:
        """Get the resulting palette (after dialog closes)."""
        return self._result_palette
