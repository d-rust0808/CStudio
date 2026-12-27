"""HTTP endpoints for staged production. The rules live in backend/core/production_stages.py."""

from __future__ import annotations

import asyncio
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from backend.core.production_stages import RerenderKind, StageError, StageRunner
from backend.core.shot_takes import TakeError


class StartRequest(BaseModel):
    concept_prompt: str = Field(..., min_length=5)
    episode_title: str | None = None
    shot_count: int = Field(default=220, ge=1, le=320)
    preferred_profile_id: str | None = None
    group_shots: bool = False
    library_ids: list[int] = Field(default_factory=list, max_length=12)
    reference_id: str | None = None


class ApproveRequest(BaseModel):
    stage: Literal["script", "assets", "keyframes", "videos"]


class RerenderRequest(BaseModel):
    kind: RerenderKind
    ids: list[str] = Field(default_factory=list, max_length=320)


class SelectTakeRequest(BaseModel):
    shot_id: str
    take_id: str


class EditShotRequest(BaseModel):
    action: str | None = Field(default=None, max_length=600)
    dialogue: str | None = Field(default=None, max_length=400)
    dialogue_vi: str | None = Field(default=None, max_length=400)
    during: str | None = Field(default=None, max_length=300)
    end: str | None = Field(default=None, max_length=300)


def build_stage_router(runner: StageRunner) -> APIRouter:
    router = APIRouter(prefix="/api/v1/staged")

    def refuse(exc: Exception) -> HTTPException:
        return HTTPException(status_code=409, detail=str(exc))

    @router.post("")
    async def start(req: StartRequest) -> dict[str, Any]:
        try:
            return runner.start(req.model_dump())
        except StageError as exc:
            raise refuse(exc) from exc

    @router.get("/{project_id}")
    async def overview(project_id: str) -> dict[str, Any]:
        try:
            return await asyncio.to_thread(runner.overview, project_id)
        except StageError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/{project_id}/approve")
    async def approve(project_id: str, req: ApproveRequest) -> dict[str, Any]:
        try:
            return runner.approve(project_id, req.stage)
        except StageError as exc:
            raise refuse(exc) from exc

    @router.post("/{project_id}/resume")
    async def resume(project_id: str) -> dict[str, Any]:
        try:
            return runner.resume(project_id)
        except StageError as exc:
            raise refuse(exc) from exc

    @router.post("/{project_id}/stop")
    async def stop(project_id: str) -> dict[str, Any]:
        try:
            return await runner.stop(project_id)
        except StageError as exc:
            raise refuse(exc) from exc

    @router.post("/{project_id}/rerender")
    async def rerender(project_id: str, req: RerenderRequest) -> dict[str, Any]:
        try:
            return runner.rerender(project_id, req.kind, req.ids)
        except (StageError, TakeError) as exc:
            raise refuse(exc) from exc

    @router.post("/{project_id}/take")
    async def select_take(project_id: str, req: SelectTakeRequest) -> dict[str, Any]:
        try:
            return runner.select_take(project_id, req.shot_id, req.take_id)
        except (StageError, TakeError) as exc:
            raise refuse(exc) from exc

    @router.patch("/{project_id}/shots/{shot_id}")
    async def edit_shot(project_id: str, shot_id: str, req: EditShotRequest) -> dict[str, Any]:
        try:
            runner.edit_shot(project_id, shot_id, req.model_dump(exclude_none=True))
        except StageError as exc:
            raise refuse(exc) from exc
        return {"ok": True}

    @router.post("/{project_id}/undo")
    async def undo(project_id: str) -> dict[str, Any]:
        try:
            return {"shot_id": runner.undo_edit(project_id)}
        except StageError as exc:
            raise refuse(exc) from exc

    @router.post("/{project_id}/shots/{shot_id}/deep-check")
    async def deep_check(project_id: str, shot_id: str) -> dict[str, Any]:
        try:
            return await runner.deep_check(project_id, shot_id)
        except StageError as exc:
            raise refuse(exc) from exc

    @router.post("/{project_id}/shots/{shot_id}/extend-tail")
    async def extend_tail(project_id: str, shot_id: str) -> dict[str, Any]:
        try:
            return runner.extend_tail(project_id, shot_id)
        except (StageError, TakeError) as exc:
            raise refuse(exc) from exc

    return router
