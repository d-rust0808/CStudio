"""Neighbouring shots share one video where they fit, and the clip is divided back into shots."""

from __future__ import annotations

import subprocess

import cv2
import pytest

from backend.config import CONFIG
from backend.core import production_stages as ps
from backend.core.continuity_engine import ContinuityEngine, ContinuityMode
from backend.core.shot_segments import SegmentError, SegmentLog, build_segment_prompt, plan_segments, split_segment
from backend.tests.test_production_stages import PID, advance, run, studio  # noqa: F401  (shared fixture)
from backend.tests.test_shot_progression import project, shot  # noqa: F401  (shared fixture)

A, B = {"anna": "on the left"}, {"bram": "on the right"}


def grouped(project, *shots):  # noqa: F811
    project.shots = list(shots)
    return [s.shot_ids for s in plan_segments(project)]


def test_neighbours_that_fit_are_grouped(project):  # noqa: F811
    assert grouped(project, shot(1, A), shot(2, B), shot(3, A)) == [["shot_01", "shot_02", "shot_03"]]
    assert plan_segments(project)[0].image_of == (0, 1, 0)
    # A two-person frame plus two solo frames plus two characters would be five references.
    assert grouped(project, shot(1, {**A, **B}), shot(2, B), shot(3, A), shot(4, B)) == [
        ["shot_01", "shot_02"],
        ["shot_03", "shot_04"],
    ]


def test_shots_that_cannot_share_a_video_stay_apart(project):  # noqa: F811
    assert grouped(project, shot(1, A), shot(2, A)) == []
    assert grouped(project, shot(1, A), shot(2, {}), shot(3, B)) == []
    long_line = "Everybody in this family remembers exactly what you promised my father that evening."
    assert grouped(project, shot(1, A, line=long_line), shot(2, B, line=long_line)) == []
    elsewhere = shot(2, B)
    elsewhere.world_state_start.active_location_id = "yard"
    assert grouped(project, shot(1, A), elsewhere) == []
    bridge = shot(2, B)
    bridge.continuity_mode = ContinuityMode.CONTINUOUS_ACTION_BRIDGE
    assert grouped(project, shot(1, A), bridge) == []


def test_prompt_names_every_shot_line_and_cut(project, tmp_path):  # noqa: F811
    project.shots = [shot(1, A, line="Give it back."), shot(2, B, line="Never.")]
    segment = plan_segments(project)[0]
    prompt = build_segment_prompt(project, segment, ContinuityEngine(tmp_path))
    assert prompt.count('"Give it back."') == prompt.count('"Never."') == 1
    assert "attached image 1" in prompt and "attached image 2" in prompt
    assert prompt.count("Instant hard cut at") == 1
    assert 8 <= segment.total_seconds <= 15


def film(path, *seconds):
    """A moving test picture whose look changes at every cut."""
    inputs, labels = [], ""
    for i, length in enumerate(seconds):
        inputs += ["-f", "lavfi", "-i", f"testsrc2=s=320x180:r=24:d={length}"]
        inputs += ["-f", "lavfi", "-i", f"sine=f={300 + 200 * i}:d={length}"]
        labels += f"[v{i}][{2 * i + 1}:a]"
    looks = ["null", "negate", "hue=h=120"]
    graph = "".join(f"[{2 * i}:v]{looks[i]}[v{i}];" for i in range(len(seconds)))
    graph += f"{labels}concat=n={len(seconds)}:v=1:a=1"
    subprocess.run(
        [CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", *inputs, "-filter_complex", graph, str(path)], check=True
    )
    return path


def test_clip_is_divided_exactly_at_the_cuts(tmp_path):
    clip = film(tmp_path / "clip.mp4", 4, 5, 4)
    targets = [tmp_path / "raw" / f"shot_{n}.mp4" for n in (1, 2, 3)]
    assert split_segment(clip, targets) == [4.0, 9.0]
    assert [int(cv2.VideoCapture(str(t)).get(cv2.CAP_PROP_FRAME_COUNT)) for t in targets] == [96, 120, 96]
    assert len(list((tmp_path / "raw").iterdir())) == 3


@pytest.mark.parametrize("seconds", [(9,), (4, 4, 4), (2, 6)])
def test_a_clip_with_the_wrong_cuts_leaves_no_files(tmp_path, seconds):
    clip = film(tmp_path / "clip.mp4", *seconds)
    targets = [tmp_path / "shot_1.mp4", tmp_path / "shot_2.mp4"]
    with pytest.raises(SegmentError):
        split_segment(clip, targets)
    assert not any(t.exists() for t in targets)


def test_grouping_stops_when_it_wastes_renders(project, tmp_path):  # noqa: F811
    project.shots = [shot(n, A if n % 2 else B, line="You knew it all this time, didn't you?") for n in range(1, 9)]
    segments = plan_segments(project)
    assert len(segments) == 3
    log = SegmentLog(tmp_path)
    log.record(segments[0], ok=False, reason="x")
    assert not log.not_worth_it()
    log.record(segments[1], ok=True, cuts=[4.0])
    log.record(segments[2], ok=False, reason="x")
    assert SegmentLog(tmp_path).not_worth_it()


def test_rerender_filmed_alone_or_as_a_new_segment(studio):  # noqa: F811
    director, runner = studio
    advance(runner, "videos")
    log = SegmentLog(director.dir)
    pair = plan_segments(director.project)[0]
    log.record(pair, ok=True, cuts=[4.0])
    log.clip(pair.segment_id).write_bytes(b"clip")
    one, *others = pair.shot_ids
    assert log.partners(one) == others
    run(runner, "rerender", PID, "shot", [one])
    assert SegmentLog(director.dir).partners(one) == []
    assert SegmentLog(director.dir).tried(pair) and log.clip(pair.segment_id).exists()
    run(runner, "rerender", PID, "shot", pair.shot_ids)
    assert not SegmentLog(director.dir).tried(pair)
    assert not log.clip(pair.segment_id).exists()
    assert len(list((director.dir / "takes" / "_rejected").rglob("*__*.mp4"))) == 1
    assert ps.StageRunner(director).overview(PID)["shots"][0]["filmed_with"] == []