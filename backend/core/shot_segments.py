"""
Segments: two or three neighbouring shots filmed as one 8-15 s video.

One video keeps the acting, light and voices continuous over the cut and costs one render instead of
several. Afterwards the clip is split at its cuts into the usual raw_shots/<shot_id>.mp4 files, so the
checks, takes, re-renders and the edit still work per shot. A segment that cannot be split is not
retried: its shots are filmed one by one, like shots that were never grouped.
"""

from __future__ import annotations

import json
import math
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from backend.config import CONFIG
from backend.core.continuity_engine import ContinuityEngine, ContinuityMode, EpisodeProject, ShotSpec

MAX_SHOTS = 3
MAX_SECONDS = 15  # longest clip Google Flow makes
MAX_REFERENCES = 4  # images + characters; the most the single-shot path already attaches
MIN_PIECE_SECONDS = 3.5  # the video gate rejects anything under 3.35 s
_SILENT_SECONDS = 4.0
_CUT_MIN_CHANGE = 12.0  # mean pixel change (0-255) between two frames
_CUT_RATIO = 4.0  # and this many times the change around it


class SegmentError(RuntimeError):
    """The clip cannot be divided into its shots."""


@dataclass(frozen=True)
class Segment:
    shots: tuple[ShotSpec, ...]
    seconds: tuple[float, ...]
    image_of: tuple[int, ...]  # per shot: index into `image_shots`
    image_shots: tuple[ShotSpec, ...]  # shots whose keyframe is attached
    cast: tuple[str, ...]

    @property
    def segment_id(self) -> str:
        return f"{self.shots[0].shot_id}__{self.shots[-1].shot_id}"

    @property
    def shot_ids(self) -> list[str]:
        return [s.shot_id for s in self.shots]

    @property
    def total_seconds(self) -> int:
        return math.ceil(sum(self.seconds))


# ---- which shots go together ----------------------------------------------------------------------


def _line(shot: ShotSpec) -> str:
    return (shot.spoken_dialogue_en or shot.offscreen_narration_en or "").strip().strip('"')


def _cast(shot: ShotSpec) -> list[str]:
    return list(shot.world_state_start.character_positions)


def _seconds(shot: ShotSpec) -> float:
    line = _line(shot)
    if not line:
        return _SILENT_SECONDS
    syllables, breaks = ContinuityEngine.estimate_english_syllables_and_breaks(line)
    return max(_SILENT_SECONDS, round(1.9 + syllables / 3.45 + 0.35 * breaks, 1))


def _can_group(project: EpisodeProject, shot: ShotSpec) -> bool:
    cast = _cast(shot)
    return (
        1 <= len(cast) <= 2
        and all(cid in project.characters for cid in cast)
        and len(shot.dialogue_turns) < 2
        and shot.continuity_mode not in (ContinuityMode.CONTINUOUS_ACTION_BRIDGE, ContinuityMode.INSERT_DETAIL_CUT)
    )


def _build(shots: list[ShotSpec]) -> Segment | None:
    """The segment for these shots, or None when they do not fit in one video."""
    image_of: list[int] = []
    images: list[ShotSpec] = []
    for shot in shots:
        cast = _cast(shot)
        # The same person alone again is the same camera position, so the first image serves both.
        same = next((i for i, s in enumerate(images) if len(cast) == 1 and _cast(s) == cast), None)
        if same is None:
            images.append(shot)
            same = len(images) - 1
        image_of.append(same)
    speakers = [s.speaking_character_id for s in shots if _line(s) and s.speaking_character_id]
    cast = tuple(dict.fromkeys([*speakers, *(cid for s in shots for cid in _cast(s))]))
    seconds = tuple(_seconds(s) for s in shots)
    if len(images) + len(cast) > MAX_REFERENCES or math.ceil(sum(seconds)) > MAX_SECONDS:
        return None
    return Segment(tuple(shots), seconds, tuple(image_of), tuple(images), cast)


def plan_segments(project: EpisodeProject) -> list[Segment]:
    segments: list[Segment] = []
    current: list[ShotSpec] = []
    built: Segment | None = None

    def close() -> None:
        nonlocal current, built
        if built is not None:
            segments.append(built)
        current, built = [], None

    for shot in project.shots:
        if not _can_group(project, shot):
            close()
            continue
        if current:
            before, now = current[-1].world_state_start, shot.world_state_start
            together = (
                len(current) < MAX_SHOTS
                and before.camera_axis_180_line == now.camera_axis_180_line
                and before.active_location_id == now.active_location_id
                and _cast(current[-1]) != _cast(shot)  # otherwise the cut would be a jump cut
            )
            grown = _build([*current, shot]) if together else None
            if grown is not None:
                current.append(shot)
                built = grown
                continue
            close()
        current = [shot]
    close()
    return segments


# ---- what Google Flow is asked for ----------------------------------------------------------------


def _voice(project: EpisodeProject, cid: str) -> str:
    timbre = (project.characters[cid].voice_timbre_prompt or "").lower()
    if "female" in timbre:
        return " in a clear adult female voice"
    return " in a deep adult male baritone voice" if "male" in timbre or "baritone" in timbre else ""


def build_segment_prompt(project: EpisodeProject, segment: Segment, engine: ContinuityEngine) -> str:
    from backend.core.screenplay_fountain import enforce_filmable_action_verbs
    from backend.core.shot_progression import progression_sentence, strip_filler

    first = segment.shots[0]
    place = project.locations.get(first.world_state_start.active_location_id)
    names = {cid: project.characters[cid].name for cid in segment.cast}
    parts = [
        f"One continuous {segment.total_seconds}-second live-action scene"
        + (f" in {place.name}" if place else "")
        + f", filmed as {len(segment.shots)} camera shots joined by instant hard cuts. "
        "Time flows without a pause across every cut. Faces, hairstyles, wardrobe, room and lighting stay "
        "identical to the attached images in all shots."
    ]
    start = 0.0
    for number, (shot, seconds, image) in enumerate(zip(segment.shots, segment.seconds, segment.image_of), 1):
        people = _cast(shot)
        action = enforce_filmable_action_verbs(strip_filler(shot.primary_single_action)).strip().rstrip(".")
        text = (
            f"Shot {number} [{start:.0f}s-{start + seconds:.0f}s], composed exactly like attached image {image + 1}: "
            f"{shot.camera_framing_and_lens.strip().rstrip('.')}, {shot.camera_movement.strip().rstrip('.')}. "
            f"Only {' and '.join(names[cid] for cid in people)} in frame. {action}. "
            f"{progression_sentence(project, shot)}"
        ).strip()
        line, speaker = _line(shot), shot.speaking_character_id or ""
        if line and speaker in names:
            quiet = [names[cid] for cid in people if cid != speaker]
            text += (
                f' ONLY {names[speaker]} speaks{_voice(project, speaker)}: "{line}"'
                + (f", while {' and '.join(quiet)} listens with lips closed" if quiet else "")
                + ". The line starts after the shot begins and ends before the shot ends."
            )
        else:
            text += " Nobody speaks in this shot; all lips stay closed."
        parts.append(text)
        start += seconds
        if number < len(segment.shots):
            parts.append(f"Instant hard cut at {start:.0f}s.")
    if engine.is_location_night_exterior(place, first.world_state_start.time_of_day_and_weather):
        parts.append("Dark night sky, zero daylight.")
    parts.append(
        f"Exactly {len(segment.shots)} shots, no other cuts, no fades or dissolves. Nobody looks into the lens. "
        "Natural room sound, no background music, no subtitles or on-screen text."
    )
    return " ".join(parts)


# ---- dividing the finished clip -------------------------------------------------------------------


def find_cuts(video: Path) -> tuple[list[int], int, float]:
    """Frame numbers where a new shot begins, the number of frames, and the frame rate."""
    capture = cv2.VideoCapture(str(video))
    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
    changes: list[float] = []
    previous: np.ndarray | None = None
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA).astype(np.float32)
        changes.append(0.0 if previous is None else float(np.mean(np.abs(small - previous))))
        previous = small
    capture.release()
    if fps < 1 or len(changes) < 2:
        raise SegmentError("không đọc được video")
    cuts = []
    for i in range(1, len(changes)):
        around = changes[max(1, i - 12) : i] + changes[i + 1 : i + 13]
        usual = float(np.median(around)) if around else 0.0
        if changes[i] >= _CUT_MIN_CHANGE and changes[i] >= _CUT_RATIO * max(usual, 0.5):
            cuts.append(i)
    return cuts, len(changes), fps


def split_segment(video: Path, targets: list[Path]) -> list[float]:
    """Write one file per shot, or none. Returns the times of the cuts."""
    cuts, frames, fps = find_cuts(video)
    if len(cuts) != len(targets) - 1:
        raise SegmentError(f"cần {len(targets) - 1} điểm cắt nhưng thấy {len(cuts)}")
    edges = [0, *cuts, frames]
    lengths = [(b - a) / fps for a, b in zip(edges, edges[1:])]
    if min(lengths) < MIN_PIECE_SECONDS:
        raise SegmentError(f"có shot chỉ dài {min(lengths):.1f} giây")
    pieces = [t.with_name(f"{t.stem}.part.mp4") for t in targets]
    try:
        for piece, begin, length in zip(pieces, edges, lengths):
            piece.parent.mkdir(parents=True, exist_ok=True)
            # -ss after -i decodes from the start, which keeps picture and sound aligned to the frame.
            command = [
                CONFIG.ffmpeg_bin, "-y", "-threads", str(CONFIG.max_cpu_workers), "-i", str(video),
                "-ss", f"{begin / fps:.5f}", "-t", f"{length:.5f}",
                "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
                "-c:a", "aac", "-b:a", "192k", str(piece),
            ]  # fmt: skip
            subprocess.run(command, check=True, capture_output=True, timeout=120)
        for piece, target in zip(pieces, targets):
            os.replace(piece, target)
    except (OSError, subprocess.SubprocessError) as exc:
        for target in targets:
            target.unlink(missing_ok=True)
        raise SegmentError(f"tách video lỗi: {exc}") from exc
    finally:
        for piece in pieces:
            piece.unlink(missing_ok=True)
    return [round(c / fps, 2) for c in cuts]


# ---- what happened to each segment ----------------------------------------------------------------


class SegmentLog:
    """segments/manifest.json: a segment listed here has had its one attempt."""

    def __init__(self, project_dir: Path) -> None:
        self.folder = project_dir / "segments"
        self._path = self.folder / "manifest.json"
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        self.entries: dict[str, dict[str, Any]] = data if isinstance(data, dict) else {}

    def clip(self, segment_id: str) -> Path:
        return self.folder / f"{segment_id}.mp4"

    def _save(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        self._path.write_text(json.dumps(self.entries, ensure_ascii=False, indent=2), encoding="utf-8")

    def record(self, segment: Segment, **result: Any) -> None:
        self.entries[segment.segment_id] = {"shots": segment.shot_ids, "reshot": [], **result}
        self._save()

    def mark_reshot(self, shot_id: str) -> None:
        """The shot is being filmed on its own, so it no longer comes from its segment."""
        for entry in self.entries.values():
            if shot_id in entry["shots"] and shot_id not in entry["reshot"]:
                entry["reshot"].append(shot_id)
                self._save()

    def forget(self, shot_ids: list[str]) -> list[Path]:
        """Allow a new attempt where every shot is made again. Returns the clips that are now old."""
        old = []
        for segment_id, entry in list(self.entries.items()):
            if set(entry["shots"]) <= set(shot_ids):
                del self.entries[segment_id]
                old.append(self.clip(segment_id))
        if old:
            self._save()
        for shot_id in shot_ids:
            self.mark_reshot(shot_id)
        return old

    def not_worth_it(self) -> bool:
        """True once grouping has wasted at least two renders and more than it saved."""
        wasted = sum(1 for e in self.entries.values() if not e.get("ok") or len(e["reshot"]) == len(e["shots"]))
        return wasted >= 2 and wasted > len(self.entries) - wasted

    def partners(self, shot_id: str) -> list[str]:
        """Shots that share one video with this one."""
        for entry in self.entries.values():
            if entry.get("ok") and shot_id in entry["shots"] and shot_id not in entry["reshot"]:
                return [s for s in entry["shots"] if s != shot_id]
        return []

    def tried(self, segment: Segment) -> bool:
        return any(set(e["shots"]) & set(segment.shot_ids) for e in self.entries.values())
