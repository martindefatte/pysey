"""GitHub mode browser for downloading EYESY modes on-demand."""
import json
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path
from typing import List, Dict, Optional, Set
from dataclasses import dataclass

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QProgressBar, QLineEdit,
    QCheckBox, QFrame, QMessageBox, QApplication
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal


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


@dataclass
class GitHubMode:
    """Represents a mode available on GitHub."""
    name: str
    path: str
    download_url: str
    is_downloaded: bool = False


class GitHubFetcher(QThread):
    """Background thread for fetching mode list from GitHub."""

    finished = pyqtSignal(list)
    error = pyqtSignal(str)

    def __init__(self, os_version: str, local_modes_path: Path):
        super().__init__()
        self._os_version = os_version
        self._local_modes_path = local_modes_path

    def run(self):
        try:
            repo = GITHUB_REPOS.get(self._os_version)
            if not repo:
                self.error.emit(f"Unknown OS version: {self._os_version}")
                return

            # Fetch directory listing from GitHub API
            req = urllib.request.Request(
                repo['api_url'],
                headers={'User-Agent': 'EYESY-Emulator'}
            )

            with urllib.request.urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode('utf-8'))

            # Filter for mode directories (start with S - or T -)
            modes = []
            existing_modes = self._get_existing_modes()

            for item in data:
                if item['type'] == 'dir' and (item['name'].startswith('S -') or item['name'].startswith('T -')):
                    mode = GitHubMode(
                        name=item['name'],
                        path=item['path'],
                        download_url=f"{repo['raw_url']}/{urllib.parse.quote(item['path'])}/main.py",
                        is_downloaded=item['name'] in existing_modes
                    )
                    modes.append(mode)

            # Sort by name
            modes.sort(key=lambda m: m.name)
            self.finished.emit(modes)

        except urllib.error.URLError as e:
            self.error.emit(f"Network error: {e.reason}")
        except json.JSONDecodeError:
            self.error.emit("Invalid response from GitHub")
        except Exception as e:
            self.error.emit(f"Error: {str(e)}")

    def _get_existing_modes(self) -> Set[str]:
        """Get names of modes already downloaded."""
        existing = set()
        if self._local_modes_path.exists():
            for item in self._local_modes_path.iterdir():
                if item.is_dir() and (item / 'main.py').exists():
                    existing.add(item.name)
        return existing


class ModeDownloader(QThread):
    """Background thread for downloading modes."""

    progress = pyqtSignal(int, int, str)  # current, total, mode_name
    finished = pyqtSignal(int, int)  # success_count, fail_count
    error = pyqtSignal(str)

    def __init__(self, modes: List[GitHubMode], os_version: str, local_modes_path: Path):
        super().__init__()
        self._modes = modes
        self._os_version = os_version
        self._local_modes_path = local_modes_path

    def run(self):
        repo = GITHUB_REPOS.get(self._os_version)
        if not repo:
            self.error.emit(f"Unknown OS version: {self._os_version}")
            return

        success_count = 0
        fail_count = 0
        total = len(self._modes)

        for i, mode in enumerate(self._modes):
            self.progress.emit(i + 1, total, mode.name)

            try:
                # Create mode directory
                mode_dir = self._local_modes_path / mode.name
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
                (mode_dir / 'main.py').write_bytes(content)

                # Try to download any additional files (images, etc.)
                self._download_extra_files(mode, repo, mode_dir)

                success_count += 1

            except Exception as e:
                print(f"Failed to download {mode.name}: {e}")
                fail_count += 1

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


class GitHubBrowserDialog(QDialog):
    """Dialog for browsing and downloading modes from GitHub."""

    modes_downloaded = pyqtSignal()  # Emitted when modes are downloaded

    def __init__(self, os_version: str, modes_base_path: Path, parent=None):
        super().__init__(parent)
        self._os_version = os_version
        self._modes_base_path = modes_base_path
        self._local_modes_path = modes_base_path / ('V2' if os_version == 'v2' else 'V3')
        self._modes: List[GitHubMode] = []
        self._fetcher: Optional[GitHubFetcher] = None
        self._downloader: Optional[ModeDownloader] = None

        os_label = "V2.1" if os_version == 'v2' else "V3.1"
        self.setWindowTitle(f"Download Modes - EYESY OS {os_label}")
        self.setMinimumSize(500, 600)
        self.resize(550, 650)

        self._setup_ui()
        self._fetch_modes()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(10)

        # Header
        header = QLabel("Select modes to download from Critter & Guitari's official library:")
        header.setWordWrap(True)
        layout.addWidget(header)

        # Search box
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Search:"))
        self._search_input = QLineEdit()
        self._search_input.setPlaceholderText("Filter modes...")
        self._search_input.textChanged.connect(self._filter_modes)
        search_layout.addWidget(self._search_input)

        self._show_downloaded = QCheckBox("Show downloaded")
        self._show_downloaded.setChecked(True)
        self._show_downloaded.stateChanged.connect(self._filter_modes)
        search_layout.addWidget(self._show_downloaded)
        layout.addLayout(search_layout)

        # Mode list
        self._mode_list = QListWidget()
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

        button_layout.addStretch()

        self._download_btn = QPushButton("Download Selected")
        self._download_btn.clicked.connect(self._download_selected)
        self._download_btn.setEnabled(False)
        button_layout.addWidget(self._download_btn)

        self._close_btn = QPushButton("Close")
        self._close_btn.clicked.connect(self.accept)
        button_layout.addWidget(self._close_btn)

        layout.addLayout(button_layout)

    def _fetch_modes(self):
        """Fetch mode list from GitHub."""
        self._mode_list.clear()
        self._status_label.setText("Loading modes from GitHub...")
        self._download_btn.setEnabled(False)

        self._fetcher = GitHubFetcher(self._os_version, self._local_modes_path)
        self._fetcher.finished.connect(self._on_modes_fetched)
        self._fetcher.error.connect(self._on_fetch_error)
        self._fetcher.start()

    def _on_modes_fetched(self, modes: List[GitHubMode]):
        """Handle fetched modes."""
        self._modes = modes
        self._populate_list()

        downloaded = sum(1 for m in modes if m.is_downloaded)
        self._status_label.setText(
            f"Found {len(modes)} modes ({downloaded} already downloaded)"
        )
        self._download_btn.setEnabled(True)

    def _on_fetch_error(self, error: str):
        """Handle fetch error."""
        self._status_label.setText(f"Error: {error}")
        self._status_label.setStyleSheet("color: red;")

    def _populate_list(self):
        """Populate the mode list."""
        self._mode_list.clear()
        search_text = self._search_input.text().lower()
        show_downloaded = self._show_downloaded.isChecked()

        for mode in self._modes:
            # Filter by search text
            if search_text and search_text not in mode.name.lower():
                continue

            # Filter by downloaded status
            if not show_downloaded and mode.is_downloaded:
                continue

            item = QListWidgetItem(mode.name)
            item.setData(Qt.ItemDataRole.UserRole, mode)

            if mode.is_downloaded:
                item.setText(f"{mode.name}  [Downloaded]")
                item.setForeground(Qt.GlobalColor.gray)

            self._mode_list.addItem(item)

    def _filter_modes(self):
        """Filter the mode list based on search and checkbox."""
        self._populate_list()

    def _select_all(self):
        """Select all visible items."""
        for i in range(self._mode_list.count()):
            item = self._mode_list.item(i)
            mode = item.data(Qt.ItemDataRole.UserRole)
            if not mode.is_downloaded:
                item.setSelected(True)

    def _select_none(self):
        """Deselect all items."""
        self._mode_list.clearSelection()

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
        self._mode_list.setEnabled(False)
        self._download_btn.setEnabled(False)
        self._select_all_btn.setEnabled(False)
        self._select_none_btn.setEnabled(False)

        # Show progress
        self._progress_bar.setVisible(True)
        self._progress_bar.setMaximum(len(selected_modes))
        self._progress_bar.setValue(0)

        # Start download
        self._downloader = ModeDownloader(
            selected_modes, self._os_version, self._local_modes_path
        )
        self._downloader.progress.connect(self._on_download_progress)
        self._downloader.finished.connect(self._on_download_finished)
        self._downloader.error.connect(self._on_download_error)
        self._downloader.start()

    def _on_download_progress(self, current: int, total: int, mode_name: str):
        """Handle download progress."""
        self._progress_bar.setValue(current)
        self._status_label.setText(f"Downloading {current}/{total}: {mode_name}")

    def _on_download_finished(self, success_count: int, fail_count: int):
        """Handle download completion."""
        # Re-enable UI
        self._mode_list.setEnabled(True)
        self._download_btn.setEnabled(True)
        self._select_all_btn.setEnabled(True)
        self._select_none_btn.setEnabled(True)
        self._progress_bar.setVisible(False)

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
        self._mode_list.setEnabled(True)
        self._download_btn.setEnabled(True)
        self._select_all_btn.setEnabled(True)
        self._select_none_btn.setEnabled(True)
        self._progress_bar.setVisible(False)

        self._status_label.setText(f"Download error: {error}")
        self._status_label.setStyleSheet("color: red;")
