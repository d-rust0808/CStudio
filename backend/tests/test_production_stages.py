"""Stages stop for approval, re-renders park the old files, and takes can be swapped back."""

from __future__ import annotations

import asyncio
import dataclasses
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend.core import production_stages as ps
from backend.core import shot_takes
from backend.core.continuity_engine import ContinuityEngine
from backend.core.dynamic_shortfilm_screenwriter import _drop_leading_name
from backend.core.vision_qc_gates import verify_qc_seal
from backend.stage_api import build_stage_router
from backend.tests.test_shot_progression import project  # noqa: F401  (shared fixture)

PID = "Tap_01_Test"
SHOTS = ["shot_01", "shot_02", "shot_03", "shot_04"]


class FakeDirector:
    """Makes the files each stage would make, only where they are missing."""

    def __init__(self, root, project):
        self.dir, self.project, self.runs, self.made, self.fail = root / PID, project, [], [], None

    def next_project_id(self, *_):
        return PID

    def make(self, relative):
        path = self.dir / relative
        if path.exists():
            return
        self.made.append(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(f"{relative} #{len(self.made)}".encode().ljust(12_000, b"."))

    async def execute_full_autonomous_production(self, *, stop_after, keep_videos, **kwargs):
        self.runs.append({"stop_after": stop_after, "keep_videos": keep_videos, **kwargs})
        if self.fail:
            raise self.fail
        stage = ps.STAGES.index(stop_after or "master")
        if not (self.dir / "episode_bible.json").exists():
            ContinuityEngine(self.dir).save_project(self.project)
        if stage >= 1:
            for n, cid in enumerate(self.project.characters, 1):
                self.make(f"master_anchors/C{n:02d}_{cid}.png")
                self.make(f"master_anchors/C{n:02d}_{cid}_body.png")
            self.make("master_locations/LOC_room.png")
        if stage >= 2:
            manifest_path = self.dir / "keyframes" / "chain_manifest.json"
            manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
            for key in ps.keyframe_keys(self.project).values():
                if key not in manifest:
                    self.make(f"keyframes/K_{key}.png")
                    manifest[key] = {"uuid": "u"}
            manifest_path.write_text(json.dumps(manifest))
        if stage >= 3:
            for sid in SHOTS:
                self.make(f"raw_shots/{sid}.mp4")
                self.make(f"omni_audio/{sid}_tts_info.json")
                self.make(f"omni_audio/{sid}_master_mix.wav")
                self.make(f"qc_contact_sheets/{sid}_qc_grid.jpg")
        return {"flagged_shots": {"shot_02": ["jump"]} if stop_after == "videos" else {}}


@pytest.fixture
def studio(tmp_path, monkeypatch, project):  # noqa: F811
    monkeypatch.setattr(ps, "CONFIG", dataclasses.replace(ps.CONFIG, workspace_root=tmp_path))
    project.project_id = PID
    director = FakeDirector(tmp_path, project)
    return director, ps.StageRunner(director)


def run(runner, action, *args):
    """Do one action and wait for the stage it starts."""

    async def go():
        getattr(runner, action)(*args)
        if runner._running:
            await asyncio.gather(runner._task, return_exceptions=True)
        return runner.state(PID)

    return asyncio.run(go())


def advance(runner, until):
    run(runner, "start", {"concept_prompt": "a story", "episode_title": "T", "shot_count": 4, "preferred_profile_id": None})
    for stage in ps.STAGES[: ps.STAGES.index(until)]:
        run(runner, "approve", PID, stage)


def raw(director, sid="shot_02"):
    return (director.dir / "raw_shots" / f"{sid}.mp4").read_bytes()


def test_every_stage_waits_for_approval(studio):
    director, runner = studio
    advance(runner, "videos")
    assert [r["stop_after"] for r in director.runs] == ["script", "assets", "keyframes", "videos"]
    assert [r["script_locked"] for r in director.runs] == [False, True, True, True]
    assert (runner.state(PID)["stage"], runner.state(PID)["status"]) == ("videos", "awaiting")
    assert run(runner, "approve", PID, "videos")["status"] == "done"
    assert director.runs[-1]["stop_after"] is None
    assert director.runs[-1]["keep_videos"] == frozenset(SHOTS)


def test_wrong_or_repeated_approval_is_refused(studio):
    _, runner = studio
    advance(runner, "assets")
    with pytest.raises(ps.StageError):
        runner.approve(PID, "script")
    with pytest.raises(ps.StageError):
        runner.rerender(PID, "shot", ["shot_01"])


def test_approving_keyframes_seals_them(studio):
    director, runner = studio
    advance(runner, "keyframes")
    keyframe = director.dir / "keyframes" / "K_SC1_F1.png"
    assert not verify_qc_seal(keyframe, expected_stage="keyframe")
    run(runner, "approve", PID, "keyframes")
    assert verify_qc_seal(keyframe, expected_stage="keyframe")


def test_rerendering_a_shot_keeps_the_old_take_and_can_go_back(studio):
    director, runner = studio
    advance(runner, "videos")
    first, untouched = raw(director), raw(director, "shot_01")
    run(runner, "rerender", PID, "shot", ["shot_02"])
    second = raw(director)
    assert second != first and raw(director, "shot_01") == untouched
    assert director.runs[-1]["keep_videos"] == set(SHOTS) - {"shot_02"}
    assert not runner.state(PID).get("only")
    assert [t["take_id"] for t in shot_takes.list_takes(director.dir, "shot_02")] == ["take_01"]

    runs = len(director.runs)
    state = run(runner, "select_take", PID, "shot_02", "take_01")
    assert raw(director) == first and len(director.runs) == runs
    assert state["kept"] == ["shot_02"] and "shot_02" not in state["flagged"]
    parked = shot_takes.list_takes(director.dir, "shot_02")
    assert len(parked) == 1 and parked[0]["video"].read_bytes() == second


def test_choosing_a_take_without_audio_finishes_it_and_protects_it(studio):
    director, runner = studio
    advance(runner, "videos")
    spare = director.dir / "raw_shots" / "shot_02_take2.mp4"
    spare.write_bytes(b"spare")
    shot_takes.store_candidate(director.dir, "shot_02", spare, {"content": {"score": 7, "notes": ""}})
    state = run(runner, "select_take", PID, "shot_02", "take_01")
    assert raw(director) == b"spare"
    assert director.runs[-1]["stop_after"] == "videos" and director.runs[-1]["keep_videos"] == {"shot_02"}
    assert state["status"] == "awaiting"


def test_changing_a_take_after_the_film_is_done_asks_to_assemble_again(studio):
    _, runner = studio
    advance(runner, "master")
    run(runner, "rerender", PID, "shot", ["shot_02"])
    state = run(runner, "select_take", PID, "shot_02", "take_01")
    assert (state["stage"], state["status"]) == ("videos", "awaiting")


def test_rerendering_a_character_redoes_only_what_shows_it(studio):
    director, runner = studio
    advance(runner, "videos")
    (director.dir / "flow_project_urls.json").write_text("{}")
    dna = director.dir / "master_anchors" / "cast_dna_manifest.json"
    dna.write_text(json.dumps({"anna": 1, "bram": 1, "_seat_synced::x::anna": 1}))
    director.made.clear()
    state = run(runner, "rerender", PID, "character", ["anna"])
    assert state["stage"] == "assets"
    assert director.made == ["master_anchors/C01_anna.png", "master_anchors/C01_anna_body.png"]
    assert json.loads(dna.read_text()) == {"bram": 1}
    assert not (director.dir / "flow_project_urls.json").exists()
    director.made.clear()
    run(runner, "approve", PID, "assets")
    assert director.made == ["keyframes/K_SC1_F1.png", "keyframes/K_SC1_F3.png"]
    assert (director.dir / "raw_shots" / "shot_02.mp4").exists()
    assert not (director.dir / "raw_shots" / "shot_01.mp4").exists()


def test_failure_is_shown_and_can_be_resumed(studio):
    director, runner = studio
    advance(runner, "script")
    director.fail = RuntimeError("no credits")
    state = run(runner, "approve", PID, "script")
    assert state["status"] == "failed" and "no credits" in state["error"]
    director.fail = None
    assert run(runner, "resume", PID)["status"] == "awaiting"


def test_a_run_cut_off_by_a_restart_is_not_shown_as_running(studio):
    director, runner = studio
    advance(runner, "script")
    path = director.dir / ps.STATE_FILE
    state = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**state, "status": "running"}), encoding="utf-8")
    assert ps.StageRunner(director).state(PID)["status"] == "failed"


def test_edit_reaches_the_saved_script(studio):
    director, runner = studio
    advance(runner, "script")
    change = {"dialogue": "Get out.", "during": "lifts one hand slowly", "end": "points at the door"}
    runner.edit_shot(PID, "shot_02", change)
    saved = ContinuityEngine(director.dir).load_project().shots[1]
    assert saved.spoken_dialogue_en == "Get out." and saved.dialogue_turns[0]["line"] == "Get out."
    assert saved.progression_by == "user"
    assert "points at the door" in saved.world_state_end.character_positions["bram"]
    runner.edit_shot(PID, "shot_02", {"action": "Bram folds the map"})
    saved = ContinuityEngine(director.dir).load_project().shots[1]
    assert saved.primary_single_action == "Bram folds the map" and saved.progression_by == "rule"


def test_only_one_run_at_a_time(studio):
    _, runner = studio
    advance(runner, "script")

    async def go():
        async with runner.exclusive("other"):
            with pytest.raises(ps.StageError):
                runner.approve(PID, "script")

    asyncio.run(go())


def test_a_failed_move_leaves_every_file_in_place(tmp_path):
    good, missing = tmp_path / "a", tmp_path / "missing"
    good.write_text("x")
    with pytest.raises(shot_takes.TakeError):
        shot_takes.move_all([(good, tmp_path / "new" / "a"), (missing, tmp_path / "new" / "b")])
    assert good.read_text() == "x"


def test_http_answers(studio, tmp_path):
    _, runner = studio
    app = FastAPI()
    app.include_router(build_stage_router(runner))
    client = TestClient(app)
    assert client.get("/api/v1/staged/Tap_77_none").status_code == 404
    assert not (tmp_path / "Tap_77_none").exists()
    assert client.get("/api/v1/staged/a.b").status_code == 404
    advance(runner, "videos")
    body = client.get(f"/api/v1/staged/{PID}").json()
    assert body["stage"] == "videos" and body["shots"][1]["flags"] == ["jump"]
    assert body["shots"][0]["video_url"].startswith(f"/media/{PID}/raw_shots/shot_01.mp4?v=")
    refused = client.post(f"/api/v1/staged/{PID}/take", json={"shot_id": "shot_01", "take_id": "nope"})
    assert refused.status_code == 409


@pytest.mark.parametrize(
    ("action", "expected"),
    [("Claire pulls the door", "pulls the door"), ("Claire Bennett sits", "sits"), ("pulls the door", "pulls the door")],
)
def test_name_is_not_repeated(action, expected):
    assert _drop_leading_name(action, "Claire Bennett") == expected
