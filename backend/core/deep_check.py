"""
On request, or for shots the free checks flagged: the AI watches the real clip and listens to its sound.

The free checks (OpenCV, face matching, Whisper) stay the first filter. Results live in
deep_checks.json and are shown only while the shot still uses the video that was watched.
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from backend.config import CONFIG
from backend.core import shot_takes
from backend.core.agy_cli import AgyCliError, agy_model, ask_agy
from backend.core.continuity_engine import EpisodeProject, ShotSpec
from backend.core.script_check import spoken_text

FILE = "deep_checks.json"
MAX_SECONDS = 15
_write_lock = asyncio.Lock()


class DeepVerdict(BaseModel):
    watched_video: bool = Field(description="True only if you really saw the moving video")
    heard_audio: bool = Field(description="True only if you really heard the sound, not guessed it from the script")
    heard_words: str = Field(description="The words you heard, verbatim; empty if none or if you could not listen")
    last_word_cut_off: bool = Field(description="True if the final spoken word is cut or missing its ending")
    lips_match: bool = Field(description="True if the speaker's lips fit the words, or nobody speaks")
    motion_problem: str = Field(description="Freeze, jump, morphing or distortion with its time, in Vietnamese; empty if none")
    camera_note: str = Field(description="What the camera really does, in Vietnamese, at most 12 words")
    verdict: str = Field(description="One plain Vietnamese sentence: is this shot good enough to publish, and why")
    usable: bool


def _path(project_dir: Path) -> Path:
    return project_dir / FILE


def read_all(project_dir: Path) -> dict[str, Any]:
    try:
        data = json.loads(_path(project_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def current(checks: dict[str, Any], shot_id: str, video: Path | None) -> dict[str, Any] | None:
    """The result for the video in use, or None when it was about an older one."""
    entry = checks.get(shot_id)
    if entry and video is not None and entry.get("video_mtime") == video.stat().st_mtime_ns:
        return entry
    return None


def _cut_media(video: Path, folder: Path) -> list[tuple[Path, str]]:
    clip, sound = folder / "clip.mp4", folder / "sound.wav"
    base = [CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-i", str(video), "-t", str(MAX_SECONDS)]
    subprocess.run(
        [*base, "-vf", "scale=-2:540", "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-c:a", "aac", str(clip)],
        check=True, capture_output=True, timeout=90,
    )  # fmt: skip
    files = [(clip, "The shot, with sound. Watch it from start to end.")]
    if subprocess.run([*base, "-vn", "-ac", "1", "-ar", "16000", str(sound)], capture_output=True, timeout=60).returncode == 0:
        files.append((sound, "Only the sound of the same shot. Listen to the last word."))
    return files


async def deep_check(project_dir: Path, project: EpisodeProject, shot: ShotSpec) -> dict[str, Any]:
    video = shot_takes.playable_video(project_dir, shot.shot_id)
    if video is None:
        raise AgyCliError("Shot này chưa có video")
    mtime = video.stat().st_mtime_ns
    line = spoken_text(shot)
    speaker = project.characters.get(shot.speaking_character_id or "")
    prompt = (
        "You are the final quality inspector of a film. Judge only what you see and hear in the attached files. "
        "If you cannot play the video or the sound, say so in watched_video / heard_audio instead of guessing.\n"
        f"Scripted action: {shot.primary_single_action}\nScripted camera: {shot.camera_movement}\n"
        + (f'{speaker.name if speaker else "Someone"} should say: "{line}"' if line else "Nobody should speak.")
    )
    with tempfile.TemporaryDirectory(prefix="cstudio_deep_", ignore_cleanup_errors=True) as tmp:
        files = await asyncio.to_thread(_cut_media, video, Path(tmp))
        verdict = await ask_agy(prompt, DeepVerdict, files=files, model=agy_model("vision"), timeout_sec=240.0)
    entry = {
        **verdict.model_dump(),
        "video_mtime": mtime,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    async with _write_lock:
        checks = read_all(project_dir)
        checks[shot.shot_id] = entry
        _path(project_dir).write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    return entry


async def deep_check_many(project_dir: Path, project: EpisodeProject, shot_ids: list[str]) -> list[str]:
    """Check several shots, three at a time. Returns what went wrong, one line per failed check."""
    limit = asyncio.Semaphore(3)

    async def one(shot: ShotSpec) -> str | None:
        async with limit:
            try:
                await deep_check(project_dir, project, shot)
            except Exception as exc:
                return f"{shot.shot_id}: {str(exc)[:160]}"
        return None

    results = await asyncio.gather(*(one(s) for s in project.shots if s.shot_id in shot_ids))
    return [r for r in results if r]