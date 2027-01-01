"""xem6.py khung|clip ids...: one sheet to look at: start frames 3 across, or 6 moments of each clip in a row."""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

D = Path(__file__).parents[1]
kind, ids = sys.argv[1], sys.argv[2:]


def moments(clip):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(clip), "-vf", "fps=2,scale=480:270", "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True).stdout
    size = 480 * 270 * 3
    every = [Image.frombytes("RGB", (480, 270), raw[k : k + size]) for k in range(0, len(raw) - size + 1, size)]
    return [every[round(k * (len(every) - 1) / 5)] for k in range(6)]


if kind == "khung":
    wide, high, across = 760, 428, 3
    cells = [(i, Image.open(D / "frames" / f"{i}.png").convert("RGB").resize((wide, high))) for i in ids]
else:
    wide, high, across = 480, 270, 6
    cells = [(i if k == 0 else "", m) for i in ids for k, m in enumerate(moments(D / "clips" / f"{i}.mp4"))]
sheet = Image.new("RGB", (wide * across, high * -(-len(cells) // across)))
for n, (name, picture) in enumerate(cells):
    ImageDraw.Draw(picture).text((8, 6), name, fill="yellow", stroke_width=3, stroke_fill="black", font_size=26)
    sheet.paste(picture, (wide * (n % across), high * (n // across)))
sheet.save(D / "review" / f"xem_{kind}.jpg", quality=88)
