"""hien7.py ids: seconds each clip is on screen in the film, from the recorded words."""
import json, sys
from pathlib import Path
F = Path(__file__).parent.parent
norm = lambda w: w.strip(".,?!:;\"'").lower()
for t in json.loads((F / "tips.json").read_text(encoding="utf-8"))["tips"]:
    v = F / "voice" / f"{t['id']}.json"
    if "takes" not in t or not v.exists(): continue
    T, W, at = json.loads(v.read_text(encoding="utf-8")), [norm(w) for w in t["narration"].split()], []
    for k in t["takes"]:
        on = [norm(w) for w in k["on"].split()]
        i = next(i for i in range(len(W)) if W[i:i + len(on)] == on and i >= (at[-1] if at else 0)); at.append(i)
    begin = [0 if n == 0 else T[i][0] for n, i in enumerate(at)] + [T[-1][1] + t.get("pause", .5)]
    for n, k in enumerate(t["takes"]):
        i = f"{t['id']}_{n+1}"
        if len(sys.argv) < 2 or i in sys.argv[1:]: print(i, "hien", round(begin[n + 1] - begin[n], 2), "giay, clip", k["seconds"])
