"""HTTP endpoints for the AI director, shared assets, reference videos, audio stories, packing and providers."""

from __future__ import annotations

import asyncio
import re
import shutil
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from pydantic import BaseModel, Field

from backend.config import CONFIG
from backend.core.asset_library import LibraryError, save_character, save_style
from backend.core.audio_story import AudioStories, AudioStoryError
from backend.core.director_chat import DirectorChat
from backend.core.packaging import PackError, pack, unpack
from backend.core.production_stages import StageError, StageRunner
from backend.core.reference_breakdown import Angle, Movement, ReferenceError_, ReferenceStore, Size
from backend.nle_editor.nvenc_renderer import NvencMasterRenderer
from backend.providers.router import VideoRouter

_VIDEO = {".mp4", ".mov", ".mkv", ".webm"}
_AUDIO = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"}
_EXPECTED = (StageError, LibraryError, AudioStoryError, PackError, ReferenceError_)


class _Route(APIRoute):
    """Errors meant for the user become a 409 with their message."""

    def get_route_handler(self):  # type: ignore[no-untyped-def]
        handler = super().get_route_handler()

        async def guarded(request: Request) -> Any:
            try:
                return await handler(request)
            except _EXPECTED as exc:
                return JSONResponse(status_code=409, content={"detail": str(exc)})

        return guarded


class DirectiveRequest(BaseModel):
    project_id: str
    directive: str = Field(..., min_length=3, max_length=4000)
    operation_id: str | None = None


class ProjectRequest(BaseModel):
    project_id: str


class SaveAssetRequest(BaseModel):
    project_id: str
    kind: Literal["character", "style"]
    character_id: str = ""
    name: str = Field(default="", max_length=80)


class PackRequest(BaseModel):
    project_id: str
    with_takes: bool = True


class ReferenceShotRequest(BaseModel):
    size: Size | None = None
    angle: Angle | None = None
    movement: Movement | None = None
    beat: str | None = Field(default=None, max_length=200)


def _suffix(upload: UploadFile, allowed: set[str]) -> str:
    suffix = Path(upload.filename or "").suffix.lower()
    if suffix not in allowed:
        raise HTTPException(status_code=415, detail=f"Chỉ nhận file {', '.join(sorted(allowed))}")
    return suffix


async def _store_upload(upload: UploadFile, target: Path) -> None:
    def copy() -> None:
        with target.open("wb") as out:
            shutil.copyfileobj(upload.file, out, 1024 * 1024)

    await asyncio.to_thread(copy)


def build_tools_router(runner: StageRunner, renderer: NvencMasterRenderer) -> APIRouter:
    router = APIRouter(prefix="/api/v1", route_class=_Route)
    root = CONFIG.workspace_root
    store = runner.store
    director = DirectorChat(runner, store)
    references = ReferenceStore(root)
    stories = AudioStories(root, renderer)
    providers = VideoRouter(store)

    # ---- AI director ------------------------------------------------------------------------

    @router.get("/director/{project_id}")
    async def director_view(project_id: str) -> dict[str, Any]:
        return await asyncio.to_thread(director.operations, project_id)

    @router.post("/director/send")
    async def director_send(req: DirectiveRequest) -> dict[str, Any]:
        return director.send(req.project_id, req.directive, req.operation_id)

    @router.post("/director/steer")
    async def director_steer(req: DirectiveRequest) -> dict[str, Any]:
        return director.steer(req.project_id, req.directive, req.operation_id)

    @router.post("/director/cancel")
    async def director_cancel(req: ProjectRequest) -> dict[str, Any]:
        director.cancel(req.project_id)
        return {"ok": True}

    @router.post("/director/resume/{operation_id}")
    async def director_resume(operation_id: str, req: ProjectRequest) -> dict[str, Any]:
        return director.resume(req.project_id, operation_id)

    # ---- shared characters and styles -------------------------------------------------------

    @router.get("/library")
    async def library() -> dict[str, Any]:
        return {
            "assets": [{**a, "images": [f"/media/{i}" for i in a["images"]]} for a in store.assets()],
        }

    @router.post("/library")
    async def library_save(req: SaveAssetRequest) -> dict[str, Any]:
        project = runner.load(req.project_id)
        if req.kind == "character":
            return {"id": save_character(store, root, project, req.character_id)}
        return {"id": save_style(store, project, req.name)}

    @router.delete("/library/{asset_id}")
    async def library_delete(asset_id: int) -> dict[str, Any]:
        store.delete_asset(asset_id)
        return {"ok": True}

    # ---- reference videos -------------------------------------------------------------------

    @router.get("/references")
    async def reference_list() -> dict[str, Any]:
        return {"references": await asyncio.to_thread(references.list)}

    @router.get("/references/{reference_id}")
    async def reference_view(reference_id: str) -> dict[str, Any]:
        data = references.load(reference_id)
        shots = [{**s, "image_url": f"/media/_references/{reference_id}/{s['image']}"} for s in data["shots"]]
        return {**data, "shots": shots}

    @router.post("/references")
    async def reference_upload(file: UploadFile = File(...)) -> dict[str, Any]:
        suffix = _suffix(file, _VIDEO)
        reference_id, folder = references.new_folder()
        video = folder / f"source{suffix}"
        await _store_upload(file, video)
        return references.start(reference_id, Path(file.filename or "video").stem[:80], video)

    @router.patch("/references/{reference_id}/shots/{number}")
    async def reference_edit(reference_id: str, number: int, req: ReferenceShotRequest) -> dict[str, Any]:
        references.edit_shot(reference_id, number, req.model_dump(exclude_none=True))
        return {"ok": True}

    # ---- audio stories ----------------------------------------------------------------------

    def story_view(data: dict[str, Any]) -> dict[str, Any]:
        base = f"/media/_audio_stories/{data['id']}"
        video = root / data["video"] if data.get("video") else None
        return {
            **data,
            "audio_url": f"{base}/{data['audio']}",
            "video_url": f"/media/{data['video']}?v={video.stat().st_mtime_ns}" if video and video.is_file() else None,
            "slots": [{**s, "clip_url": f"/media/{s['clip']}"} for s in data.get("slots", [])],
        }

    @router.get("/audio-stories")
    async def story_list() -> dict[str, Any]:
        return {"stories": await asyncio.to_thread(stories.list)}

    @router.get("/audio-stories/{story_id}")
    async def story(story_id: str) -> dict[str, Any]:
        return story_view(stories.load(story_id))

    @router.post("/audio-stories")
    async def story_upload(file: UploadFile = File(...)) -> dict[str, Any]:
        suffix = _suffix(file, _AUDIO)
        story_id, folder = stories.new_folder()
        audio = folder / f"narration{suffix}"
        await _store_upload(file, audio)
        return story_view(stories.prepare(story_id, Path(file.filename or "audio").stem[:80], audio))

    @router.post("/audio-stories/{story_id}/slots/{number}/swap")
    async def story_swap(story_id: str, number: int) -> dict[str, Any]:
        return story_view(await asyncio.to_thread(stories.swap, story_id, number))

    @router.post("/audio-stories/{story_id}/render")
    async def story_render(story_id: str) -> dict[str, Any]:
        return story_view(stories.render(story_id))

    # ---- packing and providers --------------------------------------------------------------

    @router.post("/packs")
    async def pack_project(req: PackRequest) -> dict[str, Any]:
        if not re.fullmatch(r"[\w\-]+", req.project_id):
            raise PackError("Mã tập không hợp lệ")
        async with runner.exclusive(f"đóng gói {req.project_id}"):
            archive = await asyncio.to_thread(pack, root, req.project_id, req.with_takes)
        return {
            "path": str(archive),
            "url": f"/media/{archive.relative_to(root).as_posix()}",
            "size_mb": round(archive.stat().st_size / 1_048_576, 1),
        }

    @router.post("/packs/unpack")
    async def unpack_project(file: UploadFile = File(...)) -> dict[str, Any]:
        _suffix(file, {".zip"})
        folder = root / "_packs"
        folder.mkdir(parents=True, exist_ok=True)
        archive = folder / "_incoming.zip"
        async with runner.exclusive("mở gói dự án"):
            try:
                await _store_upload(file, archive)
                return {"project_id": await asyncio.to_thread(unpack, root, archive)}
            finally:
                archive.unlink(missing_ok=True)

    @router.get("/providers")
    async def provider_status() -> dict[str, Any]:
        return providers.status()

    return router