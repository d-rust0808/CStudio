"""
Make an episode of the channel: one country, one topic of its series, told by a narrator over 15-second clips from the Telegram bot,
with captions one word at a time. The episode is described in <project>/tips.json; how to write it is in AGENTS.md.

    python -m backend.core.tip_film <project_id> new <Country> [topic]   an empty tips.json
    python -m backend.core.tip_film <project_id> check           the channel's rules, before anything is filmed
    python -m backend.core.tip_film <project_id> frames          only the start pictures, to look at before filming
    python -m backend.core.tip_film <project_id> clips|cut|all   film, edit, or both
    python -m backend.core.tip_film <project_id> look            picture sheets in <project>/review of all that was made

    ... frames|clips|cut|all 1                                   only chapter 1, to judge it before the rest of a long film is made

What exists already is not made again. To redo a picture, clip or voice, move it away.
"""

from __future__ import annotations

import asyncio
import difflib
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import httpx
import numpy as np

from backend.config import CONFIG
from backend.core.in_step import must_be_in_step
from backend.core.loudness import loudnorm
from backend.core.on_word import cut_on_words, out_of_step, timeline
from backend.core.tip_check import channel_music, check, create, footage, orders, sheets, takes
from backend.providers.base import ProviderError
from backend.providers.bot_studio import MAX_CAPTION, BotStudios, Refused

VOICE_STUDIO = "http://127.0.0.1:8000"
VOICE_STUDIO_DIR = Path(os.environ.get("CSTUDIO_VOICESTUDIO_DIR", Path.home() / "Documents/software/VoiceStudio"))
_TICKS = 10_000_000  # edge-tts counts time in steps of 100 nanoseconds
_LEAD, _TAIL, _CLIP = 0.25, 0.45, 15.0
# Old colour film has faded towards violet or green: bring contrast and balance half way back, and keep a little grain.
# Clips come with different colour labels; joined as they are, a player changes colour at the joint.
_ONE_COLOUR = "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709"
_OLD_FILM = "normalize=smoothing=60:independence=0.6:strength=0.6,noise=alls=6:allf=t,format=yuv420p,"
_SILENCE = 900  # seconds without a word from the voice program before it counts as stuck
_ASS = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Say,Arial Black,136,&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,0,0,0,0,100,100,0,0,1,8,2,2,160,160,110,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _ass_time(seconds: float) -> str:
    cs = round(max(0.0, seconds) * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def _srt_time(seconds: float) -> str:
    ms = round(seconds * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def caption_words(narration: str, words: list[tuple[float, float]]) -> list[tuple[float, float, str]]:
    """The narration one word at a time: each word shows when the voice says it, and nothing shows in a pause."""
    written = narration.split()
    if len(written) != len(words):
        # The voice split words differently: spread the words evenly over the time spoken.
        begin, step = words[0][0], (words[-1][1] - words[0][0]) / len(written)
        words = [(begin + n * step, begin + (n + 1) * step) for n in range(len(written))]
    shown = []
    for n, (begin, end) in enumerate(words):
        following = words[n + 1][0] if n + 1 < len(words) else end + 0.3
        shown.append((begin, following if following - end < 0.3 else end + 0.15, written[n].strip(".,:;\"")))
    return shown


def every_few_seconds(clip: str) -> list[list[Any]]:
    """Shots for a clip nobody chose shots for: wide and close in turn, so no view stays for long."""
    return [[clip, 0.0, 3.0], [clip, 3.0, 6.0, 1.35], [clip, 6.0, 9.0], [clip, 9.0, 12.0, 1.35], [clip, 12.0, _CLIP - 0.1]]


def chosen(tip: dict[str, Any]) -> list[list[Any]]:
    """A passage's shots: the ones written down, else each of its short clips whole, one after the other."""
    if tip.get("shots"):
        return tip["shots"]
    if any(t.get("seconds", _CLIP) < _CLIP for t in takes(tip)):
        return [[t["id"], 0.0, t["seconds"]] for t in takes(tip)]
    return every_few_seconds(tip["id"])


def fit(shots: list[list[float]], seconds: float, pace: float = 1.0) -> tuple[list[list[float]], float]:
    """Shots (clip, from, to, ...) for a narration of this length, and how much slower (above 1) or faster they run.

    Too much picture runs up to `pace` times faster, and what is still left over is cut from the end."""
    faster = min(pace, max(1.0, sum(s[2] - s[1] for s in shots) / seconds))
    seconds *= faster
    left, kept = seconds, []
    for clip, begin, end, *look in shots:
        if left < 0.04:
            break
        take = min(end - begin, left)
        kept.append([clip, begin, begin + take, *look])
        left -= take
    return kept, seconds / (seconds - left) if left > 0.04 else 1 / faster


def plan(tip: dict[str, Any], words: list[list[float]], seconds: float, pace: float) -> list[tuple[list[Any], float]]:
    """(shot, how much slower it runs) for a passage. Clips that say which words they belong to come on with those words."""
    clips = takes(tip)
    if clips and not tip.get("shots") and all(c.get("on") for c in clips):
        times = caption_words(tip["narration"], [(b, e) for b, e in words])
        return cut_on_words(tip["narration"], clips, [_LEAD + begin for begin, *_ in times], seconds, pace)
    shots, stretch = fit(chosen(tip), seconds, pace)
    return [(shot, stretch) for shot in shots]


async def _speak(text: str, voice: str, output: Path) -> None:
    import edge_tts

    words = []
    partial = output.with_suffix(".part")
    with partial.open("wb") as sound:
        async for piece in edge_tts.Communicate(text, voice, rate="+6%", boundary="WordBoundary").stream():
            if piece["type"] == "audio":
                sound.write(piece["data"])
            elif piece["type"] == "WordBoundary":
                words.append((piece["offset"] / _TICKS, (piece["offset"] + piece["duration"]) / _TICKS))
    output.with_suffix(".json").write_text(json.dumps(words), encoding="utf-8")
    partial.replace(output)


def align(written: list[str], heard: list[tuple[str, float, float]]) -> list[tuple[float, float]]:
    """Times for the narration's own words from what speech recognition heard. Misheard words are spread between known ones."""
    plain = [[re.sub(r"[^a-z0-9]", "", w.lower()) for w in side] for side in (written, [h[0] for h in heard])]
    times: list[tuple[float, float] | None] = [None] * len(written)
    for block in difflib.SequenceMatcher(None, plain[0], plain[1], autojunk=False).get_matching_blocks():
        for n in range(block.size):
            times[block.a + n] = heard[block.b + n][1:]
    if sum(t is not None for t in times) < len(written) * 0.7:
        raise ProviderError("giọng đọc không khớp lời dẫn")
    first = 0
    while first < len(times):
        if times[first] is not None:
            first += 1
            continue
        last = first
        while last < len(times) and times[last] is None:
            last += 1
        begin = times[first - 1][1] if first else heard[0][1]  # type: ignore[index]
        end = max(begin, times[last][0] if last < len(times) else heard[-1][2])  # type: ignore[index]
        step = (end - begin) / (last - first)
        for n in range(first, last):
            times[n] = (begin + (n - first) * step, begin + (n - first + 1) * step)
        first = last
    return times  # type: ignore[return-value]


def pronounced(text: str, sounds: dict[str, str]) -> str:
    """Mark foreign words with their sounds (Kokoro's phonemes), so the voice does not guess them from English spelling."""
    for word, sound in sounds.items():
        text = re.sub(rf"\b{re.escape(word)}\b", lambda found, sound=sound: f"[{found[0]}](/{sound}/)", text, flags=re.IGNORECASE)
    return text


def respelled(text: str, spelling: dict[str, str]) -> str:
    """Foreign words written the way an English voice reads them right. Captions keep the real spelling."""
    for word, sound in spelling.items():
        text = re.sub(rf"\b{re.escape(word)}\b", sound, text, flags=re.IGNORECASE)
    return text


def with_rests(sound: np.ndarray, rate: int, times: list[tuple[float, float]], written: list[str], rest: float) -> tuple[np.ndarray, list]:
    """The same speech with a pause of at least `rest` seconds after every sentence, so that a listener can take it in."""
    step = max(1, rate // 100)
    loud = [float(np.abs(sound[i : i + step]).max()) for i in range(0, len(sound), step)]
    parts, moved, begin, added = [], [], 0, 0.0
    for i, word in enumerate(written):
        moved.append((times[i][0] + added, times[i][1] + added))
        if i + 1 == len(written) or word[-1] not in ".?!":
            continue
        first, last = int(times[i][1] * 100) - 5, int(times[i + 1][0] * 100) + 10
        spot = min(range(max(0, first), min(len(loud), last)), key=lambda k: loud[k], default=None)
        if spot is None:
            continue
        a = b = spot
        while a > 0 and loud[a - 1] < 0.012:
            a -= 1
        while b + 1 < len(loud) and loud[b + 1] < 0.012:
            b += 1
        more = rest - (b - a + 1) / 100
        if more > 0:
            cut = spot * step + step // 2
            parts += [sound[begin:cut], np.zeros(int(more * rate), sound.dtype)]
            begin, added = cut, added + more
    return np.concatenate([*parts, sound[begin:]]), moved


def rest_after_sentences(voice: Path, narration: str, rest: float) -> None:
    """Put the pauses into a recorded passage and move its word times along."""
    rate = 48000
    raw = subprocess.run(
        [CONFIG.ffmpeg_bin, "-loglevel", "error", "-i", str(voice), "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"],
        check=True, capture_output=True, timeout=60,
    ).stdout  # fmt: skip
    times = json.loads(voice.with_suffix(".json").read_text(encoding="utf-8"))
    sound, times = with_rests(np.frombuffer(raw, np.float32), rate, times, narration.split(), rest)
    # The recognizer often ends the last word too early, and the scene, which ends with it, would cut the word off.
    heard = np.flatnonzero(np.abs(sound) > 0.015)
    if len(heard):
        times[-1] = (times[-1][0], max(times[-1][1], round(float(heard[-1]) / rate, 2)))
    subprocess.run(
        [CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-", "-b:a", "192k", str(voice)],
        input=sound.astype(np.float32).tobytes(), check=True, capture_output=True, timeout=60,
    )  # fmt: skip
    voice.with_suffix(".json").write_text(json.dumps(times), encoding="utf-8")


def _local_voice(tips: list[dict[str, str]], episode: dict[str, Any], folder: Path, notify: Any) -> None:
    """Narration with a voice of the VoiceStudio on this computer, run by its own Python."""
    python = VOICE_STUDIO_DIR / ".venv" / "Scripts" / "python.exe"
    if not python.is_file():
        raise ProviderError(f"không thấy VoiceStudio ở {VOICE_STUDIO_DIR}")
    engine, voice = episode["voice"].split(":", 1)
    if engine == "kokoro":
        script, change, words = "kokoro_say.py", pronounced, episode.get("sounds", {})
        order: dict[str, Any] = {"voice": voice, "speed": episode.get("speed", 1.0)}
    else:
        script, change, words = "chatter_say.py", respelled, episode.get("spelling", {})
        sample = CONFIG.workspace_root / "_voice" / f"{voice}.wav"
        if voice != "default" and not sample.is_file():
            raise ProviderError(f"không thấy giọng mẫu {sample}")
        order = {"voice": "" if voice == "default" else str(sample.resolve()), "emotion": episode.get("emotion", 0.5), "follow": episode.get("follow")}
        words_left = sum(len(t["narration"].split()) for t in tips)
        notify(f"thu giọng Chatterbox {len(tips)} đoạn, khoảng {max(1, round(words_left / 55))} phút")
    # Kokoro takes a speed itself; Chatterbox speaks fast and has none, so its recording is stretched a little.
    tempo = 1.0 if engine == "kokoro" else episode.get("tempo", 0.87)
    jobs = [{"text": change(t["narration"], words), "output": str((folder / f"{t['id']}.say").resolve())} for t in tips]
    waiting = {job["output"]: tip for tip, job in zip(tips, jobs, strict=True)}
    wrong = []
    with tempfile.TemporaryFile() as complaints:
        process = subprocess.Popen(
            # -P: our packaging.py must not hide the library of that name.
            [str(python), "-P", "-W", "ignore", str(Path(__file__).with_name(script))],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=complaints,
            env={**os.environ, "HF_HUB_OFFLINE": "1", "PYTHONIOENCODING": "utf-8"},
        )  # fmt: skip
        watch = threading.Timer(_SILENCE, process.kill)
        watch.start()
        try:
            process.stdin.write(json.dumps({**order, "jobs": jobs}).encode())  # type: ignore[union-attr]
            process.stdin.close()  # type: ignore[union-attr]
            # A long film takes over an hour to record, so the limit is on silence, not on the whole.
            for raw in process.stdout:  # type: ignore[union-attr]
                watch.cancel()
                line = raw.decode("utf-8", "replace").strip()
                if re.match(r"0\.[0-8]", line):
                    notify(f"nghe lại chỗ này, máy nghe chưa khớp chữ: {line}")
                elif line.startswith("ready ") and line[6:] in waiting:
                    # Each passage is finished at once: whatever stops the recording later, this one is kept.
                    tip = waiting.pop(line[6:])
                    try:
                        _finish_voice(tip, Path(line[6:]), folder, tempo, None if engine == "kokoro" else episode.get("rest", 0.5))
                        notify(f"giọng {tip['id']} xong, {len(jobs) - len(waiting)}/{len(jobs)}")
                    except ProviderError as exc:
                        wrong.append(f"{tip['id']}: {exc}")
                watch = threading.Timer(_SILENCE, process.kill)
                watch.start()
            process.wait()
        finally:
            watch.cancel()
            if process.poll() is None:
                process.kill()
        if waiting:
            complaints.seek(0)
            raise ProviderError(f"giọng {engine}: còn {len(waiting)} đoạn chưa thu. {complaints.read().decode('utf-8', 'replace')[-400:]}")
    if wrong:
        raise ProviderError("; ".join(wrong))


def _finish_voice(tip: dict[str, str], said: Path, folder: Path, tempo: float, rest: float | None) -> None:
    """The recording of one passage as <id>.mp3 with its word times in <id>.json; the two appear only when both are complete."""
    output, partial = folder / f"{tip['id']}.mp3", folder / f"{tip['id']}.part.mp3"
    sound, times = Path(f"{said}.wav"), Path(f"{said}.json")
    subprocess.run(
        [CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-i", str(sound), "-af", f"atempo={tempo}", "-b:a", "192k", str(partial)],
        check=True, capture_output=True, timeout=60,
    )  # fmt: skip
    heard = [(w, begin / tempo, end / tempo) for w, begin, end in json.loads(times.read_text(encoding="utf-8"))]
    partial.with_suffix(".json").write_text(json.dumps(align(tip["narration"].split(), heard)), encoding="utf-8")
    if rest is not None:
        rest_after_sentences(partial, tip["narration"], rest)
    partial.with_suffix(".json").replace(output.with_suffix(".json"))
    partial.replace(output)
    sound.unlink()
    times.unlink()


def _voice_studio(tips: list[dict[str, str]], voice: str, emotion: str, folder: Path) -> None:
    """Narration from the VoiceStudio server on this computer. It speaks one text at a time."""
    from faster_whisper import WhisperModel

    ears = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=4)
    with httpx.Client(base_url=VOICE_STUDIO, timeout=600) as client:
        for tip in tips:
            order = {"text": tip["narration"], "voice_id": voice, "language": "en", "emotion": emotion, "seed": 7}
            answer = client.post("/api/synthesize", json=order)
            if answer.is_error:
                raise ProviderError(f"VoiceStudio: {answer.text[:300]}")
            sound = client.get(answer.json()["audio_url"]).raise_for_status().content
            output = folder / f"{tip['id']}.mp3"
            partial = output.with_suffix(".part.mp3")
            subprocess.run(
                [CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-i", "-", "-b:a", "192k", str(partial)],
                input=sound, check=True, capture_output=True, timeout=60,
            )  # fmt: skip
            raw = subprocess.run(
                [CONFIG.ffmpeg_bin, "-loglevel", "error", "-i", str(partial), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                check=True, capture_output=True, timeout=60,
            ).stdout  # fmt: skip
            parts = ears.transcribe(np.frombuffer(raw, np.float32), language="en", word_timestamps=True)[0]
            heard = [(w.word, w.start, w.end) for part in parts for w in part.words or []]
            output.with_suffix(".json").write_text(json.dumps(align(tip["narration"].split(), heard)), encoding="utf-8")
            partial.replace(output)


class TipFilm:
    def __init__(self, project_id: str, notify: Any = print, chapter: int = 0) -> None:
        self.dir = CONFIG.workspace_root / project_id
        self.project_id = project_id
        self.episode = json.loads((self.dir / "tips.json").read_text(encoding="utf-8"))
        self.tips = self.episode["tips"]
        self.name = project_id
        if chapter:
            begins = [n for n, t in enumerate(self.tips) if t.get("chapter")]
            if chapter > len(begins):
                raise ProviderError(f"tập này có {len(begins)} chương, không có chương {chapter}")
            self.tips = self.tips[begins[chapter - 1] : [*begins, len(self.tips)][chapter]]
            self.name = f"{project_id}_chuong{chapter}"
        self.notify = notify

    def clip(self, tip: dict[str, str]) -> Path:
        return self.dir / "clips" / f"{tip['id']}.mp4"

    async def film(self, only_frames: bool = False) -> list[str]:
        scenes = [take for tip in self.tips for take in takes(tip)]
        for tip in scenes:
            for text in orders(self.episode, tip):
                if len(text) > MAX_CAPTION:
                    raise ProviderError(f"{tip['id']}: mô tả dài {len(text)} ký tự, tối đa {MAX_CAPTION}")
        cast = [CONFIG.workspace_root / name for name in self.episode.get("cast", [])]
        if absent := [p.name for p in cast if not p.is_file() and p.name != "host.png"]:
            raise ProviderError(f"thiếu ảnh nhân vật: {', '.join(absent)}")
        missing = [t for t in scenes if not self.clip(t).is_file()]
        if only_frames:
            missing = [t for t in missing if "frame" in t and not (self.dir / "frames" / f"{t['id']}.png").is_file()]
        if not missing:
            return []

        done, failed = 0, 0  # failed: scenes in a row

        async def one(studio: BotStudios, tip: dict[str, Any]) -> str | None:
            nonlocal done, failed
            error, (frame_order, clip_order) = "", orders(self.episode, tip)
            for _ in range(2):
                if failed >= 3:
                    # Out of credit, logged out or blocked: do not send the bot the rest of a long film.
                    return error or f"{tip['id']}: chưa làm, vì 3 cảnh liền trước bị lỗi"
                try:
                    # A scene from another time or country names its own cast, so the host does not turn up in it.
                    people = [CONFIG.workspace_root / name for name in tip["cast"]] if "cast" in tip else cast
                    references = people
                    if "frame" in tip:
                        # The bot keeps the characters and the room best when the video starts from a picture of them.
                        frame = self.dir / "frames" / f"{tip['id']}.png"
                        if not frame.is_file():
                            await studio.make("image", frame_order, frame, people)
                        references = [frame, *people]
                    if not only_frames:
                        await studio.make("video", clip_order, self.clip(tip), references, tip.get("seconds"))
                    done, failed = done + 1, 0
                    self.notify(f"được {done}/{len(missing)} cảnh")
                    return None
                except Refused as exc:
                    failed += 1
                    return f"{tip['id']}: bot từ chối: {exc}"
                except Exception as exc:  # a lost connection must not end hours of filming
                    error = f"{tip['id']}: {str(exc) or type(exc).__name__}"
            failed += 1
            return error

        async with BotStudios(self.notify) as studio:
            for person in cast:
                if not person.is_file():
                    await studio.make("image", self.episode["host"], person)
            return [e for e in await asyncio.gather(*(one(studio, t) for t in missing)) if e]

    async def voices(self) -> None:
        folder = self.dir / "voice"
        folder.mkdir(exist_ok=True)
        todo = [t for t in self.tips if not (folder / f"{t['id']}.mp3").is_file()]
        voice = self.episode["voice"]
        if voice.startswith(("kokoro:", "chatterbox:")):
            if todo:
                await asyncio.to_thread(_local_voice, todo, self.episode, folder, self.notify)
            return
        if voice.startswith("voicestudio:"):
            if todo:
                await asyncio.to_thread(_voice_studio, todo, voice.split(":", 1)[1], self.episode.get("emotion", "storyteller"), folder)
            return
        await asyncio.gather(*(_speak(t["narration"], self.episode["voice"], folder / f"{t['id']}.mp3") for t in todo))

    def scene(self, tip: dict[str, Any], parts: Path) -> float:
        """Cut one passage to <id>.mov and return its length. A passage where nothing changed since the last time is kept."""
        voice = self.dir / "voice" / f"{tip['id']}.mp3"
        words = json.loads(voice.with_suffix(".json").read_text(encoding="utf-8"))
        seconds = round((_LEAD + words[-1][1] + tip.get("pause", _TAIL)) * 24) / 24
        # A narration a little longer than the picture slows the picture down; it is never cut off.
        planned = plan(tip, words, seconds, tip.get("pace", self.episode.get("pace", 1.0)))
        shots = [shot for shot, _ in planned]
        for clip, late in out_of_step(tip["narration"], takes(tip), [_LEAD + begin for begin, *_ in caption_words(tip["narration"], words)], planned).items():
            self.notify(f"NÊN SỬA {clip}: hình {'trễ' if late > 0 else 'hết trước'} {abs(late):.1f} giây so với chữ của nó")
        foreign = {w.lower() for w in (*self.episode.get("sounds", {}), *self.episode.get("spelling", {}))}
        events = []
        for begin, end, text in caption_words(tip["narration"], words):
            look = r"{\fscx82\fscy82\t(0,90,\fscx100\fscy100)" + (r"\c&H0000D7FF&}" if text.strip("?!").lower() in foreign else "}")
            events.append(f"Dialogue: 0,{_ass_time(_LEAD + begin)},{_ass_time(min(seconds, _LEAD + end))},Say,,0,0,0,,{look}{text}")
        captions = _ASS + "\n".join(events) + "\n"
        inputs, chains = [], []
        for n, ((clip, begin, end, *look), stretch) in enumerate(planned):
            # look: zoom, then where the middle of the picture lies (0 to 1 from the left and from the top).
            zoom, x, y = [*look, *(1.0, 0.5, 0.5)[len(look) :]]
            inputs += ["-ss", f"{begin:.3f}", "-t", f"{end - begin:.3f}", "-i", str(footage(self.dir, clip).resolve())]
            # Old film is silent: it gets a quiet track of the same length.
            sound = f"anullsrc=r=48000:cl=stereo,atrim=0:{end - begin:.3f}" if clip.startswith("real:") else f"[{n}:a]anull"
            chains.append(
                f"[{n}:v]scale={round(960 * zoom) * 2}:{round(540 * zoom) * 2}:force_original_aspect_ratio=increase:flags=lanczos,"
                f"crop=1920:1080:(iw-1920)*{x}:(ih-1080)*{y},{_OLD_FILM if clip.startswith('real:') else ''}setsar=1,setpts={stretch:.4f}*(PTS-STARTPTS),fps=24[v{n}];"
                f"{sound},aresample=48000,atempo={1 / stretch:.4f},asetpts=PTS-STARTPTS[a{n}];"
            )
        joined = "".join(f"[v{n}][a{n}]" for n in range(len(shots)))
        command = [
            CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", *inputs, "-i", str(voice.resolve()),
            "-filter_complex",
            f"{''.join(chains)}{joined}concat=n={len(shots)}:v=1:a=1[film][sound];"
            f"[film]tpad=stop_mode=clone:stop_duration=0.5,trim=end_frame={round(seconds * 24)},ass={tip['id']}.ass,{_ONE_COLOUR}[v];"
            f"[sound]{loudnorm(-32, -6) if self.episode.get('clip_sound') else 'volume=0,aresample=48000'},apad[room];"
            f"[{len(shots)}:a]{loudnorm(-15, -1.5)},adelay={round(_LEAD * 1000)}:all=1,apad[say];"
            # The mix is counted by samples too, so that the sound is exactly as long as the picture.
            f"[say][room]amix=inputs=2:duration=longest:normalize=0,asetpts=N/SR/TB,atrim=0:{seconds:.4f},afade=t=out:st={seconds - 0.1:.3f}:d=0.1[a]",
            "-map", "[v]", "-map", "[a]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le", "-ac", "2",
            f"{tip['id']}.mov",
        ]  # fmt: skip
        files = [voice, *{footage(self.dir, s[0]) for s in shots}]
        made_from = json.dumps([command, captions, sorted((f.name, f.stat().st_mtime_ns) for f in files)])
        film, note = parts / f"{tip['id']}.mov", parts / f"{tip['id']}.made_from.json"
        if film.is_file() and note.is_file() and note.read_text(encoding="utf-8") == made_from:
            return seconds
        note.unlink(missing_ok=True)
        (parts / f"{tip['id']}.ass").write_text(captions, encoding="utf-8")
        subprocess.run(command, check=True, capture_output=True, timeout=600, cwd=parts)
        note.write_text(made_from, encoding="utf-8")
        self.notify(f"{tip['id']} {seconds:.1f}s, {len(shots)} cảnh, hình chạy {sum(s[2] - s[1] for s in shots) / seconds:.2f} lần")
        return seconds

    def shown(self) -> list[tuple[str, float, str, str]]:
        """Every shot of the finished film: (clip, a moment inside it, the words said over it, what it has to tell a viewer)."""
        rows, at = [], 0.0
        means = {t["id"]: str(t.get("shows", "")) for tip in self.episode["tips"] for t in takes(tip)}
        for tip in self.tips:
            note = self.dir / "voice" / f"{tip['id']}.json"
            if not note.is_file():
                return []
            words = json.loads(note.read_text(encoding="utf-8"))
            seconds = round((_LEAD + words[-1][1] + tip.get("pause", _TAIL)) * 24) / 24
            said = [(_LEAD + (begin + end) / 2, text) for (begin, end), text in zip(words, tip["narration"].split(), strict=False)]
            for clip, begin, end in timeline(plan(tip, words, seconds, tip.get("pace", self.episode.get("pace", 1.0)))):
                rows.append((clip, at + begin + (end - begin) * 0.6, " ".join(t for middle, t in said if begin <= middle < end), means.get(clip, "")))
            at += seconds
        return rows

    def cut(self) -> Path:
        parts = self.dir / "cut"
        parts.mkdir(exist_ok=True)
        with ThreadPoolExecutor(max(1, min(4, (os.cpu_count() or 1) // 4))) as pool:
            lengths = list(pool.map(lambda tip: self.scene(tip, parts), self.tips))
        at, names, vietnamese, chapters = 0.0, [], [], []
        for tip, seconds in zip(self.tips, lengths, strict=True):
            names.append(f"{tip['id']}.mov")
            if tip.get("chapter"):
                chapters.append(f"{int(at) // 60}:{int(at) % 60:02d} {tip['chapter']}")
            vietnamese.append((at + _LEAD, at + seconds - 0.1, tip["narration_vi"]))
            at += seconds
        (parts / "list.txt").write_text("".join(f"file '{n}'\n" for n in names), encoding="utf-8")
        output = self.dir / "exports" / f"{self.name}.mp4"
        output.parent.mkdir(exist_ok=True)
        loud = loudnorm(CONFIG.audio_target_lufs, CONFIG.audio_true_peak)
        sound, music = ["-af", f"{loud},apad", "-t", f"{at:.3f}"], channel_music(self.episode)
        if music:
            # Heard in the pauses, at the start and at the end; about 20 dB under the voice while it speaks.
            level = loudnorm(music.get("loudness", -23), -9, ":LRA=5")
            duck = "sidechaincompress=threshold=0.02:ratio=1.6:attack=60:release=700:knee=4"
            peak = 10 ** (CONFIG.audio_true_peak / 20)
            sound = [
                "-stream_loop", "-1", "-i", str((CONFIG.workspace_root / music["file"]).resolve()), "-filter_complex",
                f"[0:a]{loud},apad,asplit[say][key];"
                f"[1:a]{level},afade=t=in:d=1.2,afade=t=out:st={at - 2.5:.3f}:d=2.5[m];[m][key]{duck}[bed];"
                f"[say][bed]amix=inputs=2:duration=first:normalize=0,alimiter=limit={peak:.3f}:level=0[a]",
                "-map", "0:v", "-map", "[a]", "-t", f"{at:.3f}",
            ]  # fmt: skip
        command = [
            CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "list.txt", *sound, "-c:v", "copy",
            "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(output.resolve()),
        ]  # fmt: skip
        subprocess.run(command, check=True, capture_output=True, timeout=1800, cwd=parts)
        must_be_in_step(output, at)
        srt = [f"{n}\n{_srt_time(a)} --> {_srt_time(b)}\n{t}\n" for n, (a, b, t) in enumerate(vietnamese, 1)]
        output.with_suffix(".vi.srt").write_text("\n".join(srt), encoding="utf-8")
        # YouTube makes chapters of these lines when the first one is 0:00 and there are three or more.
        about = [self.episode["title"], "", *(["Chapters:", *chapters, ""] if len(chapters) > 2 else []), "Sources:", *self.episode.get("sources", [])]
        if music:
            about += ["", "Music:", music["credit"]]
        output.with_suffix(".mo_ta.txt").write_text("\n".join(about) + "\n", encoding="utf-8")
        pace = sum(len(t["narration"].split()) for t in self.tips) / at * 60
        if pace > 185:
            # The owner found 207 words a minute too fast.
            self.notify(f"giọng nhanh quá: {pace:.0f} từ/phút, nên 165-180; giảm tempo hoặc tăng rest trong tips.json rồi thu lại")
        self.notify(f"tập dài {at:.1f}s, {pace:.0f} từ/phút: {output}")
        return output


async def main(project_id: str, step: str = "all", country: str = "", topic: str = "") -> int:
    if step not in ("new", "check", "frames", "clips", "cut", "all", "look") or (step == "new" and not country):
        print(__doc__)
        return 2
    if step == "new":
        print(create(project_id, country, topic))
        return 0
    began = time.monotonic()
    # After any other step than "new", the third word is a chapter's number.
    film = TipFilm(project_id, lambda m: print(f"+{time.monotonic() - began:.0f}s {m}", flush=True), int(country or 0))
    if step == "look":
        for sheet in await asyncio.to_thread(sheets, film.dir, film.name, film.shown()):
            print(sheet)
        return 0
    # One chapter can be tried while the pictures of the others are still to be described.
    mine = {t["id"] for t in film.tips}
    later = [t if t["id"] in mine else {k: v for k, v in t.items() if k not in ("frame", "prompt", "takes", "shots", "seconds")} | {"frame": "later", "prompt": "later", "shows": "sẽ viết khi tới chương"} for t in film.episode["tips"]]
    errors, advice = check(film.dir, {**film.episode, "tips": later})
    advice = [a for a in advice if (a.split(":")[0] in mine) or a.split(":")[0] not in {t["id"] for t in later}]
    for line in advice:
        film.notify(f"NÊN SỬA {line}")
    if errors or step == "check":
        for line in errors:
            film.notify(f"LỖI {line}")
        film.notify("chưa làm được, sửa tips.json trước" if errors else "tips.json dùng được")
        return 1 if errors else 0
    if step in ("all", "frames", "clips"):
        errors = await film.film(only_frames=step == "frames")
    for error in errors:
        film.notify(f"LỖI {error}")
    if not errors and step in ("all", "cut"):
        await film.voices()
        await asyncio.to_thread(film.cut)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    sys.exit(asyncio.run(main(*sys.argv[1:5])))