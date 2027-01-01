"""Puts the scenes of canh1.py ... canh8.py into tips.json and tham_chieu.json. Run it after every change.

A scene is (on, references, place, shows, frame, before, prompt). Its length follows from the recorded words.
"""
import importlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
FILM = HERE.parent
sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8")
PEOPLE = re.compile(r"\b(wom[ae]n|m[ae]n|girl|boys?|child|children|mother|father|son|daughter|cook|chef|people|hands?|workers?|customers|family|colleagues|operator|researcher|couple)\b", re.I)
LENGTHS = (4, 6, 8, 10, 15)
LOOK = (
    " The year is 2026. Shot on a new digital cinema camera: crisp clean image, bright fresh true colours, soft natural light; homes, machines, phones and clothes of today, "
    "clean and well kept. Real people with real skin. {}No writing, signs, logos or numbers. 16:9."
)
PUPPET = "Only the globe is a felt puppet, about 45 cm tall, lit by the same light, with a contact shadow; dark brown eyes, small closed mouth. Exactly one globe. "
ONE = (
    " ONE single continuous shot: no cut, no dissolve, no change of place. The action happens one time, from start to end, at a natural pace; then everyone rests in the new pose. "
    "Nothing new appears that is not in picture 1. Smooth stabilised camera, bright clean image, real physics. {} Nobody speaks, mouths closed. No music, no text, no writing."
)
WITH = " Picture 1 is the first frame, picture 2 the globe character: keep faces, clothes, the globe's design and size identical." + ONE.format("People have five fingers; the globe has plain round white mittens without fingers.")
WITHOUT = " Picture 1 is the first frame: keep faces, clothes identical." + ONE.format("Five fingers.")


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
    return [i * 0.355 for i in places] + [len(said) * 0.355 + 0.6]


def main():
    path, note = FILM / "tips.json", FILM / "tham_chieu.json"
    episode = json.loads(path.read_text(encoding="utf-8"))
    refs = json.loads(note.read_text(encoding="utf-8")) if note.exists() else {}
    episode.update(frame_end=LOOK.format(PUPPET), prompt_end=WITH)
    scenes, count = {}, 0
    for n in range(1, 9):
        if (HERE / f"canh{n}.py").exists():
            scenes |= importlib.import_module(f"canh{n}").S
    for tip in episode["tips"]:
        if tip["id"] not in scenes:
            continue
        rows = scenes[tip["id"]]
        times = starts(tip, [r[0] for r in rows])
        tip["pace"], tip["takes"] = 1.0, []
        for n, (on, who, place, shows, frame, ready, prompt) in enumerate(rows, 1):
            span = times[n] - (0 if n == 1 else times[n - 1])
            print(f"{tip['id']}_{n}: hien {span:.1f} giay{'  <<<' if not 1.6 <= span <= 6.5 else ''}")
            seconds = next((s for s in LENGTHS if s >= span + 0.15), 15)
            take = {"on": on, "seconds": seconds, "place": place, "shows": shows, "frame": frame, "before": ready, "prompt": prompt}
            if tip["id"][:2] != "c1" and "seen only from behind" in frame:  # real people of the story
                take["prompt"] += " Whoever is seen from behind keeps the back to the camera; that face never shows."
            if tip["id"][:2] != "c1" and "globe stands on" in frame:
                hidden = re.search(r"globe stands on [^.]*behind the (table|worktop|plate|bowl|board)|hidden below", frame)  # naming feet that cannot be seen brings them onto the table
                take["prompt"] += " The globe stays low behind the table at the same height the whole time." if hidden else " The globe's feet stay where they are."
            names = who.split()
            if tip["id"][:2] != "c1" and not {"me", "be", "bo"} & set(names) and not PEOPLE.search(frame):
                take["frame"] = frame = frame + " No people."  # the earlier frame of the place may show somebody
            if "gt" in names:
                take["cast"] = ["_mascot/A_globe_tat.png"]
            if "g" not in names and "gt" not in names:
                take.update(cast=[], frame=frame + " No globe in this picture.", frame_end=LOOK.format(""), prompt_end=WITHOUT)
            elif "never its face" in prompt:
                take.update(cast=[], prompt_end=WITHOUT)
            tip["takes"].append(take)
            refs[f"{tip['id']}_{n}"] = who
            count += 1
    path.write_text(json.dumps(episode, ensure_ascii=False, indent=1), encoding="utf-8")
    note.write_text(json.dumps(refs, ensure_ascii=False, indent=1), encoding="utf-8")
    print(count, "clip")


if __name__ == "__main__":
    main()
