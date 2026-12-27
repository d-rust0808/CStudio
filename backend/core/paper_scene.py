"""
Small scenes laid out on Pip's paper table for things no real film shows: gold rings gathering in a pile, a railway line
broken along the coast, a barrel filling with coins. Drawn by hand-written geometry, moved twelve times a second like cut paper; nothing is generated.

    python -m backend.core.paper_scene rings <output.mp4> <seconds>
    python -m backend.core.paper_scene railway <output.mp4> <seconds> <second when one short stretch lights up>
    python -m backend.core.paper_scene barrel|pennants <output.mp4> <seconds>
    python -m backend.core.paper_scene photo <output.mp4> <seconds> <picture> <x> <y> <zoom> <x> <y> <zoom>
    python -m backend.core.paper_scene barrel|pennants <output.mp4> <seconds>
    python -m backend.core.paper_scene photo <output.mp4> <seconds> <picture> <x> <y> <zoom> <x> <y> <zoom>
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import cv2
import numpy as np

from backend.config import CONFIG
from backend.core.pip_scene import FPS, H, W, lay, paper, shade


def ring(size: float, tilt: float, turn: float) -> np.ndarray:
    """A gold band seen from above at an angle, BGRA floats: a torus lit from the upper left."""
    half = int(size * 1.35)
    y, x = np.mgrid[-half:half, -half:half].astype(np.float32)
    x, y = x * np.cos(turn) + y * np.sin(turn), -x * np.sin(turn) + y * np.cos(turn)
    big, thin = size, size * 0.17
    best = np.full(x.shape, -1e9, np.float32)
    normal = np.zeros((*x.shape, 3), np.float32)
    # Walk round the ring and keep the point nearest to the eye: a sphere swept along a circle.
    for a in np.linspace(0, 2 * np.pi, 260, endpoint=False):
        cx, cy, cz = big * np.cos(a), big * np.sin(a) * np.cos(tilt), big * np.sin(a) * np.sin(tilt)
        d = thin**2 - (x - cx) ** 2 - (y - cy) ** 2
        z = np.where(d > 0, cz + np.sqrt(np.maximum(d, 0)), -1e9)
        near = z > best
        best[near] = z[near]
        normal[near] = np.stack([(x - cx) / thin, (y - cy) / thin, (z - cz) / thin], -1)[near]
    # Lights turn with the table, not with the ring.
    nx, ny = normal[..., 0] * np.cos(turn) - normal[..., 1] * np.sin(turn), normal[..., 0] * np.sin(turn) + normal[..., 1] * np.cos(turn)
    lit = np.clip(-0.55 * nx - 0.6 * ny + 0.58 * normal[..., 2], 0, 1)
    band = 0.5 + 0.5 * np.sin(ny * 5 + nx * 3)
    colour = np.array([28, 92, 150], np.float32) + lit[..., None] * np.array([60, 105, 95], np.float32) + (band * 0.22)[..., None] * np.array([70, 120, 130], np.float32)
    colour += (lit**22)[..., None] * np.array([190, 160, 90], np.float32)
    alpha = cv2.GaussianBlur((best > -1e8).astype(np.float32), (3, 3), 0)
    return np.dstack([np.clip(colour, 0, 255), alpha])


def rings(seconds: float) -> Iterator[np.ndarray]:
    rng = np.random.default_rng(11)
    sheet = paper(np.random.default_rng(7))
    many = 46
    places = []
    for n in range(many):
        far = rng.random() ** 0.6
        angle = rng.uniform(0, 2 * np.pi)
        size = rng.choice([44, 50, 58, 66, 74])
        places.append((W * 0.5 + np.cos(angle) * far * 430, H * 0.52 + np.sin(angle) * far * 215, size, rng.uniform(0.5, 0.95), rng.uniform(-0.9, 0.9)))
    drawn = [ring(s, tilt, turn) for _, _, s, tilt, turn in places]
    # The first ones come slowly, then more and more people are in the line.
    times = 0.25 + (seconds - 2.0) * (np.arange(many) / many) ** 0.55
    laid = 0
    for beat in range(int(seconds * 12) + 1):
        now = beat / 12
        while laid < many and now >= times[laid] + 0.17:
            _place(sheet, drawn[laid], places[laid], 0)
            laid += 1
        picture = sheet.copy()
        for n in range(laid, many):
            if times[n] <= now:
                _place(picture, drawn[n], places[n], (1 - (now - times[n]) / 0.17) * 70)
        yield picture


def _place(picture: np.ndarray, top: np.ndarray, place: tuple[float, ...], above: float) -> None:
    x, y = round(place[0] - top.shape[1] / 2), round(place[1] - top.shape[0] / 2 - above)
    shadow = np.zeros((H, W), np.float32)
    dy, dx = round(10 + above), round(9 + above * 0.4)
    x0, y0 = max(0, x + dx), max(0, y + dy)
    x1, y1 = min(W, x + dx + top.shape[1]), min(H, y + dy + top.shape[0])
    shadow[y0:y1, x0:x1] = top[y0 - y - dy : y1 - y - dy, x0 - x - dx : x1 - x - dx, 3]
    shade(picture, cv2.GaussianBlur(shadow, (0, 0), 6 + above * 0.12), 0.42)
    lay(picture, top, x, y)


def railway(seconds: float, lit_from: float) -> Iterator[np.ndarray]:
    rng = np.random.default_rng(5)
    base = paper(np.random.default_rng(7))
    t = np.linspace(0, 1, 2400)
    across = -60 + t * (W + 120)
    down = 640 - 150 * t + 70 * np.sin(t * 9.5) + 26 * np.sin(t * 23 + 1)
    coast = down + 105 + 30 * np.sin(t * 31) + 16 * np.sin(t * 67)
    # The sea is a torn sheet of blue paper laid along the coast.
    sea = np.zeros((H, W), np.uint8)
    cv2.fillPoly(sea, [np.vstack([np.stack([across, coast], 1), [[W + 60, H + 60], [-60, H + 60]]]).astype(np.int32)], 255)
    edge = cv2.GaussianBlur(sea.astype(np.float32) / 255, (3, 3), 0)
    shade(base, np.roll(cv2.GaussianBlur(edge, (0, 0), 9), -7, 0), 0.30)
    grain = cv2.GaussianBlur(rng.normal(0, 7, (H, W)).astype(np.float32), (0, 0), 1.2)[..., None]
    blue = np.array([150, 122, 84], np.float32) + grain
    base += (blue - base) * edge[..., None]
    torn = np.clip(cv2.dilate(sea, np.ones((9, 9), np.uint8)).astype(np.float32) / 255 - edge, 0, 1)
    base += (np.array([222, 234, 240], np.float32) - base) * (torn * 0.9)[..., None]

    length = np.concatenate([[0], np.cumsum(np.hypot(np.diff(across), np.diff(down)))])
    middle = length[-1] * 0.56
    kept = (middle - 130, middle + 130)
    # 317 breaks along the line; the stretch that still works has none.
    breaks = rng.uniform(0, length[-1], 900)
    breaks = breaks[(breaks < kept[0] - 14) | (breaks > kept[1] + 14)][:317]
    order = np.sort(rng.uniform(0.9, min(lit_from - 0.6, seconds * 0.62), 317))

    def point(s: float) -> tuple[np.ndarray, np.ndarray]:
        i = min(len(t) - 2, int(np.searchsorted(length, s)))
        way = np.array([across[i + 1] - across[i - 1 if i else 0], down[i + 1] - down[i - 1 if i else 0]])
        way /= np.hypot(*way)
        return np.array([across[i], down[i]]), way

    spots = np.arange(0, length[-1], 13.0)
    ties = [point(s) for s in spots]
    rails = [point(s) for s in np.arange(0, length[-1], 4.0)]
    where = np.arange(0, length[-1], 4.0)

    def track(hurt: np.ndarray, glow: bool) -> np.ndarray:
        picture = base.copy()
        whole = lambda s, gap: not len(hurt) or np.min(np.abs(hurt - s)) > gap  # noqa: E731
        mask = np.zeros((H, W), np.uint8)
        jolt = np.random.default_rng(3)
        for s, (p, way) in zip(spots, ties, strict=True):
            side = np.array([-way[1], way[0]])
            turn, shift = (0.0, 0.0)
            if not whole(s, 9):
                if jolt.random() < 0.45:
                    continue
                turn, shift = jolt.uniform(-0.9, 0.9), jolt.uniform(-10, 16)
            side = np.array([side[0] * np.cos(turn) - side[1] * np.sin(turn), side[0] * np.sin(turn) + side[1] * np.cos(turn)])
            mid = p + np.array([0, shift])
            cv2.line(mask, tuple(np.round((mid - side * 15) * 8).astype(int)), tuple(np.round((mid + side * 15) * 8).astype(int)), 255, 5, cv2.LINE_AA, 3)
        steel = np.zeros((H, W), np.uint8)
        for n in range(len(rails) - 1):
            if whole(where[n], 7):
                for off in (-8, 8):
                    a, b = (q[0] + np.array([-q[1][1], q[1][0]]) * off for q in (rails[n], rails[n + 1]))
                    cv2.line(steel, tuple(np.round(a * 8).astype(int)), tuple(np.round(b * 8).astype(int)), 255, 3, cv2.LINE_AA, 3)
        both = np.maximum(mask, steel).astype(np.float32) / 255
        shade(picture, np.roll(cv2.GaussianBlur(both, (0, 0), 4), (5, 4), (0, 1)), 0.4)
        picture += (np.array([52, 78, 104], np.float32) - picture) * (mask.astype(np.float32) / 255)[..., None]
        picture += (np.array([48, 46, 46], np.float32) - picture) * (steel.astype(np.float32) / 255)[..., None]
        if glow:
            # A strip of yellow felt, the colour of Pip's scarf, under the piece that still works.
            band = np.zeros((H, W), np.uint8)
            piece = np.array([p for s, (p, _) in zip(where, rails, strict=True) if kept[0] <= s <= kept[1]])
            cv2.polylines(band, [np.round(piece * 8).astype(np.int32)], False, 255, 58, cv2.LINE_AA, 3)
            part = band.astype(np.float32) / 255 * (1 - both)
            picture += (np.array([58, 178, 236], np.float32) + grain * 1.5 - picture) * (part * 0.92)[..., None]
        return picture

    last: tuple[int, bool] | None = None
    picture = base
    for beat in range(int(seconds * 12) + 1):
        now = beat / 12
        state = (int(np.searchsorted(order, now)), now >= lit_from)
        # New breaks are shown every quarter second: the line shakes apart in steps, not smoothly.
        if last is None or (state != last and (beat % 3 == 0 or state[1] != last[1])):
            picture, last = track(breaks[: state[0]], state[1]), state
        yield picture


def barrel(seconds: float) -> Iterator[np.ndarray]:
    """A wooden barrel into which coins fall, first one by one, then many."""
    rng = np.random.default_rng(4)
    sheet = paper(np.random.default_rng(7))
    middle, top, deep, wide, flat = W // 2, 470, 400, 270, 62
    y, x = np.mgrid[0:H, 0:W].astype(np.float32)
    down = np.clip((y - top) / deep, 0, 1)
    radius = wide * (1 - 0.10 * down)
    across = (x - middle) / radius
    curve = np.sqrt(np.clip(1 - across**2, 0, 1)) * flat
    body = ((np.abs(across) < 1) & (y > top + curve) & (y < top + deep + curve * 0.9)).astype(np.float32)
    mouth = (((x - middle) / wide) ** 2 + ((y - top) / flat) ** 2 < 1).astype(np.float32)
    ground = cv2.GaussianBlur(np.roll(body, (16, 26), (0, 1)), (0, 0), 18)
    shade(sheet, ground, 0.45)
    # Staves: narrower towards the sides, each with its own tone and grain running down.
    turn = np.arcsin(np.clip(across, -0.999, 0.999)) / np.pi * 17
    tone = rng.uniform(-14, 14, 40)[(np.floor(turn) + 20).astype(int)]
    seam = np.exp(-(((turn - np.round(turn)) / 0.035) ** 2))
    lines = cv2.resize(rng.normal(0, 1, (14, 420)).astype(np.float32), (W, H), interpolation=cv2.INTER_CUBIC)
    light = 0.62 + 0.52 * np.sqrt(np.clip(1 - (across + 0.35) ** 2 / 1.9, 0, 1))
    wood = (np.array([96, 146, 188], np.float32) + (tone + lines * 6)[..., None]) * (light * (1 - 0.45 * seam))[..., None]
    for at in (0.16, 0.80):
        hoop = np.clip(1.6 - np.abs((y - curve - top) / deep - at) / 0.022, 0, 1)
        rope = 0.86 + 0.14 * np.sin(across * 95 + (y - curve) * 0.55)
        wood += (np.array([70, 118, 150], np.float32) * (light * rope)[..., None] - wood) * hoop[..., None]
    soft = cv2.GaussianBlur(body, (3, 3), 0)
    inside = cv2.GaussianBlur(mouth, (3, 3), 0)
    rim = (((x - middle) / (wide + 9)) ** 2 + ((y - top) / (flat + 7)) ** 2 < 1).astype(np.float32)
    rim = cv2.GaussianBlur(rim, (3, 3), 0)
    base = sheet + (wood - sheet) * soft[..., None]
    base += (np.array([122, 176, 212], np.float32) - base) * rim[..., None]
    base += (np.array([28, 42, 56], np.float32) * (1 + 0.8 * np.clip((y - top) / flat, -1, 1))[..., None] - base) * inside[..., None]
    front = np.clip(soft + (rim - inside) * (y > top), 0, 1)

    many = int(seconds * 7)
    begin = 0.2 + (seconds - 1.2) * (np.arange(many) / many) ** 0.6
    aside, spin = rng.uniform(-0.62, 0.62, many) * wide, rng.uniform(3, 9, many)
    silver, start = rng.random(many) < 0.45, rng.uniform(0, 3, many)
    for beat in range(int(seconds * 12) + 1):
        now = beat / 12
        picture = base.copy()
        for n in range(many):
            age = now - begin[n]
            place = -40 + 950 * age * age
            if 0 <= age and place < top + flat + 30:
                size = 25
                tall = max(3, abs(np.cos(start[n] + age * spin[n])) * size)
                spot = (round((middle + aside[n]) * 8), round(place * 8))
                metal = (196, 200, 202) if silver[n] else (84, 138, 186)
                axes = (size * 8, round(tall * 8))
                cv2.ellipse(picture, (spot[0], spot[1] + 40), axes, 0, 0, 360, tuple(c * 0.55 for c in metal), -1, cv2.LINE_AA, 3)
                cv2.ellipse(picture, spot, axes, 0, 0, 360, metal, -1, cv2.LINE_AA, 3)
                cv2.ellipse(picture, spot, (round(size * 6.1), round(tall * 6.1)), 0, 0, 360, tuple(c * 0.82 for c in metal), 2, cv2.LINE_AA, 3)
        picture += (base - picture) * front[..., None]
        yield picture


def pennants(seconds: float) -> Iterator[np.ndarray]:
    """Seven felt pennants for seven teams, best first; the red one comes last and hangs lowest."""
    rng = np.random.default_rng(9)
    base = paper(np.random.default_rng(7))
    felt = cv2.GaussianBlur(rng.normal(0, 26, (H, W)).astype(np.float32), (0, 0), 1.1)
    colours = [(120, 84, 52), (74, 122, 88), (60, 150, 206), (128, 116, 110), (142, 104, 132), (150, 150, 78), (52, 48, 190)]

    def string(x: float) -> float:
        return 235 + 300 * max(x / W, 0) ** 1.7 + 24 * np.sin(x / W * np.pi)

    line = np.array([[x, string(x)] for x in range(-20, W + 21, 10)])
    for beat in range(int(seconds * 12) + 1):
        now = beat / 12
        picture = base.copy()
        ink, dark = np.zeros((H, W), np.uint8), np.zeros((H, W), np.uint8)
        cv2.polylines(dark, [np.round((line + [6, 9]) * 8).astype(np.int32)], False, 255, 5, cv2.LINE_AA, 3)
        parts = []
        for n in range(7):
            age = now - 0.25 - n * (seconds * 0.55 / 7) - (0.9 if n == 6 else 0)
            if age < 0:
                continue
            left = 118 + n * 245
            swing = 0.30 * np.exp(-age * 2.6) * np.cos(age * 9) + 0.012 * np.sin(now * 2 + n)
            a, b = np.array([left, string(left)]), np.array([left + 205, string(left + 205)])
            tip = (a + b) / 2 + np.array([np.sin(swing), np.cos(swing)]) * 300
            parts.append((np.round(np.array([a, b, tip]) * 8).astype(np.int32), colours[n]))
            cv2.fillPoly(dark, [parts[-1][0] + [72, 104]], 255, cv2.LINE_AA, 3)
        shade(picture, cv2.GaussianBlur(dark.astype(np.float32) / 255, (0, 0), 7), 0.36)
        for shape, colour in parts:
            cloth = np.zeros((H, W), np.uint8)
            cv2.fillPoly(cloth, [shape], 255, cv2.LINE_AA, 3)
            mask = cloth.astype(np.float32) / 255
            edge = mask - cv2.erode(cloth, np.ones((13, 13), np.uint8)).astype(np.float32) / 255
            picture += (np.array(colour, np.float32) + (felt + 26 * edge)[..., None] - picture) * mask[..., None]
        cv2.polylines(ink, [np.round(line * 8).astype(np.int32)], False, 255, 6, cv2.LINE_AA, 3)
        picture += (np.array([92, 128, 156], np.float32) - picture) * (ink.astype(np.float32) / 255)[..., None]
        yield picture


def photo(seconds: float, source: Path, *look: float) -> Iterator[np.ndarray]:
    """A slow move over a real photo. Look: from x, y, zoom, to x, y, zoom; x and y name the middle, 0 to 1, zoom 1 fills the picture."""
    whole = cv2.imdecode(np.fromfile(source, np.uint8), cv2.IMREAD_COLOR)
    fill = max(W / whole.shape[1], H / whole.shape[0])
    # Made smaller first, so that thin lines do not flicker while the picture moves.
    keep = min(1.0, fill * max(look[2], look[5]) * 1.15)
    if keep < 1:
        whole = cv2.resize(whole, None, fx=keep, fy=keep, interpolation=cv2.INTER_AREA)
        fill = max(W / whole.shape[1], H / whole.shape[0])
    high, wide = whole.shape[:2]
    for n in range(round(seconds * FPS) + 1):
        part = min(1.0, n / (seconds * FPS))
        x, y, zoom = (a + (b - a) * part for a, b in zip(look[:3], look[3:6], strict=True))
        scale = fill * zoom
        left = np.clip(x * wide * scale - W / 2, 0, max(0, wide * scale - W))
        top = np.clip(y * high * scale - H / 2, 0, max(0, high * scale - H))
        yield cv2.warpAffine(whole, np.float32([[scale, 0, -left], [0, scale, -top]]), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def save(frames: Iterator[np.ndarray], output: Path, seconds: float, rate: int = 12) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    command = [
        CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(rate), "-i", "-",
        "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", str(seconds), "-r", str(FPS), "-c:v", "libx264", "-preset", "fast",
        "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", str(output),
    ]  # fmt: skip
    writer = subprocess.Popen(command, stdin=subprocess.PIPE)
    for frame in frames:
        writer.stdin.write(np.clip(frame, 0, 255).astype(np.uint8).tobytes())  # type: ignore[union-attr]
    writer.stdin.close()  # type: ignore[union-attr]
    if writer.wait():
        raise RuntimeError("ffmpeg không ghi được cảnh giấy")


SCENES: dict[str, Callable[..., Iterator[np.ndarray]]] = {"rings": rings, "railway": railway, "barrel": barrel, "pennants": pennants}

if __name__ == "__main__":
    kind, target, length, *rest = sys.argv[1:]
    if kind == "photo":
        save(photo(float(length), Path(rest[0]), *map(float, rest[1:])), Path(target), float(length), FPS)
    else:
        save(SCENES[kind](float(length), *map(float, rest)), Path(target), float(length))
