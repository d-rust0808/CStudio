"""Pictures come on with the words they belong to."""

import pytest

from backend.core.on_word import SLOWEST, changes, cut_on_words, first_words, out_of_step, timeline
from backend.core.tip_film import plan

SAID = "There is a button on a cord. She thanked you. And then it went into the drawer."
SPOKEN = [float(n) for n in range(len(SAID.split()))]


def test_phrases_are_found_in_the_order_they_are_said():
    assert first_words(SAID, ["there is", "She thanked", "the drawer"]) == [0, 7, 15]
    assert first_words(SAID, ["She thanked", "There is"]) == [7, None]
    assert first_words(SAID, ["a", "a", "gift", ""]) == [2, 5, None, None]


def test_a_picture_changes_with_its_word_as_far_as_the_clips_last():
    assert changes([0, 4, 9], [6, 6, 6], 14) == pytest.approx([0, 3.9, 8.9, 14])
    # The first clip cannot last until the second is due, so the second comes sooner.
    assert changes([0, 9, 10], [4, 6, 4], 14) == pytest.approx([0, 4.8, 9.9, 14])
    # The last one cannot fill the end alone, so it waits.
    assert changes([0, 4, 5], [6, 6, 4], 14) == pytest.approx([0, 3.9, 14 - 4.8, 14])
    for due, lengths, seconds in (([0, 1, 2], [4, 4, 4], 12), ([0, 10, 11], [4, 4, 4], 13), ([0, 0.5, 9], [6, 4, 6], 15)):
        at = changes(due, lengths, seconds)
        assert at[0] == 0 and at[-1] == seconds and at == sorted(at)
        assert all(b - a <= length * SLOWEST + 1e-6 for a, b, length in zip(at, at[1:], lengths, strict=False))


def test_too_little_film_is_slowed_all_alike():
    assert changes([0, 1], [4, 4], 16) == pytest.approx([0, 8, 16])


def test_the_drawer_closes_when_the_voice_says_drawer():
    clips = [
        {"id": "button", "seconds": 8, "on": "There is a button"},
        {"id": "smile", "seconds": 6, "on": "She thanked"},
        {"id": "drawer", "seconds": 6, "on": "it went into", "close": [1.5, 0.2, 0.3]},
    ]
    shots = cut_on_words(SAID, clips, SPOKEN, 17.0)
    rows = timeline(shots)
    assert [name for name, *_ in rows] == ["button", "button", "smile", "smile", "drawer", "drawer"]
    assert rows[-1][2] == pytest.approx(17.0)
    assert next(b for name, b, _ in rows if name == "drawer") == pytest.approx(SPOKEN[12] - 0.1)
    assert shots[-1][0][3:] == [1.5, 0.2, 0.3] and all(1.0 <= slower <= SLOWEST for _, slower in shots)
    assert out_of_step(SAID, clips, SPOKEN, shots) == {}
    with pytest.raises(ValueError, match="the box"):
        cut_on_words(SAID, [clips[0], {"id": "x", "on": "the box"}], SPOKEN, 17.0)


def test_a_picture_far_from_its_word_is_named():
    clips = [{"id": "a", "on": "There is"}, {"id": "b", "on": "the drawer"}]
    early = [(["b", 0, 5], 1.0), (["a", 0, 12], 1.0)]
    assert out_of_step(SAID, clips, SPOKEN, early) == {"a": 5.0, "b": -10.0}


def test_a_passage_is_cut_on_its_words_only_when_every_clip_has_some():
    words = [[n, n + 0.8] for n in SPOKEN]
    takes = [{"prompt": "p", "seconds": 10, "on": "There is"}, {"prompt": "q", "seconds": 10, "on": "And then"}]
    tip = {"id": "a", "narration": SAID, "takes": takes}
    assert timeline(plan(tip, words, 17.0, 1.0))[-1][1] == pytest.approx((9.0 + 0.25 + 1.0 - 0.1 + 17.0) / 2)
    assert plan({**tip, "shots": [["a_2", 0, 17]]}, words, 17.0, 1.0) == [(["a_2", 0, 17], 1.0)]
    del takes[1]["on"]
    assert [shot for shot, _ in plan(tip, words, 17.0, 1.0)] == [["a_1", 0.0, 10], ["a_2", 0.0, 7.0]]
