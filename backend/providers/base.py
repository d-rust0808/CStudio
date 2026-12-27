"""What every video provider has in common."""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

import httpx


class ProviderError(RuntimeError):
    """This provider did not deliver a clip."""


class ProviderBusy(ProviderError):
    """A passing server problem; asking about the same job again is safe."""


class JobStillRunning(ProviderError):
    """Accepted and probably billed, so it must not be sent again to anyone."""


class VideoProvider(ABC):
    name: str
    key_name: str
    base_url: str
    billed = True  # every clip costs money, so clips per episode are limited

    @property
    def key(self) -> str:
        return (os.getenv(self.key_name) or "").strip()

    @abstractmethod
    async def create(self, http: httpx.AsyncClient, prompt: str, image: Path, seconds: int) -> str:
        """Order one clip and return the provider's task id."""

    @abstractmethod
    async def poll(self, http: httpx.AsyncClient, task_id: str) -> str | None:
        """The video URL, or None while it is being made. Raises ProviderError when it failed."""

    async def fetch(self, http: httpx.AsyncClient, url: str, output: Path) -> None:
        video = await http.get(url)
        video.raise_for_status()
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(video.content)

    async def request(self, http: httpx.AsyncClient, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        response = await http.request(
            method, f"{self.base_url}{path}", headers={"Authorization": f"Bearer {self.key}"}, **kwargs
        )
        if response.is_error:
            kind = ProviderBusy if response.status_code == 429 or response.status_code >= 500 else ProviderError
            raise kind(f"{self.name} trả lỗi {response.status_code}: {response.text[:300]}")
        body = response.json()
        return body if isinstance(body, dict) else {}
