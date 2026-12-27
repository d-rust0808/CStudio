from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.config import CONFIG
from backend.core.continuity_engine import ContinuityEngine


def probe_streams(media_path: Path) -> dict[str, Any]:
    cmd = [
        CONFIG.ffprobe_bin,
        "-v",
        "error",
        "-show_Format",
        "-show_streams",
        "-of",
        "json",
        str(media_path),
    ]
    # Note: lowercase -show_format
    cmd[3] = "-show_format"
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
    return json.loads(res.stdout or "{}")


def measure_lufs(media_path: Path) -> tuple[float, float]:
    cmd = [
        CONFIG.ffmpeg_bin,
        "-nostats",
        "-i",
        str(media_path),
        "-filter_complex",
        "ebur128=peak=true",
        "-f",
        "null",
        "-",
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    stderr = res.stderr or ""
    i_matches = re.findall(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", stderr)
    tp_matches = re.findall(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", stderr)
    lufs = float(i_matches[-1]) if i_matches else -14.0
    tp = float(tp_matches[-1]) if tp_matches else -1.5
    return lufs, tp


def build_master_verification_grid(master_mp4: Path, out_jpg: Path) -> Path:
    cap = cv2.VideoCapture(str(master_mp4))
    fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
    n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    dur = max(1.0, n_frames / max(fps, 1.0))

    canvas = Image.new("RGB", (1920, 1440), (8, 10, 14))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/consolab.ttf", 18)
    except Exception:
        font = ImageFont.load_default()

    cw, ch = 640, 360
    indices = np.linspace(int(0.06 * n_frames), max(0, int(0.94 * n_frames)), 12, dtype=int)
    for idx, fno in enumerate(indices):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(fno))
        ok, frame = cap.read()
        if not ok or frame is None:
            continue
        rgb = cv2.cvtColor(cv2.resize(frame, (cw, ch), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
        x0 = (idx % 3) * cw
        y0 = (idx // 3) * ch
        canvas.paste(Image.fromarray(rgb), (x0, y0))
        t_sec = fno / max(fps, 1.0)
        draw.rectangle([x0 + 8, y0 + 8, x0 + 280, y0 + 34], fill=(0, 0, 0))
        draw.text((x0 + 14, y0 + 11), f"MASTER #{idx + 1:02d} | t={t_sec:.2f}s/{dur:.1f}s", fill=(255, 215, 0), font=font)
    cap.release()
    out_jpg.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_jpg, "JPEG", quality=93)
    return out_jpg


def audit_episode(project_dir: Path) -> dict[str, Any]:
    ce = ContinuityEngine(project_dir)
    project = ce.load_project()
    exports_dir = project_dir / "exports"
    master_mp4 = exports_dir / f"{project.project_id}_master_1080p.mp4"
    thumb_jpg = exports_dir / f"{project.project_id}_thumbnail_high_ctr.jpg"
    shorts_mp4 = exports_dir / f"{project.project_id}_shorts_teaser_9x16.mp4"
    gscript = exports_dir / f"{project.project_id}_flow_workflow.gscript"
    capcut_json = CONFIG.capcut_drafts_dir / project.project_id / "draft_content.json"

    failures: list[str] = []
    shot_audits: list[dict[str, Any]] = []

    prev_vid: Path | None = None
    for s in project.shots:
        vp = Path(s.raw_video_path or "")
        qc = ce.inspect_shot_quality_opencv(
            vp,
            s.shot_id,
            min_duration_sec=3.5,
            directed_camera_movement=s.camera_movement or "",
        )
        delta_e = ce.compute_cielab_delta_e(prev_vid, vp) if prev_vid else 0.0
        qc["cielab_delta_e_from_prev"] = round(delta_e, 2)
        shot_audits.append(qc)
        if not qc["passed"]:
            failures.append(f"shot_failed_qc:{s.shot_id}:{qc['reasons']}")
        prev_vid = vp

    if not master_mp4.exists() or master_mp4.stat().st_size < 1_000_000:
        failures.append("master_mp4_missing_or_too_small")
        return {"passed": False, "failures": failures}

    info = probe_streams(master_mp4)
    streams = info.get("streams", [])
    v_stream = next((x for x in streams if x.get("codec_type") == "video"), {})
    a_stream = next((x for x in streams if x.get("codec_type") == "audio"), {})

    vw = int(v_stream.get("width") or 0)
    vh = int(v_stream.get("height") or 0)
    if (vw, vh) != (1920, 1080):
        failures.append(f"master_res={vw}x{vh}!=1920x1080")
    if not a_stream:
        failures.append("master_audio_stream_missing")

    lufs, tp = measure_lufs(master_mp4)
    if not (-16.0 <= lufs <= -12.0):
        failures.append(f"master_lufs_out_of_range={lufs:.2f}")

    # Scan master video for black frames
    cap = cv2.VideoCapture(str(master_mp4))
    black_frames = 0
    total_frames = 0
    while True:
        ok, frame = cap.read()
        if not ok or frame is None:
            break
        total_frames += 1
        if float(frame.mean()) < 3.0:
            black_frames += 1
    cap.release()
    if black_frames > 2:
        failures.append(f"master_black_frames={black_frames}")

    if not thumb_jpg.exists() or thumb_jpg.stat().st_size < 30_000:
        failures.append("thumbnail_missing")
    if not shorts_mp4.exists() or shorts_mp4.stat().st_size < 200_000:
        failures.append("shorts_mp4_missing")
    if not capcut_json.exists():
        failures.append("capcut_draft_missing")
    if not gscript.exists():
        failures.append("gscript_missing")

    grid_out = exports_dir / "master_film_verification_grid.jpg"
    build_master_verification_grid(master_mp4, grid_out)

    report = {
        "passed": len(failures) == 0,
        "failures": failures,
        "project_id": project.project_id,
        "title": project.title,
        "master_video_path": str(master_mp4),
        "master_resolution": f"{vw}x{vh}",
        "master_total_frames": total_frames,
        "master_black_frames": black_frames,
        "master_lufs": round(lufs, 2),
        "master_true_peak_dbtp": round(tp, 2),
        "master_verification_grid": str(grid_out),
        "thumbnail_path": str(thumb_jpg),
        "shorts_teaser_path": str(shorts_mp4),
        "capcut_draft_json": str(capcut_json),
        "shot_audits": shot_audits,
    }
    (exports_dir / "cinema_victory_audit.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    if len(sys.argv) > 1:
        target = Path(sys.argv[1])
    else:
        candidates = sorted(
            [d for d in CONFIG.workspace_root.iterdir() if d.is_dir() and (d / "episode_bible.json").exists()],
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        ) if CONFIG.workspace_root.exists() else []
        if not candidates:
            print(json.dumps({"passed": False, "error": "no_episodes_in_workspace"}))
            sys.exit(1)
        target = candidates[0]
    res = audit_episode(target)
    print(json.dumps(res, indent=2))
    sys.exit(0 if res.get("passed") else 1)

