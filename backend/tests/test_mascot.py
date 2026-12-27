"""Cutting the mascot's poses out of a sheet."""

import cv2
import numpy as np
import pytest

from backend.core.mascot import split


def _sheet(figures: int = 6) -> np.ndarray:
    sheet = np.full((600, 1000, 3), (200, 10, 215), np.uint8)  # the bot's magenta is never exact
    for n in range(figures):
        centre = (170 + n % 3 * 330, 150 + n // 3 * 300)
        cv2.circle(sheet, centre, 80, (190, 110, 60), -1)
        cv2.circle(sheet, centre, 20, (245, 245, 245), -1)  # white, like its eyes and gloves
    return sheet


def test_six_figures_with_white_parts_kept_and_no_pink_left():
    figures = split(_sheet())
    assert len(figures) == 6
    for figure in figures:
        height, width = figure.shape[:2]
        assert figure[0, 0, 3] == 0 and figure[height // 2, width // 2, 3] == 255
        assert figure[height // 2, width // 2, :3].min() > 235
        seen = figure[figure[..., 3] > 128].astype(int)
        assert (np.minimum(seen[:, 0], seen[:, 2]) - seen[:, 1]).max() < 20


def test_a_sheet_with_a_missing_figure_is_refused():
    with pytest.raises(ValueError):
        split(_sheet(5))