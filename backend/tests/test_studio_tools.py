"""Script checks, undo, the AI director, sharing, packing, paid providers, reference videos, audio stories."""

from __future__ import annotations

import asyncio
import contextlib
import dataclasses
import json
import shutil
import subprocess
import zipfile
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from backend import tools_api
from backend.config import CONFIG
from backend.core import audio_story, director_chat, packaging, reference_breakdown, script_check
from backend.core.asset_library import apply_library, save_character
from backend.core.continuity_engine import ContinuityEngine
from backend.core.production_stages import StageError
from backend.db.store import open_store
from backend.providers import router as providers
from backend.providers import telegram_bot
from backend.tests.test_production_stages import PID, advance, run, studio  # noqa: F401  (shared fixture)
from backend.tests.test_shot_progression import project, shot  # noqa: F401  (shared fixture)
from backend.tests.test_shot_segments import film

A, B = {"anna": "on the left"}, {"bram": "on the right"}


def codes(project):  # noqa: F811
    return {(i["shot_id"], i["code"]) for i in script_check.check_script(project)["issues"]}


def test_script_check_names_the_shot_and_the_problem(project):  # noqa: F811
    long_line = "You promised my father that evening you would never sell the house. " * 4
    project.shots = [shot(1, A, line=long_line), shot(2, B, line="Never."), shot(3, B, line="Never!"), shot(4, A)]
    project.shots[3].primary_single_action = "Anna watches Bram leave the bed"
    project.shots[3].world_state_start.active_location_id = "moon"
    found = codes(project)
    assert {
        ("shot_01", "speech_too_long"), ("shot_03", "repeated_line"), ("shot_02", "no_translation"),
        ("shot_04", "unknown_location"), ("shot_04", "unsafe_word"), ("shot_04", "name_leak"),
    } <= found  # fmt: skip
    project.shots[1].spoken_dialogue_vi = "Không bao giờ."
    assert ("shot_02", "no_translation") not in codes(project)


def test_missing_translations_are_filled(project, monkeypatch):  # noqa: F811
    project.shots = [shot(1, A, line="Never."), shot(2, B, line="Get out.")]

    async def answer(*_args, **_kwargs):
        return script_check._Translation(
            lines=[{"id": "shot_01", "vi": "Không bao giờ."}, {"id": "shot_02", "vi": "Get out."}]
        )

    monkeypatch.setattr(script_check, "find_agy", lambda: "agy")
    monkeypatch.setattr(script_check, "ask_agy", answer)
    assert asyncio.run(script_check.fill_translations(project)) == 1
    assert [s.spoken_dialogue_vi for s in project.shots] == ["Không bao giờ.", ""]


def test_edits_can_be_undone_one_by_one(studio):  # noqa: F811
    _, runner = studio
    advance(runner, "script")
    original_line = runner.load(PID).shots[1].spoken_dialogue_en
    runner.edit_shot(PID, "shot_02", {"dialogue_vi": "Cút đi."})
    runner.edit_shot(PID, "shot_02", {"dialogue": "Get out."})
    assert runner.load(PID).shots[1].spoken_dialogue_vi == ""
    runner.edit_shot(PID, "shot_02", {"dialogue": "Get out."})  # no change, so nothing to undo
    assert runner.undo_edit(PID) == "shot_02"
    assert runner.load(PID).shots[1].spoken_dialogue_vi == "Cút đi."
    runner.undo_edit(PID)
    restored = runner.load(PID).shots[1]
    assert restored.spoken_dialogue_en == original_line
    with pytest.raises(StageError):
        runner.undo_edit(PID)


def test_lengthening_a_shot_reuses_its_video(studio):  # noqa: F811
    director, runner = studio
    advance(runner, "videos")
    raw = director.dir / "raw_shots" / "shot_02.mp4"
    film(raw, 5)
    filmed = raw.read_bytes()
    (raw.parent / "shot_02_trimmed.mp4").write_bytes(b"cut")
    info = director.dir / "omni_audio" / "shot_02_tts_info.json"
    info.write_text(json.dumps({"applied_trim_start_sec": 0.5, "trimmed_duration_sec": 3.0}), encoding="utf-8")
    director.made.clear()
    run(runner, "extend_tail", PID, "shot_02")
    assert runner.load(PID).shots[1].min_trim_end_sec == 4.0
    assert raw.read_bytes() == filmed and not (raw.parent / "shot_02_trimmed.mp4").exists()
    assert not any(m.startswith("raw_shots") for m in director.made)
    run(runner, "rerender", PID, "shot", ["shot_02"])
    assert runner.load(PID).shots[1].min_trim_end_sec is None


def test_moved_project_still_finds_its_files(tmp_path, project):  # noqa: F811
    first = ContinuityEngine(tmp_path / "a" / PID)
    image = first.project_dir / "keyframes" / "K.png"
    image.parent.mkdir()
    image.write_bytes(b"x")
    project.shots[0].start_frame_path = str(image)
    first.save_project(project)
    assert json.loads(first.bible_path.read_text(encoding="utf-8"))["shots"][0]["start_frame_path"] == "keyframes/K.png"

    archive = packaging.pack(tmp_path / "a", PID)
    (tmp_path / "b").mkdir()
    assert packaging.unpack(tmp_path / "b", archive) == PID
    loaded = ContinuityEngine(tmp_path / "b" / PID).load_project()
    assert loaded.shots[0].start_frame_path == str(tmp_path / "b" / PID / "keyframes" / "K.png")
    with pytest.raises(packaging.PackError):
        packaging.unpack(tmp_path / "b", archive)

    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr("X/episode_bible.json", "{}")
        z.writestr("X/../../outside.txt", "no")
    with pytest.raises(packaging.PackError):
        packaging.unpack(tmp_path / "b", evil)
    assert not list(tmp_path.rglob("outside.txt")) and not (tmp_path / "b" / "X").exists()


def test_a_saved_character_keeps_face_and_clothes(studio, tmp_path):  # noqa: F811
    director, runner = studio
    advance(runner, "assets")
    saved = runner.load(PID)
    store = runner.store
    item = store.assets([save_character(store, tmp_path, saved, "bram")])
    other = saved.model_copy(deep=True)
    other.characters["bram"].locked_wardrobe = "something else"
    assert apply_library(other, tmp_path / "new", tmp_path, item) == []
    assert other.characters["bram"].locked_wardrobe == saved.characters["bram"].locked_wardrobe
    copied = tmp_path / "new" / "master_anchors" / "C02_bram.png"
    assert copied.read_bytes() == (director.dir / "master_anchors" / "C02_bram.png").read_bytes()
    save_character(store, tmp_path, saved, "bram")
    assert store.assets()[0]["version"] == 2


# ---- the AI director ----------------------------------------------------------------------------


def step(**values):
    base = {"read_shots": [], "edits": [], "remake": [], "finished": True, "reply": "Xong"}
    return director_chat.DirectorStep(**{**base, **values})


def direct(studio, monkeypatch, answers, script):  # noqa: F811
    """Run `script(chat)` with the AI replaced by a list of answers. Returns the prompts it was sent."""
    _, runner = studio
    prompts = []

    async def ask(prompt, *_args, **_kwargs):
        prompts.append(prompt)
        answer = answers.pop(0)
        if answer is None:
            await asyncio.Event().wait()
        return answer

    monkeypatch.setattr(director_chat, "ask_agy", ask)

    async def go():
        chat = director_chat.DirectorChat(runner, runner.store)
        await script(chat)
        await asyncio.gather(*chat._tasks.values(), return_exceptions=True)

    asyncio.run(go())
    return prompts


def test_director_reads_edits_and_repeats_nothing(studio, monkeypatch):  # noqa: F811
    _, runner = studio
    advance(runner, "script")
    edit = {"shot_id": "shot_02", "action": "Bram folds the map"}
    answers = [
        step(read_shots=["shot_01"], finished=False),
        step(read_shots=["shot_02"], finished=False),
        step(edits=[edit], remake=[{"kind": "shot", "shot_ids": ["shot_02", "nope"], "reason": "đổi hành động"}]),
    ]

    async def script(chat):
        chat.send(PID, "sửa shot 2", "op1")
        assert chat.send(PID, "sửa shot 2", "op1")["operation_id"] == "op1"
        await asyncio.gather(*chat._tasks.values())
        assert chat.send(PID, "sửa shot 2", "op1")["status"] == "done"

    prompts = direct(studio, monkeypatch, answers, script)
    assert len(prompts) == 3
    assert "You read 1 shots earlier: shot_01" in prompts[2] and "shot_02: location=" in prompts[2]
    assert runner.load(PID).shots[1].primary_single_action == "Bram folds the map"
    assert runner.store.operations(PID)[0]["remake"][0]["shot_ids"] == ["shot_02"]
    assert runner.undo_edit(PID) == "shot_02"


def test_steering_drops_the_running_instruction(studio, monkeypatch):  # noqa: F811
    _, runner = studio
    advance(runner, "script")

    async def script(chat):
        chat.send(PID, "sửa shot 1", "op1")
        await asyncio.sleep(0.05)
        chat.steer(PID, "sửa shot 2 thôi", "op2")

    prompts = direct(studio, monkeypatch, [None, step()], script)
    assert "sửa shot 1" in prompts[1] and "sửa shot 2 thôi" in prompts[1]
    assert [o["status"] for o in runner.store.operations(PID)] == ["cancelled", "done"]


def test_an_instruction_cut_off_by_a_restart_can_continue(studio, monkeypatch):  # noqa: F811
    _, runner = studio
    advance(runner, "script")
    done = {"read": [], "results": [{"shot_id": "shot_01", "ok": True, "error": ""}]}
    runner.store.create_operation("op1", PID, "sửa hết", {"log": [done], "reply": "", "remake": [], "error": ""})

    async def script(chat):
        assert chat.operations(PID)["operations"][0]["status"] == "interrupted"
        chat.resume(PID, "op1")

    prompts = direct(studio, monkeypatch, [step()], script)
    assert "Edit shot_01: applied" in prompts[0]


# ---- paid providers -----------------------------------------------------------------------------


def film_with(monkeypatch, tmp_path, handler, order="kling,seedance"):
    monkeypatch.setenv("VIDEO_FALLBACK", order)
    monkeypatch.setenv("KLING_API_KEY", "k")
    monkeypatch.setenv("ARK_API_KEY", "a")
    monkeypatch.setattr(providers, "POLL_SECONDS", 0)
    monkeypatch.setattr(telegram_bot, "PRIVATE_DIR", tmp_path)
    image = tmp_path / "k.png"
    image.write_bytes(b"png")
    router = providers.VideoRouter(open_store(tmp_path), httpx.MockTransport(handler))
    job = {
        "project_id": PID, "target": "shot_01", "prompt": "p", "image": image,
        "seconds": 6.2, "output": tmp_path / "o.mp4",
    }  # fmt: skip
    return router, job


def test_next_provider_takes_over_and_paid_attempts_are_limited(monkeypatch, tmp_path):
    sent = []

    def handler(request):
        if request.method == "POST":
            sent.append(json.loads(request.content))
        if "klingai" in request.url.host:
            return httpx.Response(400, json={"message": "no balance"})
        if request.method == "POST":
            return httpx.Response(200, json={"id": "t1"})
        if request.url.path.endswith("/t1"):
            return httpx.Response(200, json={"status": "succeeded", "content": {"video_url": "https://cdn.test/v.mp4"}})
        return httpx.Response(200, content=b"film")

    router, job = film_with(monkeypatch, tmp_path, handler)
    assert asyncio.run(router.film(**job)) == "seedance"
    assert job["output"].read_bytes() == b"film"
    assert sent[0]["settings"]["duration"] == 7 and sent[1]["content"][1]["role"] == "first_frame"
    asyncio.run(router.film(**job))
    with pytest.raises(providers.ProviderError, match="2 clip"):
        asyncio.run(router.film(**job))


def test_an_order_that_may_have_arrived_is_not_sent_elsewhere(monkeypatch, tmp_path):
    def handler(request):
        assert "klingai" in request.url.host
        raise httpx.ReadTimeout("slow")

    router, job = film_with(monkeypatch, tmp_path, handler)
    with pytest.raises(providers.JobStillRunning):
        asyncio.run(router.film(**job))


def test_a_clip_ordered_before_a_restart_is_collected(monkeypatch, tmp_path):
    state = {"ready": False, "orders": 0}
    ready = {"status": "succeeded", "outputs": [{"type": "video", "url": "https://cdn.test/v"}]}

    def handler(request):
        if request.method == "POST":
            state["orders"] += 1
            return httpx.Response(200, json={"data": {"id": "7"}})
        if request.url.host == "cdn.test":
            return httpx.Response(200, content=b"film")
        return httpx.Response(200, json={"data": [ready if state["ready"] else {"status": "processing"}]})

    router, job = film_with(monkeypatch, tmp_path, handler, "kling")
    monkeypatch.setattr(providers, "MAX_WAIT_SECONDS", -1)
    with pytest.raises(providers.JobStillRunning):
        asyncio.run(router.film(**job))
    state["ready"] = True
    assert asyncio.run(router.film(**job)) == "kling"
    assert state["orders"] == 1


class FakeMessage:
    def __init__(self, chat, text="", buttons=(), video=False, out=False):
        chat.last += 1
        self.id, self.raw_text, self.out, self.chat = chat.last, text, out, chat
        self.buttons = [[SimpleNamespace(text=b)] for b in buttons]
        self.file = SimpleNamespace(mime_type="video/mp4") if video else None
        chat.messages.append(self)

    async def click(self, text):
        self.chat.pressed(text)


class FakeBot:
    """The Easy Grok chat as far as its screenshots show it."""

    def __init__(self, clip, ratio="16:9", answer="Đã nhận. Mã job: AB12CD"):
        self.last, self.messages, self.log = 0, [], []
        self.clip, self.ratio, self.answer = clip, ratio, answer
        FakeMessage(self, "Chào", ["🎥 Tạo Video", "🖼 Tạo Ảnh", "⚙️ Cấu Hình"])

    def pressed(self, text):
        self.log.append(text)
        if "Tạo Video" in text:
            line = f"📸 Ảnh tham chiếu: (Chưa chọn ảnh nào)\n✍️ Kịch bản: (Chưa nhập kịch bản)\n📌 Cấu hình: Grok 1.5 · 1080p · {self.ratio} · 15s"
            FakeMessage(self, line, ["🎭 Tạo Nhân Vật", "⚙️ Cấu Hình", "❌ Hủy tác vụ"])
        elif "Cấu Hình" in text:
            FakeMessage(self, "Chọn khung", ["9:16", "16:9"])
        elif text == "16:9":
            self.ratio = text

    async def get_messages(self, _bot, limit=100, min_id=0, ids=None):
        if ids:
            return next(m for m in self.messages if m.id == ids)
        return [m for m in reversed(self.messages) if m.id > min_id][:limit]

    async def send_file(self, _bot, _file, caption=None):
        sent = FakeMessage(self, caption or "", out=True)
        FakeMessage(self, "Đã nhận ảnh" if caption is None else self.answer)
        return sent

    async def send_message(self, _bot, text, parse_mode=None):
        sent = FakeMessage(self, text, out=True)
        FakeMessage(self, self.answer)
        FakeMessage(self, "THÔNG BÁO NỘI QUY: nội dung vi phạm sẽ bị khóa. " * 12)
        FakeMessage(self, video=True)
        FakeMessage(self, "✅ Hoàn thành · f31148a9")  # an earlier order
        self.wanted = FakeMessage(self, video=True)
        FakeMessage(self, "✅ Hoàn thành · AB12CD")
        return sent

    async def download_media(self, message, file):
        self.downloaded = message
        shutil.copy2(self.clip, file)


def telegram_film(monkeypatch, tmp_path, prompt="p" * 1500, **kwargs):
    router, job = film_with(monkeypatch, tmp_path, None, "easygrok")
    chat = FakeBot(film(tmp_path / "clip.mp4", 2), **kwargs)

    @contextlib.asynccontextmanager
    async def connected(_self):
        yield chat, "bot"

    monkeypatch.setattr(telegram_bot, "POLL_SECONDS", 0)
    monkeypatch.setattr(telegram_bot, "REPLY_SECONDS", 0.05)
    monkeypatch.setattr(telegram_bot.TelegramBotProvider, "_chat", connected)
    monkeypatch.setattr(telegram_bot.TelegramBotProvider, "key", "ready")
    return chat, lambda: asyncio.run(router.film(**{**job, "prompt": prompt}))


def test_telegram_bot_is_set_to_wide_and_the_right_video_is_taken(monkeypatch, tmp_path):
    chat, go = telegram_film(monkeypatch, tmp_path, ratio="9:16")
    assert go() == "easygrok"
    assert chat.downloaded is chat.wanted and "16:9" in chat.log
    assert (tmp_path / "o.mp4").exists() and not (tmp_path / "pending.json").exists()


@pytest.mark.parametrize("answer", ["Hãy gửi mã kích hoạt (Giftcode) để gia hạn sử dụng.", "Tạo video thất bại", "Hệ thống đang bảo trì"])
def test_telegram_bot_refusals_are_reported(monkeypatch, tmp_path, answer):
    _, go = telegram_film(monkeypatch, tmp_path, answer=answer)
    with pytest.raises(providers.ProviderError, match="hết hạn|thất bại|bảo trì"):
        go()


def test_refused_content_is_never_sent_to_the_bot_twice(monkeypatch, tmp_path):
    chat, go = telegram_film(monkeypatch, tmp_path, answer="❌ Vi phạm chính sách nội dung")
    for _ in range(2):
        with pytest.raises(providers.ProviderError):
            go()
        sent = [m for m in chat.messages if m.out]
    assert len(sent) == 2  # one picture and one text, from the first try only


# ---- reference video and audio story ------------------------------------------------------------


def test_reference_lengths_are_measured_and_applied(tmp_path, project):  # noqa: F811
    shots = reference_breakdown.measure_shots(film(tmp_path / "ref.mp4", 4, 5, 4), tmp_path)
    assert [s["seconds"] for s in shots] == [4.0, 5.0, 4.0] and (tmp_path / "shot_002.jpg").exists()
    seen = reference_breakdown._Seen(
        number=1, size="close", angle="low", movement="static", people=1, beat="x", confidence=0.9
    )
    assert reference_breakdown._doubt({"measured_movement": "push_in"}, seen)
    assert not reference_breakdown._doubt({"measured_movement": "static"}, seen)
    project.shots = [shot(1, A), shot(2, B)]
    shots[1]["movement"], shots[1]["angle"] = "push_in", "low"
    reference_breakdown.apply_reference(project, shots)
    assert [s.duration_target_sec for s in project.shots] == [4.0, 5.0]
    assert "push-in" in project.shots[1].camera_movement
    assert "low angle" in project.shots[1].camera_framing_and_lens


@pytest.mark.parametrize("total", [2.0, 7.9, 41.3])
def test_slots_cover_the_whole_narration(total):
    sentences = [{"start": i * 2.5 + 0.4, "end": i * 2.5 + 2.4, "text": f"s{i}"} for i in range(int(total // 2.5))]
    slots = audio_story.make_slots(sentences, total)
    assert slots[0]["start"] == 0 and sum(s["seconds"] for s in slots) == pytest.approx(total, abs=0.02)
    assert all(s["seconds"] <= 8.01 for s in slots)
    assert total < 3 or all(s["seconds"] >= 2.99 for s in slots)


def test_audio_story_is_built_from_finished_shots(tmp_path, project, monkeypatch):  # noqa: F811
    from backend.core.in_step import lengths
    from backend.nle_editor.nvenc_renderer import NvencMasterRenderer

    engine = ContinuityEngine(tmp_path / PID)
    engine.save_project(project)
    (engine.project_dir / "raw_shots").mkdir()
    for n in (1, 2, 3):
        film(engine.project_dir / "raw_shots" / f"shot_0{n}.mp4", 2)
    stories = audio_story.AudioStories(tmp_path, NvencMasterRenderer())
    story_id, folder = stories.new_folder()
    audio = folder / "narration.wav"
    subprocess.run([CONFIG.ffmpeg_bin, "-loglevel", "error", "-f", "lavfi", "-i", "sine=d=10", str(audio)], check=True)
    heard = [{"start": 0, "end": 4, "text": "a"}, {"start": 5, "end": 9, "text": "b"}]
    monkeypatch.setattr(stories, "_transcribe", lambda _audio: heard)

    async def no_ai(*_args, **_kwargs):
        raise RuntimeError("offline")

    monkeypatch.setattr(audio_story, "ask_agy", no_ai)

    async def go():
        stories.prepare(story_id, "n", audio)
        await asyncio.gather(*stories._running.values())
        first = [s["clip"] for s in stories.load(story_id)["slots"]]
        assert len(first) == 2 and first[0] != first[1]
        assert stories.swap(story_id, 1)["slots"][0]["clip"] not in first
        stories.render(story_id)
        await asyncio.gather(*stories._running.values())

    asyncio.run(go())
    data = stories.load(story_id)
    assert data["video"], data["error"]
    assert audio_story._duration(tmp_path / data["video"]) == pytest.approx(10, abs=0.1)
    assert lengths(tmp_path / data["video"]) == pytest.approx((10, 10), abs=0.05)


def test_http(studio, tmp_path, monkeypatch):  # noqa: F811
    _, runner = studio
    monkeypatch.setattr(tools_api, "CONFIG", dataclasses.replace(CONFIG, workspace_root=tmp_path))
    monkeypatch.delenv("VIDEO_FALLBACK", raising=False)
    monkeypatch.setattr(telegram_bot, "PRIVATE_DIR", tmp_path)  # not the real login of this computer
    app = FastAPI()
    app.include_router(tools_api.build_tools_router(runner, None))
    client = TestClient(app)
    advance(runner, "assets")
    assert client.get(f"/api/v1/director/{PID}").json() == {"operations": [], "undo": []}
    assert client.get("/api/v1/director/none").status_code == 409
    save = {"project_id": PID, "kind": "character", "character_id": "anna"}
    assert client.post("/api/v1/library", json=save).status_code == 200
    assert client.get("/api/v1/library").json()["assets"][0]["images"][0].startswith("/media/_library/")
    assert client.post("/api/v1/packs", json={"project_id": PID}).json()["size_mb"] >= 0
    assert client.post("/api/v1/references", files={"file": ("a.txt", b"x")}).status_code == 415
    assert client.get("/api/v1/providers").json()["order"] == []
    for path in ("references", "audio-stories"):
        assert client.get(f"/api/v1/{path}").status_code == 200
        assert client.get(f"/api/v1/{path}/zzz").status_code == 409
