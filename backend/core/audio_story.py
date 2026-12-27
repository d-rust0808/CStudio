"""
A long narrated video made from shots that already exist: no new images or videos are generated.

Whisper (on this computer) finds the sentences, the AI picks a fitting finished shot for every few seconds,
a person may swap any of them, and the result is rendered under the untouched narration.
"""

from __future__ import annotations

import asyncio
import json
import math
import re
import subprocess
import threading
import uuid
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from backend.config import CONFIG
from backend.core import shot_takes
from backend.core.agy_cli import agy_model, ask_agy
from backend.core.continuity_engine import ContinuityEngine
from backend.core.loudness import loudnorm
from backend.core.script_check import spoken_text
from backend.nle_editor.nvenc_renderer import NvencMasterRenderer

MIN_SECONDS, MAX_SECONDS = 3.0, 8.0
_BATCH = 40
_MAX_CLIPS_SHOWN = 300
FPS = 24


class AudioStoryError(RuntimeError):
    """Shown to the user."""


class _Pick(BaseModel):
    slot: int
    clip: int


class _Picks(BaseModel):
    picks: list[_Pick] = Field(min_length=1, description="One entry for every slot")


def _duration(path: Path) -> float:
    answer = subprocess.run(
        [CONFIG.ffprobe_bin, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, timeout=60,
    )  # fmt: skip
    try:
        return float(answer.stdout.strip())
    except ValueError as exc:
        raise AudioStoryError("Không đọc được file âm thanh") from exc


def make_slots(sentences: list[dict[str, Any]], total: float) -> list[dict[str, Any]]:
    """Cut the whole narration into pieces of 3-8 s, changing picture between sentences where possible."""
    slots: list[dict[str, Any]] = []
    begin, words = 0.0, []

    def add(end: float, text: str) -> None:
        nonlocal begin
        parts = max(1, math.ceil((end - begin) / MAX_SECONDS - 1e-6))
        step = (end - begin) / parts
        for _ in range(parts):
            slots.append({"start": round(begin, 3), "seconds": round(step, 3), "text": text})
            begin += step

    for index, sentence in enumerate(sentences):
        words.append(sentence["text"])
        # Hold the picture through the pause, up to where the next sentence starts.
        end = sentences[index + 1]["start"] if index + 1 < len(sentences) else total
        if end - begin >= MIN_SECONDS and (total - end >= MIN_SECONDS or end == total):
            add(end, " ".join(words).strip())
            words = []
    if total - begin > 0.05:
        if total - begin < MIN_SECONDS and slots and slots[-1]["seconds"] + total - begin <= MAX_SECONDS:
            slots[-1]["seconds"] = round(total - slots[-1]["start"], 3)
        else:
            add(total, " ".join(words).strip())
    return [{**slot, "number": number} for number, slot in enumerate(slots, 1)]


def collect_clips(root: Path) -> list[dict[str, Any]]:
    """Every finished shot of every episode."""
    clips = []
    for bible in sorted(root.glob("*/episode_bible.json")):
        try:
            project = ContinuityEngine(bible.parent).load_project()
        except (OSError, ValueError):
            continue
        for shot in project.shots:
            video = shot_takes.playable_video(bible.parent, shot.shot_id)
            if video is None:
                continue
            place = project.locations.get(shot.world_state_start.active_location_id)
            people = [project.characters[c].name for c in shot.world_state_start.character_positions if c in project.characters]
            clips.append(
                {
                    "path": video.relative_to(root).as_posix(),
                    "label": f"{bible.parent.name} {shot.shot_id}",
                    "text": f"{', '.join(people) or 'no people'} | {place.name if place else ''} | {shot.primary_single_action}",
                    "talking": bool(spoken_text(shot)),
                }
            )
    return clips


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"\w+", text.lower()) if len(w) > 3}


def choose_without_ai(slots: list[dict[str, Any]], clips: list[dict[str, Any]]) -> None:
    """Fill slots without a clip: shared words first, then the least used, never the same twice in a row."""
    used: dict[str, int] = {}
    for slot in slots:
        if slot.get("clip"):
            used[slot["clip"]] = used.get(slot["clip"], 0) + 1
    for index, slot in enumerate(slots):
        if slot.get("clip"):
            continue
        near = {s.get("clip") for s in slots[max(0, index - 1) : index + 2]}
        words = _tokens(slot["text"])
        best = min(
            clips,
            key=lambda c: (c["path"] in near, used.get(c["path"], 0), -len(words & _tokens(c["text"])), c["talking"]),
        )
        slot["clip"], slot["label"] = best["path"], best["label"]
        used[best["path"]] = used.get(best["path"], 0) + 1


class AudioStories:
    _whisper: Any = None
    _whisper_lock = threading.Lock()

    def __init__(self, root: Path, renderer: NvencMasterRenderer) -> None:
        self._root, self._renderer = root, renderer
        self.folder = root / "_audio_stories"
        self._running: dict[str, asyncio.Task[None]] = {}

    def _file(self, story_id: str) -> Path:
        if not story_id.isalnum():
            raise AudioStoryError("Mã truyện không hợp lệ")
        return self.folder / story_id / "story.json"

    def load(self, story_id: str) -> dict[str, Any]:
        try:
            data = json.loads(self._file(story_id).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise AudioStoryError("Không có truyện này") from exc
        if data["status"] in ("preparing", "rendering") and story_id not in self._running:
            data.update(status="ready" if data["slots"] else "failed", error="Backend đã tắt giữa chừng")
        return data

    def _save(self, data: dict[str, Any]) -> None:
        self._file(data["id"]).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def list(self) -> list[dict[str, Any]]:
        ids = [p.parent.name for p in self.folder.glob("*/story.json")] if self.folder.is_dir() else []
        return [{k: v for k, v in self.load(i).items() if k != "slots"} for i in ids]

    def new_folder(self) -> tuple[str, Path]:
        story_id = uuid.uuid4().hex[:12]
        folder = self.folder / story_id
        folder.mkdir(parents=True)
        return story_id, folder

    def _start(self, data: dict[str, Any], work: Any) -> dict[str, Any]:
        self._save(data)

        async def guarded() -> None:
            try:
                await work(data)
            except Exception as exc:
                data.update(status="ready" if data["slots"] else "failed", error=f"{type(exc).__name__}: {str(exc)[:300]}")
            self._save(data)

        task = asyncio.create_task(guarded())
        self._running[data["id"]] = task
        task.add_done_callback(lambda _t: self._running.pop(data["id"], None))
        return data

    def prepare(self, story_id: str, name: str, audio: Path) -> dict[str, Any]:
        if not collect_clips(self._root):
            raise AudioStoryError("Kho chưa có shot nào đã quay xong để ghép")
        data = {
            "id": story_id, "name": name, "audio": audio.name, "status": "preparing",
            "error": "", "slots": [], "video": None,
        }  # fmt: skip
        return self._start(data, self._prepare)

    async def _prepare(self, data: dict[str, Any]) -> None:
        audio = self._file(data["id"]).parent / data["audio"]
        total = await asyncio.to_thread(_duration, audio)
        slots = make_slots(await asyncio.to_thread(self._transcribe, audio), total)
        clips = await asyncio.to_thread(collect_clips, self._root)
        error = await self._choose_with_ai(slots, clips)
        choose_without_ai(slots, clips)
        data.update(slots=slots, status="ready", error=error)

    @classmethod
    def _transcribe(cls, audio: Path) -> list[dict[str, Any]]:
        with cls._whisper_lock:
            if cls._whisper is None:
                from faster_whisper import WhisperModel

                # Multilingual, unlike the English model used for the films.
                cls._whisper = WhisperModel("small", device="cpu", compute_type="int8", cpu_threads=8)
            segments, _ = cls._whisper.transcribe(str(audio), vad_filter=True)
            return [{"start": s.start, "end": s.end, "text": s.text.strip()} for s in segments]

    async def _choose_with_ai(self, slots: list[dict[str, Any]], clips: list[dict[str, Any]]) -> str:
        shown = sorted(clips, key=lambda c: c["talking"])[:_MAX_CLIPS_SHOWN]
        listing = "\n".join(f"{n}. {'[talking] ' if c['talking'] else ''}{c['text'][:150]}" for n, c in enumerate(shown, 1))
        errors = []
        previous = 0
        for i in range(0, len(slots), _BATCH):
            part = slots[i : i + _BATCH]
            prompt = (
                "Illustrate a narrated story with existing film clips. For every slot choose the clip whose picture and "
                "mood fit what is being told. Never use the same clip in neighbouring slots and spread the choice widely. "
                "Prefer clips not marked [talking], since moving lips distract from the narrator.\n"
                f"Clips:\n{listing}\n\nLast clip used before this part: {previous or 'none'}\nSlots:\n"
                + "\n".join(f"{s['number']}. {s['text'][:240]}" for s in part)
            )
            try:
                answer = await ask_agy(prompt, _Picks, model=agy_model("writer"), timeout_sec=300.0)
            except Exception as exc:
                errors.append(str(exc)[:160])
                continue
            chosen = {p.slot: p.clip for p in answer.picks if 1 <= p.clip <= len(shown)}
            for slot in part:
                number = chosen.get(slot["number"])
                if number and number != previous:
                    slot.update(clip=shown[number - 1]["path"], label=shown[number - 1]["label"])
                    previous = number
        return f"AI chưa chọn được hết, phần còn lại ghép tự động: {errors[0]}" if errors else ""

    def swap(self, story_id: str, number: int) -> dict[str, Any]:
        """Show another clip in this place."""
        data = self.load(story_id)
        if data["status"] != "ready":
            raise AudioStoryError("Truyện đang được xử lý")
        slot = next((s for s in data["slots"] if s["number"] == number), None)
        if slot is None:
            raise AudioStoryError("Không có đoạn này")
        seen = {slot["clip"], *slot.get("rejected", [])}
        clips = collect_clips(self._root)
        others = [c for c in clips if c["path"] not in seen]
        if not others:
            seen, others = {slot["clip"]}, [c for c in clips if c["path"] != slot["clip"]]
        if not others:
            raise AudioStoryError("Kho không còn shot nào khác")
        slot.update(clip=None, rejected=sorted(seen))
        choose_without_ai(data["slots"], others)
        self._save(data)
        return data

    def render(self, story_id: str) -> dict[str, Any]:
        data = self.load(story_id)
        if data["status"] != "ready":
            raise AudioStoryError("Truyện chưa sẵn sàng để xuất")
        data.update(status="rendering", error="")
        return self._start(data, self._render)

    async def _render(self, data: dict[str, Any]) -> None:
        await asyncio.to_thread(self._render_now, data)
        data["status"] = "ready"

    def _render_now(self, data: dict[str, Any]) -> None:
        folder = self._file(data["id"]).parent
        parts = folder / "parts"
        parts.mkdir(exist_ok=True)
        names = []
        frame = 0
        for slot in data["slots"]:
            # Whole frames counted from the start, so rounding never adds up to a drift.
            end = round((slot["start"] + slot["seconds"]) * FPS)
            source, count = self._root / slot["clip"], end - frame
            frame = end
            if not source.is_file():
                raise AudioStoryError(f"Đoạn {slot['number']} dùng một shot không còn trong kho, hãy đổi cảnh")
            name = f"{slot['number']:04d}.mp4"
            command = [
                CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(source), "-an",
                "-vf", f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,fps={FPS}",
                "-frames:v", str(count), *self._renderer._video_encoder_args(), "-pix_fmt", "yuv420p", str(parts / name),
            ]  # fmt: skip
            subprocess.run(command, check=True, capture_output=True, timeout=300)
            names.append(name)
        listing = parts / "list.txt"
        listing.write_text("".join(f"file '{n}'\n" for n in names), encoding="utf-8")
        output = folder / "story.mp4"
        command = [
            CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
            "-i", str(folder / data["audio"]), "-map", "0:v", "-map", "1:a", "-c:v", "copy",
            "-af", loudnorm(CONFIG.audio_target_lufs, CONFIG.audio_true_peak),
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output),
        ]  # fmt: skip
        subprocess.run(command, check=True, capture_output=True, timeout=3600)
        for name in [*names, "list.txt"]:
            (parts / name).unlink(missing_ok=True)
        data["video"] = output.relative_to(self._root).as_posix()