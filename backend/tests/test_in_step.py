"""Whole films built from made-up material: the voice must end where the picture ends, however many passages."""

import json
import subprocess
from types import SimpleNamespace

import pytest

from backend.config import CONFIG
from backend.core import bot_film, in_step, tip_check, tip_film


def _make(*what):
    subprocess.run([CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", *map(str, what)], check=True, timeout=300)


def _samples_seconds(film):
    """The sound as a player that ignores time stamps gets it: one sample after another."""
    command = [CONFIG.ffmpeg_bin, "-loglevel", "error", "-i", str(film), "-map", "0:a", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"]
    return len(subprocess.run(command, check=True, capture_output=True, timeout=300).stdout) / 2 / 8000


@pytest.mark.parametrize("music", [False, True])
def test_an_episode_of_several_passages_keeps_voice_and_picture_together(tmp_path, monkeypatch, music):
    root = SimpleNamespace(
        workspace_root=tmp_path, ffmpeg_bin=CONFIG.ffmpeg_bin, ffprobe_bin=CONFIG.ffprobe_bin,
        audio_target_lufs=CONFIG.audio_target_lufs, audio_true_peak=CONFIG.audio_true_peak,
    )  # fmt: skip
    monkeypatch.setattr(tip_film, "CONFIG", root)
    monkeypatch.setattr(tip_check, "CONFIG", root)
    if music:
        (tmp_path / "_music").mkdir()
        _make("-f", "lavfi", "-i", "sine=f=220:d=7", tmp_path / "_music" / "m.mp3")
        (tmp_path / "_music" / "kenh.json").write_text(json.dumps({"file": "_music/m.mp3", "credit": "c"}), encoding="utf-8")
    film = tmp_path / "Peru_01_Thu"
    for folder in (film / "voice", film / "clips"):
        folder.mkdir(parents=True)
    tips = []
    for name in "abcd":
        _make("-f", "lavfi", "-i", "testsrc=s=320x180:r=30:d=11", "-f", "lavfi", "-i", "sine=d=11", "-c:a", "aac", film / "clips" / f"{name}.mp4")
        # Longer than three seconds: that is when loudnorm stamps its last block late.
        _make("-f", "lavfi", "-i", "sine=sample_rate=24000:d=9.3", film / "voice" / f"{name}.mp3")
        (film / "voice" / f"{name}.json").write_text("[[0.1, 0.5], [0.5, 9.0]]", encoding="utf-8")
        tips.append({"id": name, "narration": "Two words", "narration_vi": "x", "shots": [[name, 0, 5], [name, 5, 10]]})
    (film / "tips.json").write_text(json.dumps({"title": "t", "voice": "x", "tips": tips, **({} if music else {"music": False})}), encoding="utf-8")

    episode = tip_film.TipFilm("Peru_01_Thu", lambda m: None)
    output = episode.cut()

    picture, sound = in_step.lengths(output)
    assert sound == pytest.approx(picture, abs=0.05)
    assert _samples_seconds(output) == pytest.approx(picture, abs=0.05)


def test_a_bot_film_of_several_scenes_keeps_voice_and_picture_together(tmp_path, monkeypatch):
    import faster_whisper

    deaf = SimpleNamespace(transcribe=lambda *_a, **_k: ([], None))
    monkeypatch.setattr(faster_whisper, "WhisperModel", lambda *_a, **_k: deaf)
    videos = {}
    for n in range(4):
        videos[f"s{n}"] = tmp_path / f"s{n}.mov"
        # Not a whole number of tenths of a second: only then is the last block of loudnorm stamped late.
        _make("-f", "lavfi", "-i", "testsrc=s=320x180:r=30:d=10.21", "-f", "lavfi", "-i", "sine=d=10.21", "-c:a", "pcm_s16le", videos[f"s{n}"])
    film = object.__new__(bot_film.BotFilm)
    film.dir, film.videos, film.notify = tmp_path, videos, lambda m: None
    film.scenes = {name: [] for name in videos}
    film.project = SimpleNamespace(project_id="p")
    film._spoken = lambda scene, heard: []

    film.cut()

    output = tmp_path / "exports" / "p.mp4"
    picture, sound = in_step.lengths(output)
    assert sound == pytest.approx(picture, abs=0.05)
    assert _samples_seconds(output) == pytest.approx(picture, abs=0.05)


def test_a_film_whose_sound_falls_short_is_refused(tmp_path):
    short = tmp_path / "short.mp4"
    _make("-f", "lavfi", "-i", "testsrc=s=64x64:r=24:d=5", "-f", "lavfi", "-i", "sine=d=4", "-c:a", "aac", short)
    with pytest.raises(RuntimeError):
        in_step.must_be_in_step(short, 5)
