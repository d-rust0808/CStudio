from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import os
import re
import subprocess
import time
from typing import Any, AsyncIterator
import urllib.request
import httpx

from backend.config import CONFIG


@dataclass
class GPMProfileLease:
    profile_id: str
    profile_name: str
    remote_debugging_address: str
    websocket_debugging_url: str
    started_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class GPMProfilePool:
    """
    Bounded Worker Pool for GPMLogin anti-detect browser profiles (port 9495 /api/v1).
    Auto-discovers already-running GPM Chromium CDP ports (`--remote-debugging-port`)
    and starts profiles via `/api/v1/profiles/{id}/start` if not yet running.
    Strictly enforces concurrency limits (`GPM_MAX_CONCURRENT_PROFILES`) and automatic rotation.
    """

    _BLOCKED_PROFILE_IDS: frozenset[str] = frozenset({
        "aaeb7a6a-e326-4540-885e-33faf8393ff7",  # d.rust0808 - 1 (exhausted - permanently excluded)
        "423e9f65-146e-4844-96d9-7048937fa0c5",  # d.rust0808 - 2 (exhausted - permanently excluded)
        "7db55e1b-acae-49dc-8dae-53e042535c3d",  # @DRust38070 (permanently excluded)
        "928ebec7-4d54-4bfb-b389-3d7a2d0b93d3",  # Veo3 Anh Hoang - 1 (exhausted - permanently excluded)
        "07c08e12-a9fd-43c2-9da7-93055146d4e7",  # Veo3 Anh Hoang - 2 (exhausted - permanently excluded)
    })
    _ALLOWED_NAME_TOKENS: tuple[str, ...] = (
        "anh hung",
        "anh hùng",
        "cdudu.con",
        "cdudu",
        "lehongduc.0808",
        "lehongduc",
    )
    _BLOCKED_NAME_TOKENS: tuple[str, ...] = (
        "drust",
        "rust",
        "anh hoang",
        "anh hoàng",
        "a hoang",
        "a hoàng",
        "hoang",
        "hoàng",
        "facebook",
        "tiktok",
        "esim",
        "lark",
        "youtobe",
        "youtube",
    )

    def __init__(self, api_url: str | None = None, max_workers: int | None = None) -> None:
        self.api_url = (api_url or CONFIG.gpmlogin_api_url).rstrip("/")
        self.max_workers = max_workers or CONFIG.gpm_max_concurrent_profiles
        self._semaphore = asyncio.Semaphore(self.max_workers)
        self._exhausted_profiles: set[str] = set(self._BLOCKED_PROFILE_IDS)
        self._dynamic_flow_profiles: list[str] = []
        self._active_leases: dict[str, GPMProfileLease] = {}
        self._lock = asyncio.Lock()
        self._cdp_map_cache: tuple[float, dict[str, int]] = (0.0, {})

    def discover_running_cdp_map_sync(self) -> dict[str, int]:
        """Discover live GPM Chromium processes with --remote-debugging-port on Windows (15s TTL cached)."""
        now = time.monotonic()
        cached_ts, cached_map = self._cdp_map_cache
        if cached_map and (now - cached_ts) < 15.0:
            alive_map: dict[str, int] = {}
            for pid_k, port_v in cached_map.items():
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{port_v}/json/version", timeout=0.4).read()
                    alive_map[pid_k] = port_v
                except Exception:
                    continue
            if alive_map:
                return alive_map

        port_by_profile: dict[str, int] = {}
        try:
            cmd = [
                "powershell",
                "-NoProfile",
                "-NonInteractive",
                "-WindowStyle",
                "Hidden",
                "-Command",
                (
                    "Get-CimInstance Win32_Process | "
                    "Where-Object { $_.Name -eq 'chrome.exe' -and $_.CommandLine -match '--remote-debugging-port=(\\d+)' -and $_.CommandLine -notmatch '--type=' } | "
                    "ForEach-Object { "
                    "$p = if ($_.CommandLine -match '--remote-debugging-port=(\\d+)') { $matches[1] } else { '' }; "
                    "$id = if ($_.CommandLine -match 'gpm-profile\\\\([a-f0-9-]+)') { $matches[1] } else { '' }; "
                    "\"$id|$p\" }"
                ),
            ]
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=6, creationflags=creationflags)
            for line in (res.stdout or "").splitlines():
                line = line.strip()
                if "|" not in line:
                    continue
                pid, port_s = line.split("|", 1)
                if pid and port_s.isdigit():
                    port = int(port_s)
                    try:
                        urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1.5).read()
                        port_by_profile[pid.lower()] = port
                    except Exception:
                        continue
        except Exception:
            pass
        if port_by_profile:
            self._cdp_map_cache = (now, dict(port_by_profile))
        return port_by_profile

    async def list_profiles(
        self,
        search: str = "",
        page: int = 1,
        page_size: int = 50,
    ) -> list[dict[str, Any]]:
        params: dict[str, Any] = {"page": page, "per_page": page_size, "page_size": page_size}
        if search:
            params["search"] = search
        for path in ("/api/v1/profiles", "/api/v3/profiles"):
            try:
                async with httpx.AsyncClient(timeout=10.0) as client:
                    resp = await client.get(f"{self.api_url}{path}", params=params)
                    if resp.status_code == 200:
                        payload = resp.json()
                        if not isinstance(payload, dict):
                            continue
                        data = payload.get("data", [])
                        if isinstance(data, dict):
                            data = data.get("data", [])
                        if isinstance(data, list) and data:
                            return data
            except Exception:
                continue
        return []

    async def start_profile(
        self,
        profile_id: str,
        window_size: str = "1280,800",
        window_scale: float = 0.85,
    ) -> GPMProfileLease:
        # 1. Check if this profile already has a live Chromium CDP port open
        running_map = await asyncio.to_thread(self.discover_running_cdp_map_sync)
        pid_low = profile_id.lower()
        if pid_low in running_map:
            port = running_map[pid_low]
            debug_addr = f"127.0.0.1:{port}"
            ws_url = await self._resolve_ws_debugger_url(debug_addr)
            lease = GPMProfileLease(
                profile_id=profile_id,
                profile_name=f"Flow-Seat-{profile_id[:8]}",
                remote_debugging_address=debug_addr,
                websocket_debugging_url=ws_url,
            )
            async with self._lock:
                self._active_leases[profile_id] = lease
            return lease

        # 2. Otherwise start via GPMLogin Local HTTP API (`/api/v1/profiles/start/{id}` is primary on v5.1+)
        params_v1 = {
            "skip_proxy_check": "true",
        }
        data: dict[str, Any] = {}
        hard_not_found = False
        async with httpx.AsyncClient(timeout=45.0) as client:
            for method, url in (
                ("GET", f"{self.api_url}/api/v1/profiles/start/{profile_id}"),
                ("POST", f"{self.api_url}/api/v1/profiles/{profile_id}/start"),
                ("GET", f"{self.api_url}/api/v1/profiles/{profile_id}/start"),
            ):
                try:
                    if method == "POST":
                        resp = await client.post(url, json={"skip_proxy_check": True})
                    else:
                        resp = await client.get(url, params=params_v1)
                    if resp.status_code == 200:
                        payload = resp.json()
                        if isinstance(payload, dict) and payload.get("success") is False:
                            msg_err = str(payload.get("message") or "")
                            if "NullReferenceException" in msg_err or "not found" in msg_err.lower():
                                hard_not_found = True
                                break
                        cand = payload.get("data") if isinstance(payload, dict) else None
                        if isinstance(cand, dict) and (cand.get("remote_debugging_port") or cand.get("remote_debugging_address")):
                            data = cand
                            break
                        if isinstance(payload, dict) and (payload.get("remote_debugging_port") or payload.get("remote_debugging_address")):
                            data = payload
                            break
                except Exception:
                    continue
        if hard_not_found:
            raise RuntimeError(f"GPMLogin profile {profile_id} does not exist in GPMLogin database (NullReferenceException).")

        port = data.get("remote_debugging_port")
        debug_addr = str(data.get("remote_debugging_address", "")).strip()
        if not debug_addr and port:
            debug_addr = f"127.0.0.1:{port}"
        if not debug_addr:
            # Re-scan running processes in case GPMLogin launched Chromium asynchronously
            await asyncio.sleep(2.5)
            self._cdp_map_cache = (0.0, {})
            running_after = await asyncio.to_thread(self.discover_running_cdp_map_sync)
            if pid_low in running_after:
                debug_addr = f"127.0.0.1:{running_after[pid_low]}"
        ws_url = str(data.get("websocket_debugging_url", "")).strip()
        if debug_addr:
            for _cdp_wait in range(12):
                resolved_ws = await self._resolve_ws_debugger_url(debug_addr)
                if resolved_ws:
                    ws_url = resolved_ws
                    break
                await asyncio.sleep(0.5)
        if not ws_url:
            # A manual GPMLogin GUI window (without --remote-debugging-port) may have swallowed the launch; close & re-start once cleanly.
            await self.stop_profile(profile_id)
            if os.name == "nt" and re.fullmatch(r"[0-9a-fA-F-]{32,36}", profile_id):
                await asyncio.to_thread(
                    subprocess.run,
                    [
                        "powershell",
                        "-NoProfile",
                        "-Command",
                        (
                            f"Get-CimInstance Win32_Process | Where-Object {{ $_.Name -eq 'chrome.exe' -and "
                            f"$_.CommandLine -like '*{profile_id}*' -and $_.CommandLine -notlike '*remote-debugging-port*' }} | "
                            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
                        ),
                    ],
                    capture_output=True,
                )
            await asyncio.sleep(1.8)
            async with httpx.AsyncClient(timeout=35.0) as client:
                try:
                    resp2 = await client.get(f"{self.api_url}/api/v1/profiles/start/{profile_id}", params=params_v1)
                    if resp2.status_code == 200:
                        cand2 = (resp2.json() or {}).get("data")
                        if isinstance(cand2, dict):
                            addr2 = str(cand2.get("remote_debugging_address") or "").strip()
                            if not addr2 and cand2.get("remote_debugging_port"):
                                addr2 = f"127.0.0.1:{cand2['remote_debugging_port']}"
                            if addr2:
                                debug_addr = addr2
                                ws_url = str(cand2.get("websocket_debugging_url") or "").strip()
                                for _cdp_wait2 in range(15):
                                    resolved_ws2 = await self._resolve_ws_debugger_url(debug_addr)
                                    if resolved_ws2:
                                        ws_url = resolved_ws2
                                        break
                                    await asyncio.sleep(0.5)
                except Exception:
                    pass

        if ws_url:
            # Allow GPMLogin's built-in proxy-auth Chrome extension ~2.5s to register onAuthRequired before first navigation
            await asyncio.sleep(2.5)
        addition_info = data.get("addition_info") if isinstance(data.get("addition_info"), dict) else {}
        prof_name = str(addition_info.get("profile_name") or data.get("name") or f"Flow-Seat-{profile_id[:8]}")
        lease = GPMProfileLease(
            profile_id=profile_id,
            profile_name=prof_name,
            remote_debugging_address=debug_addr,
            websocket_debugging_url=ws_url,
        )
        async with self._lock:
            self._active_leases[profile_id] = lease
        return lease

    async def stop_profile(self, profile_id: str) -> bool:
        if profile_id:
            async with httpx.AsyncClient(timeout=15.0) as client:
                for method, url in (
                    ("GET", f"{self.api_url}/api/v1/profiles/close/{profile_id}"),
                    ("GET", f"{self.api_url}/api/v3/profiles/close/{profile_id}"),
                    ("POST", f"{self.api_url}/api/v1/profiles/{profile_id}/stop"),
                    ("GET", f"{self.api_url}/api/v1/profiles/{profile_id}/close"),
                ):
                    try:
                        resp = await client.post(url, json={}) if method == "POST" else await client.get(url)
                        if resp.status_code == 200:
                            payload = resp.json()
                            if isinstance(payload, dict) and payload.get("success") is True and payload.get("data") != "GPMLogin Global API":
                                break
                    except Exception:
                        continue
            if os.name == "nt" and re.fullmatch(r"[0-9a-fA-F-]{32,36}", profile_id):
                await asyncio.to_thread(
                    subprocess.run,
                    [
                        "powershell",
                        "-NoProfile",
                        "-Command",
                        (
                            f"Get-CimInstance Win32_Process | Where-Object {{ $_.Name -eq 'chrome.exe' -and "
                            f"$_.CommandLine -like '*{profile_id}*' }} | "
                            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
                        ),
                    ],
                    capture_output=True,
                )
        async with self._lock:
            self._active_leases.pop(profile_id, None)
            self._cdp_map_cache = (0.0, {})
        return True

    async def mark_profile_exhausted(self, profile_id: str) -> None:
        if not profile_id:
            return
        async with self._lock:
            self._exhausted_profiles.add(profile_id)

    async def is_profile_exhausted(self, profile_id: str | None) -> bool:
        if not profile_id:
            return False
        async with self._lock:
            return profile_id in self._exhausted_profiles

    async def rotate_from_exhausted_profile(self, exhausted_profile_id: str | None = None) -> str:
        """
        Marks `exhausted_profile_id` exhausted, closes its browser to release RAM,
        and selects + launches the next available Google Flow profile from the pool.
        """
        if exhausted_profile_id:
            await self.mark_profile_exhausted(exhausted_profile_id)
            await self.stop_profile(exhausted_profile_id)
            await asyncio.sleep(1.2)
        candidate = await self.pick_available_profile()
        if not candidate or not candidate.get("id"):
            raise RuntimeError(
                f"All configured Google Flow GPMLogin profiles are out of credits/quota: {sorted(self._exhausted_profiles)}"
            )
        next_pid = str(candidate["id"])
        await self.start_profile(next_pid)
        return next_pid

    async def discover_allowed_flow_profiles_async(self) -> list[str]:
        """
        Returns the active Flow profile pool.
        When `CONFIG.gpm_flow_profiles` is explicitly configured in `.env`, strictly pins
        the pool to those profiles (never auto-enrolling legacy accounts on failover).
        Only queries GPMLogin dynamically when `GPM_FLOW_PROFILES` is empty.
        """
        configured: list[str] = [
            pid for pid in CONFIG.gpm_flow_profiles
            if pid and pid.lower() not in self._BLOCKED_PROFILE_IDS
        ]
        if configured:
            async with self._lock:
                self._dynamic_flow_profiles = list(configured)
            return configured

        discovered: list[str] = []
        try:
            all_profs: list[dict[str, Any]] = []
            for pg in (1, 2, 3):
                chunk = await self.list_profiles(page=pg, page_size=50)
                if not chunk:
                    break
                all_profs.extend(chunk)
                if len(chunk) < 50:
                    break
            for prof in all_profs:
                pid = str(prof.get("id") or "").strip()
                pname = str(prof.get("name") or "").strip().lower()
                if not pid or pid.lower() in self._BLOCKED_PROFILE_IDS:
                    continue
                if any(bt in pname for bt in self._BLOCKED_NAME_TOKENS):
                    continue
                if pid not in discovered:
                    discovered.append(pid)
        except Exception:
            pass
        async with self._lock:
            self._dynamic_flow_profiles = list(discovered)
        return discovered

    async def pick_available_profile(self, search_tag: str = "") -> dict[str, Any] | None:
        running_map = await asyncio.to_thread(self.discover_running_cdp_map_sync)
        candidate_pool = [
            pid for pid in CONFIG.gpm_flow_profiles
            if pid and pid.lower() not in self._BLOCKED_PROFILE_IDS
        ]
        for dyn_pid in self._dynamic_flow_profiles:
            if dyn_pid not in candidate_pool and dyn_pid.lower() not in self._BLOCKED_PROFILE_IDS:
                candidate_pool.append(dyn_pid)

        # Strictly select from allowed Google Flow profiles (preferring already-open healthy seats, then cold seats)
        async with self._lock:
            for pid in candidate_pool:
                if pid not in self._exhausted_profiles and pid.lower() in running_map:
                    return {"id": pid, "name": f"Flow-Ultra-{pid[:8]}", "port": running_map[pid.lower()]}
            for pid in candidate_pool:
                if pid not in self._exhausted_profiles:
                    return {"id": pid, "name": f"Flow-Ultra-{pid[:8]}"}

        # Dynamic live refresh from GPMLogin API in case new `Anh Hoang` / `Anh Hung` / `Cdudu.con` seats were added mid-run
        refreshed_pool = await self.discover_allowed_flow_profiles_async()
        async with self._lock:
            for pid in refreshed_pool:
                if pid not in self._exhausted_profiles and pid.lower() in running_map:
                    return {"id": pid, "name": f"Flow-Ultra-{pid[:8]}", "port": running_map[pid.lower()]}
            for pid in refreshed_pool:
                if pid not in self._exhausted_profiles:
                    return {"id": pid, "name": f"Flow-Ultra-{pid[:8]}"}

        if candidate_pool or CONFIG.gpm_flow_profiles:
            return None

        profiles = await self.list_profiles(search=search_tag, page=1, page_size=50)
        async with self._lock:
            for prof in profiles:
                pid = str(prof.get("id", ""))
                pname = str(prof.get("name", "")).lower()
                if (
                    pid
                    and pid.lower() not in self._BLOCKED_PROFILE_IDS
                    and not any(bt in pname for bt in self._BLOCKED_NAME_TOKENS)
                    and pid not in self._exhausted_profiles
                ):
                    return prof
        return None

    @asynccontextmanager
    async def acquire_profile(
        self,
        preferred_profile_id: str | None = None,
        search_tag: str = "",
    ) -> AsyncIterator[GPMProfileLease]:
        await self._semaphore.acquire()
        lease: GPMProfileLease | None = None
        try:
            target_id = preferred_profile_id
            if not target_id or target_id in self._exhausted_profiles:
                candidate = await self.pick_available_profile(search_tag=search_tag)
                if candidate:
                    target_id = str(candidate.get("id"))
            if not target_id:
                raise RuntimeError("No available GPM profile found in GPMLogin pool.")
            lease = await self.start_profile(target_id)
            yield lease
        finally:
            self._semaphore.release()

    async def get_cluster_status(self) -> dict[str, Any]:
        profiles = await self.list_profiles(page=1, page_size=50)
        running_map = await asyncio.to_thread(self.discover_running_cdp_map_sync)
        async with self._lock:
            return {
                "gpmlogin_api_url": self.api_url,
                "gpmlogin_online": len(profiles) > 0 or len(running_map) > 0,
                "total_profiles": max(len(profiles), len(running_map)),
                "running_cdp_seats": [
                    {"profile_id": pid, "port": port, "cdp_url": f"http://127.0.0.1:{port}"}
                    for pid, port in running_map.items()
                ],
                "configured_flow_profiles": list(CONFIG.gpm_flow_profiles),
                "max_concurrent_workers": self.max_workers,
                "active_leases": [
                    {
                        "profile_id": l.profile_id,
                        "profile_name": l.profile_name,
                        "remote_debugging_address": l.remote_debugging_address,
                    }
                    for l in self._active_leases.values()
                ],
                "exhausted_profile_ids": list(self._exhausted_profiles),
            }

    async def _resolve_ws_debugger_url(self, debug_addr: str) -> str:
        addr = debug_addr.replace("http://", "").replace("https://", "").rstrip("/")
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(f"http://{addr}/json/version")
                if resp.status_code == 200:
                    return str(resp.json().get("webSocketDebuggerUrl", f"http://{addr}"))
        except Exception:
            pass
        return f"http://{addr}"
