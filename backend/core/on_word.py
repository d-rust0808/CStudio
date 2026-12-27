"""A picture belongs to certain words: it comes on when the voice says them, and somebody checks that it did.

Clips used to be played one after the other, each for its own length, so the drawer closed while the voice was still at the button."""

from __future__ import annotations

import re
from itertools import pairwise
from typing import Any

# The picture is there a moment before its word. A clip may be slowed this much to last until the next picture is due.
EARLY, SLOWEST = 0.1, 1.2
# No view stays longer than this: the second half of the clip is seen from nearer.
LONG_VIEW, NEARER = 4.5, [1.2, 0.5, 0.4]
# Off by more than this, a viewer sees one thing and hears another.
NOTICED = 1.0


def _words(text: str) -> list[str]:
    return [re.sub(r"[^\w]", "", w.lower()) for w in text.split()]


def first_words(narration: str, phrases: list[str]) -> list[int | None]:
    """Where in the narration each phrase begins, looked for in the order given; None for one that is not there or comes too early."""
    said, found, after = _words(narration), [], 0
    for phrase in phrases:
        want = _words(phrase)
        spot = next((n for n in range(after, len(said) - len(want) + 1) if want and said[n : n + len(want)] == want), None)
        found.append(spot)
        after = after if spot is None else spot + 1
    return found


def changes(due: list[float], lengths: list[float], seconds: float) -> list[float]:
    """When each picture comes on, and the end: as near to when it is due as the lengths of the clips allow."""
    if sum(lengths) * SLOWEST <= seconds:
        # Too little was filmed: every clip is slowed alike.
        at = [0.0]
        for length in lengths:
            at.append(at[-1] + length * seconds / sum(lengths))
        return at
    at = [0.0, *(max(0.0, d - EARLY) for d in due[1:]), seconds]
    for n, length in enumerate(lengths[:-1]):
        at[n + 1] = max(at[n], min(at[n + 1], at[n] + length * SLOWEST))
    for n in range(len(lengths) - 1, 0, -1):
        at[n] = max(at[n], at[n + 1] - lengths[n] * SLOWEST)
    return at


def cut_on_words(narration: str, clips: list[dict[str, Any]], spoken: list[float], seconds: float, pace: float = 1.0) -> list[tuple[list[Any], float]]:
    """(shot, how much slower it runs) for clips that each say in `on` which words they belong to. `spoken`: when each word begins."""
    starts = first_words(narration, [c["on"] for c in clips])
    if None in starts:
        raise ValueError(f"lời kể không có, hoặc có sai thứ tự: {', '.join(c['on'] for c, s in zip(clips, starts, strict=True) if s is None)}")
    lengths = [float(c.get("seconds", 15)) for c in clips]
    at, shots = changes([spoken[s] for s in starts], lengths, seconds), []  # type: ignore[index]
    for clip, length, (begin, end) in zip(clips, lengths, pairwise(at), strict=True):
        shown = end - begin
        if shown < 0.04:
            continue
        used = min(length, shown * pace)
        looks = [[], clip.get("close", NEARER)] if shown > LONG_VIEW else [[]]
        for n, look in enumerate(looks):
            shots.append(([clip["id"], used * n / len(looks), used * (n + 1) / len(looks), *look], shown / used))
    return shots


def timeline(shots: list[tuple[list[Any], float]]) -> list[tuple[str, float, float]]:
    """(clip, from, to) in the passage."""
    rows, at = [], 0.0
    for (clip, begin, end, *_), slower in shots:
        rows.append((clip, at, at + (end - begin) * slower))
        at = rows[-1][2]
    return rows


def out_of_step(narration: str, clips: list[dict[str, Any]], spoken: list[float], shots: list[tuple[list[Any], float]]) -> dict[str, float]:
    """Pictures that are not on the screen when their words are said: seconds late, or early if below zero."""
    named = [c for c in clips if c.get("on")]
    rows, wrong = timeline(shots), {}
    for clip, start in zip(named, first_words(narration, [c["on"] for c in named]), strict=True):
        mine = [(begin, end) for name, begin, end in rows if name == clip["id"]]
        if start is None or not mine:
            continue
        said = spoken[start]
        off = min((begin - said if said < begin else min(0.0, end - said) for begin, end in mine), key=abs)
        if abs(off) > NOTICED:
            wrong[clip["id"]] = round(off, 1)
    return wrong
