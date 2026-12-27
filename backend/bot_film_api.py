"""HTTP endpoints to make the whole film with the Telegram bot. The work is in backend/core/bot_film.py."""

from __future__ import annotations

import asyncio
import re
from typing import Any

from fastapi import APIRouter, HTTPException

from backend.config import CONFIG
from backend.core.bot_film import make_film
from backend.providers.telegram_bot import TelegramBotProvider


def build_bot_film_router(is_busy: Any) -> APIRouter:
    """`is_busy` returns the project that staged production is working on, or None."""
    router = APIRouter(prefix="/api/v1/bot-film")
    # The bot takes one order at a time, so one film at a time.
    job: dict[str, Any] = {"project": None, "task": None, "log": [], "error": ""}

    def running() -> bool:
        return job["task"] is not None and not job["task"].done()

    def bible(project_id: str) -> Any:
        if not re.fullmatch(r"[\w-]+", project_id) or not (CONFIG.workspace_root / project_id / "episode_bible.json").is_file():
            raise HTTPException(status_code=404, detail="Phim này chưa có kịch bản")
        return CONFIG.workspace_root / project_id

    def state(project_id: str) -> dict[str, Any]:
        folder = bible(project_id)
        film = folder / "exports" / f"{project_id}.mp4"
        mine = job["project"] == project_id
        return {
            "ready": bool(TelegramBotProvider().key),
            "running": mine and running(),
            "busy_with": job["project"] if running() and not mine else None,
            "log": job["log"][-6:] if mine else [],
            "error": job["error"] if mine else "",
            "film_url": f"/media/{project_id}/exports/{film.name}?v={int(film.stat().st_mtime)}" if film.is_file() else None,
        }

    async def work(project_id: str) -> None:
        try:
            errors = await make_film(project_id, job["log"].append)
            job["error"] = "; ".join(errors)
        except asyncio.CancelledError:
            job["error"] = "Đã dừng. Bấm lại để làm tiếp phần còn thiếu."
            raise
        except Exception as exc:
            job["error"] = str(exc) or type(exc).__name__

    @router.get("/{project_id}")
    async def show(project_id: str) -> dict[str, Any]:
        return state(project_id)

    @router.post("/{project_id}")
    async def start(project_id: str) -> dict[str, Any]:
        bible(project_id)
        if not TelegramBotProvider().key:
            raise HTTPException(status_code=409, detail="Chưa đăng nhập Telegram cho bot")
        if running():
            raise HTTPException(status_code=409, detail=f"Bot đang làm phim {job['project']}, đợi xong đã")
        if is_busy() == project_id:
            raise HTTPException(status_code=409, detail="Phim đang chạy một chặng, đợi xong đã")
        job.update(project=project_id, log=[], error="")
        job["task"] = asyncio.create_task(work(project_id))
        return state(project_id)

    @router.post("/{project_id}/stop")
    async def stop(project_id: str) -> dict[str, Any]:
        if job["project"] == project_id and running():
            job["task"].cancel()
            await asyncio.gather(job["task"], return_exceptions=True)
        return state(project_id)

    return router