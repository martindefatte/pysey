#!/usr/bin/env python3
"""Generate the bundled official modes database from GitHub and Patchstorage.

This script fetches all modes from the C&G GitHub repositories and Patchstorage,
computes their content hashes, and saves them to the bundled database file.

Usage:
    python scripts/generate_official_db.py [--github-only] [--patchstorage-only]

The output is saved to assets/official_modes_db.json
"""
import argparse
import hashlib
import io
import json
import time
import zipfile
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
import urllib.request
import urllib.error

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

OUTPUT_PATH = Path(__file__).parent.parent / 'assets' / 'official_modes_db.json'


def fetch_json(url: str) -> Optional[dict]:
    """Fetch JSON from URL with error handling."""
    try:
        req = urllib.request.Request(url)
        req.add_header('User-Agent', 'EYESY-Emulator-DB-Generator/1.0')
        with urllib.request.urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode('utf-8'))
    except (urllib.error.URLError, json.JSONDecodeError) as e:
        print(f"Error fetching {url}: {e}")
        return None


def fetch_content(url: str) -> Optional[bytes]:
    """Fetch raw content from URL."""
    try:
        req = urllib.request.Request(url)
        req.add_header('User-Agent', 'EYESY-Emulator-DB-Generator/1.0')
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.read()
    except urllib.error.URLError as e:
        print(f"Error fetching {url}: {e}")
        return None


def compute_hash(content: bytes) -> str:
    """Compute SHA256 hash of content."""
    return hashlib.sha256(content).hexdigest()


def is_mode_folder(item: dict) -> bool:
    """Check if a GitHub API item is a mode folder."""
    if item.get('type') != 'dir':
        return False
    name = item.get('name', '')
    # C&G modes typically start with S -, T -, or U -
    # Match both 'S - ' and 'S- ' naming conventions (C&G repo has inconsistencies)
    return name.startswith(('S -', 'T -', 'U -', 'S- ', 'T- ', 'U- '))


def detect_os_version(content: str) -> str:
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


def fetch_github_modes(os_version: str, progress_callback=None) -> List[dict]:
    """Fetch all modes for a given OS version from GitHub."""
    config = GITHUB_REPOS.get(os_version)
    if not config:
        return []

    modes = []

    # Fetch directory listing
    print(f"Fetching {os_version} mode list from C&G GitHub...")
    listing = fetch_json(config['api_url'])
    if not listing:
        return []

    # Filter to mode folders
    mode_folders = [item for item in listing if is_mode_folder(item)]
    total = len(mode_folders)
    print(f"  Found {total} {os_version} modes")

    for i, item in enumerate(mode_folders):
        name = item['name']
        if progress_callback:
            progress_callback(os_version, name, i + 1, total)
        else:
            print(f"  [{i+1}/{total}] {name}")

        # Fetch main.py content
        main_py_url = f"{config['raw_url']}/{urllib.request.quote(name)}/main.py"
        content = fetch_content(main_py_url)

        if content:
            content_hash = compute_hash(content)
            modes.append({
                'name': name,
                'source': 'cg-github',
                'source_id': name,
                'os_version': os_version,
                'content_hash': content_hash,
                'registered_at': datetime.now().isoformat()
            })
        else:
            print(f"    Warning: Could not fetch main.py for {name}")

        # Rate limiting - be nice to GitHub
        time.sleep(0.1)

    return modes


def fetch_patchstorage_patches(platform_id: int) -> List[dict]:
    """Fetch all patches for a platform from Patchstorage."""
    all_patches = []
    page = 1
    per_page = 50

    while True:
        # Build URL with PHP-style array parameters
        url = (
            f"{PATCHSTORAGE_API}/patches?"
            f"platforms[]={platform_id}&"
            f"states[]=151&"  # Ready state only (not WIP)
            f"per_page={per_page}&"
            f"page={page}"
        )

        data = fetch_json(url)
        if not data or not isinstance(data, list):
            break

        all_patches.extend(data)

        if len(data) < per_page:
            # No more pages
            break

        page += 1
        time.sleep(0.1)  # Rate limit

    return all_patches


def fetch_patchstorage_main_py(patch_id: int, patch_title: str) -> Optional[tuple]:
    """Fetch main.py content from a Patchstorage patch.

    Returns:
        Tuple of (content_bytes, os_version) or None on error.
    """
    try:
        # Get patch details to find download URL
        url = f"{PATCHSTORAGE_API}/patches/{patch_id}"
        patch_data = fetch_json(url)
        if not patch_data:
            return None

        files = patch_data.get('files', [])
        if not files:
            return None

        file_url = files[0].get('url', '')
        if not file_url:
            return None

        # Download the ZIP file
        req = urllib.request.Request(file_url)
        req.add_header('User-Agent', 'EYESY-Emulator-DB-Generator/1.0')

        with urllib.request.urlopen(req, timeout=60) as response:
            zip_data = response.read()

        # Extract main.py from ZIP
        with zipfile.ZipFile(io.BytesIO(zip_data), 'r') as zf:
            # Find main.py in the archive
            main_py_path = None
            for name in zf.namelist():
                if name.endswith('main.py') and not name.startswith('__MACOSX'):
                    main_py_path = name
                    break

            if not main_py_path:
                return None

            content = zf.read(main_py_path)

        # Detect OS version from content
        content_str = content.decode('utf-8', errors='ignore')
        os_version = detect_os_version(content_str)

        return (content, os_version)

    except Exception as e:
        print(f"    Warning: Could not fetch {patch_title}: {e}")
        return None


def fetch_patchstorage_modes() -> List[dict]:
    """Fetch all modes from Patchstorage."""
    modes = []

    for platform_name, platform_id in PATCHSTORAGE_PLATFORMS.items():
        print(f"Fetching {platform_name} patches from Patchstorage...")

        # Fetch all patches for this platform
        patches = fetch_patchstorage_patches(platform_id)
        if not patches:
            print(f"  No patches found or failed to fetch")
            continue

        print(f"  Found {len(patches)} patches")

        for i, patch in enumerate(patches):
            patch_id = patch.get('id')
            patch_title = patch.get('title', f'Patch {patch_id}')

            print(f"  [{i+1}/{len(patches)}] {patch_title}")

            # Get main.py content and detect OS version
            result = fetch_patchstorage_main_py(patch_id, patch_title)
            if result is None:
                continue

            content, os_version = result
            content_hash = compute_hash(content)

            modes.append({
                'name': patch_title,
                'source': 'patchstorage',
                'source_id': str(patch_id),
                'os_version': os_version,
                'content_hash': content_hash,
                'registered_at': datetime.now().isoformat()
            })

            # Rate limit - be nice to Patchstorage
            time.sleep(0.2)

    return modes


def generate_database(include_github: bool = True, include_patchstorage: bool = True) -> dict:
    """Generate the complete official modes database."""
    all_modes = []
    sources = {}

    if include_github:
        for os_version in ['v2', 'v3']:
            modes = fetch_github_modes(os_version)
            all_modes.extend(modes)
        sources['cg-github-v2'] = 'https://github.com/critterandguitari/EYESY_Modes_Pygame'
        sources['cg-github-v3'] = 'https://github.com/critterandguitari/EYESY_Modes_OSv3'

    if include_patchstorage:
        modes = fetch_patchstorage_modes()
        all_modes.extend(modes)
        sources['patchstorage-etc'] = 'https://patchstorage.com/platform/etc/'
        sources['patchstorage-eyesy'] = 'https://patchstorage.com/platform/eyesy/'

    return {
        'version': 1,
        'generated_at': datetime.now().isoformat(),
        'sources': sources,
        'modes': all_modes
    }


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Generate official modes database')
    parser.add_argument('--github-only', action='store_true', help='Only fetch from GitHub')
    parser.add_argument('--patchstorage-only', action='store_true', help='Only fetch from Patchstorage')
    args = parser.parse_args()

    include_github = not args.patchstorage_only
    include_patchstorage = not args.github_only

    print("Generating official modes database...")
    print("=" * 50)

    database = generate_database(
        include_github=include_github,
        include_patchstorage=include_patchstorage
    )

    # Save to file
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, 'w', encoding='utf-8') as f:
        json.dump(database, f, indent=2)

    print("=" * 50)
    print(f"Generated database with {len(database['modes'])} modes")
    print(f"Saved to: {OUTPUT_PATH}")

    # Summary by source and version
    github_v2 = sum(1 for m in database['modes'] if m['source'] == 'cg-github' and m['os_version'] == 'v2')
    github_v3 = sum(1 for m in database['modes'] if m['source'] == 'cg-github' and m['os_version'] == 'v3')
    ps_v2 = sum(1 for m in database['modes'] if m['source'] == 'patchstorage' and m['os_version'] == 'v2')
    ps_v3 = sum(1 for m in database['modes'] if m['source'] == 'patchstorage' and m['os_version'] == 'v3')

    print("\nBreakdown:")
    if include_github:
        print(f"  C&G GitHub: {github_v2} v2 + {github_v3} v3 = {github_v2 + github_v3} modes")
    if include_patchstorage:
        print(f"  Patchstorage: {ps_v2} v2 + {ps_v3} v3 = {ps_v2 + ps_v3} modes")


if __name__ == '__main__':
    main()
