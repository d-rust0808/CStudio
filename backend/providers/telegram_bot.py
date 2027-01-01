"""
Films a shot through the "Easy Grok Studio" Telegram bot, using the user's own Telegram account.

The bot has no API, so this does what a person does in the chat: open "Tạo Video", send the keyframe and
the description, wait for the video and download it. Whatever does not look as expected stops the job with
a message instead of guessing.

Set up once, in a terminal, so that only the user sees the login code:
    python -m backend.providers.telegram_bot login
A second Telegram account, so that two orders run at the same time (then 3, 4...):
    python -m backend.providers.telegram_bot login 2
Show the bot's latest messages and buttons without sending anything:
    python -m backend.providers.telegram_bot inspect
Needs TELEGRAM_API_ID and TELEGRAM_API_HASH in .env (free, from my.telegram.org).
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, AsyncIterator, Callable

import cv2
import httpx

from backend.config import ENV_PATH, ROOT_DIR
from backend.providers.base import ProviderBusy, ProviderError, VideoProvider

# The session file gives access to the whole Telegram account: kept outside the folder served at /media.
PRIVATE_DIR = ROOT_DIR / ".telegram"
RESTING = ROOT_DIR / "workspace_projects" / "_kenh" / "telegram_nghi.json"  # {"nghi": [2]}: accounts the owner uses elsewhere
REPLY_SECONDS = 30.0
POLL_SECONDS = 1.5
_PENDING_SECONDS = 3600
_MAX_TEXT, _MAX_CAPTION = 4096, 1024

_CONFIG_LINE = re.compile(r"Cấu hình:\s*(.+)", re.IGNORECASE)
_EMPTY_PANEL = re.compile(r"Ảnh tham chiếu:\W*Chưa chọn.*Kịch bản:\W*Chưa nhập", re.IGNORECASE | re.DOTALL)
_START = re.compile(r"bắt đầu|xác nhận|tạo ngay|tiến hành|gửi tạo", re.IGNORECASE)
_NO_KEY = re.compile(r"mã kích hoạt|giftcode|key[^\n]{0,20}hết hạn|hết hạn sử dụng|gia hạn", re.IGNORECASE)
_CLOSED = re.compile(r"bảo trì|tạm ngưng nhận|tạm khóa|bị khóa", re.IGNORECASE)
_ANNOUNCEMENT = 400  # the bot also sends long notices to everyone; those are not about a job
_FAILED = re.compile(r"thất bại|không thành công|vi phạm|bị từ chối|không thể tạo|hết lượt|❌[^\n]*lỗi|gặp lỗi", re.IGNORECASE)
_JOB_CODE = re.compile(r"(?i:job|mã|hoàn thành)[^\w\n]{0,8}(?=[\w-]*\d)([A-Za-z0-9][\w-]{3,})")


def account_dirs() -> list[Path]:
    """The folders of the logged-in accounts we may use: the first one in .telegram, the others in .telegram/2, /3..."""
    resting = json.loads(RESTING.read_text(encoding="utf-8-sig"))["nghi"] if RESTING.is_file() else []
    others = sorted((p for p in PRIVATE_DIR.glob("*") if p.name.isdigit()), key=lambda p: int(p.name))
    return [p for n, p in ((1, PRIVATE_DIR), *((int(p.name), p) for p in others)) if n not in resting and (p / "bot.json").is_file()]


def _text(message: Any) -> str:
    return message.raw_text or ""


def _is_video(message: Any) -> bool:
    mime = getattr(getattr(message, "file", None), "mime_type", None) or ""
    return mime.startswith("video/")


def _find_button(messages: list[Any], pattern: str | re.Pattern[str]) -> tuple[Any, str] | None:
    """The newest message with a matching button, and the button's exact text."""
    for message in messages:
        for row in message.buttons or []:
            for button in row:
                if re.search(getattr(pattern, "pattern", pattern), button.text, re.IGNORECASE):
                    return message, button.text
    return None


def _job_code(messages: list[Any]) -> str:
    return next((found.group(1) for m in messages if (found := _JOB_CODE.search(_text(m)))), "")


class TelegramBotProvider(VideoProvider):
    name, key_name = "easygrok", "đăng nhập Telegram"
    billed = False  # paid by the week, not by the clip

    def __init__(self, account: Path | None = None) -> None:
        self.account = account or PRIVATE_DIR

    @property
    def key(self) -> str:
        """Ready once `login` has finished."""
        ready = (PRIVATE_DIR / "bot.json").is_file() and os.getenv("TELEGRAM_API_ID") and os.getenv("TELEGRAM_API_HASH")
        return "ready" if ready else ""

    @asynccontextmanager
    async def _chat(self) -> AsyncIterator[tuple[Any, Any]]:
        from telethon.errors import RPCError

        client = make_client(self.account)
        await client.connect()
        try:
            if not await client.is_user_authorized():
                raise ProviderError("easygrok: Telegram đã đăng xuất, cần đăng nhập lại")
            bot = await client.get_input_entity(json.loads((self.account / "bot.json").read_text(encoding="utf-8"))["id"])
            yield client, bot
        except RPCError as exc:
            kind = ProviderBusy if getattr(exc, "seconds", 0) else ProviderError
            raise kind(f"easygrok: Telegram từ chối: {exc}") from exc
        finally:
            await client.disconnect()

    # ---- ordering ---------------------------------------------------------------------------

    async def create(self, http: httpx.AsyncClient, prompt: str, image: Path, seconds: int) -> str:
        if len(prompt) > _MAX_TEXT:
            raise ProviderError(f"easygrok: mô tả shot dài {len(prompt)} ký tự, Telegram chỉ nhận {_MAX_TEXT}")
        pending = self._pending()
        if pending and not pending["code"] and time.time() - pending["at"] < _PENDING_SECONDS:
            raise ProviderError("easygrok: bot còn nợ một video chưa trả, đặt thêm sẽ lẫn video giữa các shot")
        async with self._chat() as (client, bot):
            panel = await self._open_panel(client, bot)
            if "16:9" not in self._settings(panel):
                panel = await self._choose_wide(client, bot, panel)
            if not _EMPTY_PANEL.search(_text(panel)):
                raise ProviderError("easygrok: bot đang có việc làm dở, vào Telegram bấm Hủy tác vụ rồi chạy lại")

            short = len(prompt) <= _MAX_CAPTION
            sent = await client.send_file(bot, str(image), caption=prompt if short else None)
            after = sent.id
            # From here the bot may be working on it, so it is remembered even if something goes wrong.
            self._remember(after, "")
            if not short:
                await self._wait(client, bot, after, lambda m: True)
                sent = await client.send_message(bot, prompt, parse_mode=None)
            answer = await self._wait(
                client, bot, sent.id, lambda m: bool(_find_button([m], _START) or _JOB_CODE.search(_text(m)) or self._problem(m))
            )
            if answer and (start := _find_button([answer], _START)):
                await answer.click(text=start[1])
                await self._wait(client, bot, answer.id, lambda m: bool(_JOB_CODE.search(_text(m)) or self._problem(m)))
            replies = await self._since(client, bot, after)
            if problem := next((p for m in replies if (p := self._problem(m))), ""):
                self._forget()
                raise ProviderError(f"easygrok: {problem}")
            code = _job_code(replies)
            self._remember(after, code)
            return f"{after}:{code}"

    async def _open_panel(self, client: Any, bot: Any) -> Any:
        recent = await client.get_messages(bot, limit=40)
        found = _find_button(recent, r"^\W*tạo video\W*$")
        if found is None:
            sent = await client.send_message(bot, "/start")
            await self._wait(client, bot, sent.id, lambda m: bool(m.buttons))
            found = _find_button(await client.get_messages(bot, limit=10), r"^\W*tạo video\W*$")
        if found is None:
            raise ProviderError("easygrok: không thấy nút Tạo Video, có thể bot đã đổi giao diện")
        newest = (await client.get_messages(bot, limit=1))[0].id
        await found[0].click(text=found[1])
        panel = await self._wait(client, bot, newest, lambda m: bool(_CONFIG_LINE.search(_text(m)) or self._problem(m)))
        if panel is None:
            # The bot may rewrite the message whose button was pressed instead of sending a new one.
            pressed = await client.get_messages(bot, ids=found[0].id)
            panel = pressed if pressed and _EMPTY_PANEL.search(_text(pressed)) else None
        if panel is None:
            raise ProviderError("easygrok: bot không mở bảng tạo video")
        if problem := self._problem(panel):
            raise ProviderError(f"easygrok: {problem}")
        return panel

    @staticmethod
    def _settings(panel: Any) -> str:
        found = _CONFIG_LINE.search(_text(panel))
        return found.group(1) if found else ""

    async def _choose_wide(self, client: Any, bot: Any, panel: Any) -> Any:
        """Set 16:9 through the bot's own settings, then read the panel again to be sure."""
        for wanted in (r"cấu hình", r"16:9"):
            found = _find_button(await client.get_messages(bot, limit=5), wanted)
            if found is None and wanted == r"16:9":
                ratio = _find_button(await client.get_messages(bot, limit=5), r"tỉ lệ|tỷ lệ|khung hình")
                if ratio:
                    await ratio[0].click(text=ratio[1])
                    await asyncio.sleep(POLL_SECONDS * 2)
                    found = _find_button(await client.get_messages(bot, limit=5), wanted)
            if found is None:
                break
            await found[0].click(text=found[1])
            await asyncio.sleep(POLL_SECONDS * 2)
        panel = await self._open_panel(client, bot)
        if "16:9" not in self._settings(panel):
            raise ProviderError("easygrok: bot chưa để 16:9, vào Telegram bấm Cấu Hình chọn 16:9 rồi chạy lại")
        return panel

    # ---- collecting -------------------------------------------------------------------------

    async def poll(self, http: httpx.AsyncClient, task_id: str) -> str | None:
        after, code = task_id.split(":", 1)
        async with self._chat() as (client, bot):
            replies = await self._since(client, bot, int(after))
        code = code or _job_code(replies)
        for index, message in enumerate(replies):
            # A video comes without text; the next message says "Hoàn thành · <code>".
            other = _job_code([message]) or (_is_video(message) and _job_code(replies[index + 1 : index + 2]))
            if code and other and other != code:
                continue  # belongs to another job
            if _is_video(message):
                return str(message.id)
            if (problem := self._problem(message)) and not _CLOSED.search(problem):
                self._forget()
                raise ProviderError(f"easygrok: {problem}")
        return None

    async def fetch(self, http: httpx.AsyncClient, url: str, output: Path) -> None:
        async with self._chat() as (client, bot):
            message = await client.get_messages(bot, ids=int(url))
            if message is None:
                raise ProviderError("easygrok: video đã bị xóa khỏi khung chat")
            output.parent.mkdir(parents=True, exist_ok=True)
            await client.download_media(message, file=str(output))
        self._forget()
        capture = cv2.VideoCapture(str(output))
        width, height = capture.get(cv2.CAP_PROP_FRAME_WIDTH), capture.get(cv2.CAP_PROP_FRAME_HEIGHT)
        capture.release()
        if width <= height:
            raise ProviderError(f"easygrok: video trả về {width:.0f}x{height:.0f}, không phải khung ngang")

    # ---- inside -----------------------------------------------------------------------------

    @staticmethod
    def _problem(message: Any) -> str:
        text = _text(message).strip()
        if _is_video(message) or _CONFIG_LINE.search(text):
            return ""
        if _NO_KEY.search(text):
            return "key của bot đã hết hạn, vào Telegram nhập key mới"
        if len(text) > _ANNOUNCEMENT:
            return ""
        return text[:200] if _FAILED.search(text) or _CLOSED.search(text) else ""

    @staticmethod
    async def _since(client: Any, bot: Any, after: int) -> list[Any]:
        """The bot's messages after this one, oldest first."""
        messages = await client.get_messages(bot, min_id=after, limit=100)
        return [m for m in reversed(messages) if not m.out]

    async def _wait(self, client: Any, bot: Any, after: int, fits: Callable[[Any], bool]) -> Any | None:
        deadline = time.monotonic() + REPLY_SECONDS
        while time.monotonic() < deadline:
            await asyncio.sleep(POLL_SECONDS)
            for message in await self._since(client, bot, after):
                if fits(message):
                    return message
        return None

    @staticmethod
    def _pending() -> dict[str, Any] | None:
        try:
            return json.loads((PRIVATE_DIR / "pending.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    @staticmethod
    def _remember(after: int, code: str) -> None:
        (PRIVATE_DIR / "pending.json").write_text(json.dumps({"after": after, "code": code, "at": time.time()}), encoding="utf-8")

    @staticmethod
    def _forget() -> None:
        (PRIVATE_DIR / "pending.json").unlink(missing_ok=True)


# ---- commands the user runs -------------------------------------------------------------------


def make_client(account: Path | None = None) -> Any:
    from telethon import TelegramClient

    api_id, api_hash = (os.getenv("TELEGRAM_API_ID") or "").strip(), (os.getenv("TELEGRAM_API_HASH") or "").strip()
    if not api_id.isdigit() or not api_hash:
        raise ProviderError("Thiếu TELEGRAM_API_ID hoặc TELEGRAM_API_HASH trong file .env")
    folder = account or PRIVATE_DIR
    folder.mkdir(parents=True, exist_ok=True)
    return TelegramClient(str(folder / "account"), int(api_id), api_hash)


def _ask_keys() -> None:
    """Take the two values from the clipboard into .env, so they are never shown on screen."""
    wanted = {"TELEGRAM_API_ID": ("App api_id", r"\d{4,12}"), "TELEGRAM_API_HASH": ("App api_hash", r"[0-9a-f]{32}")}
    for name, (label, shape) in wanted.items():
        while not re.fullmatch(shape, (os.getenv(name) or "").strip()):
            input(f"Bấm nút Copy cạnh {label} ở my.telegram.org/apps, rồi quay lại đây nhấn Enter: ")
            command = ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"]
            value = subprocess.run(command, capture_output=True, text=True, timeout=30).stdout.strip()
            if not re.fullmatch(shape, value):
                print(f"Thứ vừa copy không phải {label}, bấm Copy lại nhé.")
                continue
            old = ENV_PATH.read_text(encoding="utf-8") if ENV_PATH.is_file() else ""
            kept = re.sub(rf"(?m)^\s*{name}\s*=.*\n?", "", old).rstrip("\n")
            ENV_PATH.write_text(f"{kept}\n{name}={value}\n", encoding="utf-8")
            os.environ[name] = value
            print(f"Đã lưu {label}.")


def _ask_phone() -> str:
    """Accepts 03..., 84... and +84..."""
    while True:
        typed = input("Số điện thoại Telegram: ").strip()
        digits = re.sub(r"\D", "", typed)
        if digits.startswith("0") and not digits.startswith("00"):
            digits = "84" + digits[1:]
        if 9 <= len(digits) <= 15:
            return "+" + digits.removeprefix("00")
        print("Số này chưa đúng, gõ lại nhé.")


async def login(number: int = 1) -> None:
    from getpass import getpass

    folder = PRIVATE_DIR if number == 1 else PRIVATE_DIR / str(number)
    if number > 1:
        print(f"Đăng nhập tài khoản Telegram thứ {number}. Dùng số điện thoại của tài khoản MỚI, không phải tài khoản đang chạy.")

    _ask_keys()
    client = make_client(folder)
    await client.start(
        phone=_ask_phone,
        code_callback=lambda: input("Mã Telegram vừa gửi cho bạn: "),
        password=lambda: getpass("Mật khẩu xác minh 2 bước (gõ không hiện chữ): "),
    )
    try:
        bots = [d async for d in client.iter_dialogs() if getattr(d.entity, "bot", False)]
        matches = [d for d in bots if "grok" in d.name.lower()] or bots
        if not matches:
            raise ProviderError("Tài khoản này chưa chat với bot nào")
        for choice, dialog in enumerate(matches, 1):
            print(f"{choice}. {dialog.name} (@{dialog.entity.username})")
        answer = input(f"Chọn bot Easy Grok (1-{len(matches)}): ").strip()
        if not answer.isdigit() or not 1 <= int(answer) <= len(matches):
            raise ProviderError("Số không hợp lệ, hãy chạy lại")
        chosen = matches[int(answer) - 1]
        data = {"id": chosen.entity.id, "name": chosen.name}
        (folder / "bot.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        print(f"Xong. CStudio sẽ quay bằng {chosen.name}, tài khoản thứ {number}.")
    finally:
        await client.disconnect()


async def inspect() -> None:
    async with TelegramBotProvider()._chat() as (client, bot):
        for message in reversed(await client.get_messages(bot, limit=20)):
            kind = "video" if _is_video(message) else ""
            print(f"--- {message.id} {'bạn' if message.out else 'bot'} {kind}\n{_text(message)}")
            for row in message.buttons or []:
                print("   ", " | ".join(f"[{b.text}]" for b in row))


if __name__ == "__main__":
    from telethon.errors import RPCError

    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    commands = {"login": login, "inspect": inspect}
    command, extra = sys.argv[1:2], sys.argv[2:]
    numbered = command == ["login"] and len(extra) == 1 and extra[0] in "23456789"
    if not command or command[0] not in commands or (extra and not numbered):
        sys.exit("Cách dùng: python -m backend.providers.telegram_bot login|inspect, thêm tài khoản thứ hai: login 2")
    try:
        asyncio.run(login(int(extra[0])) if numbered else commands[command[0]]())
    except (ProviderError, RPCError) as error:
        sys.exit(f"Chưa được: {error}")