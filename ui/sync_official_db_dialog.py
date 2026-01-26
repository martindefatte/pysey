"""Dialog for syncing the mode recognition database from GitHub and Patchstorage."""
import hashlib
import io
import json
import tempfile
import time
import urllib.request
import urllib.error
import zipfile
from datetime import datetime
from pathlib import Path

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QTextEdit, QMessageBox, QCheckBox, QGroupBox
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal

from core.mode_registry import ModeRegistry


# GitHub API configuration
GITHUB_REPOS = {
    'v2': {
        'api_url': 'https://api.github.com/repos/critterandguitari/EYESY_Modes_Pygame/contents',
        'raw_url': 'https://raw.githubusercontent.com/critterandguitari/EYESY_Modes_Pygame/master',
    },
    'v3': {
        'api_url': 'https://api.github.com/repos/critterandguitari/EYESY_Modes_OSv3/contents',
        'raw_url': 'https://raw.githubusercontent.com/critterandguitari/EYESY_Modes_OSv3/master',
    }
}

# Patchstorage API configuration
PATCHSTORAGE_API = "https://patchstorage.com/api/beta"
PATCHSTORAGE_PLATFORMS = {
    'ETC': 662,      # Always v2
    'EYESY': 6398,   # Mixed v2/v3, needs detection
}


class SyncWorker(QThread):
    """Background worker for syncing official modes."""

    progress = pyqtSignal(str, int, int)  # message, current, total
    log = pyqtSignal(str)
    finished = pyqtSignal(dict)  # counts by source
    error = pyqtSignal(str)

    def __init__(self, registry: ModeRegistry, sync_github: bool = True, sync_patchstorage: bool = True):
        super().__init__()
        self._registry = registry
        self._sync_github = sync_github
        self._sync_patchstorage = sync_patchstorage
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        try:
            counts = {
                'cg-github-v2': 0,
                'cg-github-v3': 0,
                'patchstorage-v2': 0,
                'patchstorage-v3': 0,
            }

            if self._sync_github:
                counts['cg-github-v2'] = self._sync_github_version('v2')
                if self._cancelled:
                    return

                counts['cg-github-v3'] = self._sync_github_version('v3')
                if self._cancelled:
                    return

            if self._sync_patchstorage:
                ps_counts = self._sync_patchstorage_all()
                if self._cancelled:
                    return
                counts['patchstorage-v2'] = ps_counts.get('v2', 0)
                counts['patchstorage-v3'] = ps_counts.get('v3', 0)

            # Update last sync timestamp
            self._registry.update_last_sync()

            self.finished.emit(counts)

        except Exception as e:
            self.error.emit(str(e))

    def _sync_github_version(self, os_version: str) -> int:
        """Sync modes for a specific OS version from GitHub."""
        config = GITHUB_REPOS.get(os_version)
        if not config:
            return 0

        self.log.emit(f"Fetching {os_version} mode list from C&G GitHub...")

        # Fetch directory listing
        listing = self._fetch_json(config['api_url'])
        if not listing:
            self.log.emit(f"  Failed to fetch {os_version} mode list")
            return 0

        # Filter to mode folders
        mode_folders = [
            item for item in listing
            if item.get('type') == 'dir' and
            item.get('name', '').startswith(('S -', 'T -', 'U -', 'S- ', 'T- ', 'U- '))
        ]

        total = len(mode_folders)
        self.log.emit(f"  Found {total} {os_version} modes")
        count = 0

        for i, item in enumerate(mode_folders):
            if self._cancelled:
                return count

            name = item['name']
            self.progress.emit(f"[GitHub {os_version}] {name}", i + 1, total)

            # Fetch main.py content
            main_py_url = f"{config['raw_url']}/{urllib.request.quote(name)}/main.py"
            content = self._fetch_content(main_py_url)

            if content:
                content_hash = hashlib.sha256(content).hexdigest()
                added = self._registry.add_official_reference(
                    name=name,
                    source='cg-github',
                    os_version=os_version,
                    content_hash=content_hash,
                    source_id=name
                )
                if added:
                    count += 1
            else:
                self.log.emit(f"  Warning: Could not fetch main.py for {name}")

        self.log.emit(f"  Added {count} new {os_version} references from GitHub")
        return count

    def _sync_patchstorage_all(self) -> dict:
        """Sync all modes from Patchstorage."""
        counts = {'v2': 0, 'v3': 0}
        skipped = 0

        for platform_name, platform_id in PATCHSTORAGE_PLATFORMS.items():
            if self._cancelled:
                return counts

            self.log.emit(f"Fetching {platform_name} patches from Patchstorage...")

            # Fetch all patches for this platform
            patches = self._fetch_patchstorage_patches(platform_id)
            if not patches:
                self.log.emit(f"  No patches found or failed to fetch")
                continue

            self.log.emit(f"  Found {len(patches)} patches")

            for i, patch in enumerate(patches):
                if self._cancelled:
                    return counts

                patch_id = patch.get('id')
                patch_title = patch.get('title', f'Patch {patch_id}')

                self.progress.emit(
                    f"[Patchstorage {platform_name}] {patch_title}",
                    i + 1,
                    len(patches)
                )

                # Skip if we already have this patch by ID (fast check, no download needed)
                existing = self._registry.find_by_source_id('patchstorage', str(patch_id))
                if existing:
                    skipped += 1
                    continue

                # Get main.py content and detect OS version
                result = self._fetch_patchstorage_main_py(patch_id, patch_title)
                if result is None:
                    continue

                content, os_version = result
                content_hash = hashlib.sha256(content).hexdigest()

                # Use patch title as mode name (may differ from folder name in zip)
                added = self._registry.add_official_reference(
                    name=patch_title,
                    source='patchstorage',
                    os_version=os_version,
                    content_hash=content_hash,
                    source_id=str(patch_id)
                )
                if added:
                    counts[os_version] += 1

                # Rate limit - be nice to Patchstorage
                time.sleep(0.2)

        self.log.emit(f"  Added {counts['v2']} v2 + {counts['v3']} v3 new, skipped {skipped} existing")
        return counts

    def _fetch_patchstorage_patches(self, platform_id: int) -> list:
        """Fetch all patches for a platform from Patchstorage."""
        all_patches = []
        page = 1
        per_page = 50

        while True:
            if self._cancelled:
                return all_patches

            # Build URL with PHP-style array parameters
            url = (
                f"{PATCHSTORAGE_API}/patches?"
                f"platforms[]={platform_id}&"
                f"states[]=151&"  # Ready state only (not WIP)
                f"per_page={per_page}&"
                f"page={page}"
            )

            data = self._fetch_json(url, silent=True)
            if not data or not isinstance(data, list) or len(data) == 0:
                break

            all_patches.extend(data)

            if len(data) < per_page:
                # No more pages
                break

            page += 1
            time.sleep(0.1)  # Rate limit

        return all_patches

    def _fetch_patchstorage_main_py(self, patch_id: int, patch_title: str) -> tuple:
        """Fetch main.py content from a Patchstorage patch.

        Returns:
            Tuple of (content_bytes, os_version) or None on error.
        """
        try:
            # Get patch details to find download URL
            url = f"{PATCHSTORAGE_API}/patches/{patch_id}"
            patch_data = self._fetch_json(url)
            if not patch_data:
                return None

            files = patch_data.get('files', [])
            if not files:
                return None

            file_info = files[0]
            file_url = file_info.get('url', '')
            filename = file_info.get('filename', '').lower()
            if not file_url:
                return None

            # Download the file
            req = urllib.request.Request(file_url)
            req.add_header('User-Agent', 'EYESY-Emulator/1.0')

            with urllib.request.urlopen(req, timeout=60) as response:
                file_data = response.read()

            # Check if it's a zip file or a direct .py file
            if filename.endswith('.py'):
                # Direct Python file
                content = file_data
            elif filename.endswith('.zip') or file_data[:4] == b'PK\x03\x04':
                # ZIP file (check magic bytes as fallback)
                try:
                    with zipfile.ZipFile(io.BytesIO(file_data), 'r') as zf:
                        # Find main.py in the archive
                        main_py_path = None
                        for name in zf.namelist():
                            if name.endswith('main.py') and not name.startswith('__MACOSX'):
                                main_py_path = name
                                break

                        if not main_py_path:
                            return None

                        content = zf.read(main_py_path)
                except zipfile.BadZipFile:
                    # Not a valid zip, skip silently
                    return None
            else:
                # Unknown format, skip
                return None

            # Detect OS version from content
            content_str = content.decode('utf-8', errors='ignore')
            os_version = self._detect_os_version(content_str)

            return (content, os_version)

        except Exception as e:
            # Only log actual errors, not format issues
            if 'zip' not in str(e).lower():
                self.log.emit(f"  Warning: Could not fetch {patch_title}: {e}")
            return None

    def _detect_os_version(self, content: str) -> str:
        """Detect OS version from main.py content."""
        # v3 indicators (Eyesy class)
        v3_indicators = [
            'def setup(eyesy',
            'def draw(eyesy',
            'eyesy.color_picker',
            'eyesy.knob',
            'eyesy.audio_in',
            'eyesy.xres',
            'eyesy.yres',
        ]

        # v2 indicators (etc class)
        v2_indicators = [
            'def setup(screen, etc',
            'def draw(screen, etc',
            'etc.color_picker',
            'etc.knob',
            'etc.audio_in',
        ]

        v3_score = sum(1 for ind in v3_indicators if ind in content)
        v2_score = sum(1 for ind in v2_indicators if ind in content)

        if v3_score > v2_score:
            return 'v3'
        return 'v2'

    def _fetch_json(self, url: str, silent: bool = False):
        """Fetch JSON from URL."""
        try:
            req = urllib.request.Request(url)
            req.add_header('User-Agent', 'EYESY-Emulator/1.0')
            with urllib.request.urlopen(req, timeout=30) as response:
                return json.loads(response.read().decode('utf-8'))
        except Exception as e:
            if not silent:
                self.log.emit(f"  Error fetching {url}: {e}")
            return None

    def _fetch_content(self, url: str) -> bytes:
        """Fetch raw content from URL."""
        try:
            req = urllib.request.Request(url)
            req.add_header('User-Agent', 'EYESY-Emulator/1.0')
            with urllib.request.urlopen(req, timeout=30) as response:
                return response.read()
        except Exception:
            return None


class SyncOfficialDbDialog(QDialog):
    """Dialog for syncing mode recognition database from GitHub and Patchstorage."""

    def __init__(self, registry: ModeRegistry, parent=None):
        super().__init__(parent)
        self._registry = registry
        self._worker = None

        self.setWindowTitle("Sync Mode Database")
        self.setMinimumWidth(480)

        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        # Header - concise explanation
        info = QLabel(
            "Sync mode fingerprints to recognize official and community modes "
            "during hardware import."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: #aaa;")
        layout.addWidget(info)

        # Current database status
        counts = registry.get_official_reference_count()
        last_sync = registry.last_sync
        if last_sync:
            try:
                sync_date = datetime.fromisoformat(last_sync).strftime("%Y-%m-%d %H:%M")
            except ValueError:
                sync_date = last_sync
        else:
            sync_date = "Never"

        github_count = counts.get('cg-github', 0)
        patchstorage_count = counts.get('patchstorage', 0)

        self._status_label = QLabel(
            f"<b>Database Status</b><br>"
            f"<span style='color: #888;'>"
            f"C&G GitHub: {github_count} modes &nbsp;•&nbsp; "
            f"Patchstorage: {patchstorage_count} modes<br>"
            f"Last synced: {sync_date}</span>"
        )
        layout.addWidget(self._status_label)

        # Source checkboxes - simple layout without heavy groupbox
        sources_label = QLabel("<b>Sources to sync:</b>")
        layout.addWidget(sources_label)

        checkbox_layout = QVBoxLayout()
        checkbox_layout.setSpacing(6)
        checkbox_layout.setContentsMargins(16, 0, 0, 0)

        self._github_cb = QCheckBox("C&&G GitHub (official modes) — fast")
        self._github_cb.setChecked(True)
        checkbox_layout.addWidget(self._github_cb)

        self._patchstorage_cb = QCheckBox("Patchstorage (community modes) — slower")
        self._patchstorage_cb.setChecked(True)
        checkbox_layout.addWidget(self._patchstorage_cb)

        layout.addLayout(checkbox_layout)

        # Progress section (hidden initially)
        self._progress = QProgressBar()
        self._progress.setVisible(False)
        layout.addWidget(self._progress)

        self._sync_status = QLabel("")
        self._sync_status.setVisible(False)
        self._sync_status.setStyleSheet("color: #888;")
        layout.addWidget(self._sync_status)

        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setVisible(False)
        self._log.setMaximumHeight(180)
        self._log.setStyleSheet("font-size: 11px;")
        layout.addWidget(self._log)

        # Spacer to push buttons down
        layout.addStretch()

        # Buttons
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()

        self._sync_btn = QPushButton("Sync Now")
        self._sync_btn.setDefault(True)
        self._sync_btn.clicked.connect(self._start_sync)
        btn_layout.addWidget(self._sync_btn)

        self._close_btn = QPushButton("Close")
        self._close_btn.clicked.connect(self.accept)
        btn_layout.addWidget(self._close_btn)

        layout.addLayout(btn_layout)

    def _start_sync(self):
        """Start the sync process."""
        if not self._github_cb.isChecked() and not self._patchstorage_cb.isChecked():
            QMessageBox.warning(self, "No Sources", "Please select at least one source to sync.")
            return

        self._sync_btn.setEnabled(False)
        self._github_cb.setEnabled(False)
        self._patchstorage_cb.setEnabled(False)
        self._progress.setVisible(True)
        self._progress.setValue(0)
        self._sync_status.setVisible(True)
        self._log.setVisible(True)
        self._log.clear()

        self._worker = SyncWorker(
            self._registry,
            sync_github=self._github_cb.isChecked(),
            sync_patchstorage=self._patchstorage_cb.isChecked()
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.log.connect(self._on_log)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_progress(self, message: str, current: int, total: int):
        self._progress.setMaximum(total)
        self._progress.setValue(current)
        self._sync_status.setText(message)

    def _on_log(self, message: str):
        self._log.append(message)

    def _on_finished(self, counts: dict):
        github_total = counts.get('cg-github-v2', 0) + counts.get('cg-github-v3', 0)
        ps_total = counts.get('patchstorage-v2', 0) + counts.get('patchstorage-v3', 0)
        total = github_total + ps_total

        self._sync_status.setText(f"Sync complete! Added {total} new mode references.")
        self._sync_status.setStyleSheet("color: #5a5;")
        self._log.append(f"\nSync complete!")
        self._log.append(f"  C&G GitHub: {counts.get('cg-github-v2', 0)} v2 + {counts.get('cg-github-v3', 0)} v3 = {github_total} new")
        self._log.append(f"  Patchstorage: {counts.get('patchstorage-v2', 0)} v2 + {counts.get('patchstorage-v3', 0)} v3 = {ps_total} new")

        # Update the status label with new counts
        new_counts = self._registry.get_official_reference_count()
        new_github = new_counts.get('cg-github', 0)
        new_ps = new_counts.get('patchstorage', 0)
        sync_date = datetime.now().strftime("%Y-%m-%d %H:%M")

        self._status_label.setText(
            f"<b>Database Status</b><br>"
            f"<span style='color: #888;'>"
            f"C&G GitHub: {new_github} modes &nbsp;•&nbsp; "
            f"Patchstorage: {new_ps} modes<br>"
            f"Last synced: {sync_date}</span>"
        )

        self._sync_btn.setEnabled(True)
        self._sync_btn.setText("Sync Again")
        self._github_cb.setEnabled(True)
        self._patchstorage_cb.setEnabled(True)

    def _on_error(self, error: str):
        self._sync_status.setText(f"Error: {error}")
        self._sync_status.setStyleSheet("color: #c55;")
        self._log.append(f"\nError: {error}")
        self._sync_btn.setEnabled(True)
        self._github_cb.setEnabled(True)
        self._patchstorage_cb.setEnabled(True)
        QMessageBox.warning(self, "Sync Error", error)

    def closeEvent(self, event):
        if self._worker and self._worker.isRunning():
            self._worker.cancel()
            self._worker.wait()
        event.accept()
