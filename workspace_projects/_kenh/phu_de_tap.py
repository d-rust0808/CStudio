"""python phu_de_tap.py <tập>: phụ đề 8 thứ tiếng từ exports/phu_de/dich_<tiếng>.txt (mỗi dòng một đoạn, đúng thứ tự tips.json).

Câu nào hiện lúc giọng đọc tới câu đó: tiếng Anh theo giờ từng chữ, tiếng khác chia theo câu tiếng Anh nếu số câu bằng nhau, không thì theo độ dài.
"""
import json
import re
import sys
from pathlib import Path

W = Path(__file__).parents[1]
ID = sys.argv[1]
F = W / ID
OUT = F / "exports" / "phu_de"
OUT.mkdir(parents=True, exist_ok=True)
tips = json.loads((F / "tips.json").read_text(encoding="utf-8"))["tips"]
WIDE = {"ja": 21, "ko": 24}


def seconds(t):
    h, m, s = t.replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def stamp(s):
    ms = round(s * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def sentences(text, lang):
    return [s.strip() for s in re.split(r"(?<=[。？！])" if lang == "ja" else r"(?<=[.!?])\s+", text.strip()) if s.strip()]


def halves(text, wide):
    """A long Japanese clause, cut after the particle nearest its middle."""
    if len(text) <= wide:
        return [text]
    mid = len(text) / 2
    at = min((m.end() for m in re.finditer(r"[をにがはでともへ](?=[^、。？！をにがはでともへ])", text) if 5 <= m.end() <= len(text) - 5), key=lambda k: abs(k - mid), default=round(mid))
    return halves(text[:at], wide) + halves(text[at:], wide)


def pieces(text, lang):
    """At most two lines each, broken at a comma or a space."""
    wide = WIDE.get(lang, 42)
    units = re.findall(r"[^、。？！]+[、。？！]*", text) if lang == "ja" else text.split()
    if lang == "ja":
        units = [x for u in units for x in halves(u, wide)]
    glue = "" if lang == "ja" else " "
    lines = [""]
    for u in units:
        new = (lines[-1] + glue + u).strip()
        if len(new) > wide and lines[-1]:
            lines.append(u)
        else:
            lines[-1] = new
    return ["\n".join(lines[i : i + 2]) for i in range(0, len(lines), 2)]


spans = [tuple(map(seconds, m)) for m in re.findall(r"^(\S+) --> (\S+)", (F / "exports" / f"{ID}.vi.srt").read_text(encoding="utf-8-sig"), re.M)]
assert len(spans) == len(tips), (len(spans), len(tips))
text = {"en": [t["narration"] for t in tips], "vi": [t["narration_vi"] for t in tips]}
for p in OUT.glob("dich_*.txt"):
    text[p.stem[5:]] = [re.sub(r"^c\d_\d\d\|", "", x) for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
for lang, rows in text.items():
    assert len(rows) == len(tips), (lang, len(rows))
    cues, uneven = [], 0
    for tip, row, (a, b) in zip(tips, rows, spans):
        words = json.loads((F / "voice" / f"{tip['id']}.json").read_text(encoding="utf-8"))
        english, own, k, times = sentences(tip["narration"], "en"), sentences(row, lang), 0, []
        for s in english:
            n = len(s.split())
            times.append((a + words[k][0], a + words[min(k + n, len(words)) - 1][1]))
            k += n
        if len(own) != len(english):  # share the passage out by length
            uneven += 1
            total, at, first, last = sum(map(len, own)), 0, times[0][0], times[-1][1]
            times = []
            for s in own:
                times.append((first + (last - first) * at / total, first + (last - first) * (at + len(s)) / total))
                at += len(s)
        for s, (x, y) in zip(own, times):
            parts, size, at = pieces(s, lang), len(s), 0
            for p in parts:
                share = len(p) / sum(map(len, parts))
                cues.append([x + (y - x) * at, x + (y - x) * min(1, at + share), p])
                at += share
    for one, two in zip(cues, cues[1:]):  # a short line may stay until the next one begins
        one[1] = min(max(one[1] + 0.15, one[0] + 1.0), two[0] - 0.04) if two[0] - one[0] > 0.3 else two[0] - 0.01
    assert all(x < y for x, y, _ in cues) and all(p[1] <= q[0] for p, q in zip(cues, cues[1:])), lang
    (OUT / f"{ID}.{lang}.srt").write_text("\n".join(f"{n}\n{stamp(x)} --> {stamp(y)}\n{p}\n" for n, (x, y, p) in enumerate(cues, 1)), encoding="utf-8")
    print(lang, len(cues), "dong,", uneven, "doan chia theo do dai, het luc", stamp(cues[-1][1]))
