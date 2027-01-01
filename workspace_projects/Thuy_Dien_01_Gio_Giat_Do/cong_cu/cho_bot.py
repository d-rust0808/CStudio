"""The bot is sometimes under maintenance: one round of quay7.py every 20 minutes until every listed clip is there (10 hours at most)."""

import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
CLIPS = HERE.parent / "clips"
end = time.time() + 10 * 3600

while time.time() < end:
    subprocess.run([sys.executable, "-u", str(HERE / "quay7.py")], check=False)
    want = [w for w in (HERE / "duyet7.txt").read_text(encoding="utf-8-sig").split() if w != "HET" and w[0] != "+"]
    left = [w for w in want if not (CLIPS / f"{w}.mp4").exists()]
    print(time.strftime("%H:%M"), "con thieu", len(left), "clip", flush=True)
    if not left:
        break
    refused = HERE / "tuchoi7.txt"  # what the bot turned down is never sent again: stop and reword it
    if refused.exists() and {line.split("\t")[0] for line in refused.read_text(encoding="utf-8").splitlines()} >= set(left):
        break
    time.sleep(20 * 60)
