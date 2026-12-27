"""The channel's rules for an episode."""

import json
from types import SimpleNamespace

import cv2
import numpy as np
import pytest

from backend.core import tip_check


@pytest.fixture
def episode(tmp_path, monkeypatch):
    monkeypatch.setattr(tip_check, "CONFIG", SimpleNamespace(workspace_root=tmp_path))
    path = tip_check.create("Peru_01_Cung_Lam_Chung", "Peru")
    return path.parent, json.loads(path.read_text(encoding="utf-8"))


def _written(episode):
    ready = json.loads(json.dumps(episode).replace("TODO", "done"))
    ready["shape"] = "bí ẩn"
    ready["sources"] = ["https://a.example", "https://b.example", "https://c.example"]
    return ready


def test_an_empty_episode_cannot_be_filmed_and_a_written_one_can(episode):
    folder, empty = episode
    assert any("TODO" in e for e in tip_check.check(folder, empty)[0])
    assert tip_check.check(folder, _written(empty))[0] == []
    with pytest.raises(FileExistsError):
        tip_check.create("Peru_01_Cung_Lam_Chung", "Peru")


def test_rules_of_the_channel(episode):
    folder, empty = episode
    bad = _written(empty)
    bad["sources"] = []
    bad["prompt_end"] = ""
    (folder.parent / "_music").mkdir()
    (folder.parent / "_music" / "kenh.json").write_text('{"file": "_music/none.mp3"}', encoding="utf-8")
    for tip in bad["tips"]:
        tip["narration"] = "It goes deeper than that."
    bad["tips"][0]["narration"] = "Hello, and welcome."
    bad["tips"][1]["prompt"] = "x" * 1100
    bad["tips"][2]["shots"] = [["nowhere", 0, 3], ["hook", 0, 9]]
    errors, advice = tip_check.check(folder, bad)
    for part in ("nguồn", "không thấy file nhạc", "ghi công", "hello: prompt dài", "'nowhere' không có"):
        assert any(part in e for e in errors), part
    for part in ("lời chào", "còn rỗng", "quá lâu", "ONE single"):
        assert any(part in a for a in advice), part
    assert not any("nhạc" in e for e in tip_check.check(folder, {**bad, "music": False})[0])


def test_a_film_lasts_12_to_22_minutes_in_chapters_without_repeating_itself(episode):
    folder, empty = episode
    film = _written(empty)
    assert len(film["tips"]) >= 55 and sum("chapter" in t for t in film["tips"]) == 8
    for n, tip in enumerate(film["tips"]):
        tip["narration"] = " ".join(f"w{n}x{k}" for k in range(40)) + "."
    advice = tip_check.check(folder, film)[1]
    assert not any(word in a for a in advice for word in ("phút", "chương", "lặp", "quá dài"))
    film["tips"][5]["narration"] = film["tips"][4]["narration"] + " " + film["tips"][4]["narration"]
    film["tips"] = film["tips"][:12]
    advice = tip_check.check(folder, film)[1]
    for part in ("12-22 phút", "chương", "lặp lại", "chia đôi"):
        assert any(part in a for a in advice), part


def test_a_film_about_history_and_science_instead_of_how_people_live_is_stopped(episode):
    folder, empty = episode
    film = _written(empty)
    assert tip_check.check(folder, film)[0] == []
    for tip in film["tips"][3:30]:
        tip["kind"] = "science"
    film["wish"] = ""
    errors = tip_check.check(folder, film)[0]
    for part in ("wish", "cần ít nhất 60%", "tối đa 25%", "không có đoạn nào về nếp sống"):
        assert any(part in e for e in errors), part
    del film["tips"][0]["kind"]
    assert any("hook: chưa ghi kind" in e for e in tip_check.check(folder, film)[0])


def test_what_every_channel_has_told_cannot_carry_the_film(episode):
    folder, empty = episode
    film = _written(empty)
    film["tips"][20]["narration"] = "Some call it ikigai."
    assert not any("kênh nào cũng kể" in e for e in tip_check.check(folder, film)[0])
    film["tips"][0]["narration"] = "They stop eating early: hara hachi bu."
    assert any("kênh nào cũng kể" in e for e in tip_check.check(folder, film)[0])
    film["fresh"], film["angles"], film["tips"][0]["keeps"] = "", ["one"], ""
    errors = tip_check.check(folder, film)[0]
    assert any("angles" in e for e in errors) and any("keeps" in e for e in errors)
    assert any("fresh" in e for e in tip_check.check(folder, film)[0])


def test_a_list_cannot_be_the_title(episode):
    folder, empty = episode
    film = {**_written(empty), "title": "11 Japanese Cleaning Habits That Work"}
    assert any("danh sách" in e for e in tip_check.check(folder, film)[0])
    film["title"] = "Why Does Your Home Still Smell? Japan's 3-Second Check"
    assert tip_check.check(folder, film)[0] == []


def test_every_episode_opens_with_the_channels_greeting(episode):
    folder, empty = episode
    film = _written(empty)
    assert tip_check.GREETING in film["tips"][1]["narration"]
    film["tips"][1]["narration"] = "Hello there."
    assert any("lời chào của kênh" in e for e in tip_check.check(folder, film)[0])
    own = {**film, "greeting": "Hello there."}
    errors = tip_check.check(folder, own)[0]
    assert not any("thiếu lời chào" in e for e in errors) and any("phải có tên kênh" in e for e in errors)


def test_episodes_are_not_all_built_alike(episode):
    folder, empty = episode
    film = _written(empty)
    second = folder.with_name("Peru_02_Truong_Hoc")
    second.mkdir()
    (folder / "tips.json").write_text(json.dumps(film), encoding="utf-8")
    assert any("tập trước cũng kể" in e for e in tip_check.check(second, film)[0])
    assert tip_check.check(second, {**film, "shape": "Một ngày: ở một ngôi trường"})[0] == []
    assert any("shape" in e for e in tip_check.check(second, {**film, "shape": ""})[0])


def test_a_script_that_preaches_or_numbers_its_lessons_is_stopped(episode):
    folder, empty = episode
    film = _written(empty)
    for tip in film["tips"][5:8]:
        tip["narration"] = "So what can we learn from this? Trust. Go. Start."
    film["tips"][0]["chapter"] = "Lesson 1: Trust"
    errors = tip_check.check(folder, film)[0]
    assert any("giảng bài" in e for e in errors) and any("đánh số" in e for e in errors)
    for tip in film["tips"][3:]:
        tip["narration"] = "They stood up. They went on. They did not stop."
    assert any("câu nào cũng cụt" in a for a in tip_check.check(folder, film)[1])


def test_a_name_says_the_country_the_number_and_the_topic(episode):
    folder, empty = episode
    assert tip_check.episode_name("Peru", "chợ phiên") == "Peru_02_Cho_Phien"
    assert tip_check.episode_name("Nhật Bản", "vực dậy sau chiến tranh") == "Nhat_Ban_01_Vuc_Day_Sau_Chien_Tranh"
    with pytest.raises(ValueError):
        tip_check.create("Nhat_Ban_Tap_01", "Nhật Bản")
    with pytest.raises(FileExistsError):
        tip_check.create("Peru_01_Cho_Phien", "Peru")
    assert any("tên tập" in e for e in tip_check.check(folder.with_name("Peru_Tap_01"), _written(empty))[0])


def test_a_country_written_two_ways_stays_one_series(episode):
    tip_check.create("Nhat_Ban_01_Nha_Gon", "Japan")
    assert tip_check.episode_name("Japan", "trường học") == tip_check.episode_name("Nhật Bản", "trường học") == "Nhat_Ban_02_Truong_Hoc"
    path = tip_check.create("Nhat_Ban_02_Truong_Hoc", "Nhật Bản")
    assert json.loads(path.read_text(encoding="utf-8"))["country"] == "Japan"


def test_endings_shared_by_all_scenes_are_written_once(episode):
    _, empty = episode
    tip = empty["tips"][0]
    frame, prompt = tip_check.orders(empty, tip)
    assert frame == tip["frame"] + empty["frame_end"] and tip_check.ONE_SHOT in prompt
    assert tip_check.orders(empty, {**tip, "frame_end": " alone"})[0] == tip["frame"] + " alone"
    assert tip_check.orders({}, {"narration": "x"}) == ("", "")


def test_a_film_of_today_does_not_look_old_or_stay_in_one_place(episode):
    folder, empty = episode
    film = _written(empty)
    assert "TODO" in empty["frame_end"] and "TODO" in empty["era"]
    film["era"] = "năm 2026"
    for n, tip in enumerate(film["tips"]):
        tip["place"] = f"nơi {n // 4}"
    assert tip_check.check(folder, film)[0] == [] and not any("ở mãi một nơi" in a for a in tip_check.check(folder, film)[1])
    past = next(t for t in film["tips"] if t["kind"] == "past")
    past["frame"] += " A rusty tram."
    assert tip_check.check(folder, film)[0] == []
    film["tips"][0]["frame"] += " An old computer."
    film["tips"][4]["place"] = "nơi 0"
    errors, advice = tip_check.check(folder, film)
    assert any("cũ kỹ: hook" in e for e in errors) and any("nơi 0 (5 đoạn)" in a for a in advice)
    assert tip_check.check(folder, {**film, "era": "Nhật Bản, 1960"})[0] == []
    assert any("(era)" in e for e in tip_check.check(folder, {**film, "era": ""})[0])


def test_the_same_seconds_are_not_shown_twice(episode):
    folder, empty = episode
    film = _written(empty)
    film["tips"][0]["shots"] = [["hook", 0, 3], ["hook", 3, 6, 1.6, 0.5, 0.5]]
    assert tip_check.replayed(film["tips"]) == {}
    film["tips"][1]["shots"] = [["hook", 2, 4.5, 1.6, 0.5, 0.5]]
    assert tip_check.replayed(film["tips"]) == {"hello": 1.5}
    assert any("động tác lặp: hello" in e for e in tip_check.check(folder, film)[0])


def test_people_near_a_train_are_given_a_safe_place(episode):
    folder, empty = episode
    data = _written(empty)
    data["tips"][0]["prompt"] += " A streetcar comes along the rails."
    assert any("an toàn" in line for line in tip_check.check(folder, data)[1])
    data["tips"][0]["prompt"] += " She stands at a safe distance."
    assert not any("an toàn" in line for line in tip_check.check(folder, data)[1])


def test_a_clip_shows_one_action_from_start_to_finish(episode):
    folder, empty = episode
    film = _written(empty)
    tip = film["tips"][0]
    tip["prompt"] = "0-4s she pulls the handle. 4-8s she lets go."
    assert any("một hành động" in e for e in tip_check.check(folder, film)[0])
    tip["prompt"] = "She pulls the handle twice."
    assert any("động tác lặp ('twice')" in e for e in tip_check.check(folder, film)[0])
    picture = tip.pop("frame")
    del tip["prompt"], tip["seconds"]
    tip["narration"] = "She pulls the handle hard, and it does not move at all. So she walks to the car and drives away without a word."
    tip["takes"] = [
        {"frame": picture, "prompt": "She pulls the handle once.", "seconds": 4, "on": "She pulls the handle", "shows": "Cửa kẹt, kéo không ra"},
        {"frame": picture, "prompt": "She walks to the car.", "seconds": 6, "on": "So she walks", "shows": "Cô ấy bỏ cuộc và đi"},
    ]
    assert tip_check.check(folder, film)[0] == []
    tip["shots"] = [["hook_1", 0, 4], ["hook_2", 0, 4]]
    assert tip_check.check(folder, film)[0] == []
    tip["takes"][1]["seconds"] = 7
    assert any("hook_2: bot chỉ quay" in e for e in tip_check.check(folder, film)[0])


def test_the_start_picture_makes_ready_what_a_hand_does(episode):
    folder, empty = episode
    film = _written(empty)
    tip = film["tips"][0]
    missing = lambda: any("chưa ghi before" in e for e in tip_check.check(folder, film)[0])
    tip["prompt"] = "She pours the coffee into the mug."
    assert missing()
    tip["before"] = "The spout is right above the empty mug."
    assert not missing()
    assert tip["before"] in tip_check.orders(film, tip)[0] and tip["before"] not in tip_check.orders(film, tip)[1]
    del tip["before"]
    for calm in ("She closes her eyes.", "He lifts his shoulders.", "She presses nothing.", "He opens and closes his mouth one time."):
        tip["prompt"] = calm
        assert not missing(), calm


def test_a_key_is_inside_the_lock_before_it_is_turned(episode):
    folder, empty = episode
    film = _written(empty)
    tip = film["tips"][0]
    wrong = lambda: any("xoay chìa" in e for e in tip_check.check(folder, film)[0])
    picture = tip["frame"]
    tip["prompt"] = "He turns the key a quarter turn."
    assert wrong()
    tip["frame"] = picture + " One metal key is already fully inside the lock."
    assert not wrong()
    tip["prompt"] = "He slides the key into the lock and turns the key."
    assert wrong()
    tip["prompt"] = "He turns the girl's chair. He lays the key on the table."
    tip["frame"] = picture
    assert not wrong()


def test_every_picture_says_what_it_means_and_which_words_it_belongs_to(episode):
    folder, empty = episode
    film = _written(empty)
    tip, picture = film["tips"][0], "A kitchen."
    tip["narration"] = "Your pay came on Friday. By the next Friday it was gone, and you could not say where any of it went."
    tip["takes"] = [
        {"frame": picture, "prompt": "She smiles.", "seconds": 4, "on": "Your pay came", "shows": "Cô ấy vừa có tiền lương"},
        {"frame": picture, "prompt": "She frowns.", "seconds": 6, "on": "By the next Friday", "shows": "Ví trống, cô ấy ngơ ngác"},
    ]
    errors = lambda: " | ".join(tip_check.check(folder, film)[0])
    first, second = tip["takes"]
    assert errors() == ""
    second["on"] = "by the next friday"
    assert errors() == ""
    second["on"] = "By next Friday"
    assert "hook_2 'By next Friday'" in errors() and "chép đúng chữ" in errors()
    first["on"], second["on"] = "it was gone", "Your pay came"
    assert "theo thứ tự lời đọc" in errors()
    first["on"], second["on"] = "came on Friday", "it was gone"
    assert "clip đầu phải bắt đầu ở chữ đầu tiên" in errors()
    first["on"], second["on"] = "Your pay came", ""
    assert "1 hình chưa ghi on" in errors()
    second["on"], second["shows"] = "it was gone", first["shows"]
    assert "cùng một ý" in errors()
    second["shows"] = "buồn"
    assert "1 hình chưa ghi shows" in errors() and "hook_2" in errors()


def test_a_blank_slip_of_paper_is_not_a_receipt(episode):
    folder, empty = episode
    film = _written(empty)
    tip = film["tips"][0]
    blank = lambda: any("giấy trắng" in e for e in tip_check.check(folder, film)[0])
    for frame in ("She holds blank paper slips.", "An open notebook with blank ruled pages.", "One plain white card, empty, on the counter.", "A phone, its screen blank."):
        tip["frame"] = frame
        assert blank(), frame
    for frame in ("A blank card with only a small drawing of a house.", "A white paper cup.", "An empty kitchen. A closed notebook on the table.", "A bare table."):
        tip["frame"] = frame
        assert not blank(), frame


def test_a_film_drawn_before_the_rule_is_told_and_not_stopped(episode):
    folder, empty = episode
    film = _written(empty)
    del film["tips"][0]["shows"]
    assert any("chưa ghi shows" in e for e in tip_check.check(folder, film)[0])
    errors, advice = tip_check.check(folder.with_name("Nhat_Ban_04_So_Chi_Tieu"), film)
    assert not any("shows" in e for e in errors) and any("chưa ghi shows" in a for a in advice)


def test_a_picture_that_would_stand_too_long_is_noticed_before_it_is_filmed(episode):
    folder, empty = episode
    film = _written(empty)
    tip = film["tips"][0]
    tip["narration"] = "One. " + "word " * 40
    tip["takes"] = [
        {"frame": "A.", "prompt": "She nods.", "seconds": 4, "on": "One.", "shows": "Một người gật đầu đồng ý"},
        {"frame": "B.", "prompt": "She sits.", "seconds": 4, "on": "word", "shows": "Cô ấy ngồi xuống nghỉ"},
    ]
    advice = tip_check.check(folder, film)[1]
    assert any(a.startswith("hook_1: chỉ hiện") for a in advice) and any(a.startswith("hook_2: phải đứng khoảng 14 giây") for a in advice)


def test_a_long_note_under_a_picture_is_not_cut_off_at_its_edge(tmp_path):
    long = "PHẢI THẤY: the pan already stands on the counter directly in front of the coffee machine, the mug already in her hand"
    for wide, high in ((768, 432), (384, 216)):
        sheet = tip_check._captioned([np.zeros((high, wide, 3), np.uint8)], [[("black", long)]], 1, 1, tmp_path, f"s{wide}")[0]
        under = cv2.imdecode(np.fromfile(sheet, np.uint8), cv2.IMREAD_GRAYSCALE)[high:]
        assert (under < 128).any() and (under[:, -4:] > 200).all()


def test_the_mascot_may_not_fade_out_of_the_film(episode):
    folder, empty = episode
    film = _written(empty)
    assert film["globe_share"] == 0.5 and film["globe_gap"] == 20
    found = lambda name="": " | ".join(tip_check.check(folder.with_name(name) if name else folder, film)[0])
    assert "linh vật" not in found() and "vắng mặt" not in found()
    chapter = [t for t in film["tips"] if t["id"].startswith("part3")]
    for tip in chapter:
        tip["narration"] = " ".join(["word"] * 30)
        tip["frame"] = "A bright kitchen. No globe in this picture."
    assert "linh vật quá ít" in found() and "part3_2: Pip vắng mặt hơn 20 giây" in found()
    assert "linh vật" not in " ".join(tip_check.check(folder.with_name("Nhat_Ban_04_So_Chi_Tieu"), film)[0])
    film["globe_share"] = 0
    assert "linh vật" not in found() and "vắng mặt" not in found()


def test_the_mascot_has_something_to_do(episode):
    folder, empty = episode
    film = _written(empty)
    film["tips"][3]["prompt"] = "The woman opens her eyes. ONE single continuous shot"
    errors, advice = tip_check.check(folder, film)
    assert not any("làm cảnh" in e for e in errors) and any("làm cảnh ở 1/" in a for a in advice)
    for tip in film["tips"][:30]:
        tip["prompt"] = "The woman opens her eyes."
    assert any("làm cảnh ở 30/" in e for e in tip_check.check(folder, film)[0])
