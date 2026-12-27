"""
Production in stages: script -> assets -> keyframes -> videos -> master, each approved by a person.

The director resumes from the files on disk, so a stage is just a run told to stop at that point.
This module remembers where an episode stands, starts and stops runs, and prepares re-renders by
parking the files that must be made again. One run at a time: they all share the same browsers.
"""

from __future__ import annotations

import asyncio
import json
import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator, Literal

from backend.config import CONFIG
from backend.core import deep_check, shot_takes
from backend.core.continuity_engine import ContinuityEngine, ContinuityMode, EpisodeProject, ShotSpec
from backend.core.reference_breakdown import ReferenceError_, ReferenceStore, apply_reference
from backend.core.script_check import check_script, spoken_text
from backend.core.shot_segments import SegmentLog, find_cuts, plan_segments
from backend.db.store import Store, open_store

STAGES = ("script", "assets", "keyframes", "videos", "master")
STATE_FILE = "production_state.json"
RerenderKind = Literal["script", "character", "location", "keyframe", "shot"]
_STAGE_OF_KIND: dict[str, str] = {
    "script": "script",
    "character": "assets",
    "location": "assets",
    "keyframe": "keyframes",
    "shot": "videos",
}
_MIN_IMAGE_BYTES = 10_000
_TAIL_STEP_SECONDS = 0.5
# What an edit may change, and therefore what undoing it puts back.
_EDITED_FIELDS = {
    "primary_single_action", "spoken_dialogue_en", "spoken_dialogue_vi", "speaking_character_id", "dialogue_turns",
    "continuity_mode", "movement_choreography", "progression_character_id", "progression_during",
    "progression_end", "progression_by", "world_state_end",
}  # fmt: skip


class StageError(RuntimeError):
    """The request does not fit the current situation; the message is shown to the user."""


def keyframe_keys(project: EpisodeProject) -> dict[str, str]:
    """shot_id -> name of its keyframe in chain_manifest.json, grouped like the director does."""
    keys: dict[str, str] = {}
    previous, position = None, 0
    for shot in project.shots:
        scene = shot.world_state_start.camera_axis_180_line or f"SCENE_{shot.sequence_index:02d}"
        position = position + 1 if scene == previous else 1
        previous = scene
        keys[shot.shot_id] = f"{scene}_F{position}"
    return keys


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _is_image(path: Path) -> bool:
    return path.is_file() and path.stat().st_size > _MIN_IMAGE_BYTES


def _anchor_paths(project_dir: Path, project: EpisodeProject) -> dict[str, tuple[Path, Path]]:
    folder = project_dir / "master_anchors"
    return {
        cid: (folder / f"C{number:02d}_{cid}.png", folder / f"C{number:02d}_{cid}_body.png")
        for number, cid in enumerate(project.characters, 1)
    }


def _keyframe_paths(project_dir: Path, project: EpisodeProject) -> dict[str, Path | None]:
    manifest = _read_json(project_dir / "keyframes" / "chain_manifest.json")
    paths: dict[str, Path | None] = {}
    for shot_id, key in keyframe_keys(project).items():
        entry = manifest.get(key) or {}
        path = project_dir / "keyframes" / f"K_{key}.png"
        paths[shot_id] = path if entry.get("uuid") and path.is_file() else None
    return paths


class StageRunner:
    def __init__(self, orchestrator: Any) -> None:
        self._orchestrator = orchestrator
        self._running: str | None = None
        self._task: asyncio.Task[None] | None = None

    @property
    def store(self) -> Store:
        return open_store(CONFIG.workspace_root)

    # ---- where an episode stands ------------------------------------------------------------

    def _dir(self, project_id: str) -> Path:
        if not re.fullmatch(r"[\w\-]+", project_id):
            raise StageError("Mã dự án không hợp lệ")
        return CONFIG.workspace_root / project_id

    def _load(self, project_id: str) -> EpisodeProject:
        # Checked first because creating the engine creates the project's folders.
        if not (self._dir(project_id) / "episode_bible.json").exists():
            raise StageError("Tập này chưa có kịch bản")
        return ContinuityEngine(self._dir(project_id)).load_project()

    def load(self, project_id: str) -> EpisodeProject:
        return self._load(project_id)

    def state(self, project_id: str) -> dict[str, Any]:
        project_dir = self._dir(project_id)
        state = _read_json(project_dir / STATE_FILE)
        if not state:
            state = self._infer(project_id)
        if state["status"] == "running" and self._running != project_id:
            state["status"] = "failed"
            state["error"] = "Backend đã tắt giữa chừng. Bấm chạy tiếp để làm nốt, phần đã xong được giữ lại."
        return state

    def _infer(self, project_id: str) -> dict[str, Any]:
        """Work out the stage of an episode made before stages existed."""
        project_dir = self._dir(project_id)
        project = self._load(project_id)
        done = {
            "assets": all(_is_image(p) for pair in _anchor_paths(project_dir, project).values() for p in pair)
            and all(_is_image(project_dir / "master_locations" / f"LOC_{lid}.png") for lid in project.locations),
            "keyframes": all(_keyframe_paths(project_dir, project).values()),
            "videos": all(shot_takes.is_complete(project_dir, s.shot_id) for s in project.shots),
            "master": (project_dir / "exports" / f"{project_id}.mp4").is_file(),
        }
        stage = next((s for s in reversed(STAGES) if done.get(s)), "script")
        return {
            "stage": stage,
            "status": "done" if stage == "master" else "awaiting",
            "error": None,
            "params": {
                "concept_prompt": project.logline or project.title,
                "episode_title": project.title,
                "shot_count": len(project.shots),
                "preferred_profile_id": None,
            },
            "reviews": {},
            "flagged": {},
        }

    def _save(self, project_id: str, state: dict[str, Any], **changes: Any) -> None:
        state.update(changes, updated_at=datetime.now(timezone.utc).isoformat())
        project_dir = self._dir(project_id)
        project_dir.mkdir(parents=True, exist_ok=True)
        _write_json(project_dir / STATE_FILE, state)

    # ---- running ----------------------------------------------------------------------------

    def _require_idle(self) -> None:
        if self._running is not None:
            raise StageError(f"Đang chạy {self._running}, đợi xong hoặc bấm dừng trước")

    @asynccontextmanager
    async def exclusive(self, label: str) -> AsyncIterator[None]:
        """Hold the browsers for a run that does not use stages."""
        self._require_idle()
        self._running = label
        try:
            yield
        finally:
            self._running = None

    def _launch(self, project_id: str, state: dict[str, Any], stage: str) -> dict[str, Any]:
        self._require_idle()
        self._save(project_id, state, stage=stage, status="running", error=None)
        self._running = project_id
        self._task = asyncio.create_task(self._run(project_id, stage))
        return self.state(project_id)

    async def _run(self, project_id: str, stage: str) -> None:
        state = self.state(project_id)
        try:
            # Approving the videos approves every one of them.
            kept = state.get("kept", [])
            if stage == "master" or state.get("only") is not None:
                redo = state.get("only") or []
                kept = [s.shot_id for s in self._load(project_id).shots if stage == "master" or s.shot_id not in redo]
            result = await self._orchestrator.execute_full_autonomous_production(
                **state["params"],
                project_id_override=project_id,
                stop_after=None if stage == "master" else stage,
                script_locked=stage != "script",
                keep_videos=frozenset(kept),
            )
            for report in result.get("agy_vision_qc_reports") or []:
                if report.get("content_reviewed"):
                    state["reviews"][report["target_id"]] = {
                        "score": report.get("content_score"),
                        "notes": report.get("content_notes") or "",
                    }
            state["flagged"] = result.get("flagged_shots") or {}
            if stage == "script":
                state["params"]["shot_count"] = len(self._load(project_id).shots)
            state.pop("only", None)
            self._save(project_id, state, status="done" if stage == "master" else "awaiting")
        except asyncio.CancelledError:
            self._save(project_id, state, status="failed", error="Bạn đã dừng. Phần đã xong được giữ lại.")
            raise
        except Exception as exc:
            self._save(project_id, state, status="failed", error=f"{type(exc).__name__}: {exc}"[:600])
        finally:
            self._running = None

    def start(self, params: dict[str, Any]) -> dict[str, Any]:
        """Begin a new episode; it stops for approval once the script is written."""
        self._require_idle()
        project_id = self._orchestrator.next_project_id(params["concept_prompt"], params.get("episode_title"))
        state = {"params": params, "reviews": {}, "flagged": {}}
        return {"project_id": project_id, **self._launch(project_id, state, "script")}

    def resume(self, project_id: str) -> dict[str, Any]:
        state = self.state(project_id)
        if state["status"] != "failed":
            raise StageError("Không có chặng nào đang dở")
        return self._launch(project_id, state, state["stage"])

    async def stop(self, project_id: str) -> dict[str, Any]:
        if self._running != project_id or self._task is None or self._task.done():
            raise StageError("Tập này không có chặng nào đang chạy")
        self._task.cancel()
        await asyncio.gather(self._task, return_exceptions=True)
        return self.state(project_id)

    def approve(self, project_id: str, stage: str) -> dict[str, Any]:
        """Accept the finished stage and start the next one."""
        self._require_idle()
        state = self.state(project_id)
        if state["status"] != "awaiting" or state["stage"] != stage:
            raise StageError("Chặng này không ở trạng thái chờ duyệt, hãy tải lại trang")
        if stage == "keyframes":
            self._seal_keyframes(project_id)
        return self._launch(project_id, state, STAGES[STAGES.index(stage) + 1])

    def _seal_keyframes(self, project_id: str) -> None:
        """A person accepted these images, so the video stage must not throw away unsealed ones."""
        from backend.core.vision_qc_gates import verify_qc_seal, write_qc_seal

        project_dir = self._dir(project_id)
        paths = _keyframe_paths(project_dir, self._load(project_id))
        missing = [shot_id for shot_id, path in paths.items() if path is None]
        if missing:
            raise StageError(f"Còn thiếu khung hình của {len(missing)} shot: {', '.join(missing[:5])}")
        for path in paths.values():
            if path is not None and not verify_qc_seal(path, expected_stage="keyframe"):
                write_qc_seal(path, stage="keyframe", gate_summary={"passed": True, "approved_by_user": True})

    # ---- doing things again -----------------------------------------------------------------

    def rerender(self, project_id: str, kind: RerenderKind, ids: list[str]) -> dict[str, Any]:
        """Park the chosen items, and whatever was made from them, then run their stage again."""
        self._require_idle()
        state = self.state(project_id)
        project = self._load(project_id)
        project_dir = self._dir(project_id)
        stage = _STAGE_OF_KIND[kind]
        if STAGES.index(state["stage"]) < STAGES.index(stage) or (
            state["stage"] == stage and state["status"] != "awaiting"
        ):
            raise StageError("Tập này chưa làm xong tới chặng đó")

        known = {
            "script": {project_id},
            "character": set(project.characters),
            "location": set(project.locations),
        }.get(kind, {s.shot_id for s in project.shots})
        ids = [project_id] if kind == "script" else list(dict.fromkeys(ids))
        if not ids or not set(ids) <= known:
            raise StageError("Mục cần render lại không có trong tập này")

        shots = self._affected_shots(project, kind, ids)
        rejected = project_dir / "takes" / "_rejected" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        files: list[Path] = []
        if kind == "script":
            files.append(project_dir / "episode_bible.json")
        if kind == "location":
            files += [project_dir / "master_locations" / f"LOC_{lid}.png" for lid in ids]
        if kind == "character":
            anchors = _anchor_paths(project_dir, project)
            files += [path for cid in ids for path in anchors[cid]]
            # Flow hands back the old face for a name it already knows, so use a fresh Flow project.
            # The other characters are uploaded to it from their existing images.
            files += [project_dir / "flow_project_urls.json", project_dir / "flow_project_url.txt"]
        keys = keyframe_keys(project)
        if kind != "shot":
            keyframes = project_dir / "keyframes"
            for shot_id in shots:
                files += [keyframes / f"K_{keys[shot_id]}.png", keyframes / f"K_{keys[shot_id]}.png.qc_seal.json"]
                files += sorted(keyframes.glob(f"K_{shot_id}_*"))

        moves = [(path, rejected / path.relative_to(project_dir)) for path in files if path.is_file()]
        for shot_id in shots:
            parked, _ = shot_takes.park_moves(project_dir, shot_id, self._take_info(state, shot_id))
            moves += parked
        segments = SegmentLog(project_dir)
        redone = set(shots)
        moves += [
            (clip, rejected / clip.relative_to(project_dir))
            for segment_id, entry in segments.entries.items()
            if set(entry["shots"]) <= redone and (clip := segments.clip(segment_id)).is_file()
        ]
        shot_takes.move_all(moves)
        segments.forget(shots)
        if kind == "script":
            self.store.clear_revisions(project_id)
        else:
            self._forget_tails(project_id, project, shots)

        if kind != "shot":
            self._forget_keyframes(project_dir, [keys[shot_id] for shot_id in shots])
        if kind == "character":
            dna_file = project_dir / "master_anchors" / "cast_dna_manifest.json"
            dna = _read_json(dna_file)
            _write_json(dna_file, {k: v for k, v in dna.items() if k.rsplit("::", 1)[-1] not in ids})
        state["kept"] = [shot_id for shot_id in state.get("kept", []) if shot_id not in shots]
        for shot_id in shots:
            state["reviews"].pop(shot_id, None)
            state["flagged"].pop(shot_id, None)
        # Asked for these shots alone: the automatic checks may flag the others but not film them again.
        state["only"] = shots if kind == "shot" else None
        return self._launch(project_id, state, stage)

    def _forget_tails(self, project_id: str, project: EpisodeProject, shot_ids: list[str]) -> None:
        """A lengthened ending belonged to the old video."""
        changed = [s for s in project.shots if s.shot_id in shot_ids and s.min_trim_end_sec is not None]
        for shot in changed:
            shot.min_trim_end_sec = None
        if changed:
            ContinuityEngine(self._dir(project_id)).save_project(project)

    def extend_tail(self, project_id: str, shot_id: str) -> dict[str, Any]:
        """Cut the shot half a second later, from the video that already exists. Costs nothing."""
        self._require_idle()
        state = self.state(project_id)
        project, project_dir = self._load(project_id), self._dir(project_id)
        shot = next((s for s in project.shots if s.shot_id == shot_id), None)
        if shot is None or state["stage"] not in ("videos", "master") or state["status"] not in ("awaiting", "done"):
            raise StageError("Chỉ nới đuôi được khi shot đã có video và không có chặng nào đang dở")
        info = _read_json(project_dir / "omni_audio" / f"{shot_id}_tts_info.json")
        raw = project_dir / "raw_shots" / f"{shot_id}.mp4"
        if not raw.is_file() or not (project_dir / "raw_shots" / f"{shot_id}_trimmed.mp4").is_file():
            raise StageError("Shot này đang dùng trọn video gốc, muốn dài hơn phải làm lại video")
        _, frames, fps = find_cuts(raw)
        end = float(info.get("applied_trim_start_sec") or 0.0) + float(info.get("trimmed_duration_sec") or 0.0)
        if not info.get("trimmed_duration_sec") or frames / fps - end < 0.15:
            raise StageError("Video gốc cũng hết ở đó, muốn dài hơn phải làm lại video")
        rejected = project_dir / "takes" / "_rejected" / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        shot_takes.move_all(
            [
                (path, rejected / path.relative_to(project_dir))
                for path in shot_takes.live_files(project_dir, shot_id)
                if path != raw
            ]
        )
        shot.min_trim_end_sec = round(min(frames / fps, end + _TAIL_STEP_SECONDS), 3)
        ContinuityEngine(project_dir).save_project(project)
        state["only"] = []  # nothing may be filmed again
        return self._launch(project_id, state, "videos")

    async def deep_check(self, project_id: str, shot_id: str) -> dict[str, Any]:
        project = self._load(project_id)
        shot = next((s for s in project.shots if s.shot_id == shot_id), None)
        if shot is None:
            raise StageError("Không có shot này")
        try:
            return await deep_check.deep_check(self._dir(project_id), project, shot)
        except Exception as exc:
            raise StageError(f"AI chưa kiểm tra được: {str(exc)[:300]}") from exc

    @staticmethod
    def _affected_shots(project: EpisodeProject, kind: str, ids: list[str]) -> list[str]:
        """Shots that show the chosen items and therefore have to be made again."""
        if kind == "script":
            return [s.shot_id for s in project.shots]
        if kind == "character":
            return [s.shot_id for s in project.shots if set(ids) & set(s.world_state_start.character_positions)]
        if kind == "location":
            return [s.shot_id for s in project.shots if s.world_state_start.active_location_id in ids]
        return ids

    @staticmethod
    def _forget_keyframes(project_dir: Path, keys: list[str]) -> None:
        path = project_dir / "keyframes" / "chain_manifest.json"
        manifest = _read_json(path)
        if manifest:
            _write_json(path, {k: v for k, v in manifest.items() if k not in keys})

    @staticmethod
    def _take_info(state: dict[str, Any], shot_id: str) -> dict[str, Any]:
        return {"content": state["reviews"].get(shot_id)}

    def select_take(self, project_id: str, shot_id: str, take_id: str) -> dict[str, Any]:
        """Swap takes. The finished film has to be assembled again afterwards."""
        self._require_idle()
        state = self.state(project_id)
        self._forget_tails(project_id, self._load(project_id), [shot_id])
        if state["stage"] not in ("videos", "master"):
            raise StageError("Chỉ đổi take được khi đã có đủ video")
        if shot_id not in {s.shot_id for s in self._load(project_id).shots}:
            raise StageError("Không có shot này")
        chosen = shot_takes.select_take(
            self._dir(project_id), shot_id, take_id, self._take_info(state, shot_id)
        )
        state["flagged"].pop(shot_id, None)
        state["reviews"].pop(shot_id, None)
        state["kept"] = sorted({*state.get("kept", []), shot_id})
        if chosen.get("content"):
            state["reviews"][shot_id] = chosen["content"]
        if not chosen["complete"]:
            return self._launch(project_id, state, "videos")  # trim and mix it; no new generation
        # A failed run still has shots missing, so it must not turn into "ready to approve".
        still_failed = state["stage"] == "videos" and state["status"] == "failed"
        self._save(project_id, state, stage="videos", status="failed" if still_failed else "awaiting")
        return self.state(project_id)

    def edit_shot(self, project_id: str, shot_id: str, changes: dict[str, str], author: str = "user") -> None:
        """Change what is said or done in a shot. Existing media stays until it is re-rendered."""
        self._require_idle()
        project = self._load(project_id)
        shot = next((s for s in project.shots if s.shot_id == shot_id), None)
        if shot is None:
            raise StageError("Không có shot này")
        before = shot.model_dump(mode="json", include=_EDITED_FIELDS)
        old_line = spoken_text(shot)
        values = {name: text.strip() for name, text in changes.items()}
        if values.get("action"):
            if values["action"] != shot.primary_single_action:
                shot.progression_by = ""  # it described the old action
            shot.primary_single_action = values["action"]
        if "dialogue" in values:
            self._set_dialogue(shot, values["dialogue"])
        if spoken_text(shot) != old_line:
            shot.spoken_dialogue_vi = ""  # it translated the old line
        if values.get("dialogue_vi"):
            shot.spoken_dialogue_vi = values["dialogue_vi"]
        during, end = values.get("during", ""), values.get("end", "")
        if (during or end) and (during, end) != (shot.progression_during, shot.progression_end):
            if not (during and end and shot.world_state_start.character_positions):
                raise StageError("Cần điền cả hai ô: làm gì khi nói, và kết thúc ra sao")
            present = list(shot.world_state_start.character_positions)
            if shot.progression_character_id not in present:
                shot.progression_character_id = (
                    shot.speaking_character_id if shot.speaking_character_id in present else present[0]
                )
            shot.progression_during, shot.progression_end, shot.progression_by = during, end, "user"
        if shot.model_dump(mode="json", include=_EDITED_FIELDS) == before:
            return
        self._replan_and_save(project_id, project)
        self.store.add_revision(project_id, shot_id, author, before)

    def _replan_and_save(self, project_id: str, project: EpisodeProject) -> None:
        engine = ContinuityEngine(self._dir(project_id))
        engine.plan_shot_transitions_and_choreography(project)
        if reference_id := self.state(project_id)["params"].get("reference_id"):
            try:
                apply_reference(project, ReferenceStore(CONFIG.workspace_root).load(reference_id)["shots"])
            except ReferenceError_:
                pass  # the reference was removed; ordinary pacing is used
        engine.save_project(project)

    def undo_edit(self, project_id: str) -> str:
        """Take back the newest text edit, whoever made it. Returns the shot it was in."""
        self._require_idle()
        newest = next(iter(self.store.revisions(project_id, limit=1)), None)
        if newest is None:
            raise StageError("Không còn lần sửa nào để hoàn tác")
        project = self._load(project_id)
        index = next((i for i, s in enumerate(project.shots) if s.shot_id == newest["shot_id"]), None)
        if index is None:
            raise StageError("Shot của lần sửa này không còn trong kịch bản")
        current = project.shots[index].model_dump(mode="json")
        project.shots[index] = ShotSpec.model_validate({**current, **newest["before"]})
        self._replan_and_save(project_id, project)
        self.store.drop_revision(newest["id"])
        return newest["shot_id"]

    @staticmethod
    def _set_dialogue(shot: ShotSpec, line: str) -> None:
        if len(shot.dialogue_turns) > 1:
            raise StageError("Shot này có nhiều người nói, chưa sửa thoại ở đây được")
        if not line:
            shot.spoken_dialogue_en, shot.speaking_character_id, shot.dialogue_turns = None, None, []
            if shot.continuity_mode != ContinuityMode.INSERT_DETAIL_CUT:
                shot.continuity_mode = ContinuityMode.PURE_ACTION
            return
        if not shot.speaking_character_id:
            raise StageError("Shot này không có người nói nên không thêm thoại được")
        shot.spoken_dialogue_en = line
        shot.dialogue_turns = [{"character_id": shot.speaking_character_id, "line": line}]

    # ---- what the screen shows --------------------------------------------------------------

    def overview(self, project_id: str) -> dict[str, Any]:
        state = self.state(project_id)
        base = {
            "project_id": project_id,
            "stages": list(STAGES),
            "stage": state["stage"],
            "status": state["status"],
            "error": state.get("error"),
            "busy_with": self._running,
            "characters": [],
            "locations": [],
            "shots": [],
        }
        project_dir = self._dir(project_id)
        if not (project_dir / "episode_bible.json").exists():
            return {**base, "title": state["params"].get("episode_title") or project_id, "logline": ""}
        project = self._load(project_id)

        def url(path: Path | None) -> str | None:
            if path is None or not path.is_file():
                return None
            relative = path.relative_to(CONFIG.workspace_root).as_posix()
            return f"/media/{relative}?v={path.stat().st_mtime_ns // 1_000_000}"

        anchors = _anchor_paths(project_dir, project)
        keyframes = _keyframe_paths(project_dir, project)
        segments = SegmentLog(project_dir)
        report = check_script(project)
        checks = deep_check.read_all(project_dir)
        planned = {}
        if state["params"].get("group_shots") and not segments.not_worth_it():
            for segment in plan_segments(project):
                if not segments.tried(segment):
                    planned.update({sid: [s for s in segment.shot_ids if s != sid] for sid in segment.shot_ids})

        def shot_view(shot: ShotSpec) -> dict[str, Any]:
            keyframe = keyframes[shot.shot_id]
            seal = _read_json(Path(f"{keyframe}.qc_seal.json")) if keyframe else {}
            people = list(shot.world_state_start.character_positions)
            video = shot_takes.playable_video(project_dir, shot.shot_id)
            return {
                "shot_id": shot.shot_id,
                "characters": [project.characters[c].name for c in people if c in project.characters],
                "character_ids": people,
                "location_id": shot.world_state_start.active_location_id,
                "action": shot.primary_single_action,
                "dialogue": shot.spoken_dialogue_en or "",
                "dialogue_vi": shot.spoken_dialogue_vi,
                "issues": [i for i in report["issues"] if i["shot_id"] == shot.shot_id],
                "deep_check": deep_check.current(checks, shot.shot_id, video),
                "during": shot.progression_during,
                "end": shot.progression_end,
                "change_by": shot.progression_by,
                "duration_sec": shot.duration_target_sec,
                "keyframe_url": url(keyframe),
                "keyframe_checked": bool(seal.get("passed")),
                "video_url": url(video),
                "filmed_with": segments.partners(shot.shot_id) if video else planned.get(shot.shot_id, []),
                "review": state["reviews"].get(shot.shot_id),
                "flags": state["flagged"].get(shot.shot_id) or [],
                "takes": [
                    {**take, "video": None, "video_url": url(take["video"])}
                    for take in shot_takes.list_takes(project_dir, shot.shot_id)
                ],
            }

        return {
            **base,
            "title": project.title,
            "logline": project.logline_vi or project.logline,
            "script_check": {k: report[k] for k in ("checked", "errors", "warnings")},
            "characters": [
                {
                    "id": cid,
                    "name": c.name,
                    "description": c.age_appearance,
                    "image_url": url(anchors[cid][0]),
                    "body_url": url(anchors[cid][1]),
                }
                for cid, c in project.characters.items()
            ],
            "locations": [
                {
                    "id": lid,
                    "name": loc.name,
                    "description": loc.architectural_layout,
                    "image_url": url(project_dir / "master_locations" / f"LOC_{lid}.png"),
                }
                for lid, loc in project.locations.items()
            ],
            "shots": [shot_view(s) for s in project.shots],
        }
