"""
Every shot with people must end differently from how it starts (B1, B3 of NANG_CAP_THEO_REDON.md).

`write_shot_progressions` asks the AI for one specific visible change per shot, after framing is
final. `apply_progressions` copies it into the world state and choreography, inventing a simple
change by rule where the AI gave none. `progression_sentence` puts it in the video prompt.

The change has to happen while the line is spoken: clips are trimmed right after the last word.
"""

from __future__ import annotations

import asyncio
import re
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Literal

from pydantic import BaseModel, Field

from backend.core.agy_cli import agy_model, ask_agy

if TYPE_CHECKING:
    from backend.core.continuity_engine import EpisodeProject, ShotSpec

BATCH_SIZE = 12
MAX_PARALLEL_BATCHES = 4

# The sentence that used to be pasted into 76% of all shots.
BOILERPLATE_CHOREOGRAPHY = "shifts weight subtly with natural chest breathing"
_END_MARK = "; by the last frame "
_AUTHORED = ("ai", "user")  # written for this exact shot, unlike the built-in rules
_FILLER_RE = re.compile(r",?\s*speaking with natural human emotion\b", re.IGNORECASE)

_STATIC_RE = re.compile(
    r"\b(?:remains?|stays?|continues?|keeps?)\s+(?:\w+\s+)?(?:still|standing|motionless|frozen|unchanged|composed|the same)\b"
    r"|\b(?:chest|natural|subtle|gentle)\s+breathing\b|\bshifts\s+weight\b|\bmicro-|\bno\s+(?:change|movement)\b",
    re.IGNORECASE,
)
# A chest-up solo keyframe is locked to a standing pose, so these cannot be filmed in it.
_SOLO_UNFILMABLE_RE = re.compile(
    r"\b(?:sits?|kneels?|crouches|walks?|runs?|exits?|leaves|lies|jumps?)\b"
    r"|\b(?:another|other|second)\s+(?:person|man|woman)\b|\bpartner\b",
    re.IGNORECASE,
)
_FLOW_UNSAFE_RE = re.compile(r"\b(?:slaps?|blood|bloody|naked|nude|lingerie|sex|sexual|bed)\b", re.IGNORECASE)

# The scripted action already changes something visible.
_CHANGE_VERB_RE = re.compile(
    r"\b(?:steps?|walks?|strides?|lunges?|lifts?|raises?|lowers?|drops?|places?|sets|slides?|kneels?|rises|stands from|"
    r"sits down|turns?|opens?|closes?|removes?|unfolds?|folds?|pulls?|pushes|tears?|hands|catches|collapses|sinks|"
    r"reaches|grabs?|picks?|throws?|tosses|flicks?|presses|leans?|backs away|recoils?|spins?|storms?)\b",
    re.IGNORECASE,
)

# Used in the prompt right after the scripted action, when that action is the change.
_FINISH_ACTION = ("completes this action in full", "has clearly finished it")

_SOLO_RULES: tuple[tuple[str, str], ...] = (
    ("leans in slowly, closing the distance", "stands noticeably closer with chin level"),
    ("lowers the gaze for a beat, then lifts it sharply", "stares straight ahead with jaw set"),
    ("draws back half a step as the shoulders tighten", "stands half a step back, guarded"),
    ("brings one open hand slowly up to the chest", "holds that hand flat over the heart"),
    ("straightens up while drawing a slow breath in", "stands visibly taller with chin raised"),
    ("shakes the head once, slowly", "holds the head tilted with brows drawn together"),
    ("lets the shoulders drop as the breath leaves", "stands with lowered shoulders and softened eyes"),
)
_GROUP_RULES: tuple[tuple[str, str], ...] = (
    ("takes one slow step toward {other}", "stands one step closer to {other}"),
    ("turns the shoulders to face {other} squarely", "faces {other} head-on"),
    ("draws back half a step from {other}", "stands half a step further from {other}"),
    ("raises one open hand to stop {other}", "holds that hand between them"),
    ("leans toward {other} while lowering the head", "holds eye contact with {other} from closer range"),
)


class ShotChange(BaseModel):
    shot_id: str
    character_id: str = Field(description="Who changes. Must be one of the characters listed in frame for this shot.")
    change_type: Literal["position", "posture", "prop", "gaze", "gesture"]
    during: str = Field(
        description="What this person visibly does while the line is spoken. Starts with a present-tense verb, "
        "without the name. 6 to 18 words."
    )
    end_state: str = Field(
        description="How this person looks in the last frame, clearly different from the first frame. Starts with a "
        "present-tense verb, without the name. 4 to 14 words."
    )


class ShotChangeBatch(BaseModel):
    changes: list[ShotChange] = Field(min_length=1, description="One complete entry for every shot in the list")


def strip_filler(action: str) -> str:
    """Remove the stock acting phrase older bibles carry in every action."""
    return re.sub(r"\s+([,.])", r"\1", _FILLER_RE.sub("", action or "")).strip(" ,")


def _name(project: EpisodeProject, character_id: str) -> str:
    character = project.characters.get(character_id)
    return character.name if character else character_id


def _is_spoken(shot: ShotSpec) -> bool:
    return bool((shot.spoken_dialogue_en or "").strip()) or any(
        (turn.get("line") or "").strip() for turn in shot.dialogue_turns
    )


def _without_end_mark(position: str) -> str:
    return (position or "").split(_END_MARK, 1)[0]


def _has_authored_change(shot: ShotSpec) -> bool:
    """True when the script itself already defines a different end state."""
    start, end = shot.world_state_start, shot.world_state_end
    for cid, before in start.character_positions.items():
        after = _without_end_mark(end.character_positions.get(cid, "")).split(" before turning ", 1)[0].strip()
        if after and after != (before or "").strip():
            return True
    return any(
        (end.character_held_props.get(cid) or before) != before
        for cid, before in start.character_held_props.items()
    )


def needs_change(shot: ShotSpec) -> bool:
    """Shots without people (prop inserts) may stay static; everyone else has to change."""
    return bool(shot.world_state_start.character_positions) and not _has_authored_change(shot)


def clear_end_marks(project: EpisodeProject) -> None:
    """Undo a previous `apply_progressions` on the end positions so planning can be repeated."""
    for shot in project.shots:
        positions = shot.world_state_end.character_positions
        for cid, text in list(positions.items()):
            positions[cid] = _without_end_mark(text)


def _set_rule_change(project: EpisodeProject, shot: ShotSpec, turn: int) -> None:
    present = list(shot.world_state_start.character_positions)
    actor = shot.speaking_character_id if shot.speaking_character_id in present else present[0]
    shot.progression_character_id = actor
    shot.progression_by = "rule"
    if _CHANGE_VERB_RE.search(shot.primary_single_action or ""):
        shot.progression_during, shot.progression_end = _FINISH_ACTION
    elif len(present) == 1:
        shot.progression_during, shot.progression_end = _SOLO_RULES[turn % len(_SOLO_RULES)]
    else:
        other = _name(project, next(cid for cid in present if cid != actor))
        during, end = _GROUP_RULES[turn % len(_GROUP_RULES)]
        shot.progression_during, shot.progression_end = during.format(other=other), end.format(other=other)


def apply_progressions(project: EpisodeProject) -> dict[str, int]:
    """Guarantee start != end for every shot with people. Safe to run repeatedly."""
    counts = {"ai": 0, "user": 0, "rule": 0, "authored": 0, "no_people": 0}
    rule_turn = 0
    for shot in project.shots:
        present = shot.world_state_start.character_positions
        if not present:
            counts["no_people"] += 1
            continue
        if not needs_change(shot):
            counts["authored"] += 1
            continue
        # Framing may have changed since the change was written, so built-in ones are always redone
        # and an authored one is dropped if its actor left the frame.
        if shot.progression_by not in _AUTHORED or shot.progression_character_id not in present:
            _set_rule_change(project, shot, rule_turn)
            rule_turn += 1
        counts[shot.progression_by] += 1
        actor = shot.progression_character_id
        name = _name(project, actor)
        end_text = shot.progression_end
        if (shot.progression_during, end_text) == _FINISH_ACTION:
            shot.movement_choreography = strip_filler(shot.primary_single_action)
            end_text = f"has finished this action: {shot.movement_choreography}"
        else:
            shot.movement_choreography = f"{name} {shot.progression_during}, then {end_text}"
        ends = shot.world_state_end.character_positions
        ends[actor] = f"{_without_end_mark(ends.get(actor) or present[actor])}{_END_MARK}{end_text}"
    return counts


def progression_sentence(project: EpisodeProject, shot: ShotSpec) -> str:
    """The change as one sentence for the video prompt; empty when nothing specific is known."""
    if shot.progression_during and shot.progression_character_id in shot.world_state_start.character_positions:
        name = _name(project, shot.progression_character_id)
        spoken = _is_spoken(shot)
        opening = "As the line is spoken" if spoken else "Across the shot"
        deadline = "by the final word" if spoken else "by the last frame"
        return f"{opening}, {name} {shot.progression_during}; {deadline} {name} {shot.progression_end}."
    choreography = (shot.movement_choreography or "").strip().rstrip(".")
    if (
        choreography
        and BOILERPLATE_CHOREOGRAPHY not in choreography
        and choreography.lower() != (shot.primary_single_action or "").strip().rstrip(".").lower()
    ):
        return f"{choreography}."
    return ""


def rejection_reason(project: EpisodeProject, shot: ShotSpec, change: ShotChange, previous_during: str) -> str | None:
    """Why an AI answer cannot be filmed as a visible change, or None when it is fine."""
    present = shot.world_state_start.character_positions
    text = f"{change.during} {change.end_state}"
    if change.character_id not in present:
        return f"character_id must be one of {list(present)}"
    if not 3 <= len(change.during.split()) <= 26 or not 2 <= len(change.end_state.split()) <= 20:
        return "too long or too short: during 6-18 words, end_state 4-14 words"
    if _STATIC_RE.search(text):
        return "describes staying still or breathing instead of a visible change"
    if _FLOW_UNSAFE_RE.search(text):
        return "contains a word the video generator rejects"
    if change.during.strip().lower() == previous_during.strip().lower():
        return "repeats the previous shot"
    if len(present) == 1:
        if _SOLO_UNFILMABLE_RE.search(text):
            return "not possible in a chest-up standing solo shot, or brings in a second person"
        for cid, character in project.characters.items():
            if cid in present:
                continue
            for token in character.name.split():
                if len(token) >= 4 and re.search(rf"\b{re.escape(token)}\b", text) and token not in _name(project, change.character_id):
                    return f"names {character.name}, who is not in this frame"
    return None


def _describe(project: EpisodeProject, shot: ShotSpec) -> str:
    state = shot.world_state_start
    people = ", ".join(f"{cid} ({_name(project, cid)})" for cid in state.character_positions)
    framing = "SOLO chest-up" if len(state.character_positions) == 1 else "GROUP"
    line = shot.spoken_dialogue_en or " / ".join(turn.get("line", "") for turn in shot.dialogue_turns)
    speech = f'{shot.speaking_character_id} says "{line}"' if line else "SILENT"
    return (
        f"- {shot.shot_id} | {framing} | in frame: {people} | {shot.duration_target_sec:.0f}s | "
        f"action: {strip_filler(shot.primary_single_action)} | {speech}"
    )


_INSTRUCTIONS = """You are a film director blocking actors for an AI video generator. In the footage so far, people
stand still and talk, so it looks like a slideshow. For EVERY shot below, give ONE visible change, so that the last
frame is clearly different from the first even with the sound off.

Rules:
- The change serves the drama of that exact moment: who gains or loses power, what is revealed, what is felt.
- Build on the scripted action; never contradict it. If the action already moves, say how it ends.
- It happens WHILE the line is spoken, not afterwards. The clip is cut right after the last word.
- One slow, continuous, natural movement. No jumping, running, spinning, or intricate finger work.
- Show emotion through the body: tears welling but not falling, a jaw tightening, a hand closing around a ring.
- Small enough to stay in frame, large enough to notice. Breathing, micro-expressions or shifting weight do not count.
- SOLO shots are chest-up and standing: use leaning, stepping half a pace, turning the head or shoulders, raising or
  lowering a hand or a prop, looking away or back. Never sit, kneel, walk off, or mention anyone else.
- GROUP shots: the listener may be the one who changes. Nobody crosses to the other side of the frame.
- Only use props named in the action. Never create a new one.
- Vary it. Never use the same movement in neighbouring shots, or as a habit across the list.
- No violence, nudity, or the words slap, blood, naked, lingerie, sex, bed.
- Return exactly one entry per shot_id.
- `during` has 6 to 18 words and `end_state` 4 to 14. Both start with a present-tense verb: no name, no "while speaking",
  no repeat of the setting. Example: during "closes one hand slowly around the ring", end_state "holds a closed fist
  against the chest".
- This is not a planning task. Put the finished entries straight into `changes`; an empty list or placeholder text
  counts as a failure.
"""


async def _write_batch(project: EpisodeProject, shots: list[ShotSpec]) -> None:
    pending = shots
    feedback = ""
    for _attempt in range(2):
        prompt = (
            f"{_INSTRUCTIONS}\nFilm: {project.title}. {project.logline}\n{feedback}\nShots:\n"
            + "\n".join(_describe(project, shot) for shot in pending)
        )
        answer = await ask_agy(prompt, ShotChangeBatch, model=agy_model("writer"), timeout_sec=400.0)
        by_id = {change.shot_id: change for change in answer.changes}
        rejected: list[tuple[ShotSpec, str]] = []
        previous = ""
        for shot in pending:
            change = by_id.get(shot.shot_id)
            reason = "missing" if change is None else rejection_reason(project, shot, change, previous)
            if change is None or reason:
                rejected.append((shot, reason or "missing"))
                continue
            shot.progression_character_id = change.character_id
            shot.progression_during = change.during.strip().rstrip(".,;")
            shot.progression_end = change.end_state.strip().rstrip(".,;")
            shot.progression_by = "ai"
            previous = change.during
        if not rejected:
            return
        pending = [shot for shot, _ in rejected]
        feedback = "Your previous answers for these shots were rejected:\n" + "\n".join(
            f"- {shot.shot_id}: {reason}" for shot, reason in rejected
        )


async def write_shot_progressions(
    project: EpisodeProject,
    notify: Callable[[str, str], Awaitable[None]] | None = None,
) -> dict[str, Any]:
    """
    Fill in an AI-written change for every shot that needs one and does not have one yet.

    Never raises: shots left without a change get a simple rule-based one from `apply_progressions`.
    """
    todo = [shot for shot in project.shots if needs_change(shot) and shot.progression_by not in _AUTHORED]
    batches = [todo[i : i + BATCH_SIZE] for i in range(0, len(todo), BATCH_SIZE)]
    limit = asyncio.Semaphore(MAX_PARALLEL_BATCHES)

    async def run(batch: list[ShotSpec]) -> None:
        async with limit:
            await _write_batch(project, batch)

    results = await asyncio.gather(*(run(batch) for batch in batches), return_exceptions=True)
    errors = [f"{type(r).__name__}: {str(r)[:200]}" for r in results if isinstance(r, Exception)]
    written = sum(shot.progression_by == "ai" for shot in todo)
    if notify is not None and todo:
        if written < len(todo):
            await notify(
                "shot_progression_incomplete",
                f"AI blocking covers {written}/{len(todo)} shots; the rest use simple built-in movements. "
                + (f"Errors: {'; '.join(errors)}" if errors else "Some answers were rejected twice."),
            )
        else:
            await notify("shot_progression_ready", f"AI wrote a visible change for all {written} shots.")
    return {"requested": len(todo), "written": written, "errors": errors}
