"""Chapters 2 to 8: puts the scenes of canh2.py ... canh8.py into tips.json and tham_chieu.json. Run it after every change.

A scene is (on, references, place, shows, frame, before, prompt). Its length follows from the recorded words.
"""
import importlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
from ta_c1 import FILM, LOOK, WITH, WITHOUT  # noqa: E402

LENGTHS = (4, 6, 8, 10, 15)


def plain(text):
    return [re.sub(r"[^a-z0-9']", "", w.lower()) for w in text.split()]


def starts(tip, cues):
    """The second at which each cue is said, and the end of the passage."""
    said, at, places = plain(tip["narration"]), 0, []
    for cue in cues:
        want = plain(cue)
        at = next((i for i in range(at, len(said)) if said[i : i + len(want)] == want), None)
        if at is None:
            raise SystemExit(f"{tip['id']}: khong thay chu '{cue}'")
        places.append(at)
        at += 1
    note = FILM / "voice" / f"{tip['id']}.json"
    if note.exists():
        times = json.loads(note.read_text(encoding="utf-8"))
        return [times[i][0] for i in places] + [times[-1][1] + 0.6]
    rate = 0.355
    return [i * rate for i in places] + [len(said) * rate + 0.6]


def main():
    path, note = FILM / "tips.json", FILM / "tham_chieu.json"
    episode, refs = json.loads(path.read_text(encoding="utf-8")), json.loads(note.read_text(encoding="utf-8"))
    scenes = {}
    for n in range(2, 9):
        if (HERE / f"canh{n}.py").exists():
            scenes |= importlib.import_module(f"canh{n}").S
    pace, count = episode["tips"][0].get("pace", 1.5), 0
    for tip in episode["tips"]:
        if tip["id"] not in scenes:
            continue
        rows = scenes[tip["id"]]
        times = starts(tip, [r[0] for r in rows])
        tip["pace"], tip["takes"] = pace, []
        for n, (on, who, place, shows, frame, ready, prompt) in enumerate(rows, 1):
            span = times[n] - (0 if n == 1 else times[n - 1])
            if not 1.4 <= span <= 6.5:
                print(f"{tip['id']}_{n}: hien {span:.1f} giay")
            seconds = next((s for s in LENGTHS if s >= span + 0.15), 15)
            take = {"on": on, "seconds": seconds, "place": place, "shows": shows, "frame": frame, "before": ready, "prompt": prompt}
            names = who.split()
            if "gt" in names:
                take["cast"] = ["_mascot/A_globe_tat.png"]
            if "g" not in names and "gt" not in names:
                take.update(cast=[], frame=frame + " No globe in this picture.", frame_end=LOOK.format(""), prompt_end=WITHOUT)
            elif "never its face" in prompt:
                take.update(cast=[], prompt_end=WITHOUT)
            for text, end, name in ((take["frame"], take.get("frame_end", episode["frame_end"]), "frame"), (prompt, take.get("prompt_end", episode["prompt_end"]), "prompt")):
                if len(text) + len(end) > 1024:
                    print(f"{tip['id']}_{n}: {name} dai {len(text) + len(end)}")
            tip["takes"].append(take)
            refs[f"{tip['id']}_{n}"] = who
            count += 1
    path.write_text(json.dumps(episode, ensure_ascii=False, indent=1), encoding="utf-8")
    note.write_text(json.dumps(refs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(count, "clip")


if __name__ == "__main__":
    main()
