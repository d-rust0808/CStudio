"""Every shot with people must end differently from how it starts, and the video prompt must say how."""

from __future__ import annotations

import asyncio

import pytest

from backend.core import shot_progression as sp
from backend.core.agy_cli import AgyCliError
from backend.core.continuity_engine import (
    CharacterBibleEntry,
    ContinuityEngine,
    ContinuityMode,
    EnvironmentPlateEntry,
    EpisodeProject,
    ShotSpec,
    WorldStateSnapshot,
)

LEFT = "positioned in the left-center third"
RIGHT = "positioned in the right-center third"


def shot(n, people, action="Anna watches", line="You knew.", **extra):
    state = WorldStateSnapshot(
        active_location_id="room",
        time_of_day_and_weather="night",
        character_positions=people,
        character_held_props={cid: "grounded natural posture" for cid in people},
        camera_axis_180_line="SC1",
    )
    return ShotSpec(
        shot_id=f"shot_{n:02d}",
        sequence_index=n,
        continuity_mode=ContinuityMode.SHOT_REVERSE_SHOT if people else ContinuityMode.INSERT_DETAIL_CUT,
        camera_framing_and_lens="85mm MCU" if len(people) == 1 else "35mm two-shot",
        camera_movement="Slow push-in",
        primary_single_action=action,
        spoken_dialogue_en=line if people else None,
        speaking_character_id=next(iter(people), None),
        world_state_start=state,
        world_state_end=state.model_copy(deep=True),
        **extra,
    )


@pytest.fixture
def project():
    def fill(model, **known):
        data = {
            name: "plain" if field.annotation is str else None
            for name, field in model.model_fields.items()
            if field.is_required()
        }
        return model(**{**data, **known})

    return fill(
        EpisodeProject,
        project_id="p",
        title="T",
        logline="L",
        characters={
            "anna": fill(CharacterBibleEntry, character_id="anna", name="Anna Reed"),
            "bram": fill(CharacterBibleEntry, character_id="bram", name="Bram Cole"),
        },
        locations={"room": fill(EnvironmentPlateEntry, location_id="room", name="Room")},
        shots=[
            shot(1, {"anna": LEFT, "bram": RIGHT}),
            shot(2, {"bram": RIGHT}, action="Bram waits, speaking with natural human emotion"),
            shot(3, {"anna": LEFT}, action="Anna lowers the letter"),
            shot(4, {}, action="A ring on the table"),
        ],
    )


def plan(project, tmp_path):
    return ContinuityEngine(tmp_path).plan_shot_transitions_and_choreography(project)


def change(shot_id, who, during="closes one hand around the ring", end="holds a closed fist at the chest"):
    return sp.ShotChange(shot_id=shot_id, character_id=who, change_type="gesture", during=during, end_state=end)


def fake_ai(monkeypatch, *answers):
    prompts = []
    queue = list(answers)

    async def ask(prompt, schema, **_):
        prompts.append(prompt)
        answer = queue.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return sp.ShotChangeBatch(changes=answer)

    monkeypatch.setattr(sp, "ask_agy", ask)
    return prompts


def write(project):
    events = []

    async def notify(event_type, message):
        events.append((event_type, message))

    return asyncio.run(sp.write_shot_progressions(project, notify)), events


def test_planning_leaves_no_static_shot_with_people(project, tmp_path):
    audit = plan(project, tmp_path)
    for s in project.shots[:3]:
        assert s.world_state_start.character_positions != s.world_state_end.character_positions
        assert sp.BOILERPLATE_CHOREOGRAPHY not in s.movement_choreography
        assert "natural human emotion" not in s.primary_single_action
    assert project.shots[2].movement_choreography == "Anna lowers the letter"
    assert project.shots[3].world_state_end.character_positions == {}
    assert audit["progression"] == {"ai": 0, "user": 0, "rule": 3, "authored": 0, "no_people": 1}


def test_planning_twice_changes_nothing(project, tmp_path):
    plan(project, tmp_path)
    once = project.model_dump_json()
    plan(project, tmp_path)
    assert project.model_dump_json() == once


def test_scripted_end_state_is_kept(project, tmp_path):
    project.shots[1].world_state_end.character_positions["bram"] = "leaning over the desk"
    plan(project, tmp_path)
    assert project.shots[1].world_state_end.character_positions["bram"] == "leaning over the desk"
    assert "leaning over the desk" in project.shots[1].movement_choreography


def test_ai_change_reaches_the_video_prompt(project, tmp_path, monkeypatch):
    fake_ai(monkeypatch, [change("shot_01", "bram"), change("shot_02", "bram", during="lifts the chin slowly"), change("shot_03", "anna")])
    result, events = write(project)
    assert result["written"] == 3 and events[0][0] == "shot_progression_ready"
    plan(project, tmp_path)
    prompt = ContinuityEngine(tmp_path).build_veo_continuity_prompt(project, project.shots[1])
    assert "As the line is spoken, Bram Cole lifts the chin slowly" in prompt
    assert "by the final word Bram Cole holds a closed fist at the chest" in prompt
    assert "natural head, brow, and shoulder expression" not in prompt


def test_rejected_answers_are_asked_again_with_the_reason(project, monkeypatch):
    good = [change("shot_01", "anna"), change("shot_03", "anna", during="turns the head away")]
    prompts = fake_ai(monkeypatch, [*good, change("shot_02", "bram", during="remains standing with subtle breathing")], [change("shot_02", "bram")])
    result, _ = write(project)
    assert result["written"] == 3
    assert "shot_02: describes staying still" in prompts[1] and "- shot_01 |" not in prompts[1]


def test_ai_failure_is_reported_and_still_leaves_no_static_shot(project, tmp_path, monkeypatch):
    fake_ai(monkeypatch, AgyCliError("quota exhausted"))
    result, events = write(project)
    assert result["written"] == 0
    assert events[0][0] == "shot_progression_incomplete" and "quota exhausted" in events[0][1]
    assert plan(project, tmp_path)["progression"]["rule"] == 3


def test_change_is_replaced_when_its_actor_left_the_frame(project, tmp_path):
    s = project.shots[1]
    s.progression_by, s.progression_character_id, s.progression_during, s.progression_end = "ai", "anna", "turns", "faces away"
    plan(project, tmp_path)
    assert (s.progression_by, s.progression_character_id) == ("rule", "bram")


@pytest.mark.parametrize(
    ("index", "who", "during", "reason"),
    [
        (1, "anna", "closes one hand slowly", "character_id"),
        (1, "bram", "leans toward Anna slowly", "not in this frame"),
        (1, "bram", "sits down in the chair", "not possible"),
        (0, "anna", "slaps the table hard", "rejects"),
        (0, "anna", "turns away slowly", "repeats"),
        (0, "anna", "steps toward Bram slowly", None),
    ],
)
def test_unfilmable_changes_are_rejected(project, index, who, during, reason):
    got = sp.rejection_reason(project, project.shots[index], change("x", who, during=during), "Turns away slowly")
    assert got is None if reason is None else reason in got
