"""
Pip on a paper table, moved like a stop-motion puppet, beside a photo print in which real film plays. Nothing is generated:
the puppet comes from the poses in _mascot/poses, the print from the film archive in _phim_that.

    python -m backend.core.pip_scene <output.mp4> <plan.json>

The plan: {"seconds": 9.5, "poses": [[0, "walk_right"], [1.2, "wave"], ...], "from": -0.2, "to": 0.27, "arrive": 1.2,
           "prints": [[0.0, "USAF_1946/file.mp4", 12.0], [4.0, "anh/photo.jpg", 0], ...]}
"poses" and "prints" start at the second named first; "from" and "to" are where Pip's middle is, 0 to 1 across the picture.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from backend.config import CONFIG

W, H, FPS = 1920, 1080, 24
FLOOR = 900  # where the boots stand
TALL = 640
PRINT = (1010, 150, 800, 450)  # x, y, width, height of the picture inside the print's white border


def at(steps: list[list[Any]], second: float) -> list[Any]:
    """The last step that has begun."""
    return next((s for s in reversed(steps) if s[0] <= second), steps[0])


def paper(rng: np.random.Generator) -> np.ndarray:
    """A sheet of warm craft paper, a little darker towards the corners."""
    grain = sum(cv2.resize(rng.normal(0, a, (H // s + 1, W // s + 1)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC) for s, a in ((1, 3), (3, 3), (40, 3)))
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    light = 1.04 - 0.30 * (((x - W * 0.42) / W) ** 2 + ((y - H * 0.4) / H) ** 2)
    sheet = np.array([176, 208, 226], np.float32) * light[..., None] + grain[..., None]
    # The table begins below the wall: slightly darker, with a soft edge.
    return sheet * (1 - 0.10 / (1 + np.exp(-(y - (FLOOR - 130)) / 14)))[..., None]


def puppet(name: str) -> np.ndarray:
    """A pose with clean edges, BGRA as floats, as tall as Pip stands in this scene."""
    raw = cv2.imdecode(np.fromfile(CONFIG.workspace_root / "_mascot" / "poses" / f"{name}.png", np.uint8), cv2.IMREAD_UNCHANGED)
    ys, xs = np.nonzero(raw[..., 3] > 128)
    raw = raw[ys.min() : ys.max() + 1, xs.min() : xs.max() + 1]
    # The cut-outs carry a thin dark fringe: take two pixels off the edge.
    solid = cv2.copyMakeBorder(raw[..., 3], 3, 3, 3, 3, cv2.BORDER_CONSTANT)
    raw[..., 3] = cv2.GaussianBlur(cv2.erode(solid, np.ones((5, 5), np.uint8)), (3, 3), 0)[3:-3, 3:-3]
    size = (round(raw.shape[1] * TALL / raw.shape[0]), TALL)
    colour = cv2.resize(raw[..., :3], size, interpolation=cv2.INTER_CUBIC).astype(np.float32)
    return np.dstack([colour, cv2.resize(raw[..., 3], size, interpolation=cv2.INTER_AREA).astype(np.float32) / 255])


def lay(picture: np.ndarray, top: np.ndarray, x: int, y: int) -> None:
    """Put a BGRA picture on the sheet, cut off at the edges."""
    x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + top.shape[1]), min(H, y + top.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    part = top[y0 - y : y1 - y, x0 - x : x1 - x]
    here = picture[y0:y1, x0:x1]
    here += (part[..., :3] - here) * part[..., 3:]


def shade(picture: np.ndarray, mask: np.ndarray, strength: float) -> None:
    picture *= (1 - strength * mask)[..., None]


def film_frames(name: str, begin: float, seconds: float) -> np.ndarray:
    # A photo stands still in the print: one short loop of it is enough.
    still = Path(name).suffix.lower() in (".jpg", ".jpeg", ".png")
    cut = ["-loop", "1", "-t", "0.2"] if still else ["-ss", str(begin), "-t", str(seconds + 0.2)]
    raw = subprocess.run(
        [CONFIG.ffmpeg_bin, "-loglevel", "error", *cut, "-i", str(CONFIG.workspace_root / "_phim_that" / name),
         "-vf", f"scale={PRINT[2]}:{PRINT[3]}:force_original_aspect_ratio=increase:flags=lanczos,crop={PRINT[2]}:{PRINT[3]},fps={FPS}",
         "-pix_fmt", "bgr24", "-f", "rawvideo", "-"],
        check=True, capture_output=True, timeout=120,
    ).stdout  # fmt: skip
    return np.frombuffer(raw, np.uint8).reshape(-1, PRINT[3], PRINT[2], 3)


def make(output: Path, plan: dict[str, Any]) -> None:
    seconds, prints = plan["seconds"], plan["prints"]
    ends = [p[0] for p in prints[1:]] + [seconds]
    films = {p[0]: film_frames(p[1], p[2], end - p[0]) for p, end in zip(prints, ends, strict=True)}
    poses = {name: puppet(name) for _, name in plan["poses"]}
    base = paper(np.random.default_rng(7))
    px, py, pw, ph = PRINT
    edge = 26
    shadow = np.zeros((H, W), np.float32)
    shadow[py - edge + 14 : py + ph + edge + 22, px - edge + 10 : px + pw + edge + 14] = 1
    shade(base, cv2.GaussianBlur(shadow, (0, 0), 14), 0.38)
    base[py - edge : py + ph + edge, px - edge : px + pw + edge] = (232, 240, 244)

    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-shortest", "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
        "-c:a", "aac", str(output),
    ]  # fmt: skip
    writer = subprocess.Popen(command, stdin=subprocess.PIPE)
    still: tuple[int, np.ndarray] | None = None
    for n in range(round(seconds * FPS)):
        now = n / FPS
        # The puppet moves twelve times a second, as an animator's hand would move it; the old film runs on smoothly.
        beat = n // 2
        if still is None or still[0] != beat:
            picture, then = base.copy(), beat * 2 / FPS
            begun, name = at(plan["poses"], then)
            pose, since = poses[name], then - begun
            part = min(1.0, then / plan["arrive"])
            middle = plan["from"] + (plan["to"] - plan["from"]) * part
            walking = part < 1
            hop = abs(math.sin(then * 11)) * 16 if walking else 0
            # A new pose settles with a small bounce; afterwards the puppet only breathes.
            squash = 1 + (0.035 * math.exp(-since * 9) * math.cos(since * 26) if not walking else 0) + 0.004 * math.sin(then * 3.1)
            shown = cv2.resize(pose, (round(pose.shape[1] / squash), round(TALL * squash)), interpolation=cv2.INTER_LINEAR)
            x, y = round(middle * W - shown.shape[1] / 2), round(FLOOR - shown.shape[0] - hop)
            ground = np.zeros((H, W), np.float32)
            cv2.ellipse(ground, (round(middle * W), FLOOR - 6), (190, 26), 0, 0, 360, 1, -1)
            shade(picture, cv2.GaussianBlur(ground, (0, 0), 16), 0.45 - hop * 0.008)
            lay(picture, shown, x, y)
            still = (beat, np.clip(picture, 0, 255).astype(np.uint8))
        frame = still[1].copy()
        start = at(prints, now)[0]
        film = films[start]
        frame[py : py + ph, px : px + pw] = film[min(len(film) - 1, round((now - start) * FPS))]
        writer.stdin.write(frame.tobytes())  # type: ignore[union-attr]
    writer.stdin.close()  # type: ignore[union-attr]
    if writer.wait():
        raise RuntimeError("ffmpeg không ghi được cảnh Pip")


if __name__ == "__main__":
    make(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text(encoding="utf-8-sig")))
