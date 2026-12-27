"""
Make a whole film from a finished script with the Telegram bot only: characters, places, keyframes, videos.


Files go where the studio keeps them, and whatever exists already is not made again, so a stopped run goes on.
    python -m backend.core.bot_film <project_id> [all|assets|cut|scene_01,scene_02]
"""

from __future__ import annotations

import asyncio
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel, Field

from backend.config import CONFIG
from backend.core.agy_cli import agy_model, ask_agy
from backend.core.continuity_engine import ContinuityEngine, EpisodeProject, ShotSpec
from backend.core.in_step import must_be_in_step
from backend.core.loudness import loudnorm
from backend.core.script_check import spoken_text
from backend.providers.base import ProviderError
from backend.providers.bot_studio import MAX_CAPTION, BotStudio, Refused

_LOOK = "Photorealistic live-action film still, natural skin, realistic light, 16:9, no text, no watermark."


def _short(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0].rstrip(",;:")


def _person(project: EpisodeProject, cid: str) -> str:
    c = project.characters[cid]
    looks = re.sub(r"\([^)]*\)", "", c.age_appearance)
    return f"{_short(looks, 260)}. Wearing {_short(c.locked_wardrobe, 220)}"


def _cast(project: EpisodeProject, shot: ShotSpec) -> list[str]:
    return [c for c in shot.world_state_start.character_positions if c in project.characters]


def character_prompt(project: EpisodeProject, cid: str) -> str:
    return _short(
        "Character reference sheet of ONE person on a plain light-gray studio background. Left half: head-and-shoulders "
        "portrait, eyes to camera. Right half: the same person standing, full body head to shoes, relaxed empty hands. "
        f"Identical face, hair and clothes in both. {_person(project, cid)}. {_LOOK}",
        MAX_CAPTION,
    )


def place_prompt(project: EpisodeProject, lid: str) -> str:
    place = project.locations[lid]
    return _short(
        f"Empty room, no people. {place.architectural_layout} Light: {_short(place.lighting_key_and_color_temp, 160)}. "
        f"Well kept and clean, only lightly worn, clear surfaces, no clutter. "
        "A film set seen from standing height: wide open floor in the foreground and middle, enough for two people to stand "
        "and walk; furniture only along the walls, nothing blocks the front of the picture. 35mm lens, eye level. {_LOOK}",
        MAX_CAPTION,
    )


def keyframe_prompt(project: EpisodeProject, shot: ShotSpec) -> str:
    cast = _cast(project, shot)
    names = [project.characters[c].name for c in cast]
    refs = " ".join(f"Picture {n} is {name}." for n, name in enumerate(names, 2))
    where = "; ".join(f"{project.characters[c].name}: {_short(shot.world_state_start.character_positions[c], 90)}" for c in cast)
    return _short(
        f"Picture 1 is the room. {refs} Create one film frame of this moment inside that room: "
        f"{_short(shot.primary_single_action, 260)}. Framing: {_short(shot.camera_framing_and_lens, 110)}. "
        + (f"Placement: {where}. Keep each face, hairstyle and outfit exactly as in their picture. " if cast else "")
        + f"Exactly {len(cast)} {'person' if len(cast) == 1 else 'people'} in frame, standing on free floor in true scale to the furniture, not behind or inside it, nobody looks at the camera, no props that the moment does not need. {_LOOK}",
        MAX_CAPTION,
    )


class SceneOrder(BaseModel):
    shot_ids: list[str]
    prompt: str = Field(description="Complete video prompt in English, at most 980 characters")


class SceneOrders(BaseModel):
    scenes: list[SceneOrder]


_DIRECTOR = """You are a film director writing prompts for a video model that makes one 15-second clip with sound.
Below is a short drama. Each scene covers the listed shots. A clip in which one person says a sentence and then both
stand still looks dead, so write every scene as acted drama that fills all 15 seconds.

For each scene write one prompt of 700 to 980 characters:
- Start: "Tense family drama scene, 15 seconds, N camera angles with clean cuts, both actors move and react the whole time." (choose the fitting mood word; 2 or 3 angles)
- Then timed beats, for example "0-6s two-shot: ...", "6-11s close-up of Daniel: ...", "11-15s close-up of Anna: ...". In every beat give one clear physical action with intent, what the face does, how the line is said (shaking, low and cornered, almost whispering), and how the listener reacts. Begin in the middle of an action. End on a silent reaction that makes the viewer want the next scene.
- Put each spoken line in double quotes exactly as given, word for word, in the given order, once. Add no other speech.
- A line takes about 0.4 seconds per word; no beat may be too short for its line.
- Then the pictures, exactly as numbered for that scene: say who or what each one is, and "keep faces, hair, clothes and room identical".
- End: "Natural American voices, lips match, one speaks at a time. Handheld, real skin." and the few real sounds heard, then "No music, no text."
- Props must follow on from the scene before: what a person holds, what is open, torn or put down, coat on or off.
- Call people by name with a short look, for example "Anna Mercer (burgundy coat)". No violence, nobody is hit or grabbed.

An example that worked:
%s

Story: %s

Scenes:
%s"""

_EXAMPLE = """Tense family drama scene, 15 seconds, three camera angles with clean cuts, both actors move and react the whole time.
0-6s two-shot from picture 1: Anna Mercer (burgundy coat) breathes in, hurt and angry, steps in close and pushes the sealed envelope at her brother's chest, voice shaking: "Six years of silence, Daniel. You knew Mom left us this house?" His eyes flick to the envelope; he stops breathing for a moment.
6-11s close-up of Daniel Mercer: jaw tightens, he sets his mug down hard, will not meet her eyes, low and cornered: "Put that down. You know nothing about it."
11-15s close-up of Anna: she stares at him, eyes wet, slowly shakes her head and pulls the envelope back to her chest. Nobody speaks.
Picture 2 is Daniel at the counter. Pictures 3 and 4 are Anna and Daniel, picture 5 is the room: keep faces, hair, clothes and room identical. Natural American voices, lips match, one speaks at a time. Handheld, real skin. Clock ticking, rain, mug on wood. No music, no text."""


def scenes_of(project: EpisodeProject) -> list[list[ShotSpec]]:
    """Two neighbouring shots in the same place make one scene: a line and its answer."""
    scenes: list[list[ShotSpec]] = []
    for shot in project.shots:
        last = scenes[-1] if scenes else []
        same = last and last[0].world_state_start.active_location_id == shot.world_state_start.active_location_id
        if same and len(last) < 2:
            last.append(shot)
        else:
            scenes.append([shot])
    return scenes


def order_problem(scene: list[ShotSpec], prompt: str) -> str:
    """What is wrong with a scene's prompt, or an empty text."""
    if len(prompt) > MAX_CAPTION:
        return f"{len(prompt)} characters, at most 980"
    said = re.findall(r'"([^"]+)"', prompt.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'"))
    wanted = [line.replace("\u2019", "'") for shot in scene if (line := spoken_text(shot))]
    if said != wanted:
        return f"the quoted lines must be exactly {wanted}, not {said}"
    return ""

class BotFilm:
    def __init__(self, project_id: str, notify: Any = print) -> None:
        self.dir = CONFIG.workspace_root / project_id
        self.engine = ContinuityEngine(self.dir)
        self.project = self.engine.load_project()
        self.notify = notify
        used = [c for c in self.project.characters if any(c in _cast(self.project, s) for s in self.project.shots)]
        numbers = {c: n for n, c in enumerate(self.project.characters, 1)}
        self.people = {c: self.dir / "master_anchors" / f"C{numbers[c]:02d}_{c}.png" for c in used}
        places = {s.world_state_start.active_location_id for s in self.project.shots}
        self.places = {p: self.dir / "master_locations" / f"LOC_{p}.png" for p in self.project.locations if p in places}
        self.frames = {s.shot_id: self.dir / "keyframes" / f"BOT_{s.shot_id}.png" for s in self.project.shots}
        self.scenes = {f"scene_{n:02d}": shots for n, shots in enumerate(scenes_of(self.project), 1)}
        self.videos = {name: self.dir / "raw_shots" / f"{name}.mp4" for name in self.scenes}

    async def _all(self, studio: BotStudio, jobs: list[tuple[str, str, Path, list[Path]]]) -> list[str]:
        """Make every missing file at the same time. Returns what failed, after one more try where that is safe."""

        async def one(kind: str, prompt: str, output: Path, refs: list[Path]) -> str | None:
            if output.is_file():
                return None
            for attempt in (1, 2):
                try:
                    await studio.make(kind, prompt, output, refs)
                    return None
                except Refused as exc:
                    return f"{output.stem}: bot từ chối: {exc}"
                except ProviderError as exc:
                    self.notify(f"{output.stem} lần {attempt}: {exc}")
                    error = f"{output.stem}: {exc}"
            return error

        return [e for e in await asyncio.gather(*(one(*job) for job in jobs)) if e]

    async def assets(self, studio: BotStudio) -> list[str]:
        p = self.project
        jobs = [("image", character_prompt(p, c), path, []) for c, path in self.people.items()]
        jobs += [("image", place_prompt(p, i), path, []) for i, path in self.places.items()]
        return await self._all(studio, jobs)

    def _references(self, scene: list[ShotSpec]) -> list[tuple[Path, str]]:
        """The pictures sent with a scene, in order, and what each one shows."""
        cast = list(dict.fromkeys(c for shot in scene for c in _cast(self.project, shot)))
        refs = [(self.frames[s.shot_id], f"a frame of this scene ({_short(s.primary_single_action, 90)})") for s in scene]
        refs += [(self.people[c], self.project.characters[c].name) for c in cast]
        return [*refs, (self.places[scene[0].world_state_start.active_location_id], "the room")]

    async def frame(self, studio: BotStudio, shot: ShotSpec) -> list[str]:
        refs = [self.places[shot.world_state_start.active_location_id], *(self.people[c] for c in _cast(self.project, shot))]
        return await self._all(studio, [("image", keyframe_prompt(self.project, shot), self.frames[shot.shot_id], refs)])

    async def orders(self) -> dict[str, str]:
        """The acting directions of every scene, written once and kept in scene_prompts.json, where they can be edited."""
        path = self.dir / "scene_prompts.json"
        kept: dict[str, str] = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
        wrong: dict[str, str] = {}
        for _ in range(3):
            missing = {n: s for n, s in self.scenes.items() if n not in kept}
            if not missing:
                return kept
            listing = []
            for name, scene in self.scenes.items():
                shots = "\n".join(
                    f"  {s.shot_id}: {s.primary_single_action}. "
                    + (f'{self.project.characters[s.speaking_character_id].name} says: "{line}"' if (line := spoken_text(s)) else "Nobody speaks.")
                    for s in scene
                )
                pictures = "; ".join(f"picture {n} = {what}" for n, (_, what) in enumerate(self._references(scene), 1))
                note = f"\n  Your last prompt was wrong: {wrong[name]}" if name in wrong else ""
                listing.append(f"{name}{'' if name in missing else ' (already written, for context only)'}\n{shots}\n  Pictures: {pictures}{note}")
            text = _DIRECTOR % (_EXAMPLE, self.project.title, "\n\n".join(listing))
            text += f"\n\nReturn these scenes, in this order: {', '.join(missing)}."
            answer = await ask_agy(text, SceneOrders, model=agy_model("director"), timeout_sec=240)
            for name, order in zip(missing, answer.scenes, strict=False):
                if problem := order_problem(self.scenes[name], order.prompt):
                    wrong[name] = problem
                    self.notify(f"{name} viết lại: {problem[:160]}")
                else:
                    kept[name] = order.prompt
            path.write_text(json.dumps(dict(sorted(kept.items())), indent=2, ensure_ascii=False), encoding="utf-8")
        raise ProviderError(f"Chưa viết được chỉ đạo cho {', '.join(n for n in self.scenes if n not in kept)}")

    async def shoot(self, studio: BotStudio, only: list[str] | None = None) -> list[str]:
        orders = await self.orders()

        async def one(name: str, scene: list[ShotSpec]) -> list[str]:
            if self.videos[name].is_file():
                return []
            errors = [e for part in await asyncio.gather(*(self.frame(studio, s) for s in scene)) for e in part]
            refs = [path for path, _ in self._references(scene)]
            # Filming starts as soon as this scene's own frames are ready; it does not wait for the others.
            return errors or await self._all(studio, [("video", orders[name], self.videos[name], refs)])

        wanted = {n: s for n, s in self.scenes.items() if only is None or n in only}
        return [e for part in await asyncio.gather(*(one(n, s) for n, s in wanted.items())) for e in part]
    # ---- cutting ----------------------------------------------------------------------------

    def _spoken(self, scene: list[ShotSpec], words: list[tuple[float, float]]) -> list[tuple[float, float, str]]:
        """When each line is heard. Words are shared out by the length of the lines, as a few may be misheard."""
        lines = [(line, s.spoken_dialogue_vi or "") for s in scene if (line := spoken_text(s))]
        total = sum(len(line.split()) for line, _ in lines)
        found, first, passed = [], 0, 0
        for line, vietnamese in lines:
            passed += len(line.split())
            last = max(first + 1, round(len(words) * passed / total))
            if words[first:last]:
                found.append((words[first][0], words[min(last, len(words)) - 1][1] + 0.4, vietnamese))
            first = last
        return found

    def cut(self) -> Path:
        from faster_whisper import WhisperModel

        model = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=8)
        parts = self.dir / "bot_cut"
        parts.mkdir(exist_ok=True)
        names, at, captions = [], 0.0, []
        for name, scene in self.scenes.items():
            video = self.videos[name]
            if not video.is_file():
                self.notify(f"thiếu {name}, bỏ qua")
                continue
            command = [CONFIG.ffmpeg_bin, "-loglevel", "error", "-i", str(video), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"]
            sound = np.frombuffer(subprocess.run(command, check=True, capture_output=True, timeout=60).stdout, np.float32)
            segments, _ = model.transcribe(sound, language="en", word_timestamps=True)
            heard = [w for s in segments for w in (s.words or [])]
            seconds = int(len(sound) / 16000 * 24) / 24
            self.notify(f"{name} {seconds:.1f}s nghe: {' '.join(w.word.strip() for w in heard)!r}")
            command = [
                CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-i", str(video),
                # Picture and sound are cut by their own counts: `-t` with a rounded time lets one frame too many through.
                "-vf", f"scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1,fps=24,trim=end_frame={round(seconds * 24)}",
                "-af", f"{loudnorm(-16, -1.5)},apad,atrim=0:{seconds:.6f},afade=t=in:d=0.02,afade=t=out:st={seconds - 0.15:.3f}:d=0.15",
                "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", "-ac", "2",
                str(parts / f"{name}.mov"),
            ]  # fmt: skip
            subprocess.run(command, check=True, capture_output=True, timeout=180)
            names.append(f"{name}.mov")
            for begin, end, text in self._spoken(scene, [(float(w.start), float(w.end)) for w in heard]):
                captions.append((at + begin, at + min(end, seconds), text))
            at += seconds
        (parts / "list.txt").write_text("".join(f"file '{n}'\n" for n in names), encoding="utf-8")
        output = self.dir / "exports" / f"{self.project.project_id}.mp4"
        output.parent.mkdir(exist_ok=True)
        command = [
            CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(parts / "list.txt"),
            "-c:v", "copy", "-af", loudnorm(CONFIG.audio_target_lufs, CONFIG.audio_true_peak),
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output),
        ]  # fmt: skip
        subprocess.run(command, check=True, capture_output=True, timeout=600)
        must_be_in_step(output, at)

        def stamp(seconds: float) -> str:
            ms = round(seconds * 1000)
            return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

        lines = [f"{n}\n{stamp(a)} --> {stamp(b)}\n{t}\n" for n, (a, b, t) in enumerate(captions, 1)]
        output.with_suffix(".vi.srt").write_text("\n".join(lines), encoding="utf-8")
        self.notify(f"phim dài {at:.1f}s: {output}")
        return output


async def make_film(project_id: str, say: Any, step: str = "all") -> list[str]:
    """Do everything still missing, then cut the film. Returns what could not be made; then nothing is cut."""
    film = BotFilm(project_id, say)
    errors: list[str] = []
    if step != "cut":
        async with BotStudio(say) as studio:
            errors = await film.assets(studio)
            if not errors and step != "assets":
                errors = await film.shoot(studio, step.split(",") if step.startswith("scene") else None)
    for error in errors:
        say(f"LỖI {error}")
    if step in ("all", "cut") and not errors:
        await asyncio.to_thread(film.cut)
    return errors


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    began = time.monotonic()
    failed = asyncio.run(make_film(sys.argv[1], lambda m: print(f"+{time.monotonic() - began:.0f}s {m}", flush=True), *sys.argv[2:3]))
    sys.exit(1 if failed else 0)