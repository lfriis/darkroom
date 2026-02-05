import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import Iterable, List, Tuple

from .config import get_config


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".raf", ".heic", ".tif", ".tiff"}


def _is_image(path: Path) -> bool:
    return path.suffix.lower() in IMAGE_EXTENSIONS and path.is_file()


def list_inbox_files() -> List[Path]:
    """
    Recursively list all media files under the inbox directory.
    """
    cfg = get_config()
    inbox = cfg.inbox_dir
    if not inbox.exists():
        return []

    return [
        p
        for p in inbox.rglob("*")
        if _is_image(p)
    ]


def relative_to_inbox(path: Path) -> Path:
    """
    Compute the path of `path` relative to the inbox root.
    """
    cfg = get_config()
    return path.relative_to(cfg.inbox_dir)


def organise_inbox_by_date() -> Tuple[int, int]:
    """
    Move files in the inbox into date-based subfolders, using file mtime.

    Returns:
        (moved, skipped)
    """
    files = list_inbox_files()
    if not files:
        return 0, 0

    cfg = get_config()
    moved = 0
    skipped = 0

    for path in files:
        rel = relative_to_inbox(path)

        # If the file is already in a YYYY/MM/DD structure, leave it.
        parts = rel.parts
        if len(parts) >= 3 and all(part.isdigit() for part in parts[:3]):
            skipped += 1
            continue

        try:
            mtime = datetime.fromtimestamp(path.stat().st_mtime)
        except OSError:
            skipped += 1
            continue

        year = f"{mtime.year:04d}"
        month = f"{mtime.month:02d}"
        day = f"{mtime.day:02d}"

        dest_dir = cfg.inbox_dir / year / month / day
        dest_dir.mkdir(parents=True, exist_ok=True)

        dest_path = dest_dir / path.name

        # Avoid overwriting; if the destination exists with the same size,
        # treat as duplicate and remove the source. If size differs, suffix.
        if dest_path.exists():
            try:
                if dest_path.stat().st_size == path.stat().st_size:
                    path.unlink()
                    skipped += 1
                    continue
            except OSError:
                # Fall back to suffix behaviour.
                pass

            stem = dest_path.stem
            suffix = dest_path.suffix
            counter = 2
            while True:
                candidate = dest_dir / f"{stem}_{counter}{suffix}"
                if not candidate.exists():
                    dest_path = candidate
                    break
                counter += 1

        path.replace(dest_path)
        moved += 1

    return moved, skipped


def inbox_activity_summary() -> Tuple[int, datetime | None, int, int]:
    """
    Compute a lightweight summary of recent camera activity based on the inbox:

    Returns:
        (inbox_count, last_received_at, received_last_hour, received_last_24h)
    """
    files = list_inbox_files()
    inbox_count = len(files)
    if inbox_count == 0:
        return 0, None, 0, 0

    now = datetime.utcnow()
    last_received: datetime | None = None
    last_hour_count = 0
    last_day_count = 0

    for path in files:
        try:
            mtime = datetime.utcfromtimestamp(path.stat().st_mtime)
        except OSError:
            continue

        if last_received is None or mtime > last_received:
            last_received = mtime

        if now - mtime <= timedelta(hours=1):
            last_hour_count += 1
        if now - mtime <= timedelta(days=1):
            last_day_count += 1

    return inbox_count, last_received, last_hour_count, last_day_count


