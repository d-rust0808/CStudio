"""Listen again to recorded narration with a stronger ear than the one used while recording, and print every difference.

nghe5.py [ids or prefixes]. Run with VoiceStudio's Python. Reports: words that differ, sound left after the last word,
long silences inside a passage and words drawn out far too long (usually a mumble).
"""
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

import numpy as np
from faster_whisper import WhisperModel

FILM = Path(r"E:\CStudio\workspace_projects\Nhat_Ban_05_Du_Bao_Trong_Nha")
NUMBERS = dict(zip("0 1 2 3 4 5 6 7 8 9".split(), "zero one two three four five six seven eight nine".split()))


def plain(text):
    text = text.lower().replace("’", "'")
    return [NUMBERS.get(w, w) for w in re.sub(r"[^a-z0-9' ]", " ", text).split()]


def main():
    try:
        ears = WhisperModel("small.en", device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True)
        print("tai nghe: small.en")
    except Exception:
        ears = WhisperModel("base.en", device="cpu", compute_type="int8", cpu_threads=6, local_files_only=True)
        print("tai nghe: base.en")
    tips = json.loads((FILM / "tips.json").read_text(encoding="utf-8"))["tips"]
    for tip in tips:
        path = FILM / "voice" / f"{tip['id']}.mp3"
        if not path.exists() or (sys.argv[1:] and not any(tip["id"].startswith(a) for a in sys.argv[1:])):
            continue
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"], capture_output=True).stdout
        sound = np.frombuffer(raw, np.float32)
        parts, _ = ears.transcribe(sound, language="en", beam_size=5, word_timestamps=True, condition_on_previous_text=False)
        words = [w for p in parts for w in (p.words or [])]
        wanted, heard = plain(tip["narration"]), plain(" ".join(w.word for w in words))
        wrong = [
            f"{' '.join(wanted[i1:i2]) or '(không có)'} -> {' '.join(heard[j1:j2]) or '(mất)'}"
            for kind, i1, i2, j1, j2 in difflib.SequenceMatcher(None, wanted, heard, autojunk=False).get_opcodes()
            if kind != "equal"
        ]
        # what the captions were timed from, and where the sound really stops
        times = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        said = tip["narration"].split()
        if len(times) != len(said):
            print(tip["id"], f"mốc chữ lệch: {len(times)} mốc, {len(said)} chữ")
        timed = [(w, a, b) for w, (a, b) in zip(said, times)]
        loud = [np.abs(sound[k : k + 160]).max() for k in range(0, len(sound), 160)]
        end = max(k for k, v in enumerate(loud) if v > 0.015) / 100 + 0.01
        notes = []
        if end - timed[-1][2] > 0.25:
            notes.append(f"còn tiếng {end - timed[-1][2]:.1f}s sau chữ cuối")
        for before, after in zip(timed, timed[1:]):
            if after[1] - before[2] > 1.6:
                notes.append(f"im {after[1] - before[2]:.1f}s sau '{before[0].strip()}'")
        for word, start, stop in timed:
            if stop - start > 1.3:
                notes.append(f"'{word.strip()}' kéo {stop - start:.1f}s")
        print(tip["id"], "KHỚP" if not wrong and not notes else "; ".join(wrong + notes), flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

