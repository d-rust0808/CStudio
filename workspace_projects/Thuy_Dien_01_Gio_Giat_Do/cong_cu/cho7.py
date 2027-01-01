"""cho7.py khung|clip N [minutes]: waits until N pictures (or clips) nobody has looked at yet are there, then makes their sheet and names them."""
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
FILM = HERE.parent
kind, count = sys.argv[1], int(sys.argv[2])
limit = time.time() + 60 * float(sys.argv[3] if len(sys.argv) > 3 else 25)
folder, end = (FILM / "frames", "png") if kind == "khung" else (FILM / "clips", "mp4")
note = HERE / f"da_xem_{kind}.txt"
seen = set(note.read_text(encoding="utf-8").split()) if note.exists() else set()


def fresh():
    return [p for p in sorted(folder.glob(f"c[1-8]_*.{end}"), key=lambda p: p.stat().st_mtime) if f"{p.stem}@{int(p.stat().st_mtime)}" not in seen and time.time() - p.stat().st_mtime > 3]


while len(fresh()) < count and time.time() < limit:
    time.sleep(4)
new = fresh()[: max(count, 12)]
if new:
    ids = [p.stem for p in new]
    subprocess.run([sys.executable, str(HERE / "xem7.py"), kind, *ids], check=True)
    note.write_text("\n".join(sorted(seen | {f"{p.stem}@{int(p.stat().st_mtime)}" for p in new})), encoding="utf-8")
    print("\n".join(ids))
print("con lai chua xem:", len(fresh()) - len(new))
