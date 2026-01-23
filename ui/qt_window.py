"""PyQt6 main window with native macOS menus and embedded pygame."""
import os
import sys
import time
import subprocess
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Callable

# Set SDL to use dummy video driver initially
os.environ['SDL_VIDEODRIVER'] = 'dummy'

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QSlider, QComboBox, QPushButton, QFrame, QSplitter,
    QListWidget, QListWidgetItem, QStatusBar, QMenuBar, QMenu,
    QDialog, QDialogButtonBox, QFormLayout, QDoubleSpinBox,
    QGroupBox, QCheckBox, QMessageBox, QScrollArea, QGridLayout
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QSize
from PyQt6.QtGui import QImage, QPixmap, QAction, QKeySequence, QSurfaceFormat

import pygame

from ui.github_browser import GitHubBrowserDialog
from ui.patchstorage_browser import PatchstorageBrowserDialog
from ui.setlist_manager import SetlistManager, SetlistManagerDialog


class PygameWidget(QWidget):
    """Widget that displays pygame surface with aspect ratio preservation."""

    # Native EYESY resolution (modes always render at this size)
    NATIVE_WIDTH = 1280
    NATIVE_HEIGHT = 720
    ASPECT_RATIO = NATIVE_WIDTH / NATIVE_HEIGHT  # 16:9

    def __init__(self, width: int = 1280, height: int = 720, parent=None):
        super().__init__(parent)
        # Store native dimensions for the pygame surface
        self._native_width = self.NATIVE_WIDTH
        self._native_height = self.NATIVE_HEIGHT
        self._image: Optional[QImage] = None
        self._scaled_image: Optional[QImage] = None

        # Prevent Tab key from being consumed by Qt focus system
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # Set minimum size to prevent window from getting too small
        self.setMinimumSize(640, 360)  # Half of native resolution

        # Initialize pygame for offscreen rendering at native resolution
        # Two surfaces: one for modes (clean), one for display (with OSD)
        pygame.init()
        self._mode_surface = pygame.Surface((self._native_width, self._native_height))
        self._mode_surface.fill((0, 0, 0))
        self._display_surface = pygame.Surface((self._native_width, self._native_height))
        self._display_surface.fill((0, 0, 0))

        # Set initial size
        self.resize(width, height)

    @property
    def surface(self) -> pygame.Surface:
        """Get the mode surface for rendering (always native resolution).

        This is what modes draw to - it never has OSD on it.
        """
        return self._mode_surface

    @property
    def display_surface(self) -> pygame.Surface:
        """Get the display surface (mode + OSD composited)."""
        return self._display_surface

    def update_display(self):
        """Convert display surface to QImage and update."""
        # Get raw pixel data from display surface (native resolution)
        data = pygame.image.tostring(self._display_surface, 'RGB')
        self._image = QImage(data, self._native_width, self._native_height,
                            self._native_width * 3, QImage.Format.Format_RGB888)
        self.update()

    def composite_for_display(self):
        """Copy mode surface to display surface for OSD overlay."""
        self._display_surface.blit(self._mode_surface, (0, 0))

    def paintEvent(self, event):
        """Paint the pygame surface scaled to fill widget."""
        from PyQt6.QtGui import QPainter
        from PyQt6.QtCore import QRect

        if self._image:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

            # Draw scaled image to fill widget (window is constrained to 16:9 by macOS)
            target_rect = QRect(0, 0, self.width(), self.height())
            painter.drawImage(target_rect, self._image)


class AudioSettingsDialog(QDialog):
    """Dialog for audio settings.

    Input Gain uses an exponential curve to match hardware feel:
    - Display: 0-200% (what user sees)
    - Actual: quadratic curve where 200% = 4x actual gain
    - Formula: actual_gain = (display_percent / 100)²

    This gives more headroom in the upper range, matching how
    audio taper potentiometers work on real hardware.

    Live preview: Gain and threshold changes are applied immediately
    as you adjust the sliders. Cancel restores original values.
    """

    def __init__(self, devices: List[Dict], current_device: int,
                 gain: float, threshold: float, audio_manager=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Audio Settings")
        self.setModal(True)

        # Store audio manager for live preview
        self._audio_manager = audio_manager
        self._original_gain = gain
        self._original_threshold = threshold

        layout = QFormLayout(self)

        # Device selection
        self.device_combo = QComboBox()
        for dev in devices:
            name = dev.get('name', 'Unknown')
            default = " (default)" if dev.get('is_default') else ""
            self.device_combo.addItem(f"{name}{default}", dev.get('index'))
        self.device_combo.setCurrentIndex(current_device)
        layout.addRow("Input Device:", self.device_combo)

        # Gain slider + spinbox (exponential curve: display 0-200%, actual 0-4x)
        # gain parameter is display value (0.0-2.0)
        self._updating_gain = False  # Prevent feedback loops

        self.gain_slider = QSlider(Qt.Orientation.Horizontal)
        self.gain_slider.setRange(0, 200)
        self.gain_slider.setValue(int(gain * 100))

        self.gain_spinbox = QDoubleSpinBox()
        self.gain_spinbox.setRange(0.0, 200.0)
        self.gain_spinbox.setDecimals(1)
        self.gain_spinbox.setSuffix("%")
        self.gain_spinbox.setValue(gain * 100)
        self.gain_spinbox.setFixedWidth(80)

        # Sync slider and spinbox
        self.gain_slider.valueChanged.connect(self._on_gain_slider_changed)
        self.gain_spinbox.valueChanged.connect(self._on_gain_spinbox_changed)

        gain_layout = QHBoxLayout()
        gain_layout.addWidget(self.gain_slider)
        gain_layout.addWidget(self.gain_spinbox)
        gain_widget = QWidget()
        gain_widget.setLayout(gain_layout)
        layout.addRow("Input Gain:", gain_widget)

        # Threshold slider
        self.threshold_slider = QSlider(Qt.Orientation.Horizontal)
        self.threshold_slider.setRange(0, 100)
        self.threshold_slider.setValue(int(threshold * 100))
        self.threshold_label = QLabel(f"{threshold:.2f}")
        self.threshold_slider.valueChanged.connect(self._on_threshold_changed)
        threshold_layout = QHBoxLayout()
        threshold_layout.addWidget(self.threshold_slider)
        threshold_layout.addWidget(self.threshold_label)
        threshold_widget = QWidget()
        threshold_widget.setLayout(threshold_layout)
        layout.addRow("Trigger Threshold:", threshold_widget)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self._on_cancel)
        layout.addRow(buttons)

    def _on_gain_slider_changed(self, value: int):
        """Sync spinbox when slider changes and apply live preview."""
        if not self._updating_gain:
            self._updating_gain = True
            self.gain_spinbox.setValue(float(value))
            self._apply_gain_preview(value / 100.0)
            self._updating_gain = False

    def _on_gain_spinbox_changed(self, value: float):
        """Sync slider when spinbox changes and apply live preview."""
        if not self._updating_gain:
            self._updating_gain = True
            self.gain_slider.setValue(int(value))
            self._apply_gain_preview(value / 100.0)
            self._updating_gain = False

    def _apply_gain_preview(self, display_gain: float):
        """Apply gain change immediately for live preview."""
        if self._audio_manager:
            self._audio_manager.gain = display_gain

    def _on_threshold_changed(self, value: int):
        """Update threshold label and apply live preview."""
        self.threshold_label.setText(f"{value/100:.2f}")
        if self._audio_manager:
            self._audio_manager.trigger_threshold = value / 100.0

    def _on_cancel(self):
        """Restore original values on cancel."""
        if self._audio_manager:
            self._audio_manager.gain = self._original_gain
            self._audio_manager.trigger_threshold = self._original_threshold
        self.reject()

    def get_values(self) -> Dict:
        """Get dialog values.

        Returns gain as display value (0.0-2.0 representing 0-200%).
        The AudioManager will apply the exponential curve.
        """
        return {
            'device_index': self.device_combo.currentData(),
            'gain': self.gain_spinbox.value() / 100.0,  # Display value (0.0-2.0)
            'threshold': self.threshold_slider.value() / 100.0,
        }


class ModeBrowserDialog(QDialog):
    """Dialog for browsing and selecting modes."""

    mode_selected = pyqtSignal(int)

    def __init__(self, modes: List, current_index: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Mode Browser")
        self.setMinimumSize(400, 500)

        layout = QVBoxLayout(self)

        # Mode list
        self.mode_list = QListWidget()
        for i, mode in enumerate(modes):
            item = QListWidgetItem(f"{i+1}. {mode.name}")
            if mode.error:
                item.setForeground(Qt.GlobalColor.red)
            self.mode_list.addItem(item)
        self.mode_list.setCurrentRow(current_index)
        self.mode_list.itemDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self.mode_list)

        # Buttons
        button_layout = QHBoxLayout()
        select_btn = QPushButton("Select")
        select_btn.clicked.connect(self._on_select)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(select_btn)
        button_layout.addWidget(cancel_btn)
        layout.addLayout(button_layout)

    def _on_select(self):
        row = self.mode_list.currentRow()
        if row >= 0:
            self.mode_selected.emit(row)
            self.accept()

    def _on_double_click(self, item):
        row = self.mode_list.row(item)
        self.mode_selected.emit(row)
        self.accept()


class DraggableImageLabel(QLabel):
    """QLabel that supports drag-and-drop to Finder."""

    def __init__(self, file_path: Path, parent=None):
        super().__init__(parent)
        self._file_path = file_path
        self._drag_start_pos = None

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start_pos = event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            return
        if self._drag_start_pos is None:
            return
        # Check if we've moved enough to start a drag
        if (event.pos() - self._drag_start_pos).manhattanLength() < 10:
            return

        # Start drag operation
        from PyQt6.QtCore import QMimeData, QUrl
        from PyQt6.QtGui import QDrag

        drag = QDrag(self)
        mime_data = QMimeData()
        mime_data.setUrls([QUrl.fromLocalFile(str(self._file_path))])
        drag.setMimeData(mime_data)

        # Use thumbnail as drag pixmap
        if self.pixmap():
            drag.setPixmap(self.pixmap().scaled(
                100, 56,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            ))

        drag.exec(Qt.DropAction.CopyAction)
        self._drag_start_pos = None


class GrabsViewerDialog(QDialog):
    """Dialog for viewing recent screen grabs with selection and drag support."""

    def __init__(self, grabs_folder: Path, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Recent Grabs")
        self.setMinimumSize(700, 550)
        self.resize(750, 600)
        self._grabs_folder = grabs_folder
        self._selected_items = set()  # Set of selected file paths
        self._thumb_widgets = {}  # Map path -> widget for selection styling

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)

        # Instructions
        hint = QLabel("Click to select • Drag to Finder to copy • Cmd+Click for multi-select")
        hint.setStyleSheet("color: #666; font-size: 11px; margin-bottom: 5px;")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(hint)

        # Scroll area for thumbnails
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll_content = QWidget()
        self._grid = QGridLayout(scroll_content)
        self._grid.setSpacing(20)
        self._grid.setContentsMargins(10, 10, 10, 10)
        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)

        # Load thumbnails
        self._load_grabs()

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.setContentsMargins(0, 10, 0, 0)

        self._delete_btn = QPushButton("Delete Selected")
        self._delete_btn.clicked.connect(self._delete_selected)
        self._delete_btn.setEnabled(False)
        self._delete_btn.setStyleSheet("QPushButton:disabled { color: #666; }")

        open_folder_btn = QPushButton("Open in Finder")
        open_folder_btn.clicked.connect(self._open_folder)
        refresh_btn = QPushButton("Refresh")
        refresh_btn.clicked.connect(self._refresh)
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)

        button_layout.addWidget(self._delete_btn)
        button_layout.addWidget(open_folder_btn)
        button_layout.addWidget(refresh_btn)
        button_layout.addStretch()
        button_layout.addWidget(close_btn)
        layout.addLayout(button_layout)

    def _load_grabs(self):
        """Load grab thumbnails into the grid."""
        # Clear existing items
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        self._thumb_widgets.clear()

        # Find grab files
        if not self._grabs_folder.exists():
            label = QLabel("No grabs folder found")
            label.setStyleSheet("color: #888; font-size: 14px;")
            self._grid.addWidget(label, 0, 0)
            return

        grabs = sorted(self._grabs_folder.glob("grab_*.png"),
                      key=lambda p: p.stat().st_mtime, reverse=True)

        if not grabs:
            label = QLabel("No screenshots yet.\nPress S to save a screenshot.")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet("color: #888; font-size: 14px;")
            self._grid.addWidget(label, 0, 0)
            return

        # Add thumbnails (2 per row for larger images)
        thumb_width = 320
        thumb_height = 180  # 16:9 aspect ratio

        for i, grab_path in enumerate(grabs[:12]):  # Show max 12
            row = i // 2
            col = i % 2

            # Create thumbnail widget
            thumb_widget = QWidget()
            thumb_widget.setProperty("grab_path", str(grab_path))
            thumb_layout = QVBoxLayout(thumb_widget)
            thumb_layout.setContentsMargins(5, 5, 5, 5)
            thumb_layout.setSpacing(5)

            # Load and scale image - use draggable label
            pixmap = QPixmap(str(grab_path))
            if not pixmap.isNull():
                scaled = pixmap.scaled(
                    thumb_width, thumb_height,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                img_label = DraggableImageLabel(grab_path)
                img_label.setPixmap(scaled)
                img_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                img_label.setCursor(Qt.CursorShape.OpenHandCursor)
                thumb_layout.addWidget(img_label)

            # Filename label (shortened - just show time portion)
            # Format: grab_2026-01-20_17-47-12.png -> 2026-01-20 17:47:12
            name = grab_path.stem.replace("grab_", "").replace("_", " ").replace("-", ":", 2)
            name = name.replace(":", "-", 2)  # Fix the date part back
            name_label = QLabel(name)
            name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            name_label.setStyleSheet("font-size: 11px; color: #888;")
            thumb_layout.addWidget(name_label)

            # Make widget clickable for selection
            thumb_widget.mousePressEvent = lambda e, p=grab_path, w=thumb_widget: self._on_thumb_click(e, p, w)

            # Store reference for selection styling
            self._thumb_widgets[grab_path] = thumb_widget
            self._update_thumb_style(grab_path)

            self._grid.addWidget(thumb_widget, row, col)

    def _on_thumb_click(self, event, path: Path, widget: QWidget):
        """Handle thumbnail click for selection."""
        # Check for Cmd/Ctrl modifier for multi-select
        modifiers = QApplication.keyboardModifiers()
        multi_select = modifiers & Qt.KeyboardModifier.ControlModifier

        if multi_select:
            # Toggle selection
            if path in self._selected_items:
                self._selected_items.remove(path)
            else:
                self._selected_items.add(path)
        else:
            # Single select - clear others and select this one
            if path in self._selected_items and len(self._selected_items) == 1:
                # Clicking selected item deselects it
                self._selected_items.clear()
            else:
                self._selected_items.clear()
                self._selected_items.add(path)

        # Update all thumbnail styles
        for p in self._thumb_widgets:
            self._update_thumb_style(p)

        # Update delete button state
        self._delete_btn.setEnabled(len(self._selected_items) > 0)

    def _update_thumb_style(self, path: Path):
        """Update thumbnail widget style based on selection state."""
        widget = self._thumb_widgets.get(path)
        if not widget:
            return

        if path in self._selected_items:
            widget.setStyleSheet("""
                QWidget {
                    border: 2px solid #0078d4;
                    border-radius: 6px;
                    background-color: rgba(0, 120, 212, 0.1);
                }
            """)
        else:
            widget.setStyleSheet("""
                QWidget {
                    border: 2px solid transparent;
                    border-radius: 6px;
                    background-color: transparent;
                }
                QWidget:hover {
                    background-color: rgba(255, 255, 255, 0.05);
                }
            """)

    def _delete_selected(self):
        """Delete selected grabs after confirmation."""
        if not self._selected_items:
            return

        count = len(self._selected_items)
        msg = f"Delete {count} screenshot{'s' if count > 1 else ''}?\n\nThis cannot be undone."

        reply = QMessageBox.question(
            self, "Delete Screenshots",
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            for path in self._selected_items:
                try:
                    path.unlink()
                except Exception as e:
                    print(f"Failed to delete {path}: {e}")

            self._selected_items.clear()
            self._delete_btn.setEnabled(False)
            self._load_grabs()

    def _refresh(self):
        """Refresh the grabs list."""
        self._selected_items.clear()
        self._delete_btn.setEnabled(False)
        self._load_grabs()

    def _open_folder(self):
        """Open grabs folder in Finder."""
        subprocess.run(["open", str(self._grabs_folder)])


class EyesyMainWindow(QMainWindow):
    """Main application window with native menus."""

    def __init__(self, emulator):
        super().__init__()
        self.emulator = emulator
        self.setWindowTitle("EYESY Emulator")

        # Ensure main window receives keyboard events including Tab
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # Central widget with pygame display (resizable with aspect ratio preservation)
        self._pygame_widget = PygameWidget(
            emulator.settings.display_width,
            emulator.settings.display_height
        )
        self.setCentralWidget(self._pygame_widget)

        # Set minimum window size (half of native 1280x720 + room for status bar)
        self.setMinimumSize(640, 390)

        # Restore saved window size
        self.resize(emulator.settings.display_width, emulator.settings.display_height)

        # Initialize emulator with our surface
        emulator.init(self._pygame_widget.surface)

        # Status bar
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        self._mode_label = QLabel("Mode: None")
        self._os_label = QLabel("OS: v3.1")
        self._audio_label = QLabel("Audio: None")
        self._fps_label = QLabel("FPS: 0")
        self._status_bar.addWidget(self._mode_label)
        self._status_bar.addWidget(self._os_label)
        self._status_bar.addWidget(self._audio_label)
        self._status_bar.addPermanentWidget(self._fps_label)

        # Setlist manager (must be before _create_menus)
        setlists_path = Path(self.emulator.settings.modes_path) / "Setlists"
        self._setlist_manager = SetlistManager(setlists_path)
        self._setlist_index = 0  # Current position in active setlist

        # Settings that must be initialized before _create_menus()
        self._midi_channel = emulator.settings.midi_channel
        self._midi_device = emulator.settings.midi_device
        self._trigger_source = emulator.settings.trigger_source
        self._link_enabled = emulator.settings.link_enabled

        # Create menus
        self._create_menus()

        # Timer for render loop
        self._timer = QTimer()
        self._timer.timeout.connect(self._render_frame)

        # Track fullscreen state
        self._is_fullscreen = False

        # Knob values for keyboard control
        self._selected_knob = 1

        # OSD overlay state
        self._show_osd = False
        self._osd_was_visible = False  # Track previous state to clear area when hidden

        # Help overlay state (separate from OSD)
        self._help_visible = False
        self._help_was_visible = False

        # Persist (trails) mode
        self._persist = False

        # Scene support (save/recall knob positions)
        self._current_scene = 0  # 0 = no scene
        self._scenes = {}  # scene_num -> [knob1, knob2, knob3, knob4, knob5]

        # MIDI notes tracking (for visualization)
        self._midi_notes = [False] * 128  # Track which notes are on

        # Link manager
        self._link_manager = None
        try:
            from sync import LinkManager, LINK_AVAILABLE
            if LINK_AVAILABLE:
                self._link_manager = LinkManager()
        except ImportError:
            pass

        # Link status (updated from link_manager)
        self._link_peers = 0
        self._link_tempo = 120.0
        self._link_last_beat = -1  # For beat trigger tracking

        # OSD font (initialized lazily)
        self._osd_font = None
        self._osd_font_small = None

        # Screen grabs folder
        self._grabs_folder = Path.home() / "EYESY_Grabs"
        self._grabs_folder.mkdir(exist_ok=True)

    def _create_menus(self):
        """Create native macOS menu bar."""
        menubar = self.menuBar()

        # File menu
        file_menu = menubar.addMenu("File")

        open_modes_action = QAction("Open Modes Folder...", self)
        open_modes_action.setShortcut(QKeySequence("Ctrl+O"))
        open_modes_action.triggered.connect(self._open_modes_folder)
        file_menu.addAction(open_modes_action)

        download_modes_action = QAction("Download Official Modes...", self)
        download_modes_action.setShortcut(QKeySequence("Ctrl+D"))
        download_modes_action.triggered.connect(self._show_github_browser)
        file_menu.addAction(download_modes_action)

        patchstorage_action = QAction("Browse Patchstorage...", self)
        patchstorage_action.setShortcut(QKeySequence("Ctrl+Shift+D"))
        patchstorage_action.triggered.connect(self._show_patchstorage_browser)
        file_menu.addAction(patchstorage_action)

        file_menu.addSeparator()

        reload_action = QAction("Reload Current Mode", self)
        reload_action.setShortcut(QKeySequence("Ctrl+R"))
        reload_action.triggered.connect(self._reload_mode)
        file_menu.addAction(reload_action)

        file_menu.addSeparator()

        # Screen capture actions
        capture_action = QAction("Save Screenshot", self)
        capture_action.setShortcut(QKeySequence("Ctrl+Shift+S"))
        capture_action.triggered.connect(self._capture_screen)
        file_menu.addAction(capture_action)

        view_grabs_action = QAction("View Recent Grabs...", self)
        view_grabs_action.setShortcut(QKeySequence("Ctrl+G"))
        view_grabs_action.triggered.connect(self._show_grabs_viewer)
        file_menu.addAction(view_grabs_action)

        open_grabs_action = QAction("Open Grabs Folder...", self)
        open_grabs_action.triggered.connect(self._open_grabs_folder)
        file_menu.addAction(open_grabs_action)

        # Audio menu
        audio_menu = menubar.addMenu("Audio")

        # Input Device submenu
        self._device_menu = audio_menu.addMenu("Input Device")
        self._update_device_menu()

        # Test Signal submenu
        test_menu = audio_menu.addMenu("Test Signal")
        for sig_type, display in [("sine", "Sine Wave"), ("noise", "Noise"),
                                   ("pulse", "Pulse"), ("sweep", "Sweep"),
                                   ("silent", "Silent")]:
            action = QAction(display, self)
            action.setData(sig_type)
            action.triggered.connect(lambda checked, t=sig_type: self._select_test_signal(t))
            test_menu.addAction(action)

        audio_menu.addSeparator()

        audio_settings_action = QAction("Audio Settings...", self)
        audio_settings_action.setShortcut(QKeySequence("Ctrl+I"))
        audio_settings_action.triggered.connect(self._show_audio_settings)
        audio_menu.addAction(audio_settings_action)

        # OS Version menu
        os_menu = menubar.addMenu("OS Version")
        self._os_actions = {}
        current_os = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)
        for os_id, display in [("v3", "EYESY OS v3.1"), ("v2", "EYESY OS v2.1")]:
            action = QAction(display, self)
            action.setCheckable(True)
            action.setChecked(os_id == current_os)
            action.triggered.connect(lambda checked, v=os_id: self._select_os(v))
            os_menu.addAction(action)
            self._os_actions[os_id] = action

        # View menu
        view_menu = menubar.addMenu("View")

        osd_action = QAction("Toggle OSD Overlay (Tab)", self)
        # Tab shortcut handled in event() to bypass Qt's focus system
        osd_action.triggered.connect(self._toggle_osd)
        view_menu.addAction(osd_action)

        mode_browser_action = QAction("Mode Browser...", self)
        mode_browser_action.setShortcut(QKeySequence("Ctrl+B"))
        mode_browser_action.triggered.connect(self._show_mode_browser)
        view_menu.addAction(mode_browser_action)

        view_menu.addSeparator()

        # Persist toggle (screen trails)
        self._persist_action = QAction("Persist (Trails)", self)
        self._persist_action.setShortcut(QKeySequence("P"))
        self._persist_action.setCheckable(True)
        self._persist_action.triggered.connect(self._toggle_persist)
        view_menu.addAction(self._persist_action)

        view_menu.addSeparator()

        fullscreen_action = QAction("Toggle Fullscreen", self)
        fullscreen_action.setShortcut(QKeySequence("Ctrl+F"))
        fullscreen_action.triggered.connect(self._toggle_fullscreen)
        view_menu.addAction(fullscreen_action)

        # Controllers menu
        ctrl_menu = menubar.addMenu("Controllers")

        # MIDI device submenu
        self._midi_menu = ctrl_menu.addMenu("MIDI Device")
        self._update_midi_menu()

        # MIDI Channel submenu
        self._midi_channel_menu = ctrl_menu.addMenu("MIDI Channel")
        self._midi_channel_actions = {}
        # Determine which channel should be checked based on saved setting
        saved_ch = "Omni" if self._midi_channel == -1 else str(self._midi_channel + 1)
        for ch in ["Omni"] + [str(i) for i in range(1, 17)]:
            action = QAction(ch, self)
            action.setCheckable(True)
            action.setChecked(ch == saved_ch)
            action.triggered.connect(lambda checked, c=ch: self._select_midi_channel(c))
            self._midi_channel_menu.addAction(action)
            self._midi_channel_actions[ch] = action

        ctrl_menu.addSeparator()

        # Trigger Source submenu
        self._trigger_menu = ctrl_menu.addMenu("Trigger Source")
        self._trigger_actions = {}
        for src_id, display in [("audio", "Audio Level"), ("midi", "MIDI Note"), ("link", "Ableton Link")]:
            action = QAction(display, self)
            action.setCheckable(True)
            action.setChecked(src_id == self._trigger_source)
            action.triggered.connect(lambda checked, s=src_id: self._select_trigger_source(s))
            self._trigger_menu.addAction(action)
            self._trigger_actions[src_id] = action

        ctrl_menu.addSeparator()

        # Ableton Link
        self._link_action = QAction("Enable Ableton Link", self)
        self._link_action.setCheckable(True)
        self._link_action.setChecked(self._link_enabled)
        self._link_action.triggered.connect(self._toggle_link)
        ctrl_menu.addAction(self._link_action)

        # Setlists menu
        setlist_menu = menubar.addMenu("Setlists")

        manage_setlists_action = QAction("Manage Setlists...", self)
        manage_setlists_action.setShortcut(QKeySequence("Ctrl+L"))
        manage_setlists_action.triggered.connect(self._show_setlist_manager)
        setlist_menu.addAction(manage_setlists_action)

        setlist_menu.addSeparator()

        # Setlist selection submenu (populated dynamically)
        self._setlist_submenu = setlist_menu.addMenu("Active Setlist")
        self._update_setlist_menu()

        setlist_menu.addSeparator()

        # Performance mode indicator
        self._performance_action = QAction("Performance Mode ([ and ] to navigate)", self)
        self._performance_action.setEnabled(False)
        setlist_menu.addAction(self._performance_action)

        # Help menu (macOS convention: last menu)
        help_menu = menubar.addMenu("Help")

        keyboard_help_action = QAction("Keyboard Shortcuts (?)", self)
        # Note: ? key handled in event() override, not via QAction shortcut
        keyboard_help_action.triggered.connect(self._toggle_help)
        help_menu.addAction(keyboard_help_action)

    def _update_setlist_menu(self):
        """Update the setlist selection menu."""
        self._setlist_submenu.clear()

        os_version = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)
        active = self._setlist_manager.active_setlist

        # Add "None" option
        none_action = QAction("None (all modes)", self)
        none_action.setCheckable(True)
        none_action.setChecked(active is None)
        none_action.triggered.connect(lambda: self._select_setlist(None))
        self._setlist_submenu.addAction(none_action)

        self._setlist_submenu.addSeparator()

        # Add setlists for current OS
        for setlist in self._setlist_manager.all_setlists:
            if setlist.os_version != os_version:
                continue
            action = QAction(f"{setlist.name} ({len(setlist.items)} modes)", self)
            action.setCheckable(True)
            action.setChecked(active is not None and active.name == setlist.name)
            action.triggered.connect(lambda checked, name=setlist.name: self._select_setlist(name))
            self._setlist_submenu.addAction(action)

    def _select_setlist(self, name: Optional[str]):
        """Select active setlist."""
        self._setlist_manager.set_active(name)
        self._setlist_index = 0
        self._update_setlist_menu()
        self._update_status()

        if name:
            setlist = self._setlist_manager.active_setlist
            if setlist and setlist.items:
                self._status_bar.showMessage(
                    f"Setlist '{name}' active - use [ and ] to navigate",
                    3000
                )
        else:
            self._status_bar.showMessage("Setlist cleared - showing all modes", 2000)

    def _update_device_menu(self):
        """Update audio device menu."""
        self._device_menu.clear()
        from audio import AudioManager
        devices = AudioManager.list_devices()

        if not devices:
            action = QAction("No devices found", self)
            action.setEnabled(False)
            self._device_menu.addAction(action)
            return

        # Get current device index
        current_device_index = None
        source = getattr(self.emulator.audio_manager, '_source', None)
        if source and hasattr(source, '_device_id'):
            current_device_index = source._device_id

        for dev in devices:
            name = dev.get('name', 'Unknown')
            action = QAction(name, self)
            action.setCheckable(True)
            action.setChecked(dev.get('index') == current_device_index)
            action.setData(dev)
            action.triggered.connect(lambda checked, d=dev: self._select_audio_device(d))
            self._device_menu.addAction(action)

    def _update_midi_menu(self):
        """Update MIDI device menu."""
        self._midi_menu.clear()
        self._midi_device_actions = {}
        from controllers import ControllerManager
        devices = ControllerManager.list_midi_devices()

        # Always add "None" option first
        none_action = QAction("None", self)
        none_action.setCheckable(True)
        none_action.setChecked(self._midi_device is None)
        none_action.triggered.connect(lambda checked: self._select_midi_device("None"))
        self._midi_menu.addAction(none_action)
        self._midi_device_actions["None"] = none_action

        if not devices:
            # Add disabled message
            action = QAction("No MIDI devices found", self)
            action.setEnabled(False)
            self._midi_menu.addAction(action)
            return

        self._midi_menu.addSeparator()

        for name in devices:
            action = QAction(name, self)
            action.setCheckable(True)
            action.setChecked(self._midi_device == name)
            action.triggered.connect(lambda checked, n=name: self._select_midi_device(n))
            self._midi_menu.addAction(action)
            self._midi_device_actions[name] = action

    def _open_modes_folder(self):
        """Open modes folder in Finder."""
        import subprocess
        subprocess.run(["open", self.emulator.settings.modes_path])

    def _reload_mode(self):
        """Reload current mode (hot reload for development)."""
        mode = self.emulator.mode_loader.reload_current()
        if mode:
            self.emulator._current_mode = mode
            self.emulator._os.mode = mode.name
            self.emulator._mode_initialized = False
            self._update_status()
            self._status_bar.showMessage(f"Reloaded: {mode.name}", 2000)
            print(f"Reloaded: {mode.name}")
        else:
            self._status_bar.showMessage("No mode to reload", 2000)

    def _capture_screen(self):
        """Save current frame as screenshot."""
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"grab_{timestamp}.png"
        path = self._grabs_folder / filename
        pygame.image.save(self._pygame_widget.surface, str(path))
        self._status_bar.showMessage(f"Screenshot saved: {filename}", 3000)
        print(f"Screenshot saved: {path}")

    def _show_grabs_viewer(self):
        """Show dialog with recent grabs."""
        dialog = GrabsViewerDialog(self._grabs_folder, self)
        dialog.exec()

    def _open_grabs_folder(self):
        """Open grabs folder in Finder."""
        subprocess.run(["open", str(self._grabs_folder)])

    def _select_audio_device(self, device: Dict):
        """Select audio input device."""
        try:
            device_index = device.get('index')
            device_name = device.get('name', 'Unknown')
            print(f"Selecting audio device: {device_name} (index: {device_index})")

            # Stop current source
            self.emulator.audio_manager.stop()

            # Create and start new source using device index
            source = self.emulator.audio_manager.create_microphone_source(device_index)
            self.emulator.audio_manager.set_source(source)
            self.emulator.audio_manager.start()

            # Save to settings
            self.emulator.settings.audio_device = device_name
            self._update_status()
            self._update_device_menu()  # Update checkmarks
            print(f"Audio device started successfully: {device_name}")
        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.warning(self, "Audio Error", f"Failed to select device: {e}")

    def _select_test_signal(self, signal_type: str):
        """Select test signal."""
        try:
            self.emulator.audio_manager.stop()
            source = self.emulator.audio_manager.create_test_source(signal_type)
            self.emulator.audio_manager.set_source(source)
            self.emulator.audio_manager.start()
            self._update_status()
            print(f"Test signal: {signal_type}")
        except Exception as e:
            QMessageBox.warning(self, "Audio Error", f"Failed to select signal: {e}")

    def _show_audio_settings(self):
        """Show audio settings dialog."""
        from audio import AudioManager
        devices = AudioManager.list_devices()

        # Find current device index by checking the source's device name
        current_index = 0
        current_device_index = None
        source = getattr(self.emulator.audio_manager, '_source', None)
        if source and hasattr(source, '_device_id'):
            current_device_index = source._device_id
            for i, dev in enumerate(devices):
                if dev['index'] == current_device_index:
                    current_index = i
                    break

        dialog = AudioSettingsDialog(
            devices, current_index,
            self.emulator.audio_manager.gain,
            self.emulator.audio_manager.trigger_threshold,
            audio_manager=self.emulator.audio_manager,
            parent=self
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            values = dialog.get_values()

            # Only update device if it actually changed
            new_device_index = values['device_index']
            if new_device_index is not None and new_device_index != current_device_index:
                for dev in devices:
                    if dev.get('index') == new_device_index:
                        self._select_audio_device(dev)
                        break

            # Save to settings (live preview already applied the changes)
            self.emulator.settings.audio_gain = values['gain']
            self.emulator.settings.trigger_threshold = values['threshold']

    def _select_os(self, version: str):
        """Select OS version."""
        # Update checkmarks
        for os_id, action in self._os_actions.items():
            action.setChecked(os_id == version)

        # Switch OS
        current_os = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)
        if version != current_os:
            self.emulator._switch_os(version)
            # Update mode loader to scan correct folder
            self.emulator.mode_loader.os_version = version
            self.emulator.mode_loader.scan_modes()

            # Pre-load all modes for meta-mode support
            # Pass surface and OS so setup() can be called to initialize mode globals
            self.emulator.mode_loader.preload_all_modes(
                self._pygame_widget.surface,
                self.emulator._os
            )
            self.emulator._os.mode_names = self.emulator.mode_loader.get_mode_names()
            self.emulator._os.MODES_PATH = self.emulator.mode_loader.get_modes_path()
            if hasattr(self.emulator._os, 'set_mode_path_lookup'):
                self.emulator._os.set_mode_path_lookup(self.emulator.mode_loader.get_mode_path)

            # Select first mode in new list or clear if none
            if self.emulator.mode_loader.mode_count > 0:
                self.emulator.mode_loader.select_mode(0)
                self.emulator._current_mode = self.emulator.mode_loader.current_mode
                self.emulator._os.mode = self.emulator._current_mode.name
                self.emulator._mode_initialized = False
            else:
                # No modes for this OS - clear current mode
                self.emulator._current_mode = None
                self.emulator._os.mode = ""
                self.emulator._mode_initialized = False
            self._update_status()
            self._update_setlist_menu()

    def _show_mode_browser(self):
        """Show mode browser dialog."""
        dialog = ModeBrowserDialog(
            self.emulator.mode_loader.modes,
            self.emulator.mode_loader.current_index,
            self
        )
        dialog.mode_selected.connect(self._on_mode_selected)
        dialog.exec()

    def _show_github_browser(self):
        """Show GitHub mode browser for downloading official C&G modes."""
        os_version = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)
        modes_path = Path(self.emulator.settings.modes_path)

        dialog = GitHubBrowserDialog(os_version, modes_path, self)
        dialog.modes_downloaded.connect(self._refresh_modes)
        dialog.exec()

    def _show_patchstorage_browser(self):
        """Show Patchstorage browser for downloading community modes."""
        modes_path = Path(self.emulator.settings.modes_path)

        dialog = PatchstorageBrowserDialog(modes_path, self.emulator.settings, self)
        dialog.modes_downloaded.connect(self._refresh_modes)
        dialog.exec()

    def _refresh_modes(self):
        """Refresh mode list after downloading new modes."""
        self.emulator.mode_loader.scan_modes()

        # Pre-load all modes for meta-mode support
        # Pass surface and OS so setup() can be called to initialize mode globals
        self.emulator.mode_loader.preload_all_modes(
            self._pygame_widget.surface,
            self.emulator._os
        )
        self.emulator._os.mode_names = self.emulator.mode_loader.get_mode_names()
        self.emulator._os.MODES_PATH = self.emulator.mode_loader.get_modes_path()
        if hasattr(self.emulator._os, 'set_mode_path_lookup'):
            self.emulator._os.set_mode_path_lookup(self.emulator.mode_loader.get_mode_path)

        self._update_status()
        self._status_bar.showMessage("Modes refreshed", 2000)

    def _show_setlist_manager(self):
        """Show setlist manager dialog."""
        os_version = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)
        dialog = SetlistManagerDialog(
            self._setlist_manager,
            self.emulator.mode_loader.modes,
            os_version,
            self
        )
        dialog.setlist_changed.connect(self._update_setlist_menu)
        dialog.active_setlist_changed.connect(self._on_active_setlist_changed)
        dialog.exec()

    def _on_active_setlist_changed(self, name: str):
        """Handle active setlist change."""
        self._setlist_index = 0
        self._update_setlist_menu()
        self._update_status()

    def _setlist_next(self):
        """Navigate to next mode in active setlist."""
        setlist = self._setlist_manager.active_setlist
        if not setlist or not setlist.items:
            return False

        self._setlist_index = (self._setlist_index + 1) % len(setlist.items)
        return self._load_setlist_mode()

    def _setlist_prev(self):
        """Navigate to previous mode in active setlist."""
        setlist = self._setlist_manager.active_setlist
        if not setlist or not setlist.items:
            return False

        self._setlist_index = (self._setlist_index - 1) % len(setlist.items)
        return self._load_setlist_mode()

    def _load_setlist_mode(self) -> bool:
        """Load the current mode from the active setlist."""
        setlist = self._setlist_manager.active_setlist
        if not setlist or not setlist.items:
            return False

        if self._setlist_index >= len(setlist.items):
            self._setlist_index = 0

        item = setlist.items[self._setlist_index]

        # Find and select the mode by name
        for i, mode in enumerate(self.emulator.mode_loader.modes):
            if mode.name == item.name:
                self.emulator.mode_loader.select_mode(i)
                self.emulator._current_mode = self.emulator.mode_loader.current_mode
                self.emulator._os.mode = self.emulator._current_mode.name
                self.emulator._mode_initialized = False
                self._update_status()
                return True

        # Mode not found
        self._status_bar.showMessage(f"Mode '{item.name}' not found", 2000)
        return False

    def _on_mode_selected(self, index: int):
        """Handle mode selection."""
        mode = self.emulator.mode_loader.select_mode(index)
        if mode:
            self.emulator._current_mode = mode
            self.emulator._os.mode = mode.name
            self.emulator._mode_initialized = False
            self._update_status()

    def _toggle_fullscreen(self):
        """Toggle fullscreen mode."""
        if self._is_fullscreen:
            self.showNormal()
            self._is_fullscreen = False
        else:
            self.showFullScreen()
            self._is_fullscreen = True

    def _toggle_osd(self):
        """Toggle OSD overlay."""
        self._show_osd = not self._show_osd

    def _toggle_persist(self):
        """Toggle persist (trails) mode."""
        self._persist = not self._persist
        self._persist_action.setChecked(self._persist)
        # Set persist on the OS object (this also syncs auto_clear in V2 OS)
        if self.emulator._os:
            if hasattr(self.emulator._os, 'persist'):
                self.emulator._os.persist = self._persist
            else:
                self.emulator._os.auto_clear = not self._persist
        self._status_bar.showMessage(f"Persist: {'ON' if self._persist else 'OFF'}", 2000)

    def _save_scene(self, scene_num: int):
        """Save current knob positions to a scene."""
        knobs = [self.emulator._os.get_knob(i) for i in range(1, 6)]
        self._scenes[scene_num] = knobs
        self._current_scene = scene_num
        self._status_bar.showMessage(f"Saved Scene {scene_num}", 2000)

    def _load_scene(self, scene_num: int):
        """Load knob positions from a scene."""
        if scene_num in self._scenes:
            knobs = self._scenes[scene_num]
            for i, value in enumerate(knobs, 1):
                self.emulator._os.set_knob(i, value)
            self._current_scene = scene_num
            self._status_bar.showMessage(f"Loaded Scene {scene_num}", 2000)
        else:
            self._status_bar.showMessage(f"Scene {scene_num} not saved", 2000)

    def _select_midi_device(self, name: str):
        """Select and activate MIDI device."""
        try:
            # Update menu checkmarks
            for device_name, action in self._midi_device_actions.items():
                action.setChecked(device_name == name)

            # Activate MIDI device
            if name == "None":
                # Deactivate MIDI
                self._midi_device = None
                self.emulator.settings.midi_device = None
                print("MIDI device: None")
            else:
                success = self.emulator.controller_manager.set_midi_device(name)
                if success:
                    self._midi_device = name
                    self.emulator.settings.midi_device = name
                    print(f"MIDI device connected: {name}")
                else:
                    QMessageBox.warning(self, "MIDI Error", f"Failed to open MIDI device: {name}")
                    # Reset checkmark to None
                    self._midi_device = None
                    if "None" in self._midi_device_actions:
                        self._midi_device_actions["None"].setChecked(True)
        except Exception as e:
            print(f"Error selecting MIDI device: {e}")
            import traceback
            traceback.print_exc()

    def _select_midi_channel(self, channel: str):
        """Select MIDI channel."""
        for ch, action in self._midi_channel_actions.items():
            action.setChecked(ch == channel)

        # Convert to int (-1 for omni)
        if channel == "Omni":
            ch_int = -1  # -1 = omni (all channels)
        else:
            ch_int = int(channel) - 1  # MIDI channels are 0-indexed internally

        self._midi_channel = ch_int
        self.emulator.settings.midi_channel = ch_int
        self.emulator.controller_manager.set_midi_channel(ch_int)
        print(f"MIDI channel: {channel} (internal: {ch_int})")

    def _select_trigger_source(self, source: str):
        """Select trigger source."""
        for src_id, action in self._trigger_actions.items():
            action.setChecked(src_id == source)
        self._trigger_source = source
        self.emulator.settings.trigger_source = source
        print(f"Trigger source: {source}")

    def _process_midi_events(self, events):
        """Process MIDI controller events."""
        from controllers.base import EventType

        for event in events:
            if event.type == EventType.TRIGGER:
                # Note on - update display
                if event.note_number is not None:
                    self._midi_notes[event.note_number] = True

                # Fire trigger if MIDI trigger source selected
                if self._trigger_source == "midi":
                    self.emulator._os.trigger = True

            elif event.type == EventType.NOTE_OFF:
                # Note off - update display
                if event.note_number is not None:
                    self._midi_notes[event.note_number] = False

            elif event.type == EventType.KNOB_CHANGE:
                # CC message - update knob
                if event.knob_index and event.knob_value is not None:
                    self.emulator._os.set_knob(event.knob_index, event.knob_value)
                    self.emulator.settings.set_knob(event.knob_index, event.knob_value)

    def _toggle_link(self):
        """Toggle Ableton Link."""
        if self._link_manager is None:
            try:
                from sync import LinkManager, LINK_AVAILABLE
                if not LINK_AVAILABLE:
                    QMessageBox.information(
                        self, "Ableton Link",
                        "Ableton Link requires the 'aalink' library.\n"
                        "Install with: pip install aalink"
                    )
                    self._link_action.setChecked(False)
                    return
                self._link_manager = LinkManager()
            except ImportError:
                QMessageBox.information(
                    self, "Ableton Link",
                    "Ableton Link requires the 'aalink' library.\n"
                    "Install with: pip install aalink"
                )
                self._link_action.setChecked(False)
                return

        # Toggle Link
        if self._link_enabled:
            self._link_manager.disable()
            self._link_enabled = False
            self.emulator.settings.link_enabled = False
            self._link_peers = 0
            self._link_action.setChecked(False)
            self._status_bar.showMessage("Ableton Link disabled", 2000)
        else:
            if self._link_manager.enable():
                self._link_enabled = True
                self.emulator.settings.link_enabled = True
                self._link_action.setChecked(True)
                self._status_bar.showMessage("Ableton Link enabled", 2000)
            else:
                self._link_action.setChecked(False)
                QMessageBox.warning(self, "Ableton Link", "Failed to enable Link")

    def _update_status(self):
        """Update status bar."""
        mode_name = self.emulator._current_mode.name if self.emulator._current_mode else "None"
        self._mode_label.setText(f"Mode: {mode_name}")
        # Get actual OS version from the OS object (e.g., "v2.1" not "v2")
        os_version = self.emulator._os.os_version if self.emulator._os else "None"
        self._os_label.setText(f"OS: {os_version}")
        self._audio_label.setText(f"Audio: {self.emulator.audio_manager.source_name}")

    def _render_frame(self):
        """Render one frame."""
        try:
            # Update audio
            samples = self.emulator.audio_manager.get_samples()
            self.emulator._os.update_audio(samples)

            # Poll MIDI controller for events
            midi_events = self.emulator.controller_manager.update()
            self._process_midi_events(midi_events)

            # Update Link state if enabled
            if self._link_manager and self._link_enabled:
                link_state = self._link_manager.update()
                self._link_tempo = link_state.tempo
                self._link_peers = link_state.peers

            # Check trigger based on trigger source setting
            if self._trigger_source == "audio":
                # Audio level trigger
                if self.emulator.audio_manager.trigger:
                    self.emulator._os.trigger = True
            # Note: MIDI triggers are handled in _process_midi_events()
            elif self._trigger_source == "link":
                # Link trigger - fires once per beat
                if self._link_manager and self._link_enabled:
                    current_beat = int(self._link_manager.beat)
                    if current_beat != self._link_last_beat:
                        self.emulator._os.trigger = True
                        self._link_last_beat = current_beat

            # Run mode
            if self.emulator._current_mode and self.emulator._current_mode.is_valid:
                # Set screen to our pygame widget's surface
                self.emulator._os.screen = self._pygame_widget.surface
                screen = self._pygame_widget.surface

                # Detect calling convention by inspecting function signature
                # Official C&G v2 modes: setup(screen, etc), draw(screen, etc)
                # Some modes / v3 modes: setup(etc), draw(etc)
                import inspect

                def needs_screen_arg(func):
                    """Check if function expects screen as first argument."""
                    try:
                        sig = inspect.signature(func)
                        params = list(sig.parameters.keys())
                        # If first param is 'screen' or there are 2+ params, it needs screen
                        return len(params) >= 2 or (params and params[0] == 'screen')
                    except (ValueError, TypeError):
                        return False

                # Initialize if needed
                if not self.emulator._mode_initialized:
                    # Set mode_root so modes can load assets from their folder
                    mode_dir = str(self.emulator._current_mode.path.parent)
                    self.emulator._os.mode_root = mode_dir

                    # Reset persist/auto_clear to match UI persist state (not mode's preference)
                    # This prevents modes that set auto_clear=False from affecting other modes
                    if hasattr(self.emulator._os, 'persist'):
                        self.emulator._os.persist = self._persist
                    else:
                        self.emulator._os.auto_clear = not self._persist

                    # Call setup if it exists
                    if self.emulator._current_mode.setup:
                        try:
                            if needs_screen_arg(self.emulator._current_mode.setup):
                                print(f"Calling setup(screen, etc) for {self.emulator._current_mode.name}")
                                self.emulator._current_mode.setup(screen, self.emulator._os)
                            else:
                                print(f"Calling setup(etc) for {self.emulator._current_mode.name}")
                                self.emulator._current_mode.setup(self.emulator._os)
                        except Exception as e:
                            print(f"Mode setup error: {e}")
                            import traceback
                            traceback.print_exc()

                    self.emulator._mode_initialized = True

                # Pre-draw
                self.emulator._os.pre_draw()

                # Draw - check calling convention
                try:
                    if needs_screen_arg(self.emulator._current_mode.draw):
                        self.emulator._current_mode.draw(screen, self.emulator._os)
                    else:
                        self.emulator._current_mode.draw(self.emulator._os)
                except Exception as e:
                    print(f"Mode draw error: {e}")
                    import traceback
                    traceback.print_exc()

                # Save trigger state for OSD display BEFORE post_draw resets it
                # Hold the ON state for ~300ms so it's readable
                if self.emulator._os.trigger:
                    self._trigger_on_until = time.time() + 0.3
                self._trigger_state_for_osd = time.time() < getattr(self, '_trigger_on_until', 0)

                # Post-draw (this resets trigger in the OS layer)
                self.emulator._os.post_draw()
            else:
                # Fallback display
                self._pygame_widget.surface.fill((20, 20, 40))
                font = pygame.font.SysFont("monospace", 24)
                text = font.render("EYESY Emulator - Press Cmd+B for modes", True, (100, 100, 150))
                x = (self._pygame_widget._native_width - text.get_width()) // 2
                self._pygame_widget.surface.blit(text, (x, 300))
                # Still show trigger state even without a mode
                self._trigger_state_for_osd = time.time() < getattr(self, '_trigger_on_until', 0)

            # Reset audio manager trigger state
            self.emulator.audio_manager.reset_trigger()

            # Composite mode surface to display surface (clean copy)
            # This ensures modes never see OSD content
            self._pygame_widget.composite_for_display()

            # Render OSD overlay on display surface (not mode surface)
            if self._show_osd:
                self._render_osd()

            # Render Help overlay on display surface (not mode surface)
            if self._help_visible:
                self._render_help()

            # Update Qt display
            self._pygame_widget.update_display()

            # Update FPS display periodically
            self.emulator.update_fps()
            self._fps_label.setText(f"FPS: {self.emulator._measured_fps:.1f}")

        except Exception as e:
            print(f"Render error: {e}")
            import traceback
            traceback.print_exc()

    def _render_osd(self):
        """Render the OSD overlay on display surface (not mode surface)."""
        surface = self._pygame_widget.display_surface

        # Initialize fonts if needed
        if self._osd_font is None:
            font_path = Path(__file__).parent.parent / "assets" / "fonts" / "JetBrainsMono-Regular.ttf"
            if font_path.exists():
                self._osd_font = pygame.font.Font(str(font_path), 16)
                self._osd_font_small = pygame.font.Font(str(font_path), 12)
            else:
                # Fallback to system font
                self._osd_font = pygame.font.SysFont("monospace", 16)
                self._osd_font_small = pygame.font.SysFont("monospace", 12)

        # Semi-transparent background (wider to prevent text cutoff)
        overlay = pygame.Surface((400, 520), pygame.SRCALPHA)

        y = 10
        line_height = 22
        small_line = 18

        # Mode info (name and index on same line)
        mode = self.emulator._current_mode
        if mode:
            mode_idx = self.emulator.mode_loader.current_index + 1
            mode_count = self.emulator.mode_loader.mode_count
            # Truncate name if needed, then add index
            max_name_len = 22
            name = mode.name[:max_name_len] + "..." if len(mode.name) > max_name_len else mode.name
            mode_text = f"Mode: {name} ({mode_idx} of {mode_count})"
            text = self._osd_font.render(mode_text, True, (255, 255, 255))
            overlay.blit(text, (10, y))
            y += line_height
        else:
            text = self._osd_font.render("Mode: None", True, (255, 255, 255))
            overlay.blit(text, (10, y))
            y += line_height

        # Setlist info (if active)
        active_setlist = self._setlist_manager.active_setlist
        if active_setlist and active_setlist.items:
            setlist_text = f"Setlist: {active_setlist.name} ({self._setlist_index + 1}/{len(active_setlist.items)})"
            text = self._osd_font.render(setlist_text, True, (100, 200, 255))
            overlay.blit(text, (10, y))
            y += line_height

        y += 5

        # Knobs (vertical bars arranged horizontally, on same line as label)
        text = self._osd_font.render("Knobs:", True, (255, 255, 255))
        overlay.blit(text, (10, y))

        # Draw 5 vertical knob bars in a horizontal row
        bar_width = 16
        bar_height = 60
        bar_spacing = 28  # Space between columns
        knob_start_x = 95  # Start after "Knobs:" label with spacing
        knob_y = y + 3  # Visually align with top of "K" in Knobs

        for i in range(1, 6):
            value = self.emulator._os.get_knob(i)
            x_pos = knob_start_x + (i - 1) * (bar_width + bar_spacing)

            # Background bar (empty)
            pygame.draw.rect(overlay, (60, 60, 60),
                           (x_pos, knob_y, bar_width, bar_height))

            # Value bar (filled from bottom)
            fill_height = int(value * bar_height)
            fill_y = knob_y + bar_height - fill_height
            color = (0, 200, 150) if i == self._selected_knob else (0, 150, 100)
            pygame.draw.rect(overlay, color,
                           (x_pos, fill_y, bar_width, fill_height))

            # Border if selected
            if i == self._selected_knob:
                pygame.draw.rect(overlay, (255, 255, 255),
                               (x_pos, knob_y, bar_width, bar_height), 1)

            # Value label below bar (centered)
            val_text = self._osd_font_small.render(f"{value:.2f}", True, (180, 180, 180))
            text_width = val_text.get_width()
            text_x = x_pos + (bar_width - text_width) // 2
            overlay.blit(val_text, (text_x, knob_y + bar_height + 2))

        y = knob_y + bar_height + small_line + 5  # Account for visual offset

        # Input Level
        level = self.emulator.audio_manager.peak_level
        text = self._osd_font.render("Input Level:", True, (255, 255, 255))
        overlay.blit(text, (10, y))
        y += line_height
        # Level bar
        pygame.draw.rect(overlay, (60, 60, 60), (15, y, 200, 12))
        level_width = int(level * 200)
        level_color = (0, 255, 0) if level < 0.7 else ((255, 255, 0) if level < 0.9 else (255, 0, 0))
        pygame.draw.rect(overlay, level_color, (15, y, level_width, 12))
        y += small_line + 5

        # Trigger indicator (uses saved state from before reset)
        trig_text = "Trigger: "
        trig_active = getattr(self, '_trigger_state_for_osd', False)
        trig_state = "ON" if trig_active else "OFF"
        text = self._osd_font.render(trig_text, True, (255, 255, 255))
        overlay.blit(text, (10, y))
        state_color = (0, 255, 0) if trig_active else (100, 100, 100)
        state_text = self._osd_font.render(trig_state, True, state_color)
        overlay.blit(state_text, (100, y))
        y += line_height

        # Input Gain
        gain = self.emulator.audio_manager.gain
        text = self._osd_font.render(f"Input Gain: {int(gain * 100)}%", True, (255, 255, 255))
        overlay.blit(text, (10, y))
        y += line_height

        # Trigger Source
        src_names = {"audio": "Audio Level", "midi": "MIDI Note", "link": "Ableton Link"}
        src_name = src_names.get(self._trigger_source, self._trigger_source)
        text = self._osd_font.render(f"Trigger Src: {src_name}", True, (255, 255, 255))
        overlay.blit(text, (10, y))
        y += line_height

        # MIDI Device
        midi_dev = self._midi_device if self._midi_device else "None"
        text = self._osd_font.render(f"MIDI Device: {midi_dev}", True, (255, 255, 255))
        overlay.blit(text, (10, y))
        y += line_height

        # MIDI Channel
        ch_text = "Omni" if self._midi_channel == -1 else str(self._midi_channel + 1)
        text = self._osd_font.render(f"MIDI Ch: {ch_text}", True, (255, 255, 255))
        overlay.blit(text, (10, y))
        y += line_height

        # Scene
        scene_text = f"Scene {self._current_scene}" if self._current_scene > 0 else "No Scene"
        text = self._osd_font.render(f"Scene: {scene_text}", True, (255, 255, 255))
        overlay.blit(text, (10, y))
        y += line_height

        # Persist
        persist_color = (0, 255, 0) if self._persist else (100, 100, 100)
        text = self._osd_font.render("Persist: ", True, (255, 255, 255))
        overlay.blit(text, (10, y))
        persist_text = self._osd_font.render("ON" if self._persist else "OFF", True, persist_color)
        overlay.blit(persist_text, (90, y))
        y += line_height

        # LINK Connected
        link_color = (0, 255, 0) if self._link_enabled else (100, 100, 100)
        link_status = f"Yes ({self._link_peers} peers)" if self._link_enabled else "No"
        text = self._osd_font.render("LINK: ", True, (255, 255, 255))
        overlay.blit(text, (10, y))
        link_text = self._osd_font.render(link_status, True, link_color)
        overlay.blit(link_text, (60, y))
        y += line_height

        # LINK Tempo (only show if Link is enabled)
        if self._link_enabled:
            tempo_text = self._osd_font.render(f"Tempo: {self._link_tempo:.1f} BPM", True, (255, 255, 255))
            overlay.blit(tempo_text, (10, y))
            y += line_height

        # OS Version
        os_ver = self.emulator._os.os_version if self.emulator._os else "?"
        text = self._osd_font.render(f"OS: {os_ver}", True, (255, 255, 255))
        overlay.blit(text, (10, y))
        y += line_height

        # MIDI Notes visualization (4-row grid, 32 notes per row)
        y += 10
        text = self._osd_font_small.render("MIDI Notes:", True, (180, 180, 180))
        overlay.blit(text, (10, y))
        y += small_line + 5  # Extra spacing before grid

        # Draw 128 MIDI notes as a 4x32 grid
        notes_per_row = 32
        note_width = 9
        note_height = 8
        row_spacing = 2
        grid_x = 10  # Align with text

        for note in range(128):
            row = note // notes_per_row
            col = note % notes_per_row
            x_pos = grid_x + col * note_width
            y_pos = y + row * (note_height + row_spacing)

            # Determine color based on note type and state
            note_in_octave = note % 12
            is_black = note_in_octave in [1, 3, 6, 8, 10]

            if self._midi_notes[note]:
                box_color = (0, 255, 0)  # Green for active
            elif is_black:
                box_color = (80, 80, 80)  # Darker for black keys
            else:
                box_color = (50, 50, 50)  # Dark for white keys

            pygame.draw.rect(overlay, box_color,
                           (x_pos, y_pos, note_width - 1, note_height))

        y += 4 * (note_height + row_spacing) + 3

        # Draw overlay on surface with fully opaque background
        # This ensures OSD is crisp regardless of mode's auto_clear/persist settings
        overlay_height = y + 10

        # Draw solid black background (no transparency) so mode effects can't bleed through
        pygame.draw.rect(surface, (0, 0, 0), (20, 20, 400, overlay_height))

        # Blit the text overlay directly (text is already on SRCALPHA surface)
        surface.blit(overlay, (20, 20))

    def _render_help(self):
        """Render the keyboard shortcuts help overlay on display surface."""
        if not self._help_visible:
            return

        surface = self._pygame_widget.display_surface

        # Initialize fonts if needed (same as OSD)
        if self._osd_font is None:
            font_path = Path(__file__).parent.parent / "assets" / "fonts" / "JetBrainsMono-Regular.ttf"
            if font_path.exists():
                self._osd_font = pygame.font.Font(str(font_path), 16)
                self._osd_font_small = pygame.font.Font(str(font_path), 12)
            else:
                self._osd_font = pygame.font.SysFont("monospace", 16)
                self._osd_font_small = pygame.font.SysFont("monospace", 12)

        # Two-column layout for keyboard shortcuts
        overlay_width = 480
        overlay_height = 280
        overlay = pygame.Surface((overlay_width, overlay_height), pygame.SRCALPHA)

        # Position: centered on screen
        screen_w, screen_h = surface.get_size()
        overlay_x = (screen_w - overlay_width) // 2
        overlay_y = (screen_h - overlay_height) // 2

        y = 10
        line_height = 20
        col1_x = 15
        col2_x = 250

        # Title
        title = self._osd_font.render("KEYBOARD SHORTCUTS", True, (255, 255, 255))
        overlay.blit(title, (col1_x, y))
        close_hint = self._osd_font_small.render("Press ? to close", True, (150, 150, 150))
        overlay.blit(close_hint, (overlay_width - 120, y + 2))
        y += line_height + 10

        # Divider line
        pygame.draw.line(overlay, (100, 100, 100), (10, y), (overlay_width - 10, y))
        y += 10

        # Left column: Navigation, Knobs, Display
        left_sections = [
            ("NAVIGATION", [
                ("\u2190 \u2192", "Mode prev/next"),
                ("[ ]", "Setlist nav"),
            ]),
            ("KNOBS", [
                ("1-5", "Select knob"),
                ("\u2191 \u2193", "Adjust value"),
            ]),
            ("DISPLAY", [
                ("Tab", "Toggle OSD"),
                ("Cmd+R", "Reload mode"),
            ]),
        ]

        # Right column: Audio & Visual, Scenes
        right_sections = [
            ("AUDIO & VISUAL", [
                ("Space", "Trigger"),
                ("+ -", "Gain"),
                ("P", "Persist/trails"),
                ("S", "Screenshot"),
            ]),
            ("SCENES", [
                ("Shift+1-4", "Save scene"),
                ("Ctrl+1-4", "Load scene"),
            ]),
        ]

        # Render left column
        left_y = y
        for section_name, items in left_sections:
            section_text = self._osd_font_small.render(section_name, True, (0, 180, 140))
            overlay.blit(section_text, (col1_x, left_y))
            left_y += line_height
            for key, desc in items:
                key_text = self._osd_font_small.render(f"{key:12}", True, (200, 200, 200))
                overlay.blit(key_text, (col1_x + 10, left_y))
                desc_text = self._osd_font_small.render(desc, True, (150, 150, 150))
                overlay.blit(desc_text, (col1_x + 90, left_y))
                left_y += line_height
            left_y += 5  # Section spacing

        # Render right column
        right_y = y
        for section_name, items in right_sections:
            section_text = self._osd_font_small.render(section_name, True, (0, 180, 140))
            overlay.blit(section_text, (col2_x, right_y))
            right_y += line_height
            for key, desc in items:
                key_text = self._osd_font_small.render(f"{key:12}", True, (200, 200, 200))
                overlay.blit(key_text, (col2_x + 10, right_y))
                desc_text = self._osd_font_small.render(desc, True, (150, 150, 150))
                overlay.blit(desc_text, (col2_x + 90, right_y))
                right_y += line_height
            right_y += 5  # Section spacing

        # Draw solid black background
        pygame.draw.rect(surface, (0, 0, 0), (overlay_x, overlay_y, overlay_width, overlay_height))

        # Border
        pygame.draw.rect(surface, (80, 80, 80), (overlay_x, overlay_y, overlay_width, overlay_height), 1)

        # Blit overlay
        surface.blit(overlay, (overlay_x, overlay_y))

    def start(self):
        """Start the render loop."""
        self._update_status()

        # Restore saved MIDI device connection
        if self._midi_device:
            success = self.emulator.controller_manager.set_midi_device(self._midi_device)
            if success:
                print(f"Restored MIDI device: {self._midi_device}")
                # Update menu checkmarks
                if hasattr(self, '_midi_device_actions'):
                    for name, action in self._midi_device_actions.items():
                        action.setChecked(name == self._midi_device)
            else:
                print(f"Failed to restore MIDI device: {self._midi_device}")
                self._midi_device = None

        # Restore saved MIDI channel
        if self._midi_channel != -1:
            self.emulator.controller_manager.set_midi_channel(self._midi_channel)

        # Restore Link if it was enabled
        if self._link_enabled and self._link_manager:
            if self._link_manager.enable():
                print("Restored Ableton Link")
            else:
                self._link_enabled = False
                self._link_action.setChecked(False)

        fps = self.emulator.settings.fps
        self._timer.start(1000 // fps)  # Convert FPS to milliseconds

    def stop(self):
        """Stop the render loop."""
        self._timer.stop()

    def showEvent(self, event):
        """Set up native macOS aspect ratio constraint when window is shown."""
        super().showEvent(event)
        self._setup_macos_aspect_ratio()

    def _setup_macos_aspect_ratio(self):
        """Use macOS native API to constrain window to 16:9 aspect ratio."""
        try:
            from AppKit import NSSize
            from Cocoa import NSApplication
            import objc

            # Get native window ID from Qt
            win_id = int(self.winId())

            # Find the NSWindow corresponding to this Qt window
            ns_app = NSApplication.sharedApplication()
            ns_window = None

            for window in ns_app.windows():
                if window.windowNumber() == win_id:
                    ns_window = window
                    break

            # Fallback: try to find by title if windowNumber didn't work
            if ns_window is None:
                for window in ns_app.windows():
                    if window.title() == self.windowTitle():
                        ns_window = window
                        break

            if ns_window:
                # Set content aspect ratio to 16:9
                ns_window.setContentAspectRatio_(NSSize(16, 9))
                print("macOS native 16:9 aspect ratio constraint enabled")
            else:
                print("Could not find native window for aspect ratio constraint")

        except ImportError as e:
            print(f"PyObjC not available - aspect ratio constraint disabled: {e}")
        except Exception as e:
            print(f"Could not set aspect ratio constraint: {e}")

    def event(self, event):
        """Override to intercept Tab and ? keys before Qt's focus handling."""
        from PyQt6.QtCore import QEvent
        if event.type() == QEvent.Type.KeyPress:
            key = event.key()
            if key == Qt.Key.Key_Tab:
                self._toggle_osd()
                return True  # Event fully handled, don't propagate
            elif key == Qt.Key.Key_Question:  # ? key (Shift+/)
                self._toggle_help()
                return True
        return super().event(event)

    def _toggle_help(self):
        """Toggle the help overlay visibility."""
        self._help_visible = not self._help_visible

    def keyPressEvent(self, event):
        """Handle keyboard input."""
        key = event.key()
        modifiers = event.modifiers()

        # P toggles persist (trails)
        if key == Qt.Key.Key_P and modifiers == Qt.KeyboardModifier.NoModifier:
            self._toggle_persist()
            return

        # S saves screenshot
        if key == Qt.Key.Key_S and modifiers == Qt.KeyboardModifier.NoModifier:
            self._capture_screen()
            return

        # +/- or =/- adjust input gain
        if key == Qt.Key.Key_Equal or key == Qt.Key.Key_Plus:
            gain = min(2.0, self.emulator.audio_manager.gain + 0.1)
            self.emulator.audio_manager.gain = gain
            self.emulator.settings.audio_gain = gain
            self._status_bar.showMessage(f"Gain: {gain:.1f}", 2000)
            return
        elif key == Qt.Key.Key_Minus:
            gain = max(0.0, self.emulator.audio_manager.gain - 0.1)
            self.emulator.audio_manager.gain = gain
            self.emulator.settings.audio_gain = gain
            self._status_bar.showMessage(f"Gain: {gain:.1f}", 2000)
            return

        # Scene shortcuts: Shift+1-4 to save, Ctrl+1-4 to load
        if Qt.Key.Key_1 <= key <= Qt.Key.Key_4:
            scene_num = key - Qt.Key.Key_1 + 1
            if modifiers & Qt.KeyboardModifier.ShiftModifier:
                self._save_scene(scene_num)
                return
            elif modifiers & Qt.KeyboardModifier.ControlModifier:
                self._load_scene(scene_num)
                return

        # Number keys 1-5 select knobs (no modifiers)
        if Qt.Key.Key_1 <= key <= Qt.Key.Key_5 and modifiers == Qt.KeyboardModifier.NoModifier:
            self._selected_knob = key - Qt.Key.Key_1 + 1
            return

        # Arrow keys adjust selected knob
        if key == Qt.Key.Key_Up:
            value = self.emulator._os.get_knob(self._selected_knob)
            new_value = min(1.0, value + 0.02)
            self.emulator._os.set_knob(self._selected_knob, new_value)
            self.emulator.settings.set_knob(self._selected_knob, new_value)
            return
        elif key == Qt.Key.Key_Down:
            value = self.emulator._os.get_knob(self._selected_knob)
            new_value = max(0.0, value - 0.02)
            self.emulator._os.set_knob(self._selected_knob, new_value)
            self.emulator.settings.set_knob(self._selected_knob, new_value)
            return

        # Space for trigger
        if key == Qt.Key.Key_Space:
            self.emulator._os.trigger = True
            self.emulator.audio_manager.fire_manual_trigger()
            return

        # Left/Right for mode navigation
        if key == Qt.Key.Key_Left:
            mode = self.emulator.mode_loader.previous_mode()
            if mode:
                self.emulator._current_mode = mode
                self.emulator._os.mode = mode.name
                self.emulator._mode_initialized = False
                self._update_status()
            return
        elif key == Qt.Key.Key_Right:
            mode = self.emulator.mode_loader.next_mode()
            if mode:
                self.emulator._current_mode = mode
                self.emulator._os.mode = mode.name
                self.emulator._mode_initialized = False
                self._update_status()
            return

        # [ and ] for setlist navigation
        if key == Qt.Key.Key_BracketLeft:
            if self._setlist_prev():
                setlist = self._setlist_manager.active_setlist
                self._status_bar.showMessage(
                    f"Setlist: {self._setlist_index + 1}/{len(setlist.items)}",
                    2000
                )
            return
        elif key == Qt.Key.Key_BracketRight:
            if self._setlist_next():
                setlist = self._setlist_manager.active_setlist
                self._status_bar.showMessage(
                    f"Setlist: {self._setlist_index + 1}/{len(setlist.items)}",
                    2000
                )
            return

        # Escape exits fullscreen or quits
        if key == Qt.Key.Key_Escape:
            if self._is_fullscreen:
                self._toggle_fullscreen()
            else:
                self.close()
            return

        super().keyPressEvent(event)

    def resizeEvent(self, event):
        """Handle window resize - save size to settings."""
        super().resizeEvent(event)
        # Don't save if fullscreen (we want to restore windowed size)
        if not self._is_fullscreen:
            size = event.size()
            self.emulator.settings.display_width = size.width()
            self.emulator.settings.display_height = size.height()

    def closeEvent(self, event):
        """Handle window close."""
        self.stop()
        self.emulator.audio_manager.stop()
        self.emulator.controller_manager.stop_all()
        self.emulator.settings.save()
        event.accept()


def run_qt_app(emulator) -> int:
    """Run the Qt application."""
    app = QApplication(sys.argv)
    app.setApplicationName("EYESY Emulator")
    app.setOrganizationName("EYESY")

    window = EyesyMainWindow(emulator)
    window.show()
    window.start()

    return app.exec()
