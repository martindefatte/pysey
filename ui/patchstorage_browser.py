"""Patchstorage mode browser for downloading community EYESY/ETC modes."""
import json
import os
import shutil
import tempfile
import time
import urllib.request
import urllib.error
import urllib.parse
import zipfile
from pathlib import Path
from typing import List, Optional, Set, TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from core.mode_registry import ModeRegistry

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QProgressBar, QLineEdit,
    QCheckBox, QFrame, QMessageBox, QComboBox, QStyledItemDelegate,
    QStyleOptionViewItem, QStyle
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize, QRect
from PyQt6.QtGui import QTextDocument, QPalette, QAbstractTextDocumentLayout


class RichTextDelegate(QStyledItemDelegate):
    """Custom delegate for rendering rich text (HTML) in list items."""

    ROW_HEIGHT = 26  # Fixed row height for consistency

    def paint(self, painter, option, index):
        options = QStyleOptionViewItem(option)
        self.initStyleOption(options, index)

        # Clear text from options so default painting doesn't draw it
        options.text = ""

        # Draw the background and focus rect using style
        style = options.widget.style() if options.widget else QStyle()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, options, painter, options.widget)

        # Get the text and create a document
        doc = QTextDocument()
        doc.setHtml(index.data(Qt.ItemDataRole.DisplayRole) or "")

        # Use the full item rect with small padding
        text_rect = option.rect.adjusted(4, 2, -4, -2)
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
        # Use fixed row height to avoid inconsistent sizing after filtering
        return QSize(option.rect.width() if option.rect.width() > 0 else 600, self.ROW_HEIGHT)


# Patchstorage API configuration
PATCHSTORAGE_API = "https://patchstorage.com/api/beta"

PLATFORMS = {
    "EYESY": {"id": 6398, "os_version": None},  # Mixed v2/v3, needs detection
    "ETC (v2)": {"id": 662, "os_version": "v2"},
}

STATES = {
    "ready": 151,      # Ready to Go
    "wip": 150,        # Work in Progress
    "help": 149,       # Help Needed
    "inactive": 1098,  # Inactive
}

# Tags to exclude (non-Python modes that won't work in our emulator)
EXCLUDED_TAGS = ["oflua", "openframeworks", "lua"]

SORT_OPTIONS = {
    "Most Downloaded": ("download_count", "desc"),
    "Most Liked": ("like_count", "desc"),
    "Newest": ("date", "desc"),
    "Oldest": ("date", "asc"),
    "Name (A-Z)": ("title", "asc"),
    "Name (Z-A)": ("title", "desc"),
    "Downloaded First": ("is_downloaded", "desc"),
}


@dataclass
class PatchstorageMode:
    """Represents a mode available on Patchstorage."""
    id: int
    name: str
    author: str
    description: str
    download_count: int
    like_count: int
    platform_id: int
    created_at: str = ""  # ISO date string for sorting
    state_id: int = 0  # 151=Ready, 150=WIP
    is_downloaded: bool = False
    detected_os: Optional[str] = None  # "v2", "v3", or None
    # File info is fetched separately when downloading
    file_url: Optional[str] = None
    file_name: Optional[str] = None


def detect_os_version(main_py_content: str) -> Optional[str]:
    """Detect whether mode uses v2 (ETC) or v3 (Eyesy) API."""
    content_lower = main_py_content.lower()

    # Check function signatures - may have screen as first param
    # v2: def setup(screen, etc) or def draw(screen, etc)
    # v3: def setup(screen, eyesy) or def draw(screen, eyesy)
    if ", etc)" in content_lower or "(etc)" in content_lower or "(etc," in content_lower:
        return "v2"
    if ", eyesy)" in content_lower or "(eyesy)" in content_lower or "(eyesy," in content_lower:
        return "v3"

    # Check for API-specific attributes
    if "audio_trig" in content_lower or "etc." in content_lower:  # v2 specific
        return "v2"
    if "eyesy." in content_lower:  # v3 specific
        return "v3"

    return None


class PatchstorageFetcher(QThread):
    """Background thread for fetching mode list from Patchstorage."""

    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, platform_id: int, include_wip: bool, sort_by: str,
                 sort_order: str, local_modes_path_v2: Path, local_modes_path_v3: Path):
        super().__init__()
        self._platform_id = platform_id
        self._include_wip = include_wip
        self._sort_by = sort_by
        self._sort_order = sort_order
        self._local_modes_path_v2 = local_modes_path_v2
        self._local_modes_path_v3 = local_modes_path_v3

    def run(self):
        try:
            modes = []
            existing_modes = self._get_existing_modes()
            page = 1
            per_page = 50

            while True:
                # Build API URL with proper array notation for platforms/states
                # Always fetch both Ready and WIP - filter locally
                states = [STATES["ready"], STATES["wip"]]

                # Build query string with PHP-style array notation
                query_parts = [
                    f"platforms[]={self._platform_id}",
                    f"orderby={urllib.parse.quote(self._sort_by)}",
                    f"order={urllib.parse.quote(self._sort_order)}",
                    f"page={page}",
                    f"per_page={per_page}",
                ]
                for state_id in states:
                    query_parts.append(f"states[]={state_id}")
                url = f"{PATCHSTORAGE_API}/patches?" + "&".join(query_parts)

                req = urllib.request.Request(
                    url,
                    headers={'User-Agent': 'EYESY-Emulator'}
                )

                # Retry logic with backoff (max 3 attempts)
                data = None
                last_error = None
                for attempt in range(3):
                    try:
                        with urllib.request.urlopen(req, timeout=30) as response:
                            data = json.loads(response.read().decode('utf-8'))
                        break  # Success, exit retry loop
                    except urllib.error.HTTPError as e:
                        # Don't retry client errors (4xx), only server errors (5xx)
                        if e.code < 500:
                            raise
                        last_error = e
                        if attempt < 2:
                            time.sleep(1 * (attempt + 1))
                    except urllib.error.URLError as e:
                        # Retry connection/timeout errors
                        last_error = e
                        if attempt < 2:
                            time.sleep(1 * (attempt + 1))

                if data is None and last_error is not None:
                    raise last_error

                if not data:
                    break

                for item in data:
                    # Skip modes with excluded tags (openFrameworks/Lua)
                    tags = [t.get('slug', '') for t in item.get('tags', [])]
                    if any(tag in EXCLUDED_TAGS for tag in tags):
                        continue

                    mode_name = item.get('title', 'Unknown')

                    mode = PatchstorageMode(
                        id=item['id'],
                        name=mode_name,
                        author=item.get('author', {}).get('name', 'Unknown'),
                        description=item.get('excerpt', '')[:200],
                        download_count=item.get('download_count', 0),
                        like_count=item.get('like_count', 0),
                        platform_id=self._platform_id,
                        created_at=item.get('created_at', ''),
                        state_id=item.get('state', {}).get('id', 0),
                        is_downloaded=mode_name in existing_modes,
                    )
                    modes.append(mode)

                # Check if there are more pages
                if len(data) < per_page:
                    break
                page += 1

                # Safety limit
                if page > 10:
                    break

            self.finished.emit(modes)

        except urllib.error.HTTPError as e:
            # HTTP errors (4xx, 5xx) - show status code and reason
            self.error.emit(f"HTTP {e.code}: {e.reason}")
        except urllib.error.URLError as e:
            # Network/connection errors
            self.error.emit(f"Connection error: {e.reason}")
        except json.JSONDecodeError:
            self.error.emit("Invalid response from Patchstorage")
        except Exception as e:
            self.error.emit(f"Error: {type(e).__name__}: {str(e)}")

    def _get_existing_modes(self) -> Set[str]:
        """Get names of modes already downloaded."""
        existing = set()
        for path in [self._local_modes_path_v2, self._local_modes_path_v3]:
            if path.exists():
                for item in path.iterdir():
                    if item.is_dir() and (item / 'main.py').exists():
                        existing.add(item.name)
        return existing


class PatchstorageDownloader(QThread):
    """Background thread for downloading modes from Patchstorage."""

    progress = pyqtSignal(int, int, str)  # current, total, mode_name
    finished = pyqtSignal(int, int, int)  # success_count, fail_count, skipped_count
    error = pyqtSignal(str)

    def __init__(self, modes: List[PatchstorageMode], modes_base_path: Path,
                 registry: Optional['ModeRegistry'] = None):
        super().__init__()
        self._modes = modes
        self._modes_base_path = modes_base_path
        self._v2_path = modes_base_path / 'V2'
        self._v3_path = modes_base_path / 'V3'
        self._registry = registry

    def run(self):
        success_count = 0
        fail_count = 0
        skipped_count = 0
        total = len(self._modes)

        for i, mode in enumerate(self._modes):
            self.progress.emit(i + 1, total, mode.name)

            try:
                result = self._download_mode(mode)
                if result == "success":
                    success_count += 1
                elif result == "skipped":
                    skipped_count += 1
                else:
                    fail_count += 1
            except Exception as e:
                print(f"Failed to download {mode.name}: {e}")
                fail_count += 1

        self.finished.emit(success_count, fail_count, skipped_count)

    def _download_mode(self, mode: PatchstorageMode) -> str:
        """Download and extract a single mode. Returns 'success', 'skipped', or 'failed'."""
        # First, fetch individual patch details to get file URL
        try:
            detail_url = f"{PATCHSTORAGE_API}/patches/{mode.id}"
            req = urllib.request.Request(
                detail_url,
                headers={'User-Agent': 'EYESY-Emulator'}
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                patch_data = json.loads(response.read().decode('utf-8'))

            files = patch_data.get('files', [])
            if not files:
                print(f"No files available for {mode.name}")
                return "skipped"

            file_info = files[0]
            file_url = file_info.get('url', '')
            file_name = file_info.get('filename', 'mode.zip')

            if not file_url:
                print(f"No download URL for {mode.name}")
                return "skipped"

        except Exception as e:
            print(f"Failed to get file info for {mode.name}: {e}")
            return "failed"

        # Create temp directory for download
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            zip_path = temp_path / file_name

            # Download ZIP file
            req = urllib.request.Request(
                file_url,
                headers={'User-Agent': 'EYESY-Emulator'}
            )

            with urllib.request.urlopen(req, timeout=60) as response:
                zip_path.write_bytes(response.read())

            # Extract ZIP
            extract_path = temp_path / 'extracted'
            extract_path.mkdir()

            with zipfile.ZipFile(zip_path, 'r') as zf:
                zf.extractall(extract_path)

            # Find main.py in extracted contents
            main_py_path = self._find_main_py(extract_path)
            if not main_py_path:
                print(f"No main.py found in {mode.name}")
                return "skipped"

            # Read main.py to detect OS version
            main_py_content = main_py_path.read_text(errors='ignore')

            # Determine OS version
            if mode.platform_id == PLATFORMS["ETC (v2)"]["id"]:
                # ETC platform is always v2
                os_version = "v2"
            else:
                # EYESY platform - try to detect
                os_version = detect_os_version(main_py_content)
                if os_version is None:
                    # Default to v3 for EYESY platform
                    os_version = "v3"
                    mode.detected_os = "v3 (assumed)"
                else:
                    mode.detected_os = os_version

            # Determine target directory
            target_base = self._v2_path if os_version == "v2" else self._v3_path
            target_base.mkdir(parents=True, exist_ok=True)

            # Get the mode folder (parent of main.py)
            mode_folder = main_py_path.parent

            # Sanitize mode name for filesystem
            safe_name = self._sanitize_name(mode.name)
            target_path = target_base / safe_name

            # Check if already exists
            if target_path.exists():
                # Skip if already downloaded
                return "skipped"

            # Copy mode folder to target
            shutil.copytree(mode_folder, target_path)

            # Register mode in the registry
            if self._registry is not None:
                os_folder = 'V2' if os_version == 'v2' else 'V3'
                self._registry.register_mode(
                    name=safe_name,
                    source="patchstorage",
                    source_id=str(mode.id),
                    os_version=os_version,
                    local_path=f"{os_folder}/{safe_name}",
                    main_py_path=target_path / 'main.py'
                )

            return "success"

    def _find_main_py(self, extract_path: Path) -> Optional[Path]:
        """Find main.py in extracted contents (may be nested)."""
        # First check direct children
        for item in extract_path.iterdir():
            if item.is_file() and item.name == 'main.py':
                return item
            if item.is_dir():
                main_in_subdir = item / 'main.py'
                if main_in_subdir.exists():
                    return main_in_subdir

        # Recursive search as fallback
        for main_py in extract_path.rglob('main.py'):
            return main_py

        return None

    def _sanitize_name(self, name: str) -> str:
        """Sanitize mode name for filesystem."""
        # Remove/replace characters that might cause issues
        safe = name.replace('/', '-').replace('\\', '-').replace(':', '-')
        safe = safe.replace('<', '').replace('>', '').replace('"', '')
        safe = safe.replace('|', '-').replace('?', '').replace('*', '')
        return safe.strip()


class OSVersionDetector(QThread):
    """Background thread for detecting OS version of a Patchstorage mode."""

    detected = pyqtSignal(int, str)  # mode_id, os_version ("v2" or "v3")
    error = pyqtSignal(int, str)  # mode_id, error_message

    def __init__(self, mode_id: int):
        super().__init__()
        self._mode_id = mode_id

    def run(self):
        try:
            # Fetch patch details to get file info
            detail_url = f"{PATCHSTORAGE_API}/patches/{self._mode_id}"
            req = urllib.request.Request(
                detail_url,
                headers={'User-Agent': 'EYESY-Emulator'}
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                patch_data = json.loads(response.read().decode('utf-8'))

            files = patch_data.get('files', [])
            if not files:
                self.error.emit(self._mode_id, "No files available")
                return

            file_info = files[0]
            file_url = file_info.get('url', '')

            if not file_url:
                self.error.emit(self._mode_id, "No download URL")
                return

            # Download the ZIP to temp location
            with tempfile.TemporaryDirectory() as temp_dir:
                temp_path = Path(temp_dir)
                zip_path = temp_path / "mode.zip"

                req = urllib.request.Request(
                    file_url,
                    headers={'User-Agent': 'EYESY-Emulator'}
                )
                with urllib.request.urlopen(req, timeout=60) as response:
                    zip_path.write_bytes(response.read())

                # Extract and find main.py
                extract_path = temp_path / "extracted"
                with zipfile.ZipFile(zip_path, 'r') as zf:
                    zf.extractall(extract_path)

                # Find main.py
                main_py = self._find_main_py(extract_path)
                if not main_py:
                    self.error.emit(self._mode_id, "No main.py found")
                    return

                # Read and detect OS version
                content = main_py.read_text(encoding='utf-8', errors='ignore')
                os_version = detect_os_version(content)

                if os_version:
                    self.detected.emit(self._mode_id, os_version)
                else:
                    self.error.emit(self._mode_id, "Could not detect OS version")

        except Exception as e:
            self.error.emit(self._mode_id, str(e))

    def _find_main_py(self, extract_path: Path) -> Optional[Path]:
        """Find main.py in extracted files."""
        # Check root
        main_in_root = extract_path / 'main.py'
        if main_in_root.exists():
            return main_in_root

        # Check one level down
        for item in extract_path.iterdir():
            if item.is_dir():
                main_in_subdir = item / 'main.py'
                if main_in_subdir.exists():
                    return main_in_subdir

        # Recursive search as fallback
        for main_py in extract_path.rglob('main.py'):
            return main_py

        return None


class PatchstorageBrowserDialog(QDialog):
    """Dialog for browsing and downloading modes from Patchstorage."""

    modes_downloaded = pyqtSignal()  # Emitted when modes are downloaded

    def __init__(self, modes_base_path: Path, settings=None,
                 registry: Optional['ModeRegistry'] = None, parent=None):
        super().__init__(parent)
        self._modes_base_path = modes_base_path
        self._local_modes_path_v2 = modes_base_path / 'V2'
        self._local_modes_path_v3 = modes_base_path / 'V3'
        self._modes: List[PatchstorageMode] = []
        self._fetcher: Optional[PatchstorageFetcher] = None
        self._downloader: Optional[PatchstorageDownloader] = None
        self._detector: Optional[OSVersionDetector] = None
        self._settings = settings
        self._registry = registry

        # Load OS detection cache from settings
        self._os_cache: dict = {}
        if self._settings:
            self._os_cache = self._settings.get_patchstorage_cache()

        self.setWindowTitle("Download Modes from Patchstorage")
        self.setMinimumSize(600, 700)
        self.resize(650, 750)

        self._setup_ui()
        self._fetch_modes()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        # Header
        header = QLabel("Browse and download community-contributed EYESY modes from Patchstorage:")
        header.setWordWrap(True)
        layout.addWidget(header)

        # Filter row 1: Platform and Sort
        filter_row1 = QHBoxLayout()

        filter_row1.addWidget(QLabel("Platform:"))
        self._platform_combo = QComboBox()
        for platform in PLATFORMS.keys():
            self._platform_combo.addItem(platform)
        self._platform_combo.currentTextChanged.connect(self._on_filter_changed)
        filter_row1.addWidget(self._platform_combo)

        filter_row1.addStretch()

        filter_row1.addWidget(QLabel("Sort:"))
        self._sort_combo = QComboBox()
        for sort_name in SORT_OPTIONS.keys():
            self._sort_combo.addItem(sort_name)
        self._sort_combo.currentTextChanged.connect(self._filter_modes)  # Local sort, no API call
        filter_row1.addWidget(self._sort_combo)

        layout.addLayout(filter_row1)

        # Filter row 2: Search and checkboxes
        filter_row2 = QHBoxLayout()
        filter_row2.addWidget(QLabel("Search:"))
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Filter modes...")
        self._search_input.textChanged.connect(self._filter_modes)
        filter_row2.addWidget(self._search_input)

        # Load checkbox states from settings (default True)
        show_downloaded_default = True
        include_wip_default = True
        if self._settings:
            show_downloaded_default = self._settings.get("patchstorage.show_downloaded", True)
            include_wip_default = self._settings.get("patchstorage.include_wip", True)

        self._show_downloaded = QCheckBox("Downloaded")
        self._show_downloaded.setChecked(show_downloaded_default)
        self._show_downloaded.stateChanged.connect(self._filter_modes)
        self._show_downloaded.stateChanged.connect(self._save_checkbox_settings)
        filter_row2.addWidget(self._show_downloaded)

        self._include_wip = QCheckBox("Include WIP")
        self._include_wip.setChecked(include_wip_default)
        self._include_wip.stateChanged.connect(self._filter_modes)
        self._include_wip.stateChanged.connect(self._save_checkbox_settings)
        filter_row2.addWidget(self._include_wip)

        layout.addLayout(filter_row2)

        # Mode list with rich text support
        self._mode_list = QListWidget()
        self._mode_list.setItemDelegate(RichTextDelegate())
        self._mode_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        self._mode_list.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self._mode_list, 1)

        # Status bar
        self._status_label = QLabel("Loading modes from Patchstorage...")
        self._status_label.setStyleSheet("color: gray;")
        layout.addWidget(self._status_label)

        # Progress bar (hidden initially)
        self._progress_bar = QProgressBar()
        self._progress_bar.setVisible(False)
        layout.addWidget(self._progress_bar)

        # Separator
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setFrameShadow(QFrame.Shadow.Sunken)
        layout.addWidget(line)

        # Buttons
        button_layout = QHBoxLayout()

        self._select_all_btn = QPushButton("Select All")
        self._select_all_btn.clicked.connect(self._select_all)
        button_layout.addWidget(self._select_all_btn)

        self._select_none_btn = QPushButton("Select None")
        self._select_none_btn.clicked.connect(self._select_none)
        button_layout.addWidget(self._select_none_btn)

        self._remove_btn = QPushButton("Remove Selected")
        self._remove_btn.clicked.connect(self._remove_selected)
        self._remove_btn.setEnabled(False)
        button_layout.addWidget(self._remove_btn)

        button_layout.addStretch()

        self._download_btn = QPushButton("Download Selected")
        self._download_btn.clicked.connect(self._download_selected)
        self._download_btn.setEnabled(False)
        button_layout.addWidget(self._download_btn)

        self._close_btn = QPushButton("Close")
        self._close_btn.clicked.connect(self.accept)
        button_layout.addWidget(self._close_btn)

        layout.addLayout(button_layout)

    def _on_filter_changed(self):
        """Handle platform, sort, or WIP checkbox change - refetch from API."""
        self._fetch_modes()

    def _fetch_modes(self):
        """Fetch mode list from Patchstorage."""
        self._mode_list.clear()
        self._modes = []
        self._status_label.setText("Loading modes from Patchstorage...")
        self._status_label.setStyleSheet("color: gray;")
        self._download_btn.setEnabled(False)

        # Get current filter settings
        platform_name = self._platform_combo.currentText()
        platform_info = PLATFORMS.get(platform_name, PLATFORMS["ETC (v2)"])

        sort_name = self._sort_combo.currentText()
        sort_by, sort_order = SORT_OPTIONS.get(sort_name, ("download_count", "desc"))

        self._fetcher = PatchstorageFetcher(
            platform_id=platform_info["id"],
            include_wip=self._include_wip.isChecked(),
            sort_by=sort_by,
            sort_order=sort_order,
            local_modes_path_v2=self._local_modes_path_v2,
            local_modes_path_v3=self._local_modes_path_v3,
        )
        self._fetcher.finished.connect(self._on_modes_fetched)
        self._fetcher.error.connect(self._on_fetch_error)
        self._fetcher.start()

    def _on_modes_fetched(self, modes: List[PatchstorageMode]):
        """Handle fetched modes."""
        self._modes = modes
        self._populate_list()

        downloaded = sum(1 for m in modes if m.is_downloaded)
        platform = self._platform_combo.currentText()

        # Add hint for EYESY platform about OS detection
        if platform == "EYESY":
            hint = " — Select a mode to detect OS version"
        else:
            hint = ""

        self._status_label.setText(
            f"Found {len(modes)} {platform} modes ({downloaded} already downloaded){hint}"
        )
        self._status_label.setStyleSheet("color: gray;")
        self._download_btn.setEnabled(True)
        self._remove_btn.setEnabled(True)

    def _on_fetch_error(self, error: str):
        """Handle fetch error."""
        self._status_label.setText(f"Error: {error}")
        self._status_label.setStyleSheet("color: red;")

    def _populate_list(self):
        """Populate the mode list with local filtering and sorting."""
        self._mode_list.clear()
        search_text = self._search_input.text().lower()
        show_downloaded = self._show_downloaded.isChecked()
        include_wip = self._include_wip.isChecked()

        # Get sort settings
        sort_name = self._sort_combo.currentText()
        sort_field, sort_order = SORT_OPTIONS.get(sort_name, ("download_count", "desc"))

        # Map API field names to dataclass attributes
        field_map = {
            "download_count": "download_count",
            "like_count": "like_count",
            "title": "name",
            "date": "created_at",
            "is_downloaded": "is_downloaded",
        }
        attr_name = field_map.get(sort_field, "download_count")
        reverse = (sort_order == "desc")

        # Sort modes locally
        def sort_key(m):
            val = getattr(m, attr_name, None)
            if attr_name in ("name", "created_at"):
                return (val or "").lower()
            if attr_name == "is_downloaded":
                return 1 if val else 0  # True = 1, False = 0
            return val or 0

        sorted_modes = sorted(self._modes, key=sort_key, reverse=reverse)

        for mode in sorted_modes:
            # Filter by WIP status (state 150 = WIP, 151 = Ready)
            if not include_wip and mode.state_id == STATES["wip"]:
                continue

            # Filter by search text
            if search_text and search_text not in mode.name.lower() and search_text not in mode.author.lower():
                continue

            # Filter by downloaded status
            if not show_downloaded and mode.is_downloaded:
                continue

            # Format display text with stats
            stats = f"{mode.download_count} dl"
            if mode.like_count > 0:
                stats += f", {mode.like_count} likes"

            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, mode)

            # Build HTML with colored badges
            html_parts = [f"<span>{mode.name}</span>"]

            # Add OS version badge (colored)
            if mode.platform_id == PLATFORMS["ETC (v2)"]["id"]:
                # ETC platform is always v2
                html_parts.append('<span style="color: #2e8b57;">[v2]</span>')  # Sea green
            elif mode.platform_id == PLATFORMS["EYESY"]["id"]:
                # EYESY platform can be v2 or v3, check cache
                cached_os = self._os_cache.get(str(mode.id))
                if cached_os == "v2":
                    html_parts.append('<span style="color: #2e8b57;">[v2]</span>')  # Sea green
                elif cached_os == "v3":
                    html_parts.append('<span style="color: #4169e1;">[v3]</span>')  # Royal blue
                else:
                    html_parts.append('<span style="color: #808080;">[?]</span>')  # Gray

            # Add WIP badge (orange/yellow)
            if mode.state_id == STATES["wip"]:
                html_parts.append('<span style="color: #cc8800;">[WIP]</span>')

            # Add Downloaded badge (gray)
            if mode.is_downloaded:
                html_parts.append('<span style="color: #808080;">[Downloaded]</span>')

            # Add stats
            html_parts.append(f'<span style="color: #666666;">  [{stats}]</span>')

            item.setText("  ".join(html_parts))
            item.setToolTip(f"By: {mode.author}\n{mode.description}")

            self._mode_list.addItem(item)

    def _filter_modes(self):
        """Filter the mode list based on search and checkbox."""
        self._populate_list()

    def _save_checkbox_settings(self):
        """Save checkbox states to settings."""
        if self._settings:
            self._settings.set("patchstorage.show_downloaded", self._show_downloaded.isChecked())
            self._settings.set("patchstorage.include_wip", self._include_wip.isChecked())
            self._settings.save()

    def _on_selection_changed(self):
        """Handle mode selection - trigger OS detection for EYESY modes."""
        selected_items = self._mode_list.selectedItems()
        if not selected_items:
            return

        # Check the most recently selected item (last in list)
        item = selected_items[-1]
        mode = item.data(Qt.ItemDataRole.UserRole)
        if not mode:
            return

        # Only detect for EYESY platform modes that aren't cached
        if mode.platform_id != PLATFORMS["EYESY"]["id"]:
            return

        if str(mode.id) in self._os_cache:
            return  # Already cached

        # Don't start another detection if one is running
        if self._detector and self._detector.isRunning():
            return

        # Start detection
        self._status_label.setText(f"Detecting OS version for {mode.name}...")
        self._detector = OSVersionDetector(mode.id)
        self._detector.detected.connect(self._on_os_detected)
        self._detector.error.connect(self._on_os_detect_error)
        self._detector.start()

    def _on_os_detected(self, mode_id: int, os_version: str):
        """Handle successful OS version detection."""
        # Update cache
        self._os_cache[str(mode_id)] = os_version

        # Save to settings
        if self._settings:
            self._settings.set_cached_os(mode_id, os_version)
            self._settings.save()

        # Find mode name for status
        mode_name = "mode"
        for mode in self._modes:
            if mode.id == mode_id:
                mode_name = mode.name
                break

        self._status_label.setText(f"Detected: {mode_name} is {os_version} compatible")

        # Refresh display to show new badge
        self._populate_list()

    def _on_os_detect_error(self, mode_id: int, error_msg: str):
        """Handle OS detection error."""
        mode_name = "mode"
        for mode in self._modes:
            if mode.id == mode_id:
                mode_name = mode.name
                break

        self._status_label.setText(f"Could not detect OS for {mode_name}: {error_msg}")

    def _select_all(self):
        """Select all visible items that aren't downloaded."""
        for i in range(self._mode_list.count()):
            item = self._mode_list.item(i)
            mode = item.data(Qt.ItemDataRole.UserRole)
            if not mode.is_downloaded:
                item.setSelected(True)

    def _select_none(self):
        """Deselect all items."""
        self._mode_list.clearSelection()

    def _is_mode_modified(self, mode_path: Path) -> bool:
        """Check if any file in mode folder was modified after folder creation."""
        if not mode_path.exists():
            return False

        # Get folder creation time
        folder_ctime = mode_path.stat().st_ctime

        # Check all files recursively
        for file_path in mode_path.rglob('*'):
            if file_path.is_file():
                # 60s buffer for extraction time
                if file_path.stat().st_mtime > folder_ctime + 60:
                    return True
        return False

    def _remove_selected(self):
        """Remove selected downloaded modes from local storage."""
        selected_modes = []
        for item in self._mode_list.selectedItems():
            mode = item.data(Qt.ItemDataRole.UserRole)
            if mode.is_downloaded:
                selected_modes.append(mode)

        if not selected_modes:
            QMessageBox.information(
                self, "No Selection",
                "Please select downloaded modes to remove."
            )
            return

        # Find mode paths and check for modifications
        mode_paths = []
        modified_modes = []
        for mode in selected_modes:
            # Determine path based on platform
            if mode.platform_id == PLATFORMS["ETC (v2)"]["id"]:
                target_base = self._local_modes_path_v2
            else:
                # For EYESY, check both V2 and V3
                target_base = self._local_modes_path_v3
                v2_path = self._local_modes_path_v2 / mode.name
                if v2_path.exists():
                    target_base = self._local_modes_path_v2

            mode_path = target_base / mode.name
            if mode_path.exists() and mode_path.is_dir():
                mode_paths.append((mode, mode_path))
                if self._is_mode_modified(mode_path):
                    modified_modes.append(mode.name)

        if not mode_paths:
            return

        # Build confirmation message
        if modified_modes:
            modified_list = "\n  • ".join(modified_modes[:5])
            more_text = f"\n  • ...and {len(modified_modes) - 5} more" if len(modified_modes) > 5 else ""
            msg = (f"Remove {len(mode_paths)} mode(s) from local storage?\n\n"
                   f"⚠️ The following mode(s) appear to have been modified:\n"
                   f"  • {modified_list}{more_text}\n\n"
                   "Local changes will be lost permanently.")
        else:
            msg = (f"Remove {len(mode_paths)} mode(s) from local storage?\n\n"
                   "This will delete the mode folders permanently.")

        reply = QMessageBox.question(
            self, "Confirm Removal", msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if reply != QMessageBox.StandardButton.Yes:
            return

        # Remove modes
        removed = 0
        for mode, mode_path in mode_paths:
            shutil.rmtree(mode_path)
            removed += 1

        # Update is_downloaded flags locally (no API call needed)
        removed_names = {mode.name for mode, _ in mode_paths}
        for mode in self._modes:
            if mode.name in removed_names:
                mode.is_downloaded = False

        # Update status and refresh display
        self._status_label.setText(f"Removed {removed} mode(s)")
        self._status_label.setStyleSheet("color: green;")

        # Repopulate list with updated data (no API call)
        self._populate_list()

        # Notify main window to rescan modes
        self.modes_downloaded.emit()

    def _download_selected(self):
        """Download selected modes."""
        selected_modes = []
        for item in self._mode_list.selectedItems():
            mode = item.data(Qt.ItemDataRole.UserRole)
            if not mode.is_downloaded:
                selected_modes.append(mode)

        if not selected_modes:
            QMessageBox.information(
                self, "No Selection",
                "Please select modes to download.\n"
                "(Already downloaded modes are skipped)"
            )
            return

        if len(selected_modes) > 10:
            reply = QMessageBox.question(
                self, "Large Download",
                f"You selected {len(selected_modes)} modes.\n"
                "Downloading many modes at once may take a while.\n"
                "Continue?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return

        # Disable UI during download
        self._set_ui_enabled(False)

        # Show progress
        self._progress_bar.setVisible(True)
        self._progress_bar.setMaximum(len(selected_modes))
        self._progress_bar.setValue(0)

        # Start download
        self._downloader = PatchstorageDownloader(selected_modes, self._modes_base_path, self._registry)
        self._downloader.progress.connect(self._on_download_progress)
        self._downloader.finished.connect(self._on_download_finished)
        self._downloader.error.connect(self._on_download_error)
        self._downloader.start()

    def _set_ui_enabled(self, enabled: bool):
        """Enable or disable UI elements."""
        self._mode_list.setEnabled(enabled)
        self._download_btn.setEnabled(enabled)
        self._remove_btn.setEnabled(enabled)
        self._select_all_btn.setEnabled(enabled)
        self._select_none_btn.setEnabled(enabled)
        self._platform_combo.setEnabled(enabled)
        self._sort_combo.setEnabled(enabled)
        self._search_input.setEnabled(enabled)
        self._show_downloaded.setEnabled(enabled)
        self._include_wip.setEnabled(enabled)

    def _on_download_progress(self, current: int, total: int, mode_name: str):
        """Handle download progress."""
        self._progress_bar.setValue(current)
        self._status_label.setText(f"Downloading {current}/{total}: {mode_name}")

    def _on_download_finished(self, success_count: int, fail_count: int, skipped_count: int):
        """Handle download completion."""
        # Re-enable UI
        self._set_ui_enabled(True)
        self._progress_bar.setVisible(False)

        # Save registry if modes were registered
        if self._registry is not None and success_count > 0:
            self._registry.save()

        if fail_count == 0 and skipped_count == 0:
            self._status_label.setText(f"Downloaded {success_count} modes successfully!")
            self._status_label.setStyleSheet("color: green;")
        elif fail_count == 0:
            self._status_label.setText(
                f"Downloaded {success_count} modes, {skipped_count} skipped (no main.py or already exists)"
            )
            self._status_label.setStyleSheet("color: green;")
        else:
            self._status_label.setText(
                f"Downloaded {success_count}, {fail_count} failed, {skipped_count} skipped"
            )
            self._status_label.setStyleSheet("color: orange;")

        # Update is_downloaded flags locally for successfully downloaded modes
        # We need to check which modes now exist locally
        existing_modes = self._get_existing_modes()
        for mode in self._modes:
            mode.is_downloaded = mode.name in existing_modes

        # Repopulate list with updated data (no API call)
        self._populate_list()

        # Emit signal to refresh main window
        self.modes_downloaded.emit()

    def _get_existing_modes(self) -> Set[str]:
        """Get names of modes already downloaded."""
        existing = set()
        for path in [self._local_modes_path_v2, self._local_modes_path_v3]:
            if path.exists():
                for item in path.iterdir():
                    if item.is_dir() and (item / 'main.py').exists():
                        existing.add(item.name)
        return existing

    def _on_download_error(self, error: str):
        """Handle download error."""
        self._set_ui_enabled(True)
        self._progress_bar.setVisible(False)

        self._status_label.setText(f"Download error: {error}")
        self._status_label.setStyleSheet("color: red;")
