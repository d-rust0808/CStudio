"""
Learn the shot pattern of an existing video and reuse it for a new story.

Cuts and lengths are measured; shot size, angle, camera movement and dramatic beat are read by the AI from
frames. Where the AI and the measurement disagree, or the AI is unsure, the shot is marked `suspect` for a
person to confirm. Only the pattern is reused, never the video's pictures, dialogue or characters.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from pathlib import Path
from typing import Any, Literal

import cv2
import numpy as np
from pydantic import BaseModel, Field

from backend.core.agy_cli import agy_model, ask_agy
from backend.core.continuity_engine import EpisodeProject
from backend.core.script_check import spoken_text, speech_seconds
from backend.core.shot_segments import find_cuts

MAX_SHOTS = 320
_BATCH = 12
_MIN_SHOT_FRAMES = 6

Size = Literal["wide", "full", "medium", "medium_close", "close", "insert"]
Angle = Literal["eye_level", "low", "high", "over_shoulder", "top_down"]
Movement = Literal["static", "push_in", "pull_out", "pan", "tilt", "tracking", "handheld"]

_MOVES: dict[str, str] = {
    "static": "Static locked-off tripod",
    "push_in": "Slow smooth dolly push-in",
    "pull_out": "Slow smooth dolly pull-back",
    "pan": "Smooth lateral pan",
    "tilt": "Slow vertical tilt",
    "tracking": "Smooth tracking move alongside the subject",
    "handheld": "Restrained handheld sway",
}


class _Seen(BaseModel):
    number: int
    size: Size
    angle: Angle
    movement: Movement
    people: int = Field(ge=0, le=20)
    beat: str = Field(description="Its job in the story in 4-12 words, without names, e.g. 'accuser reveals the proof'")
    confidence: float = Field(ge=0.0, le=1.0)


class _SeenBatch(BaseModel):
    shots: list[_Seen] = Field(min_length=1, description="One entry for every numbered picture strip")


class ReferenceError_(RuntimeError):
    """Shown to the user."""


class ReferenceStore:
    def __init__(self, root: Path) -> None:
        self.folder = root / "_references"
        self._running: dict[str, asyncio.Task[None]] = {}

    def _file(self, reference_id: str) -> Path:
        if not reference_id.isalnum():
            raise ReferenceError_("Mã video mẫu không hợp lệ")
        return self.folder / reference_id / "breakdown.json"

    def load(self, reference_id: str) -> dict[str, Any]:
        try:
            data = json.loads(self._file(reference_id).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ReferenceError_("Không có video mẫu này") from exc
        if data["status"] == "running" and reference_id not in self._running:
            data.update(status="failed", error="Backend đã tắt giữa chừng, hãy nạp lại video")
        return data

    def save(self, data: dict[str, Any]) -> None:
        path = self._file(data["id"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def list(self) -> list[dict[str, Any]]:
        ids = [p.parent.name for p in self.folder.glob("*/breakdown.json")] if self.folder.is_dir() else []
        items = [self.load(i) for i in ids]
        return [{**i, "shots": len(i["shots"]), "suspects": sum(s["suspect"] for s in i["shots"])} for i in items]

    def new_folder(self) -> tuple[str, Path]:
        reference_id = uuid.uuid4().hex[:12]
        folder = self.folder / reference_id
        folder.mkdir(parents=True)
        return reference_id, folder

    def start(self, reference_id: str, name: str, video: Path) -> dict[str, Any]:
        data = {"id": reference_id, "name": name, "status": "running", "error": "", "shots": []}
        self.save(data)
        task = asyncio.create_task(self._analyse(data, video))
        self._running[reference_id] = task
        task.add_done_callback(lambda _t: self._running.pop(reference_id, None))
        return data

    async def _analyse(self, data: dict[str, Any], video: Path) -> None:
        folder = self._file(data["id"]).parent
        try:
            data["shots"] = await asyncio.to_thread(measure_shots, video, folder)
            self.save(data)
            errors = await _describe(data["shots"], folder)
            data.update(status="ready", error="; ".join(errors[:2]))
        except Exception as exc:
            data.update(status="failed", error=f"{type(exc).__name__}: {str(exc)[:300]}")
        self.save(data)

    def edit_shot(self, reference_id: str, number: int, changes: dict[str, Any]) -> dict[str, Any]:
        """A person's answer settles a doubtful shot."""
        data = self.load(reference_id)
        shot = next((s for s in data["shots"] if s["number"] == number), None)
        if shot is None or data["status"] != "ready":
            raise ReferenceError_("Không sửa được shot này")
        shot.update(changes, suspect=False, why="")
        self.save(data)
        return data


def _measure_movement(frames: list[np.ndarray]) -> str:
    """Camera movement estimated from how background points travel: static, push_in, pull_out, pan or tilt."""
    if len(frames) < 2:
        return "unknown"
    first, last = (cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in (frames[0], frames[-1]))
    points = cv2.goodFeaturesToTrack(first, 200, 0.01, 8)
    if points is None or len(points) < 12:
        return "unknown"
    moved, found, _ = cv2.calcOpticalFlowPyrLK(first, last, points, None)
    good = found.ravel() == 1
    if good.sum() < 12:
        return "unknown"
    matrix, inliers = cv2.estimateAffinePartial2D(points[good], moved[good])
    if matrix is None or inliers.mean() < 0.4:
        return "unknown"
    scale = float(np.hypot(matrix[0, 0], matrix[1, 0]))
    centre = np.array([first.shape[1] / 2, first.shape[0] / 2, 1.0])
    shift = matrix @ centre - centre[:2]
    if abs(scale - 1) > 0.03:
        return "push_in" if scale > 1 else "pull_out"
    if abs(shift[0]) > first.shape[1] * 0.03:
        return "pan"
    return "tilt" if abs(shift[1]) > first.shape[0] * 0.03 else "static"


def measure_shots(video: Path, folder: Path) -> list[dict[str, Any]]:
    cuts, frames, fps = find_cuts(video)
    edges = [0]
    for cut in cuts:
        if cut - edges[-1] >= _MIN_SHOT_FRAMES:
            edges.append(cut)
    if frames - edges[-1] < _MIN_SHOT_FRAMES and len(edges) > 1:
        edges.pop()
    edges.append(frames)
    if len(edges) - 1 > MAX_SHOTS:
        raise ReferenceError_(f"Video mẫu có hơn {MAX_SHOTS} shot, hãy cắt ngắn bớt")

    wanted: dict[int, list[int]] = {}
    for index, (begin, end) in enumerate(zip(edges, edges[1:])):
        for part in (0.15, 0.5, 0.85):
            wanted.setdefault(int(begin + (end - begin - 1) * part), []).append(index)
    pictures: dict[int, list[np.ndarray]] = {}
    capture = cv2.VideoCapture(str(video))
    for number in range(max(wanted) + 1):
        if not capture.grab():
            break
        if number in wanted:
            ok, frame = capture.retrieve()
            if ok:
                small = cv2.resize(frame, (480, round(480 * frame.shape[0] / frame.shape[1])))
                for index in wanted[number]:
                    pictures.setdefault(index, []).append(small)
    capture.release()

    shots = []
    for index, (begin, end) in enumerate(zip(edges, edges[1:])):
        name = f"shot_{index + 1:03d}.jpg"
        ok, encoded = cv2.imencode(".jpg", np.hstack(pictures[index]))
        if ok:
            (folder / name).write_bytes(encoded.tobytes())
        shots.append(
            {
                "number": index + 1,
                "start": round(begin / fps, 2),
                "seconds": round((end - begin) / fps, 2),
                "image": name,
                "measured_movement": _measure_movement(pictures[index]),
                "size": "medium",
                "angle": "eye_level",
                "movement": "static",
                "people": 1,
                "beat": "",
                "suspect": True,
                "why": "AI chưa xem shot này",
            }
        )
    return shots


def _doubt(shot: dict[str, Any], seen: _Seen) -> str:
    if seen.confidence < 0.6:
        return "AI không chắc"
    measured = shot["measured_movement"]
    still = {"static", "handheld"}
    if measured in ("push_in", "pull_out", "pan", "tilt") and seen.movement in still:
        return "Đo được máy có di chuyển nhưng AI nói đứng yên"
    if measured == "static" and seen.movement not in still:
        return "Đo được máy đứng yên nhưng AI nói có di chuyển"
    if {measured, seen.movement} == {"push_in", "pull_out"}:
        return "Hướng đẩy máy đo được ngược với AI"
    return ""


async def _describe(shots: list[dict[str, Any]], folder: Path) -> list[str]:
    limit = asyncio.Semaphore(3)
    errors: list[str] = []

    async def batch(part: list[dict[str, Any]]) -> None:
        files = [
            (folder / s["image"], f"Shot {s['number']}, {s['seconds']}s: start, middle and end frame side by side")
            for s in part
        ]
        prompt = (
            "You analyse film grammar. For every numbered shot give its size, angle, camera movement (compare the "
            "three frames), how many people are visible, and its job in the story. Lower the confidence when the "
            "frames do not settle it. Neighbouring shots tell one story, so read them in order."
        )
        try:
            async with limit:
                answer = await ask_agy(prompt, _SeenBatch, files=files, model=agy_model("vision"), timeout_sec=300.0)
        except Exception as exc:
            errors.append(f"AI chưa xem được shot {part[0]['number']}–{part[-1]['number']}: {str(exc)[:120]}")
            return
        by_number = {s.number: s for s in answer.shots}
        for shot in part:
            if seen := by_number.get(shot["number"]):
                why = _doubt(shot, seen)
                shot.update(seen.model_dump(exclude={"number", "confidence"}), suspect=bool(why), why=why)

    await asyncio.gather(*(batch(shots[i : i + _BATCH]) for i in range(0, len(shots), _BATCH)))
    return errors


def concept_with_reference(concept: str, shots: list[dict[str, Any]]) -> str:
    beats = "\n".join(f"{s['number']}. {s['beat']}" for s in shots if s["beat"])
    if not beats:
        return concept
    return (
        f"{concept}\n\nTell this story with the following rhythm of beats, in this order, one per shot. Invent new "
        f"characters, events and lines; the list only sets the dramatic function of each shot:\n{beats}"
    )


def apply_reference(project: EpisodeProject, shots: list[dict[str, Any]]) -> None:
    """Give each shot the reference's length and camera movement. Framing keeps following who is in frame."""
    for shot, model in zip(project.shots, shots):
        line = spoken_text(shot)
        needed = speech_seconds(line) if line else 4.0
        shot.duration_target_sec = float(round(min(15.0, max(4.0, model["seconds"], needed))))
        shot.camera_movement = _MOVES[model["movement"]]
        angle = {"low": "low angle", "high": "high angle"}.get(model["angle"])
        if angle and angle not in shot.camera_framing_and_lens.lower():
            shot.camera_framing_and_lens = f"{shot.camera_framing_and_lens.rstrip('. ')}, {angle}"