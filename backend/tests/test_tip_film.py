"""Captions of the tips episodes."""

import json
import subprocess

import pytest

from backend.providers.base import ProviderError
from backend.core.tip_film import caption_words, fit


def test_captions_show_one_word_when_it_is_said_and_nothing_in_a_pause():
    shown = caption_words("Open it wide. Why?", [(0.0, 0.4), (0.5, 0.7), (0.7, 1.0), (2.0, 2.4)])
    assert [text for _, _, text in shown] == ["Open", "it", "wide", "Why?"]
    assert shown[0][:2] == (0.0, 0.5)
    assert shown[2][:2] == pytest.approx((0.7, 1.15))


def test_captions_survive_a_voice_that_counts_words_differently():
    shown = caption_words("It costs 5 euros.", [(0.0, 1.0), (1.0, 2.0), (2.0, 3.0), (3.0, 4.0), (4.0, 5.0)])
    assert " ".join(text for _, _, text in shown) == "It costs 5 euros"
    assert shown[0][0] == 0.0 and shown[-1][1] >= 5.0


def test_shots_are_trimmed_or_slowed_to_the_narration():
    shots = [["a", 1.0, 4.0], ["b", 0.0, 5.0, 1.3]]
    assert fit(shots, 5.0) == ([["a", 1.0, 4.0], ["b", 0.0, 2.0, 1.3]], 1.0)
    assert fit(shots, 8.8) == (shots, pytest.approx(1.1))
    assert fit(shots, 7.0, 1.25) == (shots, pytest.approx(7 / 8))
    assert fit(shots, 4.0, 1.25)[1] == pytest.approx(0.8)


def test_misheard_words_get_times_between_their_neighbours():
    from backend.core.tip_film import align

    heard = [("In", 0.0, 0.2), ("Japan,", 0.2, 0.6), ("a", 0.6, 0.7), ("Farashiki", 0.7, 1.5), ("becomes", 1.5, 1.9), ("one.", 1.9, 2.2)]
    times = align("In Japan, a furoshiki becomes one.".split(), heard)
    assert len(times) == 6
    assert times[3] == pytest.approx((0.7, 1.5))
    with pytest.raises(ProviderError):
        align("Something else was written here entirely.".split(), heard)


def test_foreign_words_are_marked_with_their_sound():
    from backend.core.tip_film import pronounced

    said = pronounced("Mottainai! One word, mottainai.", {"mottainai": "mOtInI"})
    assert said == "[Mottainai](/mOtInI/)! One word, [mottainai](/mOtInI/)."


def test_the_voice_reads_a_foreign_word_as_it_sounds_and_speaks_a_few_sentences_together():
    from backend.core.chatter_say import after_the_end, end_of_speech, passages
    from backend.core.tip_film import respelled

    assert respelled("One word: mottainai.", {"mottainai": "moat-tie-nigh"}) == "One word: moat-tie-nigh."
    assert passages("Hello. How are you today? " + "word " * 25 + "end.") == ["Hello. How are you today?", "word " * 25 + "end."]
    assert after_the_end(["it", "goes", "deeper"], ["it", "goes", "deeper", "we", "first"]) == 2
    assert after_the_end(["it", "goes", "deeper"], ["it", "goes"]) == 0
    speech, murmur = [True] * 20, [False] * 20 + [True] * 9
    assert end_of_speech(speech + murmur, 18, 14) == 27
    assert end_of_speech(speech, 18, 14) == 20


def test_a_sentence_is_followed_by_a_pause_and_the_captions_move_with_it():
    import numpy as np

    from backend.core.tip_film import with_rests

    sound = np.concatenate([np.ones(1000), np.zeros(100), np.ones(1000)]).astype(np.float32)
    longer, times = with_rests(sound, 1000, [(0, 1.0), (1.1, 2.1)], ["Stop.", "Go."], 0.5)
    assert len(longer) == 2500 and times[0] == (0, 1.0) and round(times[1][0], 2) == 1.5
    assert np.abs(longer).sum() == 2000


def _film(tmp_path, monkeypatch, scenes, make, chapter=0):
    import json
    from types import SimpleNamespace

    from backend.core import tip_film

    class Studio:
        def __init__(self, notify):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *error):
            pass

        async def make(self, kind, prompt, output, references=None, seconds=None):
            return make(kind, prompt, output)

    monkeypatch.setattr(tip_film, "CONFIG", SimpleNamespace(workspace_root=tmp_path))
    monkeypatch.setattr(tip_film, "BotStudios", Studio)
    (tmp_path / "Peru_01").mkdir()
    (tmp_path / "Peru_01" / "tips.json").write_text(json.dumps({"prompt_end": " END", "tips": scenes}), encoding="utf-8")
    return tip_film.TipFilm("Peru_01", lambda m: None, chapter)


def test_a_long_film_survives_a_lost_connection_but_stops_when_the_bot_keeps_failing(tmp_path, monkeypatch):
    import asyncio

    scenes = [{"id": f"s{n}", "prompt": "p"} for n in range(20)]
    asked = []

    def drops_once(kind, prompt, output):
        asked.append(prompt)
        if len(asked) == 2:
            raise ConnectionError("gone")

    assert asyncio.run(_film(tmp_path, monkeypatch, scenes, drops_once).film()) == []
    assert len(asked) == 21 and set(asked) == {"p END"}
    (tmp_path / "Peru_01" / "tips.json").unlink()
    (tmp_path / "Peru_01").rmdir()

    def broke(kind, prompt, output):
        asked.append(prompt)
        raise ProviderError("no credit")

    asked.clear()
    errors = asyncio.run(_film(tmp_path, monkeypatch, scenes, broke).film())
    assert len(errors) == 20 and len(asked) <= 7


def test_one_chapter_can_be_made_alone(tmp_path, monkeypatch):
    scenes = [{"id": "a", "chapter": "One"}, {"id": "b"}, {"id": "c", "chapter": "Two"}, {"id": "d"}]
    film = _film(tmp_path, monkeypatch, scenes, None, chapter=2)
    assert [t["id"] for t in film.tips] == ["c", "d"] and film.name == "Peru_01_chuong2"


def test_a_scene_can_be_cut_from_real_silent_film(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from backend.core import in_step, tip_check, tip_film

    root = SimpleNamespace(workspace_root=tmp_path, ffmpeg_bin=tip_film.CONFIG.ffmpeg_bin, ffprobe_bin=tip_film.CONFIG.ffprobe_bin)
    monkeypatch.setattr(tip_check, "CONFIG", root)
    monkeypatch.setattr(tip_film, "CONFIG", root)
    film = tmp_path / "Peru_01_Thu"
    for folder in (film / "voice", film / "cut", tmp_path / "_phim_that" / "old"):
        folder.mkdir(parents=True)
    tip = {"id": "a", "narration": "Real film", "shots": [["real:old/street.mp4", 0.5, 1.5], ["real:old/street.mp4", 0, 1]]}
    (film / "tips.json").write_text(json.dumps({"voice": "x", "tips": [tip]}), encoding="utf-8")
    make = [root.ffmpeg_bin, "-y", "-loglevel", "error", "-f", "lavfi", "-i"]
    subprocess.run([*make, "testsrc=s=320x180:d=2", str(tmp_path / "_phim_that/old/street.mp4")], check=True)
    subprocess.run([*make, "sine=d=1.2", str(film / "voice/a.mp3")], check=True)
    (film / "voice/a.json").write_text("[[0.1, 0.5], [0.5, 1.0]]", encoding="utf-8")
    seconds = tip_film.TipFilm("Peru_01_Thu", lambda m: None).scene(tip, film / "cut")
    assert seconds == pytest.approx(1.7, abs=0.05)
    assert (film / "cut/a.mov").stat().st_size > 10_000
    # A sound a little shorter than its picture adds up to seconds over a whole film.
    assert in_step.lengths(film / "cut/a.mov") == pytest.approx((seconds, seconds), abs=0.002)

    errors, _ = tip_check.check(film, {"tips": [{**tip, "narration_vi": "x", "shots": [["real:old/none.mp4", 0, 3]]}]})
    assert any("none.mp4" in e for e in errors)


def test_a_word_said_twice_is_cut_at_the_pause_and_a_chopped_word_is_noticed():
    from backend.core.chatter_say import chopped, pauses

    once, gap = [True] * 30, [False] * 20
    assert pauses(once + gap + once + gap, 5) == [30, 80]
    assert chopped([0.4, 0.5, 0.6])
    assert not chopped([0.5, 0.2, 0.1, 0.05, 0.01])


def test_a_passage_of_short_clips_shows_each_one_whole_and_once():
    from backend.core.tip_film import chosen

    tip = {"id": "a", "takes": [{"prompt": "p", "seconds": 4}, {"prompt": "q", "seconds": 6}]}
    assert chosen(tip) == [["a_1", 0.0, 4], ["a_2", 0.0, 6]]
    assert chosen({**tip, "shots": [["b", 0, 3]]}) == [["b", 0, 3]]
    assert len(chosen({"id": "a", "prompt": "p"})) == 5


def test_every_take_is_filmed_from_its_own_picture(tmp_path, monkeypatch):
    import asyncio

    asked = []
    scenes = [{"id": "a", "takes": [{"frame": "one", "prompt": "p"}, {"frame": "two", "prompt": "q"}]}]
    film = _film(tmp_path, monkeypatch, scenes, lambda kind, prompt, output: asked.append(f"{kind} {output.name}"))
    assert asyncio.run(film.film()) == []
    assert sorted(asked) == ["image a_1.png", "image a_2.png", "video a_1.mp4", "video a_2.mp4"]
