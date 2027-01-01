"""The film made through the Telegram bot: ordering in the chat, and how shots become acted scenes."""

from __future__ import annotations

import asyncio
import re
from types import SimpleNamespace

import pytest

from backend.core import bot_film
from backend.providers import bot_studio
from backend.providers.bot_studio import BotStudio, Refused
from backend.providers.telegram_bot import _START, _find_button


def button(text):
    return SimpleNamespace(text=text)


class Chat:
    """Answers like the bot: one order at a time, the file first, then "Hoàn thành" with the order's code."""

    def __init__(self, refuse=False):
        self.length, self.pressed = "15s", []
        self.messages, self.refuse, self.orders, self.running, self.most = [], refuse, 0, 0, 0
        self.say("Trang chủ", [["📽️ Tạo Video", "🖼️ Tạo Ảnh"]])

    def say(self, text, buttons=None, out=False, file=None):
        message = SimpleNamespace(
            id=len(self.messages) + 1, raw_text=text, out=out, file=file, buttons=[[button(b) for b in r] for r in buttons or []]
        )
        message.click = self.click
        self.messages.append(message)
        return message

    async def click(self, text):
        self.pressed.append(text)
        if re.search("Cấu Hình|s$|Xong", text):
            panel = next(m for m in reversed(self.messages) if "TẠO VIDEO" in m.raw_text or "THÔNG SỐ" in m.raw_text)
            self.length = text if text.endswith("s") else self.length
            done = "Xong" in text
            panel.raw_text = f"BẢNG ĐIỀU KHIỂN · TẠO VIDEO\nCấu hình: 16:9 · {self.length}" if done else f"THÔNG SỐ\n⏱ Thời lượng: {self.length}"
            panel.buttons = [[button(b) for b in (["⚙️ Cấu Hình"] if done else ["5s", "6s", "15s", "✅ Xong / Xem yêu cầu"])]]
            return
        kind = "TẠO ẢNH" if "Ảnh" in text else "TẠO VIDEO"
        self.say(f"BẢNG ĐIỀU KHIỂN · {kind}\nCấu hình: 1080p · 16:9 · {self.length}", [["⚙️ Cấu Hình"]])

    async def get_messages(self, bot, limit=100, ids=None, min_id=0):
        if ids is not None:
            return self.messages[ids - 1]
        return [m for m in reversed(self.messages) if m.id > min_id][:limit]

    async def send_message(self, bot, text, parse_mode=None):
        return self.order(text)

    async def send_file(self, bot, files, caption):
        return self.order(caption)

    def order(self, prompt):
        sent = self.say(prompt, out=True)
        self.say("📥 Đang nhận ảnh 2…")
        if self.refuse:
            self.say("❌ Vi phạm chính sách nội dung")
            return sent
        self.orders += 1
        self.running += 1
        self.most = max(self.most, self.running)
        code = f"abc{self.orders:05d}"
        self.say(f"🎨 Đang tạo ảnh · {code}")
        asyncio.get_running_loop().call_later(0.01, self.finish, code, prompt)
        return sent

    def finish(self, code, prompt):
        self.running -= 1
        self.say("", file=prompt)
        self.say(f"✅ Hoàn thành · {code}\n💬 {prompt}")

    async def download_media(self, message, file):
        with open(file, "w", encoding="utf-8") as output:
            output.write(message.file)


@pytest.fixture
def connect(monkeypatch):
    real_sleep = asyncio.sleep
    monkeypatch.setattr(bot_studio.asyncio, "sleep", lambda seconds: real_sleep(0.001))

    def go(chat, work):
        class Connection:
            async def __aenter__(self):
                return chat, "bot"

            async def __aexit__(self, *error):
                pass

        monkeypatch.setattr(bot_studio.TelegramBotProvider, "_chat", lambda self: Connection())

        async def run():
            async with BotStudio(lambda text: None) as studio:
                return await work(studio)

        return asyncio.run(run())

    return go


def test_every_order_gets_its_own_file_and_only_one_runs_at_a_time(connect, tmp_path):
    chat = Chat()

    async def work(studio):
        await asyncio.gather(*(studio.make("image", f"picture {n}", tmp_path / f"{n}.png", []) for n in range(5)))

    connect(chat, work)
    assert [(tmp_path / f"{n}.png").read_text(encoding="utf-8") for n in range(5)] == [f"picture {n}" for n in range(5)]
    assert chat.orders == 5 and chat.most == 1


def test_the_length_of_a_clip_is_set_in_the_bot_before_the_order(connect, tmp_path):
    chat = Chat()

    async def work(studio):
        for n, seconds in enumerate((6, 6, 4, None)):
            await studio.make("video", f"scene {n}", tmp_path / f"{n}.mp4", [], seconds)
        with pytest.raises(bot_studio.ProviderError, match="không có 7 giây"):
            await studio.make("video", "scene", tmp_path / "x.mp4", [], 7)

    connect(chat, work)
    assert chat.orders == 4 and [p for p in chat.pressed if p.endswith("s")] == ["6s", "5s"]


def test_a_slow_bot_that_answers_only_with_the_finished_file_is_understood(connect, tmp_path):
    class Late(Chat):
        def order(self, prompt):
            sent = self.say(prompt, out=True)
            self.orders += 1
            self.say("", file="old")
            self.say("✅ Hoàn thành · 0dd0dd00\n💬 something ordered long before")
            self.running += 1
            self.finish(f"abc{self.orders:05d}", prompt)
            return sent

    connect(Late(), lambda studio: studio.make("image", "a red door", tmp_path / "door.png"))
    assert (tmp_path / "door.png").read_text(encoding="utf-8") == "a red door"


def test_a_refused_order_is_not_sent_again(connect, tmp_path):
    chat = Chat(refuse=True)

    async def work(studio):
        with pytest.raises(Refused):
            await studio.make("video", "scene", tmp_path / "a.mp4", [])

    connect(chat, work)
    assert sum(m.out for m in chat.messages) == 1


def _pool(monkeypatch, tmp_path, chats, work):
    """Runs `work` with one account per chat; a chat is (the fake bot, the Telegram user it belongs to)."""
    real_sleep = asyncio.sleep
    monkeypatch.setattr(bot_studio.asyncio, "sleep", lambda seconds: real_sleep(0.001))
    folders = [tmp_path / str(n) for n in range(len(chats))]
    monkeypatch.setattr(bot_studio, "account_dirs", lambda: folders)
    said = []

    class Connection:
        def __init__(self, account):
            self.chat, user = chats[folders.index(account)]
            if self.chat:
                self.chat.get_me = lambda: me(user)

        async def __aenter__(self):
            if self.chat is None:
                raise bot_studio.ProviderError("đã đăng xuất")
            return self.chat, "bot"

        async def __aexit__(self, *error):
            pass

    async def me(user):
        return SimpleNamespace(id=user)

    monkeypatch.setattr(bot_studio.TelegramBotProvider, "_chat", lambda self: Connection(self.account))

    async def run():
        async with bot_studio.BotStudios(said.append) as studios:
            await work(studios)

    asyncio.run(run())
    return said


def _orders(tmp_path, count):
    async def work(studios):
        await asyncio.gather(*(studios.make("video", f"scene {n}", tmp_path / f"{n}.mp4", []) for n in range(count)))
        assert [(tmp_path / f"{n}.mp4").read_text(encoding="utf-8") for n in range(count)] == [f"scene {n}" for n in range(count)]

    return work


def test_two_accounts_film_at_the_same_time_and_each_has_one_order(monkeypatch, tmp_path):
    first, second = Chat(), Chat()
    _pool(monkeypatch, tmp_path, [(first, 1), (second, 2)], _orders(tmp_path, 6))
    assert first.orders + second.orders == 6 and first.orders and second.orders
    assert first.most == second.most == 1


def test_an_account_that_is_logged_out_or_there_twice_is_left_out(monkeypatch, tmp_path):
    first, again = Chat(), Chat()
    said = _pool(monkeypatch, tmp_path, [(first, 1), (None, 2), (again, 1)], _orders(tmp_path, 3))
    assert first.orders == 3 and again.orders == 0
    assert any("đăng xuất" in line for line in said) and any("trùng" in line for line in said)


def test_an_account_that_keeps_failing_is_set_aside(monkeypatch, tmp_path):
    good, bad = Chat(), Chat()

    async def broken(message, file):
        raise ConnectionError("gone")

    bad.download_media = broken

    async def work(studios):
        jobs = (studios.make("video", f"scene {n}", tmp_path / f"{n}.mp4", []) for n in range(8))
        errors = [r for r in await asyncio.gather(*jobs, return_exceptions=True) if isinstance(r, Exception)]
        assert len(errors) == 2

    _pool(monkeypatch, tmp_path, [(good, 1), (bad, 2)], work)
    assert good.orders == 6 and bad.orders == 2


def test_accounts_are_found_in_their_own_folders(monkeypatch, tmp_path):
    from backend.providers import telegram_bot

    monkeypatch.setattr(telegram_bot, "RESTING", tmp_path / "nghi.json")
    monkeypatch.setattr(telegram_bot, "PRIVATE_DIR", tmp_path)
    for name in ("", "2", "10", "3", "notes"):
        (tmp_path / name).mkdir(exist_ok=True)
        if name != "3":
            (tmp_path / name / "bot.json").write_text("{}", encoding="utf-8")
    assert telegram_bot.account_dirs() == [tmp_path, tmp_path / "2", tmp_path / "10"]
    (tmp_path / "nghi.json").write_text('{"nghi": [2]}', encoding="utf-8")
    assert telegram_bot.account_dirs() == [tmp_path, tmp_path / "10"]


def test_find_button_takes_a_compiled_pattern():
    message = SimpleNamespace(buttons=[[button("Hủy"), button("Bắt Đầu tạo")]])
    assert _find_button([message], _START) == (message, "Bắt Đầu tạo")
    assert _find_button([message], re.compile("không có")) is None


def shot(name, place, line=None):
    start = SimpleNamespace(active_location_id=place, character_positions={})
    return SimpleNamespace(shot_id=name, world_state_start=start, line=line, spoken_dialogue_vi=f"vi {line}" if line else None)


def test_neighbouring_shots_in_one_place_become_a_scene():
    shots = [shot("a", "k"), shot("b", "k"), shot("c", "k"), shot("d", "hall"), shot("e", "hall")]
    scenes = bot_film.scenes_of(SimpleNamespace(shots=shots))
    assert [[s.shot_id for s in scene] for scene in scenes] == [["a", "b"], ["c"], ["d", "e"]]


def test_directions_must_keep_the_lines_word_for_word(monkeypatch):
    monkeypatch.setattr(bot_film, "spoken_text", lambda s: s.line or "")
    scene = [shot("a", "k", "Don’t go."), shot("b", "k", "I must.")]
    assert bot_film.order_problem(scene, 'She says: “Don\'t go.” He says: "I must."') == ""
    assert "exactly" in bot_film.order_problem(scene, 'She says: "Don\'t go."')
    assert "characters" in bot_film.order_problem(scene, "x" * 1100)


def test_captions_follow_the_spoken_words(monkeypatch):
    monkeypatch.setattr(bot_film, "spoken_text", lambda s: s.line or "")
    scene = [shot("a", "k", "one two three"), shot("b", "k", "four five")]
    words = [(0.0, 0.4), (0.5, 0.9), (1.0, 1.4), (6.0, 6.4), (6.5, 7.0)]
    found = bot_film.BotFilm._spoken(None, scene, words)
    assert [(b, round(e, 1), t) for b, e, t in found] == [(0.0, 1.8, "vi one two three"), (6.0, 7.4, "vi four five")]

def test_the_app_starts_one_film_at_a_time(monkeypatch, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from backend import bot_film_api

    for name in ("one", "two"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "episode_bible.json").write_text("{}", encoding="utf-8")

    async def slow(project_id, say):
        say("đang quay")
        await asyncio.sleep(30)

    monkeypatch.setattr(bot_film_api, "CONFIG", SimpleNamespace(workspace_root=tmp_path))
    monkeypatch.setattr(bot_film_api, "make_film", slow)
    monkeypatch.setattr(bot_film_api.TelegramBotProvider, "key", "ready")
    app = FastAPI()
    app.include_router(bot_film_api.build_bot_film_router(lambda: None))
    with TestClient(app) as http:
        assert http.get("/api/v1/bot-film/none").status_code == 404
        assert http.post("/api/v1/bot-film/one").json()["running"]
        assert http.get("/api/v1/bot-film/one").json()["log"] == ["đang quay"]
        assert http.post("/api/v1/bot-film/two").status_code == 409
        stopped = http.post("/api/v1/bot-film/one/stop").json()
        assert not stopped["running"] and "Đã dừng" in stopped["error"]
