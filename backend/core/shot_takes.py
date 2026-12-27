"""
Keeps every rendered version of a shot so one can be swapped for another.

A take is the whole set of files the pipeline produced for the shot (video, trimmed video, audio
mix, QC sheet, seals), because the audio is cut to fit that exact video. The take in use lives in
the normal project folders; the others are parked in `takes/<shot_id>/<take_id>/`. Nothing is deleted.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

FOLDERS = ("raw_shots", "omni_audio", "qc_contact_sheets")
_CANDIDATE_RE = re.compile(r"_take\d+\.mp4$")

Move = tuple[Path, Path]


class TakeError(RuntimeError):
    """The take cannot be moved; the project files are unchanged."""


def move_all(moves: list[Move]) -> None:
    """Move every file, or none: on failure the ones already moved are put back."""
    done: list[Move] = []
    try:
        for source, target in moves:
            target.parent.mkdir(parents=True, exist_ok=True)
            os.replace(source, target)
            done.append((source, target))
    except OSError as exc:
        for source, target in reversed(done):
            os.replace(target, source)
        raise TakeError(f"File đang được chương trình khác mở, chưa thay đổi gì: {exc.filename}") from exc


def takes_dir(project_dir: Path, shot_id: str) -> Path:
    return project_dir / "takes" / shot_id


def live_files(project_dir: Path, shot_id: str) -> list[Path]:
    """Files of the take in use, excluding unfinished multi-take candidates."""
    return [
        path
        for folder in FOLDERS
        if (project_dir / folder).is_dir()
        for path in sorted((project_dir / folder).iterdir())
        if path.is_file()
        and path.name.startswith((f"{shot_id}.", f"{shot_id}_"))
        and not _CANDIDATE_RE.search(path.name)
    ]


def is_complete(folder: Path, shot_id: str) -> bool:
    """True when the pipeline can use these files as they are, without re-processing the video."""
    return all(
        (folder / name).is_file()
        for name in (
            f"raw_shots/{shot_id}.mp4",
            f"omni_audio/{shot_id}_tts_info.json",
            f"omni_audio/{shot_id}_master_mix.wav",
            f"qc_contact_sheets/{shot_id}_qc_grid.jpg",
        )
    )


def playable_video(folder: Path, shot_id: str) -> Path | None:
    """The version a viewer should see: trimmed, else colour-matched, else raw."""
    for suffix in ("_trimmed", "_harmonized", ""):
        path = folder / "raw_shots" / f"{shot_id}{suffix}.mp4"
        if path.is_file():
            return path
    return None


def _new_take(project_dir: Path, shot_id: str, info: dict[str, Any]) -> Path:
    root = takes_dir(project_dir, shot_id)
    numbers = [int(p.name[5:]) for p in root.glob("take_*") if p.name[5:].isdigit()] if root.is_dir() else []
    folder = root / f"take_{max(numbers, default=0) + 1:02d}"
    folder.mkdir(parents=True)
    meta = {"created_at": datetime.now(timezone.utc).isoformat(), **info}
    (folder / "take.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    return folder


def park_moves(project_dir: Path, shot_id: str, info: dict[str, Any] | None = None) -> tuple[list[Move], Path | None]:
    """Moves that park the take in use as a new take folder; empty when there is nothing to park."""
    files = live_files(project_dir, shot_id)
    if not files:
        return [], None
    folder = _new_take(project_dir, shot_id, info or {})
    return [(path, folder / path.relative_to(project_dir)) for path in files], folder


def store_candidate(project_dir: Path, shot_id: str, video: Path, info: dict[str, Any]) -> None:
    """Keep a multi-take candidate that was not chosen. It has no audio mix yet."""
    folder = _new_take(project_dir, shot_id, info)
    move_all([(video, folder / "raw_shots" / f"{shot_id}.mp4")])


def list_takes(project_dir: Path, shot_id: str) -> list[dict[str, Any]]:
    root = takes_dir(project_dir, shot_id)
    takes = []
    for folder in sorted(root.glob("take_*")) if root.is_dir() else []:
        video = playable_video(folder, shot_id)
        if video is None:
            continue
        try:
            info = json.loads((folder / "take.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            info = {}
        takes.append({"take_id": folder.name, "video": video, "complete": is_complete(folder, shot_id), **info})
    return takes


def select_take(project_dir: Path, shot_id: str, take_id: str, current_info: dict[str, Any]) -> dict[str, Any]:
    """Put a parked take in use and park the current one. Returns the selected take's description."""
    chosen = next((t for t in list_takes(project_dir, shot_id) if t["take_id"] == take_id), None)
    if chosen is None:
        raise TakeError(f"Không tìm thấy {take_id} của {shot_id}")
    folder = takes_dir(project_dir, shot_id) / take_id
    moves, parked = park_moves(project_dir, shot_id, current_info)
    moves += [
        (path, project_dir / path.relative_to(folder))
        for sub in FOLDERS
        if (folder / sub).is_dir()
        for path in (folder / sub).iterdir()
    ]
    try:
        move_all(moves)
    except TakeError:
        if parked is not None:
            shutil.rmtree(parked, ignore_errors=True)  # only our own empty folders and take.json
        raise
    shutil.rmtree(folder, ignore_errors=True)  # its media has just been moved out
    return chosen
