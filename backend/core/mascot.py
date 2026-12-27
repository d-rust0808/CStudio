"""
The channel's mascot in many poses, as pictures with a transparent background.

The bot draws six poses in one picture on flat magenta, a colour the mascot does not have (it is blue, green,
yellow, brown and white). Each pose is then cut out by itself.
    python -m backend.core.mascot [number of sheets]
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from backend.config import CONFIG
from backend.providers.base import ProviderError
from backend.providers.bot_studio import BotStudio, Refused

FOLDER = CONFIG.workspace_root / "_mascot"
DESIGN = FOLDER / "A_globe.png"
PER_SHEET = 6


def sheet_prompt(poses: list[str]) -> str:
    listed = " ".join(f"{n}) {pose}." for n, pose in enumerate(poses, 1))
    return (
        "The picture shows a character. Draw this exact same character six times, each time in a different pose: same felt globe "
        "body, face, eyes, mustard scarf, white mittens, brown arms and legs, yellow boots and brown backpack, same size. "
        "Two rows of three, wide empty space between the figures, nothing touches or overlaps, no figure is cut off, no lines or "
        "labels. The whole background is one flat pure magenta #FF00FF, no floor, no shadow, no magenta light on the character. "
        f"Row one 1-3, row two 4-6: {listed} Lively, expressive, clear silhouettes. 16:9, no text."
    )


def cut_out(picture: np.ndarray) -> np.ndarray:
    """BGR on magenta to BGRA. Magenta is where red and blue both rise above green."""
    image = picture.astype(np.float32)
    # The bot's background is never exactly #FF00FF: measure it along the border.
    border = np.concatenate([image[:12].reshape(-1, 3), image[-12:].reshape(-1, 3)])
    back = np.median(border, axis=0)
    strength = min(back[0], back[2]) - back[1]
    if strength < 80:
        raise ValueError("nền không phải màu hồng")
    share = np.clip((np.minimum(image[..., 0], image[..., 2]) - image[..., 1]) / strength, 0.0, 1.0)
    alpha = np.clip((0.75 - share) / 0.6, 0.0, 1.0)
    alpha = cv2.erode(alpha, np.ones((3, 3), np.uint8))  # the outermost pixel is mostly background
    colour = np.clip((image - share[..., None] * back) / np.maximum(1.0 - share[..., None], 0.25), 0, 255)
    # What is left of the pink light on the rim: near the edge, red and blue may not both exceed green.
    rim = cv2.dilate((alpha < 0.98).astype(np.uint8), np.ones((9, 9), np.uint8)) > 0
    extra = np.clip(np.minimum(colour[..., 0], colour[..., 2]) - colour[..., 1], 0, None) * rim
    colour[..., 0] -= extra
    colour[..., 2] -= extra
    return np.dstack([colour, alpha * 255]).astype(np.uint8)

def split(sheet: np.ndarray) -> list[np.ndarray]:
    """The figures of a sheet in reading order. Loose parts, such as a held object, go with the nearest figure."""
    cut = cut_out(sheet)
    solid = (cut[..., 3] > 128).astype(np.uint8)
    count, labels, stats, centres = cv2.connectedComponentsWithStats(solid, connectivity=8)
    height, width = solid.shape
    big = [n for n in range(1, count) if stats[n, cv2.CC_STAT_AREA] > height * width * 0.012]
    if len(big) != PER_SHEET:
        raise ValueError(f"thấy {len(big)} hình thay vì {PER_SHEET}")
    owner = {n: n for n in big}
    for n in range(1, count):
        if n not in owner and stats[n, cv2.CC_STAT_AREA] > 60:
            owner[n] = min(big, key=lambda m: float(np.hypot(*(centres[n] - centres[m]))))
    rows = sorted(big, key=lambda n: centres[n][1])
    ordered = sorted(rows[:3], key=lambda n: centres[n][0]) + sorted(rows[3:], key=lambda n: centres[n][0])
    figures = []
    for figure in ordered:
        mine = np.isin(labels, [n for n, m in owner.items() if m == figure]).astype(np.uint8)
        x, y, w, h = cv2.boundingRect(mine)
        if x <= 1 or y <= 1 or x + w >= width - 1 or y + h >= height - 1:
            raise ValueError("một hình bị cắt ở mép")
        near = cv2.dilate(mine, np.ones((7, 7), np.uint8))
        single = cut.copy()
        single[..., 3] = single[..., 3] * near
        pad = 12
        figures.append(single[max(0, y - pad) : y + h + pad, max(0, x - pad) : x + w + pad])
    return figures


def store(sheet: Path, poses: list[dict[str, str]]) -> None:
    picture = cv2.imdecode(np.fromfile(sheet, np.uint8), cv2.IMREAD_COLOR)
    (FOLDER / "poses").mkdir(exist_ok=True)
    for pose, figure in zip(poses, split(picture), strict=True):
        cv2.imencode(".png", figure)[1].tofile(FOLDER / "poses" / f"{pose['id']}.png")


async def make(sheets: int | None = None, say: Any = print) -> list[str]:
    """Draw every pose of poses.json that has no picture yet. Returns what failed."""
    poses = json.loads((FOLDER / "poses.json").read_text(encoding="utf-8"))
    groups = [poses[n : n + PER_SHEET] for n in range(0, len(poses), PER_SHEET)]
    todo = [g for g in groups if not all((FOLDER / "poses" / f"{p['id']}.png").is_file() for p in g)][:sheets]
    failed = []

    async def one(studio: BotStudio, group: list[dict[str, str]]) -> None:
        name = group[0]["id"]
        for attempt in (1, 2):
            sheet = FOLDER / "sheets" / f"{name}_{attempt}.png"
            try:
                if not sheet.is_file():
                    await studio.make("image", sheet_prompt([p["pose"] for p in group]), sheet, [DESIGN])
                await asyncio.to_thread(store, sheet, group)
                return
            except Refused as exc:
                failed.append(f"{name}: bot từ chối: {exc}")
                return
            except (ProviderError, ValueError) as exc:
                say(f"{name} lần {attempt}: {exc}")
        failed.append(name)

    async with BotStudio(say) as studio:
        await asyncio.gather(*(one(studio, g) for g in todo))
    return failed


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    began = time.monotonic()
    wrong = asyncio.run(
        make(int(sys.argv[1]) if len(sys.argv) > 1 else None, lambda m: print(f"+{time.monotonic() - began:.0f}s {m}", flush=True))
    )
    print("chưa được:", wrong)