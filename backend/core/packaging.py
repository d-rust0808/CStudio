"""Move an episode between computers as one zip file, and keep a light copy of the film for the browser."""

from __future__ import annotations

import os
import shutil
import subprocess
import threading
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path, PurePosixPath

from backend.config import CONFIG

# Rebuilt from the other files whenever needed.
_NOT_PACKED = {"nle_work", "proxy"}
_MEDIA = {".mp4", ".png", ".jpg", ".jpeg", ".webm", ".zip"}


class PackError(RuntimeError):
    """The file cannot be packed or unpacked; the message is shown to the user."""


def pack(workspace_root: Path, project_id: str, with_takes: bool = True) -> Path:
    source = workspace_root / project_id
    if not (source / "episode_bible.json").is_file():
        raise PackError("Không tìm thấy tập phim này")
    skipped = _NOT_PACKED if with_takes else _NOT_PACKED | {"takes"}
    folder = workspace_root / "_packs"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{project_id}_{datetime.now():%Y%m%d_%H%M%S}.zip"
    partial = target.with_suffix(".part")
    try:
        with zipfile.ZipFile(partial, "w", allowZip64=True) as archive:
            for path in sorted(source.rglob("*")):
                relative = path.relative_to(source)
                if path.is_file() and relative.parts[0] not in skipped:
                    method = zipfile.ZIP_STORED if path.suffix.lower() in _MEDIA else zipfile.ZIP_DEFLATED
                    archive.write(path, f"{project_id}/{relative.as_posix()}", compress_type=method)
        os.replace(partial, target)
    finally:
        partial.unlink(missing_ok=True)
    return target


def unpack(workspace_root: Path, archive_path: Path) -> str:
    """Add the packed episode to this workspace. Never touches an episode that is already here."""
    try:
        archive = zipfile.ZipFile(archive_path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise PackError("File này không phải gói dự án CStudio") from exc
    with archive:
        entries = [e for e in archive.infolist() if not e.is_dir()]
        roots = {PurePosixPath(e.filename).parts[0] for e in entries}
        project_id = next(iter(roots), "")
        if len(roots) != 1 or f"{project_id}/episode_bible.json" not in archive.namelist():
            raise PackError("File này không phải gói dự án CStudio")
        if not project_id.replace("_", "").replace("-", "").isalnum():
            raise PackError("Mã tập trong gói không hợp lệ")
        target = workspace_root / project_id
        if target.exists():
            raise PackError(f"Đã có tập {project_id} trong kho, không ghi đè")
        if sum(e.file_size for e in entries) > shutil.disk_usage(workspace_root).free - 2_000_000_000:
            raise PackError("Ổ đĩa không đủ chỗ trống")
        staging = workspace_root / f"_unpacking_{project_id}"
        shutil.rmtree(staging, ignore_errors=True)  # left over from an earlier attempt of our own
        try:
            for entry in entries:
                path = (staging / entry.filename).resolve()
                if not path.is_relative_to(staging.resolve()):
                    raise PackError("Gói có đường dẫn không an toàn")
                path.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(entry) as reader, path.open("wb") as writer:
                    shutil.copyfileobj(reader, writer, 1024 * 1024)
            os.replace(staging / project_id, target)
        finally:
            shutil.rmtree(staging, ignore_errors=True)
    return project_id


_proxy_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="proxy")
_proxy_pending: set[Path] = set()
_proxy_lock = threading.Lock()


def fresh_proxy(project_dir: Path, master: Path) -> Path | None:
    """The 720p copy of the film if it matches the current film."""
    proxy = project_dir / "proxy" / f"{project_dir.name}_720p.mp4"
    return proxy if proxy.is_file() and proxy.stat().st_mtime >= master.stat().st_mtime else None


def _make_proxy(proxy: Path, master: Path) -> None:
    partial = proxy.with_name(f"{proxy.stem}.part.mp4")
    try:
        proxy.parent.mkdir(parents=True, exist_ok=True)
        command = [
            CONFIG.ffmpeg_bin, "-y", "-loglevel", "error", "-threads", "6", "-i", str(master),
            "-vf", "scale=-2:720", "-c:v", "libx264", "-preset", "veryfast", "-crf", "25", "-g", "48",
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(partial),
        ]  # fmt: skip
        subprocess.run(command, check=True, capture_output=True, timeout=3600)
        os.replace(partial, proxy)
    except (OSError, subprocess.SubprocessError):
        partial.unlink(missing_ok=True)  # the full film is played instead
    finally:
        with _proxy_lock:
            _proxy_pending.discard(proxy)


def request_proxy(project_dir: Path, master: Path) -> None:
    """Make the light copy in the background unless it exists or is already being made."""
    if fresh_proxy(project_dir, master):
        return
    proxy = project_dir / "proxy" / f"{project_dir.name}_720p.mp4"
    with _proxy_lock:
        if proxy in _proxy_pending:
            return
        _proxy_pending.add(proxy)
    _proxy_worker.submit(_make_proxy, proxy, master)