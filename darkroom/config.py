import os
from pathlib import Path


class DarkroomConfig:
    """
    Centralised configuration for paths and behaviour.

    Defaults follow the plan:
    - Base: ~/darkroom_data
    - Inbox: ~/darkroom_data/inbox
    - State: ~/darkroom_data/state
    - Logs: ~/darkroom_data/logs
    - iCloud: /mnt/icloud/FromX100V
    """

    def __init__(self) -> None:
        home = Path.home()

        base_dir = Path(
            os.environ.get("DARKROOM_BASE_DIR", home / "darkroom_data")
        ).expanduser()

        self.base_dir: Path = base_dir
        self.inbox_dir: Path = Path(
            os.environ.get("DARKROOM_INBOX_DIR", base_dir / "inbox")
        ).expanduser()
        self.state_dir: Path = Path(
            os.environ.get("DARKROOM_STATE_DIR", base_dir / "state")
        ).expanduser()
        self.log_dir: Path = Path(
            os.environ.get("DARKROOM_LOG_DIR", base_dir / "logs")
        ).expanduser()
        self.icloud_dir: Path = Path(
            os.environ.get("DARKROOM_ICLOUD_DIR", "/mnt/icloud/FromX100V")
        ).expanduser()

        # Ensure directories exist; higher-level code should handle errors, but
        # it's convenient to create these lazily here.
        for path in [self.inbox_dir, self.state_dir, self.log_dir]:
            path.mkdir(parents=True, exist_ok=True)


def get_config() -> DarkroomConfig:
    """Return a singleton-like config instance."""
    # A simple module-level cache is enough here.
    global _CONFIG  # type: ignore[reportGeneralTypeIssues]
    try:
        return _CONFIG  # type: ignore[name-defined, reportGeneralTypeIssues]
    except NameError:
        _CONFIG = DarkroomConfig()  # type: ignore[reportGeneralTypeIssues]
        return _CONFIG

