"""Step 1 of NANG_CAP_THEO_REDON.md: honest vision QC (E1) and content-aware take selection (E2)."""

from __future__ import annotations

import asyncio
import dataclasses
from types import SimpleNamespace

import pytest

from backend.core import agy_director as ad
from backend.core.studio_producer import StudioProducer, combine_content_scores, score_take

SHOT = SimpleNamespace(shot_id="shot_01", duration_target_sec=8.0, camera_movement="static")
GOOD_QC = {"passed": True, "cinematography_gate": "passed", "camera_motion_compliant": True, "duration_sec": 8.0}


def review(expressive: float, action: float, progress: float, passed: bool = True) -> dict:
    return {
        "content_reviewed": True,
        "passed": passed,
        "expressiveness_score": expressive,
        "action_match_score": action,
        "progression_score": progress,
    }


VERDICT = {
    "passed": True,
    "spatial_barrier_respected": True,
    "two_shot_interaction_verified": True,
    "pure_action_progression_verified": True,
    "causal_prop_continuity_verified": True,
    "character_identity_match_score": 0.8,
    "lighting_continuity_score": 0.7,
    "single_subject_clean_framing": True,
    "expressiveness_score": 0.2,
    "action_match_score": 0.3,
    "progression_score": 0.1,
    "content_notes": "She stands still with a blank face.",
    "detected_issues": [],
    "rewritten_recovery_prompt": "",
}


@pytest.fixture
def director(tmp_path, monkeypatch):
    """Orchestrator without browsers or audio engines, isolated from real project data."""
    monkeypatch.setattr(ad, "CONFIG", dataclasses.replace(ad.CONFIG, workspace_root=tmp_path, full_vision_qc=True))
    monkeypatch.setenv("GEMINI_API_KEY", "secret-test-key")
    monkeypatch.setattr(ad, "find_agy", lambda: None)  # never launch the real CLI from tests
    monkeypatch.setattr(
        ad.ContinuityEngine,
        "inspect_shot_quality_opencv",
        lambda self, *a, **k: {"passed": True, "reasons": []},
    )
    obj = object.__new__(ad.AutonomousDirectorOrchestrator)
    obj.events = []

    async def emit(_callback, event_type, message, payload=None):
        obj.events.append((event_type, message, payload))

    obj._emit = emit
    return obj


@pytest.fixture
def video(tmp_path):
    path = tmp_path / "shot_01.mp4"
    path.write_bytes(b"fake video")
    return path


def fake_agent(monkeypatch, *, structured=None, text="", error=None):
    calls = []

    class FakeAgent:
        def __init__(self, config):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def chat(self, prompt):
            calls.append(prompt)
            if error:
                raise error

            async def get_structured():
                return structured

            async def get_text():
                return text

            return SimpleNamespace(structured_output=get_structured, text=get_text)

    monkeypatch.setattr(ad, "Agent", FakeAgent)
    return calls


def inspect(director, path, **kwargs):
    return asyncio.run(director.inspect_media_via_agy_vision("p", "shot_01", [path], **kwargs))


def assert_not_reviewed(report, reason):
    assert report.content_reviewed is False
    assert reason in report.content_review_skipped_reason
    assert report.qc_engine == "opencv_physics_and_vision_gate"
    for name in (
        "character_identity_match_score",
        "lighting_continuity_score",
        "single_subject_clean_framing",
        "two_shot_interaction_verified",
        "content_score",
    ):
        assert getattr(report, name) is None, name


# --- E1 -------------------------------------------------------------------


def test_no_key_reports_not_reviewed_instead_of_fake_scores(director, video, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")
    report = inspect(director, video)
    assert report.passed is True
    assert_not_reviewed(report, "no_agy_cli_and_no_GEMINI_API_KEY")


def test_structured_answer_is_used_even_when_text_is_empty(director, video, monkeypatch):
    calls = fake_agent(monkeypatch, structured=VERDICT)
    report = inspect(director, video)
    assert len(calls) == 1
    assert report.content_reviewed and report.qc_engine == "antigravity_vlm"
    assert report.character_identity_match_score == 0.8
    assert report.content_score == combine_content_scores(VERDICT)
    assert "shot_content_flat" in [e[0] for e in director.events]


def test_reviewer_error_is_reported_without_leaking_the_key(director, video, monkeypatch):
    fake_agent(monkeypatch, error=RuntimeError("bad key secret-test-key"))
    report = inspect(director, video)
    assert_not_reviewed(report, "vlm_error: RuntimeError")
    assert "agy_vision_qc_unavailable" in [e[0] for e in director.events]
    assert "secret-test-key" not in str(director.events)


def test_incomplete_answer_is_not_filled_with_defaults(director, video, monkeypatch):
    fake_agent(monkeypatch, structured={"passed": True})
    assert_not_reviewed(inspect(director, video), "vlm_error: ValidationError")


def test_missing_media_does_not_pass(director, tmp_path, monkeypatch):
    calls = fake_agent(monkeypatch, structured=VERDICT)
    report = inspect(director, tmp_path / "nope.mp4")
    assert report.passed is False and report.detected_issues == ["media_missing"]
    assert calls == []


def test_still_image_gets_no_content_score(director, tmp_path, monkeypatch):
    image = tmp_path / "kf.png"
    image.write_bytes(b"fake image")
    fake_agent(monkeypatch, structured=VERDICT)
    report = inspect(director, image)
    assert report.content_reviewed is True
    assert report.content_score is None and report.progression_score is None


# --- E2 -------------------------------------------------------------------


def test_dull_but_clean_take_scores_below_lively_take():
    dull = score_take(GOOD_QC, SHOT, "a.mp4", content_review=review(0.1, 0.4, 0.1))
    lively = score_take({"passed": True}, SHOT, "b.mp4", content_review=review(0.9, 0.9, 0.8))
    assert dull.technical_score > lively.technical_score
    assert dull.score < lively.score
    assert "content_flat" in dull.reasons


def test_unreviewed_take_keeps_technical_score():
    result = score_take(GOOD_QC, SHOT, "a.mp4")
    assert result.score == result.technical_score == 0.9
    assert result.content_score is None and "content_not_reviewed" in result.reasons


def pick(qcs, reviews):
    reviewed = []

    async def render(_shot, index, _profile):
        return str(index)

    async def content(path):
        reviewed.append(path)
        outcome = reviews[int(path)]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    best = asyncio.run(
        StudioProducer("unused").render_shot_takes(
            SHOT, render, len(qcs), qc_fn=lambda path: qcs[int(path)], content_fn=content
        )
    )
    return best, reviewed


def test_livelier_take_wins():
    best, _ = pick([GOOD_QC, {"passed": True}], [review(0.1, 0.4, 0.1), review(0.9, 0.9, 0.8)])
    assert best.take_index == 1


def test_technical_hard_fail_is_never_reviewed_or_chosen():
    best, reviewed = pick([GOOD_QC, {"passed": False}], [review(0.1, 0.1, 0.1), review(1, 1, 1)])
    assert best.take_index == 0 and reviewed == []


def test_review_failure_falls_back_to_technical_ranking_for_all():
    # Take 0 is technically best but dull; take 1's review crashed, so blended scores are not comparable.
    best, _ = pick([GOOD_QC, {"passed": True}], [review(0.1, 0.1, 0.1), RuntimeError("down")])
    assert best.take_index == 0
