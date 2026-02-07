"""PyQt6 main window with native macOS menus and embedded pygame."""
import html
import os
import shutil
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
    QGroupBox, QCheckBox, QMessageBox, QScrollArea, QGridLayout, QProgressBar,
    QInputDialog, QLineEdit, QFileDialog, QStyledItemDelegate,
    QStyleOptionViewItem, QStyle, QSizePolicy, QButtonGroup, QRadioButton
)
from PyQt6.QtCore import Qt, QTimer, QThread, pyqtSignal, QSize
from PyQt6.QtGui import (
    QImage, QPixmap, QAction, QKeySequence, QSurfaceFormat, QColor,
    QTextDocument, QAbstractTextDocumentLayout, QPalette
)

import pygame

# Optional Syphon support (macOS only, for VJ app integration)
try:
    import syphon
    from syphon.utils.numpy import copy_image_to_mtl_texture
    from syphon.utils.raw import create_mtl_texture
    SYPHON_AVAILABLE = True
except ImportError:
    SYPHON_AVAILABLE = False

# Optional NDI support (network video output for OBS, Resolume, broadcast)
try:
    from cyndilib.sender import Sender as NdiSender
    from cyndilib.video_frame import VideoSendFrame as NdiVideoFrame
    from cyndilib import FourCC as NdiFourCC
    NDI_AVAILABLE = True
except ImportError:
    NDI_AVAILABLE = False

# Optional Virtual Camera support (system webcam for Zoom, OBS, streaming)
try:
    import pyvirtualcam
    VIRTUALCAM_AVAILABLE = True
except ImportError:
    VIRTUALCAM_AVAILABLE = False

from ui.github_browser import GitHubBrowserDialog, GitHubFetcher, ModeDownloader, GITHUB_REPOS
from ui.patchstorage_browser import PatchstorageBrowserDialog, RichTextDelegate
from ui.scene_manager import SceneManager, Scene, SceneCollection
from ui.hardware_import_dialog import HardwareImportDialog
from ui.sync_official_db_dialog import SyncOfficialDbDialog
from core.mode_registry import ModeRegistry
from version import __version__


def get_asset_path(relative_path: str) -> Path:
    """Get path to an asset file, handling both dev and packaged app modes.

    In development: assets/ is at repo root (parent of ui/)
    In packaged app: assets/ is at Contents/Resources/assets/
    """
    # Try development path first (ui/ is inside repo root)
    dev_path = Path(__file__).parent.parent / relative_path
    if dev_path.exists():
        return dev_path

    # Try packaged app path (Contents/Resources/)
    if getattr(sys, 'frozen', False):
        # In py2app, __file__ is in lib/python3.9/ui/
        # Assets are at Contents/Resources/assets/
        import sys as _sys
        # Go up from lib/python3.9/ui/ to Resources/
        resources_path = Path(__file__).parent.parent.parent.parent / relative_path
        if resources_path.exists():
            return resources_path

    return dev_path  # Return dev path even if doesn't exist (for error messages)


# OS version colors (matches GitHub/Patchstorage browsers)
OS_COLOR_V2 = "#2e8b57"  # Sea green
OS_COLOR_V3 = "#4169e1"  # Royal blue
OS_COLOR_MIXED = "#d4a017"  # Amber/gold - warning for mixed v2/v3 setlists


class VariableHeightRichTextDelegate(QStyledItemDelegate):
    """Rich text delegate that calculates height based on wrapped content."""

    def paint(self, painter, option, index):
        options = QStyleOptionViewItem(option)
        self.initStyleOption(options, index)

        # Clear text from options so default painting doesn't draw it
        options.text = ""

        # Draw the background and focus rect using style
        style = options.widget.style() if options.widget else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, options, painter, options.widget)

        # Get the text and create a document
        doc = QTextDocument()
        doc.setHtml(index.data(Qt.ItemDataRole.DisplayRole) or "")

        # Use the full item rect with padding
        text_rect = option.rect.adjusted(6, 4, -6, -4)
        doc.setTextWidth(text_rect.width())

        painter.save()
        painter.translate(text_rect.topLeft())

        # Draw the rich text
        ctx = QAbstractTextDocumentLayout.PaintContext()
        if option.state & QStyle.StateFlag.State_Selected:
            ctx.palette.setColor(QPalette.ColorRole.Text, option.palette.color(
                QPalette.ColorGroup.Active, QPalette.ColorRole.HighlightedText
            ))
        doc.documentLayout().draw(painter, ctx)
        painter.restore()

    def sizeHint(self, option, index):
        # Calculate actual height needed for wrapped text
        doc = QTextDocument()
        doc.setHtml(index.data(Qt.ItemDataRole.DisplayRole) or "")

        # Use available width minus padding
        width = option.rect.width() if option.rect.width() > 0 else 200
        doc.setTextWidth(width - 12)  # Account for left/right padding

        # Return height based on content plus padding
        height = int(doc.size().height()) + 8  # 4px top + 4px bottom padding
        return QSize(width, max(height, 28))  # Minimum height of 28px


class PygameWidget(QWidget):
    """Widget that displays pygame surface with aspect ratio preservation."""

    # Native EYESY resolution (modes always render at this size)
    NATIVE_WIDTH = 1280
    NATIVE_HEIGHT = 720
    ASPECT_RATIO = NATIVE_WIDTH / NATIVE_HEIGHT  # 16:9

    def __init__(self, width: int = 1280, height: int = 720, parent=None, main_window=None):
        super().__init__(parent)
        self._main_window = main_window

        # Store native dimensions for the pygame surface
        self._native_width = self.NATIVE_WIDTH
        self._native_height = self.NATIVE_HEIGHT
        self._image: Optional[QImage] = None
        self._scaled_image: Optional[QImage] = None

        # Prevent Tab key from being consumed by Qt focus system
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # Enable mouse tracking for hover detection (even without button pressed)
        self.setMouseTracking(True)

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

    def set_main_window(self, main_window):
        """Set reference to main window for mouse event delegation."""
        self._main_window = main_window

    def set_native_resolution(self, width: int, height: int):
        """Change the native rendering resolution.

        This recreates the pygame surfaces at the new resolution.
        Modes will render at this size, then be scaled to the window.

        Args:
            width: Native width in pixels
            height: Native height in pixels
        """
        self._native_width = width
        self._native_height = height

        # Update class constants for compatibility
        PygameWidget.NATIVE_WIDTH = width
        PygameWidget.NATIVE_HEIGHT = height
        PygameWidget.ASPECT_RATIO = width / height

        # Recreate surfaces at new resolution
        self._mode_surface = pygame.Surface((width, height))
        self._mode_surface.fill((0, 0, 0))
        self._display_surface = pygame.Surface((width, height))
        self._display_surface.fill((0, 0, 0))

    def _transform_mouse_coords(self, qt_x: float, qt_y: float) -> tuple:
        """Transform Qt window coords to native resolution coords."""
        scale_x = self._native_width / self.width()
        scale_y = self._native_height / self.height()
        return int(qt_x * scale_x), int(qt_y * scale_y)

    def mousePressEvent(self, event):
        """Handle mouse press - delegate to main window."""
        if self._main_window:
            native_x, native_y = self._transform_mouse_coords(
                event.position().x(), event.position().y())
            self._main_window.handle_mouse_press(native_x, native_y, event.button())

    def mouseMoveEvent(self, event):
        """Handle mouse move - delegate to main window."""
        if self._main_window:
            native_x, native_y = self._transform_mouse_coords(
                event.position().x(), event.position().y())
            self._main_window.handle_mouse_move(native_x, native_y)

    def mouseReleaseEvent(self, event):
        """Handle mouse release - delegate to main window."""
        if self._main_window:
            native_x, native_y = self._transform_mouse_coords(
                event.position().x(), event.position().y())
            self._main_window.handle_mouse_release(native_x, native_y, event.button())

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

            # Draw scaled image to fill widget (window is constrained to resolution aspect ratio by macOS)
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

        # Gain slider (display 0-200%, exponential curve applied internally)
        self.gain_slider = QSlider(Qt.Orientation.Horizontal)
        self.gain_slider.setRange(0, 200)
        self.gain_slider.setValue(int(gain * 100))
        self.gain_label = QLabel(f"{int(gain * 100)}%")
        self.gain_label.setMinimumWidth(45)
        self.gain_slider.valueChanged.connect(self._on_gain_changed)
        gain_layout = QHBoxLayout()
        gain_layout.setContentsMargins(0, 0, 0, 0)
        gain_layout.addWidget(self.gain_slider)
        gain_layout.addWidget(self.gain_label)
        gain_widget = QWidget()
        gain_widget.setLayout(gain_layout)
        layout.addRow("Input Gain:", gain_widget)

        # Threshold slider
        self.threshold_slider = QSlider(Qt.Orientation.Horizontal)
        self.threshold_slider.setRange(0, 100)
        self.threshold_slider.setValue(int(threshold * 100))
        self.threshold_label = QLabel(f"{int(threshold * 100)}%")
        self.threshold_label.setMinimumWidth(45)
        self.threshold_slider.valueChanged.connect(self._on_threshold_changed)
        threshold_layout = QHBoxLayout()
        threshold_layout.setContentsMargins(0, 0, 0, 0)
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

    def _on_gain_changed(self, value: int):
        """Update gain label and apply live preview."""
        self.gain_label.setText(f"{value}%")
        if self._audio_manager:
            self._audio_manager.gain = value / 100.0

    def _on_threshold_changed(self, value: int):
        """Update threshold label and apply live preview."""
        self.threshold_label.setText(f"{value}%")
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
            'gain': self.gain_slider.value() / 100.0,  # Display value (0.0-2.0)
            'threshold': self.threshold_slider.value() / 100.0,
        }


class AboutDialog(QDialog):
    """Standard macOS About dialog for the application."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About Pysey")
        self.setModal(True)
        self.setFixedWidth(420)

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(30, 24, 30, 24)

        # App icon (128x128)
        icon_path = get_asset_path("assets/AppIcon.iconset/icon_128x128.png")
        if icon_path.exists():
            icon_label = QLabel()
            icon_label.setPixmap(QPixmap(str(icon_path)))
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(icon_label)
            layout.addSpacing(8)

        # App name and version (centered)
        name_label = QLabel("Pysey")
        name_label.setStyleSheet("font-size: 20px; font-weight: bold;")
        name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(name_label)

        version_label = QLabel(f"Version {__version__}")
        version_label.setStyleSheet("font-size: 13px; color: #888888;")
        version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(version_label)

        layout.addSpacing(8)

        # Description
        description = QLabel(
            "A real-time video synthesizer for macOS.\n\n"
            "Compatible with EYESY\u2122 and ETC visual modes\n"
            "by Critter & Guitari\u00ae."
        )
        description.setStyleSheet("font-size: 12px;")
        description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(description)

        layout.addSpacing(8)

        # Author and website
        author_label = QLabel("by Martin Defatte")
        author_label.setStyleSheet("font-size: 12px;")
        author_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(author_label)

        website_label = QLabel('<a href="https://pysey-synth.com?utm_source=pysey&utm_medium=desktop-app&utm_campaign=about-window" style="color: #4a9eff;">pysey-synth.com</a>')
        website_label.setStyleSheet("font-size: 12px;")
        website_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        website_label.setOpenExternalLinks(True)
        layout.addWidget(website_label)

        layout.addSpacing(12)

        # Copyright and license
        copyright_label = QLabel("© 2026 Martin Defatte")
        copyright_label.setStyleSheet("font-size: 11px; color: #888888;")
        copyright_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(copyright_label)

        license_label = QLabel(
            'Licensed under <a href="https://www.gnu.org/licenses/gpl-3.0.html" style="color: #4a9eff;">GNU GPL v3</a>'
        )
        license_label.setStyleSheet("font-size: 11px; color: #888888;")
        license_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        license_label.setOpenExternalLinks(True)
        layout.addWidget(license_label)

        layout.addSpacing(8)

        # Trademark disclaimer
        trademark_label = QLabel(
            "EYESY\u2122 is a trademark of Critter & Guitari\u00ae.\n"
            "This project is not affiliated with or endorsed by\n"
            "Critter & Guitari."
        )
        trademark_label.setStyleSheet("font-size: 10px; color: #666666;")
        trademark_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(trademark_label)

        layout.addSpacing(12)

        # Acknowledgments button
        ack_button = QPushButton("Acknowledgments")
        ack_button.setFixedWidth(140)
        ack_button.clicked.connect(self._show_acknowledgments)
        ack_layout = QHBoxLayout()
        ack_layout.addStretch()
        ack_layout.addWidget(ack_button)
        ack_layout.addStretch()
        layout.addLayout(ack_layout)

        self.adjustSize()

    def _show_acknowledgments(self):
        """Show acknowledgments dialog."""
        ack_text = (
            "<b>Acknowledgments</b><br><br>"
            "<b>Critter & Guitari\u00ae</b><br>"
            "Creator of the EYESY\u2122 video synthesizer hardware and software.<br>"
            '<a href="https://www.critterandguitari.com/">critterandguitari.com</a><br><br>'
            "<b>JetBrains</b><br>"
            "JetBrains Mono font (SIL Open Font License).<br><br>"
            "<b>Open Source Libraries</b><br>"
            "pygame, PyQt6, numpy, sounddevice, mido, and others.<br>"
            "See THIRD-PARTY-LICENSES.md for full details."
        )
        msg = QMessageBox(self)
        msg.setWindowTitle("Acknowledgments")
        msg.setTextFormat(Qt.TextFormat.RichText)
        msg.setText(ack_text)
        msg.setStandardButtons(QMessageBox.StandardButton.Ok)
        msg.exec()


class HardwareSettingsDialog(QDialog):
    """Dialog for configuring hardware connection credentials.

    Stores SSH connection settings for EYESY hardware:
    - Host: eyesy.local (mDNS) or IP address
    - Username: music (default)
    - Password: music (default)
    """

    def __init__(self, os_version: str, settings, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"EYESY {os_version} Connection Settings")
        self.setModal(True)
        self.setMinimumWidth(350)
        self._os_version = os_version
        self._settings = settings

        layout = QFormLayout(self)

        # Host input
        self.host_input = QLineEdit()
        self.host_input.setText(getattr(settings, f"hardware_{os_version}_host"))
        self.host_input.setPlaceholderText("eyesy.local or IP address")
        self.host_input.setMinimumWidth(220)
        layout.addRow("Host:", self.host_input)

        # Username input
        self.username_input = QLineEdit()
        self.username_input.setText(getattr(settings, f"hardware_{os_version}_username"))
        self.username_input.setMinimumWidth(220)
        layout.addRow("Username:", self.username_input)

        # Password input with toggle
        self.password_input = QLineEdit()
        self.password_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_input.setText(getattr(settings, f"hardware_{os_version}_password"))
        self.password_input.setMinimumWidth(220)
        layout.addRow("Password:", self.password_input)

        # Show password checkbox
        show_pw = QCheckBox("Show password")
        show_pw.toggled.connect(lambda checked: self.password_input.setEchoMode(
            QLineEdit.EchoMode.Normal if checked else QLineEdit.EchoMode.Password
        ))
        layout.addRow("", show_pw)

        # Info label
        info_label = QLabel("Default credentials: music / music")
        info_label.setStyleSheet("color: gray; font-size: 11px;")
        layout.addRow("", info_label)

        # Buttons
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def get_values(self) -> Dict:
        """Return the entered values."""
        return {
            'host': self.host_input.text().strip(),
            'username': self.username_input.text().strip(),
            'password': self.password_input.text(),
        }


class V3ScenePushDialog(QDialog):
    """Dialog for selecting v3 scene push mode.

    Shows device scene count, local scene count, and options for:
    - Append: Add scenes after existing ones
    - Merge: Skip duplicates, add new only
    - Replace: Delete all existing, upload fresh
    """

    def __init__(
        self,
        connection,  # V3HardwareConnection
        scenes_data: List[dict],
        host: str,
        parent=None
    ):
        super().__init__(parent)
        self.setWindowTitle("Push Scenes to v3 Hardware")
        self.setModal(True)
        self.setMinimumWidth(400)

        self._connection = connection
        self._scenes_data = scenes_data
        self._host = host
        self._device_scenes = []
        self._device_count = 0
        self._max_scene_number = 0
        self._duplicate_count = 0
        self._selected_mode = None

        self._setup_ui()
        self._fetch_device_state()

    def _setup_ui(self):
        """Build the dialog UI."""
        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Header info
        info_layout = QFormLayout()
        info_layout.setSpacing(6)

        self._device_label = QLabel(self._host)
        info_layout.addRow("Device:", self._device_label)

        self._device_count_label = QLabel("Loading...")
        info_layout.addRow("Scenes on device:", self._device_count_label)

        self._local_count_label = QLabel(str(len(self._scenes_data)))
        info_layout.addRow("Scenes to push:", self._local_count_label)

        layout.addLayout(info_layout)

        # Separator
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(line)

        # Push mode selection
        mode_label = QLabel("Push Mode:")
        mode_label.setStyleSheet("font-weight: bold;")
        layout.addWidget(mode_label)

        self._mode_group = QButtonGroup(self)

        # Append option (default)
        self._append_radio = QRadioButton("Append")
        self._append_radio.setChecked(True)
        self._mode_group.addButton(self._append_radio)
        layout.addWidget(self._append_radio)

        # Merge option
        self._merge_radio = QRadioButton("Merge")
        self._mode_group.addButton(self._merge_radio)
        layout.addWidget(self._merge_radio)

        # Replace option (with warning styling)
        self._replace_radio = QRadioButton("Replace All")
        self._replace_radio.setStyleSheet("color: #e74c3c;")  # Red warning color
        self._mode_group.addButton(self._replace_radio)
        layout.addWidget(self._replace_radio)

        # Help text (updates based on selection)
        self._help_label = QLabel()
        self._help_label.setWordWrap(True)
        self._help_label.setStyleSheet("color: #888; font-size: 11px; padding-left: 20px;")
        layout.addWidget(self._help_label)

        # Connect radio button changes
        self._mode_group.buttonClicked.connect(self._update_help_text)

        # Spacer
        layout.addStretch()

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self._cancel_btn)

        self._push_btn = QPushButton("Push")
        self._push_btn.setDefault(True)
        self._push_btn.setEnabled(False)  # Disabled until device state loaded
        self._push_btn.clicked.connect(self.accept)
        button_layout.addWidget(self._push_btn)

        layout.addLayout(button_layout)

    def _fetch_device_state(self):
        """Fetch scene count and fingerprints from device."""
        try:
            # Get device scenes
            self._device_scenes = self._connection.get_device_scenes()
            self._device_count = len(self._device_scenes)
            self._max_scene_number = self._connection.get_max_scene_number()

            # Compute duplicate count for merge preview
            device_fingerprints = {s['fingerprint'] for s in self._device_scenes}
            self._duplicate_count = 0
            for scene in self._scenes_data:
                # Normalize for fingerprinting
                normalized = {
                    'mode': scene.get('mode', ''),
                    'knob1': scene.get('knob1', 0.5),
                    'knob2': scene.get('knob2', 0.5),
                    'knob3': scene.get('knob3', 0.5),
                    'knob4': scene.get('knob4', 0.5),
                    'knob5': scene.get('knob5', 0.5),
                    'auto_clear': scene.get('auto_clear', not scene.get('persist', False)),
                    'fg_palette': scene.get('fg_palette', 0),
                    'bg_palette': scene.get('bg_palette', 0),
                }
                fp = self._connection.compute_scene_fingerprint(normalized)
                if fp in device_fingerprints:
                    self._duplicate_count += 1

            self._update_labels()
            self._push_btn.setEnabled(True)

        except Exception as e:
            self._device_count_label.setText(f"Error: {e}")
            self._device_count_label.setStyleSheet("color: #e74c3c;")

    def _update_labels(self):
        """Update labels with device state info."""
        self._device_count_label.setText(str(self._device_count))

        local_count = len(self._scenes_data)
        new_count = local_count - self._duplicate_count

        # Update radio button labels with specific numbers
        if self._device_count == 0:
            self._append_radio.setText(f"Append (create scenes 1-{local_count})")
        else:
            start = self._max_scene_number + 1
            end = start + local_count - 1
            self._append_radio.setText(f"Append (add as scenes {start}-{end})")

        if self._duplicate_count == 0:
            self._merge_radio.setText(f"Merge (no duplicates found, add {new_count} new)")
        elif self._duplicate_count == local_count:
            self._merge_radio.setText(f"Merge (all {local_count} already exist, skip all)")
        else:
            self._merge_radio.setText(
                f"Merge (skip {self._duplicate_count} duplicates, add {new_count} new)"
            )

        if self._device_count == 0:
            self._replace_radio.setText(f"Replace All (upload {local_count} scenes)")
        else:
            self._replace_radio.setText(
                f"Replace All (delete {self._device_count}, upload {local_count})"
            )

        self._update_help_text()

    def _update_help_text(self):
        """Update help text based on selected mode."""
        if self._append_radio.isChecked():
            self._help_label.setText(
                "Preserves all existing scenes on device. "
                "Your scenes will be added after the last existing scene."
            )
        elif self._merge_radio.isChecked():
            self._help_label.setText(
                "Compares scene content (mode + knobs + palettes). "
                "Scenes that already exist on device are skipped."
            )
        elif self._replace_radio.isChecked():
            self._help_label.setText(
                "WARNING: Deletes ALL existing scenes on device before uploading. "
                "This cannot be undone."
            )
            self._help_label.setStyleSheet(
                "color: #e74c3c; font-size: 11px; padding-left: 20px;"
            )
            return

        self._help_label.setStyleSheet(
            "color: #888; font-size: 11px; padding-left: 20px;"
        )

    def selected_mode(self):
        """Return the selected PushMode."""
        from hardware.v3_connection import PushMode

        if self._append_radio.isChecked():
            return PushMode.APPEND
        elif self._merge_radio.isChecked():
            return PushMode.MERGE
        elif self._replace_radio.isChecked():
            return PushMode.REPLACE
        return PushMode.APPEND  # Default


class MIDICCSettingsDialog(QDialog):
    """Dialog for configuring MIDI CC mappings.

    Separate settings for each OS version:
    - v2: CC 21-25 for knobs 1-5 (matches hardware)
    - v3: CC 20-24 for knobs 1-5, plus palette/auto_clear controls
    """

    def __init__(self, settings, os_version: str, parent=None):
        super().__init__(parent)
        os_label = "v2.3" if os_version == "v2" else "v3.1"
        self.setWindowTitle(f"MIDI CC Settings (OS {os_label})")
        self.setModal(True)
        self.setMinimumWidth(350)
        self._settings = settings
        self._os_version = os_version

        layout = QVBoxLayout(self)

        # Info label
        if os_version == "v2":
            info = QLabel("Configure MIDI CC mappings for OS v2.3.\n"
                          "Hardware default: CC 21-25 for knobs 1-5.")
        else:
            info = QLabel("Configure MIDI CC mappings for OS v3.1.\n"
                          "Hardware default: CC 20-24 for knobs 1-5.")
        info.setStyleSheet("color: #888; margin-bottom: 10px;")
        layout.addWidget(info)

        # CC mappings form
        form = QFormLayout()
        form.setSpacing(8)

        self._cc_spinboxes = {}
        current_mappings = settings.get_all_midi_cc(os_version)

        # Knob mappings
        for i in range(1, 6):
            key = f"knob{i}"
            default_cc = current_mappings.get(key, 20 + i - 1 if os_version == "v3" else 20 + i)
            spinbox = self._create_cc_spinbox(default_cc)
            form.addRow(f"Knob {i}:", spinbox)
            self._cc_spinboxes[key] = spinbox

        # Additional controls (v3 only)
        if os_version == "v3":
            # Separator
            line = QFrame()
            line.setFrameShape(QFrame.Shape.HLine)
            line.setFrameShadow(QFrame.Shadow.Sunken)
            form.addRow(line)

            additional_label = QLabel("Additional Controls:")
            additional_label.setStyleSheet("color: #888; font-size: 11px; margin-top: 5px;")
            form.addRow(additional_label)

            for key, label in [("auto_clear", "Auto Clear Toggle:"),
                               ("fg_palette", "FG Palette Cycle:"),
                               ("bg_palette", "BG Palette Cycle:")]:
                default_cc = current_mappings.get(key, -1)
                spinbox = self._create_cc_spinbox(default_cc, allow_disabled=True)
                form.addRow(label, spinbox)
                self._cc_spinboxes[key] = spinbox

        layout.addLayout(form)

        # Buttons
        buttons_layout = QHBoxLayout()

        reset_btn = QPushButton("Reset to Defaults")
        if os_version == "v2":
            reset_btn.setToolTip("CC 21-25 for knobs 1-5")
        else:
            reset_btn.setToolTip("CC 20-24 for knobs 1-5")
        reset_btn.clicked.connect(self._reset_defaults)
        buttons_layout.addWidget(reset_btn)

        buttons_layout.addStretch()

        layout.addLayout(buttons_layout)

        # Dialog buttons
        dialog_buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        dialog_buttons.accepted.connect(self.accept)
        dialog_buttons.rejected.connect(self.reject)
        layout.addWidget(dialog_buttons)

    def _create_cc_spinbox(self, value: int, allow_disabled: bool = False):
        """Create a CC number spinbox."""
        from PyQt6.QtWidgets import QSpinBox
        spinbox = QSpinBox()
        if allow_disabled:
            spinbox.setRange(-1, 127)
            spinbox.setSpecialValueText("Disabled")
        else:
            spinbox.setRange(0, 127)
        spinbox.setValue(value)
        spinbox.setMinimumWidth(80)
        return spinbox

    def _reset_defaults(self):
        """Reset spinboxes to default values for current OS."""
        if self._os_version == "v3":
            defaults = {"knob1": 20, "knob2": 21, "knob3": 22, "knob4": 23, "knob5": 24,
                        "auto_clear": -1, "fg_palette": -1, "bg_palette": -1}
        else:
            defaults = {"knob1": 21, "knob2": 22, "knob3": 23, "knob4": 24, "knob5": 25}

        for key, spinbox in self._cc_spinboxes.items():
            if key in defaults:
                spinbox.setValue(defaults[key])

    def get_mappings(self) -> dict:
        """Get the configured CC mappings."""
        return {key: spinbox.value() for key, spinbox in self._cc_spinboxes.items()}


class GitCloneWorker(QThread):
    """Background thread for cloning a GitHub repo and copying modes."""

    progress = pyqtSignal(str)  # status message
    finished = pyqtSignal(int, int)  # success_count, skipped_count
    error = pyqtSignal(str)

    def __init__(self, os_version: str, modes_base_path: Path,
                 registry: 'ModeRegistry' = None):
        super().__init__()
        self._os_version = os_version
        self._modes_base_path = modes_base_path
        self._registry = registry

    def run(self):
        import subprocess
        import tempfile
        import shutil

        repo_config = GITHUB_REPOS.get(self._os_version)
        if not repo_config:
            self.error.emit(f"Unknown OS version: {self._os_version}")
            return

        repo_url = f"https://github.com/{repo_config['owner']}/{repo_config['repo']}.git"
        target_dir = self._modes_base_path / ('V2' if self._os_version == 'v2' else 'V3')

        try:
            # Create temp directory for clone
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir)
                clone_path = temp_path / "repo"

                # Clone with shallow depth (faster, less data)
                self.progress.emit("Cloning repository...")
                result = subprocess.run(
                    ["git", "clone", "--depth", "1", repo_url, str(clone_path)],
                    capture_output=True,
                    text=True,
                    timeout=300  # 5 minute timeout
                )

                if result.returncode != 0:
                    self.error.emit(f"Git clone failed: {result.stderr}")
                    return

                # Find and copy mode folders
                self.progress.emit("Copying modes...")
                target_dir.mkdir(parents=True, exist_ok=True)

                success_count = 0
                skipped_count = 0

                for item in clone_path.iterdir():
                    # Filter for mode directories (S/T/U prefix)
                    if item.is_dir() and item.name.startswith(('S -', 'T -', 'U -', 'S- ', 'T- ', 'U- ')):
                        dest = target_dir / item.name

                        if dest.exists():
                            skipped_count += 1
                            continue

                        # Copy the mode folder
                        shutil.copytree(item, dest)
                        success_count += 1

                        # Register in registry
                        if self._registry is not None:
                            main_py = dest / 'main.py'
                            if main_py.exists():
                                os_folder = 'V2' if self._os_version == 'v2' else 'V3'
                                self._registry.register_mode(
                                    name=item.name,
                                    source="cg-github",
                                    source_id=item.name,
                                    os_version=self._os_version,
                                    local_path=f"{os_folder}/{item.name}",
                                    main_py_path=main_py
                                )

                self.finished.emit(success_count, skipped_count)

        except subprocess.TimeoutExpired:
            self.error.emit("Clone timed out. Check your internet connection.")
        except FileNotFoundError:
            self.error.emit("Git is not installed. Please install Git and try again.")
        except Exception as e:
            self.error.emit(f"Error: {str(e)}")


class StockModesInstallerDialog(QDialog):
    """Dialog for installing stock modes that ship with EYESY firmware."""

    modes_installed = pyqtSignal()  # Emitted when modes are installed

    def __init__(self, os_version: str, modes_base_path: Path,
                 registry: 'ModeRegistry' = None, parent=None):
        super().__init__(parent)
        self._os_version = os_version
        self._modes_base_path = modes_base_path
        self._registry = registry
        self._worker = None

        self.setWindowTitle("Install All Official Modes")
        self.setMinimumSize(450, 280)
        self.resize(500, 320)

        self._setup_ui()
        self._check_existing()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        # Header
        os_name = "EYESY OS v2.3" if self._os_version == "v2" else "EYESY OS v3.1"
        repo_config = GITHUB_REPOS.get(self._os_version, {})
        repo_name = repo_config.get('repo', 'EYESY_Modes_OSv3')
        header = QLabel(
            f"<b>Install official Critter & Guitari stock modes for {os_name}</b><br><br>"
            f"Source: <a href='https://github.com/critterandguitari/{repo_name}'>"
            f"github.com/critterandguitari/{repo_name}</a>"
        )
        header.setWordWrap(True)
        header.setOpenExternalLinks(True)
        layout.addWidget(header)

        # Status area
        self._status_frame = QFrame()
        self._status_frame.setFrameStyle(QFrame.Shape.StyledPanel)
        status_layout = QVBoxLayout(self._status_frame)

        self._status_label = QLabel("Checking available modes...")
        self._status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status_layout.addWidget(self._status_label)

        self._detail_label = QLabel("")
        self._detail_label.setStyleSheet("color: #888;")
        self._detail_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        status_layout.addWidget(self._detail_label)

        layout.addWidget(self._status_frame)

        # Progress bar (hidden initially)
        self._progress_bar = QProgressBar()
        self._progress_bar.setVisible(False)
        layout.addWidget(self._progress_bar)

        layout.addStretch()

        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self._cancel_btn = QPushButton("Cancel")
        self._cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(self._cancel_btn)

        self._install_btn = QPushButton("Install All")
        self._install_btn.setEnabled(False)
        self._install_btn.clicked.connect(self._install_modes)
        self._install_btn.setStyleSheet(
            "QPushButton:enabled { background-color: #2e7d32; color: white; "
            "border: none; padding: 8px 20px; border-radius: 4px; font-weight: bold; }"
            "QPushButton:enabled:hover { background-color: #388e3c; }"
            "QPushButton:disabled { background-color: #555; color: #888; "
            "border: none; padding: 8px 20px; border-radius: 4px; }"
        )
        button_layout.addWidget(self._install_btn)

        layout.addLayout(button_layout)

    def _check_existing(self):
        """Check how many modes are already installed."""
        target_dir = self._modes_base_path / ('V2' if self._os_version == 'v2' else 'V3')

        existing_count = 0
        if target_dir.exists():
            for item in target_dir.iterdir():
                if item.is_dir() and item.name.startswith(('S -', 'T -', 'U -', 'S- ', 'T- ', 'U- ')):
                    if (item / 'main.py').exists():
                        existing_count += 1

        # Show status based on existing modes
        # v2 has ~65 modes, v3 has ~108 modes
        expected = 65 if self._os_version == 'v2' else 108

        if existing_count >= expected:
            self._status_label.setText(f"All stock modes appear to be installed.")
            self._detail_label.setText(f"({existing_count} modes found)")
            self._install_btn.setEnabled(True)
            self._install_btn.setText("Reinstall All")
        elif existing_count > 0:
            self._status_label.setText(f"<b>{existing_count}</b> modes already installed")
            self._detail_label.setText(f"Click Install to download any missing modes")
            self._install_btn.setEnabled(True)
            self._install_btn.setText("Install Missing")
        else:
            self._status_label.setText(f"<b>~{expected} modes</b> available to install")
            self._detail_label.setText("Downloads all official C&G modes via git clone")
            self._install_btn.setEnabled(True)
            self._install_btn.setText(f"Install All")

    def _install_modes(self):
        """Install modes using git clone."""
        # Disable UI
        self._install_btn.setEnabled(False)
        self._cancel_btn.setEnabled(False)

        # Show progress (indeterminate)
        self._progress_bar.setVisible(True)
        self._progress_bar.setMaximum(0)  # Indeterminate mode

        # Start git clone worker
        self._worker = GitCloneWorker(
            self._os_version, self._modes_base_path, self._registry
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_progress(self, message: str):
        """Handle progress updates."""
        self._status_label.setText(message)

    def _on_finished(self, success_count: int, skipped_count: int):
        """Handle completion."""
        self._progress_bar.setVisible(False)
        self._cancel_btn.setEnabled(True)
        self._cancel_btn.setText("Close")

        # Save registry if modes were registered
        if self._registry is not None and success_count > 0:
            self._registry.save()

        if success_count > 0:
            self._status_label.setText(f"Successfully installed {success_count} modes!")
            self._status_label.setStyleSheet("color: #2e7d32; font-weight: bold;")
            if skipped_count > 0:
                self._detail_label.setText(f"({skipped_count} already installed, skipped)")
            else:
                self._detail_label.setText("Close this dialog to start using them.")
            self._detail_label.setStyleSheet("color: #666;")
        else:
            self._status_label.setText(f"All {skipped_count} modes already installed.")
            self._detail_label.setText("No new modes were added.")
            self._detail_label.setStyleSheet("color: #666;")

        # Emit signal to refresh modes
        self.modes_installed.emit()

    def _on_error(self, error: str):
        """Handle error."""
        self._progress_bar.setVisible(False)
        self._cancel_btn.setEnabled(True)
        self._install_btn.setEnabled(True)
        self._status_label.setText("Installation error")
        self._detail_label.setText(error)
        self._detail_label.setStyleSheet("color: #e74c3c;")


class ModeManagerDialog(QDialog):
    """Dialog for browsing, selecting, and managing modes."""

    mode_selected = pyqtSignal(int)  # Emits index in current mode list
    modes_changed = pyqtSignal()  # Emitted when modes are removed
    request_mode_refresh = pyqtSignal()  # Request parent to refresh and return new modes

    def __init__(self, modes: List, current_index: int, modes_base_path: Path,
                 registry: 'ModeRegistry', os_version: str,
                 scene_manager: 'SceneManager' = None, parent=None):
        super().__init__(parent)
        self._modes = modes
        self._modes_base_path = modes_base_path
        self._registry = registry
        self._os_version = os_version
        self._current_index = current_index
        self._scene_manager = scene_manager
        self._selected_indices: set = set()  # Track selections across filters

        self.setWindowTitle("Mode Manager")
        self.setMinimumSize(600, 550)
        self.resize(650, 600)

        self._setup_ui()
        self._populate_list()
        self._update_status()

    def update_modes(self, modes: List):
        """Update the modes list (called after refresh)."""
        try:
            self._modes = modes
            self._selected_indices.clear()
            self._populate_list()
            self._update_status()
        except Exception as e:
            import traceback
            error_msg = f"Error updating mode list:\n{str(e)}\n\n{traceback.format_exc()}"
            print(error_msg)
            QMessageBox.critical(self, "Error", error_msg)

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.setContentsMargins(16, 16, 16, 16)

        # OS Version indicator (not tabs - emulator loads one OS at a time)
        os_layout = QHBoxLayout()
        os_color = OS_COLOR_V2 if self._os_version == 'v2' else OS_COLOR_V3
        os_label = QLabel()
        os_label.setTextFormat(Qt.TextFormat.RichText)
        os_label.setText(
            f'<span style="color: white; font-weight: bold;">OS Version:</span> '
            f'<span style="color: {os_color};">[{self._os_version}]</span>'
        )
        os_layout.addWidget(os_label)

        os_hint = QLabel("(switch via Mode > OS Version menu)")
        os_hint.setStyleSheet("color: #666; font-size: 11px;")
        os_layout.addWidget(os_hint)

        os_layout.addStretch()
        layout.addLayout(os_layout)

        # Filter row
        filter_layout = QHBoxLayout()

        filter_layout.addWidget(QLabel("Search:"))
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Filter by name...")
        self._search_input.setClearButtonEnabled(True)
        self._search_input.textChanged.connect(self._apply_filters)
        self._search_input.setMaximumWidth(250)
        filter_layout.addWidget(self._search_input)

        filter_layout.addSpacing(20)

        filter_layout.addWidget(QLabel("Source:"))
        self._source_filter = QComboBox()
        self._source_filter.addItems(["All Sources", "C&G GitHub", "Patchstorage", "Custom"])
        self._source_filter.currentTextChanged.connect(self._apply_filters)
        self._source_filter.setFixedWidth(140)
        filter_layout.addWidget(self._source_filter)

        filter_layout.addStretch()
        layout.addLayout(filter_layout)

        # Color key
        key_layout = QHBoxLayout()
        key_layout.setSpacing(16)
        key_label = QLabel("Key:")
        key_label.setStyleSheet("color: #666; font-size: 11px;")
        key_layout.addWidget(key_label)

        github_key = QLabel("● GitHub")
        github_key.setStyleSheet("color: #aaaaaa; font-size: 11px;")
        key_layout.addWidget(github_key)

        patchstorage_key = QLabel("● Patchstorage")
        patchstorage_key.setStyleSheet("color: #8888ff; font-size: 11px;")
        key_layout.addWidget(patchstorage_key)

        custom_key = QLabel("● Custom")
        custom_key.setStyleSheet("color: #d4a017; font-size: 11px;")
        key_layout.addWidget(custom_key)

        error_key = QLabel("● Error")
        error_key.setStyleSheet("color: red; font-size: 11px;")
        key_layout.addWidget(error_key)

        key_layout.addStretch()
        layout.addLayout(key_layout)

        # Mode list (multi-selection like download browsers)
        self._mode_list = QListWidget()
        self._mode_list.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self._mode_list.setItemDelegate(RichTextDelegate())  # Enable HTML formatting
        self._mode_list.itemDoubleClicked.connect(self._on_double_click)
        self._mode_list.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self._mode_list, 1)

        # Status bar with selection hint
        status_layout = QHBoxLayout()
        self._status_label = QLabel("")
        self._status_label.setStyleSheet("color: #888;")
        status_layout.addWidget(self._status_label)

        status_layout.addStretch()

        hint_label = QLabel("Shift+click: range  •  Cmd+click: multiple")
        hint_label.setStyleSheet("color: #666; font-size: 11px;")
        status_layout.addWidget(hint_label)

        layout.addLayout(status_layout)

        # Selection buttons row
        select_layout = QHBoxLayout()

        select_all_btn = QPushButton("Select All")
        select_all_btn.clicked.connect(self._select_all)
        select_layout.addWidget(select_all_btn)

        select_none_btn = QPushButton("Select None")
        select_none_btn.clicked.connect(self._select_none)
        select_layout.addWidget(select_none_btn)

        select_layout.addStretch()
        layout.addLayout(select_layout)

        # Action buttons row
        action_layout = QHBoxLayout()

        self._load_btn = QPushButton("Load Selected")
        self._load_btn.clicked.connect(self._on_load)
        self._load_btn.setEnabled(False)
        action_layout.addWidget(self._load_btn)

        self._finder_btn = QPushButton("Open in Finder")
        self._finder_btn.clicked.connect(self._on_open_finder)
        self._finder_btn.setEnabled(False)
        action_layout.addWidget(self._finder_btn)

        self._remove_btn = QPushButton("Remove Selected")
        self._remove_btn.clicked.connect(self._on_remove)
        self._remove_btn.setEnabled(False)
        action_layout.addWidget(self._remove_btn)

        action_layout.addStretch()

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        action_layout.addWidget(close_btn)

        layout.addLayout(action_layout)

    def _get_mode_source(self, mode) -> str:
        """Determine the source of a mode based on its path and registry."""
        path_str = str(mode.path)

        # Check if it's in Custom folder
        if '/Custom/' in path_str or '\\Custom\\' in path_str:
            return "Custom"

        # Check registry for source info
        if self._registry:
            entry = self._registry.get_local_mode(mode.name, self._os_version)
            if entry:
                if entry.source == "cg-github":
                    return "GitHub"
                elif entry.source == "patchstorage":
                    return "Patchstorage"

        # Default to GitHub for modes in V2/V3 folders (likely official)
        return "GitHub"

    def _populate_list(self):
        """Populate the mode list based on filters, preserving selections."""
        self._mode_list.blockSignals(True)
        self._mode_list.clear()

        search_text = self._search_input.text().lower().strip()
        source_filter = self._source_filter.currentText()

        for i, mode in enumerate(self._modes):
            # Determine source
            source = self._get_mode_source(mode)

            # Filter by source
            if source_filter != "All Sources":
                filter_map = {
                    "C&G GitHub": "GitHub",
                    "Patchstorage": "Patchstorage",
                    "Custom": "Custom"
                }
                if source != filter_map.get(source_filter):
                    continue

            # Filter by search text
            if search_text and search_text not in mode.name.lower():
                continue

            # Create item
            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, i)  # Store original index

            # Build HTML with white mode name and colored source badge
            mode_name = html.unescape(mode.name)

            # Determine badge color based on source/state
            if mode.error:
                badge_color = "red"
                badge_text = "Error"
            elif source == "Custom":
                badge_color = "#d4a017"
                badge_text = source
            elif source == "Patchstorage":
                badge_color = "#8888ff"
                badge_text = source
            else:  # GitHub
                badge_color = "#aaaaaa"
                badge_text = source

            html_parts = [f'<span style="color: white;">{mode_name}</span>']
            if mode.error:
                html_parts.append(f'<span style="color: red;">⚠</span>')
            html_parts.append(f'<span style="color: {badge_color};">[{badge_text}]</span>')

            item.setText("  ".join(html_parts))

            # Store source for later use
            item.setData(Qt.ItemDataRole.UserRole + 1, source)

            self._mode_list.addItem(item)

            # Restore selection if it was previously selected
            if i in self._selected_indices:
                item.setSelected(True)

        self._mode_list.blockSignals(False)

    def _apply_filters(self):
        """Re-filter the list based on current filter settings."""
        self._populate_list()
        self._update_status()

    def _get_selected_items(self) -> List[QListWidgetItem]:
        """Get all selected items."""
        return self._mode_list.selectedItems()

    def _on_selection_changed(self):
        """Handle selection change - track selections for filter persistence."""
        # Update tracked selections
        self._selected_indices.clear()
        for item in self._mode_list.selectedItems():
            mode_idx = item.data(Qt.ItemDataRole.UserRole)
            self._selected_indices.add(mode_idx)
        self._update_status()

    def _select_all(self):
        """Select all visible items."""
        self._mode_list.selectAll()

    def _select_none(self):
        """Clear all selections."""
        self._mode_list.clearSelection()
        self._selected_indices.clear()

    def _update_status(self):
        """Update status bar and button states."""
        total = self._mode_list.count()
        selected = self._get_selected_items()
        selected_count = len(selected)

        # Count errors
        error_count = sum(1 for i in range(self._mode_list.count())
                         if self._modes[self._mode_list.item(i).data(Qt.ItemDataRole.UserRole)].error)

        # Status text
        parts = [f"{total} modes"]
        if selected_count > 0:
            parts.append(f"{selected_count} selected")
        if error_count > 0:
            parts.append(f"{error_count} with errors")
        self._status_label.setText("  •  ".join(parts))

        # Update Load button
        if selected_count == 1:
            mode_idx = selected[0].data(Qt.ItemDataRole.UserRole)
            mode_name = self._modes[mode_idx].name
            # Truncate long names
            if len(mode_name) > 25:
                mode_name = mode_name[:22] + "..."
            self._load_btn.setText(f"Load: {mode_name}")
            self._load_btn.setEnabled(True)
            self._load_btn.setToolTip("")
        else:
            self._load_btn.setText("Load Selected")
            self._load_btn.setEnabled(False)
            if selected_count > 1:
                self._load_btn.setToolTip("Select exactly one mode to load")
            else:
                self._load_btn.setToolTip("")

        # Update Finder button
        self._finder_btn.setEnabled(selected_count > 0)

        # Update Remove button - red background with white text for accessibility
        self._remove_btn.setEnabled(selected_count > 0)
        if selected_count > 0:
            self._remove_btn.setText(f"Remove {selected_count} Mode{'s' if selected_count > 1 else ''}")
            self._remove_btn.setStyleSheet(
                "QPushButton { background-color: #c0392b; color: white; border: none; padding: 5px 12px; border-radius: 4px; }"
                "QPushButton:hover { background-color: #e74c3c; }"
                "QPushButton:pressed { background-color: #a93226; }"
            )
        else:
            self._remove_btn.setText("Remove Selected")
            self._remove_btn.setStyleSheet("")  # Reset to default style

    def _on_double_click(self, item):
        """Handle double-click to load mode."""
        mode_idx = item.data(Qt.ItemDataRole.UserRole)
        self.mode_selected.emit(mode_idx)
        # Don't close - let user continue browsing

    def _on_load(self):
        """Load the selected mode."""
        selected = self._get_selected_items()
        if len(selected) == 1:
            mode_idx = selected[0].data(Qt.ItemDataRole.UserRole)
            self.mode_selected.emit(mode_idx)
            # Don't close - let user continue browsing

    def _on_open_finder(self):
        """Open selected mode folders in Finder."""
        selected = self._get_selected_items()
        for item in selected:
            mode_idx = item.data(Qt.ItemDataRole.UserRole)
            mode = self._modes[mode_idx]
            folder_path = mode.path.parent
            if folder_path.exists():
                subprocess.run(["open", "-R", str(folder_path)])

    def _on_remove(self):
        """Remove selected modes."""
        try:
            selected = self._get_selected_items()
            if not selected:
                return

            # Gather mode info
            modes_to_remove = []
            modified_modes = []
            for item in selected:
                mode_idx = item.data(Qt.ItemDataRole.UserRole)
                mode = self._modes[mode_idx]
                folder_path = mode.path.parent
                modes_to_remove.append((mode, folder_path))

                # Check if modified (simple heuristic: check if any file is newer than folder)
                if self._is_mode_modified(folder_path):
                    modified_modes.append(mode.name)

            # Check for scene dependencies
            modes_in_scenes = {}
            if self._scene_manager:
                mode_names_set = {m.name for m, _ in modes_to_remove}
                for collection in self._scene_manager.all_collections:
                    for scene in collection.scenes:
                        if scene.mode in mode_names_set:
                            if scene.mode not in modes_in_scenes:
                                modes_in_scenes[scene.mode] = []
                            modes_in_scenes[scene.mode].append(collection.name)

            # Build confirmation message
            mode_names = [m.name for m, _ in modes_to_remove]
            if len(mode_names) <= 5:
                names_list = "\n  • ".join(mode_names)
                names_text = f"  • {names_list}"
            else:
                names_list = "\n  • ".join(mode_names[:5])
                names_text = f"  • {names_list}\n  • ...and {len(mode_names) - 5} more"

            msg = f"Remove {len(modes_to_remove)} mode{'s' if len(modes_to_remove) > 1 else ''}?\n\n"
            msg += f"This will permanently delete:\n{names_text}"

            if modified_modes:
                msg += f"\n\n⚠ {len(modified_modes)} mode{'s appear' if len(modified_modes) > 1 else ' appears'} to have been modified"

            if modes_in_scenes:
                scene_warnings = []
                for mode_name, collections in list(modes_in_scenes.items())[:3]:
                    colls = ", ".join(collections[:2])
                    if len(collections) > 2:
                        colls += f" +{len(collections)-2} more"
                    scene_warnings.append(f"  • {mode_name} → {colls}")
                msg += f"\n\n⚠ {len(modes_in_scenes)} mode{'s are' if len(modes_in_scenes) > 1 else ' is'} used in scenes:\n"
                msg += "\n".join(scene_warnings)
                if len(modes_in_scenes) > 3:
                    msg += f"\n  • ...and {len(modes_in_scenes) - 3} more"
                msg += "\n\nScenes will show errors for missing modes."

            reply = QMessageBox.question(
                self, "Confirm Removal", msg,
                QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes
            )

            if reply != QMessageBox.StandardButton.Yes:
                return

            # Remove modes
            removed_count = 0
            for mode, folder_path in modes_to_remove:
                try:
                    if folder_path.exists() and folder_path.is_dir():
                        shutil.rmtree(folder_path)
                        removed_count += 1

                        # Remove from registry
                        if self._registry:
                            self._registry.remove_local_mode(mode.name, self._os_version)
                except Exception as e:
                    QMessageBox.warning(self, "Error", f"Failed to remove {mode.name}: {e}")

            if removed_count > 0:
                # Save registry
                if self._registry:
                    self._registry.save()

                # Emit signal to refresh modes in main window and get updated list
                self.modes_changed.emit()

                # Clear selections (list will be refreshed via update_modes callback)
                self._selected_indices.clear()

        except Exception as e:
            import traceback
            error_msg = f"Error in mode removal:\n{str(e)}\n\n{traceback.format_exc()}"
            print(error_msg)
            QMessageBox.critical(self, "Error", error_msg)

    def _is_mode_modified(self, folder_path: Path) -> bool:
        """Check if mode folder has been modified after creation."""
        if not folder_path.exists():
            return False
        try:
            folder_ctime = folder_path.stat().st_ctime
            for file_path in folder_path.rglob('*'):
                if file_path.is_file():
                    if file_path.stat().st_mtime > folder_ctime + 60:
                        return True
        except Exception:
            pass
        return False


# Keep old name as alias for compatibility
ModeBrowserDialog = ModeManagerDialog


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


class EditSceneDialog(QDialog):
    """Dialog for editing a saved scene's settings (knobs, persist, notes)."""

    def __init__(self, scene: Scene, os_version: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Edit Scene")
        self.setMinimumWidth(400)
        self._scene = scene
        self._os_version = os_version

        layout = QVBoxLayout(self)
        layout.setSpacing(12)

        # Mode display (read-only)
        mode_layout = QHBoxLayout()
        mode_label = QLabel("Mode:")
        mode_label.setStyleSheet("font-weight: bold;")
        mode_layout.addWidget(mode_label)

        os_badge_color = OS_COLOR_V2 if "V2" in scene.mode_path else OS_COLOR_V3
        mode_text = QLabel(f"{scene.mode} <span style='color: {os_badge_color};'>[{os_version}]</span>")
        mode_text.setTextFormat(Qt.TextFormat.RichText)
        mode_layout.addWidget(mode_text)
        mode_layout.addStretch()
        layout.addLayout(mode_layout)

        layout.addSpacing(8)

        # Knob sliders
        self._knob_sliders = []
        self._knob_labels = []

        knobs_group = QGroupBox("Knob Values")
        knobs_layout = QVBoxLayout(knobs_group)
        knobs_layout.setContentsMargins(12, 8, 12, 8)  # Extra horizontal margin for slider handles

        knob_values = [scene.knob1, scene.knob2, scene.knob3, scene.knob4, scene.knob5]
        for i, val in enumerate(knob_values, 1):
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)

            label = QLabel(f"Knob {i}:")
            label.setFixedWidth(60)
            row.addWidget(label)
            row.addSpacing(8)  # Space for left handle

            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(0, 100)
            slider.setValue(int(val * 100))
            row.addWidget(slider)
            row.addSpacing(8)  # Space for right handle

            value_label = QLabel(f"{val:.2f}")
            value_label.setFixedWidth(40)
            value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(value_label)

            # Connect slider to update label
            slider.valueChanged.connect(lambda v, lbl=value_label: lbl.setText(f"{v/100:.2f}"))

            self._knob_sliders.append(slider)
            self._knob_labels.append(value_label)
            knobs_layout.addLayout(row)

        layout.addWidget(knobs_group)

        # Persist checkbox
        self._persist_checkbox = QCheckBox("Persist (trails)")
        self._persist_checkbox.setChecked(scene.persist)
        self._persist_checkbox.setToolTip("When enabled, visuals accumulate instead of clearing each frame")
        layout.addWidget(self._persist_checkbox)

        # Palette selection (v3 only)
        self._fg_palette_combo = None
        self._bg_palette_combo = None

        if os_version == "v3":
            layout.addSpacing(8)

            # Load palette names from provided list or fall back to defaults
            try:
                from core.palette_loader import load_palettes, get_default_palettes
                from pathlib import Path
                # Try to load from System folder (includes imported custom palettes)
                modes_base = Path(QApplication.instance().settings.modes_path)
                palettes = load_palettes(modes_base / "System")
                palette_names = [f"{i}: {p.name}" for i, p in enumerate(palettes)]
            except Exception:
                palette_names = [f"{i}: Palette {i}" for i in range(12)]

            # Extend for custom palettes if scene uses higher indices
            max_idx = max(scene.fg_palette, scene.bg_palette, len(palette_names) - 1)
            while len(palette_names) <= max_idx:
                palette_names.append(f"{len(palette_names)}: Custom")

            palettes_group = QGroupBox("Color Palettes")
            palettes_layout = QFormLayout(palettes_group)

            self._fg_palette_combo = QComboBox()
            self._fg_palette_combo.addItems(palette_names)
            self._fg_palette_combo.setCurrentIndex(scene.fg_palette)
            palettes_layout.addRow("Foreground:", self._fg_palette_combo)

            self._bg_palette_combo = QComboBox()
            self._bg_palette_combo.addItems(palette_names)
            self._bg_palette_combo.setCurrentIndex(scene.bg_palette)
            palettes_layout.addRow("Background:", self._bg_palette_combo)

            layout.addWidget(palettes_group)

        layout.addSpacing(12)

        # Buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self.accept)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

    def get_updated_scene(self) -> Scene:
        """Return a new Scene object with the edited values."""
        # Get palette values (use combo selection if available, otherwise preserve original)
        fg_palette = self._fg_palette_combo.currentIndex() if self._fg_palette_combo else self._scene.fg_palette
        bg_palette = self._bg_palette_combo.currentIndex() if self._bg_palette_combo else self._scene.bg_palette

        return Scene(
            id=self._scene.id,
            mode=self._scene.mode,
            mode_path=self._scene.mode_path,
            knob1=self._knob_sliders[0].value() / 100.0,
            knob2=self._knob_sliders[1].value() / 100.0,
            knob3=self._knob_sliders[2].value() / 100.0,
            knob4=self._knob_sliders[3].value() / 100.0,
            knob5=self._knob_sliders[4].value() / 100.0,
            persist=self._persist_checkbox.isChecked(),
            bg_palette=bg_palette,
            fg_palette=fg_palette,
            notes=self._scene.notes,  # Preserve original notes
        )


class PCMappingDialog(QDialog):
    """Dialog for configuring MIDI Program Change to scene mappings (v3 only)."""

    def __init__(self, collection, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"MIDI PC Mapping - {collection.name}")
        self.setMinimumSize(500, 400)
        self.resize(550, 450)

        self._collection = collection
        self._modified = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        # Header with explanation
        header = QLabel(
            "Map MIDI Program Change numbers (0-127) to scenes.\n"
            "Unmapped PCs use default: PC 0 → Scene 1, PC 1 → Scene 2, etc."
        )
        header.setStyleSheet("color: #888; font-size: 12px;")
        header.setWordWrap(True)
        layout.addWidget(header)

        # Mapping list
        self._mapping_list = QListWidget()
        self._mapping_list.setStyleSheet("""
            QListWidget {
                background: #1e1e1e;
                border: 1px solid #333;
                border-radius: 4px;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #2a2a2a;
            }
            QListWidget::item:selected {
                background: #2d4a3a;
            }
        """)
        layout.addWidget(self._mapping_list, 1)

        # Buttons row
        btn_layout = QHBoxLayout()

        add_btn = QPushButton("Add Mapping")
        add_btn.clicked.connect(self._add_mapping)
        btn_layout.addWidget(add_btn)

        edit_btn = QPushButton("Edit")
        edit_btn.clicked.connect(self._edit_mapping)
        self._edit_btn = edit_btn
        btn_layout.addWidget(edit_btn)

        remove_btn = QPushButton("Remove")
        remove_btn.clicked.connect(self._remove_mapping)
        self._remove_btn = remove_btn
        btn_layout.addWidget(remove_btn)

        clear_btn = QPushButton("Clear All")
        clear_btn.clicked.connect(self._clear_all)
        btn_layout.addWidget(clear_btn)

        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        # Dialog buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save |
            QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(self._save_and_close)
        button_box.rejected.connect(self.reject)
        layout.addWidget(button_box)

        # Populate and connect
        self._refresh_list()
        self._mapping_list.currentRowChanged.connect(self._update_buttons)
        self._update_buttons()

    def _refresh_list(self):
        """Populate the mapping list."""
        self._mapping_list.clear()

        # Sort by PC number
        sorted_items = sorted(
            self._collection.pc_map.items(),
            key=lambda x: int(x[0].replace("pgm_", ""))
        )

        for pgm_key, scene_id in sorted_items:
            pc_num = int(pgm_key.replace("pgm_", "")) - 1  # Convert to 0-indexed

            # Find scene name and index
            scene_name = "???"
            scene_index = -1
            for i, scene in enumerate(self._collection.scenes):
                if scene.id == scene_id:
                    scene_name = scene.mode
                    scene_index = i
                    break

            if scene_index >= 0:
                item_text = f"PC {pc_num} → Scene {scene_index + 1}: {scene_name}"
                item = QListWidgetItem(item_text)
            else:
                # Scene not found - highlight as warning
                item_text = f"PC {pc_num} → [Missing] {scene_id}"
                item = QListWidgetItem(item_text)
                item.setForeground(QColor("#ff6b6b"))

            item.setData(Qt.ItemDataRole.UserRole, (pc_num, scene_id))
            self._mapping_list.addItem(item)

    def _update_buttons(self):
        """Enable/disable buttons based on selection."""
        has_selection = self._mapping_list.currentRow() >= 0
        self._edit_btn.setEnabled(has_selection)
        self._remove_btn.setEnabled(has_selection)

    def _add_mapping(self):
        """Add a new PC mapping."""
        # Get PC number
        pc_num, ok = QInputDialog.getInt(
            self, "Add PC Mapping",
            "MIDI Program Change number (0-127):",
            0, 0, 127
        )
        if not ok:
            return

        # Build scene list for selection
        scene_items = []
        for i, scene in enumerate(self._collection.scenes):
            scene_items.append(f"{i + 1}. {scene.mode}")

        if not scene_items:
            QMessageBox.warning(self, "No Scenes", "This setlist has no scenes.")
            return

        scene_choice, ok = QInputDialog.getItem(
            self, "Select Scene",
            f"Map PC {pc_num} to scene:",
            scene_items, 0, False
        )
        if not ok:
            return

        # Parse selection to get scene index
        scene_index = scene_items.index(scene_choice)
        scene_id = self._collection.scenes[scene_index].id

        self._collection.set_pc_mapping(pc_num, scene_id)
        self._modified = True
        self._refresh_list()

    def _edit_mapping(self):
        """Edit selected mapping."""
        row = self._mapping_list.currentRow()
        if row < 0:
            return

        item = self._mapping_list.item(row)
        pc_num, old_scene_id = item.data(Qt.ItemDataRole.UserRole)

        # Build scene list
        scene_items = []
        current_index = 0
        for i, scene in enumerate(self._collection.scenes):
            scene_items.append(f"{i + 1}. {scene.mode}")
            if scene.id == old_scene_id:
                current_index = i

        if not scene_items:
            return

        scene_choice, ok = QInputDialog.getItem(
            self, "Edit Mapping",
            f"Map PC {pc_num} to scene:",
            scene_items, current_index, False
        )
        if not ok:
            return

        scene_index = scene_items.index(scene_choice)
        scene_id = self._collection.scenes[scene_index].id

        self._collection.set_pc_mapping(pc_num, scene_id)
        self._modified = True
        self._refresh_list()

    def _remove_mapping(self):
        """Remove selected mapping."""
        row = self._mapping_list.currentRow()
        if row < 0:
            return

        item = self._mapping_list.item(row)
        pc_num, _ = item.data(Qt.ItemDataRole.UserRole)

        self._collection.set_pc_mapping(pc_num, None)
        self._modified = True
        self._refresh_list()

    def _clear_all(self):
        """Clear all mappings."""
        if not self._collection.pc_map:
            return

        reply = QMessageBox.question(
            self, "Clear All Mappings",
            "Remove all PC-to-scene mappings?\n\n"
            "Scenes will still be recallable via default mapping\n"
            "(PC 0 → Scene 1, PC 1 → Scene 2, etc.)",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._collection.clear_all_pc_mappings()
            self._modified = True
            self._refresh_list()

    def _save_and_close(self):
        """Save changes and close."""
        self.accept()

    @property
    def modified(self) -> bool:
        """Whether mappings were changed."""
        return self._modified


class SceneManagerDialog(QDialog):
    """Dialog for managing scene setlists and scenes."""

    def __init__(self, scene_manager: SceneManager, os_version: str,
                 on_add_scene_callback: Callable[[], Scene],
                 on_load_scene_callback: Callable[[Scene], None],
                 thumbnails_path: Path,
                 mode_names: List[str] = None,
                 parent=None):
        super().__init__(parent)
        self.setWindowTitle("Scene Manager")
        self.setMinimumSize(900, 600)
        self.resize(950, 650)

        self._scene_manager = scene_manager
        self._os_version = os_version
        self._on_add_scene = on_add_scene_callback
        self._on_load_scene = on_load_scene_callback
        self._thumbnails_path = thumbnails_path
        self._mode_names = set(mode_names) if mode_names else set()
        self._selected_scene_index = -1

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)

        # Warning banner for missing modes (hidden by default)
        self._missing_modes_banner = QLabel()
        self._missing_modes_banner.setStyleSheet(
            "background: #5a3a00; color: #ffcc00; padding: 8px 12px; "
            "border-radius: 4px; font-size: 12px;"
        )
        self._missing_modes_banner.setWordWrap(True)
        self._missing_modes_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._missing_modes_banner.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self._missing_modes_banner.hide()
        layout.addWidget(self._missing_modes_banner)

        # Check for missing modes and show banner
        self._check_missing_modes()

        # Main splitter: setlists on left, scenes on right
        splitter = QSplitter(Qt.Orientation.Horizontal)
        layout.addWidget(splitter)

        # Left panel: Setlists
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 10, 0)

        left_header = QLabel("Setlists")
        left_header.setStyleSheet("font-weight: bold; font-size: 14px;")
        left_layout.addWidget(left_header)

        # Container for list + buttons (visual grouping - darker "sidebar" feel)
        coll_container = QFrame()
        coll_container.setObjectName("collectionContainer")
        coll_container.setStyleSheet("""
            QFrame#collectionContainer {
                background: #1e1e1e;
                border-radius: 6px;
            }
        """)
        coll_container_layout = QVBoxLayout(coll_container)
        coll_container_layout.setContentsMargins(8, 8, 8, 8)
        coll_container_layout.setSpacing(8)

        self._collection_list = QListWidget()
        self._collection_list.setItemDelegate(VariableHeightRichTextDelegate())  # Variable height for wrapped text
        self._collection_list.setWordWrap(True)  # Enable word wrap
        self._collection_list.setStyleSheet("""
            QListWidget {
                background: transparent;
                border: none;
                outline: none;
            }
            QListWidget::item {
                padding: 0px 6px 7px 6px;
                border-radius: 4px;
            }
            QListWidget::item:selected {
                background: #2d4a3a;
            }
            QListWidget::item:hover:!selected {
                background: #252525;
            }
        """)
        self._collection_list.currentRowChanged.connect(self._on_collection_selected)
        coll_container_layout.addWidget(self._collection_list)

        # Setlist buttons
        coll_buttons = QHBoxLayout()
        new_coll_btn = QPushButton("New")
        new_coll_btn.clicked.connect(self._new_collection)
        rename_coll_btn = QPushButton("Rename")
        rename_coll_btn.clicked.connect(self._rename_collection)
        del_coll_btn = QPushButton("Delete")
        del_coll_btn.clicked.connect(self._delete_collection)
        coll_buttons.addWidget(new_coll_btn)
        coll_buttons.addWidget(rename_coll_btn)
        coll_buttons.addWidget(del_coll_btn)
        coll_container_layout.addLayout(coll_buttons)

        left_layout.addWidget(coll_container)

        splitter.addWidget(left_panel)

        # Right panel: Scenes in selected setlist
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(10, 0, 0, 0)

        self._scenes_header = QLabel("Scenes")
        self._scenes_header.setStyleSheet("font-weight: bold; font-size: 14px;")
        right_layout.addWidget(self._scenes_header)

        # Container for scene list + buttons (visual grouping - matches setlists panel)
        scene_container = QFrame()
        scene_container.setObjectName("sceneContainer")
        scene_container.setStyleSheet("""
            QFrame#sceneContainer {
                background: #1e1e1e;
                border-radius: 6px;
            }
        """)
        scene_container_layout = QVBoxLayout(scene_container)
        scene_container_layout.setContentsMargins(8, 8, 8, 8)
        scene_container_layout.setSpacing(8)

        # Scroll area for scene list
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self._scroll_content = QWidget()
        self._scroll_content.setStyleSheet("background: transparent;")
        self._scene_grid = QVBoxLayout(self._scroll_content)
        self._scene_grid.setSpacing(10)
        self._scene_grid.setContentsMargins(5, 5, 5, 5)
        scroll.setWidget(self._scroll_content)
        scene_container_layout.addWidget(scroll)

        # Scene buttons
        scene_buttons = QHBoxLayout()
        self._load_btn = QPushButton("Load")
        self._load_btn.clicked.connect(self._load_selected_scene)
        self._load_btn.setEnabled(False)
        self._load_btn.setStyleSheet("QPushButton { font-weight: bold; }")
        self._edit_btn = QPushButton("Edit")
        self._edit_btn.clicked.connect(self._edit_selected_scene)
        self._edit_btn.setEnabled(False)
        self._edit_btn.setToolTip("Edit knob values, persist, and notes for this scene")
        add_current_btn = QPushButton("Add Current")
        add_current_btn.clicked.connect(self._add_current_scene)
        self._remove_btn = QPushButton("Remove")
        self._remove_btn.clicked.connect(self._remove_scene)
        self._remove_btn.setEnabled(False)
        self._move_up_btn = QPushButton("Move Up")
        self._move_up_btn.clicked.connect(self._move_scene_up)
        self._move_up_btn.setEnabled(False)
        self._move_down_btn = QPushButton("Move Down")
        self._move_down_btn.clicked.connect(self._move_scene_down)
        self._move_down_btn.setEnabled(False)
        self._remove_missing_btn = QPushButton("Remove Missing")
        self._remove_missing_btn.setToolTip("Remove all scenes that reference missing modes from this setlist")
        self._remove_missing_btn.clicked.connect(self._remove_missing_scenes)
        self._remove_missing_btn.setEnabled(False)
        self._remove_missing_btn.setStyleSheet(
            "QPushButton { color: #ffcc00; } "
            "QPushButton:disabled { color: #666; }"
        )
        scene_buttons.addWidget(self._load_btn)
        scene_buttons.addWidget(self._edit_btn)
        scene_buttons.addWidget(add_current_btn)
        scene_buttons.addWidget(self._remove_btn)
        scene_buttons.addWidget(self._move_up_btn)
        scene_buttons.addWidget(self._move_down_btn)
        scene_buttons.addWidget(self._remove_missing_btn)
        scene_buttons.addStretch()
        scene_container_layout.addLayout(scene_buttons)

        right_layout.addWidget(scene_container)

        splitter.addWidget(right_panel)
        splitter.setSizes([250, 650])

        # Close button
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        button_layout.addWidget(close_btn)
        layout.addLayout(button_layout)

        # Load setlists
        self._refresh_collections()

    def _refresh_collections(self):
        """Refresh the setlist list."""
        self._collection_list.clear()

        collections = self._scene_manager.all_collections
        if not collections:
            # Show placeholder when no setlists exist
            item = QListWidgetItem("No setlists yet")
            item.setFlags(Qt.ItemFlag.NoItemFlags)  # Not selectable
            item.setForeground(Qt.GlobalColor.gray)
            self._collection_list.addItem(item)
            self._show_empty_scenes_message("Click 'New' to create a setlist,\nthen add scenes from your current mode.")
            return

        for coll in collections:
            # Show OS version in label with color: "Band A [v3] - 5 scenes"
            scene_count = len(coll.scenes)
            scene_word = "scene" if scene_count == 1 else "scenes"
            os_color = OS_COLOR_V2 if coll.os_version == "v2" else OS_COLOR_V3

            # Check if setlist has mixed v2/v3 scenes
            has_v2 = False
            has_v3 = False
            for scene in coll.scenes:
                path_lower = scene.mode_path.lower()
                if path_lower.startswith("v2/") or path_lower.startswith("v2\\") or "/v2/" in path_lower or "\\v2\\" in path_lower:
                    has_v2 = True
                else:
                    has_v3 = True
                if has_v2 and has_v3:
                    break  # No need to check further

            is_mixed = has_v2 and has_v3
            if is_mixed:
                # Mixed setlist: show scene count in amber with "(mixed)" suffix
                html = (f'{coll.name} <span style="color: {os_color};">[{coll.os_version}]</span> - '
                       f'<span style="color: {OS_COLOR_MIXED};">{scene_count} {scene_word} (mixed)</span>')
            else:
                html = f'{coll.name} <span style="color: {os_color};">[{coll.os_version}]</span> - {scene_count} {scene_word}'

            item = QListWidgetItem(html)
            item.setData(Qt.ItemDataRole.UserRole, coll.name)
            self._collection_list.addItem(item)

        # Select active setlist if any
        active_name = self._scene_manager.active_collection_name
        if active_name:
            for i in range(self._collection_list.count()):
                item = self._collection_list.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == active_name:
                    self._collection_list.setCurrentRow(i)
                    break

    def _check_missing_modes(self):
        """Check for scenes with unavailable modes and show warning banner."""
        if not self._mode_names:
            self._missing_modes_banner.hide()
            return

        wrong_os_modes = set()
        missing_modes = set()
        wrong_os_scenes = 0
        missing_scenes = 0

        for collection in self._scene_manager.all_collections:
            for scene in collection.scenes:
                status = self._get_mode_status(scene)
                if status == 'wrong_os':
                    wrong_os_modes.add(scene.mode)
                    wrong_os_scenes += 1
                elif status == 'missing':
                    missing_modes.add(scene.mode)
                    missing_scenes += 1

        messages = []

        # Wrong OS message
        if wrong_os_modes:
            current_os = self._os_version.upper()
            other_os = 'v3' if self._os_version == 'v2' else 'v2'
            if wrong_os_scenes == 1:
                messages.append(f"1 scene requires {other_os.upper()} (you're in {current_os})")
            else:
                messages.append(f"{wrong_os_scenes} scenes require {other_os.upper()} (you're in {current_os})")

        # Missing modes message
        if missing_modes:
            if missing_scenes == 1:
                messages.append(f"1 scene has a missing mode (download from GitHub or Patchstorage)")
            else:
                messages.append(f"{missing_scenes} scenes have missing modes (download from GitHub or Patchstorage)")

        if messages:
            self._missing_modes_banner.setText(f"⚠ {' • '.join(messages)}")
            self._missing_modes_banner.show()
        else:
            self._missing_modes_banner.hide()

    def _is_mode_missing(self, mode_name: str) -> bool:
        """Check if a mode is missing from the available modes."""
        if not self._mode_names:
            return False  # Can't check without mode list
        return mode_name and mode_name not in self._mode_names

    def _get_mode_status(self, scene) -> str:
        """Get the availability status of a scene's mode.

        Returns:
            'available' - Mode is loaded and ready
            'wrong_os' - Mode exists but for different OS version
            'missing' - Mode doesn't exist
        """
        if not self._mode_names:
            return 'available'  # Can't check without mode list

        # Check if mode is in current mode list
        if scene.mode in self._mode_names:
            return 'available'

        # Mode not in current list - check if it's a different OS version
        # Extract OS version from mode_path (e.g., "V3/AudioSpiralScope" -> "v3")
        if scene.mode_path:
            path_lower = scene.mode_path.lower()
            if path_lower.startswith('v2/') or path_lower.startswith('custom/v2/'):
                scene_os = 'v2'
            elif path_lower.startswith('v3/') or path_lower.startswith('custom/v3/'):
                scene_os = 'v3'
            else:
                scene_os = None

            # If scene is for a different OS than currently loaded, it's "wrong OS"
            if scene_os and scene_os != self._os_version:
                return 'wrong_os'

        return 'missing'

    def _get_palette_name(self, index: int) -> str:
        """Get palette name by index, with caching."""
        # Lazy load palette names from System folder (includes imported custom palettes)
        if not hasattr(self, '_palette_names') or self._palette_names is None:
            try:
                from core.palette_loader import load_palettes
                from pathlib import Path
                modes_base = Path(QApplication.instance().settings.modes_path)
                palettes = load_palettes(modes_base / "System")
                self._palette_names = [p.name for p in palettes]
            except Exception:
                self._palette_names = []

        if 0 <= index < len(self._palette_names):
            return self._palette_names[index]
        return f"Custom {index}"

    def refresh(self, mode_names: List[str] = None):
        """Refresh the dialog to reflect external changes (e.g., scene saved via shortcut).

        Args:
            mode_names: Updated list of available mode names. If provided, updates the
                       internal mode list used for missing mode detection.
        """
        # Update mode names if provided (fixes stale "missing mode" detection)
        if mode_names is not None:
            self._mode_names = set(mode_names)
            # Re-check missing modes with updated list
            self._check_missing_modes()

        # Invalidate palette name cache (in case new palettes were imported)
        self._palette_names = None

        # Remember current selection
        current_row = self._collection_list.currentRow()
        current_coll_name = None
        if current_row >= 0:
            item = self._collection_list.item(current_row)
            current_coll_name = item.data(Qt.ItemDataRole.UserRole) if item else None

        # Refresh setlists list
        self._refresh_collections()

        # Re-select the same setlist to refresh scenes
        if current_coll_name:
            for i in range(self._collection_list.count()):
                item = self._collection_list.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == current_coll_name:
                    self._collection_list.setCurrentRow(i)
                    break

    def _on_collection_selected(self, row: int):
        """Handle setlist selection."""
        if row < 0:
            self._scenes_header.setText("Scenes")
            self._show_empty_scenes_message("Select a setlist to view its scenes.")
            return

        item = self._collection_list.item(row)
        coll_name = item.data(Qt.ItemDataRole.UserRole)
        if not coll_name:
            # Placeholder item selected
            self._scenes_header.setText("Scenes")
            self._show_empty_scenes_message("Click 'New' to create a setlist.")
            return

        collection = self._scene_manager.get(coll_name)
        if collection:
            # Set as active setlist so Shift+S and [ ] navigation work
            self._scene_manager.set_active(coll_name)
            self._scenes_header.setText(f"Scenes in {coll_name}")
            self._load_scenes(collection)

    def _clear_scene_list(self):
        """Clear the scene list."""
        while self._scene_grid.count():
            item = self._scene_grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._selected_scene_index = -1
        self._update_scene_buttons()

    def _show_empty_scenes_message(self, message: str):
        """Show a message in the scenes panel."""
        self._clear_scene_list()
        label = QLabel(message)
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("color: #888; font-size: 13px; padding: 40px;")
        self._scene_grid.addWidget(label)
        self._scene_grid.addStretch()

    def _load_scenes(self, collection: SceneCollection):
        """Load scenes into the scene list."""
        self._clear_scene_list()

        if not collection.scenes:
            label = QLabel("No scenes in this setlist.\nClick 'Add Current' to save the current state.")
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet("color: #888; font-size: 13px; padding: 20px;")
            self._scene_grid.addWidget(label)
            return

        for i, scene in enumerate(collection.scenes):
            scene_widget = self._create_scene_widget(i, scene, collection)
            self._scene_grid.addWidget(scene_widget)

        self._scene_grid.addStretch()

    def _create_scene_widget(self, index: int, scene: Scene, collection: SceneCollection) -> QWidget:
        """Create a widget for a scene entry."""
        coll_name = collection.name
        widget = QFrame()
        widget.setFrameShape(QFrame.Shape.NoFrame)
        widget.setObjectName("sceneItem")
        widget.setProperty("scene_index", index)
        widget.setProperty("scene_id", scene.id)
        widget.setCursor(Qt.CursorShape.PointingHandCursor)
        # Enable context menu
        widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        widget.customContextMenuRequested.connect(
            lambda pos, idx=index, sid=scene.id: self._show_scene_context_menu(pos, idx, sid, widget)
        )
        # Only style the outer frame - use object name to prevent cascade
        widget.setStyleSheet("""
            QFrame#sceneItem { background: #2a2a2a; border-radius: 4px; border: 1px solid transparent; }
            QFrame#sceneItem:hover { background: #323232; border: 1px solid #3a5a4a; }
            QLabel { border: none; background: transparent; }
        """)

        layout = QHBoxLayout(widget)
        layout.setContentsMargins(6, 5, 10, 5)
        layout.setSpacing(8)

        # Scene number
        num_label = QLabel(f"{index + 1}.")
        num_label.setStyleSheet("font-weight: bold; font-size: 11px; color: #888; min-width: 18px;")
        num_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(num_label)

        # Thumbnail - 16:9 aspect ratio matching emulator canvas (1280x720)
        thumb_path = self._scene_manager.get_thumbnail_path(coll_name, scene.id)
        thumb_label = QLabel()
        thumb_label.setFixedSize(96, 54)  # 16:9 aspect ratio

        if thumb_path.exists():
            pixmap = QPixmap(str(thumb_path))
            if not pixmap.isNull():
                scaled = pixmap.scaled(96, 54, Qt.AspectRatioMode.KeepAspectRatio,
                                       Qt.TransformationMode.SmoothTransformation)
                thumb_label.setPixmap(scaled)
                thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        else:
            # Dark placeholder for missing thumbnail
            thumb_label.setStyleSheet("background: #1a1a1a;")
        layout.addWidget(thumb_label)

        # Scene info
        info_layout = QVBoxLayout()
        info_layout.setSpacing(2)
        info_layout.setContentsMargins(0, 0, 0, 0)

        # Mode name with OS version label - high contrast white with colored badge
        mode_name = scene.mode or "(No mode)"
        # Detect OS from mode_path (handles both absolute and relative paths)
        path_lower = scene.mode_path.lower()
        scene_os = "v2" if path_lower.startswith("v2/") or path_lower.startswith("v2\\") or "/v2/" in path_lower or "\\v2\\" in path_lower else "v3"
        os_color = OS_COLOR_V2 if scene_os == "v2" else OS_COLOR_V3

        # Check for explicit PC mapping
        pc_number = collection.get_pc_for_scene(scene.id)
        pc_badge = ""
        if pc_number is not None:
            pc_badge = f' <span style="color: #f0a020; font-size: 10px;">[PC {pc_number}]</span>'

        mode_label = QLabel()
        mode_label.setTextFormat(Qt.TextFormat.RichText)

        # Check mode availability status
        mode_status = self._get_mode_status(scene)
        if mode_status == 'wrong_os':
            # Mode exists but for different OS version - show in yellow/orange
            mode_label.setText(
                f'<span style="font-weight: bold; font-size: 12px; color: #ffaa00;">{mode_name}</span> '
                f'<span style="color: {os_color};">[{scene_os}]</span> '
                f'<span style="color: #ffaa00; font-size: 10px;">⚠ switch OS</span>'
                f'{pc_badge}'
            )
        elif mode_status == 'missing':
            # Mode doesn't exist at all - show in red
            mode_label.setText(
                f'<span style="font-weight: bold; font-size: 12px; color: #ff6b6b;">{mode_name}</span> '
                f'<span style="color: {os_color};">[{scene_os}]</span> '
                f'<span style="color: #ff6b6b; font-size: 10px;">⚠ Missing</span>'
                f'{pc_badge}'
            )
        else:
            # Mode is available
            mode_label.setText(
                f'<span style="font-weight: bold; font-size: 12px; color: #fff;">{mode_name}</span> '
                f'<span style="color: {os_color};">[{scene_os}]</span>'
                f'{pc_badge}'
            )
        info_layout.addWidget(mode_label)

        # Knob values - good contrast gray
        knobs_text = f"K1:{scene.knob1:.2f}  K2:{scene.knob2:.2f}  K3:{scene.knob3:.2f}  K4:{scene.knob4:.2f}  K5:{scene.knob5:.2f}"
        knobs_label = QLabel(knobs_text)
        knobs_label.setStyleSheet("font-size: 10px; color: #aaa;")
        info_layout.addWidget(knobs_label)

        # Persist indicator - label gray, ON green / OFF gray (matches OSD)
        persist_value = "ON" if scene.persist else "OFF"
        persist_color = "#00b48c" if scene.persist else "#888"
        persist_label = QLabel()
        persist_label.setTextFormat(Qt.TextFormat.RichText)
        persist_label.setText(f'<span style="font-size: 10px; color: #888;">Persist: </span>'
                             f'<span style="font-size: 10px; color: {persist_color};">{persist_value}</span>')
        info_layout.addWidget(persist_label)

        # Palette info for v3 scenes
        if scene_os == "v3" and (hasattr(scene, 'fg_palette') or hasattr(scene, 'bg_palette')):
            fg_pal = getattr(scene, 'fg_palette', 0)
            bg_pal = getattr(scene, 'bg_palette', 0)
            fg_name = self._get_palette_name(fg_pal)
            bg_name = self._get_palette_name(bg_pal)
            palette_label = QLabel()
            palette_label.setTextFormat(Qt.TextFormat.RichText)
            palette_label.setText(
                f'<span style="font-size: 10px; color: #888;">FG: </span>'
                f'<span style="font-size: 10px; color: #aaa;">{fg_pal} ({fg_name})</span>'
                f'<span style="font-size: 10px; color: #888;">  BG: </span>'
                f'<span style="font-size: 10px; color: #aaa;">{bg_pal} ({bg_name})</span>'
            )
            info_layout.addWidget(palette_label)

        layout.addLayout(info_layout)
        layout.addStretch()

        # Make widget clickable (single-click to select, double-click to load)
        widget.mousePressEvent = lambda e, idx=index: self._on_scene_clicked(idx)
        widget.mouseDoubleClickEvent = lambda e, idx=index: self._on_scene_double_clicked(idx)

        return widget

    def _on_scene_clicked(self, index: int):
        """Handle scene item click."""
        # Update selection styling - green accent for selected
        for i in range(self._scene_grid.count()):
            item = self._scene_grid.itemAt(i)
            if item and item.widget():
                w = item.widget()
                if isinstance(w, QFrame):
                    if w.property("scene_index") == index:
                        # Selected: darker green background with green border
                        w.setStyleSheet("""
                            QFrame#sceneItem { background: #1e3a2e; border-radius: 4px; border: 1px solid #00b48c; }
                            QLabel { border: none; background: transparent; }
                        """)
                    else:
                        # Unselected: default styling with hover
                        w.setStyleSheet("""
                            QFrame#sceneItem { background: #2a2a2a; border-radius: 4px; border: 1px solid transparent; }
                            QFrame#sceneItem:hover { background: #323232; border: 1px solid #3a5a4a; }
                            QLabel { border: none; background: transparent; }
                        """)

        self._selected_scene_index = index
        self._update_scene_buttons()

    def _on_scene_double_clicked(self, index: int):
        """Handle scene item double-click - load the scene."""
        self._selected_scene_index = index
        self._load_selected_scene()

    def _show_scene_context_menu(self, pos, index: int, scene_id: str, widget: QWidget):
        """Show context menu for scene item."""
        from PyQt6.QtWidgets import QMenu

        # Get current setlist
        coll_item = self._collection_list.currentItem()
        if not coll_item:
            return
        coll_name = coll_item.data(Qt.ItemDataRole.UserRole)
        collection = self._scene_manager.get(coll_name)
        if not collection:
            return

        menu = QMenu(self)

        # Check current PC mapping
        current_pc = collection.get_pc_for_scene(scene_id)

        if current_pc is not None:
            # Scene has PC mapping - show current and offer to change/remove
            assign_action = menu.addAction(f"Change MIDI PC (currently {current_pc})...")
            remove_pc_action = menu.addAction("Remove MIDI PC Mapping")
        else:
            # No PC mapping
            assign_action = menu.addAction("Assign MIDI PC...")
            remove_pc_action = None

        menu.addSeparator()
        load_action = menu.addAction("Load Scene")
        edit_action = menu.addAction("Edit Scene...")

        # Execute menu
        action = menu.exec(widget.mapToGlobal(pos))

        if action == assign_action:
            self._assign_pc_to_scene(collection, scene_id, current_pc)
        elif action == remove_pc_action and remove_pc_action:
            collection.set_pc_mapping(current_pc, None)
            self._scene_manager.save(collection)
            self._load_scenes(collection)  # Refresh display
        elif action == load_action:
            self._selected_scene_index = index
            self._load_selected_scene()
        elif action == edit_action:
            self._selected_scene_index = index
            self._edit_selected_scene()

    def _assign_pc_to_scene(self, collection: SceneCollection, scene_id: str, current_pc: Optional[int]):
        """Show dialog to assign PC number to scene."""
        from PyQt6.QtWidgets import QInputDialog

        # Get PC number from user
        default_value = current_pc if current_pc is not None else 0
        pc_number, ok = QInputDialog.getInt(
            self,
            "Assign MIDI PC",
            "Enter MIDI Program Change number (0-127):",
            default_value,
            0,  # min
            127,  # max
            1  # step
        )

        if ok:
            # Check if this PC is already mapped to another scene
            existing_scene = collection.get_scene_for_pc(pc_number)
            if existing_scene and existing_scene.id != scene_id:
                # Warn user about overwriting
                from PyQt6.QtWidgets import QMessageBox
                reply = QMessageBox.question(
                    self,
                    "PC Already Mapped",
                    f"PC {pc_number} is currently mapped to '{existing_scene.mode}'.\n\n"
                    f"Reassign to this scene?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return

            # Remove old PC mapping for this scene (if any)
            if current_pc is not None and current_pc != pc_number:
                collection.set_pc_mapping(current_pc, None)

            # Set new mapping
            collection.set_pc_mapping(pc_number, scene_id)
            self._scene_manager.save(collection)
            self._load_scenes(collection)  # Refresh display

    def _update_scene_buttons(self):
        """Update enabled state of scene buttons."""
        has_selection = self._selected_scene_index >= 0

        # Get current setlist to check bounds
        coll_item = self._collection_list.currentItem()
        if coll_item:
            coll_name = coll_item.data(Qt.ItemDataRole.UserRole)
            coll = self._scene_manager.get(coll_name)
            if coll and coll.scenes:
                self._load_btn.setEnabled(has_selection)
                self._edit_btn.setEnabled(has_selection)
                self._remove_btn.setEnabled(has_selection)
                self._move_up_btn.setEnabled(has_selection and self._selected_scene_index > 0)
                self._move_down_btn.setEnabled(has_selection and self._selected_scene_index < len(coll.scenes) - 1)
                # Enable Remove Missing if any scenes have truly missing modes (not just wrong OS)
                has_missing = any(self._get_mode_status(s) == 'missing' for s in coll.scenes)
                self._remove_missing_btn.setEnabled(has_missing)
                return

        self._load_btn.setEnabled(False)
        self._edit_btn.setEnabled(False)
        self._remove_btn.setEnabled(False)
        self._move_up_btn.setEnabled(False)
        self._move_down_btn.setEnabled(False)
        self._remove_missing_btn.setEnabled(False)

    def _new_collection(self):
        """Create a new setlist with OS version picker."""
        from PyQt6.QtWidgets import QLineEdit, QRadioButton, QButtonGroup

        dialog = QDialog(self)
        dialog.setWindowTitle("New Setlist")
        dialog.setMinimumWidth(350)

        layout = QVBoxLayout(dialog)

        # Name input
        name_layout = QFormLayout()
        name_input = QLineEdit()
        name_layout.addRow("Name:", name_input)
        layout.addLayout(name_layout)

        layout.addSpacing(10)

        # OS version picker
        os_group = QGroupBox("Target OS")
        os_layout = QVBoxLayout(os_group)

        v2_radio = QRadioButton("v2 (ETC)")
        v3_radio = QRadioButton("v3 (Eyesy)")

        # Pre-select current OS and add "(current)" indicator
        if self._os_version == "v2":
            v2_radio.setText("v2 (ETC) - current")
            v2_radio.setChecked(True)
        else:
            v3_radio.setText("v3 (Eyesy) - current")
            v3_radio.setChecked(True)

        os_layout.addWidget(v2_radio)
        os_layout.addWidget(v3_radio)
        layout.addWidget(os_group)

        layout.addSpacing(10)

        # Buttons
        button_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        button_box.accepted.connect(dialog.accept)
        button_box.rejected.connect(dialog.reject)
        layout.addWidget(button_box)

        if dialog.exec() == QDialog.DialogCode.Accepted:
            name = name_input.text().strip()
            if not name:
                return

            if self._scene_manager.get(name):
                QMessageBox.warning(self, "Error", f"Setlist '{name}' already exists.")
                return

            os_version = "v2" if v2_radio.isChecked() else "v3"
            self._scene_manager.create(name, os_version)
            # Set as active setlist so Shift+S works immediately
            self._scene_manager.set_active(name)
            self._refresh_collections()
            # Select the new setlist
            for i in range(self._collection_list.count()):
                item = self._collection_list.item(i)
                if item.data(Qt.ItemDataRole.UserRole) == name:
                    self._collection_list.setCurrentRow(i)
                    break

    def _rename_collection(self):
        """Rename selected setlist."""
        item = self._collection_list.currentItem()
        if not item:
            return

        old_name = item.data(Qt.ItemDataRole.UserRole)
        new_name, ok = QInputDialog.getText(self, "Rename Setlist", "New name:", text=old_name)
        if ok and new_name.strip() and new_name.strip() != old_name:
            new_name = new_name.strip()
            if self._scene_manager.get(new_name):
                QMessageBox.warning(self, "Error", f"Setlist '{new_name}' already exists.")
                return
            if self._scene_manager.rename(old_name, new_name):
                self._refresh_collections()

    def _delete_collection(self):
        """Delete selected setlist."""
        item = self._collection_list.currentItem()
        if not item:
            return

        name = item.data(Qt.ItemDataRole.UserRole)
        coll = self._scene_manager.get(name)
        scene_count = len(coll.scenes) if coll else 0

        msg = f"Delete setlist '{name}'?"
        if scene_count > 0:
            msg += f"\n\nThis will delete {scene_count} scene(s)."

        reply = QMessageBox.question(self, "Delete Setlist", msg,
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self._scene_manager.delete(name)
            self._refresh_collections()
            self._check_missing_modes()  # Refresh warning banner

    def _get_current_mode_os(self) -> str:
        """Determine if current mode is v2 or v3 based on its path."""
        if self.parent() and hasattr(self.parent(), 'emulator'):
            mode = self.parent().emulator._current_mode
            if mode:
                path_str = str(mode.path)
                if '/V2/' in path_str or '\\V2\\' in path_str:
                    return "v2"
                elif '/V3/' in path_str or '\\V3\\' in path_str:
                    return "v3"
        return self._os_version  # Fallback to dialog's OS

    def _check_os_mismatch(self, collection: SceneCollection) -> bool:
        """Check for OS mismatch and show warning if needed.

        Returns True if should proceed, False if cancelled.
        """
        # Check if warnings are enabled
        if self.parent() and hasattr(self.parent(), 'emulator'):
            if not self.parent().emulator.settings.warn_version_mismatch:
                return True  # Warnings disabled, always proceed

        mode_os = self._get_current_mode_os()
        if mode_os != collection.os_version:
            mode = None
            if self.parent() and hasattr(self.parent(), 'emulator'):
                mode = self.parent().emulator._current_mode

            mode_name = mode.name if mode else "Current mode"
            reply = QMessageBox.warning(
                self, "OS Version Mismatch",
                f'"{mode_name}" is a {mode_os} mode, but setlist '
                f'"{collection.name}" is configured for {collection.os_version}.\n\n'
                f"Scenes exported to {collection.os_version} hardware won't find this mode.",
                QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
                QMessageBox.StandardButton.Cancel
            )
            # Rename "Yes" to "Add Anyway" in button text would be nice, but StandardButton works
            if reply != QMessageBox.StandardButton.Yes:
                return False
        return True

    def _add_current_scene(self):
        """Add current emulator state as a new scene."""
        item = self._collection_list.currentItem()
        if not item:
            QMessageBox.information(self, "No Setlist", "Please select or create a setlist first.")
            return

        coll_name = item.data(Qt.ItemDataRole.UserRole)
        collection = self._scene_manager.get(coll_name)
        if not collection:
            return

        # Check for OS mismatch
        if not self._check_os_mismatch(collection):
            return

        # Set this setlist as active so Shift+S works
        self._scene_manager.set_active(coll_name)

        # Get scene from callback
        try:
            scene = self._on_add_scene()
            if scene:
                self._scene_manager.add_scene(coll_name, scene)
                # Save thumbnail from parent window's pygame surface
                if self.parent() and hasattr(self.parent(), '_pygame_widget'):
                    self._scene_manager.save_thumbnail(
                        coll_name,
                        scene.id,
                        self.parent()._pygame_widget.surface
                    )
                self._refresh_collections()  # Update count
                self._load_scenes(collection)
        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Error", f"Failed to add scene:\n{e}")

    def _load_selected_scene(self):
        """Load the selected scene."""
        if self._selected_scene_index < 0:
            return

        item = self._collection_list.currentItem()
        if not item:
            return

        coll_name = item.data(Qt.ItemDataRole.UserRole)
        collection = self._scene_manager.get(coll_name)
        if not collection or self._selected_scene_index >= len(collection.scenes):
            return

        scene = collection.scenes[self._selected_scene_index]
        try:
            # Set this setlist as active and update scene index
            self._scene_manager.set_active(coll_name, self._selected_scene_index)
            # Load the scene via callback
            self._on_load_scene(scene)
        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Error", f"Failed to load scene:\n{e}")

    def _edit_selected_scene(self):
        """Open dialog to edit the selected scene's settings."""
        if self._selected_scene_index < 0:
            return

        item = self._collection_list.currentItem()
        if not item:
            return

        coll_name = item.data(Qt.ItemDataRole.UserRole)
        collection = self._scene_manager.get(coll_name)
        if not collection or self._selected_scene_index >= len(collection.scenes):
            return

        scene = collection.scenes[self._selected_scene_index]

        # Open edit dialog
        dialog = EditSceneDialog(scene, collection.os_version, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            updated_scene = dialog.get_updated_scene()
            # Update scene in setlist
            if self._scene_manager.update_scene(coll_name, self._selected_scene_index, updated_scene):
                # Refresh display to show updated values
                self._on_collection_selected(self._collection_list.currentRow())
                # Re-select the edited scene
                self._on_scene_clicked(self._selected_scene_index)
            else:
                QMessageBox.warning(self, "Error", "Failed to save scene changes.")

    def _remove_scene(self):
        """Remove selected scene."""
        if self._selected_scene_index < 0:
            return

        item = self._collection_list.currentItem()
        if not item:
            return

        coll_name = item.data(Qt.ItemDataRole.UserRole)
        collection = self._scene_manager.get(coll_name)
        if not collection:
            return

        scene = collection.scenes[self._selected_scene_index]
        reply = QMessageBox.question(
            self, "Remove Scene",
            f"Remove scene {self._selected_scene_index + 1} ({scene.mode})?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self._scene_manager.remove_scene(coll_name, self._selected_scene_index)
            self._selected_scene_index = -1
            self._refresh_collections()
            self._load_scenes(self._scene_manager.get(coll_name))
            self._check_missing_modes()  # Refresh warning banner

    def _remove_missing_scenes(self):
        """Remove all scenes that reference missing modes from the current setlist."""
        item = self._collection_list.currentItem()
        if not item:
            return

        coll_name = item.data(Qt.ItemDataRole.UserRole)
        collection = self._scene_manager.get(coll_name)
        if not collection:
            return

        # Find scenes with truly missing modes (not just wrong OS)
        missing_indices = []
        missing_modes = set()
        for i, scene in enumerate(collection.scenes):
            if self._get_mode_status(scene) == 'missing':
                missing_indices.append(i)
                missing_modes.add(scene.mode)

        if not missing_indices:
            return

        # Build confirmation message
        if len(missing_modes) == 1:
            mode_text = f"mode \"{list(missing_modes)[0]}\""
        elif len(missing_modes) <= 3:
            mode_list = ", ".join(f'"{m}"' for m in list(missing_modes)[:3])
            mode_text = f"modes {mode_list}"
        else:
            mode_text = f"{len(missing_modes)} missing modes"

        reply = QMessageBox.question(
            self, "Remove Missing Scenes",
            f"Remove {len(missing_indices)} scene{'s' if len(missing_indices) > 1 else ''} "
            f"that reference {mode_text}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )

        if reply == QMessageBox.StandardButton.Yes:
            # Remove in reverse order to preserve indices
            for i in reversed(missing_indices):
                self._scene_manager.remove_scene(coll_name, i)

            self._selected_scene_index = -1
            self._refresh_collections()
            self._load_scenes(self._scene_manager.get(coll_name))
            # Refresh banner
            self._check_missing_modes()

    def _move_scene_up(self):
        """Move selected scene up."""
        if self._selected_scene_index <= 0:
            return

        item = self._collection_list.currentItem()
        if not item:
            return

        coll_name = item.data(Qt.ItemDataRole.UserRole)
        new_index = self._selected_scene_index - 1
        if self._scene_manager.move_scene(coll_name, self._selected_scene_index, new_index):
            self._selected_scene_index = new_index
            self._load_scenes(self._scene_manager.get(coll_name))
            self._on_scene_clicked(new_index)

    def _move_scene_down(self):
        """Move selected scene down."""
        item = self._collection_list.currentItem()
        if not item:
            return

        coll_name = item.data(Qt.ItemDataRole.UserRole)
        collection = self._scene_manager.get(coll_name)
        if not collection or self._selected_scene_index >= len(collection.scenes) - 1:
            return

        new_index = self._selected_scene_index + 1
        if self._scene_manager.move_scene(coll_name, self._selected_scene_index, new_index):
            self._selected_scene_index = new_index
            self._load_scenes(collection)
            self._on_scene_clicked(new_index)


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


class PyseyMainWindow(QMainWindow):
    """Main application window with native menus."""

    def __init__(self, emulator):
        super().__init__()
        self.emulator = emulator
        self.setWindowTitle("Pysey")

        # Ensure main window receives keyboard events including Tab
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        # Central widget with pygame display (resizable with aspect ratio preservation)
        self._pygame_widget = PygameWidget(
            emulator.settings.display_width,
            emulator.settings.display_height,
            main_window=self
        )
        self.setCentralWidget(self._pygame_widget)

        # Set minimum window size (updated by resolution change below)
        self.setMinimumSize(640, 390)

        # Restore saved window size
        self.resize(emulator.settings.display_width, emulator.settings.display_height)

        # Initialize emulator with our surface
        emulator.init(self._pygame_widget.surface)

        # Apply saved video resolution (window aspect ratio only, surfaces stay at default)
        from os_layer.base import EyesyOS
        res_index = emulator.settings.video_resolution_index
        if 0 <= res_index < len(EyesyOS.SUPPORTED_RESOLUTIONS):
            width, height, _ = EyesyOS.SUPPORTED_RESOLUTIONS[res_index]
            emulator._os.set_resolution(width, height)

            # Update minimum sizes for saved resolution's aspect ratio
            aspect_ratio = width / height
            min_w = 640
            min_h = int(min_w / aspect_ratio)
            self._pygame_widget.setMinimumSize(min_w, min_h)
            self.setMinimumSize(min_w, min_h + 30)

        # Status bar
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        self._mode_label = QLabel("Mode: None")
        self._mode_label.setStyleSheet("margin-left: 7px;")  # Match right-side spacing
        self._os_label = QLabel("OS: v3.1")
        self._audio_label = QLabel("Audio: None")
        self._fps_label = QLabel("FPS: 0")
        self._status_bar.addWidget(self._mode_label)
        self._status_bar.addWidget(self._os_label)
        self._status_bar.addWidget(self._audio_label)
        self._status_bar.addPermanentWidget(self._fps_label)

        # Scene manager (must be before _create_menus)
        scenes_path = Path(self.emulator.settings.modes_path) / "Scenes"
        self._scene_manager = SceneManager(scenes_path)
        # Restore active setlist from settings
        saved_collection = self.emulator.settings.active_scene_collection
        saved_index = self.emulator.settings.active_scene_index
        if saved_collection:
            self._scene_manager.set_active(saved_collection, saved_index)

        # Mode registry for tracking mode sources and fingerprints
        self._mode_registry = ModeRegistry()
        # Sync registry with filesystem to register any untracked local modes
        modes_path = Path(emulator.settings.modes_path)
        self._mode_registry.sync_with_filesystem(modes_path)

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

        # Knob values for keyboard control
        self._selected_knob = 1

        # User-controlled knob values (persists across mode changes, takes priority over mode writes)
        # Initialize from saved settings
        self._user_knobs = [
            emulator.settings.get_knob(1),
            emulator.settings.get_knob(2),
            emulator.settings.get_knob(3),
            emulator.settings.get_knob(4),
            emulator.settings.get_knob(5),
        ]

        # OSD overlay state
        self._show_osd = False
        self._osd_was_visible = False  # Track previous state to clear area when hidden

        # Help overlay state (separate from OSD)
        self._help_visible = False
        self._help_was_visible = False

        # Persist (trails) mode
        self._persist = False

        # Cached mode calling convention (computed once per mode, not every frame)
        self._mode_draw_needs_screen = False

        # MIDI notes tracking (for visualization)
        self._midi_notes = [False] * 128  # Track which notes are on

        # MIDI transport state (for clock-based triggering)
        self._midi_transport_playing: bool = False
        self._midi_clock_beat_count: int = 0

        # Link manager
        self._link_manager = None
        try:
            from sync import LinkManager, LINK_AVAILABLE
            if LINK_AVAILABLE:
                self._link_manager = LinkManager()
        except Exception:
            pass

        # Link status (updated from link_manager)
        self._link_peers = 0
        self._link_tempo = 120.0
        self._link_last_beat = -1  # For beat trigger tracking

        # OSD font and surface (initialized once, not per frame)
        self._osd_font = None
        self._osd_font_small = None
        self._osd_surface = None  # Pre-allocated surface for OSD rendering

        # Mouse interaction state for OSD knob bars
        self._knob_bar_rects = []      # List of (knob_index, pygame.Rect) for hit testing
        self._hovering_knob = None     # Which knob (1-5) mouse is over, or None
        self._dragging_knob = None     # Which knob (1-5) is being dragged, or None
        self._drag_start_y = 0         # Native Y coord at drag start
        self._drag_start_value = 0.0   # Knob value at drag start

        # Mouse interaction state for OSD Input Gain
        self._gain_rect = None         # pygame.Rect for gain value hit testing
        self._hovering_gain = False    # Whether mouse is over gain value
        self._dragging_gain = False    # Whether gain is being dragged

        # Mouse interaction state for OSD Trigger Threshold
        self._threshold_rect = None    # pygame.Rect for threshold value hit testing
        self._hovering_threshold = False
        self._dragging_threshold = False

        # Syphon video output state (macOS only, for VJ app integration)
        self._syphon_server = None
        self._syphon_texture = None
        self._syphon_enabled = False

        # NDI video output state (network video for OBS, Resolume, broadcast)
        self._ndi_sender = None
        self._ndi_frame = None
        self._ndi_enabled = False

        # Virtual Camera output state (system webcam for Zoom, OBS, streaming)
        self._virtualcam = None
        self._virtualcam_enabled = False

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

        set_modes_folder_action = QAction("Set Modes Folder...", self)
        set_modes_folder_action.triggered.connect(self._set_modes_folder)
        file_menu.addAction(set_modes_folder_action)

        file_menu.addSeparator()

        download_modes_action = QAction("Browse Official Modes...", self)
        download_modes_action.setShortcut(QKeySequence("Ctrl+D"))
        download_modes_action.triggered.connect(self._show_github_browser)
        file_menu.addAction(download_modes_action)

        patchstorage_action = QAction("Browse Patchstorage...", self)
        patchstorage_action.setShortcut(QKeySequence("Ctrl+Shift+D"))
        patchstorage_action.triggered.connect(self._show_patchstorage_browser)
        file_menu.addAction(patchstorage_action)

        file_menu.addSeparator()

        install_stock_action = QAction("Install All Official Modes...", self)
        install_stock_action.triggered.connect(self._show_stock_modes_installer)
        file_menu.addAction(install_stock_action)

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

        # View menu
        view_menu = menubar.addMenu("View")

        # OS Version submenu (at top of View menu)
        os_menu = view_menu.addMenu("OS Version")
        self._os_actions = {}
        current_os = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)
        for os_id, display in [("v3", "EYESY OS v3.1"), ("v2", "EYESY OS v2.3")]:
            action = QAction(display, self)
            action.setCheckable(True)
            action.setChecked(os_id == current_os)
            action.triggered.connect(lambda checked, v=os_id: self._select_os(v))
            os_menu.addAction(action)
            self._os_actions[os_id] = action

        view_menu.addSeparator()

        osd_action = QAction("Toggle OSD Overlay (Tab)", self)
        # Tab shortcut handled in event() to bypass Qt's focus system
        osd_action.triggered.connect(self._toggle_osd)
        view_menu.addAction(osd_action)

        mode_browser_action = QAction("Mode Manager...", self)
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

        # Color Palette submenu (v3 only)
        self._palette_menu = view_menu.addMenu("Color Palette")
        self._fg_palette_menu = self._palette_menu.addMenu("Foreground Palette (Shift+4)")
        self._bg_palette_menu = self._palette_menu.addMenu("Background Palette (Shift+5)")
        self._fg_palette_actions = {}
        self._bg_palette_actions = {}

        # Palette Editor (v3 only)
        self._palette_editor_action = QAction("Palette Editor...", self)
        self._palette_editor_action.setShortcut(QKeySequence("Ctrl+Shift+P"))
        self._palette_editor_action.triggered.connect(self._show_palette_editor)
        view_menu.addAction(self._palette_editor_action)

        # Palette Manager (v3 only)
        self._palette_manager_action = QAction("Palette Manager...", self)
        self._palette_manager_action.setShortcut(QKeySequence("Ctrl+Shift+M"))
        self._palette_manager_action.triggered.connect(self._show_palette_manager)
        view_menu.addAction(self._palette_manager_action)

        # Initialize palette menus (must be after _palette_editor_action is created)
        self._update_palette_menus()

        view_menu.addSeparator()

        # Video Resolution submenu (both OS versions)
        self._resolution_menu = view_menu.addMenu("Video Resolution")
        self._resolution_actions = {}
        self._update_resolution_menu()

        # Note: Fullscreen is handled natively by macOS (⌃⌘F, green button, fn+F)

        # Video Output submenu (under View menu)
        self._video_output_menu = view_menu.addMenu("Video Output")
        self._video_output_actions = {}

        # Disabled option
        disabled_action = QAction("Disabled", self)
        disabled_action.setCheckable(True)
        disabled_action.setChecked(True)
        disabled_action.triggered.connect(lambda: self._set_video_output("disabled"))
        self._video_output_menu.addAction(disabled_action)
        self._video_output_actions["disabled"] = disabled_action

        # Syphon output option
        syphon_action = QAction("Syphon (Pysey)", self)
        syphon_action.setCheckable(True)
        syphon_action.setChecked(False)
        syphon_action.triggered.connect(lambda: self._set_video_output("syphon"))
        if not SYPHON_AVAILABLE:
            syphon_action.setEnabled(False)
            syphon_action.setToolTip("Install syphon-python: pip install syphon-python")
        self._video_output_menu.addAction(syphon_action)
        self._video_output_actions["syphon"] = syphon_action

        # NDI output option
        ndi_action = QAction("NDI (Pysey)", self)
        ndi_action.setCheckable(True)
        ndi_action.setChecked(False)
        ndi_action.triggered.connect(lambda: self._set_video_output("ndi"))
        if not NDI_AVAILABLE:
            ndi_action.setEnabled(False)
            ndi_action.setToolTip("Install cyndilib: pip install cyndilib")
        self._video_output_menu.addAction(ndi_action)
        self._video_output_actions["ndi"] = ndi_action

        # Virtual Camera output option
        vcam_action = QAction("OBS Virtual Camera (Pysey)", self)
        vcam_action.setCheckable(True)
        vcam_action.setChecked(False)
        vcam_action.triggered.connect(lambda: self._set_video_output("virtualcam"))
        if not VIRTUALCAM_AVAILABLE:
            vcam_action.setEnabled(False)
            vcam_action.setToolTip("Install pyvirtualcam: pip install pyvirtualcam (requires OBS 30+)")
        self._video_output_menu.addAction(vcam_action)
        self._video_output_actions["virtualcam"] = vcam_action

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
            # Mark channel 1 as hardware default
            display_label = "1 (Hardware Default)" if ch == "1" else ch
            action = QAction(display_label, self)
            action.setCheckable(True)
            action.setChecked(ch == saved_ch)
            action.triggered.connect(lambda checked, c=ch: self._select_midi_channel(c))
            self._midi_channel_menu.addAction(action)
            self._midi_channel_actions[ch] = action

        ctrl_menu.addSeparator()

        # Trigger Source submenu
        self._trigger_menu = ctrl_menu.addMenu("Trigger Source")
        self._trigger_actions = {}
        for src_id, display in [
            ("audio", "Audio"),
            ("link_quarter", "LINK Quarter Note"),
            ("link_eighth", "LINK Eighth Note"),
            ("midi_clock_quarter", "Midi Clock Quarter Note"),
            ("midi_clock_eighth", "Midi Clock Eighth Note"),
            ("midi_notes", "Midi Notes"),
        ]:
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

        ctrl_menu.addSeparator()

        # MIDI CC Settings
        midi_cc_action = QAction("MIDI CC Settings...", self)
        midi_cc_action.triggered.connect(self._show_midi_cc_settings)
        ctrl_menu.addAction(midi_cc_action)

        # Scenes menu
        scenes_menu = menubar.addMenu("Scenes")

        manage_scenes_action = QAction("Manage Scenes...", self)
        manage_scenes_action.setShortcut(QKeySequence("Ctrl+L"))
        manage_scenes_action.triggered.connect(self._show_scene_manager)
        scenes_menu.addAction(manage_scenes_action)

        scenes_menu.addSeparator()

        # Scene setlist selection submenu (populated dynamically)
        self._scenes_submenu = scenes_menu.addMenu("Active Setlist")
        self._update_scenes_menu()

        scenes_menu.addSeparator()

        # Save current state as scene
        save_scene_action = QAction("Save Current as Scene", self)
        save_scene_action.triggered.connect(self._save_current_as_scene)
        scenes_menu.addAction(save_scene_action)

        scenes_menu.addSeparator()

        # MIDI PC Mapping (v3 only)
        self._pc_mapping_action = QAction("MIDI PC Mapping...", self)
        self._pc_mapping_action.setShortcut(QKeySequence("Ctrl+Shift+N"))
        self._pc_mapping_action.triggered.connect(self._show_pc_mapping_dialog)
        scenes_menu.addAction(self._pc_mapping_action)

        scenes_menu.addSeparator()

        # Version mismatch warning toggle
        self._warn_mismatch_action = QAction("Warn on Version Mismatch", self)
        self._warn_mismatch_action.setCheckable(True)
        self._warn_mismatch_action.setChecked(self.emulator.settings.warn_version_mismatch)
        self._warn_mismatch_action.triggered.connect(self._toggle_warn_mismatch)
        scenes_menu.addAction(self._warn_mismatch_action)

        # Hardware menu (flat — actions use current OS version)
        hardware_menu = menubar.addMenu("Hardware")

        # Target label (disabled, informational — updates on OS switch)
        os_version = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)
        os_label = "EYESY OS v3.1" if os_version == "v3" else "EYESY OS v2.3"
        self._hw_target_action = QAction(f"Target: {os_label}", self)
        self._hw_target_action.setEnabled(False)
        hardware_menu.addAction(self._hw_target_action)

        hardware_menu.addSeparator()

        hw_settings_action = QAction("Connection Settings...", self)
        hw_settings_action.triggered.connect(lambda: self._show_hardware_settings(self._get_hw_os()))
        hardware_menu.addAction(hw_settings_action)

        hw_test_action = QAction("Test Connection", self)
        hw_test_action.triggered.connect(lambda: self._test_hardware_connection(self._get_hw_os()))
        hardware_menu.addAction(hw_test_action)

        hardware_menu.addSeparator()

        hw_push_scenes_action = QAction("Push Scenes to Hardware", self)
        hw_push_scenes_action.triggered.connect(lambda: self._push_scenes_to_hardware(self._get_hw_os()))
        hardware_menu.addAction(hw_push_scenes_action)

        hw_push_all_action = QAction("Push Scenes + Modes to Hardware", self)
        hw_push_all_action.triggered.connect(lambda: self._push_all_to_hardware(self._get_hw_os()))
        hardware_menu.addAction(hw_push_all_action)

        hardware_menu.addSeparator()

        hw_backup_action = QAction("Backup Scenes from Hardware", self)
        hw_backup_action.triggered.connect(lambda: self._backup_scenes_from_hardware(self._get_hw_os()))
        hardware_menu.addAction(hw_backup_action)

        hw_backup_all_action = QAction("Backup Scenes + Modes from Hardware", self)
        hw_backup_all_action.triggered.connect(lambda: self._backup_all_from_hardware(self._get_hw_os()))
        hardware_menu.addAction(hw_backup_all_action)

        hardware_menu.addSeparator()

        hw_import_scenes_action = QAction("Import Scenes from Hardware...", self)
        hw_import_scenes_action.triggered.connect(lambda: self._import_scenes_from_hardware(self._get_hw_os()))
        hardware_menu.addAction(hw_import_scenes_action)

        hw_import_all_action = QAction("Import Scenes + Modes from Hardware...", self)
        hw_import_all_action.triggered.connect(lambda: self._import_all_from_hardware(self._get_hw_os()))
        hardware_menu.addAction(hw_import_all_action)

        hardware_menu.addSeparator()

        hw_open_web_action = QAction("Open Web Interface", self)
        hw_open_web_action.triggered.connect(lambda: self._open_hardware_web(self._get_hw_os()))
        hardware_menu.addAction(hw_open_web_action)

        hardware_menu.addSeparator()

        sync_db_action = QAction("Sync Mode Database...", self)
        sync_db_action.triggered.connect(self._show_sync_official_db_dialog)
        hardware_menu.addAction(sync_db_action)

        # Help menu (macOS convention: last menu)
        help_menu = menubar.addMenu("Help")

        # About action (macOS places this in the application menu via MenuRole)
        about_action = QAction("About Pysey", self)
        about_action.setMenuRole(QAction.MenuRole.AboutRole)
        about_action.triggered.connect(self._show_about)
        help_menu.addAction(about_action)

        keyboard_help_action = QAction("Keyboard Shortcuts (?)", self)
        # Note: ? key handled in event() override, not via QAction shortcut
        keyboard_help_action.triggered.connect(self._toggle_help)
        help_menu.addAction(keyboard_help_action)

    def _update_scenes_menu(self):
        """Update the scene setlist selection menu."""
        self._scenes_submenu.clear()

        os_version = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)
        active = self._scene_manager.active_collection

        # Add "None" option
        none_action = QAction("None (all modes)", self)
        none_action.setCheckable(True)
        none_action.setChecked(active is None)
        none_action.triggered.connect(lambda: self._select_scene_collection(None))
        self._scenes_submenu.addAction(none_action)

        self._scenes_submenu.addSeparator()

        # Add all setlists with OS version labels
        for collection in self._scene_manager.all_collections:
            scene_count = len(collection.scenes)
            scene_word = "scene" if scene_count == 1 else "scenes"
            label = f"{collection.name} [{collection.os_version}] - {scene_count} {scene_word}"
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(active is not None and active.name == collection.name)
            action.triggered.connect(lambda checked, name=collection.name: self._select_scene_collection(name))
            self._scenes_submenu.addAction(action)

    def _select_scene_collection(self, name: Optional[str]):
        """Select active scene setlist."""
        self._scene_manager.set_active(name)
        self._update_scenes_menu()
        self._update_status()

        # Save to settings
        self.emulator.settings.active_scene_collection = name
        self.emulator.settings.active_scene_index = self._scene_manager.active_scene_index
        self.emulator.settings.save()

        if name:
            collection = self._scene_manager.active_collection
            if collection and collection.scenes:
                self._status_bar.showMessage(
                    f"Setlist '{name}' active - use [ and ] to navigate scenes",
                    3000
                )
        else:
            self._status_bar.showMessage("Setlist cleared - showing all modes", 2000)

    def _update_palette_menus(self):
        """Update color palette menus (v3 only)."""
        os_version = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)

        # Show/hide palette menu, editor, and manager based on OS version
        is_v3 = os_version == "v3"
        # Use menuAction() to properly gray out the menu in the menu bar
        self._palette_menu.menuAction().setVisible(is_v3)
        self._palette_editor_action.setVisible(is_v3)
        self._palette_manager_action.setVisible(is_v3)

        # Show/hide MIDI PC Mapping (v3 only - v2 uses implicit mapping)
        if hasattr(self, '_pc_mapping_action'):
            self._pc_mapping_action.setVisible(is_v3)

        # Update hardware target label based on current OS version
        if hasattr(self, '_hw_target_action'):
            os_label = "EYESY OS v3.1" if is_v3 else "EYESY OS v2.3"
            self._hw_target_action.setText(f"Target: {os_label}")

        # Clear existing actions
        self._fg_palette_menu.clear()
        self._bg_palette_menu.clear()
        self._fg_palette_actions = {}
        self._bg_palette_actions = {}

        if not is_v3:
            # Add placeholder for disabled menu
            placeholder = QAction("(v3 only)", self)
            placeholder.setEnabled(False)
            self._fg_palette_menu.addAction(placeholder)
            placeholder2 = QAction("(v3 only)", self)
            placeholder2.setEnabled(False)
            self._bg_palette_menu.addAction(placeholder2)
            return

        # Get current palette indices and count
        if hasattr(self.emulator._os, 'palette_count'):
            palette_count = self.emulator._os.palette_count
            fg_idx = self.emulator._os.fg_palette
            bg_idx = self.emulator._os.bg_palette

            # Populate foreground palette menu
            for i in range(palette_count):
                name = self.emulator._os.get_palette_name(i)
                action = QAction(f"{i} - {name}", self)
                action.setCheckable(True)
                action.setChecked(i == fg_idx)
                action.triggered.connect(lambda checked, idx=i: self._select_fg_palette(idx))
                self._fg_palette_menu.addAction(action)
                self._fg_palette_actions[i] = action

            # Populate background palette menu
            for i in range(palette_count):
                name = self.emulator._os.get_palette_name(i)
                action = QAction(f"{i} - {name}", self)
                action.setCheckable(True)
                action.setChecked(i == bg_idx)
                action.triggered.connect(lambda checked, idx=i: self._select_bg_palette(idx))
                self._bg_palette_menu.addAction(action)
                self._bg_palette_actions[i] = action

    def _select_fg_palette(self, index: int):
        """Select foreground palette."""
        if hasattr(self.emulator._os, 'fg_palette'):
            self.emulator._os.fg_palette = index
            name = self.emulator._os.get_palette_name(index)
            self._status_bar.showMessage(f"FG Palette: {index} - {name}", 2000)
            # Update checkmarks
            for i, action in self._fg_palette_actions.items():
                action.setChecked(i == index)

    def _select_bg_palette(self, index: int):
        """Select background palette."""
        if hasattr(self.emulator._os, 'bg_palette'):
            self.emulator._os.bg_palette = index
            name = self.emulator._os.get_palette_name(index)
            self._status_bar.showMessage(f"BG Palette: {index} - {name}", 2000)
            # Update checkmarks
            for i, action in self._bg_palette_actions.items():
                action.setChecked(i == index)

    def _update_resolution_menu(self):
        """Update video resolution menu."""
        from os_layer.base import EyesyOS

        self._resolution_menu.clear()
        self._resolution_actions = {}

        current_index = self.emulator.settings.video_resolution_index

        for i, (width, height, label) in enumerate(EyesyOS.SUPPORTED_RESOLUTIONS):
            action = QAction(label, self)
            action.setCheckable(True)
            action.setChecked(i == current_index)
            action.triggered.connect(lambda checked, idx=i: self._select_resolution(idx))
            self._resolution_menu.addAction(action)
            self._resolution_actions[i] = action

    def _select_resolution(self, index: int):
        """Select video resolution.

        Changes the window aspect ratio to match the selected resolution.
        The internal rendering surface stays at 1280x720 — modes always fill
        the window. xres/yres are updated so well-written modes can adapt
        their coordinate layout if they choose to.
        """
        from os_layer.base import EyesyOS

        if index < 0 or index >= len(EyesyOS.SUPPORTED_RESOLUTIONS):
            return

        width, height, label = EyesyOS.SUPPORTED_RESOLUTIONS[index]

        # Save setting
        self.emulator.settings.video_resolution_index = index
        self.emulator.settings.save()

        # Update OS layer resolution (xres/yres for modes that read them)
        self.emulator._os.set_resolution(width, height)

        # Adapt window aspect ratio and size (surfaces stay at current size)
        self._apply_resolution_to_window(width, height)

        # Update checkmarks
        for i, action in self._resolution_actions.items():
            action.setChecked(i == index)

        self._status_bar.showMessage(f"Resolution: {width}x{height}", 2000)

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

    def _set_modes_folder(self):
        """Let user select a different modes folder."""
        current_path = self.emulator.settings.modes_path
        new_path = QFileDialog.getExistingDirectory(
            self,
            "Select Modes Folder",
            current_path,
            QFileDialog.Option.ShowDirsOnly
        )

        if not new_path:
            return  # User cancelled

        new_path = Path(new_path)

        # Validate: must have V2/ or V3/ subfolder
        os_version = self.emulator.settings.os_version
        os_folder = "V2" if os_version == "v2" else "V3"

        if not (new_path / os_folder).exists():
            # Offer to create the structure
            reply = QMessageBox.question(
                self,
                "Create Folder Structure?",
                f"The selected folder doesn't have a {os_folder}/ subfolder.\n\n"
                f"Would you like to create the folder structure?\n"
                f"(V2/, V3/, Custom/, Scenes/, System/)",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )

            if reply == QMessageBox.StandardButton.Yes:
                try:
                    for folder in ['V2', 'V3', 'Custom/V2', 'Custom/V3', 'Scenes', 'System']:
                        (new_path / folder).mkdir(parents=True, exist_ok=True)
                except Exception as e:
                    QMessageBox.critical(self, "Error", f"Failed to create folders: {e}")
                    return
            else:
                return

        # Save the new path
        self.emulator.settings.set("modes_path", str(new_path))
        self.emulator.settings.save()

        # Rescan modes
        self.emulator.mode_loader.scan_modes()
        self._update_status()

        # Show confirmation
        mode_count = len(self.emulator.mode_loader.modes)
        QMessageBox.information(
            self,
            "Modes Folder Updated",
            f"Modes folder set to:\n{new_path}\n\nFound {mode_count} modes."
        )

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
        """Save current frame as screenshot and update OS lastgrab."""
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"grab_{timestamp}.png"
        path = self._grabs_folder / filename
        surface = self._pygame_widget.surface
        pygame.image.save(surface, str(path))
        self.emulator._os.set_lastgrab(surface)
        self._status_bar.showMessage(f"Screenshot saved: {filename}", 3000)
        print(f"Screenshot saved: {path}")

    def _show_grabs_viewer(self):
        """Show dialog with recent grabs (non-modal)."""
        # If dialog already open, bring it to front
        if hasattr(self, '_grabs_viewer_dialog') and self._grabs_viewer_dialog is not None:
            self._grabs_viewer_dialog.raise_()
            self._grabs_viewer_dialog.activateWindow()
            return

        self._grabs_viewer_dialog = GrabsViewerDialog(self._grabs_folder, self)
        self._grabs_viewer_dialog.finished.connect(self._on_grabs_viewer_closed)
        self._grabs_viewer_dialog.show()

    def _on_grabs_viewer_closed(self):
        """Handle grabs viewer dialog closing."""
        self._grabs_viewer_dialog = None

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

    def _get_hw_os(self) -> str:
        """Get the current OS version for hardware operations."""
        return getattr(self.emulator, '_os_version', self.emulator.settings.os_version)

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
            self._update_scenes_menu()
            self._update_palette_menus()

            # Update MIDI CC mappings for new OS version
            midi_ctrl = self.emulator.controller_manager.midi_controller
            if midi_ctrl:
                cc_mappings = self.emulator.settings.get_all_midi_cc(version)
                cc_map = {}
                for i in range(1, 6):
                    cc = cc_mappings.get(f"knob{i}", -1)
                    if cc >= 0:
                        cc_map[cc] = i
                midi_ctrl._cc_map = cc_map

            # Refresh Scene Manager dialog if open (with new OS version and mode names)
            if hasattr(self, '_scene_manager_dialog') and self._scene_manager_dialog is not None:
                mode_names = self.emulator.mode_loader.get_mode_names()
                self._scene_manager_dialog._os_version = version
                self._scene_manager_dialog.refresh(mode_names)

    def _show_mode_browser(self):
        """Show mode browser dialog (non-modal)."""
        # If dialog already open, bring it to front
        if hasattr(self, '_mode_browser_dialog') and self._mode_browser_dialog is not None:
            self._mode_browser_dialog.raise_()
            self._mode_browser_dialog.activateWindow()
            return

        os_version = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)
        self._mode_browser_dialog = ModeManagerDialog(
            self.emulator.mode_loader.modes,
            self.emulator.mode_loader.current_index,
            Path(self.emulator.settings.modes_path),
            self._mode_registry,
            os_version,
            self._scene_manager,
            self
        )
        self._mode_browser_dialog.mode_selected.connect(self._on_mode_selected)
        self._mode_browser_dialog.modes_changed.connect(self._on_modes_removed)
        self._mode_browser_dialog.finished.connect(self._on_mode_browser_closed)
        self._mode_browser_dialog.show()

    def _on_mode_browser_closed(self):
        """Handle mode browser dialog closing."""
        self._mode_browser_dialog = None

    def _on_modes_removed(self):
        """Handle modes being removed from Mode Manager - refresh and update dialog."""
        try:
            # Refresh modes in emulator
            self._refresh_modes()

            # Update the dialog with new mode list if still open
            if self._mode_browser_dialog is not None:
                self._mode_browser_dialog.update_modes(self.emulator.mode_loader.modes)
        except Exception as e:
            import traceback
            error_msg = f"Error refreshing modes after removal:\n{str(e)}\n\n{traceback.format_exc()}"
            print(error_msg)
            QMessageBox.critical(self, "Error", error_msg)

    def _show_github_browser(self):
        """Show GitHub mode browser for downloading official C&G modes."""
        os_version = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)
        modes_path = Path(self.emulator.settings.modes_path)

        dialog = GitHubBrowserDialog(os_version, modes_path, self._mode_registry, self)
        dialog.modes_downloaded.connect(self._refresh_modes)
        dialog.exec()

    def _show_patchstorage_browser(self):
        """Show Patchstorage browser for downloading community modes."""
        modes_path = Path(self.emulator.settings.modes_path)

        dialog = PatchstorageBrowserDialog(modes_path, self.emulator.settings, self._mode_registry, self)
        dialog.modes_downloaded.connect(self._refresh_modes)
        dialog.exec()

    def _show_stock_modes_installer(self):
        """Show stock modes installer for official C&G firmware modes."""
        try:
            os_version = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)

            # Validate os_version is supported
            if os_version not in GITHUB_REPOS:
                QMessageBox.warning(
                    self, "Unsupported OS Version",
                    f"OS version '{os_version}' is not supported for stock mode installation.\n\n"
                    "Supported versions: v2, v3"
                )
                return

            modes_path = Path(self.emulator.settings.modes_path)

            dialog = StockModesInstallerDialog(os_version, modes_path, self._mode_registry, self)
            dialog.modes_installed.connect(self._refresh_modes)
            dialog.exec()
        except Exception as e:
            QMessageBox.critical(
                self, "Error",
                f"Failed to open stock modes installer:\n\n{str(e)}"
            )

    def _refresh_modes(self):
        """Refresh mode list after downloading new modes."""
        # Remember current mode name before refresh
        current_mode_name = None
        if self.emulator._current_mode:
            current_mode_name = self.emulator._current_mode.name

        # Sync registry to register any new modes added to filesystem
        modes_path = Path(self.emulator.settings.modes_path)
        self._mode_registry.sync_with_filesystem(modes_path)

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

        # Check if current mode still exists after refresh
        modes = self.emulator.mode_loader.modes
        if modes:
            # Try to find the same mode by name
            new_index = None
            if current_mode_name:
                for i, mode in enumerate(modes):
                    if mode.name == current_mode_name:
                        new_index = i
                        break

            if new_index is not None:
                # Found the same mode, switch to it
                self.emulator._current_mode = modes[new_index]
                self.emulator._current_mode_index = new_index
            else:
                # Current mode was removed or not found, switch to first mode
                self.emulator._current_mode = modes[0]
                self.emulator._current_mode_index = 0
                self.emulator.mode_loader.load_mode(modes[0])
        else:
            # No modes available
            self.emulator._current_mode = None
            self.emulator._current_mode_index = 0

        self._update_status()
        self._status_bar.showMessage("Modes refreshed", 2000)

    def _show_palette_editor(self, initial_palette=None, on_save_callback=None):
        """Show palette editor dialog (v3 only).

        Args:
            initial_palette: Optional palette to edit. If None, uses current foreground palette.
            on_save_callback: Optional callback(palette) called when user saves.
                             If None, adds palette to OS and updates menus (standalone mode).
        """
        # Check if running v3
        if self.emulator._os_version != "v3":
            QMessageBox.information(
                self,
                "Palette Editor",
                "The Palette Editor is only available in OS v3.1 mode.\n\n"
                "Switch to v3 mode using the OS menu."
            )
            return

        from ui.palette_editor import PaletteEditorDialog
        from core.palette_loader import CosineWavePalette

        # Use provided palette, or get current foreground palette as starting point
        if initial_palette is None:
            os_obj = self.emulator._os
            if hasattr(os_obj, 'palettes') and hasattr(os_obj, 'fg_palette'):
                initial_palette = os_obj.palettes[os_obj.fg_palette]

        # Pass manager_mode=True if we have a save callback (opened from Manager)
        dialog = PaletteEditorDialog(self, initial_palette, manager_mode=bool(on_save_callback))
        if dialog.exec() == QDialog.DialogCode.Accepted and on_save_callback:
            palette = dialog.get_palette()
            if palette:
                on_save_callback(palette)

    def _show_palette_manager(self):
        """Show palette manager dialog (v3 only)."""
        # Check if running v3
        if self.emulator._os_version != "v3":
            QMessageBox.information(
                self,
                "Palette Manager",
                "The Palette Manager is only available in OS v3.1 mode.\n\n"
                "Switch to v3 mode using the OS menu."
            )
            return

        from ui.palette_manager import PaletteManagerDialog
        from pathlib import Path

        modes_path = Path(self.emulator.settings.modes_path)
        dialog = PaletteManagerDialog(modes_path, self)

        # Set up callback for editing palettes
        def editor_callback(palette, on_save):
            self._show_palette_editor(palette, on_save)

        dialog.set_editor_callback(editor_callback)

        # When palettes change, reload them in the OS layer and update menus
        def on_palettes_changed():
            self.emulator._load_custom_palettes()
            self._update_palette_menus()

        dialog.palettes_changed.connect(on_palettes_changed)

        dialog.exec()

    def _show_midi_cc_settings(self):
        """Show MIDI CC settings dialog."""
        dialog = MIDICCSettingsDialog(
            self.emulator.settings,
            self.emulator._os_version,
            self
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            mappings = dialog.get_mappings()

            # Save to settings (OS-specific)
            self.emulator.settings.set_all_midi_cc(mappings, self.emulator._os_version)
            self.emulator.settings.save()

            # Update the MIDI controller's CC map
            midi_ctrl = self.emulator.controller_manager.midi_controller
            if midi_ctrl:
                # Clear existing mappings and set new ones
                midi_ctrl._cc_map = {}
                for i in range(1, 6):
                    cc = mappings.get(f"knob{i}", -1)
                    if cc >= 0:
                        midi_ctrl._cc_map[cc] = i

            self._status_bar.showMessage("MIDI CC settings saved", 2000)

    def _show_scene_manager(self):
        """Show scene manager dialog."""
        try:
            def create_scene_from_current() -> Scene:
                """Create a scene from current emulator state."""
                collection = self._scene_manager.active_collection
                if collection:
                    scene_id = collection.generate_scene_id()
                else:
                    scene_id = f"scene_{datetime.now().strftime('%Y%m%d%H%M%S')}"

                mode_name = ""
                mode_path = ""
                current_mode = self.emulator._current_mode
                if current_mode:
                    mode_name = current_mode.name
                    modes_path = Path(self.emulator.settings.modes_path)
                    try:
                        mode_path = str(current_mode.path.parent.relative_to(modes_path))
                    except ValueError:
                        mode_path = str(current_mode.path.parent)

                # Handle case where OS isn't initialized yet
                os_obj = self.emulator._os
                if os_obj is None:
                    return Scene(
                        id=scene_id,
                        mode=mode_name,
                        mode_path=mode_path,
                    )

                return Scene.from_current_state(
                    scene_id=scene_id,
                    mode_name=mode_name,
                    mode_path=mode_path,
                    os_obj=os_obj
                )

            # If dialog already open, refresh mode names and bring it to front
            if hasattr(self, '_scene_manager_dialog') and self._scene_manager_dialog is not None:
                mode_names = self.emulator.mode_loader.get_mode_names()
                self._scene_manager_dialog.refresh(mode_names)
                self._scene_manager_dialog.raise_()
                self._scene_manager_dialog.activateWindow()
                return

            thumbnails_path = Path(self.emulator.settings.modes_path) / "Scenes"
            # Get list of available mode names to detect missing modes in scenes
            mode_names = self.emulator.mode_loader.get_mode_names()
            self._scene_manager_dialog = SceneManagerDialog(
                scene_manager=self._scene_manager,
                os_version=self.emulator.settings.os_version,
                on_add_scene_callback=create_scene_from_current,
                on_load_scene_callback=self._load_scene_state,
                thumbnails_path=thumbnails_path,
                mode_names=mode_names,
                parent=self
            )
            # Refresh scenes menu when dialog closes
            self._scene_manager_dialog.finished.connect(self._on_scene_manager_closed)
            # Show non-modal so user can interact with emulator
            self._scene_manager_dialog.show()
        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Error", f"Failed to open Scene Manager:\n{e}")

    def _on_scene_manager_closed(self):
        """Handle scene manager dialog closing."""
        self._scene_manager_dialog = None
        self._update_scenes_menu()

    def _show_pc_mapping_dialog(self):
        """Show the MIDI PC mapping configuration dialog (v3 only)."""
        # Check OS version
        if self.emulator._os_version != "v3":
            QMessageBox.information(
                self, "v3 Only",
                "MIDI Program Change scene mapping is only available for OS v3 setlists.\n\n"
                "Switch to OS v3 via Mode > OS Version menu."
            )
            return

        collection = self._scene_manager.active_collection
        if not collection:
            QMessageBox.information(
                self, "No Setlist",
                "Please select an active scene setlist first.\n\n"
                "Use Scenes > Active Setlist to select one."
            )
            return

        if collection.os_version != "v3":
            QMessageBox.information(
                self, "v3 Setlist Required",
                f"The active setlist '{collection.name}' is v2.\n\n"
                "MIDI PC mapping is only available for v3 setlists."
            )
            return

        dialog = PCMappingDialog(collection, self)
        if dialog.exec() == QDialog.DialogCode.Accepted and dialog.modified:
            # Save the setlist with updated pc_map
            self._scene_manager.save(collection)
            self._status_bar.showMessage("PC mappings saved", 2000)

    def _on_active_collection_changed(self, name: str):
        """Handle active scene setlist change."""
        self._update_scenes_menu()
        self._update_status()
        # Save to settings
        self.emulator.settings.active_scene_collection = name if name else None
        self.emulator.settings.active_scene_index = self._scene_manager.active_scene_index
        self.emulator.settings.save()

    def _scene_next(self):
        """Navigate to next scene in active setlist."""
        scene = self._scene_manager.next_scene()
        if scene:
            self._load_scene_state(scene)
            # Save index to settings
            self.emulator.settings.active_scene_index = self._scene_manager.active_scene_index
            self.emulator.settings.save()
            return True
        return False

    def _scene_prev(self):
        """Navigate to previous scene in active setlist."""
        scene = self._scene_manager.prev_scene()
        if scene:
            self._load_scene_state(scene)
            # Save index to settings
            self.emulator.settings.active_scene_index = self._scene_manager.active_scene_index
            self.emulator.settings.save()
            return True
        return False

    def _load_scene_state(self, scene: Scene) -> bool:
        """Load a scene's complete state (mode + knobs + persist + palette).

        Args:
            scene: The Scene object to load

        Returns:
            True if mode was found and loaded, False otherwise
        """
        # Find and select the mode by name
        mode_found = False
        for i, mode in enumerate(self.emulator.mode_loader.modes):
            if mode.name == scene.mode:
                self.emulator.mode_loader.select_mode(i)
                self.emulator._current_mode = self.emulator.mode_loader.current_mode
                self.emulator._os.mode = self.emulator._current_mode.name
                self.emulator._mode_initialized = False
                mode_found = True
                break

        if not mode_found:
            self._status_bar.showMessage(f"Mode '{scene.mode}' not found", 2000)
            return False

        # Load knob values (set both user knobs and OS knobs)
        knob_values = [scene.knob1, scene.knob2, scene.knob3, scene.knob4, scene.knob5]
        for i, val in enumerate(knob_values):
            self._user_knobs[i] = val
            self.emulator._os.set_knob(i + 1, val)

        # Load persist state
        self._persist = scene.persist
        self._persist_action.setChecked(self._persist)
        if self.emulator._os:
            self.emulator._os.auto_clear = not self._persist

        # Load palette (v3 only)
        if hasattr(self.emulator._os, 'bg_palette'):
            self.emulator._os.bg_palette = scene.bg_palette
        if hasattr(self.emulator._os, 'fg_palette'):
            self.emulator._os.fg_palette = scene.fg_palette

        self._update_status()
        return True

    def _save_current_as_scene(self):
        """Save current state as a new scene in the active setlist."""
        collection = self._scene_manager.active_collection
        if not collection:
            QMessageBox.warning(
                self,
                "No Active Setlist",
                "Please select an active scene setlist first.\n\n"
                "Use Scenes > Active Setlist to select or create one."
            )
            return

        # Get current mode info
        current_mode = self.emulator._current_mode
        if not current_mode:
            QMessageBox.warning(self, "No Mode", "No mode is currently loaded.")
            return

        # Generate scene ID
        scene_id = collection.generate_scene_id()

        # Create scene from current state
        scene = Scene.from_current_state(
            scene_id=scene_id,
            mode_name=current_mode.name,
            mode_path=str(current_mode.path.parent.relative_to(
                Path(self.emulator.settings.modes_path)
            )),
            os_obj=self.emulator._os
        )

        # Add to setlist
        self._scene_manager.add_scene(collection.name, scene)

        # Save thumbnail
        self._scene_manager.save_thumbnail(
            collection.name,
            scene_id,
            self._pygame_widget.surface
        )

        self._status_bar.showMessage(
            f"Saved scene to '{collection.name}' ({len(collection.scenes)} scenes)",
            2000
        )

    def _on_mode_selected(self, index: int):
        """Handle mode selection."""
        mode = self.emulator.mode_loader.select_mode(index)
        if mode:
            self.emulator._current_mode = mode
            self.emulator._os.mode = mode.name
            self.emulator._mode_initialized = False
            self._update_status()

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

    def _get_current_mode_os(self) -> str:
        """Determine if current mode is v2 or v3 based on its path."""
        mode = self.emulator._current_mode
        if mode:
            path_str = str(mode.path)
            if '/V2/' in path_str or '\\V2\\' in path_str:
                return "v2"
            elif '/V3/' in path_str or '\\V3\\' in path_str:
                return "v3"
        return self.emulator.settings.os_version  # Fallback to current OS

    def _save_scene_to_collection(self):
        """Save current state as a new scene appended to the active setlist.

        Matches EYESY hardware behavior: save button appends to scene list.
        """
        collection = self._scene_manager.active_collection
        if not collection:
            self._status_bar.showMessage("No setlist active - open Scene Manager", 2000)
            return

        current_mode = self.emulator._current_mode
        if not current_mode:
            self._status_bar.showMessage("No mode loaded", 2000)
            return

        # Check for OS mismatch (if warnings enabled)
        if self.emulator.settings.warn_version_mismatch:
            mode_os = self._get_current_mode_os()
            if mode_os != collection.os_version:
                reply = QMessageBox.warning(
                    self, "OS Version Mismatch",
                    f'"{current_mode.name}" is a {mode_os} mode, but setlist '
                    f'"{collection.name}" is configured for {collection.os_version}.\n\n'
                    f"Scenes exported to {collection.os_version} hardware won't find this mode.",
                    QMessageBox.StandardButton.Cancel | QMessageBox.StandardButton.Yes,
                    QMessageBox.StandardButton.Cancel
                )
                if reply != QMessageBox.StandardButton.Yes:
                    return

        # Generate unique scene ID
        scene_id = collection.generate_scene_id()

        # Create scene from current state
        scene = Scene.from_current_state(
            scene_id=scene_id,
            mode_name=current_mode.name,
            mode_path=str(current_mode.path.parent.relative_to(
                Path(self.emulator.settings.modes_path)
            )),
            os_obj=self.emulator._os
        )

        # Add to setlist
        self._scene_manager.add_scene(collection.name, scene)

        # Save thumbnail
        self._scene_manager.save_thumbnail(
            collection.name,
            scene_id,
            self._pygame_widget.surface
        )

        # Set as active scene
        new_index = len(collection.scenes) - 1
        self._scene_manager.set_active_scene_index(new_index)

        self._status_bar.showMessage(
            f"Saved scene {new_index + 1} to '{collection.name}'", 2000
        )

        # Refresh Scene Manager dialog if open
        if hasattr(self, '_scene_manager_dialog') and self._scene_manager_dialog is not None:
            mode_names = self.emulator.mode_loader.get_mode_names()
            self._scene_manager_dialog.refresh(mode_names)

    def _delete_scene_from_collection(self):
        """Delete the current scene from the active setlist.

        Matches EYESY hardware behavior: delete removes current scene.
        """
        collection = self._scene_manager.active_collection
        if not collection:
            self._status_bar.showMessage("No setlist active", 2000)
            return

        scene_index = self._scene_manager.active_scene_index
        if scene_index < 0 or scene_index >= len(collection.scenes):
            self._status_bar.showMessage("No scene selected", 2000)
            return

        scene = collection.scenes[scene_index]
        scene_num = scene_index + 1

        # Remove the scene
        self._scene_manager.remove_scene(collection.name, scene_index)

        # Show confirmation
        remaining = len(collection.scenes)
        if remaining > 0:
            self._status_bar.showMessage(
                f"Deleted scene {scene_num} ({remaining} remaining)", 2000
            )
        else:
            self._status_bar.showMessage(
                f"Deleted scene {scene_num} (setlist empty)", 2000
            )

        # Refresh Scene Manager dialog if open
        if hasattr(self, '_scene_manager_dialog') and self._scene_manager_dialog is not None:
            mode_names = self.emulator.mode_loader.get_mode_names()
            self._scene_manager_dialog.refresh(mode_names)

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
                # Build CC map from saved settings (OS-specific)
                cc_mappings = self.emulator.settings.get_all_midi_cc(self.emulator._os_version)
                cc_map = {}
                for i in range(1, 6):
                    cc = cc_mappings.get(f"knob{i}", -1)
                    if cc >= 0:
                        cc_map[cc] = i

                success = self.emulator.controller_manager.set_midi_device(
                    name,
                    cc_map=cc_map if cc_map else None
                )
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
        self._link_last_beat = -1  # Reset Link tracking on source switch
        self._midi_clock_beat_count = 0  # Reset MIDI clock tracking
        print(f"Trigger source: {source}")

    def _process_midi_events(self, events):
        """Process MIDI controller events."""
        from controllers.base import EventType

        for event in events:
            if event.type == EventType.TRIGGER:
                # Note on - update display and OS midi_notes
                if event.note_number is not None:
                    self._midi_notes[event.note_number] = True
                    self.emulator._os.midi_notes[event.note_number] = True

                # Fire trigger if MIDI Notes trigger source selected
                if self._trigger_source == "midi_notes":
                    self.emulator._os.trigger = True

            elif event.type == EventType.NOTE_OFF:
                # Note off - update display and OS midi_notes
                if event.note_number is not None:
                    self._midi_notes[event.note_number] = False
                    self.emulator._os.midi_notes[event.note_number] = False

            elif event.type == EventType.KNOB_CHANGE:
                # CC message - update knob (user input takes priority)
                if event.knob_index and event.knob_value is not None:
                    self._user_knobs[event.knob_index - 1] = event.knob_value
                    self.emulator._os.set_knob(event.knob_index, event.knob_value)
                    self.emulator.settings.set_knob(event.knob_index, event.knob_value)

            elif event.type == EventType.PROGRAM_CHANGE:
                # Program Change - scene recall (v3 only)
                if event.program_number is not None:
                    self._handle_program_change(event.program_number)

            elif event.type == EventType.MIDI_CLOCK:
                # MIDI Clock tick — always increment OS midi_clk
                self.emulator._os.midi_clk_tick()
                # Fire trigger on beat/eighth boundaries when transport is playing
                if self._midi_transport_playing:
                    self._midi_clock_beat_count += 1
                    if self._trigger_source == "midi_clock_quarter" and self._midi_clock_beat_count >= 24:
                        self._midi_clock_beat_count = 0
                        self.emulator._os.trigger = True
                    elif self._trigger_source == "midi_clock_eighth" and self._midi_clock_beat_count >= 12:
                        self._midi_clock_beat_count -= 12  # Subtract to maintain quarter alignment
                        self.emulator._os.trigger = True

            elif event.type == EventType.MIDI_START:
                self._midi_transport_playing = True
                self._midi_clock_beat_count = 0
                self.emulator._os.midi_clk = 0

            elif event.type == EventType.MIDI_STOP:
                self._midi_transport_playing = False

            elif event.type == EventType.MIDI_CONTINUE:
                self._midi_transport_playing = True

    def _handle_program_change(self, program_number: int) -> None:
        """Handle MIDI Program Change for scene recall.

        v2 behavior: Implicit mapping - PC N recalls Scene N+1 (PC 0 = Scene 1)
        v3 behavior: Explicit mapping via pc_map, falls back to implicit if not mapped

        Args:
            program_number: PC number (0-127, where Ableton shows 1-128)
        """
        print(f"PC Handler: Received PC {program_number}, OS version: {self.emulator._os_version}")

        collection = self._scene_manager.active_collection
        if not collection:
            # No active setlist - ignore PC
            print("PC Handler: No active setlist")
            return

        if self.emulator._os_version == "v3":
            # v3: Use explicit PC mapping (configured via Scenes > MIDI PC Mapping)
            scene_index = collection.get_scene_index_for_pc(program_number)
            if scene_index < 0:
                # PC not mapped to any scene
                self._status_bar.showMessage(
                    f"PC {program_number + 1}: not mapped", 1500
                )
                return
        else:
            # v2: Implicit mapping - PC N = Scene index N (PC 0 = Scene 1)
            scene_index = program_number
            if scene_index >= len(collection.scenes):
                # PC beyond scene count - ignore
                self._status_bar.showMessage(
                    f"PC {program_number + 1}: no scene at index {scene_index + 1}", 1500
                )
                return

        # Load the scene
        scene = collection.scenes[scene_index]
        if self._load_scene_state(scene):
            # Update active scene index
            self._scene_manager.set_active_scene_index(scene_index)
            self.emulator.settings.active_scene_index = scene_index
            self.emulator.settings.save()

            self._status_bar.showMessage(
                f"PC {program_number + 1} → Scene {scene_index + 1}: {scene.mode}", 2000
            )

    def _toggle_link(self):
        """Toggle Ableton Link."""
        if self._link_manager is None:
            try:
                from sync import LinkManager, LINK_AVAILABLE
                if not LINK_AVAILABLE:
                    QMessageBox.information(
                        self, "Ableton Link",
                        "Ableton Link is not available.\n\n"
                        "The 'aalink' library could not be loaded."
                    )
                    self._link_action.setChecked(False)
                    return
                self._link_manager = LinkManager()
            except ImportError:
                QMessageBox.information(
                    self, "Ableton Link",
                    "Ableton Link is not available.\n\n"
                    "The 'aalink' library could not be loaded."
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

    def _toggle_warn_mismatch(self):
        """Toggle version mismatch warning setting."""
        enabled = self._warn_mismatch_action.isChecked()
        self.emulator.settings.warn_version_mismatch = enabled
        self.emulator.settings.save()
        status = "enabled" if enabled else "disabled"
        self._status_bar.showMessage(f"Version mismatch warning {status}", 2000)

    def _set_video_output(self, method: str):
        """Switch video output method. Disables current, enables new."""
        # Disable all current outputs
        if self._syphon_enabled:
            self._disable_syphon()
        if self._ndi_enabled:
            self._disable_ndi()
        if self._virtualcam_enabled:
            self._disable_virtualcam()

        # Enable selected method
        if method == "syphon":
            self._enable_syphon()
        elif method == "ndi":
            self._enable_ndi()
        elif method == "virtualcam":
            self._enable_virtualcam()
        else:
            # "disabled" - save setting and update menu
            self.emulator.settings.video_output_method = "disabled"
            self.emulator.settings.save()
            self._status_bar.showMessage("Video output disabled", 2000)

        # Update menu checkmarks
        self._update_video_output_menu(method)

    def _update_video_output_menu(self, active_method: str):
        """Update radio checkmarks on video output menu."""
        for key, action in self._video_output_actions.items():
            action.setChecked(key == active_method)

    # --- Syphon ---

    def _enable_syphon(self):
        """Enable Syphon video output for VJ apps."""
        if not SYPHON_AVAILABLE:
            QMessageBox.warning(
                self, "Syphon Unavailable",
                "Syphon is not available.\n\n"
                "The syphon-python library could not be loaded."
            )
            self._update_video_output_menu("disabled")
            return

        try:
            # Create Syphon Metal server
            self._syphon_server = syphon.SyphonMetalServer("Pysey")

            # Get current resolution for texture
            width = self._pygame_widget._native_width
            height = self._pygame_widget._native_height

            # Create Metal texture for frame output
            self._syphon_texture = create_mtl_texture(
                self._syphon_server.device,
                width,
                height
            )

            self._syphon_enabled = True

            # Save setting
            self.emulator.settings.video_output_method = "syphon"
            self.emulator.settings.save()

            self._status_bar.showMessage("Syphon output enabled", 2000)
            print(f"Syphon server started: Pysey ({width}x{height})")

        except Exception as e:
            QMessageBox.critical(
                self, "Syphon Error",
                f"Failed to start Syphon server:\n{e}"
            )
            self._disable_syphon()
            self._update_video_output_menu("disabled")

    def _disable_syphon(self):
        """Disable Syphon video output."""
        # Disable flag FIRST to prevent render loop from using server during shutdown
        self._syphon_enabled = False

        # Clear texture reference
        self._syphon_texture = None

        # Don't call server.stop() explicitly - it can cause crashes due to
        # Syphon's internal dispatch threads still running during deallocation.
        # Use QTimer to delay the reference release, giving Syphon time to settle.
        if self._syphon_server:
            server = self._syphon_server
            self._syphon_server = None
            QTimer.singleShot(500, lambda s=server: None)

    # --- NDI ---

    def _enable_ndi(self):
        """Enable NDI video output for network-based receivers."""
        if not NDI_AVAILABLE:
            QMessageBox.warning(
                self, "NDI Unavailable",
                "NDI is not available.\n\n"
                "Install cyndilib: pip install cyndilib"
            )
            self._update_video_output_menu("disabled")
            return

        try:
            width = self._pygame_widget._native_width
            height = self._pygame_widget._native_height

            # Create NDI video frame
            self._ndi_frame = NdiVideoFrame()
            self._ndi_frame.set_fourcc(NdiFourCC.RGBA)
            self._ndi_frame.set_resolution(width, height)

            # Create NDI sender
            self._ndi_sender = NdiSender("Pysey")
            self._ndi_sender.set_video_frame(self._ndi_frame)
            self._ndi_sender.open()

            self._ndi_enabled = True

            # Save setting
            self.emulator.settings.video_output_method = "ndi"
            self.emulator.settings.save()

            self._status_bar.showMessage("NDI output enabled", 2000)
            print(f"NDI sender started: Pysey ({width}x{height})")

        except Exception as e:
            QMessageBox.critical(
                self, "NDI Error",
                f"Failed to start NDI sender:\n{e}"
            )
            self._disable_ndi()
            self._update_video_output_menu("disabled")

    def _disable_ndi(self):
        """Disable NDI video output."""
        self._ndi_enabled = False

        if self._ndi_sender:
            try:
                self._ndi_sender.close()
            except Exception:
                pass
            self._ndi_sender = None
        self._ndi_frame = None

    def _send_to_ndi(self, surface):
        """Send pygame surface to NDI receiver.

        Args:
            surface: pygame.Surface to send (mode output without OSD)
        """
        if not self._ndi_enabled:
            return
        sender = self._ndi_sender
        frame = self._ndi_frame
        if not sender or not frame:
            return

        try:
            import pygame.surfarray

            # Convert pygame surface to numpy array
            # surfarray returns (W,H,3) in column-major order
            rgb = pygame.surfarray.array3d(surface)
            rgb = np.transpose(rgb, (1, 0, 2))  # (W,H,3) -> (H,W,3)
            # NDI uses top-left origin (same as pygame), no flip needed

            height, width = rgb.shape[:2]

            # Create RGBA array
            rgba = np.zeros((height, width, 4), dtype=np.uint8)
            rgba[:, :, :3] = rgb
            rgba[:, :, 3] = 255

            # Check if resolution changed
            if width != frame.xres or height != frame.yres:
                frame.set_resolution(width, height)

            # Write frame data (cyndilib expects flat 1D buffer) and send
            frame.write_data(rgba.ravel())
            sender.send_video()

        except Exception as e:
            if not hasattr(self, '_ndi_error_logged'):
                print(f"NDI frame error: {e}")
                self._ndi_error_logged = True

    # --- Virtual Camera ---

    def _enable_virtualcam(self):
        """Enable Virtual Camera output for Zoom, OBS, streaming apps."""
        if not VIRTUALCAM_AVAILABLE:
            QMessageBox.warning(
                self, "Virtual Camera Unavailable",
                "pyvirtualcam is not available.\n\n"
                "Install it: pip install pyvirtualcam\n"
                "Also requires OBS 30+ installed on macOS."
            )
            self._update_video_output_menu("disabled")
            return

        try:
            width = self._pygame_widget._native_width
            height = self._pygame_widget._native_height

            self._virtualcam = pyvirtualcam.Camera(
                width=width,
                height=height,
                fps=30,
                fmt=pyvirtualcam.PixelFormat.RGB
            )

            self._virtualcam_enabled = True

            # Save setting
            self.emulator.settings.video_output_method = "virtualcam"
            self.emulator.settings.save()

            self._status_bar.showMessage(f"Virtual Camera enabled ({self._virtualcam.device})", 3000)
            print(f"Virtual Camera started: {self._virtualcam.device} ({width}x{height})")

        except Exception as e:
            error_msg = str(e)
            extra = ""
            if "OBS" in error_msg or "not found" in error_msg.lower():
                extra = (
                    "\n\nVirtual Camera requires OBS 30+ installed.\n"
                    "First-time setup: Launch OBS, click 'Start Virtual Camera', "
                    "then 'Stop Virtual Camera', then close OBS."
                )
            QMessageBox.critical(
                self, "Virtual Camera Error",
                f"Failed to start Virtual Camera:\n{e}{extra}"
            )
            self._disable_virtualcam()
            self._update_video_output_menu("disabled")

    def _disable_virtualcam(self):
        """Disable Virtual Camera output."""
        self._virtualcam_enabled = False

        if self._virtualcam:
            try:
                self._virtualcam.close()
            except Exception:
                pass
            self._virtualcam = None

    def _send_to_virtualcam(self, surface):
        """Send pygame surface to Virtual Camera.

        Args:
            surface: pygame.Surface to send (mode output without OSD)
        """
        if not self._virtualcam_enabled:
            return
        cam = self._virtualcam
        if not cam:
            return

        try:
            import pygame.surfarray

            # Convert pygame surface to numpy array
            rgb = pygame.surfarray.array3d(surface)
            rgb = np.transpose(rgb, (1, 0, 2))  # (W,H,3) -> (H,W,3)
            # Virtual Camera expects top-left origin (same as pygame), no flip needed

            # Check if resolution changed - need to recreate camera
            height, width = rgb.shape[:2]
            if width != cam.width or height != cam.height:
                # pyvirtualcam doesn't support dynamic resize, recreate
                cam.close()
                self._virtualcam = pyvirtualcam.Camera(
                    width=width, height=height, fps=30,
                    fmt=pyvirtualcam.PixelFormat.RGB
                )
                cam = self._virtualcam

            cam.send(rgb)

        except Exception as e:
            if not hasattr(self, '_virtualcam_error_logged'):
                print(f"Virtual Camera frame error: {e}")
                self._virtualcam_error_logged = True

    def _send_to_syphon(self, surface):
        """Send pygame surface to Syphon server.

        Args:
            surface: pygame.Surface to send (mode output without OSD)
        """
        # Capture references locally to avoid race conditions during disable
        if not self._syphon_enabled:
            return
        server = self._syphon_server
        texture = self._syphon_texture
        if not server or not texture:
            return

        try:
            import pygame.surfarray

            # Convert pygame surface to numpy array
            # surfarray.array3d returns (width, height, 3) in column-major format
            rgb = pygame.surfarray.array3d(surface)

            # Transpose from (W, H, 3) to (H, W, 3) for row-major image format
            rgb = np.transpose(rgb, (1, 0, 2))

            # Fix orientation for Syphon/Metal:
            # Flip vertically: pygame is top-left origin, Metal is bottom-left
            rgb = np.flipud(rgb)

            # Get dimensions
            height, width = rgb.shape[:2]

            # Create RGBA array (Syphon Metal expects RGBA)
            rgba = np.zeros((height, width, 4), dtype=np.uint8)
            rgba[:, :, :3] = rgb
            rgba[:, :, 3] = 255  # Fully opaque

            # Check if texture size matches (resolution may have changed)
            if (width != self._pygame_widget._native_width or
                height != self._pygame_widget._native_height):
                # Recreate texture at new size
                texture = create_mtl_texture(
                    server.device,
                    self._pygame_widget._native_width,
                    self._pygame_widget._native_height
                )
                self._syphon_texture = texture

            # Copy to Metal texture and publish
            copy_image_to_mtl_texture(rgba, texture)
            server.publish_frame_texture(texture)

        except Exception as e:
            # Don't spam console on every frame error
            if not hasattr(self, '_syphon_error_logged'):
                print(f"Syphon frame error: {e}")
                self._syphon_error_logged = True

    def _update_status(self):
        """Update status bar."""
        mode_name = self.emulator._current_mode.name if self.emulator._current_mode else "None"
        self._mode_label.setText(f"Mode: {mode_name}")
        # Get actual OS version from the OS object (e.g., "v2.1" not "v2")
        os_version = self.emulator._os.os_version if self.emulator._os else "None"
        self._os_label.setText(f"OS: {os_version}")
        self._audio_label.setText(f"Audio: {self.emulator.audio_manager.source_name}")

    def _draw_smpte_bars(self, surface):
        """Draw SMPTE color bars test pattern on the given surface."""
        w, h = surface.get_size()

        # SMPTE color bar proportions (16:9 adjusted)
        top_height = int(h * 0.67)      # Main color bars
        mid_height = int(h * 0.08)      # Reverse/complement bars
        bot_height = h - top_height - mid_height  # Bottom section

        # Top section: 7 main color bars (Gray, Yellow, Cyan, Green, Magenta, Red, Blue)
        top_colors = [
            (192, 192, 192),  # Gray (75% white)
            (192, 192, 0),    # Yellow
            (0, 192, 192),    # Cyan
            (0, 192, 0),      # Green
            (192, 0, 192),    # Magenta
            (192, 0, 0),      # Red
            (0, 0, 192),      # Blue
        ]
        bar_width = w // 7
        for i, color in enumerate(top_colors):
            x = i * bar_width
            width = bar_width if i < 6 else (w - x)  # Last bar fills remaining
            pygame.draw.rect(surface, color, (x, 0, width, top_height))

        # Middle section: Reverse bars (Blue, Black, Magenta, Black, Cyan, Black, Gray)
        mid_colors = [
            (0, 0, 192),      # Blue
            (19, 19, 19),     # Black
            (192, 0, 192),    # Magenta
            (19, 19, 19),     # Black
            (0, 192, 192),    # Cyan
            (19, 19, 19),     # Black
            (192, 192, 192),  # Gray
        ]
        mid_y = top_height
        for i, color in enumerate(mid_colors):
            x = i * bar_width
            width = bar_width if i < 6 else (w - x)
            pygame.draw.rect(surface, color, (x, mid_y, width, mid_height))

        # Bottom section: PLUGE and black level reference
        bot_y = top_height + mid_height

        # Bottom is divided into sections
        # First 5/7: -I, White, +Q, then black sections
        # Last 2/7: Black reference bars

        section_width = w // 7

        # -I (dark blue-purple)
        pygame.draw.rect(surface, (0, 33, 76), (0, bot_y, section_width, bot_height))

        # White (100%)
        pygame.draw.rect(surface, (255, 255, 255), (section_width, bot_y, section_width, bot_height))

        # +Q (dark purple)
        pygame.draw.rect(surface, (50, 0, 106), (section_width * 2, bot_y, section_width, bot_height))

        # Super black, black, slightly lighter black (PLUGE)
        pluge_width = section_width * 4 // 3
        pygame.draw.rect(surface, (19, 19, 19), (section_width * 3, bot_y, pluge_width, bot_height))

        # 3.5% black (sub-black)
        sub_black_x = section_width * 3 + pluge_width
        pygame.draw.rect(surface, (9, 9, 9), (sub_black_x, bot_y, pluge_width // 3, bot_height))

        # 7.5% black (reference black)
        ref_black_x = sub_black_x + pluge_width // 3
        pygame.draw.rect(surface, (19, 19, 19), (ref_black_x, bot_y, pluge_width // 3, bot_height))

        # 11.5% black (super black)
        super_black_x = ref_black_x + pluge_width // 3
        remaining = w - super_black_x
        pygame.draw.rect(surface, (29, 29, 29), (super_black_x, bot_y, remaining, bot_height))

    def _draw_empty_state_prompt(self, surface):
        """Draw a prompt overlay when no modes are loaded."""
        w, h = surface.get_size()

        # Initialize font if needed
        if self._osd_font is None:
            font_path = get_asset_path("assets/fonts/JetBrainsMono-Regular.ttf")
            if font_path.exists():
                self._osd_font = pygame.font.Font(str(font_path), 16)
                self._osd_font_small = pygame.font.Font(str(font_path), 12)
            else:
                self._osd_font = pygame.font.SysFont("monospace", 16)
                self._osd_font_small = pygame.font.SysFont("monospace", 12)

        # Create semi-transparent overlay box
        box_width = 480
        box_height = 160
        box_x = (w - box_width) // 2
        box_y = (h - box_height) // 2

        # Draw box background
        overlay = pygame.Surface((box_width, box_height), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 220))
        surface.blit(overlay, (box_x, box_y))

        # Draw border
        pygame.draw.rect(surface, (100, 100, 100), (box_x, box_y, box_width, box_height), 1)

        # Draw text
        os_version = getattr(self.emulator, '_os_version', 'v3')
        os_name = "v2.3" if os_version == "v2" else "v3.1"

        lines = [
            ("No modes installed", (255, 255, 255), self._osd_font),
            ("", None, None),
            (f"To get started with EYESY OS {os_name} modes:", (180, 180, 180), self._osd_font_small),
            ("", None, None),
            ("File > Install All Official Modes...", (100, 200, 255), self._osd_font),
            ("", None, None),
            ("(or Cmd+D to browse individual modes)", (120, 120, 120), self._osd_font_small),
        ]

        y = box_y + 20
        for text, color, font in lines:
            if font and color:
                rendered = font.render(text, True, color)
                text_x = box_x + (box_width - rendered.get_width()) // 2
                surface.blit(rendered, (text_x, y))
            y += 20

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
            elif self._trigger_source in ("link_quarter", "link_eighth"):
                # Link trigger - fires on beat or eighth note boundaries
                if self._link_manager and self._link_enabled:
                    current_beat = self._link_manager.beat  # float
                    if self._trigger_source == "link_quarter":
                        # Fire on integer beat changes (0, 1, 2, 3...)
                        current_unit = int(current_beat)
                    else:
                        # Fire on half-beat changes (0, 0.5, 1, 1.5, 2, 2.5...)
                        current_unit = int(current_beat * 2)
                    if current_unit != self._link_last_beat:
                        self.emulator._os.trigger = True
                        self._link_last_beat = current_unit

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

                    # Cache draw function's calling convention (avoids inspect.signature every frame)
                    self._mode_draw_needs_screen = needs_screen_arg(self.emulator._current_mode.draw)

                    self.emulator._mode_initialized = True

                # Restore user knob values before mode draws
                # This ensures user adjustments take priority over any mode-written knob values
                for i in range(5):
                    self.emulator._os.set_knob(i + 1, self._user_knobs[i])

                # Pre-draw
                self.emulator._os.pre_draw()

                # Draw - use cached calling convention (avoids inspect.signature every frame)
                try:
                    if self._mode_draw_needs_screen:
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
                # Fallback display - SMPTE color bars
                self._draw_smpte_bars(self._pygame_widget.surface)
                # Still show trigger state even without a mode
                self._trigger_state_for_osd = time.time() < getattr(self, '_trigger_on_until', 0)

                # Show empty state prompt if no modes are available
                if self.emulator.mode_loader.mode_count == 0:
                    self._draw_empty_state_prompt(self._pygame_widget.surface)

            # Reset audio manager trigger state
            self.emulator.audio_manager.reset_trigger()

            # Composite mode surface to display surface (clean copy)
            # This ensures modes never see OSD content
            self._pygame_widget.composite_for_display()

            # Send to active video output (before OSD, so receivers get clean video)
            if self._syphon_enabled:
                self._send_to_syphon(self._pygame_widget.surface)
            elif self._ndi_enabled:
                self._send_to_ndi(self._pygame_widget.surface)
            elif self._virtualcam_enabled:
                self._send_to_virtualcam(self._pygame_widget.surface)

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

    def _init_osd_resources(self):
        """Initialize OSD fonts and surface once (not per frame)."""
        if self._osd_font is None:
            font_path = get_asset_path("assets/fonts/JetBrainsMono-Regular.ttf")
            if font_path.exists():
                self._osd_font = pygame.font.Font(str(font_path), 16)
                self._osd_font_small = pygame.font.Font(str(font_path), 12)
            else:
                # Fallback to system font
                self._osd_font = pygame.font.SysFont("monospace", 16)
                self._osd_font_small = pygame.font.SysFont("monospace", 12)

        if self._osd_surface is None:
            # Pre-allocate max-size surface (600 handles both v2 and v3)
            self._osd_surface = pygame.Surface((400, 600), pygame.SRCALPHA)

    def _render_osd(self):
        """Render the OSD overlay on display surface (not mode surface)."""
        surface = self._pygame_widget.display_surface

        # Initialize resources on first call (not every frame)
        self._init_osd_resources()

        # Clear pre-allocated surface (much faster than creating new one)
        self._osd_surface.fill((0, 0, 0, 0))
        overlay = self._osd_surface

        # v3 needs more height for stereo input bars + palette info
        is_v3 = self.emulator._os_version == "v3"
        osd_height = 580 if is_v3 else 520

        y = 10
        line_height = 22
        small_line = 18

        # OSD color scheme
        color_label = (255, 255, 255)      # White for labels
        color_nav = (100, 200, 255)        # Cyan/blue for navigation values (Mode, Setlist, Scene)
        color_value = (0, 255, 0)          # Green for active settings values
        color_inactive = (100, 100, 100)   # Dark grey for OFF/NO/None states

        # Mode info (name and index on same line)
        mode = self.emulator._current_mode
        label = self._osd_font.render("Mode: ", True, color_label)
        overlay.blit(label, (10, y))
        if mode:
            mode_idx = self.emulator.mode_loader.current_index + 1
            mode_count = self.emulator.mode_loader.mode_count
            # Truncate name if needed, then add index
            max_name_len = 22
            name = mode.name[:max_name_len] + "..." if len(mode.name) > max_name_len else mode.name
            value_text = f"{name} ({mode_idx} of {mode_count})"
            value = self._osd_font.render(value_text, True, color_nav)
            overlay.blit(value, (70, y))
        else:
            value = self._osd_font.render("None", True, color_inactive)
            overlay.blit(value, (70, y))
        y += line_height

        # Scene setlist info (if active)
        active_collection = self._scene_manager.active_collection
        if active_collection and active_collection.scenes:
            scene_idx = self._scene_manager.active_scene_index + 1
            label = self._osd_font.render("Setlist: ", True, color_label)
            overlay.blit(label, (10, y))
            value_text = f"{active_collection.name} ({scene_idx}/{len(active_collection.scenes)})"
            value = self._osd_font.render(value_text, True, color_nav)
            overlay.blit(value, (125, y))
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

        # OSD overlay offset on display surface (where overlay is blitted)
        osd_offset_x, osd_offset_y = 20, 20

        # Build hit-test rectangles for mouse interaction
        self._knob_bar_rects = []

        for i in range(1, 6):
            value = self.emulator._os.get_knob(i)
            x_pos = knob_start_x + (i - 1) * (bar_width + bar_spacing)

            # Store rectangle in display surface coordinates for hit testing
            display_rect = pygame.Rect(
                osd_offset_x + x_pos,
                osd_offset_y + knob_y,
                bar_width,
                bar_height
            )
            self._knob_bar_rects.append((i, display_rect))

            # Background bar (empty)
            pygame.draw.rect(overlay, (60, 60, 60),
                           (x_pos, knob_y, bar_width, bar_height))

            # Value bar (filled from bottom)
            fill_height = int(value * bar_height)
            fill_y = knob_y + bar_height - fill_height
            color = (50, 255, 50) if i == self._selected_knob else (0, 180, 0)
            pygame.draw.rect(overlay, color,
                           (x_pos, fill_y, bar_width, fill_height))

            # Border if selected (white)
            if i == self._selected_knob:
                pygame.draw.rect(overlay, (255, 255, 255),
                               (x_pos, knob_y, bar_width, bar_height), 1)

            # Highlight border if being dragged (yellow, thicker, outside the bar)
            if i == self._dragging_knob:
                pygame.draw.rect(overlay, (255, 255, 100),
                               (x_pos - 2, knob_y - 2, bar_width + 4, bar_height + 4), 2)

            # Value label below bar (centered)
            val_text = self._osd_font_small.render(f"{value:.2f}", True, (180, 180, 180))
            text_width = val_text.get_width()
            text_x = x_pos + (bar_width - text_width) // 2
            overlay.blit(val_text, (text_x, knob_y + bar_height + 2))

        y = knob_y + bar_height + small_line + 5  # Account for visual offset

        # Input Level (v3 shows stereo L/R, v2 shows mono)
        is_v3 = self.emulator._os_version == "v3"

        if is_v3:
            # Stereo: Input L and Input R
            level_l = self.emulator.audio_manager.peak_level_l
            level_r = self.emulator.audio_manager.peak_level_r

            # Input L
            text = self._osd_font.render("Input L:", True, (255, 255, 255))
            overlay.blit(text, (10, y))
            y += line_height + 3
            pygame.draw.rect(overlay, (60, 60, 60), (10, y, 288, 12))
            level_width = int(level_l * 288)
            level_color = (0, 255, 0) if level_l < 0.7 else ((255, 255, 0) if level_l < 0.9 else (255, 0, 0))
            pygame.draw.rect(overlay, level_color, (10, y, level_width, 12))
            y += small_line + 3

            # Input R
            text = self._osd_font.render("Input R:", True, (255, 255, 255))
            overlay.blit(text, (10, y))
            y += line_height + 3
            pygame.draw.rect(overlay, (60, 60, 60), (10, y, 288, 12))
            level_width = int(level_r * 288)
            level_color = (0, 255, 0) if level_r < 0.7 else ((255, 255, 0) if level_r < 0.9 else (255, 0, 0))
            pygame.draw.rect(overlay, level_color, (10, y, level_width, 12))
            y += small_line + 5
        else:
            # Mono: Input Level
            level = self.emulator.audio_manager.peak_level
            text = self._osd_font.render("Input Level:", True, (255, 255, 255))
            overlay.blit(text, (10, y))
            y += line_height + 3
            pygame.draw.rect(overlay, (60, 60, 60), (10, y, 288, 12))
            level_width = int(level * 288)
            level_color = (0, 255, 0) if level < 0.7 else ((255, 255, 0) if level < 0.9 else (255, 0, 0))
            pygame.draw.rect(overlay, level_color, (10, y, level_width, 12))
            y += small_line + 5

        # Trigger indicator (uses saved state from before reset)
        trig_active = getattr(self, '_trigger_state_for_osd', False)
        trig_state = "ON" if trig_active else "OFF"
        label = self._osd_font.render("Trigger: ", True, color_label)
        overlay.blit(label, (10, y))
        trig_color = color_value if trig_active else color_inactive
        value = self._osd_font.render(trig_state, True, trig_color)
        overlay.blit(value, (100, y))
        y += line_height

        # Input Gain (draggable)
        gain = self.emulator.audio_manager.gain
        label = self._osd_font.render("Input Gain: ", True, color_label)
        overlay.blit(label, (10, y))
        gain_text = f"{int(gain * 100)}%"
        # Highlight if dragging
        gain_color = (255, 255, 100) if self._dragging_gain else color_value
        value = self._osd_font.render(gain_text, True, gain_color)
        gain_x = 10 + label.get_width()
        overlay.blit(value, (gain_x, y))
        # Store rect for hit testing (in display surface coords)
        value_width = value.get_width()
        self._gain_rect = pygame.Rect(osd_offset_x + gain_x, osd_offset_y + y,
                                       value_width + 10, line_height)  # Extra padding for easier click
        y += line_height

        # Trigger Source
        src_names = {
            "audio": "Audio",
            "link_quarter": "LINK Quarter",
            "link_eighth": "LINK Eighth",
            "midi_clock_quarter": "MIDI Clk Quarter",
            "midi_clock_eighth": "MIDI Clk Eighth",
            "midi_notes": "MIDI Notes",
        }
        src_name = src_names.get(self._trigger_source, self._trigger_source)
        label = self._osd_font.render("Trigger Src: ", True, color_label)
        overlay.blit(label, (10, y))
        value = self._osd_font.render(src_name, True, color_value)
        overlay.blit(value, (10 + label.get_width(), y))
        y += line_height

        # Trigger Threshold (draggable, only relevant when source is audio)
        threshold = self.emulator.audio_manager.trigger_threshold
        label = self._osd_font.render("Trig Thresh: ", True, color_label)
        overlay.blit(label, (10, y))
        thresh_text = f"{int(threshold * 100)}%"
        # Dim if not using audio trigger, highlight if dragging
        if self._trigger_source != "audio":
            thresh_color = color_inactive
        elif self._dragging_threshold:
            thresh_color = (255, 255, 100)
        else:
            thresh_color = color_value
        value = self._osd_font.render(thresh_text, True, thresh_color)
        thresh_x = 10 + label.get_width()
        overlay.blit(value, (thresh_x, y))
        # Store rect for hit testing (only active when audio trigger)
        if self._trigger_source == "audio":
            value_width = value.get_width()
            self._threshold_rect = pygame.Rect(osd_offset_x + thresh_x, osd_offset_y + y,
                                                value_width + 10, line_height)
        else:
            self._threshold_rect = None
        y += line_height

        # MIDI Device
        midi_dev = self._midi_device if self._midi_device else "None"
        midi_dev_color = color_value if self._midi_device else color_inactive
        label = self._osd_font.render("MIDI Device: ", True, color_label)
        overlay.blit(label, (10, y))
        value = self._osd_font.render(midi_dev, True, midi_dev_color)
        overlay.blit(value, (10 + label.get_width(), y))
        y += line_height

        # MIDI Channel
        ch_text = "Omni" if self._midi_channel == -1 else str(self._midi_channel + 1)
        label = self._osd_font.render("MIDI Ch: ", True, color_label)
        overlay.blit(label, (10, y))
        value = self._osd_font.render(ch_text, True, color_value)
        overlay.blit(value, (100, y))
        y += line_height

        # Active Scene
        active_scene = self._scene_manager.active_scene
        label = self._osd_font.render("Scene: ", True, color_label)
        overlay.blit(label, (10, y))
        if active_scene:
            scene_text = f"{active_scene.mode[:20]}..." if len(active_scene.mode) > 20 else active_scene.mode
            value = self._osd_font.render(scene_text, True, color_nav)
        else:
            value = self._osd_font.render("None", True, color_inactive)
        overlay.blit(value, (75, y))
        y += line_height

        # Persist
        persist_color = color_value if self._persist else color_inactive
        label = self._osd_font.render("Persist: ", True, color_label)
        overlay.blit(label, (10, y))
        value = self._osd_font.render("ON" if self._persist else "OFF", True, persist_color)
        overlay.blit(value, (100, y))
        y += line_height

        # LINK Connected
        link_color = color_value if self._link_enabled else color_inactive
        link_status = f"Yes ({self._link_peers} peers)" if self._link_enabled else "No"
        label = self._osd_font.render("LINK: ", True, color_label)
        overlay.blit(label, (10, y))
        value = self._osd_font.render(link_status, True, link_color)
        overlay.blit(value, (70, y))
        y += line_height

        # LINK Tempo (only show if Link is enabled)
        if self._link_enabled:
            label = self._osd_font.render("Tempo: ", True, color_label)
            overlay.blit(label, (10, y))
            value = self._osd_font.render(f"{self._link_tempo:.1f} BPM", True, color_value)
            overlay.blit(value, (80, y))
            y += line_height

        # OS Version
        os_ver = self.emulator._os.os_version if self.emulator._os else "?"
        label = self._osd_font.render("OS: ", True, color_label)
        overlay.blit(label, (10, y))
        value = self._osd_font.render(os_ver, True, color_value)
        overlay.blit(value, (45, y))
        y += line_height

        # Color Palettes (v3 only - show when palette_count > 1)
        if hasattr(self.emulator._os, 'palette_count') and self.emulator._os.palette_count > 1:
            fg_idx = self.emulator._os.fg_palette
            bg_idx = self.emulator._os.bg_palette
            fg_name = self.emulator._os.get_palette_name(fg_idx)
            bg_name = self.emulator._os.get_palette_name(bg_idx)
            # FG Palette
            label = self._osd_font.render("FG Palette: ", True, color_label)
            overlay.blit(label, (10, y))
            value = self._osd_font.render(f"{fg_idx} - {fg_name}", True, color_value)
            overlay.blit(value, (10 + label.get_width(), y))
            y += line_height
            # BG Palette
            label = self._osd_font.render("BG Palette: ", True, color_label)
            overlay.blit(label, (10, y))
            value = self._osd_font.render(f"{bg_idx} - {bg_name}", True, color_value)
            overlay.blit(value, (10 + label.get_width(), y))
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
            font_path = get_asset_path("assets/fonts/JetBrainsMono-Regular.ttf")
            if font_path.exists():
                self._osd_font = pygame.font.Font(str(font_path), 16)
                self._osd_font_small = pygame.font.Font(str(font_path), 12)
            else:
                self._osd_font = pygame.font.SysFont("monospace", 16)
                self._osd_font_small = pygame.font.SysFont("monospace", 12)

        # Two-column layout for keyboard shortcuts
        overlay_width = 620
        overlay_height = 380
        overlay = pygame.Surface((overlay_width, overlay_height), pygame.SRCALPHA)

        # Position: centered on screen
        screen_w, screen_h = surface.get_size()
        overlay_x = (screen_w - overlay_width) // 2
        overlay_y = (screen_h - overlay_height) // 2

        y = 12
        line_height = 24  # Larger for 16pt font
        small_line_height = 18  # For section headers (12pt)
        col1_x = 18
        col2_x = 320
        desc_offset = 115  # Space between key and description

        # Title
        title = self._osd_font.render("KEYBOARD SHORTCUTS", True, (255, 255, 255))
        overlay.blit(title, (col1_x, y))
        # "Press ? to close" with ? in green (align right edge with divider line)
        hint_x = overlay_width - col1_x - 115  # Align with line's right edge
        hint_y = y + 2
        press_text = self._osd_font_small.render("Press ", True, (255, 255, 255))
        overlay.blit(press_text, (hint_x, hint_y))
        hint_x += press_text.get_width()
        key_text = self._osd_font_small.render("?", True, (0, 255, 0))
        overlay.blit(key_text, (hint_x, hint_y))
        hint_x += key_text.get_width()
        close_text = self._osd_font_small.render(" to close", True, (255, 255, 255))
        overlay.blit(close_text, (hint_x, hint_y))
        y += line_height + 10

        # Divider line (symmetric spacing matching col1_x)
        pygame.draw.line(overlay, (100, 100, 100), (col1_x, y), (overlay_width - col1_x, y))
        y += 10

        # Left column: Navigation, Knobs, Display
        left_sections = [
            ("NAVIGATION", [
                ("\u2190 \u2192", "Mode prev/next"),
                ("Cmd + B", "Mode Manager"),
            ]),
            ("KNOBS", [
                ("1-5", "Select knob"),
                ("\u2191 \u2193", "Adjust value"),
            ]),
            ("DISPLAY", [
                ("Tab", "Toggle OSD"),
                ("Cmd + R", "Reload mode"),
                ("fn + F", "Toggle fullscreen"),
                ("Esc", "Exit fullscreen"),
            ]),
        ]

        # Right column: Audio & Visual, Scenes, Palettes (v3 only)
        right_sections = [
            ("AUDIO & VISUAL", [
                ("Space", "Trigger"),
                ("+ -", "Gain up/down"),
                ("P", "Persist/trails"),
                ("S", "Screenshot"),
            ]),
            ("SCENES", [
                ("[ ]", "Prev/next scene"),
                ("Shift + S", "Save new scene"),
                ("Shift + D", "Delete scene"),
            ]),
        ]

        os_version = getattr(self.emulator, '_os_version', self.emulator.settings.os_version)
        if os_version == "v3":
            right_sections.append(("PALETTES", [
                ("Shift + 4", "Next fg palette"),
                ("Shift + 5", "Next bg palette"),
            ]))

        # Render left column
        left_y = y
        for section_name, items in left_sections:
            section_text = self._osd_font_small.render(section_name, True, (120, 120, 120))
            overlay.blit(section_text, (col1_x, left_y))
            left_y += small_line_height
            for key, desc in items:
                key_text = self._osd_font.render(f"{key:12}", True, (0, 255, 0))
                overlay.blit(key_text, (col1_x + 10, left_y))
                desc_text = self._osd_font.render(desc, True, (255, 255, 255))
                overlay.blit(desc_text, (col1_x + desc_offset, left_y))
                left_y += line_height
            left_y += 8  # Section spacing

        # Render right column
        right_y = y
        for section_name, items in right_sections:
            section_text = self._osd_font_small.render(section_name, True, (120, 120, 120))
            overlay.blit(section_text, (col2_x, right_y))
            right_y += small_line_height
            for key, desc in items:
                key_text = self._osd_font.render(f"{key:12}", True, (0, 255, 0))
                overlay.blit(key_text, (col2_x + 10, right_y))
                desc_text = self._osd_font.render(desc, True, (255, 255, 255))
                overlay.blit(desc_text, (col2_x + desc_offset, right_y))
                right_y += line_height
            right_y += 8  # Section spacing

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
            # Build CC map from saved settings (OS-specific)
            cc_mappings = self.emulator.settings.get_all_midi_cc(self.emulator._os_version)
            cc_map = {}
            for i in range(1, 6):
                cc = cc_mappings.get(f"knob{i}", -1)
                if cc >= 0:
                    cc_map[cc] = i

            success = self.emulator.controller_manager.set_midi_device(
                self._midi_device,
                cc_map=cc_map if cc_map else None
            )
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

        # Show help overlay on first run
        if not self.emulator.settings.help_shown_on_first_run:
            self._help_visible = True
            self.emulator.settings.help_shown_on_first_run = True

        # Restore video output method
        saved_method = self.emulator.settings.video_output_method
        if saved_method == "syphon" and SYPHON_AVAILABLE:
            self._enable_syphon()
            self._update_video_output_menu("syphon")
            print("Restored Syphon output")
        elif saved_method == "ndi" and NDI_AVAILABLE:
            self._enable_ndi()
            self._update_video_output_menu("ndi")
            print("Restored NDI output")
        elif saved_method == "virtualcam" and VIRTUALCAM_AVAILABLE:
            self._enable_virtualcam()
            self._update_video_output_menu("virtualcam")
            print("Restored Virtual Camera output")

        fps = self.emulator.settings.fps
        self._timer.start(1000 // fps)  # Convert FPS to milliseconds

    def stop(self):
        """Stop the render loop."""
        self._timer.stop()

    def showEvent(self, event):
        """Set up native macOS aspect ratio constraint when window is shown."""
        super().showEvent(event)
        # Use saved resolution for aspect ratio (surfaces stay at default 1280x720)
        from os_layer.base import EyesyOS
        res_index = self.emulator.settings.video_resolution_index
        if 0 <= res_index < len(EyesyOS.SUPPORTED_RESOLUTIONS):
            width, height, _ = EyesyOS.SUPPORTED_RESOLUTIONS[res_index]
        else:
            width, height = 1280, 720
        self._update_macos_aspect_ratio(width, height)

    def _apply_resolution_to_window(self, width: int, height: int):
        """Adapt window constraints and size for a new video resolution.

        Updates minimum sizes, NSWindow aspect ratio constraint, and resizes
        the window proportionally (keeping width, adjusting height).

        Args:
            width: Native resolution width
            height: Native resolution height
        """
        aspect_ratio = width / height

        # Update minimum sizes to match new aspect ratio
        min_widget_width = 640
        min_widget_height = int(min_widget_width / aspect_ratio)
        self._pygame_widget.setMinimumSize(min_widget_width, min_widget_height)

        STATUS_BAR_HEIGHT = 30
        self.setMinimumSize(min_widget_width, min_widget_height + STATUS_BAR_HEIGHT)

        # Update NSWindow aspect ratio constraint
        self._update_macos_aspect_ratio(width, height)

        # Resize window: keep current width, adjust height to match new ratio
        current_width = self.width()
        new_height = int(current_width / aspect_ratio)

        # Clamp to screen bounds
        screen = self.screen()
        if screen:
            available = screen.availableGeometry()
            if new_height > available.height():
                new_height = available.height()
                current_width = int(new_height * aspect_ratio)

        self.resize(current_width, new_height)

    def _update_macos_aspect_ratio(self, width: int, height: int):
        """Use macOS native API to constrain window aspect ratio.

        Args:
            width: Native resolution width (e.g., 1280, 640)
            height: Native resolution height (e.g., 720, 480)
        """
        try:
            from AppKit import NSSize
            from Cocoa import NSApplication
            from math import gcd

            # Cache NSWindow reference on first call
            if not hasattr(self, '_ns_window') or self._ns_window is None:
                win_id = int(self.winId())
                ns_app = NSApplication.sharedApplication()
                self._ns_window = None

                for window in ns_app.windows():
                    if window.windowNumber() == win_id:
                        self._ns_window = window
                        break

                # Fallback: try to find by title if windowNumber didn't work
                if self._ns_window is None:
                    for window in ns_app.windows():
                        if window.title() == self.windowTitle():
                            self._ns_window = window
                            break

            if self._ns_window:
                g = gcd(width, height)
                ratio_w = width // g
                ratio_h = height // g
                self._ns_window.setContentAspectRatio_(NSSize(ratio_w, ratio_h))
                print(f"macOS aspect ratio constraint: {ratio_w}:{ratio_h}")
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

    def _show_about(self):
        """Show the About dialog."""
        dialog = AboutDialog(self)
        dialog.exec()

    # -------------------------------------------------------------------------
    # Mouse handling for OSD knob bars
    # -------------------------------------------------------------------------

    def handle_mouse_press(self, native_x: int, native_y: int, button):
        """Handle mouse press on pygame widget (coords in native 1280x720 space)."""
        if button != Qt.MouseButton.LeftButton:
            return
        if not self._show_osd:
            return

        # Check if clicking on Input Gain value
        if self._gain_rect and self._gain_rect.collidepoint(native_x, native_y):
            self._dragging_gain = True
            self._drag_start_y = native_y
            self._drag_start_value = self.emulator.audio_manager.gain
            self._update_mouse_cursor()
            return

        # Check if clicking on Trigger Threshold value
        if self._threshold_rect and self._threshold_rect.collidepoint(native_x, native_y):
            self._dragging_threshold = True
            self._drag_start_y = native_y
            self._drag_start_value = self.emulator.audio_manager.trigger_threshold
            self._update_mouse_cursor()
            return

        # Check if clicking on a knob bar
        for knob_index, rect in self._knob_bar_rects:
            if rect.collidepoint(native_x, native_y):
                self._dragging_knob = knob_index
                self._drag_start_y = native_y
                self._drag_start_value = self.emulator._os.get_knob(knob_index)
                self._selected_knob = knob_index  # Also select it for keyboard control
                self._update_mouse_cursor()
                break

    def handle_mouse_move(self, native_x: int, native_y: int):
        """Handle mouse move on pygame widget (coords in native 1280x720 space)."""
        if not self._show_osd:
            self._hovering_knob = None
            self._hovering_gain = False
            self._hovering_threshold = False
            self._update_mouse_cursor()
            return

        # If dragging gain, update gain value
        if self._dragging_gain:
            delta_y = self._drag_start_y - native_y  # Up = positive (increase)
            sensitivity = 0.01  # 100px vertical drag = full range (0-200%)
            new_value = self._drag_start_value + (delta_y * sensitivity)
            new_value = max(0.0, min(2.0, new_value))  # Gain range: 0-200%

            self.emulator.audio_manager.gain = new_value
            self.emulator.settings.audio_gain = new_value
            return

        # If dragging threshold, update threshold value
        if self._dragging_threshold:
            delta_y = self._drag_start_y - native_y  # Up = positive (increase)
            sensitivity = 0.005  # 200px vertical drag = full range (0-100%)
            new_value = self._drag_start_value + (delta_y * sensitivity)
            new_value = max(0.0, min(1.0, new_value))  # Threshold range: 0-100%

            self.emulator.audio_manager.trigger_threshold = new_value
            self.emulator.settings.trigger_threshold = new_value
            return

        # If dragging knob, update knob value (user input takes priority)
        if self._dragging_knob:
            delta_y = self._drag_start_y - native_y  # Up = positive (increase)
            sensitivity = 0.005  # 200px vertical drag = full range
            new_value = self._drag_start_value + (delta_y * sensitivity)
            new_value = max(0.0, min(1.0, new_value))

            self._user_knobs[self._dragging_knob - 1] = new_value
            self.emulator._os.set_knob(self._dragging_knob, new_value)
            self.emulator.settings.set_knob(self._dragging_knob, new_value)
            return

        # Check hover state (only when not dragging)
        old_hover_knob = self._hovering_knob
        old_hover_gain = self._hovering_gain
        old_hover_threshold = self._hovering_threshold
        self._hovering_knob = None
        self._hovering_gain = False
        self._hovering_threshold = False

        # Check gain hover
        if self._gain_rect and self._gain_rect.collidepoint(native_x, native_y):
            self._hovering_gain = True
        # Check threshold hover
        elif self._threshold_rect and self._threshold_rect.collidepoint(native_x, native_y):
            self._hovering_threshold = True
        else:
            # Check knob hover
            for knob_index, rect in self._knob_bar_rects:
                if rect.collidepoint(native_x, native_y):
                    self._hovering_knob = knob_index
                    break

        if (old_hover_knob != self._hovering_knob or
            old_hover_gain != self._hovering_gain or
            old_hover_threshold != self._hovering_threshold):
            self._update_mouse_cursor()

    def handle_mouse_release(self, native_x: int, native_y: int, button):
        """Handle mouse release on pygame widget."""
        if button == Qt.MouseButton.LeftButton:
            self._dragging_knob = None
            self._dragging_gain = False
            self._dragging_threshold = False
            self._update_mouse_cursor()

    def _update_mouse_cursor(self):
        """Update cursor based on hover/drag state."""
        if (self._dragging_knob or self._hovering_knob or
            self._dragging_gain or self._hovering_gain or
            self._dragging_threshold or self._hovering_threshold):
            self._pygame_widget.setCursor(Qt.CursorShape.SizeVerCursor)
        else:
            self._pygame_widget.setCursor(Qt.CursorShape.ArrowCursor)

    def keyPressEvent(self, event):
        """Handle keyboard input."""
        key = event.key()
        modifiers = event.modifiers()

        # P key is handled by QAction shortcut (line 1568) - do NOT handle here
        # to avoid double-toggle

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

        # Scene shortcuts (matches EYESY hardware behavior)
        # Shift+S: Save current state as new scene (append to setlist)
        # Shift+D: Delete current scene from setlist
        if key == Qt.Key.Key_S and modifiers & Qt.KeyboardModifier.ShiftModifier:
            self._save_scene_to_collection()
            return
        if key == Qt.Key.Key_D and modifiers & Qt.KeyboardModifier.ShiftModifier:
            self._delete_scene_from_collection()
            return

        # Palette cycling shortcuts (v3 only, matches hardware Shift+Knob behavior)
        # Shift+4 (produces $): Cycle foreground palette
        # Shift+5 (produces %): Cycle background palette
        if key == Qt.Key.Key_Dollar:  # Shift+4 on US keyboard
            if self.emulator._os_version == "v3" and hasattr(self.emulator._os, 'cycle_fg_palette'):
                new_idx = self.emulator._os.cycle_fg_palette()
                name = self.emulator._os.get_palette_name(new_idx)
                self._status_bar.showMessage(f"FG Palette: {new_idx} - {name}", 2000)
                # Update menu checkmarks
                for i, action in self._fg_palette_actions.items():
                    action.setChecked(i == new_idx)
            return
        if key == Qt.Key.Key_Percent:  # Shift+5 on US keyboard
            if self.emulator._os_version == "v3" and hasattr(self.emulator._os, 'cycle_bg_palette'):
                new_idx = self.emulator._os.cycle_bg_palette()
                name = self.emulator._os.get_palette_name(new_idx)
                self._status_bar.showMessage(f"BG Palette: {new_idx} - {name}", 2000)
                # Update menu checkmarks
                for i, action in self._bg_palette_actions.items():
                    action.setChecked(i == new_idx)
            return

        # Number keys 1-5 select knobs (no modifiers)
        if Qt.Key.Key_1 <= key <= Qt.Key.Key_5 and modifiers == Qt.KeyboardModifier.NoModifier:
            self._selected_knob = key - Qt.Key.Key_1 + 1
            return

        # Arrow keys adjust selected knob (user input takes priority)
        if key == Qt.Key.Key_Up:
            value = self._user_knobs[self._selected_knob - 1]
            new_value = min(1.0, value + 0.02)
            self._user_knobs[self._selected_knob - 1] = new_value
            self.emulator._os.set_knob(self._selected_knob, new_value)
            self.emulator.settings.set_knob(self._selected_knob, new_value)
            return
        elif key == Qt.Key.Key_Down:
            value = self._user_knobs[self._selected_knob - 1]
            new_value = max(0.0, value - 0.02)
            self._user_knobs[self._selected_knob - 1] = new_value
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

        # [ and ] for scene navigation (loads full state)
        if key == Qt.Key.Key_BracketLeft:
            if self._scene_prev():
                collection = self._scene_manager.active_collection
                idx = self._scene_manager.active_scene_index + 1
                self._status_bar.showMessage(
                    f"Scene: {idx}/{len(collection.scenes)}",
                    2000
                )
            return
        elif key == Qt.Key.Key_BracketRight:
            if self._scene_next():
                collection = self._scene_manager.active_collection
                idx = self._scene_manager.active_scene_index + 1
                self._status_bar.showMessage(
                    f"Scene: {idx}/{len(collection.scenes)}",
                    2000
                )
            return

        # Escape exits fullscreen (Cmd+Q quits the app)
        if key == Qt.Key.Key_Escape:
            if self.isFullScreen():
                self.showNormal()
            return

        super().keyPressEvent(event)

    def resizeEvent(self, event):
        """Handle window resize - save size to settings."""
        super().resizeEvent(event)
        # Don't save if fullscreen (we want to restore windowed size)
        if not self.isFullScreen():
            size = event.size()
            self.emulator.settings.display_width = size.width()
            self.emulator.settings.display_height = size.height()

    # ==================== Hardware Connection Methods ====================

    def _open_hardware_web(self, os_version: str):
        """Open the hardware's web interface in the default browser."""
        import webbrowser
        host = getattr(self.emulator.settings, f"hardware_{os_version}_host", "")
        if not host:
            QMessageBox.warning(
                self, "No Host Configured",
                f"No host is configured for {os_version} hardware.\n\n"
                f"Use Hardware > EYESY OS {os_version} > Connection Settings to set it."
            )
            return
        url = f"http://{host}"
        webbrowser.open(url)
        self._status_bar.showMessage(f"Opening {url}...", 2000)

    def _show_hardware_settings(self, os_version: str):
        """Show hardware connection settings dialog."""
        dialog = HardwareSettingsDialog(os_version, self.emulator.settings, self)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            values = dialog.get_values()
            setattr(self.emulator.settings, f"hardware_{os_version}_host", values['host'])
            setattr(self.emulator.settings, f"hardware_{os_version}_username", values['username'])
            setattr(self.emulator.settings, f"hardware_{os_version}_password", values['password'])
            self.emulator.settings.save()
            self._status_bar.showMessage(f"Hardware {os_version} settings saved", 2000)

    def _validate_hardware_os(self, connection, expected_os: str) -> bool:
        """Validate that connected hardware matches expected OS version.

        Probes the device filesystem to detect the actual OS version and
        compares it against what the emulator expects. Blocks on mismatch
        to prevent data corruption from using the wrong protocol.

        Args:
            connection: Connected hardware connection with sftp property.
            expected_os: The OS version the emulator is configured for ("v2" or "v3").

        Returns:
            True if OK to proceed, False if mismatch detected or user declined.
        """
        from hardware.base import detect_hardware_os

        detected = detect_hardware_os(connection.sftp)

        if detected == "unknown":
            reply = QMessageBox.question(
                self, "Unknown Hardware OS",
                "Could not detect the OS version on the connected device.\n\n"
                "Proceed anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            return reply == QMessageBox.StandardButton.Yes

        if detected != expected_os:
            detected_label = "EYESY OS v3.1" if detected == "v3" else "EYESY OS v2.3"
            expected_label = "EYESY OS v3.1" if expected_os == "v3" else "EYESY OS v2.3"

            QMessageBox.critical(
                self, "Hardware Version Mismatch",
                f"The connected device is running {detected_label}, "
                f"but the emulator is set to {expected_label}.\n\n"
                f"Using the wrong protocol could corrupt scenes and modes "
                f"on the device.\n\n"
                f"Switch to {detected_label} in View > OS Version, "
                f"then try again."
            )
            return False

        return True

    def _test_hardware_connection(self, os_version: str):
        """Test connection to hardware."""
        try:
            from hardware.base import ConnectionConfig
            from hardware.v2_connection import V2HardwareConnection
            from hardware.v3_connection import V3HardwareConnection
        except ImportError as e:
            QMessageBox.warning(
                self, "Missing Dependency",
                f"Hardware connection requires paramiko.\n\n"
                f"Install with: pip install paramiko\n\n{e}"
            )
            return

        settings = self.emulator.settings
        config = ConnectionConfig(
            host=getattr(settings, f"hardware_{os_version}_host"),
            username=getattr(settings, f"hardware_{os_version}_username"),
            password=getattr(settings, f"hardware_{os_version}_password"),
            os_version=os_version
        )

        try:
            if os_version == "v2":
                connection = V2HardwareConnection()
            else:
                connection = V3HardwareConnection()
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        self._status_bar.showMessage(f"Connecting to {config.host}...", 0)
        QApplication.processEvents()

        if connection.connect(config):
            # Detect hardware OS version
            from hardware.base import detect_hardware_os
            detected = detect_hardware_os(connection.sftp)
            detected_label = {"v2": "EYESY OS v2.3", "v3": "EYESY OS v3.1"}.get(detected, "Unknown")

            if connection.test_connection():
                modes = connection.list_modes()

                # Check for version mismatch (warning, not blocking for test)
                if detected != "unknown" and detected != os_version:
                    expected_label = "EYESY OS v3.1" if os_version == "v3" else "EYESY OS v2.3"
                    QMessageBox.warning(
                        self, "Connection Successful (Version Mismatch)",
                        f"Connected to {config.host}\n\n"
                        f"Hardware OS: {detected_label}\n"
                        f"Emulator OS: {expected_label}\n"
                        f"Found {len(modes)} modes on device.\n\n"
                        f"Warning: Push/backup/import operations require matching "
                        f"OS versions. Switch to {detected_label} in View > OS Version "
                        f"before transferring data."
                    )
                else:
                    QMessageBox.information(
                        self, "Connection Successful",
                        f"Connected to {config.host}\n\n"
                        f"Hardware OS: {detected_label}\n"
                        f"Found {len(modes)} modes on device."
                    )
                self._status_bar.showMessage("Connection successful", 2000)
            else:
                # Different paths for v2 vs v3
                if os_version == "v2":
                    modes_path = "/sdcard/Modes/Python/"
                else:
                    modes_path = "/sdcard/Modes/"
                QMessageBox.warning(
                    self, "Connection Issue",
                    f"Connected but couldn't access {modes_path}\n\n"
                    f"Hardware OS detected: {detected_label}\n\n"
                    f"Check that the device is running EYESY OS {os_version}."
                )
                self._status_bar.showMessage("Connection issue", 2000)
            connection.disconnect()
        else:
            # v3 requires SSH to be manually enabled
            if os_version == "v3":
                msg = QMessageBox(self)
                msg.setIcon(QMessageBox.Icon.Warning)
                msg.setWindowTitle("Connection Failed")
                msg.setText(f"Could not connect to {config.host}")
                msg.setInformativeText(
                    "EYESY OS v3 has SSH disabled by default.\n\n"
                    "To enable SSH:\n"
                    "1. Connect USB keyboard to EYESY\n"
                    "2. Press ESC, then Ctrl+Alt+F3\n"
                    "3. Login: music / music\n"
                    "4. Run: sudo systemctl enable ssh &&\n"
                    "   sudo systemctl start ssh\n"
                    "5. Reboot: sudo reboot"
                )
                msg.exec()
            else:
                QMessageBox.warning(
                    self, "Connection Failed",
                    f"Could not connect to {config.host}\n\n"
                    f"Check that:\n"
                    f"• The device is powered on\n"
                    f"• You're on the same network\n"
                    f"• Username and password are correct"
                )
            self._status_bar.showMessage("Connection failed", 2000)

    def _push_scenes_to_hardware(self, os_version: str):
        """Push current scene setlist to hardware."""
        # Check for active setlist
        collection = self._scene_manager.active_collection
        if not collection:
            QMessageBox.warning(
                self, "No Setlist",
                "No scene setlist is active.\n\n"
                "Select a setlist from Scenes > Active Setlist first."
            )
            return

        # Validate OS version match
        if collection.os_version != os_version:
            QMessageBox.warning(
                self, "OS Mismatch",
                f"Setlist '{collection.name}' is for {collection.os_version} "
                f"but you're targeting {os_version} hardware.\n\n"
                f"Use Hardware > EYESY {collection.os_version} instead."
            )
            return

        # Connect and push
        try:
            from hardware.base import ConnectionConfig
            from hardware.v2_connection import V2HardwareConnection
            from hardware.v3_connection import V3HardwareConnection, PushMode
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        settings = self.emulator.settings
        config = ConnectionConfig(
            host=getattr(settings, f"hardware_{os_version}_host"),
            username=getattr(settings, f"hardware_{os_version}_username"),
            password=getattr(settings, f"hardware_{os_version}_password"),
            os_version=os_version
        )

        try:
            if os_version == "v2":
                connection = V2HardwareConnection()
            else:
                connection = V3HardwareConnection()
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        # Convert scenes to dict format for push
        # Track scene IDs for PC map push (v3 only)
        scenes_data = []
        scene_ids = []  # Parallel list of scene IDs for building pc_map mapping
        for scene in collection.scenes:
            if not scene.mode:
                continue
            scene_dict = {
                'mode': scene.mode,
                'knob1': scene.knob1,
                'knob2': scene.knob2,
                'knob3': scene.knob3,
                'knob4': scene.knob4,
                'knob5': scene.knob5,
                'persist': scene.persist,
            }
            # v3 includes palette indices
            if os_version == "v3":
                scene_dict['auto_clear'] = not scene.persist
                scene_dict['fg_palette'] = scene.fg_palette
                scene_dict['bg_palette'] = scene.bg_palette
            scenes_data.append(scene_dict)
            scene_ids.append(scene.id)

        if not scenes_data:
            QMessageBox.warning(self, "No Scenes", "Setlist has no valid scenes to push.")
            return

        # For v2, use simple confirmation dialog
        if os_version == "v2":
            reply = QMessageBox.question(
                self, "Push Scenes",
                f"Push {len(scenes_data)} scenes to v2 hardware?\n\n"
                f"This will overwrite Scenes.csv on the device.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        self._status_bar.showMessage("Connecting...", 0)
        QApplication.processEvents()

        if not connection.connect(config):
            QMessageBox.warning(self, "Connection Failed", f"Could not connect to {config.host}")
            return

        # Validate hardware OS matches emulator
        if not self._validate_hardware_os(connection, os_version):
            connection.disconnect()
            return

        try:
            # For v3, handle palette reconciliation if custom palettes are used
            palette_push_result = None
            if os_version == "v3":
                # Check if any scenes use custom palettes (index >= BUILTIN count)
                from core.palette_loader import BUILTIN_PALETTE_COUNT
                custom_palette_indices = set()
                for scene in scenes_data:
                    fg = scene.get('fg_palette', 0)
                    bg = scene.get('bg_palette', 0)
                    if fg >= BUILTIN_PALETTE_COUNT:
                        custom_palette_indices.add(fg)
                    if bg >= BUILTIN_PALETTE_COUNT:
                        custom_palette_indices.add(bg)

                if custom_palette_indices:
                    self._status_bar.showMessage("Reconciling palettes...", 0)
                    QApplication.processEvents()

                    # Load local palettes
                    from pathlib import Path
                    from core.palette_loader import (
                        load_palettes, reconcile_palettes_for_push
                    )
                    system_path = Path(settings.modes_path) / "System"
                    local_palettes = load_palettes(system_path)

                    # Download hardware palettes
                    hardware_palettes = connection.get_palettes()

                    # Reconcile palettes for push
                    all_palette_indices = set()
                    for scene in scenes_data:
                        all_palette_indices.add(scene.get('fg_palette', 0))
                        all_palette_indices.add(scene.get('bg_palette', 0))

                    palette_push_result = reconcile_palettes_for_push(
                        local_palettes=local_palettes,
                        hardware_palettes=hardware_palettes,
                        scene_palette_indices=all_palette_indices
                    )

                    # Push merged palettes if we added any
                    if palette_push_result.added_count > 0:
                        self._status_bar.showMessage(
                            f"Pushing {palette_push_result.added_count} new palettes...", 0
                        )
                        QApplication.processEvents()
                        if not connection.push_palettes(palette_push_result.merged_palettes):
                            QMessageBox.warning(
                                self, "Palette Push Failed",
                                "Failed to push palettes to hardware.\n\n"
                                "Scene push cancelled."
                            )
                            return

                    # Remap scene palette indices
                    for scene in scenes_data:
                        old_fg = scene.get('fg_palette', 0)
                        old_bg = scene.get('bg_palette', 0)
                        if old_fg in palette_push_result.index_remap:
                            scene['fg_palette'] = palette_push_result.index_remap[old_fg]
                        if old_bg in palette_push_result.index_remap:
                            scene['bg_palette'] = palette_push_result.index_remap[old_bg]

            # For v3, show push mode selection dialog
            push_mode = None
            if os_version == "v3":
                dialog = V3ScenePushDialog(
                    connection=connection,
                    scenes_data=scenes_data,
                    host=config.host,
                    parent=self
                )
                if dialog.exec() != QDialog.DialogCode.Accepted:
                    return
                push_mode = dialog.selected_mode()

            self._status_bar.showMessage("Pushing scenes...", 0)
            QApplication.processEvents()

            if os_version == "v2":
                # v2 returns bool
                if connection.push_scenes(scenes_data):
                    QMessageBox.information(
                        self, "Success",
                        f"Pushed {len(scenes_data)} scenes to hardware."
                    )
                    self._status_bar.showMessage("Scenes pushed successfully", 2000)
                else:
                    QMessageBox.warning(self, "Push Failed", "Failed to push scenes to hardware.")
            else:
                # v3 returns result dict - pass scene_ids for PC map support
                result = connection.push_scenes(scenes_data, mode=push_mode, scene_ids=scene_ids)

                if result['success']:
                    # Push MIDI PC mapping if setlist has any
                    pc_map_pushed = 0
                    if collection.pc_map and result.get('scene_id_to_number'):
                        self._status_bar.showMessage("Pushing MIDI PC mappings...", 0)
                        QApplication.processEvents()
                        if connection.push_pc_map(
                            collection.pc_map,
                            result['scene_id_to_number'],
                            mode=push_mode
                        ):
                            pc_map_pushed = len(collection.pc_map)

                    # Build detailed success message
                    msg_parts = []

                    # Palette info (if palettes were reconciled)
                    if palette_push_result:
                        if palette_push_result.added_count > 0:
                            msg_parts.append(f"Added {palette_push_result.added_count} custom palettes")
                        if palette_push_result.remapped_count > 0:
                            msg_parts.append(f"Remapped {palette_push_result.remapped_count} palette indices")

                    # Scene info
                    if result['added'] > 0:
                        msg_parts.append(f"Added {result['added']} scenes")
                    if result['skipped'] > 0:
                        msg_parts.append(f"Skipped {result['skipped']} duplicate scenes")
                    if result['deleted'] > 0:
                        msg_parts.append(f"Deleted {result['deleted']} existing scenes")

                    # PC map info
                    if pc_map_pushed > 0:
                        msg_parts.append(f"Pushed {pc_map_pushed} MIDI PC mappings")

                    msg = ".\n".join(msg_parts) + "."
                    msg += f"\n\nDevice now has {result['total_on_device']} scenes."

                    QMessageBox.information(self, "Success", msg)
                    self._status_bar.showMessage("Scenes pushed successfully", 2000)
                else:
                    # Show errors
                    error_msg = "Failed to push scenes:\n\n"
                    for err in result['errors'][:5]:  # Show first 5 errors
                        error_msg += f"• {err}\n"
                    if len(result['errors']) > 5:
                        error_msg += f"... and {len(result['errors']) - 5} more errors"

                    if result['added'] > 0:
                        error_msg += f"\n\n{result['added']} scenes were uploaded before the error."

                    QMessageBox.warning(self, "Push Failed", error_msg)
        finally:
            connection.disconnect()

    def _push_all_to_hardware(self, os_version: str):
        """Push scenes and required modes to hardware."""
        # Check for active setlist
        collection = self._scene_manager.active_collection
        if not collection:
            QMessageBox.warning(
                self, "No Setlist",
                "No scene setlist is active.\n\n"
                "Select a setlist from Scenes > Active Setlist first."
            )
            return

        # Validate OS version match
        if collection.os_version != os_version:
            QMessageBox.warning(
                self, "OS Mismatch",
                f"Setlist is {collection.os_version} but targeting {os_version} hardware."
            )
            return

        # Identify unique modes
        unique_modes = set()
        for scene in collection.scenes:
            if scene.mode:
                unique_modes.add(scene.mode)

        if not unique_modes:
            QMessageBox.warning(self, "No Modes", "Setlist has no scenes with modes.")
            return

        # Connect to check which modes exist
        try:
            from hardware.base import ConnectionConfig
            from hardware.v2_connection import V2HardwareConnection
            from hardware.v3_connection import V3HardwareConnection
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        settings = self.emulator.settings
        config = ConnectionConfig(
            host=getattr(settings, f"hardware_{os_version}_host"),
            username=getattr(settings, f"hardware_{os_version}_username"),
            password=getattr(settings, f"hardware_{os_version}_password"),
            os_version=os_version
        )

        try:
            if os_version == "v2":
                connection = V2HardwareConnection()
            else:
                connection = V3HardwareConnection()
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        self._status_bar.showMessage("Checking hardware...", 0)
        QApplication.processEvents()

        if not connection.connect(config):
            QMessageBox.warning(self, "Connection Failed", f"Could not connect to {config.host}")
            return

        # Validate hardware OS matches emulator
        if not self._validate_hardware_os(connection, os_version):
            connection.disconnect()
            return

        try:
            # Check which modes need to be pushed
            existing_modes = set(connection.list_modes())
            new_modes = unique_modes - existing_modes

            # Confirm with user
            msg = f"Push {len(collection.scenes)} scenes to hardware.\n\n"
            if new_modes:
                msg += f"The following {len(new_modes)} modes will be uploaded:\n"
                for mode in sorted(new_modes)[:10]:  # Show first 10
                    msg += f"  • {mode}\n"
                if len(new_modes) > 10:
                    msg += f"  ... and {len(new_modes) - 10} more\n"
            else:
                msg += "All required modes already exist on device."
            if os_version == "v2":
                msg += "\n\nThis will overwrite Scenes.csv."
            else:
                msg += "\n\nScenes will be appended to device (non-destructive)."

            # Default button: Yes for non-destructive v3, No for v2 overwrite
            default_btn = (QMessageBox.StandardButton.Yes if os_version == "v3"
                           else QMessageBox.StandardButton.No)
            reply = QMessageBox.question(
                self, "Push Scenes + Modes",
                msg,
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                default_btn
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

            # Push new modes
            os_folder = "V2" if os_version == "v2" else "V3"
            modes_path = Path(self.emulator.settings.modes_path) / os_folder
            for mode_name in new_modes:
                mode_path = modes_path / mode_name
                if mode_path.exists():
                    self._status_bar.showMessage(f"Pushing {mode_name}...", 0)
                    QApplication.processEvents()
                    if not connection.push_mode(mode_path, mode_name):
                        QMessageBox.warning(
                            self, "Mode Push Failed",
                            f"Failed to push mode: {mode_name}"
                        )
                        return
                else:
                    print(f"Warning: Mode folder not found: {mode_path}")

            # Push scenes
            # Track scene IDs for PC map push (v3 only)
            scenes_data = []
            scene_ids = []  # Parallel list of scene IDs for building pc_map mapping
            for scene in collection.scenes:
                if not scene.mode:
                    continue
                scene_dict = {
                    'mode': scene.mode,
                    'knob1': scene.knob1,
                    'knob2': scene.knob2,
                    'knob3': scene.knob3,
                    'knob4': scene.knob4,
                    'knob5': scene.knob5,
                    'persist': scene.persist,
                }
                # v3 includes palette indices
                if os_version == "v3":
                    scene_dict['auto_clear'] = not scene.persist
                    scene_dict['fg_palette'] = scene.fg_palette
                    scene_dict['bg_palette'] = scene.bg_palette
                scenes_data.append(scene_dict)
                scene_ids.append(scene.id)

            # For v3, handle palette reconciliation if custom palettes are used
            palette_push_result = None
            if os_version == "v3":
                # Check if any scenes use custom palettes (index >= BUILTIN count)
                from core.palette_loader import BUILTIN_PALETTE_COUNT
                custom_palette_indices = set()
                for scene in scenes_data:
                    fg = scene.get('fg_palette', 0)
                    bg = scene.get('bg_palette', 0)
                    if fg >= BUILTIN_PALETTE_COUNT:
                        custom_palette_indices.add(fg)
                    if bg >= BUILTIN_PALETTE_COUNT:
                        custom_palette_indices.add(bg)

                if custom_palette_indices:
                    self._status_bar.showMessage("Reconciling palettes...", 0)
                    QApplication.processEvents()

                    # Load local palettes
                    from core.palette_loader import (
                        load_palettes, reconcile_palettes_for_push
                    )
                    system_path = Path(self.emulator.settings.modes_path) / "System"
                    local_palettes = load_palettes(system_path)

                    # Download hardware palettes
                    hardware_palettes = connection.get_palettes()

                    # Reconcile palettes for push
                    all_palette_indices = set()
                    for scene in scenes_data:
                        all_palette_indices.add(scene.get('fg_palette', 0))
                        all_palette_indices.add(scene.get('bg_palette', 0))

                    palette_push_result = reconcile_palettes_for_push(
                        local_palettes=local_palettes,
                        hardware_palettes=hardware_palettes,
                        scene_palette_indices=all_palette_indices
                    )

                    # Push merged palettes if we added any
                    if palette_push_result.added_count > 0:
                        self._status_bar.showMessage(
                            f"Pushing {palette_push_result.added_count} new palettes...", 0
                        )
                        QApplication.processEvents()
                        if not connection.push_palettes(palette_push_result.merged_palettes):
                            QMessageBox.warning(
                                self, "Palette Push Failed",
                                "Failed to push palettes to hardware.\n\n"
                                "Scene push cancelled."
                            )
                            return

                    # Remap scene palette indices
                    for scene in scenes_data:
                        old_fg = scene.get('fg_palette', 0)
                        old_bg = scene.get('bg_palette', 0)
                        if old_fg in palette_push_result.index_remap:
                            scene['fg_palette'] = palette_push_result.index_remap[old_fg]
                        if old_bg in palette_push_result.index_remap:
                            scene['bg_palette'] = palette_push_result.index_remap[old_bg]

            self._status_bar.showMessage("Pushing scenes...", 0)
            QApplication.processEvents()

            if os_version == "v2":
                # v2 returns bool
                if connection.push_scenes(scenes_data):
                    QMessageBox.information(
                        self, "Success",
                        f"Pushed {len(scenes_data)} scenes and {len(new_modes)} modes to hardware."
                    )
                    self._status_bar.showMessage("Push complete", 2000)
                else:
                    QMessageBox.warning(self, "Push Failed", "Failed to push scenes.")
            else:
                # v3 returns dict, use APPEND mode by default for push+modes
                from hardware.v3_connection import PushMode
                result = connection.push_scenes(
                    scenes_data, mode=PushMode.APPEND, scene_ids=scene_ids
                )

                if result['success']:
                    # Push MIDI PC mapping if setlist has any
                    pc_map_pushed = 0
                    if collection.pc_map and result.get('scene_id_to_number'):
                        self._status_bar.showMessage("Pushing MIDI PC mappings...", 0)
                        QApplication.processEvents()
                        if connection.push_pc_map(
                            collection.pc_map,
                            result['scene_id_to_number'],
                            mode=PushMode.APPEND
                        ):
                            pc_map_pushed = len(collection.pc_map)

                    # Build detailed success message
                    msg_parts = []

                    # Palette info (if palettes were reconciled)
                    if palette_push_result and palette_push_result.added_count > 0:
                        msg_parts.append(f"Added {palette_push_result.added_count} custom palettes")

                    # Mode info
                    msg_parts.append(f"Pushed {len(new_modes)} modes")

                    # Scene info
                    msg_parts.append(f"Added {result['added']} scenes")

                    # PC map info
                    if pc_map_pushed > 0:
                        msg_parts.append(f"Pushed {pc_map_pushed} MIDI PC mappings")

                    msg = ".\n".join(msg_parts) + "."
                    msg += f"\n\nDevice now has {result['total_on_device']} scenes."
                    QMessageBox.information(self, "Success", msg)
                    self._status_bar.showMessage("Push complete", 2000)
                else:
                    error_msg = "Failed to push scenes:\n\n"
                    for err in result['errors'][:5]:
                        error_msg += f"• {err}\n"
                    QMessageBox.warning(self, "Push Failed", error_msg)

        finally:
            connection.disconnect()

    def _backup_scenes_from_hardware(self, os_version: str):
        """Backup scenes from hardware to local file/folder."""
        try:
            from hardware.base import ConnectionConfig
            from hardware.v2_connection import V2HardwareConnection
            from hardware.v3_connection import V3HardwareConnection
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        settings = self.emulator.settings
        config = ConnectionConfig(
            host=getattr(settings, f"hardware_{os_version}_host"),
            username=getattr(settings, f"hardware_{os_version}_username"),
            password=getattr(settings, f"hardware_{os_version}_password"),
            os_version=os_version
        )

        try:
            if os_version == "v2":
                connection = V2HardwareConnection()
            else:
                connection = V3HardwareConnection()
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        # Choose save location
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        if os_version == "v2":
            # v2 uses CSV file
            default_name = f"Scenes_backup_{timestamp}.csv"
            file_path, _ = QFileDialog.getSaveFileName(
                self,
                "Save Scenes Backup",
                default_name,
                "CSV Files (*.csv)"
            )
            if not file_path:
                return
            backup_path = Path(file_path)
        else:
            # v3 uses folder
            folder_path = QFileDialog.getExistingDirectory(
                self,
                "Select Scenes Backup Folder",
                "",
                QFileDialog.Option.ShowDirsOnly
            )
            if not folder_path:
                return
            backup_path = Path(folder_path) / f"Scenes_backup_{timestamp}"

        self._status_bar.showMessage("Connecting...", 0)
        QApplication.processEvents()

        if not connection.connect(config):
            QMessageBox.warning(self, "Connection Failed", f"Could not connect to {config.host}")
            return

        # Validate hardware OS matches emulator
        if not self._validate_hardware_os(connection, os_version):
            connection.disconnect()
            return

        try:
            if connection.backup_scenes(backup_path):
                QMessageBox.information(
                    self, "Backup Complete",
                    f"Scenes backed up to:\n{backup_path}"
                )
                self._status_bar.showMessage("Backup complete", 2000)
            else:
                QMessageBox.warning(self, "Backup Failed", "Failed to backup scenes from hardware.")
        finally:
            connection.disconnect()

    def _backup_all_from_hardware(self, os_version: str):
        """Backup scenes and all modes from hardware."""
        try:
            from hardware.base import ConnectionConfig
            from hardware.v2_connection import V2HardwareConnection
            from hardware.v3_connection import V3HardwareConnection
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        settings = self.emulator.settings
        config = ConnectionConfig(
            host=getattr(settings, f"hardware_{os_version}_host"),
            username=getattr(settings, f"hardware_{os_version}_username"),
            password=getattr(settings, f"hardware_{os_version}_password"),
            os_version=os_version
        )

        try:
            if os_version == "v2":
                connection = V2HardwareConnection()
            else:
                connection = V3HardwareConnection()
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        # Choose save directory
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        default_name = f"EYESY_{os_version}_backup_{timestamp}"

        backup_dir = QFileDialog.getExistingDirectory(
            self,
            "Choose Backup Directory",
            str(Path.home()),
            QFileDialog.Option.ShowDirsOnly
        )
        if not backup_dir:
            return

        # Create timestamped backup folder
        backup_path = Path(backup_dir) / default_name
        backup_path.mkdir(parents=True, exist_ok=True)

        self._status_bar.showMessage("Connecting...", 0)
        QApplication.processEvents()

        if not connection.connect(config):
            QMessageBox.warning(self, "Connection Failed", f"Could not connect to {config.host}")
            return

        # Validate hardware OS matches emulator
        if not self._validate_hardware_os(connection, os_version):
            connection.disconnect()
            return

        try:
            # Backup scenes first (v2 uses CSV, v3 uses folder)
            if os_version == "v2":
                scenes_path = backup_path / "Scenes.csv"
            else:
                scenes_path = backup_path / "Scenes"
            self._status_bar.showMessage("Backing up scenes...", 0)
            QApplication.processEvents()
            scenes_ok = connection.backup_scenes(scenes_path)

            # Backup modes (downloads each file individually)
            modes_dir = backup_path / "Modes" / "Python"

            def progress_callback(current, total, mode_name):
                self._status_bar.showMessage(f"Backing up mode {current}/{total}: {mode_name}", 0)
                QApplication.processEvents()

            modes_count = connection.backup_all_modes(modes_dir, progress_callback)

            # Report results
            if scenes_ok or modes_count > 0:
                message = f"Backup complete!\n\nLocation: {backup_path}\n"
                if scenes_ok:
                    message += "\nScenes: backed up"
                else:
                    message += "\nScenes: not found or failed"
                message += f"\nModes: {modes_count} backed up"

                QMessageBox.information(self, "Backup Complete", message)
                self._status_bar.showMessage(f"Backup complete: {modes_count} modes", 2000)
            else:
                QMessageBox.warning(self, "Backup Failed", "Failed to backup scenes and modes from hardware.")
        finally:
            connection.disconnect()

    def _import_scenes_from_hardware(self, os_version: str):
        """Import scenes from hardware into a new setlist."""
        try:
            from hardware.base import ConnectionConfig
            from hardware.v2_connection import V2HardwareConnection
            from hardware.v3_connection import V3HardwareConnection
            from core.scene_export import import_v2_csv, import_v3_folder
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        settings = self.emulator.settings
        config = ConnectionConfig(
            host=getattr(settings, f"hardware_{os_version}_host"),
            username=getattr(settings, f"hardware_{os_version}_username"),
            password=getattr(settings, f"hardware_{os_version}_password"),
            os_version=os_version
        )

        try:
            if os_version == "v2":
                connection = V2HardwareConnection()
            else:
                connection = V3HardwareConnection()
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        self._status_bar.showMessage("Connecting to hardware...", 0)
        QApplication.processEvents()

        if not connection.connect(config):
            QMessageBox.warning(self, "Connection Failed", f"Could not connect to {config.host}")
            self._status_bar.clearMessage()
            return

        # Validate hardware OS matches emulator
        if not self._validate_hardware_os(connection, os_version):
            connection.disconnect()
            self._status_bar.clearMessage()
            return

        try:
            # Download scenes to temp location
            import tempfile
            self._status_bar.showMessage("Downloading scenes...", 0)
            QApplication.processEvents()

            if os_version == "v2":
                # v2 uses CSV file
                with tempfile.NamedTemporaryFile(suffix='.csv', delete=False) as tmp:
                    tmp_path = Path(tmp.name)

                if not connection.backup_scenes(tmp_path):
                    QMessageBox.warning(self, "Download Failed", "Failed to download Scenes.csv from hardware.")
                    self._status_bar.clearMessage()
                    return

                # Parse CSV
                default_name = settings.import_default_collection_name
                collection = import_v2_csv(tmp_path, default_name)

                # Clean up temp file
                tmp_path.unlink(missing_ok=True)
            else:
                # v3 uses folder structure
                tmp_dir = Path(tempfile.mkdtemp())
                tmp_path = tmp_dir / "Scenes"

                if not connection.backup_scenes(tmp_path):
                    QMessageBox.warning(self, "Download Failed", "Failed to download Scenes from hardware.")
                    self._status_bar.clearMessage()
                    import shutil
                    shutil.rmtree(tmp_dir, ignore_errors=True)
                    return

                # Parse folder structure
                default_name = settings.import_default_collection_name
                collection = import_v3_folder(tmp_path, default_name)

                # Clean up temp folder
                import shutil
                shutil.rmtree(tmp_dir, ignore_errors=True)

            if not collection or not collection.scenes:
                QMessageBox.warning(self, "No Scenes", "No scenes found on hardware.")
                self._status_bar.clearMessage()
                return

            # Sync registry with filesystem (catches manually added modes)
            modes_path = Path(settings.modes_path)
            self._mode_registry.sync_with_filesystem(modes_path)

            # Check which modes exist locally
            available_modes = set()

            # Scan OS version folder and Custom folder for available modes
            os_folder = os_version.upper()  # "V2" or "V3"
            for search_path in [modes_path / os_folder, modes_path / 'Custom' / os_folder]:
                if search_path.exists():
                    for item in search_path.iterdir():
                        if item.is_dir() and (item / 'main.py').exists():
                            available_modes.add(item.name)

            # Find unique modes referenced in scenes
            referenced_modes = set(s.mode for s in collection.scenes if s.mode)
            missing_modes = referenced_modes - available_modes
            found_modes = referenced_modes & available_modes

            # Prompt for setlist name
            name, ok = QInputDialog.getText(
                self, "Import Scenes",
                f"Found {len(collection.scenes)} scenes using {len(referenced_modes)} modes.\n"
                f"{len(found_modes)} modes available locally, {len(missing_modes)} missing.\n\n"
                "Enter a name for this setlist:",
                QLineEdit.EchoMode.Normal,
                default_name
            )

            if not ok or not name.strip():
                self._status_bar.clearMessage()
                return

            collection.name = name.strip()

            # Show warning about missing modes
            if missing_modes:
                missing_list = "\n".join(f"  • {m}" for m in sorted(missing_modes)[:10])
                if len(missing_modes) > 10:
                    missing_list += f"\n  ... and {len(missing_modes) - 10} more"

                QMessageBox.warning(
                    self, "Missing Modes",
                    f"The following modes are not available locally:\n\n{missing_list}\n\n"
                    "Scenes using these modes may not load correctly.\n"
                    "Download them from GitHub or Patchstorage."
                )

            # Save setlist (save() both adds to manager and persists to disk)
            self._scene_manager.save(collection)

            # Update UI
            self._update_scenes_menu()

            # Refresh Scene Manager dialog if open
            if hasattr(self, '_scene_manager_dialog') and self._scene_manager_dialog is not None:
                mode_names = self.emulator.mode_loader.get_mode_names()
                self._scene_manager_dialog.refresh(mode_names)

            # Show success message
            QMessageBox.information(
                self, "Import Complete",
                f"Imported {len(collection.scenes)} scenes as '{collection.name}'.\n\n"
                f"Modes found: {len(found_modes)}\n"
                f"Modes missing: {len(missing_modes)}"
            )
            self._status_bar.showMessage(f"Imported {len(collection.scenes)} scenes", 2000)

        finally:
            connection.disconnect()

    def _import_all_from_hardware(self, os_version: str):
        """Import scenes and modes from hardware with reconciliation."""
        try:
            from hardware.base import ConnectionConfig
            from hardware.v2_connection import V2HardwareConnection
            from hardware.v3_connection import V3HardwareConnection
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        settings = self.emulator.settings
        config = ConnectionConfig(
            host=getattr(settings, f"hardware_{os_version}_host"),
            username=getattr(settings, f"hardware_{os_version}_username"),
            password=getattr(settings, f"hardware_{os_version}_password"),
            os_version=os_version
        )

        try:
            if os_version == "v2":
                connection = V2HardwareConnection()
            else:
                connection = V3HardwareConnection()
        except ImportError as e:
            QMessageBox.warning(self, "Missing Dependency", str(e))
            return

        self._status_bar.showMessage("Connecting to hardware...", 0)
        QApplication.processEvents()

        if not connection.connect(config):
            QMessageBox.warning(self, "Connection Failed", f"Could not connect to {config.host}")
            self._status_bar.clearMessage()
            return

        # Validate hardware OS matches emulator
        if not self._validate_hardware_os(connection, os_version):
            connection.disconnect()
            self._status_bar.clearMessage()
            return

        try:
            # Sync registry with filesystem before import (catches manually added modes)
            modes_path = Path(settings.modes_path)
            self._mode_registry.sync_with_filesystem(modes_path)

            # Show import dialog
            dialog = HardwareImportDialog(
                connection, self._mode_registry, modes_path,
                self._scene_manager, settings, os_version=os_version, parent=self
            )
            dialog.import_complete.connect(self._on_import_complete)
            dialog.exec()
        finally:
            connection.disconnect()
            self._status_bar.clearMessage()

    def _on_import_complete(self):
        """Handle import completion - refresh modes and scenes."""
        try:
            self._refresh_modes()
            self._update_scenes_menu()

            # Reload palettes in case new ones were imported (v3 only)
            if self.settings.os_version == "v3":
                try:
                    self.emulator._load_custom_palettes()
                    # Refresh palette menus to show new custom palettes
                    self._update_palette_menus()
                except Exception as e:
                    print(f"Warning: Failed to reload palettes after import: {e}")

            # Refresh Scene Manager dialog if open (with updated mode list since modes were imported)
            if hasattr(self, '_scene_manager_dialog') and self._scene_manager_dialog is not None:
                mode_names = self.emulator.mode_loader.get_mode_names()
                self._scene_manager_dialog.refresh(mode_names)
        except Exception as e:
            print(f"Error in _on_import_complete: {e}")
            import traceback
            traceback.print_exc()

    def _show_sync_official_db_dialog(self):
        """Show dialog to sync mode database (non-modal)."""
        # Reuse existing dialog if open, otherwise create new
        if hasattr(self, '_sync_db_dialog') and self._sync_db_dialog is not None:
            self._sync_db_dialog.raise_()
            self._sync_db_dialog.activateWindow()
            return

        self._sync_db_dialog = SyncOfficialDbDialog(self._mode_registry, self)
        self._sync_db_dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._sync_db_dialog.destroyed.connect(lambda: setattr(self, '_sync_db_dialog', None))
        self._sync_db_dialog.show()

    def closeEvent(self, event):
        """Handle window close."""
        # Disable all video output flags to stop frame sending immediately.
        # Don't explicitly stop Syphon server - let process termination handle it
        # (calling stop() causes race condition crash with Syphon dispatch threads).
        self._syphon_enabled = False
        self._ndi_enabled = False
        self._virtualcam_enabled = False

        # Clean up NDI and Virtual Camera (safe to close explicitly)
        if self._ndi_sender:
            try:
                self._ndi_sender.close()
            except Exception:
                pass
        if self._virtualcam:
            try:
                self._virtualcam.close()
            except Exception:
                pass

        # Disable Ableton Link to stop the asyncio event loop thread
        if self._link_manager and self._link_enabled:
            self._link_manager.disable()
            self._link_enabled = False

        self.stop()
        self.emulator.audio_manager.stop()
        self.emulator.controller_manager.stop_all()
        self.emulator.settings.save()
        event.accept()


def run_qt_app(emulator) -> int:
    """Run the Qt application."""
    app = QApplication(sys.argv)
    app.setApplicationName("Pysey")
    app.setOrganizationName("EYESY")

    # Attach settings to app instance for global access
    app.settings = emulator.settings

    window = PyseyMainWindow(emulator)
    window.show()
    window.start()

    return app.exec()
