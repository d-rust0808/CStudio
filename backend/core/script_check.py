"""
Free checks of a script, run after every write or edit, plus the Vietnamese translation of its lines.

`check_script` only reports. Nothing is generated or blocked here: a person decides what to do.
"""

from __future__ import annotations

import asyncio
import re
from typing import Any, Awaitable, Callable

from pydantic import BaseModel, Field

from backend.core.agy_cli import agy_model, ask_agy, find_agy
from backend.core.continuity_engine import ContinuityEngine, EpisodeProject, ShotSpec
from backend.core.shot_progression import _FLOW_UNSAFE_RE
from backend.core.subtitle_sync import _is_valid_vietnamese_subtitle

MAX_ACTION_CHARS = 600
MAX_FRAMING_CHARS = 300
MAX_SPEECH_SECONDS = 15.0  # longest clip Google Flow makes
_TRANSLATE_BATCH = 40

Notify = Callable[[str, str], Awaitable[None]]


def spoken_text(shot: ShotSpec) -> str:
    return (shot.spoken_dialogue_en or "").strip() or " || ".join(
        (turn.get("line") or "").strip() for turn in shot.dialogue_turns
    ).strip(" |")


def speech_seconds(line: str) -> float:
    syllables, breaks = ContinuityEngine.estimate_english_syllables_and_breaks(line)
    return 1.9 + syllables / 3.45 + 0.35 * breaks


def _plain(line: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", "", line.lower()).strip()


def check_script(project: EpisodeProject) -> dict[str, Any]:
    issues: list[dict[str, str]] = []

    def report(shot: ShotSpec, severity: str, code: str, message: str) -> None:
        issues.append({"shot_id": shot.shot_id, "severity": severity, "code": code, "message": message})

    seen: set[str] = set()
    previous_line = ""
    for shot in project.shots:
        state = shot.world_state_start
        cast = list(state.character_positions)
        line = spoken_text(shot)
        if shot.shot_id in seen:
            report(shot, "error", "duplicate_id", "Trùng mã shot")
        seen.add(shot.shot_id)
        if not shot.primary_single_action.strip():
            report(shot, "error", "no_action", "Chưa có hành động")
        if unknown := [cid for cid in cast if cid not in project.characters]:
            report(shot, "error", "unknown_character", f"Nhân vật không có trong danh sách: {', '.join(unknown)}")
        if state.active_location_id not in project.locations:
            report(shot, "error", "unknown_location", f"Bối cảnh không có trong danh sách: {state.active_location_id}")
        if line and shot.speaking_character_id and shot.speaking_character_id not in cast:
            report(shot, "warning", "speaker_not_in_frame", "Người nói không có mặt trong khung hình")
        if line and not shot.speaking_character_id and len(shot.dialogue_turns) < 2:
            report(shot, "error", "no_speaker", "Có thoại nhưng chưa ghi ai nói")

        if len(shot.primary_single_action) > MAX_ACTION_CHARS:
            report(shot, "warning", "action_too_long", f"Hành động dài {len(shot.primary_single_action)} ký tự, Flow dễ bỏ sót")
        if len(shot.camera_framing_and_lens) > MAX_FRAMING_CHARS:
            report(shot, "warning", "framing_too_long", "Mô tả khung hình quá dài")
        if line and (needed := speech_seconds(line)) > MAX_SPEECH_SECONDS:
            report(shot, "error", "speech_too_long", f"Thoại cần khoảng {needed:.0f} giây, một video chỉ tối đa 15 giây")

        visual = f"{shot.primary_single_action} {shot.progression_during} {shot.progression_end}"
        if found := _FLOW_UNSAFE_RE.search(f"{visual} {line}"):
            report(shot, "warning", "unsafe_word", f"Từ “{found.group(0)}” dễ bị Google Flow chặn")
        if len(cast) == 1:
            for cid, character in project.characters.items():
                first_name = character.name.split()[0] if character.name.split() else ""
                if cid not in cast and len(first_name) >= 3 and re.search(rf"\b{re.escape(first_name)}\b", visual):
                    report(shot, "warning", "name_leak", f"Nhắc {character.name} trong khi người này không ở trong khung hình")
        if line and _plain(line) == previous_line:
            report(shot, "warning", "repeated_line", "Thoại lặp lại y hệt shot trước")
        previous_line = _plain(line)
        if line and not _is_valid_vietnamese_subtitle(shot.spoken_dialogue_vi, line):
            report(shot, "warning", "no_translation", "Chưa có bản dịch tiếng Việt")
    return {
        "checked": len(project.shots),
        "errors": sum(i["severity"] == "error" for i in issues),
        "warnings": sum(i["severity"] == "warning" for i in issues),
        "issues": issues,
    }


class _Line(BaseModel):
    id: str
    vi: str = Field(description="Natural spoken Vietnamese with full diacritics")


class _Translation(BaseModel):
    lines: list[_Line] = Field(min_length=1, description="One entry for every id in the list")


async def fill_translations(project: EpisodeProject, notify: Notify | None = None) -> int:
    """Translate whatever has no valid Vietnamese yet. Never raises; returns how many were filled in."""
    wanted: dict[str, str] = {}
    if not _is_valid_vietnamese_subtitle(project.title_vi, project.title):
        wanted["title"] = project.title
    if not _is_valid_vietnamese_subtitle(project.logline_vi, project.logline):
        wanted["logline"] = project.logline
    for shot in project.shots:
        line = spoken_text(shot)
        if line and not _is_valid_vietnamese_subtitle(shot.spoken_dialogue_vi, line):
            wanted[shot.shot_id] = line
    wanted = {key: text for key, text in wanted.items() if text.strip()}
    if not wanted or find_agy() is None:
        return 0

    speakers = {s.shot_id: s.speaking_character_id or "" for s in project.shots}
    cast = "\n".join(f"- {cid}: {c.name}, {c.age_appearance}" for cid, c in project.characters.items())
    items = list(wanted.items())
    done: dict[str, str] = {}
    errors: list[str] = []
    limit = asyncio.Semaphore(4)

    async def translate(batch: list[tuple[str, str]]) -> None:
        prompt = (
            "Translate these film lines into Vietnamese subtitles. Keep the meaning, the bite and the emotion; write "
            "what a Vietnamese person would really say. Choose pronouns from who speaks to whom and keep them "
            "consistent. Keep people's names. Keep it short enough to read while the line is spoken. Keep ' || ' "
            "between speakers where it appears. Put the finished lines straight into `lines`.\n"
            f"Film: {project.title}. {project.logline}\nCharacters:\n{cast}\nLines (id | speaker | text):\n"
            + "\n".join(f"{key} | {speakers.get(key, '')} | {text}" for key, text in batch)
        )
        try:
            async with limit:
                answer = await ask_agy(prompt, _Translation, model=agy_model("writer"), timeout_sec=300.0)
        except Exception as exc:
            errors.append(f"{type(exc).__name__}: {str(exc)[:160]}")
            return
        for item in answer.lines:
            if item.id in wanted and _is_valid_vietnamese_subtitle(item.vi, wanted[item.id]):
                done[item.id] = item.vi.strip()

    await asyncio.gather(
        *(translate(items[i : i + _TRANSLATE_BATCH]) for i in range(0, len(items), _TRANSLATE_BATCH))
    )
    project.title_vi = done.pop("title", project.title_vi)
    project.logline_vi = done.pop("logline", project.logline_vi)
    for shot in project.shots:
        shot.spoken_dialogue_vi = done.get(shot.shot_id, shot.spoken_dialogue_vi)
    if notify is not None:
        missing = sum(key not in done for key in wanted if key not in ("title", "logline"))
        await notify(
            "translation_incomplete" if missing else "translation_ready",
            f"Đã dịch {len(done)} câu thoại sang tiếng Việt"
            + (f", còn thiếu {missing} câu. {'; '.join(errors[:2])}" if missing else "."),
        )
    return len(done)