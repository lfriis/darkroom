from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from .config import get_config
from . import inbox as inbox_mod
from . import state as state_mod
from . import sync as sync_mod


def create_app() -> FastAPI:
    """
    Create the FastAPI application that exposes:
    - A styled web UI inspired by torbox.app for triggering commands.
    - JSON endpoints for status and sync operations.
    """
    app = FastAPI(title="Darkroom")

    base_dir = Path(__file__).resolve().parent
    templates = Jinja2Templates(directory=str(base_dir / "templates"))

    static_dir = base_dir / "static"
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request) -> HTMLResponse:
        cfg = get_config()
        state = state_mod.load_state()
        (
            last_total,
            last_synced,
            last_skipped,
            last_errors,
            finished_at,
        ) = state_mod.summarise_last_sync(state)

        (
            inbox_count,
            last_received,
            last_hour,
            last_day,
        ) = inbox_mod.inbox_activity_summary()

        # Derive a human-ish connection status string.
        now = datetime.utcnow()
        if last_received is None:
            camera_status = "WAITING FOR FUJIFILM X100V · no photos received yet"
        else:
            delta = now - last_received
            if delta <= timedelta(minutes=5):
                camera_status = (
                    "CONNECTED TO FUJIFILM X100V · recent photos received"
                )
            elif delta <= timedelta(hours=24):
                camera_status = (
                    "FUJIFILM X100V IDLE · last photo at "
                    f"{last_received.isoformat()}Z"
                )
            else:
                camera_status = (
                    "WAITING FOR FUJIFILM X100V · last photo at "
                    f"{last_received.isoformat()}Z"
                )

        context = {
            "request": request,
            "inbox_count": inbox_count,
            "icloud_dir": str(cfg.icloud_dir),
            "last_total": last_total,
            "last_synced": last_synced,
            "last_skipped": last_skipped,
            "last_errors": last_errors,
            "last_finished_at": finished_at,
            "camera_last_received": last_received.isoformat() + "Z"
            if last_received
            else None,
            "camera_received_last_hour": last_hour,
            "camera_received_last_day": last_day,
            "camera_status_text": camera_status,
        }
        return templates.TemplateResponse("index.html", context)

    @app.get("/api/status")
    async def api_status() -> JSONResponse:
        cfg = get_config()
        state = state_mod.load_state()
        (
            last_total,
            last_synced,
            last_skipped,
            last_errors,
            finished_at,
        ) = state_mod.summarise_last_sync(state)

        (
            inbox_count,
            last_received,
            last_hour,
            last_day,
        ) = inbox_mod.inbox_activity_summary()

        now = datetime.utcnow()
        if last_received is None:
            camera_status = "WAITING FOR FUJIFILM X100V · no photos received yet"
        else:
            delta = now - last_received
            if delta <= timedelta(minutes=5):
                camera_status = (
                    "CONNECTED TO FUJIFILM X100V · recent photos received"
                )
            elif delta <= timedelta(hours=24):
                camera_status = (
                    "FUJIFILM X100V IDLE · last photo at "
                    f"{last_received.isoformat()}Z"
                )
            else:
                camera_status = (
                    "WAITING FOR FUJIFILM X100V · last photo at "
                    f"{last_received.isoformat()}Z"
                )

        return JSONResponse(
            {
                "inbox_count": inbox_count,
                "icloud_dir": str(cfg.icloud_dir),
                "icloud_exists": cfg.icloud_dir.exists(),
                "camera_activity": {
                    "last_received_at": last_received.isoformat() + "Z"
                    if last_received
                    else None,
                    "received_last_hour": last_hour,
                    "received_last_24h": last_day,
                    "status_text": camera_status,
                },
                "last_sync": {
                    "total_inbox_files": last_total,
                    "synced": last_synced,
                    "skipped_duplicates": last_skipped,
                    "errors": last_errors,
                    "finished_at": finished_at,
                },
            }
        )

    @app.post("/api/organize")
    async def api_organize() -> JSONResponse:
        moved, skipped = inbox_mod.organise_inbox_by_date()
        return JSONResponse(
            {
                "moved": moved,
                "skipped": skipped,
            }
        )

    @app.post("/api/sync")
    async def api_sync() -> JSONResponse:
        result = sync_mod.sync_once()
        return JSONResponse(
            {
                "total_inbox_files": result.total_inbox_files,
                "synced": result.synced,
                "skipped_duplicates": result.skipped_duplicates,
                "errors": result.errors,
            }
        )

    @app.post("/api/all")
    async def api_all() -> JSONResponse:
        moved, skipped = inbox_mod.organise_inbox_by_date()
        result = sync_mod.sync_once()
        return JSONResponse(
            {
                "organize": {
                    "moved": moved,
                    "skipped": skipped,
                },
                "sync": {
                    "total_inbox_files": result.total_inbox_files,
                    "synced": result.synced,
                    "skipped_duplicates": result.skipped_duplicates,
                    "errors": result.errors,
                },
            }
        )

    return app


app = create_app()

