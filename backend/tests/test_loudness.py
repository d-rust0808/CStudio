"""Levelled sound must keep every sample: passages are cut and joined by time, so a short one adds up over a film."""

import subprocess
from pathlib import Path

from backend.config import CONFIG
from backend.core.loudness import loudnorm

RATE = 48000


def test_levelled_sound_cut_by_time_keeps_its_length(tmp_path):
    voice = tmp_path / "voice.mp3"
    make = [CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=sample_rate=24000:d=15.2", str(voice)]
    subprocess.run(make, check=True)
    seconds = 361 / 24
    # The mix of a passage in tip_film: the voice after a short lead, over a silent room, cut at the length of the picture.
    chain = f"[0:a]{loudnorm(-15, -1.5)},adelay=250:all=1,apad[say];anullsrc=r={RATE}:cl=mono[room];[say][room]amix=inputs=2:duration=longest:normalize=0[a]"
    cut = [CONFIG.ffmpeg_bin, "-loglevel", "error", "-i", str(voice), "-filter_complex", chain, "-map", "[a]", "-t", f"{seconds:.4f}", "-ac", "1", "-f", "s16le", "-"]
    sound = subprocess.run(cut, check=True, capture_output=True, timeout=120).stdout
    assert abs(len(sound) / 2 / RATE - seconds) < 0.002


def test_nothing_levels_sound_without_setting_the_clock_again():
    backend = Path(__file__).parents[1]
    # omnivoice_engine writes one voice to a wav, which keeps samples and no clock.
    allowed = {"loudness.py", "omnivoice_engine.py"}
    raw = [
        p.name
        for p in backend.rglob("*.py")
        if p.parent.name != "tests" and p.name not in allowed and "loudnorm=" in p.read_text(encoding="utf-8", errors="ignore")
    ]
    assert raw == []
