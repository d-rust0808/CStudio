"""The channel's rules for an episode, checked before anything is filmed, and picture sheets to look at. See AGENTS.md."""

from __future__ import annotations

import json
import re
import textwrap
import subprocess
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from backend.config import CONFIG
from backend.core.on_word import SLOWEST, first_words
from backend.providers.bot_studio import LENGTHS, MAX_CAPTION

ONE_SHOT = "ONE single continuous shot"
SILENT = "No music, no text"
# How a new episode looks unless it says otherwise. It is copied into tips.json, so every episode can have a look of its own.
LOOK = Path(__file__).parents[2] / "docs" / "mau_tap" / "kieu_hinh.json"
# A film lasts 12 to 22 minutes, as long as its story needs. The voice says about 172 words a minute, pauses included.
MINUTES, PER_MINUTE = (12, 22), 172
# One clip lasts 15 seconds, so one passage cannot say more than this over a clip of its own.
LONGEST = 45
# What a passage is about. The channel shows how people live; history and science only explain it.
KINDS = {"life": "cách người ta sống, xưa hay nay", "do": "việc làm theo", "past": "bối cảnh lịch sử", "science": "khoa học", "world": "nước khác", "globe": "quả địa cầu"}
LEAST_LIFE, MOST_LESSON = 0.6, 0.25
_PROMISE = {
    "offer": "TODO: người xem Mỹ được gì hay tránh được gì, lớn tới mức không từ chối nổi; tên phim và câu đầu phải nói ra điều này",
    "habit": "TODO: người nước này đã làm được gì khiến thế giới nể phục, điều gì trong văn hóa giúp họ, nói trong một câu",
    "wish": "TODO: vì sao người xem muốn được như vậy (khỏe hơn, gọn hơn, bình yên hơn...)",
    "rivals": "TODO: đã tìm trên YouTube, các video cùng chủ đề đều nói những gì",
    "fresh": "TODO: chuyện có thật nào trong phim này mà các video đó chưa kể",
    "try_this": "TODO: việc người xem làm được ngay trong tuần này",
}
# Every channel has told these already: one may turn up in a sentence, but it cannot be what the film is about.
WORN = re.compile(
    r"\b(ikigai|hara hachi bu|blue zones?|kaizen|wabi[- ]sabi|kintsugi|shinrin[- ]yoku|forest bathing|kakeibo|marie kondo|konmari|radio taiso|hygge|lagom)\b",
    re.IGNORECASE,
)
# The same words open every episode; only what comes after them changes.
GREETING = (
    "Hi everyone, and welcome to Pip Meets the World! This is where we explore cultures from all around the world together,"
    " and see what we can learn from each one."
)
# A hundred episodes cannot all be told the same way: the story picks its shape, and two episodes in a row never share one.
SHAPES = {
    "đồ vật": "đi theo một món đồ qua cả câu chuyện",
    "bí ẩn": "nêu một điều vô lý, lần ra từng manh mối",
    "một ngày": "sống thử một ngày, từ sáng tới tối",
    "hai nước": "cùng một chuyện, hai nước xử lý khác nhau",
    "đi ngược": "từ một thói quen hôm nay lần về nơi nó bắt đầu",
}
# What makes a script sound like a machine: a lesson announced again and again, numbered secrets, sentences all short and alike.
_PREACHY = re.compile(r"what can we learn|here(?:'s| is) (?:the|our|your) \w+ lesson|\blesson (?:number )?(?:one|two|three|four|five|\d)", re.IGNORECASE)
_NUMBERED = re.compile(r"\b(?:lesson|secret|tip|step|habit|rule)\s*#?\d", re.IGNORECASE)
# "11 Japanese Cleaning Habits": the title of a list, which this niche turns out by the hundred.
_LISTED = re.compile(r"\b\d+\s+(?:[\w'-]+\s+){0,2}(?:habits|things|tricks|tips|rules|secrets|ways|ideas|mistakes|hacks)\b", re.IGNORECASE)
SHORTEST_AVERAGE = 9
# The bot puts people on the rails in front of a train or at the edge of an open door unless the order says where they are safe.
_DANGER = re.compile(r"\b(streetcars?|trams?|trains?|railway|rails|trucks?|rooftops?|cliffs?|furnaces?)\b", re.IGNORECASE)
_SAFE = re.compile(r"\bsafe(?:ly)?\b|\bno people\b|\bstands? (?:completely )?still\b", re.IGNORECASE)
# Tips are for people living now: an order for such a film must not ask for a tired old world. Passages about the past may.
_NOW = re.compile(r"\b20[2-9]\d\b|hiện đại|hiện nay", re.IGNORECASE)
_AGED = re.compile(
    r"\b(worn|vintage|retro|antique|weathered|faded|peeling|rusty|shabby|dusty|old-fashioned|bulky|muted colou?rs|film grain|slight grain"
    r"|old (?:kitchen|stove|gas stove|computer|car|train|house|room|armchair|cab)|19\d0s)\b",
    re.IGNORECASE,
)
# Timed beats inside one clip (0-4s ..., 4-8s ...) made people do the same thing over and over.
_BEATS_IN_CLIP = re.compile(r"\b\d+\s*-\s*\d+\s*s\b")
_AGAIN = re.compile(r"\b(again|twice|repeatedly|over and over|back and forth|several times|keeps? \w+ing)\b", re.IGNORECASE)
# A key was turned in the air before it was in the lock: the start picture has to show it inside, and the clip only turns it.
_KEY_TURN = re.compile(r"\bturn(s|ing)?\b[^.]*\bkey\b", re.IGNORECASE)
_KEY_MOVE = re.compile(r"\b(slides?|puts?|pushes|inserts?|draws?|pulls?|takes?)\b[^.]*\b(key|it)\b[^.]*\b(in|into|out)\b", re.IGNORECASE)
_KEY_IN = re.compile(r"\bkey\b[^.]*\balready\b[^.]*\binside\b", re.IGNORECASE)
# A hand can only do what the start picture has made ready: the cup under the spout, the finger on the button. `before` says what that is.
_HANDLES = re.compile(
    r"\b(pours|ties|unlocks|(?:presses|switches|picks up|writes|clicks|taps|pulls|opens|closes|drops|lays|puts|sets|lifts|takes|slides|turns)"
    r" (?:the|a|an|one|his|her|its) (?!time|head|eyes?|face|mouth|lips|shoulders?|arms?|hands?|mittens?|body|whole|finger|round|back|chin|other|white-gloved|right|left|open hand|free)\w+)",
    re.IGNORECASE,
)
# With no fake writing allowed, receipts and letters came out as blank slips that told a viewer nothing. A drawing on them does.
_PAPER = r"(?:papers?|newsprint|sheets?|cards?|pages?|slips?|receipts?|bills?|letters?|forms?|notebooks?|notepads?|newspapers?|screens?|tablets?)"
_BLANK = re.compile(rf"\b(?:blank|unprinted|unmarked|bare|empty)\s+(?:[\w-]+\s+){{0,2}}?{_PAPER}\b|\b{_PAPER}\b,? (?:left |completely |all )?(?:blank|empty)\b", re.IGNORECASE)
_DRAWN = re.compile(r"\b(?:draw(?:n|ings?)|pictures? of|sketch(?:es|ed)?|icons?|tally|ticks?|ticked|crossed out|check ?marks?|photos?|photographs?)\b", re.IGNORECASE)
# Drawn before every picture had to say what it means: these films are told, not stopped.
BEFORE_SHOWS = {"Nhat_Ban_01_Khoa_Cua_Chua", "Nhat_Ban_02_La_Co_Vang", "Nhat_Ban_03_Bep_Ngan_Nap", "Nhat_Ban_04_So_Chi_Tieu"}
# The mascot was on screen for 64% of the first film, then 21, 14 and 7%: nobody counted. How much is enough stands in LOOK, or in the episode.
_GLOBE = re.compile(r"\bglobe\b", re.IGNORECASE)
_NO_GLOBE = re.compile(r"\bno globe\b", re.IGNORECASE)
# Coming back to a place is a thread, staying in it is a rut.
SAME_PLACE = 4
_OPENING = [
    ("hook", "life", "start inside the viewer's own life, then the strange true thing that happened in this country"),
    ("hello", "globe", GREETING),
    ("road", "life", "where we are going today and how, in the shape this story has; do not list lessons"),
]
_CHAPTERS = [f"part{n}" for n in range(1, 8)]
# Ideas, not an order. Move them, drop them, write other ones: no two chapters should be built alike.
_BEATS = [
    ("life", "a scene: where, who, what they are doing with their hands"),
    ("life", "something from the viewer's own life that feels like this: a kitchen, a school, a job, a film everybody knows"),
    ("life", "what went wrong, or a detail that makes one smile"),
    ("past", "the background, only what the story needs"),
    ("life", "what happened next, and what hardly anyone outside knows"),
    ("science", "why it worked, through a picture everybody knows"),
    ("world", "another country that did something alike, or the opposite"),
    ("life", "leave the viewer with a thought, a question, a joke or simply the next scene; a different kind of ending each time"),
]
# A fact is something the viewer can repeat to someone: a year, a century, a number, an amount.
_LANDS = re.compile(
    r"\b(Chin(?:a|ese)|Japan(?:ese)?|Korean?|Vietnam(?:ese)?|Thai(?:land)?|Indonesian?|Java|Indian?|Persian?|Iran(?:ian)?|Turk(?:ey|ish)"
    r"|Arab(?:ia|ic)?|Egypt(?:ian)?|Morocc(?:o|an)|Ethiopian?|Nigerian?|Greek|Greece|Rom(?:e|ans?)|Ital(?:y|ians?)|Spain|Spanish|Portug(?:al|uese)"
    r"|France|French|German(?:y|s)?|Dutch|Netherlands|Brit(?:ain|ish)|England|English|Irish|Ireland|Swed(?:en|ish)|Norw(?:ay|egian)"
    r"|Danish|Denmark|Fin(?:land|nish)|Russian?|Poland|Polish|Mexic(?:o|ans?)|Peru(?:vian)?|Brazil(?:ian)?|Americans?|Australian?)\b"
)
_FACT = re.compile(r"\d|\b(centur(y|ies)|hundred|thousand|percent|half|twice|dozen)\b", re.IGNORECASE)


# Country, number of the episode in that country, what it is about: folders sort by themselves and say what is inside.
NAME = re.compile(r"([A-Z][A-Za-z_]*?)_(\d{2})_([A-Z][A-Za-z0-9_]*)")
NAME_RULE = "tên tập phải là <Nước>_<số tập 2 chữ số>_<Chủ_Đề>, không dấu, ví dụ Nhat_Ban_01_Vuc_Day_Sau_Chien_Tranh"


def _plain(words: str) -> str:
    plain = unicodedata.normalize("NFD", words.replace("đ", "d").replace("Đ", "D")).encode("ascii", "ignore").decode()
    return "_".join(w[:1].upper() + w[1:] for w in re.findall(r"[A-Za-z0-9]+", plain))


def _of_country(place: str) -> dict[str, int]:
    """Every episode folder of a country and its number."""
    found = ((p.parent.name, NAME.fullmatch(p.parent.name)) for p in CONFIG.workspace_root.glob("*/tips.json"))
    return {name: int(parts[2]) for name, parts in found if parts and parts[1] == place}


def _series(country: str) -> tuple[str, str]:
    """(name in folders, name in episodes) of a country, whether it is written "Japan" or "Nhật Bản" when it already has episodes."""
    for path in CONFIG.workspace_root.glob("*/tips.json"):
        written = json.loads(path.read_text(encoding="utf-8")).get("country", "")
        if (parts := NAME.fullmatch(path.parent.name)) and _plain(country) in (parts[1], _plain(written)):
            return parts[1], written
    return _plain(country), country


def episode_name(country: str, topic: str) -> str:
    """The name of the country's next episode. A long topic is cut after seven words."""
    place, about = _series(country)[0], "_".join(_plain(topic).split("_")[:7])
    name = f"{place}_{max(_of_country(place).values(), default=0) + 1:02d}_{about}"
    if not NAME.fullmatch(name):
        raise ValueError(NAME_RULE)
    return name


def channel_music(episode: dict[str, Any]) -> dict[str, Any] | None:
    """The channel has one piece of music for every episode, in _music/kenh.json. An episode can only turn it off: "music": false."""
    chosen = CONFIG.workspace_root / "_music" / "kenh.json"
    if episode.get("music") is False or not chosen.is_file():
        return None
    return json.loads(chosen.read_text(encoding="utf-8"))


def footage(folder: Path, clip: str) -> Path:
    """The file behind a shot's first word: "real:<folder>/<file>" is real film kept in _phim_that, anything else a clip of the episode."""
    if clip.startswith("real:"):
        return CONFIG.workspace_root / "_phim_that" / clip[5:]
    return folder / "clips" / f"{clip}.mp4"


def takes(tip: dict[str, Any]) -> list[dict[str, Any]]:
    """The clips filmed for a passage, each one action with its own start picture and length. A passage may be a single clip itself."""
    if "takes" not in tip:
        return [tip] if "prompt" in tip else []
    shared = {k: tip[k] for k in ("place", "cast", "kind", "frame_end", "prompt_end") if k in tip}
    return [{**shared, "id": f"{tip['id']}_{n}", **take} for n, take in enumerate(tip["takes"], 1)]


def orders(episode: dict[str, Any], tip: dict[str, Any]) -> tuple[str, str]:
    """What the bot is asked for a passage's start picture and its clip. The endings every scene shares are written once, in the episode."""
    ready = {"frame": " " + tip["before"] if tip.get("before") else ""}
    return tuple(  # type: ignore[return-value]
        tip[field] + ready.get(field, "") + tip.get(f"{field}_end", episode.get(f"{field}_end", "")) if tip.get(field) else "" for field in ("frame", "prompt")
    )


def replayed(tips: list[dict[str, Any]]) -> dict[str, float]:
    """Seconds of each passage that show footage the film has shown already. A punch-in on the same moment counts: the movement repeats."""
    shown: dict[str, list[tuple[float, float]]] = {}
    again: Counter[str] = Counter()
    for tip in tips:
        for clip, begin, end, *_ in tip.get("shots", []):
            before = shown.setdefault(clip, [])
            again[tip["id"]] += max((min(end, b) - max(begin, a) for a, b in before), default=0) if before else 0
            before.append((begin, end))
    return {name: seconds for name, seconds in again.items() if seconds > 0.3}


def create(project_id: str, country: str, topic: str = "") -> Path:
    """An empty episode with the channel's settings. Every TODO has to be written before filming."""
    path = CONFIG.workspace_root / project_id / "tips.json"
    if not (parts := NAME.fullmatch(project_id)):
        raise ValueError(NAME_RULE)
    if taken := [name for name, number in _of_country(parts[1]).items() if number == int(parts[2]) and name != project_id]:
        raise FileExistsError(f"số tập này đã dùng cho {taken[0]}")
    if path.exists():
        raise FileExistsError(f"đã có {path}")
    country = _series(country)[1]
    look = json.loads(LOOK.read_text(encoding="utf-8").replace("{country}", country).replace("{project_id}", project_id))
    path.parent.mkdir(parents=True, exist_ok=True)
    roles = [(name, kind, role, "TODO: chapter title" if name == "hook" else "") for name, kind, role in _OPENING]
    for chapter in _CHAPTERS:
        title = "TODO: chapter title"
        roles += [(f"{chapter}_{n}", kind, f"[idea, not an order] {beat}", title if n == 1 else "") for n, (kind, beat) in enumerate(_BEATS, 1)]
    roles.append(("bye", "do", "one thing worth doing, said through the story; one question for the comments; the next video", ""))
    episode = {
        "title": "TODO: an offer to the viewer about their own life, not a fact about a country; no name of a town or province",
        "country": country,
        "topic": topic or "TODO: the topic of this video in the country's series",
        "shape": f"TODO: chọn một kiểu kể: {'; '.join(f'{k} ({v})' for k, v in SHAPES.items())}",
        "era": "TODO: phim diễn ra năm nào; tập mẹo vặt thì ghi năm nay, ví dụ: năm 2026, đời sống hiện đại; chỉ tập kể lịch sử mới ghi thời xưa",
        **_PROMISE,
        "angles": ["TODO: chuyện 1, vì sao chọn hay bỏ", "TODO: chuyện 2, vì sao chọn hay bỏ", "TODO: chuyện 3, vì sao chọn hay bỏ"],
        "voice": "chatterbox:default",
        "emotion": 0.5,
        "pace": 1.5,
        "clip_sound": False,
        **{key: look[key] for key in ("cast", "host", "frame_end", "prompt_end", "globe_share", "globe_gap")},
        "spelling": {},
        "sources": [],
        "tips": [
            {
                "id": name,
                **({"chapter": chapter, "keeps": "TODO: câu hỏi nào khiến người xem phải coi tiếp chương sau"} if chapter else {}),
                "kind": kind,
                "gain": "TODO: người xem được gì sau đoạn này",
                "narration": role if role == GREETING else f"TODO: {role}",
                "narration_vi": "TODO",
                "place": "TODO: bối cảnh của đoạn này, vài chữ",
                "shows": "TODO: tắt tiếng đi, người xem nhìn hình này hiểu được điều gì; đoạn có nhiều clip (takes) thì mỗi clip một shows và một on",
                "frame": look["frame"],
                "before": "",
                "seconds": 6,
                "prompt": "TODO: one action from start to finish, by the globe or by a person: where it begins, what changes, how it ends; then it is over.",
                "pause": 0.12,
            }
            for name, kind, role, chapter in roles
        ],
    }
    path.write_text(json.dumps(episode, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def _shape(episode: dict[str, Any]) -> str:
    said = str(episode.get("shape", "")).strip().lower()
    return next((name for name in SHAPES if said.startswith(name)), "")


def _episode_before(folder: Path) -> dict[str, Any]:
    """The episode just before this one in the same country."""
    if not (parts := NAME.fullmatch(folder.name)):
        return {}
    before = next((name for name, number in _of_country(parts[1]).items() if number == int(parts[2]) - 1), "")
    return json.loads((folder.with_name(before) / "tips.json").read_text(encoding="utf-8")) if before else {}


def check(folder: Path, episode: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(errors that stop the film, advice). The rules come from what the channel's owner asked for."""
    errors, advice = [], []
    tips = episode.get("tips", [])
    if not (parts := NAME.fullmatch(folder.name)):
        errors.append(NAME_RULE)
    elif twins := [name for name, number in _of_country(parts[1]).items() if number == int(parts[2]) and name != folder.name]:
        errors.append(f"trùng số tập với {', '.join(twins)}")
    if "TODO" in json.dumps(episode):
        errors.append("còn chỗ ghi TODO chưa viết")
    ids = [t["id"] for t in tips]
    if len(set(ids)) != len(ids):
        errors.append("có hai đoạn trùng id")
    # A solemn story may bring the viewer in with its own words, as long as they name the channel.
    greeting = str(episode.get("greeting") or GREETING)
    if tips and not any(greeting in t["narration"] for t in tips[: 5 if greeting != GREETING else 3]):
        errors.append(f"thiếu lời chào của kênh ở đầu phim, đọc nguyên văn: {greeting}")
    if "Pip Meets the World" not in greeting:
        errors.append("lời chào riêng của tập (greeting) phải có tên kênh Pip Meets the World")
    if absent := [field for field in _PROMISE if not str(episode.get(field, "")).strip()]:
        errors.append(f"chưa trả lời {', '.join(absent)}: nếp sống nào, vì sao người xem muốn được như vậy, người khác đã kể gì, mình kể gì mới, làm theo được gì trong tuần")
    if len({str(a).strip() for a in episode.get("angles", [])} - {""}) < 3:
        errors.append("chưa so ít nhất 3 câu chuyện có thật (angles) rồi mới chọn; ý nghĩ ra đầu tiên thường là ý ai cũng nghĩ ra")
    if loose := [t["chapter"] for t in tips if t.get("chapter") and not str(t.get("keeps", "")).strip()]:
        errors.append(f"chương chưa có câu hỏi giữ người xem (keeps): {', '.join(loose)}")
    shape = _shape(episode)
    if not shape:
        errors.append(f"chưa chọn kiểu kể (shape), ghi bắt đầu bằng một trong: {', '.join(SHAPES)}")
    elif shape == _shape(_episode_before(folder)):
        errors.append(f"tập trước cũng kể theo kiểu '{shape}'; đổi kiểu khác để các tập không giống nhau")
    if len(preachy := [t["id"] for t in tips if _PREACHY.search(t["narration"])]) > 1:
        errors.append(f"nghe như giảng bài, để bài học nằm trong chuyện, đừng thông báo: {', '.join(preachy)}")
    if numbered := [t["chapter"] for t in tips if _NUMBERED.search(t.get("chapter", ""))]:
        errors.append(f"tên chương đánh số như danh sách: {', '.join(numbered)}")
    if _LISTED.search(episode.get("title", "")):
        errors.append("tên phim kiểu danh sách; gọi đúng một rắc rối người xem gặp ở nhà")
    kinds = Counter(t.get("kind", "") for t in tips)
    if strange := [t["id"] for t in tips if t.get("kind", "") not in KINDS]:
        errors.append(f"{', '.join(strange)}: chưa ghi kind (đoạn nói về gì): {', '.join(KINDS)}")
    elif tips:
        life, lesson = (kinds["life"] + kinds["do"]) / len(tips), (kinds["past"] + kinds["science"]) / len(tips)
        if life < LEAST_LIFE:
            errors.append(f"lạc đề: mới {life:.0%} số đoạn nói về nếp sống và việc làm theo, cần ít nhất {LEAST_LIFE:.0%}")
        if lesson > MOST_LESSON:
            errors.append(f"lạc đề: {lesson:.0%} số đoạn là lịch sử và khoa học, tối đa {MOST_LESSON:.0%}")
    worn = [t["id"] for t in tips if WORN.search(t["narration"])]
    if WORN.search(f"{episode.get('title', '')} {episode.get('fresh', '')}") or any(name in worn for name in ids[:3]) or len(worn) > 3:
        errors.append(f"kênh nào cũng kể rồi (ikigai, hara hachi bu, kintsugi...): không lấy làm tên phim, mở đầu hay ý chính. {', '.join(worn)}")
    begins = [n for n, t in enumerate(tips) if t.get("chapter")]
    for first, after in zip(begins, [*begins, len(tips)][1:], strict=True):
        if not any(t.get("kind") == "life" for t in tips[first:after]):
            errors.append(f"lạc đề: chương '{tips[first]['chapter']}' không có đoạn nào về nếp sống")
    if len(episode.get("sources", [])) < 3:
        errors.append("cần ít nhất 3 nguồn (sources) cho những điều kể trong tập")
    music = channel_music(episode)
    if music:
        if not (CONFIG.workspace_root / music.get("file", "?")).is_file():
            errors.append(f"không thấy file nhạc {music.get('file')}")
        if not music.get("credit"):
            errors.append("nhạc phải có dòng ghi công và giấy phép (credit)")
    spoken = " ".join(t["narration"] for t in tips)
    for word in episode.get("sounds", {}):
        if not re.search(rf"\b{re.escape(word)}\b", spoken, re.IGNORECASE):
            advice.append(f"sounds có '{word}' nhưng lời kể không có từ này")
    count, (least, most) = len(spoken.split()), MINUTES
    if not least * PER_MINUTE <= count <= most * PER_MINUTE:
        advice.append(
            f"lời kể {count} từ, khoảng {count / PER_MINUTE:.1f} phút; video của kênh dài {least}-{most} phút, tức"
            f" {least * PER_MINUTE}-{most * PER_MINUTE} từ. Thiếu thì thêm chuyện thật, đừng kéo dài câu"
        )
    chapters = [n for n, t in enumerate(tips) if t.get("chapter")]
    if tips and (not 5 <= len(chapters) <= 12 or chapters[0] != 0):
        advice.append(f"có {len(chapters)} chương (chapter); nên 5-12 chương, chương đầu ở đoạn đầu tiên")
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", spoken) if s]
    if len(sentences) > 20 and count / len(sentences) < SHORTEST_AVERAGE:
        advice.append(f"câu nào cũng cụt (trung bình {count / len(sentences):.1f} từ), nghe như máy; nối lại thành câu người ta hay nói, xen câu dài với câu ngắn")
    said = Counter(s.lower() for s in re.split(r"(?<=[.!?])\s+", spoken) if len(s.split()) >= 5)
    if again := [s for s, times in said.items() if times > 1]:
        advice.append(f"câu bị lặp lại: {'; '.join(again[:5])}")
    if 3 <= len(episode.get("sources", [])) < 8:
        advice.append("phim dài nên có ít nhất 8 nguồn")
    used = Counter(clip for t in tips for clip in {s[0] for s in t.get("shots", [])})
    if worn := [clip for clip, times in used.items() if times > 2]:
        advice.append(f"clip dùng ở hơn 2 đoạn, người xem sẽ thấy lặp hình: {', '.join(worn)}")
    if replay := replayed(tips):
        errors.append(f"chiếu lại đúng mấy giây đã chiếu, người xem thấy động tác lặp: {', '.join(f'{name} ({seconds:.1f} giây)' for name, seconds in replay.items())}")
    if tips and re.match(r"(hello|hi|welcome|today)\b", tips[0]["narration"], re.IGNORECASE):
        advice.append("đừng mở đầu bằng lời chào: kể một chuyện lạ có thật trước, rồi mới chào")
    known = [t["id"] for t in tips if _FACT.search(t["narration"])]
    if tips and not known:
        advice.append(
            f"lời kể còn rỗng: chỉ {len(known)}/{len(tips)} đoạn có năm, con số hay lượng cụ thể. Mỗi đoạn phải dạy được một điều:"
            " nguồn gốc, năm, tên người, hoặc vì sao nó hiệu quả"
        )
    own = episode.get("country", "")[:4].lower()
    lands = {w[:4].lower() for t in tips for w in _LANDS.findall(t["narration"])} - {own}
    if tips and len(lands) < 2:
        advice.append("chưa liên kết với nước khác: so sánh với ít nhất 2 nước, giống gì, khác gì, vì sao")
    empty = [t["id"] for t in tips if not str(t.get("gain", "")).strip() or "TODO" in str(t.get("gain", ""))]
    if empty:
        advice.append(f"{', '.join(empty)}: chưa ghi gain, tức người xem được gì sau đoạn này. Không trả lời được thì bỏ đoạn đó")
    filmed = {t["id"]: takes(t) for t in tips}
    drawn = [take for each in filmed.values() for take in each if take.get("frame")]
    clips = [take["id"] for each in filmed.values() for take in each]
    if len(set(clips)) != len(clips):
        errors.append("có hai clip trùng id")
    if drawn and not str(episode.get("era", "")).strip():
        errors.append("chưa ghi phim diễn ra năm nào (era); tập mẹo vặt là đời sống năm nay")
    elif _NOW.search(str(episode.get("era", ""))):
        aged = {t["id"]: found[0] for t in drawn if t.get("kind") != "past" and (found := _AGED.search(" ".join(orders(episode, t))))}
        if aged:
            errors.append(f"phim đời nay mà tả cảnh cũ kỹ: {', '.join(f'{name} ({word})' for name, word in aged.items())}")
    if bare := [t["id"] for t in drawn if not str(t.get("place", "")).strip()]:
        advice.append(f"chưa ghi bối cảnh (place): {', '.join(bare)}")
    places = Counter(str(t.get("place", "")).strip().lower() for t in drawn)
    if rut := [f"{place} ({times} đoạn)" for place, times in places.items() if place and times > SAME_PLACE]:
        advice.append(f"ở mãi một nơi, mỗi bối cảnh nhiều nhất {SAME_PLACE} đoạn: {', '.join(rut)}")
    wrong, thin = _meaning(folder, tips)
    errors += wrong
    advice += thin
    wrong, thin = _mascot(folder, episode)
    errors += wrong
    advice += thin
    if not episode.get("topic"):
        advice.append("chưa ghi chủ đề của video (topic) trong loạt video về nước này")
    for tip in tips:
        name = tip["id"]
        if not tip.get("narration_vi"):
            errors.append(f"{name}: thiếu phụ đề tiếng Việt (narration_vi)")
        spoken_for = len(tip["narration"].split()) * 60 / PER_MINUTE
        if "takes" in tip and not tip.get("shots") and (have := sum(t.get("seconds", 15) for t in filmed[name])) < spoken_for:
            advice.append(f"{name}: các clip dài {have} giây, lời kể cần khoảng {spoken_for:.0f} giây; thêm một clip nữa")
        if len(tip["narration"].split()) > LONGEST and not tip.get("shots"):
            advice.append(f"{name}: {len(tip['narration'].split())} từ, quá dài cho một clip 15 giây; chia đôi (tối đa {LONGEST} từ)")
        for take in filmed[name]:
            name, (frame, prompt) = take["id"], orders(episode, take)
            for field, text in (("frame", frame), ("prompt", prompt)):
                if len(text) > MAX_CAPTION:
                    errors.append(f"{name}: {field} dài {len(text)} ký tự (tính cả {field}_end), tối đa {MAX_CAPTION}")
            if take.get("seconds", 15) not in LENGTHS:
                errors.append(f"{name}: bot chỉ quay {', '.join(map(str, LENGTHS))} giây")
            if len(_BEATS_IN_CLIP.findall(take["prompt"])) > 1:
                errors.append(f"{name}: một clip chỉ một hành động, từ A tới B; chia các mốc giây thành nhiều clip ngắn (takes)")
            if again := _AGAIN.search(take["prompt"]):
                errors.append(f"{name}: tả động tác lặp ('{again[0]}'); viết một việc đi từ đầu tới cuối rồi thôi")
            if (hand := _HANDLES.search(take["prompt"])) and not take.get("before"):
                errors.append(f"{name}: '{hand[0]}' mà chưa ghi before: ảnh khung đầu phải bày sẵn gì để việc đó làm được ngoài đời")
            if _KEY_TURN.search(take["prompt"]) and (_KEY_MOVE.search(take["prompt"]) or not _KEY_IN.search(frame)):
                errors.append(f"{name}: xoay chìa thì frame phải ghi chìa đã cắm hẳn trong ổ (key already fully inside the lock), clip chỉ xoay, không cắm hay rút")
            if "frame" not in take:
                errors.append(f"{name}: thiếu frame (ảnh khung đầu giữ nhân vật giống nhau)")
            if ONE_SHOT not in prompt:
                advice.append(f'{name}: prompt nên có "{ONE_SHOT}", nếu không bot hay chuyển cảnh mờ, nhìn ra AI')
            if _DANGER.search(frame + prompt) and not _SAFE.search(frame + prompt):
                advice.append(f"{name}: có tàu, xe hay chỗ cao; ghi rõ người đứng ở đâu cho an toàn (safe), không ai ở trên đường ray hay sát mép cửa")
            if SILENT not in prompt:
                advice.append(f'{name}: prompt nên có "{SILENT}"')
        name = tip["id"]
        for clip, begin, end, *_ in tip.get("shots", []):
            real = clip.startswith("real:")
            if (real or clip not in clips) and not footage(folder, clip).is_file():
                errors.append(f"{name}: shots dùng clip '{clip}' không có")
            if not 0 <= begin < end or (end > 15.1 and not real):
                errors.append(f"{name}: đoạn {clip} {begin}-{end} giây không hợp lệ")
            elif end - begin > (6.5 if real else 4.5):
                advice.append(f"{name}: đoạn {clip} {begin}-{end} giữ một góc quá lâu, nên 2-4 giây")
        if not filmed[name] and not tip.get("shots") and not (folder / "clips" / f"{name}.mp4").is_file():
            errors.append(f"{name}: không có hình: cần prompt và frame, hoặc shots")
    return errors, advice


def _meaning(folder: Path, tips: list[dict[str, Any]]) -> tuple[list[str], list[str]]:
    """(errors, advice) about pictures that say nothing, or say it at the wrong words."""
    wrong, thin = [], []
    mute, homeless, blank = [], [], []
    for tip in tips:
        mine = [t for t in takes(tip) if t.get("frame")]
        mute += [t["id"] for t in mine if len(str(t.get("shows", "")).split()) < 4]
        told = [" ".join(str(t.get("shows", "")).lower().split()) for t in mine]
        if twins := [t["id"] for t, said in zip(mine, told, strict=True) if said and told.count(said) > 1]:
            wrong.append(f"{', '.join(twins)}: cùng một ý (shows); hình sau phải cho người xem thêm một điều mới, không thì bỏ")
        blank += [f"{t['id']} ({found[0]})" for t in mine if (found := _BLANK.search(t["frame"])) and not _DRAWN.search(t["frame"])]
        if len(mine) < 2:
            continue
        if bare := [t["id"] for t in mine if not str(t.get("on", "")).strip()]:
            homeless += bare
            continue
        starts = first_words(tip["narration"], [t["on"] for t in mine])
        if None in starts:
            lost = [f"{t['id']} '{t['on']}'" for t, start in zip(mine, starts, strict=True) if start is None]
            wrong.append(f"{', '.join(lost)}: on phải chép đúng chữ trong lời kể, và các clip xếp theo thứ tự lời đọc")
            continue
        if starts[0] != 0:
            wrong.append(f"{mine[0]['id']}: clip đầu phải bắt đầu ở chữ đầu tiên của đoạn; mấy chữ trước '{mine[0]['on']}' chưa có hình")
        for take, begin, end in zip(mine, starts, [*starts[1:], len(tip["narration"].split())], strict=True):  # type: ignore[misc]
            due, has = (end - begin) * 60 / PER_MINUTE, take.get("seconds", 15)
            if due > has * SLOWEST + 0.5:
                thin.append(f"{take['id']}: phải đứng khoảng {due:.0f} giây mà clip chỉ {has} giây; thêm một hình cho nửa sau câu")
            elif due < 1.2:
                thin.append(f"{take['id']}: chỉ hiện khoảng {due:.1f} giây, chưa kịp nhìn; cho nó thêm chữ hoặc bỏ")
    if mute:
        wrong.append(f"{len(mute)} hình chưa ghi shows (tắt tiếng đi, người xem nhìn hình hiểu được gì): {', '.join(mute[:12])}{'...' if len(mute) > 12 else ''}")
    if homeless:
        wrong.append(f"{len(homeless)} hình chưa ghi on (chép mấy chữ trong lời kể mà hình này đi cùng): {', '.join(homeless[:12])}{'...' if len(homeless) > 12 else ''}")
    if blank:
        wrong.append(
            f"giấy trắng, màn hình trắng, người xem không hiểu là gì: {', '.join(blank[:12])}{'...' if len(blank) > 12 else ''}."
            " Vẽ hình nhỏ lên đó (ly cà phê, ngôi nhà, dấu gạch, dấu tick) hoặc quay thứ khác"
        )
    return ([], wrong + thin) if folder.name in BEFORE_SHOWS else (wrong, thin)


def _with_globe(take: dict[str, Any]) -> bool:
    return bool(_GLOBE.search(take["frame"])) and not _NO_GLOBE.search(take["frame"])


def _on_screen(tip: dict[str, Any]) -> list[tuple[dict[str, Any], float]]:
    """The passage's described clips and about how many seconds each will be seen: until the words of the next one are said."""
    mine = [t for t in takes(tip) if t.get("frame") not in (None, "", "later")]
    starts = first_words(tip["narration"], [t["on"] for t in mine]) if len(mine) > 1 and all(t.get("on") for t in mine) else [None]
    if len(mine) == 1:
        starts = [0]
    if None in starts:
        return [(t, float(t.get("seconds", 15))) for t in mine]
    ends = [*starts[1:], len(tip["narration"].split())]
    return [(t, (end - begin) * 60 / PER_MINUTE) for t, begin, end in zip(mine, starts, ends, strict=True)]  # type: ignore[operator]


def _mascot(folder: Path, episode: dict[str, Any]) -> tuple[list[str], list[str]]:
    """(errors, advice) when the mascot is seldom seen, long away, or stands about with nothing to do. "globe_share": 0 turns this off."""
    usual = json.loads(LOOK.read_text(encoding="utf-8"))
    share, longest = (episode.get(name, usual.get(name, 0)) for name in ("globe_share", "globe_gap"))
    if not share:
        return [], []
    wrong, thin, chapters, idle, met, away = [], [], [], [], 0, 0.0
    for tip in episode.get("tips", []):
        if tip.get("chapter") or not chapters:
            chapters.append([tip.get("chapter", ""), 0.0, 0.0])
        seen = _on_screen(tip)
        if not seen:
            away = 0.0  # not described yet, or made of real film
        for take, seconds in seen:
            here = _with_globe(take)
            chapters[-1][1] += seconds
            chapters[-1][2] += seconds * here
            met += here
            if here and not _GLOBE.search(take["prompt"]):
                idle.append(take["id"])
            if away <= longest < away + seconds and not here:
                wrong.append(f"{take['id']}: Pip vắng mặt hơn {longest} giây liền; cho Pip vào một hình trước đó")
            away = 0.0 if here else away + seconds
    if few := [f"'{name}' {pip / total:.0%}" for name, total, pip in chapters if total and pip / total < share]:
        wrong.append(f"linh vật quá ít, chương nào cũng phải có Pip ít nhất {share:.0%} thời lượng: {', '.join(few)}")
    if idle:
        # Watching a person at work is fine now and then; a guide who only ever stands there is a decoration.
        (wrong if len(idle) > met / 3 else thin).append(f"Pip đứng làm cảnh ở {len(idle)}/{met} hình của mình, cho Pip một việc trong prompt: {', '.join(idle)}")
    return ([], wrong + thin) if folder.name in BEFORE_SHOWS else (wrong, thin)


def _save(rows: list[np.ndarray], output: Path) -> Path:
    output.parent.mkdir(exist_ok=True)
    cv2.imencode(".jpg", np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 88])[1].tofile(output)
    return output


def _grid(pictures: list[np.ndarray], labels: list[str], columns: int, output: Path) -> Path:
    cells = [p.copy() for p in pictures]
    for cell, label in zip(cells, labels, strict=True):
        for colour, thick in (((0, 0, 0), 5), ((255, 255, 255), 2)):
            cv2.putText(cell, label, (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, colour, thick, cv2.LINE_AA)
    cells += [np.zeros_like(cells[0])] * (-len(cells) % columns)
    return _save([np.hstack(cells[n : n + columns]) for n in range(0, len(cells), columns)], output)


def _pages(pictures: list[np.ndarray], labels: list[str], columns: int, each: int, review: Path, name: str) -> list[Path]:
    """Many pictures on several sheets, so that they stay big enough to see mistakes in."""
    for old in review.glob(f"{name}_[0-9]*.jpg"):
        old.unlink()
    return [
        _grid(pictures[n : n + each], labels[n : n + each], columns, review / f"{name}_{n // each + 1:02d}.jpg")
        for n in range(0, len(pictures), each)
    ]


def _at(video: Path, second: float) -> np.ndarray:
    raw = subprocess.run(
        [CONFIG.ffmpeg_bin, "-loglevel", "error", "-ss", f"{second:.2f}", "-i", str(video), "-frames:v", "1", "-vf", "scale=384:216", "-pix_fmt", "bgr24", "-f", "rawvideo", "-"],
        check=True, capture_output=True, timeout=120,
    ).stdout  # fmt: skip
    return np.frombuffer(raw, np.uint8).reshape(216, 384, 3) if raw else np.zeros((216, 384, 3), np.uint8)


def _moments(video: Path, every: float) -> list[np.ndarray]:
    raw = subprocess.run(
        [CONFIG.ffmpeg_bin, "-loglevel", "error", "-i", str(video), "-vf", f"fps={1 / every}:start_time=0:round=down,scale=384:216", "-pix_fmt", "bgr24", "-f", "rawvideo", "-"],
        check=True, capture_output=True, timeout=900,
    ).stdout  # fmt: skip
    return list(np.frombuffer(raw, np.uint8).reshape(-1, 216, 384, 3))


def _captioned(pictures: list[np.ndarray], notes: list[list[tuple[str, str]]], columns: int, each: int, review: Path, name: str) -> list[Path]:
    """Sheets where every picture stands over what it has to be judged by: (colour, line) in the owner's language."""
    if not pictures:
        return []
    high, wide = pictures[0].shape[:2]
    try:
        font = ImageFont.truetype("arial.ttf", round(wide / 24))
    except OSError:
        font = ImageFont.load_default()
    step, room = round(wide / 19), max(1, int((wide - 12) / font.getlength("n")))
    cells = []
    for picture, lines in zip(pictures, notes, strict=True):
        rows = [(colour, part) for colour, line in lines for part in textwrap.wrap(line, room)][:7]
        cell = Image.new("RGB", (wide, high + step * 7 + 8), "white")
        cell.paste(Image.fromarray(picture[..., ::-1]))
        pen = ImageDraw.Draw(cell)
        for n, (colour, part) in enumerate(rows):
            pen.text((6, high + 4 + n * step), part, fill=colour, font=font)
        cells.append(np.array(cell)[..., ::-1])
    return _pages(cells, [""] * len(cells), columns, each, review, name)


def sheets(folder: Path, project_id: str, shown: list[tuple[str, float, str, str]] | None = None) -> list[Path]:
    """Pictures of everything made so far, for whoever makes the episode to look at: start frames, each clip, the finished film.

    Under each stands what it must say to a viewer (shows) and the words it goes with. `shown`: (clip, second, words, shows) of the film."""
    made, review = [], folder / "review"
    filmed = [take for t in json.loads((folder / "tips.json").read_text(encoding="utf-8"))["tips"] for take in takes(t)]
    drawn = [(take, f) for take in filmed if (f := folder / "frames" / f"{take['id']}.png").is_file()]
    if drawn:
        pictures = [cv2.resize(cv2.imdecode(np.fromfile(f, np.uint8), cv2.IMREAD_COLOR), (768, 432)) for _, f in drawn]
        notes = [
            [("black", f"{t['id']}: {t.get('on', '')}"), ("#0a5ad0", f"PHẢI HIỂU: {t.get('shows', 'chưa ghi')}"), ("#a02000", f"PHẢI THẤY: {t['before']}" if t.get("before") else "")]
            for t, _ in drawn
        ]
        made += _captioned(pictures, notes, 3, 9, review, "frames")
    for clip in sorted((folder / "clips").glob("*.mp4")):
        target = review / f"clip_{clip.stem}.jpg"
        if not target.is_file() or target.stat().st_mtime < clip.stat().st_mtime:
            pictures = _moments(clip, 0.5)
            _grid(pictures, [f"{n * 0.5:.1f}s" for n in range(len(pictures))], 6, target)
        made.append(target)
    film = folder / "exports" / f"{project_id}.mp4"
    if film.is_file() and shown:
        with ThreadPoolExecutor(8) as pool:
            pictures = list(pool.map(lambda row: _at(film, row[1]), shown))
        notes = [[("black", f"{int(at) // 60}:{at % 60:04.1f} {clip}: {words}"), ("#0a5ad0", says and f"PHẢI HIỂU: {says}")] for clip, at, words, says in shown]
        made += _captioned(pictures, notes, 5, 25, review, "film")
    return made
