import logging
import shutil
from pathlib import Path
from typing import Tuple

from .config import get_config
from . import inbox as inbox_mod
from . import state as state_mod


logger = logging.getLogger("darkroom.sync")


class SyncResult:
    def __init__(
        self,
        total_inbox_files: int,
        synced: int,
        skipped_duplicates: int,
        errors: int,
    ) -> None:
        self.total_inbox_files = total_inbox_files
        self.synced = synced
        self.skipped_duplicates = skipped_duplicates
        self.errors = errors


def _ensure_parent(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def _safe_copy(src: Path, dest: Path) -> None:
    """
    Copy src → dest atomically: write to a temp file, then rename.
    """
    _ensure_parent(dest)
    tmp_dest = dest.with_suffix(dest.suffix + ".tmp")
    shutil.copy2(src, tmp_dest)
    tmp_dest.replace(dest)


def _compute_dest_path(inbox_file: Path, icloud_root: Path) -> Path:
    """
    Compute destination path under the iCloud root, mirroring the
    relative path inside the inbox.
    """
    rel = inbox_mod.relative_to_inbox(inbox_file)
    return icloud_root / rel


def sync_once() -> SyncResult:
    """
    Perform a single sync run from inbox → iCloud.
    """
    cfg = get_config()
    files = inbox_mod.list_inbox_files()
    total = len(files)

    if total == 0:
        logger.info("No files found in inbox %s", cfg.inbox_dir)
        return SyncResult(total, 0, 0, 0)

    if not cfg.icloud_dir.exists():
        logger.warning("iCloud destination directory does not exist: %s", cfg.icloud_dir)

    state = state_mod.load_state()
    synced = 0
    skipped_duplicates = 0
    errors = 0

    for src in files:
        try:
            rel_path = str(inbox_mod.relative_to_inbox(src))
            size = src.stat().st_size
        except OSError:
            logger.exception("Failed to stat inbox file %s", src)
            errors += 1
            continue

        # Check state for already-synced files.
        if state_mod.is_already_synced(state, rel_path, size):
            logger.info("Skipping already-synced file %s", rel_path)
            try:
                src.unlink()
            except OSError:
                logger.exception("Failed to delete already-synced inbox file %s", src)
                errors += 1
            else:
                skipped_duplicates += 1
            continue

        dest = _compute_dest_path(src, cfg.icloud_dir)

        # If destination exists and size matches, treat as duplicate.
        if dest.exists():
            try:
                if dest.stat().st_size == size:
                    logger.info(
                        "Destination already has file with same size, treating as duplicate: %s",
                        dest,
                    )
                    try:
                        src.unlink()
                    except OSError:
                        logger.exception("Failed to delete duplicate inbox file %s", src)
                        errors += 1
                    else:
                        skipped_duplicates += 1
                    # Record it in state for future runs.
                    state_mod.record_synced_file(
                        state,
                        relative_path=rel_path,
                        size=size,
                        dest_relative_path=str(dest.relative_to(cfg.icloud_dir)),
                    )
                    continue
            except OSError:
                logger.exception("Failed to stat destination %s", dest)
                errors += 1
                continue

            # Name collision but different size → suffix destination.
            stem = dest.stem
            suffix = dest.suffix
            counter = 2
            while True:
                candidate = dest.parent / f"{stem}_{counter}{suffix}"
                if not candidate.exists():
                    dest = candidate
                    break
                counter += 1

        # Copy and then delete source.
        try:
            _safe_copy(src, dest)
            src.unlink()
        except OSError:
            logger.exception("Failed to sync file %s -> %s", src, dest)
            errors += 1
            continue

        synced += 1
        state_mod.record_synced_file(
            state,
            relative_path=rel_path,
            size=size,
            dest_relative_path=str(dest.relative_to(cfg.icloud_dir)),
        )

    state_mod.update_last_sync(
        state,
        total_inbox_files=total,
        synced=synced,
        skipped_duplicates=skipped_duplicates,
        errors=errors,
    )
    state_mod.save_state(state)

    logger.info(
        "Sync finished: total=%d synced=%d skipped_duplicates=%d errors=%d",
        total,
        synced,
        skipped_duplicates,
        errors,
    )

    return SyncResult(total, synced, skipped_duplicates, errors)

