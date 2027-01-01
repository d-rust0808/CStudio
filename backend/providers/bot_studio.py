"""
Images and videos from the Easy Grok Studio bot.

An account can have one order running at a time, so orders queue here and each goes in as soon as the last one is
done. The bot answers an order with a code and repeats that code when the result is ready.
"""

from __future__ import annotations

import asyncio
import re
import time
from pathlib import Path
from typing import Any

from backend.providers.base import ProviderError
from backend.providers.telegram_bot import TelegramBotProvider, _find_button, _text, account_dirs

_ORDERED = re.compile(r"Đang[^\n]*·\s*([0-9a-f]{6,})", re.IGNORECASE)
_DONE = re.compile(r"Hoàn thành\s*·\s*([0-9a-f]{6,})", re.IGNORECASE)
_PANEL = {
    "image": re.compile(r"BẢNG ĐIỀU KHIỂN[^\n]*TẠO ẢNH", re.IGNORECASE),
    "video": re.compile(r"BẢNG ĐIỀU KHIỂN[^\n]*TẠO VIDEO", re.IGNORECASE),
}
_BUTTON = {"image": r"^\W*tạo ảnh\W*$", "video": r"^\W*tạo video\W*$"}
MAX_CAPTION = 1024
MAX_REFERENCES = 14
# The first Omni clip took 28 minutes (31/12/2026); giving up earlier orders the same clip twice.
WAIT_SECONDS = 2700
# The lengths a film may ask for. An action filmed for longer than it takes is repeated to fill the time.
LENGTHS = (3, 4, 5, 6, 8, 10, 12, 15)
# Since 31/12/2026 (Google Omni 1.2 Flash) the bot no longer sells 4 seconds: the next length up is filmed and cut short.
INSTEAD = {4: 5}


class Refused(ProviderError):
    """The bot turned the order down; the same text and pictures must not be sent again."""


# The bot sometimes answers a minute late. Giving up earlier loses an order it has already taken, and it then refuses the next one.
PATIENCE = 120


def _ordered(text: str, prompt: str) -> str | None:
    """The code of the order just sent. A slow bot can skip "Đang..." and answer with the finished file, which quotes the prompt."""
    if found := _ORDERED.search(text):
        return found[1]
    found = _DONE.search(text)
    return found[1] if found and " ".join(prompt.split())[:40] in " ".join(text.split()) else None


class BotStudio:
    """Use as `async with BotStudio() as studio`, then call `make` as often as needed, also concurrently."""

    def __init__(self, notify: Any = print, account: Path | None = None) -> None:
        self._notify, self._account = notify, account
        self._chat_lock = asyncio.Lock()
        self._waiting: dict[str, asyncio.Future[Any]] = {}
        self._claimed: set[int] = set()
        self._menu: dict[str, tuple[int, str]] = {}

    async def __aenter__(self) -> BotStudio:
        self._connection = TelegramBotProvider(self._account)._chat()
        self._client, self._bot = await self._connection.__aenter__()
        recent = await self._client.get_messages(self._bot, limit=100)
        if any(_find_button(recent, pattern) is None for pattern in _BUTTON.values()):
            # The menu has scrolled too far up: ask for a new one.
            sent = await self._client.send_message(self._bot, "/start")
            await self._first_match(sent.id, lambda m: _find_button([m], _BUTTON["video"]), PATIENCE)
            recent = await self._client.get_messages(self._bot, limit=20)
        for kind, pattern in _BUTTON.items():
            if (found := _find_button(recent, pattern)) is None:
                raise ProviderError("Không thấy nút tạo ảnh/video của bot, vào Telegram gõ /start rồi chạy lại")
            self._menu[kind] = (found[0].id, found[1])
        self._first = recent[0].id
        self._collector = asyncio.create_task(self._collect())
        return self

    async def __aexit__(self, *error: Any) -> None:
        self._collector.cancel()
        await self._connection.__aexit__(*error)

    async def make(self, kind: str, prompt: str, output: Path, references: list[Path] | None = None, seconds: int | None = None) -> Path:
        """Order one image or video and download it. `seconds` is the length of a video; without it the bot's own setting stays."""
        if len(prompt) > MAX_CAPTION:
            raise ProviderError(f"Mô tả dài {len(prompt)} ký tự, bot nhận tối đa {MAX_CAPTION}")
        started = time.monotonic()
        seconds = INSTEAD.get(seconds, seconds)
        async with self._chat_lock:
            code = await self._order(kind, prompt, (references or [])[:MAX_REFERENCES], seconds)
            result = self._waiting.setdefault(code, asyncio.get_running_loop().create_future())
            self._notify(f"đặt {output.name} · {code}")
            # The bot refuses a second order while one is running, so the next one waits here.
            try:
                message = await asyncio.wait_for(result, WAIT_SECONDS)
            except TimeoutError as exc:
                raise ProviderError(f"{output.name}: bot chưa trả kết quả sau {WAIT_SECONDS // 60} phút") from exc
            finally:
                self._waiting.pop(code, None)
        output.parent.mkdir(parents=True, exist_ok=True)
        partial = output.with_name(f"{output.stem}.part{output.suffix}")
        await self._client.download_media(message, file=str(partial))
        partial.replace(output)
        self._notify(f"xong {output.name} sau {time.monotonic() - started:.0f}s")
        return output

    async def _order(self, kind: str, prompt: str, references: list[Path], seconds: int | None = None) -> str:
        for attempt in range(6):
            menu_id, label = self._menu[kind]
            newest = (await self._client.get_messages(self._bot, limit=1))[0].id
            await (await self._client.get_messages(self._bot, ids=menu_id)).click(text=label)
            panel = await self._first_match(newest, lambda m: _PANEL[kind].search(_text(m)), PATIENCE)
            if panel is None:
                raise ProviderError("Bot không mở bảng điều khiển")
            if "16:9" not in _text(panel):
                raise ProviderError("Bot chưa để 16:9, vào Telegram bấm Cấu Hình chọn 16:9")
            if kind == "video" and seconds and not re.search(rf"·\s*{seconds}s\b", _text(panel)):
                await self._choose_length(panel.id, seconds)
            if references:
                files = [str(p) for p in references]
                sent = await self._client.send_file(self._bot, files if len(files) > 1 else files[0], caption=prompt)
                sent_id = max(m.id for m in sent) if isinstance(sent, list) else sent.id
            else:
                sent_id = (await self._client.send_message(self._bot, prompt, parse_mode=None)).id
            known = set(self._waiting)
            answer = await self._first_match(
                sent_id, lambda m: (c := _ordered(_text(m), prompt)) is None and self._is_notice(m) or c and c not in known, PATIENCE
            )
            if answer is None:
                raise ProviderError("Bot không xác nhận đơn")
            if code := _ordered(_text(answer), prompt):
                self._first = newest  # one order at a time: its result comes after this
                return code
            text = _text(answer)
            self._notify(f"bot trả lời: {text[:200]}")
            # "Không tạo được" is an answer to this very order: sending it again would break the channel's no-resend rule.
            if re.search(r"vi phạm|chính sách|nhạy cảm|không tạo được", text, re.IGNORECASE):
                raise Refused(text[:200])
            await asyncio.sleep(10 * (attempt + 1))  # an order from outside this run is still being made
        raise ProviderError("Bot đang bận, không nhận thêm đơn")

    async def _choose_length(self, panel_id: int, seconds: int) -> None:
        """Press the panel's own buttons. The bot rewrites the panel in place, so the same message is read again after each one."""
        if seconds not in LENGTHS:
            raise ProviderError(f"bot chỉ quay {', '.join(map(str, LENGTHS))} giây, không có {seconds} giây")
        steps = (("cấu hình", r"Thời lượng"), (rf"^\W*{seconds}s\W*$", rf"Thời lượng:\s*{seconds}s"), (r"^\W*xong", rf"·\s*{seconds}s\b"))
        for button, shown in steps:
            message = await self._client.get_messages(self._bot, ids=panel_id)
            if (found := _find_button([message], button)) is None:
                raise ProviderError("Không thấy nút chọn thời lượng của bot")
            await message.click(text=found[1])
            deadline = time.monotonic() + PATIENCE
            while not re.search(shown, _text(await self._client.get_messages(self._bot, ids=panel_id)), re.IGNORECASE):
                if time.monotonic() > deadline:
                    raise ProviderError(f"Bot chưa nhận thời lượng {seconds} giây")
                await asyncio.sleep(0.7)

    @staticmethod
    def _is_notice(message: Any) -> bool:
        """An answer that is neither a result, a panel nor the progress of the order just sent."""
        text = _text(message)
        return bool(text) and not _DONE.search(text) and "đang nhận" not in text.lower() and "BẢNG ĐIỀU KHIỂN" not in text.upper()

    async def _first_match(self, after: int, fits: Any, seconds: float) -> Any | None:
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            messages = await self._client.get_messages(self._bot, min_id=after, limit=60)
            for message in reversed(messages):
                if not message.out and fits(message):
                    return message
            await asyncio.sleep(0.7)
        return None

    async def _collect(self) -> None:
        """Hand every finished file to the order with its code."""
        while True:
            await asyncio.sleep(2)
            if not self._waiting:
                continue
            try:
                messages = [m for m in await self._client.get_messages(self._bot, min_id=self._first, limit=200) if not m.out]
            except Exception:  # Telegram drops out now and then; without this loop no result is ever seen
                continue
            by_id = {m.id: m for m in messages}
            for message in messages:
                text = _text(message)
                code = next((c for c in self._waiting if c in text), None)
                if code is None or self._waiting[code].done():
                    continue
                if _DONE.search(text):
                    # The file is the message right before "Hoàn thành". Anything else could be another order's.
                    media = by_id.get(message.id - 1)
                    if media is None or media.file is None or media.id in self._claimed:
                        self._waiting[code].set_exception(ProviderError(f"Không ghép chắc được file của đơn {code}"))
                        continue
                    self._claimed.add(media.id)
                    self._waiting[code].set_result(media)
                elif not re.search(r"Đang|hàng|⏳|running|queued|pending", text, re.IGNORECASE):  # progress is not a refusal
                    self._waiting[code].set_exception(Refused(text[:200]))


class BotStudios:
    """Every logged-in account at once, used like BotStudio. Each order goes to the account that is free first."""

    def __init__(self, notify: Any = print) -> None:
        self._notify = notify
        self._open: list[BotStudio] = []
        self._failures: dict[int, int] = {}

    async def __aenter__(self) -> BotStudios:
        self._free: asyncio.Queue[tuple[int, BotStudio]] = asyncio.Queue()
        seen, problem = set(), None
        for number, account in enumerate(account_dirs() or [None], 1):
            try:
                studio = await BotStudio(self._say(number), account).__aenter__()
            except Exception as exc:  # one account logged out or out of time must not stop the others
                problem = exc
                self._notify(f"tài khoản {number} không dùng được: {str(exc) or type(exc).__name__}")
                continue
            self._open.append(studio)
            owner = ((await studio._client.get_me()).id, getattr(studio._bot, "user_id", studio._bot))
            if owner in seen:
                self._notify(f"tài khoản {number} trùng với tài khoản trước, bỏ qua")
                continue
            seen.add(owner)
            self._free.put_nowait((number, studio))
        self._lanes = len(seen)
        if not seen:
            raise problem or ProviderError("Chưa đăng nhập tài khoản Telegram nào")
        self._notify(f"quay {self._lanes} luồng")
        return self

    async def __aexit__(self, *error: Any) -> None:
        await asyncio.gather(*(studio.__aexit__(*error) for studio in self._open), return_exceptions=True)

    def _say(self, number: int) -> Any:
        return lambda text: self._notify(f"[{number}] {text}")

    async def make(self, kind: str, prompt: str, output: Path, references: list[Path] | None = None, seconds: int | None = None) -> Path:
        number, studio = await self._free.get()
        keep = True
        try:
            made = await studio.make(kind, prompt, output, references, seconds)
            self._failures[number] = 0
            return made
        except Refused:
            raise
        except Exception:
            # An account that keeps failing is set aside, or it would take and lose every order while the other works.
            self._failures[number] = self._failures.get(number, 0) + 1
            if self._failures[number] >= 2 and self._lanes > 1:
                keep, self._lanes = False, self._lanes - 1
                self._notify(f"tài khoản {number} lỗi 2 lần liền, tạm nghỉ; còn {self._lanes} luồng")
            raise
        finally:
            if keep:
                self._free.put_nowait((number, studio))
