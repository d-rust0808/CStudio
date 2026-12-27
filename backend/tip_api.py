"""HTTP endpoints for the channel's episodes. The work is in backend/core/tip_film.py, run as its own program so it can be stopped."""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.config import CONFIG
from backend.core.tip_check import check, create, episode_name, footage, takes
from backend.providers.telegram_bot import TelegramBotProvider

ROOT = Path(__file__).resolve().parents[1]


class NewEpisode(BaseModel):
    country: str = Field(min_length=2, max_length=40)
    topic: str = Field(min_length=3, max_length=120)


def build_tip_router() -> APIRouter:
    router = APIRouter(prefix="/api/v1/tips")
    # The bot takes one order at a time, so one job at a time.
    job: dict[str, Any] = {"project": None, "step": "", "task": None, "process": None, "log": [], "error": ""}

    def running() -> bool:
        return job["task"] is not None and not job["task"].done()

    def folder_of(project_id: str) -> Path:
        folder = CONFIG.workspace_root / project_id
        if not re.fullmatch(r"[\w-]+", project_id) or not (folder / "tips.json").is_file():
            raise HTTPException(status_code=404, detail="Không có tập này")
        return folder

    def media(file: Path) -> str | None:
        if not file.is_file():
            return None
        return f"/media/{file.relative_to(CONFIG.workspace_root).as_posix()}?v={int(file.stat().st_mtime)}"

    def summary(folder: Path, episode: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": folder.name,
            "title": episode.get("title", folder.name),
            "country": episode.get("country", ""),
            "topic": episode.get("topic", ""),
            "film_url": media(folder / "exports" / f"{folder.name}.mp4"),
            "running": running() and job["project"] == folder.name,
        }

    def detail(project_id: str) -> dict[str, Any]:
        folder = folder_of(project_id)
        episode = json.loads((folder / "tips.json").read_text(encoding="utf-8"))
        errors, advice = check(folder, episode)
        mine = job["project"] == project_id
        pictures = {tip["id"]: [folder / "frames" / f"{t['id']}.png" for t in takes(tip)] for tip in episode["tips"]}
        # A passage shows the first clip it has; it may borrow the clip of another one.
        clips = {
            tip["id"]: [footage(folder, name) for name in dict.fromkeys(s[0] for s in tip.get("shots", []))]
            or [footage(folder, t["id"]) for t in takes(tip) or [tip]]
            for tip in episode["tips"]
        }
        about = folder / "exports" / f"{project_id}.mo_ta.txt"
        return {
            **summary(folder, episode),
            "errors": errors,
            "advice": advice,
            "sources": episode.get("sources", []),
            "about": about.read_text(encoding="utf-8") if about.is_file() else "",
            "folder": str(folder.resolve()),
            "bot_ready": bool(TelegramBotProvider().key),
            "busy_with": job["project"] if running() and not mine else None,
            "step": job["step"] if mine else "",
            "log": job["log"][-6:] if mine else [],
            "error": job["error"] if mine else "",
            "tips": [
                {
                    "id": tip["id"],
                    "narration": tip["narration"],
                    "narration_vi": tip.get("narration_vi", ""),
                    "frame_url": next((media(p) for p in pictures[tip["id"]] if p.is_file()), None),
                    "clip_url": next((media(p) for p in clips[tip["id"]] if p.is_file()), None),
                    "needs_clip": bool(takes(tip)),
                    "missing": [t["id"] for t in takes(tip) if not footage(folder, t["id"]).is_file()],
                }
                for tip in episode["tips"]
            ],
        }

    async def work(project_id: str, step: str) -> None:
        try:
            process = job["process"] = await asyncio.create_subprocess_exec(
                sys.executable, "-u", "-m", "backend.core.tip_film", project_id, step,
                cwd=ROOT, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            )  # fmt: skip
            async for line in process.stdout:  # type: ignore[union-attr]
                job["log"].append(line.decode("utf-8", "replace").strip())
            if await process.wait() and not job["error"]:
                failed = [line.split("LỖI ", 1)[1] for line in job["log"] if "LỖI " in line]
                job["error"] = "; ".join(failed) or (job["log"] or ["lệnh bị lỗi"])[-1]
        except Exception as exc:
            job["error"] = str(exc) or type(exc).__name__

    @router.get("")
    async def episodes() -> dict[str, Any]:
        found = sorted(CONFIG.workspace_root.glob("*/tips.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        return {"episodes": [summary(p.parent, json.loads(p.read_text(encoding="utf-8"))) for p in found]}

    @router.post("")
    async def new(order: NewEpisode) -> dict[str, Any]:
        try:
            name = episode_name(order.country, order.topic)
            create(name, order.country.strip(), order.topic.strip())
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return detail(name)

    @router.get("/{project_id}")
    async def show(project_id: str) -> dict[str, Any]:
        return detail(project_id)

    @router.post("/{project_id}/stop")
    async def stop(project_id: str) -> dict[str, Any]:
        if job["project"] == project_id and running() and job["process"]:
            job["error"] = "Đã dừng. Bấm lại để làm tiếp phần còn thiếu."
            job["process"].kill()
            await job["task"]
        return detail(project_id)

    @router.post("/{project_id}/{step}")
    async def start(project_id: str, step: Literal["frames", "clips", "cut"]) -> dict[str, Any]:
        state = detail(project_id)
        if running():
            raise HTTPException(status_code=409, detail=f"Đang làm tập {job['project']}, đợi xong đã")
        if state["errors"]:
            raise HTTPException(status_code=409, detail="; ".join(state["errors"]))
        if step != "cut" and not state["bot_ready"]:
            raise HTTPException(status_code=409, detail="Chưa đăng nhập Telegram cho bot")
        if step == "cut" and (missing := [name for t in state["tips"] for name in t["missing"]]):
            raise HTTPException(status_code=409, detail=f"Chưa quay xong: {', '.join(missing)}")
        job.update(project=project_id, step=step, process=None, log=[], error="")
        job["task"] = asyncio.create_task(work(project_id, step))
        return detail(project_id)

    return router