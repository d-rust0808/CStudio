"""
Other places to film a shot when no Google Flow account can do it any more.

easygrok: the user's Telegram bot, on by itself after logging in once (telegram_bot.py).
Paid APIs are off because every clip costs money. To turn on or change the order, set in .env:
    VIDEO_FALLBACK=easygrok,kling,seedance
    KLING_API_KEY=...   ARK_API_KEY=...  only the ones you use
    VIDEO_FALLBACK_MAX_CLIPS=10          most paid clips per episode

None of them know the character voices stored in Google Flow, so the voice check may still refuse a clip.
That is why a shot gets at most two attempts.
API reference: kling.ai/document-api (image-to-video) and docs.byteplus.com/docs/en/modelark.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import math
import os
import time
from pathlib import Path
from typing import Any

import httpx

from backend.db.store import Store
from backend.providers.base import JobStillRunning, ProviderBusy, ProviderError, VideoProvider
from backend.providers.telegram_bot import TelegramBotProvider

POLL_SECONDS = 10
MAX_WAIT_SECONDS = 1500
MAX_CLIPS_PER_SHOT = 2


def _data_url(image: Path) -> str:
    kind = "png" if image.suffix.lower() == ".png" else "jpeg"
    return f"data:image/{kind};base64,{base64.b64encode(image.read_bytes()).decode()}"


class KlingProvider(VideoProvider):
    name, key_name = "kling", "KLING_API_KEY"
    base_url = "https://api-singapore.klingai.com"

    async def create(self, http: httpx.AsyncClient, prompt: str, image: Path, seconds: int) -> str:
        model = os.getenv("KLING_MODEL", "kling-4.5-preview").strip()
        body = {
            "contents": [
                {"type": "prompt", "text": prompt},
                {"type": "first_frame", "url": base64.b64encode(image.read_bytes()).decode()},
            ],
            "settings": {"duration": max(3, min(seconds, 15)), "resolution": "1080p"},
        }
        answer = await self.request(http, "POST", f"/image-to-video/{model}", json=body)
        task_id = (answer.get("data") or {}).get("id")
        if not task_id:
            raise ProviderError(f"kling không nhận việc: {answer.get('message')}")
        return str(task_id)

    async def poll(self, http: httpx.AsyncClient, task_id: str) -> str | None:
        answer = await self.request(http, "GET", "/tasks", params={"task_ids": task_id})
        task = next(iter(answer.get("data") or []), {})
        if task.get("status") == "failed":
            raise ProviderError(f"kling: {task.get('message') or 'không tạo được video'}")
        if task.get("status") != "succeeded":
            return None
        return next(o["url"] for o in task["outputs"] if o.get("type") == "video")


class SeedanceProvider(VideoProvider):
    """Refuses pictures it takes for real people, which can include photo-like keyframes."""

    name, key_name = "seedance", "ARK_API_KEY"
    base_url = "https://ark.ap-southeast.bytepluses.com/api/v3/contents/generations/tasks"

    async def create(self, http: httpx.AsyncClient, prompt: str, image: Path, seconds: int) -> str:
        body = {
            "model": os.getenv("SEEDANCE_MODEL", "dreamina-seedance-2-5-260628").strip(),
            "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": _data_url(image)}, "role": "first_frame"},
            ],
            "resolution": "720p",
            "ratio": "adaptive",
            "duration": max(4, min(seconds, 15)),
            "generate_audio": True,
            "watermark": False,
        }
        answer = await self.request(http, "POST", "", json=body)
        if not answer.get("id"):
            raise ProviderError("seedance không nhận việc")
        return str(answer["id"])

    async def poll(self, http: httpx.AsyncClient, task_id: str) -> str | None:
        answer = await self.request(http, "GET", f"/{task_id}")
        if answer.get("status") in ("failed", "cancelled", "expired"):
            raise ProviderError(f"seedance: {(answer.get('error') or {}).get('message') or answer['status']}")
        return answer["content"]["video_url"] if answer.get("status") == "succeeded" else None


PROVIDERS: dict[str, type[VideoProvider]] = {"easygrok": TelegramBotProvider, "kling": KlingProvider, "seedance": SeedanceProvider}
_FREE = [name for name, cls in PROVIDERS.items() if not cls.billed]


class VideoRouter:
    def __init__(self, store: Store, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._store = store
        self._transport = transport
        self._bot_chat = asyncio.Lock()  # one conversation, so one shot at a time

    @staticmethod
    def active() -> list[VideoProvider]:
        wanted = [n.strip().lower() for n in (os.getenv("VIDEO_FALLBACK") or ",".join(_FREE)).split(",")]
        return [p for n in wanted if n in PROVIDERS and (p := PROVIDERS[n]()).key]

    @staticmethod
    def max_clips() -> int:
        try:
            return max(0, int(os.getenv("VIDEO_FALLBACK_MAX_CLIPS", "10")))
        except ValueError:
            return 10

    def status(self) -> dict[str, Any]:
        order = [p.name for p in self.active()]
        return {
            "providers": [
                {"name": n, "has_key": bool(cls().key), "key_name": cls.key_name, "active": n in order}
                for n, cls in PROVIDERS.items()
            ],
            "order": order,
            "max_clips": self.max_clips(),
            "calls": self._store.calls(),
        }

    async def film(
        self, *, project_id: str, target: str, prompt: str, image: Path, seconds: float, output: Path
    ) -> str:
        """Make one clip with the first provider that can. Returns the provider's name."""
        providers = self.active()
        if not providers:
            raise ProviderError("Chưa bật nguồn dự phòng nào")
        job_key = hashlib.sha256(f"{project_id}|{target}|{prompt}".encode() + image.read_bytes()).hexdigest()
        errors = []
        async with httpx.AsyncClient(timeout=120, follow_redirects=True, transport=self._transport) as http:
            # A clip ordered before a restart is collected instead of being paid for again.
            pending = self._store.unfinished_call(job_key)
            if pending and (earlier := next((p for p in providers if p.name == pending["provider"]), None)):
                try:
                    await self._collect(http, earlier, pending["id"], pending["remote_id"], output)
                    return earlier.name
                except JobStillRunning:
                    raise
                except ProviderError as exc:
                    errors.append(str(exc))
            for provider in providers:
                if provider.billed and self._store.count_calls(project_id, skip=_FREE) >= self.max_clips():
                    raise ProviderError("; ".join([*errors, f"Đã dùng hết {self.max_clips()} clip trả phí cho tập này"]))
                others = [n for n in PROVIDERS if n != provider.name] if not provider.billed else _FREE
                if self._store.count_calls(project_id, target, skip=others) >= MAX_CLIPS_PER_SHOT:
                    errors.append(f"{target} đã thử {MAX_CLIPS_PER_SHOT} clip bằng {provider.name} mà vẫn chưa đạt")
                    continue
                if self._store.was_refused(job_key, provider.name):
                    # Sending refused content again can get the account banned.
                    errors.append(f"{provider.name} đã từ chối nội dung này, cần sửa shot trước khi gửi lại")
                    continue
                async with self._bot_chat if not provider.billed else contextlib.nullcontext():
                    if await self._order(http, provider, job_key, project_id, target, prompt, image, seconds, output, errors):
                        return provider.name
        raise ProviderError("; ".join(errors))

    # fmt: off
    async def _order(
        self, http: httpx.AsyncClient, provider: VideoProvider, job_key: str, project_id: str, target: str,
        prompt: str, image: Path, seconds: float, output: Path, errors: list[str],
    ) -> bool:
        # fmt: on
        call_id = self._store.start_call(job_key, project_id, provider.name, target)
        try:
            task_id = await provider.create(http, prompt, image, math.ceil(seconds))
        except (httpx.TransportError, ConnectionError, TimeoutError) as exc:
            # The order may have arrived. Nobody else is asked, or the clip could be paid for twice.
            self._store.update_call(call_id, status="unknown", error=repr(exc)[:300])
            raise JobStillRunning(f"{provider.name}: mất kết nối lúc đặt clip, chưa rõ bên kia đã nhận chưa") from exc
        except (ProviderError, ValueError) as exc:
            self._store.update_call(call_id, status="failed", error=str(exc)[:300])
            errors.append(str(exc))
            return False
        self._store.update_call(call_id, remote_id=task_id)
        try:
            await self._collect(http, provider, call_id, task_id, output)
            return True
        except JobStillRunning:
            raise
        except ProviderError as exc:
            errors.append(str(exc))
        return False

    async def _collect(
        self, http: httpx.AsyncClient, provider: VideoProvider, call_id: int, task_id: str, output: Path
    ) -> None:
        started = time.monotonic()
        while True:
            try:
                url = await provider.poll(http, task_id)
                if url:
                    await provider.fetch(http, url, output)
                    self._store.update_call(call_id, status="done", seconds=round(time.monotonic() - started, 1))
                    return
            except (httpx.HTTPError, ConnectionError, TimeoutError, ProviderBusy):
                pass  # ask again later
            except (KeyError, StopIteration, ValueError) as exc:
                self._store.update_call(call_id, status="failed", error=repr(exc)[:300])
                raise ProviderError(f"{provider.name}: câu trả lời không đọc được") from exc
            except ProviderError as exc:
                self._store.update_call(call_id, status="failed", error=str(exc)[:300])
                raise
            if time.monotonic() - started > MAX_WAIT_SECONDS:
                raise JobStillRunning(f"{provider.name} chưa làm xong sau {MAX_WAIT_SECONDS // 60} phút")
            await asyncio.sleep(POLL_SECONDS)