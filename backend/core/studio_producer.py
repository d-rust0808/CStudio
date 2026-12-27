"""
Multi-take studio rendering for episode shots.

Renders several candidate takes per shot (optionally across a rotating pool of
GPM browser profiles), scores each take with the OpenCV continuity quality gate,
and selects the strongest non-hard-failed take.  All optional dependencies are
imported lazily so this module stays importable without OpenCV installed.
"""

from __future__ import annotations

import asyncio
import inspect
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Awaitable, Callable

TAKES_ENV_VAR = "STUDIO_TAKES_PER_SHOT"
MIN_TAKES = 1
MAX_TAKES = 3

RenderFn = Callable[[Any, int, str | None], Awaitable[str]]
QcFn = Callable[[str], dict[str, Any]]
EmitFn = Callable[[str, str, dict[str, Any]], None]
ContentFn = Callable[[str], Awaitable[dict[str, Any] | None]]

CONTENT_SCORE_KEYS = ("expressiveness_score", "action_match_score", "progression_score")
CONTENT_FLAT_THRESHOLD = 0.45
CONTENT_WEIGHT = 0.60
VISION_REJECTED_PENALTY = 0.30

__all__ = [
    "CONTENT_FLAT_THRESHOLD",
    "CONTENT_SCORE_KEYS",
    "StudioProducer",
    "TakeResult",
    "combine_content_scores",
    "plan_take_counts",
    "score_take",
]


def combine_content_scores(review: dict[str, Any] | None) -> float | None:
    """
    Merge the three content criteria into 0..1, or None if any is missing.

    The weakest criterion counts extra, so a pretty shot in which nothing
    happens cannot hide behind the other two.
    """
    values: list[float] = []
    for key in CONTENT_SCORE_KEYS:
        value = (review or {}).get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        values.append(max(0.0, min(1.0, float(value))))
    return round(0.7 * sum(values) / len(values) + 0.3 * min(values), 4)


def _as_text(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _shot_id(shot: Any) -> str:
    return _as_text(getattr(shot, "shot_id", ""))


def _clamp_takes(value: Any) -> int:
    try:
        takes = int(value)
    except (TypeError, ValueError):
        return MIN_TAKES
    return max(MIN_TAKES, min(MAX_TAKES, takes))


def _env_takes() -> int | None:
    raw = os.environ.get(TAKES_ENV_VAR)
    if raw is None or not raw.strip():
        return None
    try:
        return int(raw.strip())
    except (TypeError, ValueError):
        return None


def _movement_is_static(camera_movement: str) -> bool:
    movement = _as_text(camera_movement).lower()
    if not movement:
        return True
    return any(
        token in movement
        for token in ("static", "locked-off", "locked off", "fixed tripod", "fixed camera")
    )


def _auto_takes_for_shot(shot: Any) -> int:
    dialogue = _as_text(getattr(shot, "spoken_dialogue_en", None))
    framing = _as_text(getattr(shot, "camera_framing_and_lens", None)).lower()
    movement = _as_text(getattr(shot, "camera_movement", None))
    action = _as_text(getattr(shot, "primary_single_action", None))

    if dialogue and ("close" in framing or "close-up" in framing):
        return 2
    if action and not _movement_is_static(movement):
        return 2
    return 1


def plan_take_counts(project: Any, default_takes: int | None = None) -> dict[str, int]:
    """
    Decide how many candidate takes to render for every shot in `project`.

    `default_takes` (or the STUDIO_TAKES_PER_SHOT env var) is an explicit
    override applied to all shots and clamped to 1..3.  Without an override the
    auto policy renders 2 takes for dialogue close-ups and for moving shots with
    a clear single action, and 1 take otherwise.
    """
    override = default_takes if default_takes is not None else _env_takes()
    override_takes = _clamp_takes(override) if override is not None else None

    counts: dict[str, int] = {}
    for shot in list(getattr(project, "shots", None) or []):
        shot_key = _shot_id(shot)
        if override_takes is not None:
            counts[shot_key] = override_takes
        else:
            counts[shot_key] = _clamp_takes(_auto_takes_for_shot(shot))
    return counts


@dataclass
class TakeResult:
    shot_id: str
    take_index: int
    video_path: str
    qc: dict[str, Any] = field(default_factory=dict)
    score: float = 0.0
    hard_fail: bool = False
    reasons: list[str] = field(default_factory=list)
    technical_score: float = 0.0
    content_score: float | None = None  # None = nobody reviewed the content


def score_take(
    qc: dict[str, Any],
    shot: Any,
    video_path: str,
    take_index: int = 0,
    content_review: dict[str, Any] | None = None,
) -> TakeResult:
    """
    Convert a raw OpenCV QC payload, plus an optional AI content review, into a
    normalized 0..1 take score.

    With a review, content outweighs technique so a clean but dull take loses to
    a lively one.  Without one the score is technical only and says so.

    A hard failure (`passed is False`) always starts from 0.0, so bonus gates
    can never let a failed take outrank a passing one.  Every QC field is read
    defensively because older engines emit slightly different shapes.
    """
    qc = qc if isinstance(qc, dict) else {}
    shot_id = _shot_id(shot)

    hard_fail = qc.get("passed") is False
    passed = qc.get("passed") is True

    score = 0.55 if passed else 0.0
    reasons: list[str] = []
    if passed:
        reasons.append("qc_passed")
    elif hard_fail:
        reasons.append("hard_fail")

    gate = qc.get("cinematography_gate")
    if gate is True or gate in ("passed", "pass"):
        score += 0.15
        reasons.append("cinematography_gate_passed")

    camera_motion = qc.get("camera_motion")
    motion_compliant = bool(
        isinstance(camera_motion, dict) and camera_motion.get("compliant") is True
    ) or qc.get("camera_motion_compliant") is True
    if motion_compliant:
        score += 0.10
        reasons.append("camera_motion_compliant")

    # Duration bonus only when QC exposes duration_sec (no ffprobe fallback).
    duration_sec = qc.get("duration_sec")
    if duration_sec is not None:
        try:
            actual_duration = float(duration_sec)
            target_duration = float(getattr(shot, "duration_target_sec", 0.0) or 0.0)
        except (TypeError, ValueError):
            actual_duration, target_duration = 0.0, 0.0
        if target_duration > 0:
            if abs(actual_duration - target_duration) <= 0.30 * target_duration:
                score += 0.10
                reasons.append("duration_within_30pct")
            else:
                reasons.append("duration_off_target")

    if qc.get("luminance_ok") is True:
        score += 0.05
        reasons.append("luminance_ok")

    flags = qc.get("cinematography_flags")
    if isinstance(flags, list) and flags:
        score -= 0.20
        reasons.append(f"cinematography_flags:{len(flags)}")

    reviewed = isinstance(content_review, dict) and content_review.get("content_reviewed") is True
    if reviewed and content_review.get("passed") is False:
        score -= VISION_REJECTED_PENALTY
        reasons.append("vision_rejected")

    technical_score = round(max(0.0, min(1.0, score)), 4)
    content_score = combine_content_scores(content_review) if reviewed else None
    score = technical_score
    if content_score is None:
        reasons.append("content_not_reviewed")
    elif not hard_fail:
        score = round((1.0 - CONTENT_WEIGHT) * technical_score + CONTENT_WEIGHT * content_score, 4)
        reasons.append("content_flat" if content_score < CONTENT_FLAT_THRESHOLD else "content_ok")

    return TakeResult(
        shot_id=shot_id,
        take_index=take_index,
        video_path=video_path,
        qc=qc,
        score=score,
        hard_fail=hard_fail,
        reasons=reasons,
        technical_score=technical_score,
        content_score=content_score,
    )


class StudioProducer:
    """Render, score, and select the best take for one or more shots."""

    def __init__(
        self,
        project_dir: Path,
        emit: EmitFn | None = None,
    ) -> None:
        self.project_dir = Path(project_dir)
        self._emit_callback = emit
        self.last_take_results: list[TakeResult] = []

    async def _emit(
        self,
        event_type: str,
        message: str,
        payload: dict[str, Any],
    ) -> None:
        """Fan out an event without ever letting a listener break rendering."""
        if self._emit_callback is None:
            return
        try:
            outcome = self._emit_callback(event_type, message, payload)
            if inspect.isawaitable(outcome):
                await outcome
        except Exception:
            return

    def _default_qc_fn(self, shot: Any) -> QcFn:
        """
        Build the default QC closure over ContinuityEngine.

        ContinuityEngine is imported lazily so importing this module never pulls
        cv2/numpy into lightweight callers and no import cycle can form.
        """
        engine: Any = None

        def _qc(video_path: str) -> dict[str, Any]:
            nonlocal engine
            if engine is None:
                from backend.core.continuity_engine import ContinuityEngine

                engine = ContinuityEngine(self.project_dir)
            return engine.inspect_shot_quality_opencv(
                Path(video_path),
                _shot_id(shot),
                min_duration_sec=3.5,
                directed_camera_movement=_as_text(getattr(shot, "camera_movement", None)),
            )

        return _qc

    async def render_shot_takes(
        self,
        shot: Any,
        render_fn: RenderFn,
        n_takes: int,
        profile_ids: list[str] | None = None,
        qc_fn: QcFn | None = None,
        max_concurrent: int = 3,
        content_fn: ContentFn | None = None,
    ) -> TakeResult:
        """
        Render `n_takes` candidates concurrently and return the best one.

        When at least two takes survive the technical gate, `content_fn` reviews
        each so the livelier one can win.

        `render_fn` is awaited as `render_fn(shot, take_index, profile_id)` and
        must return the rendered video path.  Profile ids rotate round-robin by
        take index.  A single failing take becomes a hard-failed TakeResult but
        never aborts the remaining takes.
        """
        shot_key = _shot_id(shot)
        total_takes = max(1, int(n_takes))
        profiles = list(profile_ids) if profile_ids else []
        active_qc = qc_fn if qc_fn is not None else self._default_qc_fn(shot)
        semaphore = asyncio.Semaphore(max(1, int(max_concurrent)))

        async def _render_one(take_index: int) -> TakeResult:
            profile_id = profiles[take_index % len(profiles)] if profiles else None
            async with semaphore:
                try:
                    rendered_path = await render_fn(shot, take_index, profile_id)
                    video_path = "" if rendered_path is None else str(rendered_path)
                    qc = active_qc(video_path)
                    if inspect.isawaitable(qc):
                        qc = await qc
                    if not isinstance(qc, dict):
                        qc = {}
                    result = score_take(qc, shot, video_path, take_index=take_index)
                except Exception as exc:  # one bad take must not kill the batch
                    result = TakeResult(
                        shot_id=shot_key,
                        take_index=take_index,
                        video_path="",
                        qc={},
                        score=0.0,
                        hard_fail=True,
                        reasons=[f"render_error: {exc}"],
                    )

            event_payload: dict[str, Any] = {
                "shot_id": shot_key,
                "take_index": take_index,
                "profile_id": profile_id,
                "score": result.score,
                "video_path": result.video_path,
                "reasons": list(result.reasons),
            }
            if result.hard_fail:
                await self._emit(
                    "studio_take_failed",
                    f"Shot {shot_key} take {take_index} failed: {'; '.join(result.reasons) or 'unknown'}",
                    event_payload,
                )
            else:
                await self._emit(
                    "studio_take_rendered",
                    f"Shot {shot_key} take {take_index} scored {result.score:.4f}",
                    event_payload,
                )
            return result

        results = list(await asyncio.gather(*(_render_one(i) for i in range(total_takes))))

        async def _review(result: TakeResult) -> TakeResult:
            try:
                review = await content_fn(result.video_path)  # type: ignore[misc]
            except Exception:
                review = None
            return score_take(
                result.qc, shot, result.video_path, take_index=result.take_index, content_review=review
            )

        candidates = [r for r in results if not r.hard_fail]
        if content_fn is not None and len(candidates) > 1:
            reviewed = {r.take_index: r for r in await asyncio.gather(*(_review(r) for r in candidates))}
            results = [reviewed.get(r.take_index, r) for r in results]
            candidates = list(reviewed.values())
        self.last_take_results.extend(results)

        # Blended and technical-only scores are not comparable: if any candidate
        # went unreviewed, rank all of them on technique alone.
        use_blended = all(r.content_score is not None for r in candidates)
        best = max(
            results,
            key=lambda r: (not r.hard_fail, r.score if use_blended else r.technical_score, -r.take_index),
        )
        await self._emit(
            "studio_best_take_selected",
            f"Shot {shot_key}: selected take {best.take_index} ({best.score:.4f})",
            {
                "shot_id": shot_key,
                "take_index": best.take_index,
                "score": best.score,
                "content_score": best.content_score,
                "reasons": list(best.reasons),
                "n_takes": total_takes,
                "video_path": best.video_path,
            },
        )
        return best

    async def render_batch(
        self,
        shots: list[Any],
        render_fn: RenderFn,
        take_counts: dict[str, int],
        profile_ids: list[str] | None = None,
        qc_fn: QcFn | None = None,
        max_parallel_shots: int = 2,
        max_concurrent_takes: int = 3,
        content_fn: ContentFn | None = None,
    ) -> dict[str, TakeResult]:
        """Render every shot under a shot-level semaphore; return best per shot."""
        shot_semaphore = asyncio.Semaphore(max(1, int(max_parallel_shots)))

        async def _render_shot(shot: Any) -> tuple[str, TakeResult]:
            shot_key = _shot_id(shot)
            n_takes = int(take_counts.get(shot_key, 1) or 1)
            async with shot_semaphore:
                best = await self.render_shot_takes(
                    shot,
                    render_fn,
                    n_takes,
                    profile_ids=profile_ids,
                    qc_fn=qc_fn,
                    max_concurrent=max_concurrent_takes,
                    content_fn=content_fn,
                )
            return shot_key, best

        pairs = await asyncio.gather(*(_render_shot(shot) for shot in list(shots)))
        return dict(pairs)
