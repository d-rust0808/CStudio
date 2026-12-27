"""The small scenes on Pip's paper table."""

import cv2
import numpy as np

from backend.core import paper_scene
from backend.core.pip_scene import H, W


def test_a_barrel_fills_and_pennants_come_one_by_one() -> None:
    for scene in (paper_scene.barrel, paper_scene.pennants):
        frames = list(scene(0.5))
        assert len(frames) == 7
        assert all(f.shape == (H, W, 3) and not np.iscomplexobj(f) for f in frames)
        assert np.abs(frames[-1] - frames[0]).max() > 40


def test_a_railway_keeps_one_stretch_and_marks_it() -> None:
    frames = list(paper_scene.railway(3.0, 2.0))
    before, after = frames[20], frames[-1]
    changed = np.abs(after - before).max(axis=2) > 60
    columns = np.nonzero(changed.any(axis=0))[0]
    # Only the short stretch near the middle turns yellow once it is found.
    assert columns.min() > W * 0.4 and columns.max() < W * 0.75


def test_a_photo_fills_the_picture_whatever_its_shape(tmp_path) -> None:
    source = tmp_path / "anh.png"
    cv2.imwrite(str(source), np.full((900, 400, 3), 200, np.uint8))
    frames = list(paper_scene.photo(0.25, source, 0.5, 0.1, 1.0, 0.5, 0.9, 1.3))
    assert len(frames) == 7
    assert all(f.shape == (H, W, 3) and f.min() > 190 for f in frames)
