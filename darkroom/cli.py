import logging
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

import click

from .config import get_config
from . import inbox as inbox_mod
from . import state as state_mod
from . import sync as sync_mod
from .web import app as fastapi_app  # noqa: F401 - imported for uvicorn


def setup_logging(verbosity: int = 0) -> None:
    cfg = get_config()
    cfg.log_dir.mkdir(parents=True, exist_ok=True)
    log_path = cfg.log_dir / "darkroom.log"

    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    # Console handler
    ch = logging.StreamHandler()
    ch.setLevel(logging.DEBUG if verbosity > 0 else logging.INFO)
    ch.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))

    # File handler (rotating)
    fh = RotatingFileHandler(
        log_path, maxBytes=5 * 1024 * 1024, backupCount=3, encoding="utf-8"
    )
    fh.setLevel(logging.INFO)
    fh.setFormatter(
        logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    )

    # Avoid duplicating handlers if called multiple times.
    if not root_logger.handlers:
        root_logger.addHandler(ch)
        root_logger.addHandler(fh)


@click.group()
@click.option(
    "-v",
    "--verbose",
    count=True,
    help="Increase verbosity (can be used multiple times).",
)
def cli(verbose: int) -> None:
    """
    Darkroom – wireless X100V -> Raspberry Pi -> iCloud pipeline.
    """
    setup_logging(verbosity=verbose)


@cli.command("status")
def status_cmd() -> None:
    """
    Show inbox size, iCloud path and last sync stats.
    """
    cfg = get_config()
    state = state_mod.load_state()
    inbox_files = inbox_mod.list_inbox_files()
    (
        last_total,
        last_synced,
        last_skipped,
        last_errors,
        finished_at,
    ) = state_mod.summarise_last_sync(state)

    icloud_exists = cfg.icloud_dir.exists()

    (
        inbox_count,
        last_received,
        last_hour,
        last_day,
    ) = inbox_mod.inbox_activity_summary()

    if last_received is None:
        camera_status = "WAITING FOR FUJIFILM X100V · no photos received yet"
    else:
        now = datetime.utcnow()  # type: ignore[name-defined]
        delta = now - last_received
        if delta <= timedelta(minutes=5):  # type: ignore[name-defined]
            camera_status = (
                "CONNECTED TO FUJIFILM X100V · recent photos received"
            )
        elif delta <= timedelta(hours=24):  # type: ignore[name-defined]
            camera_status = (
                f"FUJIFILM X100V IDLE · last photo at {last_received.isoformat()}Z"
            )
        else:
            camera_status = (
                f"WAITING FOR FUJIFILM X100V · last photo at {last_received.isoformat()}Z"
            )

    click.echo("Darkroom status")
    click.echo("----------------")
    click.echo(f"Inbox directory : {cfg.inbox_dir}")
    click.echo(f"Inbox files     : {inbox_count}")
    click.echo(f"iCloud dir      : {cfg.icloud_dir}")
    click.echo(f"iCloud reachable: {'yes' if icloud_exists else 'no'}")
    click.echo("")
    click.echo("Camera activity (inferred from inbox)")
    click.echo(f"  Status        : {camera_status}")
    click.echo(
        f"  Last received : {last_received.isoformat() + 'Z' if last_received else 'never'}"
    )
    click.echo(f"  Last hour     : {last_hour} file(s)")
    click.echo(f"  Last 24h      : {last_day} file(s)")
    click.echo("")
    click.echo("Last sync")
    click.echo(f"  Total inbox   : {last_total}")
    click.echo(f"  Synced        : {last_synced}")
    click.echo(f"  Duplicates    : {last_skipped}")
    click.echo(f"  Errors        : {last_errors}")
    click.echo(f"  Finished at   : {finished_at or 'never'}")


@cli.command("organize")
def organize_cmd() -> None:
    """
    Organize inbox into date-based subfolders (YYYY/MM/DD).
    """
    moved, skipped = inbox_mod.organise_inbox_by_date()
    click.echo(f"Organize complete. Moved={moved} Skipped={skipped}")


@cli.command("sync")
def sync_cmd() -> None:
    """
    Sync inbox → iCloud and clean up local copies.
    """
    result = sync_mod.sync_once()
    click.echo("Sync complete.")
    click.echo(f"  Total inbox   : {result.total_inbox_files}")
    click.echo(f"  Synced        : {result.synced}")
    click.echo(f"  Duplicates    : {result.skipped_duplicates}")
    click.echo(f"  Errors        : {result.errors}")


@cli.command("all")
def all_cmd() -> None:
    """
    Run organize + sync in one go.
    """
    moved, skipped = inbox_mod.organise_inbox_by_date()
    click.echo(f"Organize complete. Moved={moved} Skipped={skipped}")
    result = sync_mod.sync_once()
    click.echo("Sync complete.")
    click.echo(f"  Total inbox   : {result.total_inbox_files}")
    click.echo(f"  Synced        : {result.synced}")
    click.echo(f"  Duplicates    : {result.skipped_duplicates}")
    click.echo(f"  Errors        : {result.errors}")


@cli.command("serve")
@click.option(
    "--host",
    default="0.0.0.0",
    show_default=True,
    help="Host/interface to bind the web UI on.",
)
@click.option(
    "--port",
    default=8000,
    show_default=True,
    type=int,
    help="Port to serve the web UI on.",
)
def serve_cmd(host: str, port: int) -> None:
    """
    Run the Darkroom web UI (FastAPI) on the home network.
    """
    # Lazy import uvicorn to avoid it as a hard runtime dependency in scripts
    # that never use `serve`.
    import uvicorn

    # The FastAPI app is imported at module level as `fastapi_app`.
    uvicorn.run("darkroom.web:app", host=host, port=port, reload=False)


def main() -> None:
    cli(prog_name="darkroom")


if __name__ == "__main__":
    main()

