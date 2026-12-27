from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.config import CONFIG
from backend.core.agy_director import AutonomousDirectorOrchestrator
from backend.core.continuity_engine import ContinuityEngine
from backend.core.media_auditor import get_workspace_media_audit
from backend.core.packaging import fresh_proxy, request_proxy
from backend.core.production_stages import StageError, StageRunner
from backend.core.screenplay_fountain import (
    build_flowkit_production_pack,
    export_project_to_fountain,
    parse_fountain_to_episode_project,
)
from backend.bot_film_api import build_bot_film_router
from backend.stage_api import build_stage_router
from backend.tip_api import build_tip_router
from backend.tools_api import build_tools_router


app = FastAPI(
    title="CStudio — Autonomous AI Film Studio",
    version="3.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CONFIG.workspace_root.mkdir(parents=True, exist_ok=True)
app.mount("/media", StaticFiles(directory=str(CONFIG.workspace_root)), name="media")

ORCHESTRATOR = AutonomousDirectorOrchestrator()
STAGE_RUNNER = StageRunner(ORCHESTRATOR)
app.include_router(build_stage_router(STAGE_RUNNER))
app.include_router(build_bot_film_router(lambda: STAGE_RUNNER._running))
app.include_router(build_tip_router())
app.include_router(build_tools_router(STAGE_RUNNER, ORCHESTRATOR.nvenc_renderer))
_BIBLE_CACHE: dict[str, tuple[int, int, dict[str, Any]]] = {}
_CACHED_SUBAGENTS: list[str] | None = None


def _load_bible_cached(bible_file: Path) -> dict[str, Any]:
    key = str(bible_file.resolve())
    st = bible_file.stat()
    cached = _BIBLE_CACHE.get(key)
    if cached and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
        return cached[2]
    data = json.loads(bible_file.read_text(encoding="utf-8"))
    if len(_BIBLE_CACHE) >= 256:
        _BIBLE_CACHE.pop(next(iter(_BIBLE_CACHE)), None)
    _BIBLE_CACHE[key] = (st.st_mtime_ns, st.st_size, data)
    return data


class AutonomousProduceRequest(BaseModel):
    concept_prompt: str = Field(
        ...,
        min_length=5,
        description="Dynamic Multi-Character Dramatic Short Film concept",
    )
    episode_title: str | None = None
    shot_count: int = Field(default=220, ge=1, le=320)
    preferred_profile_id: str | None = None
    project_id: str | None = None
    group_shots: bool = False
    library_ids: list[int] = Field(default_factory=list, max_length=12)
    reference_id: str | None = None


class AntigravityDirectiveRequest(BaseModel):
    project_id: str = Field(default="studio_sandbox")
    directive_prompt: str = Field(..., min_length=3)
    inspect_media_paths: list[str] = Field(default_factory=list)


class AntigravityVisionQCRequest(BaseModel):
    project_id: str = Field(default="ep_alcatraz_1962_pov")
    target_id: str = Field(default="shot_06")
    media_paths: list[str] = Field(default_factory=list)
    reference_anchor_path: str | None = None
    inspection_directive: str = ""


class AntigravityWorkflowRequest(BaseModel):
    project_id: str = Field(default="ep_alcatraz_1962_pov")


class FountainBreakdownRequest(BaseModel):
    project_id: str = Field(default="ep_fountain_custom")
    fountain_text: str = Field(..., min_length=10, description="Screenplay in .fountain syntax")
    visual_aesthetic: str = Field(default="", description="Optional visual aesthetic override")


@app.get("/api/v1/health")
async def get_studio_health() -> dict[str, Any]:
    global _CACHED_SUBAGENTS
    gpm_status = await ORCHESTRATOR.profile_pool.get_cluster_status()
    if _CACHED_SUBAGENTS is None:
        _CACHED_SUBAGENTS = [s.name for s in ORCHESTRATOR._build_studio_subagents(CONFIG.workspace_root)]
    return {
        "status": "online",
        "engine": "CStudio Autonomous Film Studio",
        "embedded_sdk": {
            "package": "google-antigravity",
            "subagents": _CACHED_SUBAGENTS,
            "hooks": [
                "pre_tool_call_decide (studio_pre_tool_guardrail)",
                "post_tool_call (studio_post_tool_telemetry)",
                "on_tool_error (studio_tool_error_healer)",
                "stop (studio_completion_gate_stop_hook)",
            ],
            "compiled_workflow": "cstudio_autonomous_film_workflow (@workflows.define)",
            "structured_schemas": ["EpisodeProject", "VisionQCAuditReport"],
        },
        "hardware": {
            "cpu": "Dual Intel Xeon E5-2686 v4 (36 Cores / 72 Threads)",
            "ram_gb": 64,
            "gpu": "NVIDIA GeForce GTX 1070 Ti",
            "nvenc_active": ORCHESTRATOR.nvenc_renderer.is_nvenc_available(),
        },
        "gpm_cluster": gpm_status,
    }


def _resolve_project_media_urls(project_dir: Path) -> dict[str, str | None]:
    pid = project_dir.name
    exp_dir = project_dir / "exports"
    yt_dir = project_dir / "youtube_pack"
    nle_dir = project_dir / "nle_work"

    vid_candidates = [
        exp_dir / f"{pid}.mp4",
        exp_dir / f"{pid}_master_1080p.mp4",
        nle_dir / "pilot_20shots_proof.mp4",
        exp_dir / f"{pid}_demo_20shots.mp4",
        exp_dir / f"{pid}_preview_partial.mp4",
        exp_dir / "preview_partial.mp4",
    ]
    if exp_dir.exists():
        vid_candidates.extend(sorted(exp_dir.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True))
    master_video_url: str | None = None
    for vc in vid_candidates:
        if vc.exists() and vc.is_file():
            rel = vc.relative_to(project_dir).as_posix()
            master_video_url = f"/media/{pid}/{rel}?v={int(vc.stat().st_mtime)}"
            break

    thumb_candidates = [
        project_dir / "THUMBNAIL.jpg",
        yt_dir / f"{pid}_thumbnail_high_ctr.jpg",
        yt_dir / "THUMBNAIL_01.jpg",
        exp_dir / f"{pid}_thumbnail_high_ctr.jpg",
        exp_dir / f"{pid}_thumbnail_1280x720.jpg",
    ]
    thumbnail_url: str | None = None
    for tc in thumb_candidates:
        if tc.exists() and tc.is_file():
            rel = tc.relative_to(project_dir).as_posix()
            thumbnail_url = f"/media/{pid}/{rel}?v={int(tc.stat().st_mtime)}"
            break

    shorts_candidates = [
        yt_dir / f"{pid}_shorts_teaser_9x16.mp4",
        exp_dir / f"{pid}_shorts_teaser_9x16.mp4",
    ]
    shorts_url: str | None = None
    for sc in shorts_candidates:
        if sc.exists() and sc.is_file():
            rel = sc.relative_to(project_dir).as_posix()
            shorts_url = f"/media/{pid}/{rel}?v={int(sc.stat().st_mtime)}"
            break

    card_candidates = [
        yt_dir / f"{pid}_youtube_upload_card.html",
        exp_dir / f"{pid}_youtube_upload_card.html",
    ]
    youtube_upload_card_url: str | None = None
    for cc in card_candidates:
        if cc.exists() and cc.is_file():
            rel = cc.relative_to(project_dir).as_posix()
            youtube_upload_card_url = f"/media/{pid}/{rel}?v={int(cc.stat().st_mtime)}"
            break

    master_file = exp_dir / f"{pid}.mp4"
    proxy = fresh_proxy(project_dir, master_file) if master_file.is_file() else None

    return {
        "master_video_url": master_video_url,
        "proxy_video_url": (
            f"/media/{pid}/{proxy.relative_to(project_dir).as_posix()}?v={int(proxy.stat().st_mtime)}" if proxy else None
        ),
        "thumbnail_url": thumbnail_url,
        "shorts_url": shorts_url,
        "youtube_upload_card_url": youtube_upload_card_url,
    }


@app.get("/api/v1/projects")
async def list_projects(
    search: str = Query(default="", description="Filter episodes by title or logline"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    search_lower = search.lower().strip()
    if CONFIG.workspace_root.exists():
        dirs = sorted(
            [d for d in CONFIG.workspace_root.iterdir() if d.is_dir() and (d / "episode_bible.json").exists()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for d in dirs:
            try:
                bible = _load_bible_cached(d / "episode_bible.json")
                title = str(bible.get("title", d.name))
                logline = str(bible.get("logline", ""))
                if search_lower and search_lower not in title.lower() and search_lower not in logline.lower():
                    continue
                urls = _resolve_project_media_urls(d)
                local_cc = d / "capcut_draft"
                items.append(
                    {
                        "project_id": d.name,
                        "title": title,
                        "logline": logline,
                        "shot_count": len(bible.get("shots", [])),
                        **urls,
                        "capcut_draft_dir": str(local_cc if local_cc.exists() else (CONFIG.capcut_drafts_dir / f"CStudio_{d.name}")),
                    }
                )
            except Exception:
                continue

    paginated = items[offset : offset + limit]
    return {
        "total": len(items),
        "limit": limit,
        "offset": offset,
        "data": paginated,
    }


@app.get("/api/v1/projects/{project_id}")
async def get_project_detail(project_id: str) -> dict[str, Any]:
    project_dir = CONFIG.workspace_root / project_id
    bible_file = project_dir / "episode_bible.json"
    if not bible_file.exists():
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    bible = _load_bible_cached(bible_file)
    master_file = project_dir / "exports" / f"{project_id}.mp4"
    if master_file.is_file():
        request_proxy(project_dir, master_file)
    qc_grids = [
        f"/media/{project_id}/qc_contact_sheets/{p.name}"
        for p in sorted((project_dir / "qc_contact_sheets").glob("*.jpg"))
    ] if (project_dir / "qc_contact_sheets").exists() else []
    urls = _resolve_project_media_urls(project_dir)
    local_cc = project_dir / "capcut_draft"
    return {
        "project_id": project_id,
        "bible": bible,
        "qc_contact_sheet_urls": qc_grids,
        **urls,
        "capcut_draft_dir": str(local_cc if local_cc.exists() else (CONFIG.capcut_drafts_dir / f"CStudio_{project_id}")),
    }


@app.get("/api/v1/projects/{project_id}/fountain")
async def get_project_fountain_and_flowkit_pack(project_id: str) -> dict[str, Any]:
    project_dir = CONFIG.workspace_root / project_id
    bible_file = project_dir / "episode_bible.json"
    if not bible_file.exists():
        raise HTTPException(status_code=404, detail=f"Project '{project_id}' not found")
    ce = ContinuityEngine(project_dir)
    project = ce.load_project()
    fountain_path = project_dir / "screenplay.fountain"
    flowkit_path = project_dir / "flowkit_production_pack.json"
    fountain_doc = export_project_to_fountain(project, output_path=fountain_path)
    flowkit_pack = build_flowkit_production_pack(project, output_json_path=flowkit_path)
    return {
        "project_id": project_id,
        "fountain_path": str(fountain_path),
        "flowkit_pack_path": str(flowkit_path),
        "fountain_screenplay": fountain_doc,
        "flowkit_production_pack": flowkit_pack.model_dump(),
    }


@app.post("/api/v1/screenplay/fountain-breakdown")
async def compile_fountain_screenplay_to_flowkit_pack(req: FountainBreakdownRequest) -> dict[str, Any]:
    project_dir = CONFIG.workspace_root / req.project_id
    project_dir.mkdir(parents=True, exist_ok=True)
    project = parse_fountain_to_episode_project(
        fountain_text=req.fountain_text,
        project_id=req.project_id,
        default_aesthetic=req.visual_aesthetic or "Cinematic 35mm Anamorphic Realism, natural skin pores, zero text",
    )
    ce = ContinuityEngine(project_dir)
    ce.save_project(project)
    fountain_path = project_dir / "screenplay.fountain"
    flowkit_path = project_dir / "flowkit_production_pack.json"
    fountain_doc = export_project_to_fountain(project, output_path=fountain_path)
    flowkit_pack = build_flowkit_production_pack(project, output_json_path=flowkit_path)
    return {
        "project_id": req.project_id,
        "bible_path": str(ce.bible_path),
        "fountain_path": str(fountain_path),
        "flowkit_pack_path": str(flowkit_path),
        "shot_count": len(project.shots),
        "character_count": len(project.characters),
        "location_count": len(project.locations),
        "fountain_screenplay": fountain_doc,
        "flowkit_production_pack": flowkit_pack.model_dump(),
    }


@app.post("/api/v1/autonomous/produce")
async def trigger_autonomous_production(req: AutonomousProduceRequest) -> dict[str, Any]:
    try:
        async with STAGE_RUNNER.exclusive(req.episode_title or req.project_id or "một tập khác"):
            result = await ORCHESTRATOR.execute_full_autonomous_production(
                concept_prompt=req.concept_prompt,
                episode_title=req.episode_title,
                shot_count=req.shot_count,
                preferred_profile_id=req.preferred_profile_id,
                project_id_override=req.project_id,
                group_shots=req.group_shots,
                library_ids=req.library_ids,
                reference_id=req.reference_id,
            )
    except StageError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    pid = result["project_id"]
    result.update(_resolve_project_media_urls(CONFIG.workspace_root / pid))
    return result


@app.post("/api/v1/autonomous/agy-directive")
async def run_agy_director_directive(req: AntigravityDirectiveRequest) -> dict[str, Any]:
    return await ORCHESTRATOR.run_antigravity_director_session(
        project_id=req.project_id,
        directive_prompt=req.directive_prompt,
        inspect_media_paths=req.inspect_media_paths,
    )


@app.post("/api/v1/autonomous/agy-vision-qc")
async def run_agy_vision_qc(req: AntigravityVisionQCRequest) -> dict[str, Any]:
    report = await ORCHESTRATOR.inspect_media_via_agy_vision(
        project_id=req.project_id,
        target_id=req.target_id,
        media_paths=req.media_paths,
        reference_anchor_path=req.reference_anchor_path,
        inspection_directive=req.inspection_directive,
    )
    return report.model_dump()


@app.post("/api/v1/autonomous/agy-workflow")
async def run_agy_compiled_workflow(req: AntigravityWorkflowRequest) -> dict[str, Any]:
    return await ORCHESTRATOR.run_compiled_agy_film_workflow(project_id=req.project_id)


@app.get("/api/v1/gpm/profiles")
async def list_gpm_profiles(
    search: str = Query(default=""),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
) -> dict[str, Any]:
    profiles = await ORCHESTRATOR.profile_pool.list_profiles(search=search, page=page, page_size=limit)
    return {"total": len(profiles), "limit": limit, "page": page, "data": profiles}


@app.get("/api/v1/events")
async def list_director_events(
    limit: int = Query(default=30, ge=1, le=100),
) -> dict[str, Any]:
    return {"data": ORCHESTRATOR.get_recent_events(limit=limit)}


@app.get("/api/v1/media-audit")
async def api_get_media_audit(
    project_id: str | None = Query(default=None, description="Optional episode project_id to audit on disk"),
    refresh: bool = Query(default=False, description="Force re-scan of files on disk"),
) -> dict[str, Any]:
    return await asyncio.to_thread(get_workspace_media_audit, project_id, refresh)
