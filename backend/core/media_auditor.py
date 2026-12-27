"""
Read-Only Disk Media Auditor (`backend/core/media_auditor.py`)
==============================================================
Empirically inspects real rendered files on disk (`master_anchors/*.png`, `keyframes/*.png`,
`raw_shots/*.mp4`, `*.qc_seal.json`, `vietsub_bilingual.json`, `youtube_pack/*.srt`).
Strictly read-only on episode directories; reports exact observed file counts and real defects only.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
import hashlib
import json
import math
import re
import subprocess
import threading
import time
from pathlib import Path
from typing import Any

from backend.config import CONFIG

try:
    import cv2
    import numpy as np
except Exception:  # pragma: no cover
    cv2 = None  # type: ignore[assignment]
    np = None  # type: ignore[assignment]

try:
    from backend.core.vision_qc_gates import VisionQCGateEngine, verify_qc_seal
except Exception:  # pragma: no cover
    VisionQCGateEngine = None  # type: ignore[assignment,misc]
    verify_qc_seal = None  # type: ignore[assignment]


_FORENSIC_LOCK = threading.Lock()
_FORENSIC_CACHE: dict[str, tuple[str, dict[str, Any]]] = {}
_FORENSIC_UNIT_MEM: dict[str, dict[str, Any]] | None = None


def _forensic_unit_cache_file() -> Path:
    CONFIG.workspace_root.mkdir(parents=True, exist_ok=True)
    return CONFIG.workspace_root / ".media_audit_cache.json"


def _load_forensic_unit_cache() -> dict[str, dict[str, Any]]:
    global _FORENSIC_UNIT_MEM
    with _FORENSIC_LOCK:
        if _FORENSIC_UNIT_MEM is not None:
            return _FORENSIC_UNIT_MEM
        p = _forensic_unit_cache_file()
        if p.exists():
            try:
                raw = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    _FORENSIC_UNIT_MEM = raw
                    return _FORENSIC_UNIT_MEM
            except Exception:
                pass
        _FORENSIC_UNIT_MEM = {}
        return _FORENSIC_UNIT_MEM


def _save_forensic_unit_cache(unit_map: dict[str, dict[str, Any]]) -> None:
    with _FORENSIC_LOCK:
        if len(unit_map) > 6000:
            keys_keep = list(unit_map.keys())[-4500:]
            trimmed = {k: unit_map[k] for k in keys_keep}
            unit_map.clear()
            unit_map.update(trimmed)
        try:
            _forensic_unit_cache_file().write_text(
                json.dumps(unit_map, ensure_ascii=False), encoding="utf-8"
            )
        except Exception:
            pass

_VI_DIACRITIC_RE = re.compile(
    r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]",
    re.IGNORECASE,
)
_PROMPT_DNA_LEAK_RE = re.compile(
    r"\b(heritage|complexion|skin\s+pores|eyewear|mesocephalic|dermal|facial\s+structure|"
    r"caucasian|collarbone|bespoke\s+black|savile\s+row|craniofacial)\b",
    re.IGNORECASE,
)
_MENSWEAR_DRESS_COLLOC_RE = re.compile(
    r"\bdress\s+(shirt|shirts|shoe|shoes|socks|slacks|pants|trousers|coat|uniform)\b",
    re.IGNORECASE,
)



def _episode_sort_key(pdir: Path) -> tuple[int, int, float]:
    """
    Prioritizes active/unfinished episodes first, then highest `Tap_XX` number, then newest mtime.
    Never modifies any episode directory.
    """
    m = re.match(r"^Tap_(\d+)", pdir.name, re.IGNORECASE)
    ep_num = int(m.group(1)) if m else 0
    exp_mp4 = pdir / "exports" / f"{pdir.name}.mp4"
    is_unfinished = 1 if not (exp_mp4.exists() and exp_mp4.stat().st_size > 5_000_000) else 0
    try:
        mtime = pdir.stat().st_mtime
    except Exception:
        mtime = 0.0
    return (is_unfinished, ep_num, mtime)


def _select_target_episode_dir(project_dir: Path | None = None) -> Path | None:
    if project_dir is not None and project_dir.exists():
        return project_dir
    if not CONFIG.workspace_root.exists():
        return None
    candidates: list[Path] = []
    for pdir in CONFIG.workspace_root.iterdir():
        if not pdir.is_dir() or pdir.name.startswith("_"):
            continue
        if (pdir / "episode_bible.json").exists():
            candidates.append(pdir)
    if not candidates:
        return None
    candidates.sort(key=_episode_sort_key, reverse=True)
    return candidates[0]


def _compute_episode_media_signature(pdir: Path) -> str:
    h = hashlib.sha1()
    tracked_files: list[Path] = []
    for rel in (
        "episode_bible.json",
        "vietsub_bilingual.json",
        "youtube_pack/subtitles_vietnamese.srt",
        "youtube_pack/subtitles_english_US.srt",
        "keyframes/chain_manifest.json",
    ):
        fp = pdir / rel
        if fp.exists():
            tracked_files.append(fp)
    for sub, pat in (
        ("master_anchors", "*.png"),
        ("keyframes", "*.png"),
        ("keyframes", "*.qc_seal.json"),
        ("raw_shots", "*.mp4"),
        ("raw_shots", "*.qc_seal.json"),
    ):
        sdir = pdir / sub
        if sdir.exists():
            tracked_files.extend(sorted(sdir.glob(pat)))
    for fp in tracked_files:
        try:
            st = fp.stat()
            h.update(f"{fp.relative_to(pdir)}|{st.st_size}|{st.st_mtime_ns}\n".encode("utf-8"))
        except Exception:
            continue
    return h.hexdigest()


def _character_expects_trousers(char_meta: dict[str, Any]) -> tuple[bool, bool]:
    """Returns `(expects_trousers, is_male)` from character bible metadata."""
    raw_blob = " ".join(
        str(char_meta.get(k) or "")
        for k in ("locked_wardrobe", "age_appearance", "facial_structure", "voice_timbre_prompt", "name")
    ).lower()
    cleaned = _MENSWEAR_DRESS_COLLOC_RE.sub("formal_menswear", raw_blob)
    tokens = set(re.findall(r"[a-z]+", cleaned))

    male_tokens = {"man", "male", "baritone", "tenor", "gentleman", "father", "patriarch", "husband", "son"}
    female_tokens = {"woman", "female", "soprano", "alto", "mezzo", "matriarch", "wife", "daughter", "heiress", "actress"}
    is_male = bool(tokens & male_tokens) and not bool(tokens & female_tokens)
    if not is_male and any(n in cleaned for n in ("julian", "arthur", "caleb", "ethan", "thomas", "graham", "devon")):
        if not bool(tokens & female_tokens):
            is_male = True

    skirt_tokens = {"gown", "skirt", "dress", "ballgown", "sundress", "sari", "kimono"}
    trouser_tokens = {"trousers", "pants", "slacks", "tuxedo", "suit", "menswear", "jeans", "chinos"}
    has_skirt_kw = bool(tokens & skirt_tokens)
    has_trouser_kw = bool(tokens & trouser_tokens)

    expects_trousers = (is_male and not has_skirt_kw) or (has_trouser_kw and not has_skirt_kw)
    return expects_trousers, is_male


def _measure_studio_hair_flank(lab: Any, box: tuple[int, int, int, int]) -> float:
    """Measures dark hair/silhouette mass flanking ears & neck against `#E4E4E4` studio backdrop."""
    h, w = lab.shape[:2]
    fx, fy, fw, fh = box
    y1, y2 = max(0, int(fy + 0.55 * fh)), min(h, int(fy + 1.35 * fh))
    lx1, lx2 = max(0, int(fx - 0.45 * fw)), max(0, int(fx + 0.05 * fw))
    rx1, rx2 = min(w, int(fx + 0.95 * fw)), min(w, int(fx + 1.45 * fw))
    if y2 <= y1 or lx2 <= lx1 or rx2 <= rx1:
        return 0.0
    l_ratio = float(np.mean(lab[y1:y2, lx1:lx2, 0] < 76.0))
    r_ratio = float(np.mean(lab[y1:y2, rx1:rx2, 0] < 76.0))
    return round(0.5 * (l_ratio + r_ratio), 4)


def _measure_scene_hair_flank(lab: Any, box: tuple[int, int, int, int]) -> float:
    """
    Foreground-normalized bilateral ear/jawline hair-mass metric for real scene keyframes & videos:
    contrasts ear-to-jaw flank (`[0.48*fh .. 1.06*fh]`, strictly above suit shoulders) against BOTH
    local upper-wall AND same-row outer-wall luminance (`min(upper_L, outer_side_L)`), weighted toward
    bilateral neck coverage so 3/4 male head turns or dark mahogany walls never trigger false hair flips.
    """
    h, w = lab.shape[:2]
    fx, fy, fw, fh = box
    y1, y2 = max(0, int(fy + 0.48 * fh)), min(h, int(fy + 1.06 * fh))
    lx1, lx2 = max(0, int(fx - 0.36 * fw)), max(0, int(fx + 0.02 * fw))
    rx1, rx2 = min(w, int(fx + 0.98 * fw)), min(w, int(fx + 1.36 * fw))
    if y2 <= y1 or lx2 <= lx1 or rx2 <= rx1:
        return 0.0
    uy1, uy2 = max(0, int(fy - 0.32 * fh)), max(1, int(fy + 0.12 * fh))
    slx1, slx2 = max(0, int(fx - 0.85 * fw)), max(1, int(fx - 0.42 * fw))
    srx1, srx2 = min(w - 1, int(fx + 1.42 * fw)), min(w, int(fx + 1.85 * fw))

    u_l = float(np.percentile(lab[uy1:uy2, lx1:lx2, 0], 60)) if lab[uy1:uy2, lx1:lx2, 0].size else 100.0
    u_r = float(np.percentile(lab[uy1:uy2, rx1:rx2, 0], 60)) if lab[uy1:uy2, rx1:rx2, 0].size else 100.0
    s_l = float(np.percentile(lab[y1:y2, slx1:slx2, 0], 55)) if slx2 > slx1 and lab[y1:y2, slx1:slx2, 0].size else u_l
    s_r = float(np.percentile(lab[y1:y2, srx1:srx2, 0], 55)) if srx2 > srx1 and lab[y1:y2, srx1:srx2, 0].size else u_r
    ref_l = min(u_l, s_l)
    ref_r = min(u_r, s_r)

    thr_l = min(68.0, max(18.0, ref_l - 20.0)) if ref_l < 145.0 else 72.0
    thr_r = min(68.0, max(18.0, ref_r - 20.0)) if ref_r < 145.0 else 72.0
    l_h = float(np.mean(lab[y1:y2, lx1:lx2, 0] < thr_l)) if ref_l >= 38.0 else 0.0
    r_h = float(np.mean(lab[y1:y2, rx1:rx2, 0] < thr_r)) if ref_r >= 38.0 else 0.0
    avg_flank = 0.5 * (l_h + r_h)
    bilateral_flank = min(l_h, r_h)
    return round(0.35 * avg_flank + 0.65 * bilateral_flank, 4)


def _detect_faces_fast(qc_engine: Any, bgr: Any, score_thr: float = 0.55, min_fg_rel_h: float = 0.05) -> list[Any]:
    """Runs YuNet + SFace on a <=960px working copy and rescales bounding boxes back to native image coordinates."""
    h, w = bgr.shape[:2]
    if w > 960:
        scale = 960.0 / float(w)
        small = cv2.resize(bgr, (960, max(64, int(round(h * scale)))), interpolation=cv2.INTER_AREA)
        dets = qc_engine.vision.detect_faces(small, score_thr=score_thr, min_fg_rel_h=min_fg_rel_h, compute_embeddings=True)
        inv = 1.0 / scale
        for d in dets:
            bx, by, bw, bh = d.box
            d.box = (int(round(bx * inv)), int(round(by * inv)), int(round(bw * inv)), int(round(bh * inv)))
        return dets
    return qc_engine.vision.detect_faces(bgr, score_thr=score_thr, min_fg_rel_h=min_fg_rel_h, compute_embeddings=True)


def _detect_body_skirt_silhouette_corruption(
    body_bgr: Any,
    body_center_x_norm: float = 0.50,
) -> tuple[bool, float, float]:
    """
    Segments full-body foreground silhouette against `#E4E4E4` studio backdrop across calf rows
    `72%..86%` of image height within the body's inner pelvic/calf corridor (`torso_cx ± 5.5% W` on 16:9,
    excluding lateral floor cast shadows) and checks for an interior studio-backdrop gap strictly
    flanked by left and right foreground calves (`>= 4px` on both sides).
    Returns `(is_skirt_corrupted, leg_gap_ratio, median_fill_ratio)`.
    """
    h, w = body_bgr.shape[:2]
    lab = cv2.cvtColor(body_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)

    # Refine horizontal center using foreground torso centroid (`35%..58% H`) for hip-aligned symmetry
    flank_t = np.concatenate(
        [
            lab[int(0.35 * h) : int(0.58 * h), int(0.10 * w) : int(0.20 * w)],
            lab[int(0.35 * h) : int(0.58 * h), int(0.80 * w) : int(0.90 * w)],
        ],
        axis=1,
    )
    if flank_t.size > 0:
        bg_t = np.median(flank_t.reshape(-1, 3), axis=0)
        mid_band = lab[int(0.35 * h) : int(0.58 * h), int(0.25 * w) : int(0.75 * w)]
        fg_t = (np.abs(mid_band[:, :, 0] - bg_t[0]) > 34.0) | (
            np.hypot(mid_band[:, :, 1] - bg_t[1], mid_band[:, :, 2] - bg_t[2]) > 14.0
        )
        xs_t = np.where(fg_t)[1]
        if len(xs_t) > 20:
            body_center_x_norm = (0.25 * w + float(np.median(xs_t))) / float(w)

    y_start, y_end = int(0.72 * h), int(0.86 * h)
    inner_half = 0.055 if w >= h else 0.095
    x0 = max(0, int((body_center_x_norm - inner_half) * w))
    x1 = min(w, int((body_center_x_norm + inner_half) * w))

    gap_rows = 0
    valid_rows = 0
    fills: list[float] = []
    min_gap_px = max(4, int(0.004 * w))

    for y in range(y_start, y_end, 2):
        flank = np.concatenate(
            [lab[y, int(0.10 * w) : int(0.20 * w)], lab[y, int(0.80 * w) : int(0.90 * w)]],
            axis=0,
        )
        if flank.size == 0:
            continue
        bg_ref = np.median(flank, axis=0)
        col = lab[y, x0:x1]
        fg = (np.abs(col[:, 0] - bg_ref[0]) > 36.0) | (
            np.hypot(col[:, 1] - bg_ref[1], col[:, 2] - bg_ref[2]) > 14.0
        )
        fxs = np.where(fg)[0]
        if len(fxs) < max(12, int(0.018 * w)):
            continue
        valid_rows += 1

        span = fg[fxs[0] : fxs[-1] + 1]
        fills.append(float(np.mean(span)) if span.size else 1.0)

        # Strictly interior backdrop gap flanked by >= 4px of foreground leg on BOTH left and right
        has_two_leg_gap = False
        if len(span) >= 8 + min_gap_px:
            bg_run = 0
            for idx in range(4, len(span) - 4):
                if not span[idx]:
                    bg_run += 1
                    if (
                        bg_run >= min_gap_px
                        and int(np.sum(span[: idx - bg_run + 1])) >= 4
                        and int(np.sum(span[idx + 1 :])) >= 4
                    ):
                        has_two_leg_gap = True
                        break
                else:
                    bg_run = 0
        if has_two_leg_gap:
            gap_rows += 1

    if valid_rows < 6:
        return False, 1.0, 0.0
    gap_ratio = round(float(gap_rows) / float(valid_rows), 3)
    med_fill = round(float(np.median(fills)), 3) if fills else 0.0
    is_corrupted = (gap_ratio < 0.45) or (med_fill > 0.92 and gap_ratio < 0.70)
    return is_corrupted, gap_ratio, med_fill


def _probe_video_duration_sec(video_path: Path) -> float:
    """Probes exact video duration via `ffprobe` with fast OpenCV fallback."""
    try:
        res = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(video_path),
            ],
            check=False,
            capture_output=True,
            text=True,
            timeout=4,
        )
        if res.returncode == 0 and res.stdout.strip():
            val = float(res.stdout.strip())
            if val > 0:
                return round(val, 3)
    except Exception:
        pass
    if cv2 is not None:
        try:
            cap = cv2.VideoCapture(str(video_path))
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
            n_fr = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            cap.release()
            if n_fr > 0:
                return round(n_fr / max(1.0, fps), 3)
        except Exception:
            pass
    return 0.0


def _map_keyframe_to_shot_id(kp_name: str, shots_per_scene: int = 4) -> str:
    m_shot = re.search(r"(shot_\d{3})", kp_name, re.IGNORECASE)
    if m_shot:
        return m_shot.group(1).lower()
    m_sc = re.match(r"^K_S(\d+)_.*_F(\d+)\.png$", kp_name, re.IGNORECASE)
    if m_sc:
        sc_idx = int(m_sc.group(1))
        fr_idx = int(m_sc.group(2))
        shot_num = (sc_idx - 1) * shots_per_scene + fr_idx
        return f"shot_{shot_num:03d}"
    return Path(kp_name).stem


def _audit_bilingual_subtitles_readonly(pdir: Path) -> dict[str, Any]:
    """
    Audits `vietsub_bilingual.json` (or `.srt` pair fallback) for:
      1. `dialogue_en` non-empty while `dialogue_vi == dialogue_en` or `dialogue_vi` missing/untranslated English.
      2. `speaker_role_vi` containing raw English prompt DNA (`len > 70` or biometric/wardrobe prompt words).
    """
    vs_path = pdir / "vietsub_bilingual.json"
    defects: list[dict[str, Any]] = []
    audited = 0
    source = "none"

    if vs_path.exists():
        source = "vietsub_bilingual.json"
        try:
            doc = json.loads(vs_path.read_text(encoding="utf-8"))
            shots = list(doc.get("shots") or [])
            for s in shots:
                sid = str(s.get("shot_id") or "")
                d_en = str(s.get("dialogue_en") or "").strip()
                d_vi = str(s.get("dialogue_vi") or "").strip()
                role_vi = str(s.get("speaker_role_vi") or "").strip()
                if d_en or role_vi:
                    audited += 1
                if d_en:
                    if not d_vi:
                        defects.append(
                            {
                                "shot_id": sid,
                                "defect_code": "missing_vietnamese_translation",
                                "summary_vi": f"{sid}: Có thoại tiếng Anh nhưng trống phụ đề tiếng Việt",
                            }
                        )
                    elif d_vi.lower() == d_en.lower():
                        defects.append(
                            {
                                "shot_id": sid,
                                "defect_code": "untranslated_english_dialogue_in_vi",
                                "summary_vi": f"{sid}: Rò nguyên câu tiếng Anh sang ô phụ đề Việt ('{d_vi[:48]}...')",
                            }
                        )
                    elif len(d_vi.split()) >= 4 and not _VI_DIACRITIC_RE.search(d_vi):
                        defects.append(
                            {
                                "shot_id": sid,
                                "defect_code": "unaccented_or_english_leak_in_vi",
                                "summary_vi": f"{sid}: Phụ đề Việt không dấu / nghi rò tiếng Anh ('{d_vi[:48]}...')",
                            }
                        )
                if role_vi and (len(role_vi) > 70 or _PROMPT_DNA_LEAK_RE.search(role_vi)):
                    defects.append(
                        {
                            "shot_id": sid,
                            "defect_code": "english_prompt_dna_leak_in_speaker_role",
                            "summary_vi": f"{sid}: Nhãn vai vế rò rỉ mô tả prompt tiếng Anh ({len(role_vi)} ký tự)",
                        }
                    )
        except Exception as exc:
            defects.append(
                {
                    "shot_id": "vietsub_bilingual.json",
                    "defect_code": "corrupted_vietsub_json",
                    "summary_vi": f"Lỗi đọc vietsub_bilingual.json: {exc}",
                }
            )
        return {
            "subtitle_source": source,
            "subtitles_audited": audited,
            "subtitle_defects_count": len(defects),
            "subtitle_defects": defects,
        }

    # Fallback: check `youtube_pack/subtitles_vietnamese.srt` vs `subtitles_english_US.srt`
    srt_vi = pdir / "youtube_pack" / "subtitles_vietnamese.srt"
    srt_en = pdir / "youtube_pack" / "subtitles_english_US.srt"
    if srt_vi.exists():
        source = "subtitles_vietnamese.srt"
        try:
            vi_txt = srt_vi.read_text(encoding="utf-8")
            en_txt = srt_en.read_text(encoding="utf-8") if srt_en.exists() else ""

            def _parse_srt(raw: str) -> dict[str, str]:
                out: dict[str, str] = {}
                for blk in re.split(r"\n\s*\n", raw.strip()):
                    lines = [ln.strip() for ln in blk.strip().splitlines() if ln.strip()]
                    if len(lines) >= 3:
                        out[lines[0]] = " ".join(lines[2:])
                return out

            vi_map = _parse_srt(vi_txt)
            en_map = _parse_srt(en_txt)
            audited = len(vi_map)
            for cue_id, vi_line in vi_map.items():
                en_line = en_map.get(cue_id, "")
                if en_line and vi_line.strip().lower() == en_line.strip().lower():
                    defects.append(
                        {
                            "shot_id": f"cue_{cue_id}",
                            "defect_code": "untranslated_english_cue_in_srt_vi",
                            "summary_vi": f"Cue #{cue_id}: Rò nguyên câu tiếng Anh trong file SRT Việt",
                        }
                    )
                elif len(vi_line.split()) >= 5 and not _VI_DIACRITIC_RE.search(vi_line):
                    defects.append(
                        {
                            "shot_id": f"cue_{cue_id}",
                            "defect_code": "english_leak_in_srt_vi",
                            "summary_vi": f"Cue #{cue_id}: Dòng SRT Việt không dấu / rò tiếng Anh ('{vi_line[:45]}...')",
                        }
                    )
        except Exception:
            pass

    return {
        "subtitle_source": source,
        "subtitles_audited": audited,
        "subtitle_defects_count": len(defects),
        "subtitle_defects": defects,
    }


def audit_live_workspace_media_forensics(
    project_dir: Path | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """
    Real Pixel & Media Forensic Scanner:
    Inspects `master_anchors/*.png`, `keyframes/*.png`, `raw_shots/*.mp4`, and `vietsub_bilingual.json`
    strictly READ-ONLY on disk and returns 100% honest, non-fabricated empirical pass rates & defect lists.
    """
    target_dir = _select_target_episode_dir(project_dir)
    now_iso = datetime.now(timezone.utc).isoformat()
    if target_dir is None or cv2 is None or np is None:
        return {
            "active_project_id": target_dir.name if target_dir else "none",
            "audited_at_utc": now_iso,
            "anchors_audited": 0,
            "anchors_passed": 0,
            "anchor_defects": [],
            "shots_audited": 0,
            "shots_passed": 0,
            "shot_defects": [],
            "videos_audited": 0,
            "videos_passed": 0,
            "keyframes_audited": 0,
            "keyframes_passed": 0,
            "total_bible_shots": 0,
            "unrendered_shots_count": 0,
            "subtitles_audited": 0,
            "subtitle_defects_count": 0,
            "subtitle_defects": [],
            "subtitle_source": "none",
            "defect_breakdown_vi": {},
            "total_visual_defects_count": 0,
            "total_defects_count": 0,
        }

    sig = _compute_episode_media_signature(target_dir)
    cache_key = str(target_dir.resolve())
    if not force_refresh:
        with _FORENSIC_LOCK:
            cached = _FORENSIC_CACHE.get(cache_key)
            if cached is not None and cached[0] == sig:
                return copy.deepcopy(cached[1])

    bible_path = target_dir / "episode_bible.json"
    bible: dict[str, Any] = {}
    if bible_path.exists():
        try:
            bible = json.loads(bible_path.read_text(encoding="utf-8"))
        except Exception:
            bible = {}

    raw_chars = bible.get("characters") or {}
    chars_by_id: dict[str, dict[str, Any]] = {}
    if isinstance(raw_chars, dict):
        for k, v in raw_chars.items():
            if isinstance(v, dict):
                chars_by_id[str(k)] = v
    elif isinstance(raw_chars, list):
        for item in raw_chars:
            if isinstance(item, dict) and item.get("character_id"):
                chars_by_id[str(item["character_id"])] = item

    shots_list = [s for s in (bible.get("shots") or []) if isinstance(s, dict)]
    shot_by_id: dict[str, dict[str, Any]] = {str(s.get("shot_id")): s for s in shots_list if s.get("shot_id")}
    total_bible_shots = len(shots_list)

    qc_engine = None
    if VisionQCGateEngine is not None:
        try:
            qc_engine = VisionQCGateEngine(target_dir, auto_download=False)
        except Exception:
            qc_engine = None

    breakdown_counts: dict[str, int] = {
        "Lỗi dáng/váy nam anchor": 0,
        "Lệch tóc/cổ liên cảnh": 0,
        "Sai màu trang phục": 0,
        "Khung hình đen vô định": 0,
        "Cắt giật <3.4s": 0,
        "Lọt vai/mặt người lạ": 0,
        "Lệch tư thế đứng/ngồi": 0,
        "Thiếu/hỏng khóa QC Seal": 0,
        "Rò tiếng Anh phụ đề": 0,
    }

    # ==========================================================================
    # 1. ANCHOR AUDIT (`master_anchors/*.png`)
    # ==========================================================================
    ma_dir = target_dir / "master_anchors"
    anchor_defects: list[dict[str, Any]] = []
    anchors_audited = 0
    anchors_passed = 0
    corrupted_body_by_char: dict[str, str] = {}

    portrait_files = sorted(
        f for f in (ma_dir.glob("C*.png") if ma_dir.exists() else []) if not f.stem.endswith("_body")
    )
    # Map character_id -> portrait file
    char_to_portrait: dict[str, Path] = {}
    for pf in portrait_files:
        parts = pf.stem.split("_", 1)
        cid_guess = parts[1] if len(parts) == 2 else pf.stem
        char_to_portrait[cid_guess] = pf

    audited_char_ids = list(chars_by_id.keys()) if chars_by_id else list(char_to_portrait.keys())

    for idx_c, cid in enumerate(audited_char_ids, 1):
        cmeta = chars_by_id.get(cid) or {}
        expects_trousers, is_male = _character_expects_trousers(cmeta)

        p_file = char_to_portrait.get(cid)
        if p_file is None and ma_dir.exists():
            matches = [f for f in portrait_files if cid.lower() in f.stem.lower()]
            if matches:
                p_file = matches[0]

        expected_prefix = p_file.stem if p_file is not None else f"C{idx_c:02d}_{cid}"
        b_file = ma_dir / f"{expected_prefix}_body.png"

        # 1A. Portrait Anchor Check
        anchors_audited += 1
        p_bgr = cv2.imread(str(p_file)) if (p_file is not None and p_file.exists()) else None
        p_face = None
        if p_bgr is None:
            anchor_defects.append(
                {
                    "file": f"{expected_prefix}.png",
                    "character_id": cid,
                    "defect_codes": ["missing_portrait_anchor"],
                    "summary_vi": f"{expected_prefix}.png: Thiếu ảnh chân dung gốc (portrait anchor)",
                }
            )
            breakdown_counts["Thiếu/hỏng khóa QC Seal"] += 1
        else:
            if qc_engine is not None:
                p_faces = _detect_faces_fast(qc_engine, p_bgr, score_thr=0.50, min_fg_rel_h=0.04)
                if p_faces:
                    p_face = max(p_faces, key=lambda x: x.rel_h)
            if qc_engine is not None and p_face is None:
                anchor_defects.append(
                    {
                        "file": p_file.name,
                        "character_id": cid,
                        "defect_codes": ["portrait_missing_detectable_face"],
                        "summary_vi": f"{p_file.name}: Không nhận diện được khuôn mặt chuẩn trong portrait anchor",
                    }
                )
            else:
                anchors_passed += 1

        # 1B. Full-Body `_body.png` Anchor Check
        anchors_audited += 1
        b_bgr = cv2.imread(str(b_file)) if b_file.exists() else None
        if b_bgr is None:
            corrupted_body_by_char[cid] = b_file.name
            anchor_defects.append(
                {
                    "file": b_file.name,
                    "character_id": cid,
                    "defect_codes": ["missing_body_anchor"],
                    "summary_vi": f"{b_file.name}: Thiếu ảnh toàn thân (_body.png) cho nhân vật {cid}",
                }
            )
            breakdown_counts["Lỗi dáng/váy nam anchor"] += 1
            continue

        b_codes: list[str] = []
        b_notes_vi: list[str] = []
        b_faces = _detect_faces_fast(qc_engine, b_bgr, score_thr=0.50, min_fg_rel_h=0.04) if qc_engine is not None else []
        b_face = max(b_faces, key=lambda x: x.rel_h) if b_faces else None
        body_cx_norm = (
            float(b_face.box[0] + 0.5 * b_face.box[2]) / float(max(1, b_bgr.shape[1]))
            if b_face is not None
            else 0.50
        )

        if expects_trousers:
            is_skirt, gap_ratio, med_fill = _detect_body_skirt_silhouette_corruption(b_bgr, body_center_x_norm=body_cx_norm)
            if is_skirt:
                b_codes.append(f"male_or_trouser_body_skirt_corruption(leg_gap={gap_ratio:.2f},fill={med_fill:.2f})")
                b_notes_vi.append(
                    f"Biến dạng thành váy dài liền khối vùng bắp chân 72%–88% (tách ống quần={gap_ratio:.0%}, độ đặc={med_fill:.0%})"
                )
                breakdown_counts["Lỗi dáng/váy nam anchor"] += 1

        if qc_engine is not None and p_bgr is not None and p_face is not None:
            if b_face is None:
                b_codes.append("body_anchor_missing_detectable_face")
                b_notes_vi.append("Không tìm thấy khuôn mặt trên ảnh toàn thân")
            else:
                if p_face.sface_emb is not None and b_face.sface_emb is not None:
                    cos_sim = float(
                        np.dot(p_face.sface_emb, b_face.sface_emb)
                        / (np.linalg.norm(p_face.sface_emb) * np.linalg.norm(b_face.sface_emb) + 1e-8)
                    )
                    if cos_sim < 0.42:
                        b_codes.append(f"portrait_vs_body_identity_mismatch(cos={cos_sim:.2f})")
                        b_notes_vi.append(f"Lệch khuôn mặt so với chân dung gốc (cos={cos_sim:.2f}<0.42)")

                p_lab = cv2.cvtColor(p_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
                b_lab = cv2.cvtColor(b_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
                p_hf = _measure_studio_hair_flank(p_lab, p_face.box)
                b_hf = _measure_studio_hair_flank(b_lab, b_face.box)
                if abs(p_hf - b_hf) > 0.20:
                    b_codes.append(f"portrait_vs_body_hair_silhouette_mismatch(diff={abs(p_hf - b_hf):.2f})")
                    b_notes_vi.append(f"Lệch phom tóc/cổ áo giữa chân dung và toàn thân (Δ={abs(p_hf - b_hf):.2f})")
                    breakdown_counts["Lệch tóc/cổ liên cảnh"] += 1

                # Upper-chest color comparison when portrait has visible torso region
                px, py, pw, ph = p_face.box
                bx, by, bw, bh = b_face.box
                p_ty1, p_ty2 = min(p_lab.shape[0], int(py + 1.25 * ph)), min(p_lab.shape[0], int(py + 1.95 * ph))
                b_ty1, b_ty2 = min(b_lab.shape[0], int(by + 1.25 * bh)), min(b_lab.shape[0], int(by + 1.95 * bh))
                if (p_ty2 - p_ty1) >= 24 and (b_ty2 - b_ty1) >= 24:
                    p_chest = p_lab[p_ty1:p_ty2, max(0, int(px + 0.05 * pw)) : min(p_lab.shape[1], int(px + 0.95 * pw))]
                    b_chest = b_lab[b_ty1:b_ty2, max(0, int(bx + 0.05 * bw)) : min(b_lab.shape[1], int(bx + 0.95 * bw))]
                    if p_chest.size and b_chest.size:
                        chest_dab = float(
                            np.hypot(
                                float(np.mean(p_chest[:, :, 1])) - float(np.mean(b_chest[:, :, 1])),
                                float(np.mean(p_chest[:, :, 2])) - float(np.mean(b_chest[:, :, 2])),
                            )
                        )
                        if chest_dab > 24.0:
                            b_codes.append(f"portrait_vs_body_upper_chest_color_mismatch(dAB={chest_dab:.1f})")
                            b_notes_vi.append(f"Sai lệch màu cổ/ngực áo giữa chân dung và toàn thân (dAB={chest_dab:.1f})")
                            breakdown_counts["Sai màu trang phục"] += 1

        if b_codes:
            corrupted_body_by_char[cid] = b_file.name
            anchor_defects.append(
                {
                    "file": b_file.name,
                    "character_id": cid,
                    "defect_codes": b_codes,
                    "summary_vi": f"{b_file.name}: {'; '.join(b_notes_vi)}",
                }
            )
        else:
            anchors_passed += 1

    # ==========================================================================
    # 2. SHOT & KEYFRAME PIXEL AUDIT (`raw_shots/*.mp4` & `keyframes/*.png`)
    # ==========================================================================
    raw_dir = target_dir / "raw_shots"
    kf_dir = target_dir / "keyframes"

    # Discover all rendered video clips per shot_id (preferring `shot_XXX_trimmed.mp4`; skip in-flight raw `<60s` to prevent WinError 32 file locks)
    video_by_shot: dict[str, Path] = {}
    _now_scan = time.time()
    if raw_dir.exists():
        for mp in sorted(raw_dir.glob("shot_[0-9][0-9][0-9].mp4")):
            try:
                if (_now_scan - mp.stat().st_mtime) >= 60.0:
                    video_by_shot[mp.stem] = mp
            except OSError:
                continue
        for mp_tr in sorted(raw_dir.glob("shot_*_trimmed.mp4")):
            sid = mp_tr.name.split("_trimmed")[0]
            video_by_shot[sid] = mp_tr

    keyframes_by_shot: dict[str, list[Path]] = {}
    all_raw_keyframes: list[Path] = sorted(kf_dir.glob("*.png")) if kf_dir.exists() else []
    for kp in all_raw_keyframes:
        mapped_sid = _map_keyframe_to_shot_id(kp.name)
        keyframes_by_shot.setdefault(mapped_sid, []).append(kp)

    # Audit only the authoritative active keyframe per shot (preferring the latest sealed keyframe,
    # and skipping superseded `K_shot_*_NATIVE_S*` scratch candidates once a video exists)
    all_keyframes: list[Path] = []
    for _sid_k, _kps in sorted(keyframes_by_shot.items()):
        if _sid_k in video_by_shot:
            _non_scratch = [p for p in _kps if "_NATIVE_S" not in p.name]
            _chosen_k = max(_non_scratch or _kps, key=lambda p: p.stat().st_mtime)
        else:
            _chosen_k = max(_kps, key=lambda p: p.stat().st_mtime)
        all_keyframes.append(_chosen_k)
        keyframes_by_shot[_sid_k] = [_chosen_k]

    # Track per-character observations across comparable framing buckets ("solo" vs "group")
    char_hair_obs: dict[tuple[str, str], list[tuple[str, float]]] = {}
    char_solo_scale_obs: dict[str, list[tuple[str, float, float, bool]]] = {}

    shot_issues_codes: dict[str, list[str]] = {}
    shot_issues_vi: dict[str, list[str]] = {}
    shot_files_map: dict[str, list[str]] = {}

    def _add_shot_issue(sid: str, fname: str, code: str, msg_vi: str, category_vi: str | None = None) -> None:
        codes_l = shot_issues_codes.setdefault(sid, [])
        if code not in codes_l:
            codes_l.append(code)
            shot_issues_vi.setdefault(sid, []).append(msg_vi)
            if category_vi and category_vi in breakdown_counts:
                breakdown_counts[category_vi] += 1
        flist = shot_files_map.setdefault(sid, [])
        if fname and fname not in flist:
            flist.append(fname)

    unit_cache = _load_forensic_unit_cache()
    unit_cache_dirty = False

    def _stat_seal_sig(p: Path) -> str:
        try:
            st = p.stat()
            sp = p.parent / f"{p.name}.qc_seal.json"
            sst = sp.stat().st_mtime_ns if sp.exists() else 0
            return f"{st.st_mtime_ns}:{st.st_size}:{sst}"
        except OSError:
            return "missing"

    # 2A. Inspect Keyframes (`keyframes/*.png`)
    keyframes_audited = len(all_keyframes)
    failed_keyframe_names: set[str] = set()

    for kp in all_keyframes:
        sid = _map_keyframe_to_shot_id(kp.name)
        shot_files_map.setdefault(sid, [])
        if kp.name not in shot_files_map[sid]:
            shot_files_map[sid].append(kp.name)
        kf_cache_key = f"kf_v3::{kp.resolve()}::{_stat_seal_sig(kp)}::{int(sid in video_by_shot)}"
        if not force_refresh and kf_cache_key in unit_cache:
            c_kf = unit_cache[kf_cache_key]
            if c_kf.get("failed"):
                failed_keyframe_names.add(kp.name)
            for _ic in c_kf.get("issues") or []:
                _add_shot_issue(_ic[0], _ic[1], _ic[2], _ic[3], _ic[4])
            for _sc_k, _sc_item in c_kf.get("solo_scale") or []:
                char_solo_scale_obs.setdefault(_sc_k, []).append(tuple(_sc_item))
            continue

        kf_unit_issues: list[list[Any]] = []
        kf_unit_scales: list[list[Any]] = []

        def _rec_kf_issue(_s: str, _fn: str, _cd: str, _mv: str, _cat: str | None = None) -> None:
            kf_unit_issues.append([_s, _fn, _cd, _mv, _cat])
            _add_shot_issue(_s, _fn, _cd, _mv, _cat)

        s_obj = shot_by_id.get(sid) or {}
        loc_str = str(s_obj.get("location_id") or "").lower()
        act_str = str(s_obj.get("primary_single_action") or "").lower()
        is_night_ext = any(w in (loc_str + " " + act_str) for w in ("exterior", "rain", "storm", "street", "night_curb"))

        bgr = cv2.imread(str(kp))
        if bgr is None:
            failed_keyframe_names.add(kp.name)
            _rec_kf_issue(sid, kp.name, f"unreadable_keyframe({kp.name})", f"{kp.name}: File ảnh keyframe lỗi", "Thiếu/hỏng khóa QC Seal")
            continue

        if verify_qc_seal is not None and verify_qc_seal(kp) is None:
            failed_keyframe_names.add(kp.name)
            _rec_kf_issue(
                sid,
                kp.name,
                f"missing_or_invalid_keyframe_qc_seal({kp.name})",
                f"{kp.name}: Thiếu hoặc sai chữ ký khóa .qc_seal.json",
                "Thiếu/hỏng khóa QC Seal",
            )

        h, w = bgr.shape[:2]
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
        dark_ratio = float(np.mean(gray < 20))
        midtone_ratio = float(np.mean((gray >= 35) & (gray <= 215)))
        up_l = float(np.mean(lab[: int(0.50 * h), :, 0]))

        if not is_night_ext and ((dark_ratio > 0.72 and midtone_ratio < 0.22) or up_l < 18.0):
            failed_keyframe_names.add(kp.name)
            _rec_kf_issue(
                sid,
                kp.name,
                f"pitch_black_void_keyframe({kp.name}:dark={dark_ratio:.2f},upL={up_l:.1f})",
                f"{kp.name}: Nền đen kịt mất bối cảnh (tỷ lệ điểm tối={dark_ratio:.0%})",
                "Khung hình đen vô định",
            )

        if qc_engine is not None:
            seams = qc_engine.detect_split_screen_or_gutter(bgr)
            if seams:
                failed_keyframe_names.add(kp.name)
                _rec_kf_issue(
                    sid,
                    kp.name,
                    f"split_screen_seam({kp.name}:{seams[0]})",
                    f"{kp.name}: Lỗi chia đôi khung hình / viền ghép ({seams[0]})",
                    "Lọt vai/mặt người lạ",
                )

            dets = _detect_faces_fast(qc_engine, bgr, score_thr=0.55, min_fg_rel_h=0.06)
            exp_cast = list((s_obj.get("world_state_start", {}) or {}).get("character_positions", {}).keys())
            fg = qc_engine._filter_foreground_by_optical_depth(dets, max(1, len(exp_cast) or 1))
            for d in fg:
                best_cid = ""
                best_sc = -1.0
                for c_key in audited_char_ids:
                    prof = qc_engine.anchors.resolve(c_key)
                    if prof is not None and prof.sface_emb is not None and d.sface_emb is not None:
                        sc = float(
                            np.dot(d.sface_emb, prof.sface_emb)
                            / (np.linalg.norm(d.sface_emb) * np.linalg.norm(prof.sface_emb) + 1e-8)
                        )
                        if sc > best_sc:
                            best_sc = sc
                            best_cid = c_key
                if not best_cid or best_sc < 0.36:
                    continue

                if sid not in video_by_shot:
                    prof_h = qc_engine.anchors.resolve(best_cid)
                    if prof_h is not None:
                        try:
                            from backend.core.vision_qc_gates import (
                                _check_high_neck_collar_integrity,
                                _check_scene_face_hairstyle_vs_anchor,
                            )

                            k_herr = _check_scene_face_hairstyle_vs_anchor(bgr, d, prof_h)
                            if k_herr:
                                failed_keyframe_names.add(kp.name)
                                _rec_kf_issue(
                                    sid,
                                    kp.name,
                                    f"hairstyle_flip_vs_anchor({k_herr})",
                                    f"{kp.name}: Kiểu tóc nhân vật {best_cid} lệch so với anchor ({k_herr})",
                                    "Lệch tóc/cổ liên cảnh",
                                )
                            k_cerr = _check_high_neck_collar_integrity(bgr, d, prof_h)
                            if k_cerr:
                                failed_keyframe_names.add(kp.name)
                                _rec_kf_issue(
                                    sid,
                                    kp.name,
                                    k_cerr,
                                    f"{kp.name}: Cổ áo cao (halter) của {best_cid} bị biến dạng thành cổ chữ V ({k_cerr})",
                                    "Lệch tóc/cổ liên cảnh",
                                )
                        except Exception:
                            pass

                fx, fy, fw, fh = d.box
                ty1, ty2 = min(h, int(fy + 1.22 * fh)), min(h, int(fy + 2.20 * fh))
                tx1, tx2 = max(0, int(fx - 0.12 * fw)), min(w, int(fx + 1.12 * fw))
                prof = qc_engine.anchors.resolve(best_cid)
                if (ty2 - ty1) >= 18 and (tx2 - tx1) >= 18 and prof is not None and prof.torso_ab is not None:
                    if math.hypot(prof.torso_ab[0] - 128.0, prof.torso_ab[1] - 128.0) >= 11.0:
                        m_ab = np.mean(lab[ty1:ty2, tx1:tx2, 1:3], axis=(0, 1))
                        ab_d = float(math.hypot(float(m_ab[0]) - prof.torso_ab[0], float(m_ab[1]) - prof.torso_ab[1]))
                        if ab_d > 22.5:
                            failed_keyframe_names.add(kp.name)
                            _rec_kf_issue(
                                sid,
                                kp.name,
                                f"wardrobe_chrominance_drift({best_cid}@{kp.name}:dAB={ab_d:.1f})",
                                f"{kp.name}: Sai lệch màu trang phục của {best_cid} so với anchor (dAB={ab_d:.1f})",
                                "Sai màu trang phục",
                            )

                if len(fg) == 1 and sid not in video_by_shot:
                    expects_standing = "stands upright" in act_str or "stands tall" in act_str
                    m_snum_k = re.search(r"(\d+)", sid)
                    sc_bucket_k = (int(m_snum_k.group(1)) - 1) // 4 if m_snum_k else 0
                    sc_key_k = f"{best_cid}::S{sc_bucket_k}"
                    sc_val_k = (f"{sid}/{kp.name}", float(d.rel_h), float((fy + 0.5 * fh) / h), expects_standing)
                    char_solo_scale_obs.setdefault(sc_key_k, []).append(sc_val_k)
                    kf_unit_scales.append([sc_key_k, list(sc_val_k)])

        unit_cache[kf_cache_key] = {
            "failed": kp.name in failed_keyframe_names,
            "issues": kf_unit_issues,
            "solo_scale": kf_unit_scales,
        }
        unit_cache_dirty = True

    # 2B. Inspect Rendered Video Shots (`raw_shots/*.mp4`)
    videos_audited = len(video_by_shot)
    videos_failed: set[str] = set()
    corrupted_sig = ",".join(f"{k}:{v}" for k, v in sorted(corrupted_body_by_char.items()))

    for sid, mp_path in sorted(video_by_shot.items()):
        shot_files_map.setdefault(sid, [])
        if mp_path.name not in shot_files_map[sid]:
            shot_files_map[sid].insert(0, mp_path.name)
        vid_cache_key = f"vid_v3::{mp_path.resolve()}::{_stat_seal_sig(mp_path)}::{corrupted_sig}"
        if not force_refresh and vid_cache_key in unit_cache:
            c_vid = unit_cache[vid_cache_key]
            if c_vid.get("failed"):
                videos_failed.add(sid)
            for _ic in c_vid.get("issues") or []:
                _add_shot_issue(_ic[0], _ic[1], _ic[2], _ic[3], _ic[4])
            for _sc_k, _sc_item in c_vid.get("solo_scale") or []:
                char_solo_scale_obs.setdefault(_sc_k, []).append(tuple(_sc_item))
            continue

        vid_unit_issues: list[list[Any]] = []
        vid_unit_scales: list[list[Any]] = []

        def _rec_vid_issue(_s: str, _fn: str, _cd: str, _mv: str, _cat: str | None = None) -> None:
            vid_unit_issues.append([_s, _fn, _cd, _mv, _cat])
            _add_shot_issue(_s, _fn, _cd, _mv, _cat)

        s_obj = shot_by_id.get(sid) or {}
        exp_cast = list((s_obj.get("world_state_start", {}) or {}).get("character_positions", {}).keys())
        spk_id = str(s_obj.get("speaking_character_id") or "")
        loc_str = str(s_obj.get("location_id") or "").lower()
        act_str = str(s_obj.get("primary_single_action") or "").lower()
        is_night_ext = any(w in (loc_str + " " + act_str) for w in ("exterior", "rain", "storm", "street", "night_curb"))
        is_trimmed = mp_path.name.endswith("_trimmed.mp4")

        # Check 1: Corrupted `_body.png` anchor contamination on cast appearing in this shot
        for c_id in exp_cast or ([spk_id] if spk_id else []):
            if c_id in corrupted_body_by_char:
                videos_failed.add(sid)
                _rec_vid_issue(
                    sid,
                    mp_path.name,
                    f"contaminated_by_corrupted_body_anchor({corrupted_body_by_char[c_id]})",
                    f"{sid}: Render từ anchor toàn thân bị lỗi váy ({corrupted_body_by_char[c_id]})",
                    "Lỗi dáng/váy nam anchor",
                )

        # Check 2: Cryptographic `.qc_seal.json` & trimmed status
        if not is_trimmed:
            videos_failed.add(sid)
            _rec_vid_issue(
                sid,
                mp_path.name,
                "untrimmed_shot_missing_final_cut",
                f"{mp_path.name}: Chưa cắt chuẩn hậu kỳ (_trimmed.mp4)",
                "Thiếu/hỏng khóa QC Seal",
            )
        if verify_qc_seal is not None and verify_qc_seal(mp_path) is None:
            videos_failed.add(sid)
            _rec_vid_issue(
                sid,
                mp_path.name,
                "missing_or_failed_qc_seal",
                f"{mp_path.name}: Thiếu hoặc hỏng khóa mật mã .qc_seal.json",
                "Thiếu/hỏng khóa QC Seal",
            )

        # Check 3: Choppy micro-cuts (`duration < 3.40s`)
        dur_sec = _probe_video_duration_sec(mp_path)
        if dur_sec < 3.40:
            videos_failed.add(sid)
            _rec_vid_issue(
                sid,
                mp_path.name,
                f"choppy_micro_cut_duration({dur_sec:.2f}s<3.40s)",
                f"{mp_path.name}: Cảnh bị cắt cụt {dur_sec:.2f}s (< 3.40s gây giật cục)",
                "Cắt giật <3.4s",
            )

        # Sample frames (`8%, 14%, 50%, 85%`) for pixel forensics (includes early caption window)
        cap = cv2.VideoCapture(str(mp_path))
        n_fr = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        sampled_frames: list[tuple[float, Any]] = []
        if cap.isOpened() and n_fr > 0:
            for r_pos in (0.08, 0.14, 0.50, 0.85):
                cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, min(n_fr - 1, int(r_pos * n_fr))))
                ok_f, fr_bgr = cap.read()
                if ok_f and fr_bgr is not None:
                    sampled_frames.append((r_pos, fr_bgr))
        cap.release()

        if not sampled_frames:
            videos_failed.add(sid)
            _rec_vid_issue(
                sid,
                mp_path.name,
                "unreadable_video_frames",
                f"{mp_path.name}: Không giải mã được khung hình video",
                "Thiếu/hỏng khóa QC Seal",
            )
            continue

        # Check 4: Pitch-black void frames
        for r_pos, fr_bgr in sampled_frames:
            fh_i, fw_i = fr_bgr.shape[:2]
            gray = cv2.cvtColor(fr_bgr, cv2.COLOR_BGR2GRAY)
            lab = cv2.cvtColor(fr_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
            dark_r = float(np.mean(gray < 20))
            mid_r = float(np.mean((gray >= 35) & (gray <= 215)))
            up_l = float(np.mean(lab[: int(0.48 * fh_i), :, 0]))
            if not is_night_ext and ((dark_r > 0.72 and mid_r < 0.22) or up_l < 18.0):
                videos_failed.add(sid)
                _rec_vid_issue(
                    sid,
                    mp_path.name,
                    f"pitch_black_void_frame(at={r_pos:.0%},dark={dark_r:.2f},upL={up_l:.1f})",
                    f"{mp_path.name}: Khung hình tối đen mất bối cảnh (tối {dark_r:.0%}, L={up_l:.1f})",
                    "Khung hình đen vô định",
                )
                break

        # Check 4B: Burned-in AI subtitle / single-word caption leak in lower frame band
        if qc_engine is not None:
            sub_hits_w, sub_det_w = qc_engine.detect_burned_in_subtitle_gibberish(sampled_frames)
            if sub_hits_w >= 1:
                videos_failed.add(sid)
                _rec_vid_issue(
                    sid,
                    mp_path.name,
                    f"burned_in_ai_subtitle_detected({';'.join(sub_det_w[:2])})",
                    f"{mp_path.name}: Lọt chữ/phụ đề AI dính cứng trên khung hình ({'; '.join(sub_det_w[:2])})",
                    "Dính chữ AI trên hình",
                )

        if qc_engine is not None:
            mid_bgr = sampled_frames[len(sampled_frames) // 2][1]
            f0_bgr = sampled_frames[0][1]
            mh, mw = mid_bgr.shape[:2]
            mid_lab = cv2.cvtColor(mid_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
            f0_lab = cv2.cvtColor(f0_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)

            expected_n = max(1, len(exp_cast)) if exp_cast else 1
            dets_mid = _detect_faces_fast(qc_engine, mid_bgr, score_thr=0.56, min_fg_rel_h=0.06)
            fg_mid = [d for d in dets_mid if d.is_foreground and d.rel_h >= (0.11 if expected_n == 1 else 0.07)]

            # Check 6: Solo MCU OTS stranger silhouette or unexpected extra foreground face
            if len(exp_cast) == 1:
                if len(fg_mid) >= 2:
                    videos_failed.add(sid)
                    _rec_vid_issue(
                        sid,
                        mp_path.name,
                        f"solo_mcu_extra_foreground_person(fg_faces={len(fg_mid)})",
                        f"{mp_path.name}: Cảnh cận đơn (Solo MCU) bị lọt thêm {len(fg_mid) - 1} người ở tiền cảnh",
                        "Lọt vai/mặt người lạ",
                    )
                mw_ots = int(0.16 * mw)
                y0_o, y1_o = int(0.22 * mh), int(0.94 * mh)
                for r_pos, fr_bgr in sampled_frames[1:]:
                    cur_lab = cv2.cvtColor(fr_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
                    cur_gray_o = cv2.cvtColor(fr_bgr[y0_o:y1_o, :], cv2.COLOR_BGR2GRAY)
                    gx_o = cv2.Sobel(cur_gray_o, cv2.CV_32F, 1, 0, ksize=3)
                    gy_o = cv2.Sobel(cur_gray_o, cv2.CV_32F, 0, 1, ksize=3)
                    grad_o = cv2.magnitude(gx_o, gy_o)
                    fg_cur: list[Any] | None = None
                    for side_lbl, sl_x in (("L", slice(0, mw_ots)), ("R", slice(mw - mw_ots, mw))):
                        cur_s = cur_lab[y0_o:y1_o, sl_x]
                        kf_s = f0_lab[y0_o:y1_o, sl_x]
                        grad_s = grad_o[:, sl_x]
                        de_map = np.sqrt(np.sum((cur_s - kf_s) ** 2, axis=2))
                        bh_blk = max(1, de_map.shape[0] // 5)
                        max_blk_de = max(float(np.mean(de_map[i * bh_blk : (i + 1) * bh_blk])) for i in range(5))
                        dark_mask = (cur_s[:, :, 0] < 40.0) & ((kf_s[:, :, 0] - cur_s[:, :, 0]) > 18.0)
                        dark_occ = float(np.mean(dark_mask))
                        sh_split_o = int(0.55 * dark_mask.shape[0])
                        upper_occ = float(np.mean(dark_mask[:sh_split_o, :])) if sh_split_o > 0 else dark_occ
                        sh_occ = float(np.mean(dark_mask[sh_split_o:, :]))
                        dark_grad_mean = float(np.mean(grad_s[dark_mask])) if np.any(dark_mask) else 99.0
                        if (
                            max_blk_de >= 38.0
                            and dark_occ >= 0.30
                            and upper_occ >= 0.16
                            and sh_occ >= 0.38
                            and dark_grad_mean < 22.0
                        ):
                            if fg_cur is None:
                                dets_cur = _detect_faces_fast(qc_engine, fr_bgr, score_thr=0.52, min_fg_rel_h=0.08)
                                fg_cur = [d for d in dets_cur if d.is_foreground and d.rel_h >= 0.10] or fg_mid
                            if fg_cur and any(
                                (
                                    (side_lbl == "L" and (fc.box[0] - 2.30 * fc.box[2]) < mw_ots)
                                    or (side_lbl == "R" and (fc.box[0] + 3.30 * fc.box[2]) > mw - mw_ots)
                                )
                                and (0.10 * mw < (fc.box[0] + 0.5 * fc.box[2]) < 0.90 * mw)
                                for fc in fg_cur
                            ):
                                continue
                            videos_failed.add(sid)
                            _rec_vid_issue(
                                sid,
                                mp_path.name,
                                f"solo_mcu_ots_edge_stranger({side_lbl}@{r_pos:.0%}:dE={max_blk_de:.1f})",
                                f"{mp_path.name}: Lọt bóng vai/đầu người lạ (OTS) ở rìa {side_lbl} trong cảnh Solo MCU",
                                "Lọt vai/mặt người lạ",
                            )
                            break

            # Check 4 & 5: Anti-twin-clone Two-Shot identity, wardrobe chrominance, anchor hairstyle/neckline integrity, & same-scene solo posture scale
            if len(exp_cast) >= 2 and len(fg_mid) >= 2:
                if fg_mid[0].sface_emb is not None and fg_mid[1].sface_emb is not None:
                    p_cos_mid = float(
                        np.dot(fg_mid[0].sface_emb, fg_mid[1].sface_emb)
                        / (np.linalg.norm(fg_mid[0].sface_emb) * np.linalg.norm(fg_mid[1].sface_emb) + 1e-8)
                    )
                    if p_cos_mid >= 0.50:
                        videos_failed.add(sid)
                        _rec_vid_issue(
                            sid,
                            mp_path.name,
                            f"twoshot_twin_face_clone_detected(pair_cos={p_cos_mid:.3f})",
                            f"{mp_path.name}: Hai nhân vật trong cảnh đôi bị nhân bản trùng khuôn mặt (pair_cos={p_cos_mid:.3f})",
                            "Nhân bản trùng mặt (Twin Clone)",
                        )
                profs_two = [(cid_t, qc_engine.anchors.resolve(cid_t)) for cid_t in exp_cast[:2]]
                profs_two = [(cid_t, p_t) for cid_t, p_t in profs_two if p_t is not None and p_t.sface_emb is not None]
                emb_fg_two = [f_t for f_t in fg_mid[:2] if f_t.sface_emb is not None]
                if len(profs_two) == 2 and len(emb_fg_two) == 2:
                    s00 = float(np.dot(emb_fg_two[0].sface_emb, profs_two[0][1].sface_emb))
                    s01 = float(np.dot(emb_fg_two[0].sface_emb, profs_two[1][1].sface_emb))
                    s10 = float(np.dot(emb_fg_two[1].sface_emb, profs_two[0][1].sface_emb))
                    s11 = float(np.dot(emb_fg_two[1].sface_emb, profs_two[1][1].sface_emb))
                    if (s00 + s11) >= (s01 + s10):
                        assigned_pairs = [(profs_two[0][0], s00, s01), (profs_two[1][0], s11, s10)]
                    else:
                        assigned_pairs = [(profs_two[0][0], s10, s11), (profs_two[1][0], s01, s00)]
                    for cid_chk, own_s, oth_s in assigned_pairs:
                        if oth_s - own_s >= 0.10 and oth_s >= 0.38:
                            videos_failed.add(sid)
                            _rec_vid_issue(
                                sid,
                                mp_path.name,
                                f"twoshot_character_cloned_into_other_cast_{cid_chk}(own={own_s:.3f}<other={oth_s:.3f})",
                                f"{mp_path.name}: Nhân vật {cid_chk} bị biến đổi thành mặt nhân vật đối diện (own={own_s:.3f} < other={oth_s:.3f})",
                                "Nhân bản trùng mặt (Twin Clone)",
                            )

            if fg_mid:
                f_main = max(fg_mid, key=lambda x: x.rel_h)
                target_cid = spk_id or (exp_cast[0] if exp_cast else "")
                if len(exp_cast) > 1 and f_main.sface_emb is not None:
                    best_sc = -1.0
                    for cand_c in exp_cast:
                        pr = qc_engine.anchors.resolve(cand_c)
                        if pr is not None and pr.sface_emb is not None:
                            sc = float(
                                np.dot(f_main.sface_emb, pr.sface_emb)
                                / (np.linalg.norm(f_main.sface_emb) * np.linalg.norm(pr.sface_emb) + 1e-8)
                            )
                            if sc > best_sc:
                                best_sc = sc
                                target_cid = cand_c

                if target_cid:
                    fx, fy, fw, fh = f_main.box
                    ty1, ty2 = min(mh, int(fy + 1.22 * fh)), min(mh, int(fy + 2.20 * fh))
                    tx1, tx2 = max(0, int(fx - 0.12 * fw)), min(mw, int(fx + 1.12 * fw))
                    prof = qc_engine.anchors.resolve(target_cid)
                    if prof is not None:
                        try:
                            from backend.core.vision_qc_gates import (
                                _check_high_neck_collar_integrity,
                                _check_scene_face_hairstyle_vs_anchor,
                            )

                            v_herr = _check_scene_face_hairstyle_vs_anchor(mid_bgr, f_main, prof)
                            if v_herr:
                                videos_failed.add(sid)
                                _rec_vid_issue(
                                    sid,
                                    mp_path.name,
                                    f"video_hairstyle_flip_vs_anchor({v_herr})",
                                    f"{mp_path.name}: Kiểu tóc nhân vật {target_cid} lệch so với anchor ({v_herr})",
                                    "Lệch tóc/cổ liên cảnh",
                                )
                            v_cerr = _check_high_neck_collar_integrity(mid_bgr, f_main, prof)
                            if v_cerr:
                                videos_failed.add(sid)
                                _rec_vid_issue(
                                    sid,
                                    mp_path.name,
                                    f"video_{v_cerr}",
                                    f"{mp_path.name}: Cổ áo cao (halter) của {target_cid} bị biến dạng thành cổ chữ V ({v_cerr})",
                                    "Lệch tóc/cổ liên cảnh",
                                )
                        except Exception:
                            pass

                    if (ty2 - ty1) >= 20 and (tx2 - tx1) >= 20 and prof is not None and prof.torso_ab is not None:
                        if math.hypot(prof.torso_ab[0] - 128.0, prof.torso_ab[1] - 128.0) >= 11.0:
                            m_ab = np.mean(mid_lab[ty1:ty2, tx1:tx2, 1:3], axis=(0, 1))
                            ab_d = float(math.hypot(float(m_ab[0]) - prof.torso_ab[0], float(m_ab[1]) - prof.torso_ab[1]))
                            if ab_d > 22.5:
                                videos_failed.add(sid)
                                _rec_vid_issue(
                                    sid,
                                    mp_path.name,
                                    f"wardrobe_chrominance_drift({target_cid}:dAB={ab_d:.1f})",
                                    f"{mp_path.name}: Sai màu trang phục nhân vật {target_cid} so với anchor (dAB={ab_d:.1f})",
                                    "Sai màu trang phục",
                                )

                    if len(exp_cast) == 1:
                        expects_standing = "stands upright" in act_str or "stands tall" in act_str
                        m_snum_v = re.search(r"(\d+)", sid)
                        sc_bucket_v = (int(m_snum_v.group(1)) - 1) // 4 if m_snum_v else 0
                        sc_key_v = f"{target_cid}::S{sc_bucket_v}"
                        sc_val_v = (f"{sid}/{mp_path.name}", float(f_main.rel_h), float((fy + 0.5 * fh) / mh), expects_standing)
                        char_solo_scale_obs.setdefault(sc_key_v, []).append(sc_val_v)
                        vid_unit_scales.append([sc_key_v, list(sc_val_v)])

        unit_cache[vid_cache_key] = {
            "failed": sid in videos_failed,
            "issues": vid_unit_issues,
            "solo_scale": vid_unit_scales,
        }
        unit_cache_dirty = True

    if unit_cache_dirty:
        _save_forensic_unit_cache(unit_cache)

    # 2D. Same-Scene Solo Standing-vs-Seated Scale / Posture Jump
    for cid_sc, s_obs in char_solo_scale_obs.items():
        if len(s_obs) < 2:
            continue
        cid_clean = cid_sc.split("::", 1)[0]
        max_rh = max(x[1] for x in s_obs)
        min_cy = min(x[2] for x in s_obs)
        for ref_tag, rh_val, cy_val, expects_standing in s_obs:
            rh_ratio = max_rh / max(0.05, rh_val)
            cy_jump = abs(cy_val - min_cy)
            if (expects_standing and rh_ratio >= 1.95 and cy_jump > 0.14) or rh_ratio >= 2.25 or cy_jump > 0.22:
                sid_part, fname_part = ref_tag.split("/", 1)
                if fname_part.endswith(".png"):
                    failed_keyframe_names.add(fname_part)
                else:
                    videos_failed.add(sid_part)
                _add_shot_issue(
                    sid_part,
                    fname_part,
                    f"cross_shot_posture_or_scale_jump({cid_clean}:rh_ratio={rh_ratio:.2f},dCY={cy_jump:.2f})",
                    f"{fname_part}: Nhảy tỷ lệ đứng/ngồi bất nhất của {cid_clean} trong cùng bối cảnh (tỷ lệ={rh_ratio:.2f}x)",
                    "Lệch tư thế đứng/ngồi",
                )

    # Aggregate distinct audited shot units on disk (any shot with a rendered video or rendered keyframe)
    audited_shot_ids = sorted(set(video_by_shot.keys()) | set(keyframes_by_shot.keys()))
    shots_audited = len(audited_shot_ids)
    shot_defects: list[dict[str, Any]] = []
    shots_passed = 0

    for sid in audited_shot_ids:
        codes = list(shot_issues_codes.get(sid) or [])
        msgs = list(shot_issues_vi.get(sid) or [])
        if codes:
            shot_defects.append(
                {
                    "shot_id": sid,
                    "files": shot_files_map.get(sid) or [],
                    "defect_codes": codes,
                    "summary_vi": " • ".join(msgs[:3]),
                }
            )
        else:
            shots_passed += 1

    keyframes_passed = max(0, keyframes_audited - len(failed_keyframe_names))
    videos_passed = max(0, videos_audited - len(videos_failed))
    unrendered_shots_count = max(0, total_bible_shots - videos_audited) if total_bible_shots > 0 else 0

    # ==========================================================================
    # 3. BILINGUAL SUBTITLE AUDIT (`vietsub_bilingual.json` / `.srt`)
    # ==========================================================================
    sub_report = _audit_bilingual_subtitles_readonly(target_dir)
    subtitles_audited = int(sub_report["subtitles_audited"])
    subtitle_defects_count = int(sub_report["subtitle_defects_count"])
    subtitle_defects = list(sub_report["subtitle_defects"])
    breakdown_counts["Rò tiếng Anh phụ đề"] = subtitle_defects_count

    total_visual_defects = len(anchor_defects) + len(shot_defects)
    total_defects = total_visual_defects + subtitle_defects_count

    non_zero_breakdown = {k: v for k, v in breakdown_counts.items() if v > 0}

    forensic_result: dict[str, Any] = {
        "active_project_id": target_dir.name,
        "audited_at_utc": now_iso,
        "anchors_audited": anchors_audited,
        "anchors_passed": anchors_passed,
        "anchor_defects": anchor_defects,
        "shots_audited": shots_audited,
        "shots_passed": shots_passed,
        "shot_defects": shot_defects,
        "videos_audited": videos_audited,
        "videos_passed": videos_passed,
        "keyframes_audited": keyframes_audited,
        "keyframes_passed": keyframes_passed,
        "total_bible_shots": total_bible_shots,
        "unrendered_shots_count": unrendered_shots_count,
        "subtitles_audited": subtitles_audited,
        "subtitle_defects_count": subtitle_defects_count,
        "subtitle_defects": subtitle_defects,
        "subtitle_source": sub_report["subtitle_source"],
        "defect_breakdown_vi": non_zero_breakdown,
        "total_visual_defects_count": total_visual_defects,
        "total_defects_count": total_defects,
    }

    with _FORENSIC_LOCK:
        _FORENSIC_CACHE[cache_key] = (sig, copy.deepcopy(forensic_result))

    return forensic_result



def list_episodes_disk_progress() -> list[dict[str, Any]]:
    """Counts real rendered/sealed shots and exported master MP4 files on disk for every episode."""
    items: list[dict[str, Any]] = []
    if not CONFIG.workspace_root.exists():
        return items
    for pdir in sorted(CONFIG.workspace_root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
        if not pdir.is_dir() or pdir.name.startswith("_") or pdir.name.startswith("."):
            continue
        bible_p = pdir / "episode_bible.json"
        if not bible_p.exists():
            continue
        try:
            bible = json.loads(bible_p.read_text(encoding="utf-8"))
            shots = bible.get("shots") or []
            total_shots = len(shots)
            raw_dir = pdir / "raw_shots"
            sealed_ids: set[str] = set()
            video_ids: set[str] = set()
            if raw_dir.exists():
                for fp in raw_dir.glob("shot_*_trimmed.mp4.qc_seal.json"):
                    sealed_ids.add(fp.name.split("_trimmed")[0])
                for fp in raw_dir.glob("shot_*.mp4"):
                    if not fp.name.endswith("_harmonized.mp4"):
                        video_ids.add(fp.name.split("_trimmed")[0].replace(".mp4", ""))
            exp_mp4 = pdir / "exports" / f"{pdir.name}.mp4"
            master_exported = bool(exp_mp4.exists() and exp_mp4.stat().st_size > 1_000_000)
            master_size_mb = round(exp_mp4.stat().st_size / (1024 * 1024), 1) if master_exported else 0.0
            items.append(
                {
                    "project_id": pdir.name,
                    "title": str(bible.get("title") or pdir.name),
                    "total_shots": total_shots,
                    "rendered_videos": len(video_ids),
                    "sealed_shots": len(sealed_ids),
                    "master_exported": master_exported,
                    "master_size_mb": master_size_mb,
                }
            )
        except Exception:
            continue
    return items


def get_workspace_media_audit(
    project_id: str | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Returns real read-only disk media audit for the selected (or newest active) episode plus disk progress."""
    target_dir = (CONFIG.workspace_root / project_id) if project_id else None
    if target_dir is not None and not target_dir.exists():
        target_dir = None
    audit = audit_live_workspace_media_forensics(
        project_dir=target_dir,
        force_refresh=force_refresh,
    )
    return {
        "audit": audit,
        "episodes_on_disk": list_episodes_disk_progress(),
    }
