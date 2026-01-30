"""GitHub mode browser for downloading EYESY modes on-demand."""
import json
import shutil
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path
from typing import List, Dict, Optional, Set, TYPE_CHECKING
from dataclasses import dataclass

if TYPE_CHECKING:
    from core.mode_registry import ModeRegistry

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QProgressBar, QLineEdit,
    QCheckBox, QFrame, QMessageBox, QComboBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from ui.patchstorage_browser import RichTextDelegate


# GitHub repos for EYESY modes
GITHUB_REPOS = {
    'v2': {
        'owner': 'critterandguitari',
        'repo': 'EYESY_Modes_Pygame',
        'branch': 'master',
        'api_url': 'https://api.github.com/repos/critterandguitari/EYESY_Modes_Pygame/contents',
        'raw_url': 'https://raw.githubusercontent.com/critterandguitari/EYESY_Modes_Pygame/master',
    },
    'v3': {
        'owner': 'critterandguitari',
        'repo': 'EYESY_Modes_OSv3',
        'branch': 'master',
        'api_url': 'https://api.github.com/repos/critterandguitari/EYESY_Modes_OSv3/contents',
        'raw_url': 'https://raw.githubusercontent.com/critterandguitari/EYESY_Modes_OSv3/master',
    },
}

# Platform options for dropdown
PLATFORMS = {
    "Both": ["v2", "v3"],
    "EYESY OS v2.3": ["v2"],
    "EYESY OS v3.1": ["v3"],
}

# Sort options
SORT_OPTIONS = {
    "Name (A-Z)": ("name", "asc"),
    "Name (Z-A)": ("name", "desc"),
    "Downloaded First": ("is_downloaded", "desc"),
}


@dataclass
class GitHubMode:
    """Represents a mode available on GitHub."""
    name: str
    path: str
    download_url: str
    os_version: str = "v3"  # "v2" or "v3"
    is_downloaded: bool = False


class GitHubFetcher(QThread):
    """Background thread for fetching mode list from GitHub."""

    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, os_versions: List[str], modes_base_path: Path):
        super().__init__()
        self._os_versions = os_versions
        self._modes_base_path = modes_base_path

    def run(self):
        try:
            all_modes = []
            existing_v2 = self._get_existing_modes(self._modes_base_path / 'V2')
            existing_v3 = self._get_existing_modes(self._modes_base_path / 'V3')

            for os_version in self._os_versions:
                repo = GITHUB_REPOS.get(os_version)
                if not repo:
                    continue

                existing_modes = existing_v2 if os_version == 'v2' else existing_v3

                # Fetch directory listing from GitHub API
                req = urllib.request.Request(
                    repo['api_url'],
                    headers={'User-Agent': 'EYESY-Emulator'}
                )

                with urllib.request.urlopen(req, timeout=30) as response:
                    data = json.loads(response.read().decode('utf-8'))

                # Filter for mode directories (S/T/U prefix with dash)
                for item in data:
                    if item['type'] == 'dir' and item['name'].startswith(('S -', 'T -', 'U -', 'S- ', 'T- ', 'U- ')):
                        mode = GitHubMode(
                            name=item['name'],
                            path=item['path'],
                            download_url=f"{repo['raw_url']}/{urllib.parse.quote(item['path'])}/main.py",
                            os_version=os_version,
                            is_downloaded=item['name'] in existing_modes
                        )
                        all_modes.append(mode)

            # Sort by name (default)
            all_modes.sort(key=lambda m: m.name.lower())
            self.finished.emit(all_modes)

        except urllib.error.URLError as e:
            self.error.emit(f"Network error: {e.reason}")
        except json.JSONDecodeError:
            self.error.emit("Invalid response from GitHub")
        except Exception as e:
            self.error.emit(f"Error: {str(e)}")

    def _get_existing_modes(self, local_modes_path: Path) -> Set[str]:
        """Get names of modes already downloaded."""
        existing = set()
        if local_modes_path.exists():
            for item in local_modes_path.iterdir():
                if item.is_dir() and (item / 'main.py').exists():
                    existing.add(item.name)
        return existing


class ModeDownloader(QThread):
    """Background thread for downloading modes."""

    progress = pyqtSignal(int, int, str)  # current, total, mode_name
    finished = pyqtSignal(int, int)  # success_count, fail_count
    error = pyqtSignal(str)

    def __init__(self, modes: List[GitHubMode], modes_base_path: Path,
                 registry: Optional['ModeRegistry'] = None):
        super().__init__()
        self._modes = modes
        self._modes_base_path = modes_base_path
        self._registry = registry

    def run(self):
        import time

        success_count = 0
        fail_count = 0
        total = len(self._modes)

        for i, mode in enumerate(self._modes):
            self.progress.emit(i + 1, total, mode.name)

            try:
                repo = GITHUB_REPOS.get(mode.os_version)
                if not repo:
                    fail_count += 1
                    continue

                # Determine local path based on mode's OS version
                local_modes_path = self._modes_base_path / ('V2' if mode.os_version == 'v2' else 'V3')

                # Create mode directory
                mode_dir = local_modes_path / mode.name
                mode_dir.mkdir(parents=True, exist_ok=True)

                # Download main.py
                main_url = f"{repo['raw_url']}/{urllib.parse.quote(mode.path)}/main.py"
                req = urllib.request.Request(
                    main_url,
                    headers={'User-Agent': 'EYESY-Emulator'}
                )

                with urllib.request.urlopen(req, timeout=30) as response:
                    content = response.read()

                # Save main.py
                main_py_path = mode_dir / 'main.py'
                main_py_path.write_bytes(content)

                # Try to download any additional files (images, etc.)
                self._download_extra_files(mode, repo, mode_dir)

                # Register mode in the registry
                if self._registry is not None:
                    os_folder = 'V2' if mode.os_version == 'v2' else 'V3'
                    self._registry.register_mode(
                        name=mode.name,
                        source="cg-github",
                        source_id=mode.path,
                        os_version=mode.os_version,
                        local_path=f"{os_folder}/{mode.name}",
                        main_py_path=main_py_path
                    )

                success_count += 1

            except Exception as e:
                print(f"Failed to download {mode.name}: {e}")
                fail_count += 1

            # Small delay between downloads to be nice to GitHub servers
            if i < total - 1:
                time.sleep(0.1)

        self.finished.emit(success_count, fail_count)

    def _download_extra_files(self, mode: GitHubMode, repo: Dict, mode_dir: Path):
        """Try to download extra files for the mode (images, fonts, etc.)."""
        try:
            # List contents of mode directory
            contents_url = f"{repo['api_url']}/{urllib.parse.quote(mode.path)}"
            self._download_directory_contents(repo, contents_url, mode_dir)
        except Exception:
            pass  # Ignore errors listing directory

    def _download_directory_contents(self, repo: Dict, api_url: str, local_dir: Path):
        """Recursively download directory contents from GitHub."""
        try:
            req = urllib.request.Request(
                api_url,
                headers={'User-Agent': 'EYESY-Emulator'}
            )

            with urllib.request.urlopen(req, timeout=30) as response:
                contents = json.loads(response.read().decode('utf-8'))

            for item in contents:
                item_name = item['name']

                if item['type'] == 'file' and item_name != 'main.py':
                    # Download file
                    file_url = item.get('download_url')
                    if file_url:
                        try:
                            req = urllib.request.Request(
                                file_url,
                                headers={'User-Agent': 'EYESY-Emulator'}
                            )
                            with urllib.request.urlopen(req, timeout=30) as response:
                                content = response.read()
                            (local_dir / item_name).write_bytes(content)
                        except Exception:
                            pass  # Ignore errors for individual files

                elif item['type'] == 'dir':
                    # Create subdirectory and recursively download contents
                    subdir = local_dir / item_name
                    subdir.mkdir(parents=True, exist_ok=True)
                    subdir_api_url = item.get('url')  # GitHub API URL for subdirectory
                    if subdir_api_url:
                        self._download_directory_contents(repo, subdir_api_url, subdir)

        except Exception:
            pass  # Ignore errors for this directory

        except Exception:
            pass  # Ignore errors for this directory


class GitHubBrowserDialog(QDialog):
    """Dialog for browsing and downloading modes from GitHub."""

    modes_downloaded = pyqtSignal()  # Emitted when modes are downloaded

    def __init__(self, os_version: str, modes_base_path: Path,
                 registry: Optional['ModeRegistry'] = None, parent=None):
        super().__init__(parent)
        self._initial_os_version = os_version  # Keep for reference but not used for default
        self._modes_base_path = modes_base_path
        self._registry = registry
        self._modes: List[GitHubMode] = []
        self._fetcher: Optional[GitHubFetcher] = None
        self._downloader: Optional[ModeDownloader] = None

        self.setWindowTitle("Download Modes from Official Library")
        self.setMinimumSize(550, 650)
        self.resize(600, 700)

        self._setup_ui()
        self._fetch_modes()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        # Header
        header = QLabel("Browse and download modes from Critter & Guitari®'s official library:")
        header.setWordWrap(True)
        layout.addWidget(header)

        # Filter row 1: Platform and Sort
        filter_row1 = QHBoxLayout()

        filter_row1.addWidget(QLabel("Platform:"))
        self._platform_combo = QComboBox()
        for platform in PLATFORMS.keys():
            self._platform_combo.addItem(platform)
        # Default to "Both"
        self._platform_combo.setCurrentText("Both")
        self._platform_combo.currentTextChanged.connect(self._on_platform_changed)
        filter_row1.addWidget(self._platform_combo)

        filter_row1.addStretch()

        filter_row1.addWidget(QLabel("Sort:"))
        self._sort_combo = QComboBox()
        for sort_name in SORT_OPTIONS.keys():
            self._sort_combo.addItem(sort_name)
        self._sort_combo.currentTextChanged.connect(self._filter_modes)
        filter_row1.addWidget(self._sort_combo)

        layout.addLayout(filter_row1)

        # Filter row 2: Search and checkbox
        filter_row2 = QHBoxLayout()
        filter_row2.addWidget(QLabel("Search:"))
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Filter modes...")
        self._search_input.textChanged.connect(self._filter_modes)
        filter_row2.addWidget(self._search_input)

        self._show_downloaded = QCheckBox("Show downloaded")
        self._show_downloaded.setChecked(True)
        self._show_downloaded.stateChanged.connect(self._filter_modes)
        filter_row2.addWidget(self._show_downloaded)

        layout.addLayout(filter_row2)

        # Mode list with rich text support for colored badges
        self._mode_list = QListWidget()
        self._mode_list.setItemDelegate(RichTextDelegate())
        self._mode_list.setSelectionMode(QListWidget.SelectionMode.MultiSelection)
        layout.addWidget(self._mode_list, 1)

        # Status bar
        self._status_label = QLabel("Loading modes from GitHub...")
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

    def _on_platform_changed(self):
        """Handle platform change - refetch from GitHub."""
        self._fetch_modes()

    def _fetch_modes(self):
        """Fetch mode list from GitHub."""
        self._mode_list.clear()
        self._modes = []
        self._status_label.setText("Loading modes from GitHub...")
        self._status_label.setStyleSheet("color: gray;")
        self._download_btn.setEnabled(False)
        self._remove_btn.setEnabled(False)

        # Get selected platform's OS versions
        platform_name = self._platform_combo.currentText()
        os_versions = PLATFORMS.get(platform_name, ["v3"])

        self._fetcher = GitHubFetcher(os_versions, self._modes_base_path)
        self._fetcher.finished.connect(self._on_modes_fetched)
        self._fetcher.error.connect(self._on_fetch_error)
        self._fetcher.start()

    def _on_modes_fetched(self, modes: List[GitHubMode]):
        """Handle fetched modes."""
        self._modes = modes
        self._populate_list()

        downloaded = sum(1 for m in modes if m.is_downloaded)
        platform = self._platform_combo.currentText()
        self._status_label.setText(
            f"Found {len(modes)} {platform} modes ({downloaded} already downloaded)"
        )
        self._status_label.setStyleSheet("color: gray;")
        self._download_btn.setEnabled(True)
        self._remove_btn.setEnabled(True)

    def _on_fetch_error(self, error: str):
        """Handle fetch error."""
        self._status_label.setText(f"Error: {error}")
        self._status_label.setStyleSheet("color: red;")

    def _populate_list(self):
        """Populate the mode list with filtering and sorting."""
        self._mode_list.clear()
        search_text = self._search_input.text().lower()
        show_downloaded = self._show_downloaded.isChecked()

        # Get sort settings
        sort_name = self._sort_combo.currentText()
        sort_field, sort_order = SORT_OPTIONS.get(sort_name, ("name", "asc"))
        reverse = (sort_order == "desc")

        # Sort modes
        def sort_key(m):
            if sort_field == "name":
                return m.name.lower()
            elif sort_field == "is_downloaded":
                return 1 if m.is_downloaded else 0
            return m.name.lower()

        sorted_modes = sorted(self._modes, key=sort_key, reverse=reverse)

        for mode in sorted_modes:
            # Filter by search text
            if search_text and search_text not in mode.name.lower():
                continue

            # Filter by downloaded status
            if not show_downloaded and mode.is_downloaded:
                continue

            item = QListWidgetItem()
            item.setData(Qt.ItemDataRole.UserRole, mode)

            # Build HTML with colored badges
            html_parts = [f"<span>{mode.name}</span>"]

            # Add OS version badge (colored)
            if mode.os_version == "v2":
                html_parts.append('<span style="color: #2e8b57;">[v2]</span>')  # Sea green
            else:
                html_parts.append('<span style="color: #4169e1;">[v3]</span>')  # Royal blue

            # Add Downloaded badge (gray)
            if mode.is_downloaded:
                html_parts.append('<span style="color: #808080;">[Downloaded]</span>')

            item.setText("  ".join(html_parts))
            self._mode_list.addItem(item)

    def _filter_modes(self):
        """Filter the mode list based on search, sort, and checkbox."""
        self._populate_list()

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
            # Determine path based on mode's OS version
            if mode.os_version == "v2":
                target_base = self._modes_base_path / 'V2'
            else:
                target_base = self._modes_base_path / 'V3'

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

        # Update status and refresh
        self._status_label.setText(f"Removed {removed} mode(s)")
        self._status_label.setStyleSheet("color: green;")

        # Refresh to update is_downloaded flags
        self._fetch_modes()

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
        self._downloader = ModeDownloader(selected_modes, self._modes_base_path, self._registry)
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

    def _on_download_progress(self, current: int, total: int, mode_name: str):
        """Handle download progress."""
        self._progress_bar.setValue(current)
        self._status_label.setText(f"Downloading {current}/{total}: {mode_name}")

    def _on_download_finished(self, success_count: int, fail_count: int):
        """Handle download completion."""
        # Re-enable UI
        self._set_ui_enabled(True)
        self._progress_bar.setVisible(False)

        # Save registry if modes were registered
        if self._registry is not None and success_count > 0:
            self._registry.save()

        if fail_count == 0:
            self._status_label.setText(f"Downloaded {success_count} modes successfully!")
            self._status_label.setStyleSheet("color: green;")
        else:
            self._status_label.setText(
                f"Downloaded {success_count} modes, {fail_count} failed"
            )
            self._status_label.setStyleSheet("color: orange;")

        # Refresh the list
        self._fetch_modes()

        # Emit signal to refresh main window
        self.modes_downloaded.emit()

    def _on_download_error(self, error: str):
        """Handle download error."""
        self._set_ui_enabled(True)
        self._progress_bar.setVisible(False)

        self._status_label.setText(f"Download error: {error}")
        self._status_label.setStyleSheet("color: red;")
