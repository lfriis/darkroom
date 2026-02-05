import json
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional, Tuple

from .config import get_config


STATE_FILE_NAME = "state.json"


@dataclass
class SyncedFileRecord:
    """Represents one file that has been successfully synced to iCloud."""

    relative_path: str
    size: int
    dest_relative_path: str
    last_synced_at: str  # ISO timestamp


@dataclass
class SyncStats:
    """High-level stats for the last sync run."""

    total_inbox_files: int = 0
    synced: int = 0
    skipped_duplicates: int = 0
    errors: int = 0
    finished_at: Optional[str] = None


@dataclass
class StateModel:
    """In-memory representation of the Darkroom state file."""

    version: int
    files: Dict[str, SyncedFileRecord]  # key = relative_path
    last_sync: SyncStats


def _state_path() -> Path:
    cfg = get_config()
    return cfg.state_dir / STATE_FILE_NAME


def load_state() -> StateModel:
    path = _state_path()
    if not path.exists():
        return StateModel(version=1, files={}, last_sync=SyncStats())

    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        # If the file is corrupted, start fresh but keep a backup.
        backup = path.with_suffix(".bak")
        path.rename(backup)
        return StateModel(version=1, files={}, last_sync=SyncStats())

    files: Dict[str, SyncedFileRecord] = {}
    for rel, rec in data.get("files", {}).items():
        files[rel] = SyncedFileRecord(
            relative_path=rel,
            size=rec.get("size", 0),
            dest_relative_path=rec.get("dest_relative_path", rel),
            last_synced_at=rec.get("last_synced_at", ""),
        )

    last_sync_data = data.get("last_sync", {}) or {}
    last_sync = SyncStats(
        total_inbox_files=last_sync_data.get("total_inbox_files", 0),
        synced=last_sync_data.get("synced", 0),
        skipped_duplicates=last_sync_data.get("skipped_duplicates", 0),
        errors=last_sync_data.get("errors", 0),
        finished_at=last_sync_data.get("finished_at"),
    )

    return StateModel(
        version=int(data.get("version", 1)),
        files=files,
        last_sync=last_sync,
    )


def save_state(state: StateModel) -> None:
    path = _state_path()
    tmp_path = path.with_suffix(".tmp")

    serialised = {
        "version": state.version,
        "files": {
            rel: asdict(rec) for rel, rec in state.files.items()
        },
        "last_sync": asdict(state.last_sync),
    }

    tmp_path.write_text(json.dumps(serialised, indent=2, sort_keys=True))
    tmp_path.replace(path)


def is_already_synced(
    state: StateModel, relative_path: str, size: int
) -> bool:
    """
    Return True if the file at `relative_path` with `size` bytes
    has already been recorded as synced.
    """
    rec = state.files.get(relative_path)
    return rec is not None and rec.size == size


def record_synced_file(
    state: StateModel,
    relative_path: str,
    size: int,
    dest_relative_path: Optional[str] = None,
) -> None:
    """
    Add or update a file record in the state.
    """
    if dest_relative_path is None:
        dest_relative_path = relative_path

    state.files[relative_path] = SyncedFileRecord(
        relative_path=relative_path,
        size=size,
        dest_relative_path=dest_relative_path,
        last_synced_at=datetime.utcnow().isoformat() + "Z",
    )


def update_last_sync(
    state: StateModel,
    *,
    total_inbox_files: int,
    synced: int,
    skipped_duplicates: int,
    errors: int,
) -> None:
    state.last_sync = SyncStats(
        total_inbox_files=total_inbox_files,
        synced=synced,
        skipped_duplicates=skipped_duplicates,
        errors=errors,
        finished_at=datetime.utcnow().isoformat() + "Z",
    )


def summarise_last_sync(state: StateModel) -> Tuple[int, int, int, int, Optional[str]]:
    """
    Convenience accessor for displaying last sync stats.
    """
    ls = state.last_sync
    return (
        ls.total_inbox_files,
        ls.synced,
        ls.skipped_duplicates,
        ls.errors,
        ls.finished_at,
    )

