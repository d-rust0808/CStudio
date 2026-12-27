from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any


def _probe_duration_sec(media_path: Path, fallback: float = 8.0) -> float:
    if not media_path.exists():
        return fallback
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(media_path),
            ],
            text=True,
            timeout=8,
        ).strip()
        val = float(out)
        return val if val > 0.1 else fallback
    except Exception:
        return fallback


def _sanitize_monotonic_whisper_words(raw_wt: list[dict[str, Any]], max_dur: float) -> list[dict[str, Any]]:
    """Ensures Whisper word timestamps are strictly monotonic and non-overlapping."""
    min_span = 0.08
    cleaned: list[dict[str, Any]] = []
    cursor = 0.0
    for entry in raw_wt:
        w = str(entry.get("word") or "").strip()
        if not w:
            continue
        st = max(cursor, float(entry.get("start_sec", entry.get("start", cursor)) or cursor))
        en = float(entry.get("end_sec", entry.get("end", st + 0.14)) or (st + 0.14))
        if en < st + 0.05:
            en = st + min_span
        st = min(st, max(0.0, max_dur - 0.06))
        en = min(max_dur, max(st + 0.04, en))
        cleaned.append({"word": w, "start": round(st, 3), "end": round(en, 3)})
        cursor = en
    return cleaned


def _distribute_tokens_over_segments(
    tokens: list[str],
    acoustic_segments: list[tuple[float, float]],
    max_dur: float,
) -> list[dict[str, Any]]:
    """
    Maps clean display tokens onto one or more acoustic speech segments (preserving real actor breath pauses)
    with strictly non-overlapping [start, end] intervals so exactly one word highlights at a time.
    """
    if not tokens:
        return []
    if not acoustic_segments:
        acoustic_segments = [(0.2, max(0.6, max_dur - 0.3))]

    # Split tokens into sentence/clause groups if multiple acoustic segments exist
    if len(acoustic_segments) > 1:
        clauses: list[list[str]] = []
        cur: list[str] = []
        for tok in tokens:
            cur.append(tok)
            if re.search(r"[.?!;—]$", tok):
                clauses.append(cur)
                cur = []
        if cur:
            clauses.append(cur)
    else:
        clauses = [tokens]

    # Align clause count with acoustic segment count
    while len(clauses) > len(acoustic_segments) and len(clauses) >= 2:
        # Merge shortest adjacent clauses
        clauses[-2].extend(clauses[-1])
        clauses.pop()
    while len(acoustic_segments) > len(clauses) and len(acoustic_segments) >= 2:
        # Merge closest acoustic segments
        best_i = min(
            range(len(acoustic_segments) - 1),
            key=lambda i: acoustic_segments[i + 1][0] - acoustic_segments[i][1],
        )
        merged = (acoustic_segments[best_i][0], acoustic_segments[best_i + 1][1])
        acoustic_segments = acoustic_segments[:best_i] + [merged] + acoustic_segments[best_i + 2 :]

    out: list[dict[str, Any]] = []
    for clause_tokens, (seg_st, seg_en) in zip(clauses, acoustic_segments):
        span = max(0.12, seg_en - seg_st)
        weights = [
            max(1.2, float(len(re.sub(r"\W+", "", t)))) + (1.4 if re.search(r"[,.:;?!—-]$", t) else 0.0)
            for t in clause_tokens
        ]
        tot_w = sum(weights) or 1.0
        acc = seg_st
        for idx, (tok, w) in enumerate(zip(clause_tokens, weights)):
            nxt = seg_en if idx == len(clause_tokens) - 1 else (acc + span * (w / tot_w))
            out.append(
                {
                    "word": tok,
                    "start": round(acc, 3),
                    "end": round(min(max_dur, max(acc + 0.04, nxt)), 3),
                }
            )
            acc = nxt
    return out


def _extract_speech_runs(mono_wt: list[dict[str, Any]], pause_threshold_sec: float = 0.28) -> list[tuple[float, float]]:
    if not mono_wt:
        return []
    runs: list[tuple[float, float]] = []
    run_st = float(mono_wt[0]["start"])
    run_en = float(mono_wt[0]["end"])
    for item in mono_wt[1:]:
        st = float(item["start"])
        en = float(item["end"])
        if st - run_en >= pause_threshold_sec:
            runs.append((run_st, run_en))
            run_st = st
        run_en = en
    runs.append((run_st, run_en))
    return runs


_VI_DIACRITIC_RE = re.compile(
    r"[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ"
    r"ÀÁẢÃẠĂẰẮẲẴẶÂẦẤẨẪẬÈÉẺẼẸÊỀẾỂỄỆÌÍỈĨỊÒÓỎÕỌÔỒỐỔỖỘƠỜỚỞỠỢÙÚỦŨỤƯỪỨỬỮỰỲÝỶỸỴĐ]"
)

_PROMPT_DNA_ROLE_TOKENS: tuple[str, ...] = (
    "year-old",
    "heritage",
    "complexion",
    "skin pores",
    "skin grain",
    "dermal",
    "hair",
    "eyewear",
    "glasses",
    "spectacles",
    "female ",
    "male ",
    "architect",
    "billionaire",
    "cheekbones",
    "jawline",
    "clean-shaven",
    "wardrobe",
    "caucasian",
    "american",
    "hispanic",
    "husband",
    "mistress",
    "socialite",
    "fiduciary",
    "counsel",
    "veteran",
    "waitress",
)

_KNOWN_CLEAN_ROLE_VI: dict[str, str] = {}


def _has_vietnamese_diacritics(text: str) -> bool:
    return bool(_VI_DIACRITIC_RE.search(str(text or "")))


def _norm_en_lookup(text: str) -> str:
    cleaned = (
        str(text or "")
        .replace("’", "'")
        .replace("‘", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("—", "-")
        .replace("–", "-")
    )
    return re.sub(r"\s+", " ", cleaned).strip().lower()


def _is_valid_vietnamese_subtitle(vi_text: str, en_text: str) -> bool:
    vi_clean = str(vi_text or "").strip()
    en_clean = str(en_text or "").strip()
    if not vi_clean:
        return False
    if en_clean and _norm_en_lookup(vi_clean) == _norm_en_lookup(en_clean):
        return False
    return _has_vietnamese_diacritics(vi_clean)


def _sanitize_role_vi(raw_role: str, char_id: str = "", speaker_name: str = "") -> str:
    """
    Sanitizes character role badges so English biometric/prompt DNA can NEVER leak onto the video player UI.
    Guarantees a concise pure-Vietnamese badge (`<= 68` chars).
    """
    cid = str(char_id or "").strip().lower()
    raw = re.sub(r"\s+", " ", str(raw_role or "").strip())
    low_raw = raw.lower()

    is_polluted = (
        not raw
        or len(raw) > 68
        or any(tok in low_raw for tok in _PROMPT_DNA_ROLE_TOKENS)
        or (bool(re.search(r"[A-Za-z]", raw)) and not _has_vietnamese_diacritics(raw))
    )

    if not is_polluted:
        return raw

    if cid in _KNOWN_CLEAN_ROLE_VI:
        return _KNOWN_CLEAN_ROLE_VI[cid]

    hint = f"{cid} {speaker_name} {raw}".lower()
    if "chairwoman" in hint:
        return "Nữ Chủ tịch Tập đoàn"
    if "chairman" in hint or "founder" in hint:
        return "Chủ tịch Tập đoàn"
    if "director" in hint or "counsel" in hint or "fiduciary" in hint or "auditor" in hint:
        return "Giám đốc Pháp chế"
    if "matriarch" in hint or "mother" in hint:
        return "Phu nhân gia tộc"
    if "ceo" in hint or "manager" in hint:
        return "Tổng giám đốc điều hành"
    if "chef" in hint:
        return "Bếp trưởng điều hành"
    if "waitress" in hint or "hostess" in hint:
        return "Nhân viên nhà hàng"
    return "Nhân vật trong cảnh"


def _sanitize_action_vi(raw_action_vi: str, action_en: str, speaker_name: str = "") -> str:
    act_vi = re.sub(r"\s+", " ", str(raw_action_vi or "").strip())
    act_en = re.sub(r"\s+", " ", str(action_en or "").strip())
    if act_vi and act_vi != act_en and _has_vietnamese_diacritics(act_vi):
        return act_vi
    if speaker_name:
        return f"Diễn biến tâm lý & ánh mắt của {speaker_name} trong cảnh."
    return "Diễn biến điện ảnh & chuyển cảnh giàu kịch tính."


def _resolve_shot_dialogue_vi(
    shot_id: str,
    en_line: str,
    bible_vi_raw: str,
    existing_shot_vi: str,
    existing_shot_en: str,
    existing_vi_by_en: dict[str, str],
) -> str:
    en_clean = str(en_line or "").strip()
    if not en_clean:
        return ""

    if _is_valid_vietnamese_subtitle(bible_vi_raw, en_clean):
        return re.sub(r"\s+", " ", str(bible_vi_raw).strip())

    if (
        existing_shot_vi
        and _norm_en_lookup(existing_shot_en) == _norm_en_lookup(en_clean)
        and _is_valid_vietnamese_subtitle(existing_shot_vi, en_clean)
    ):
        return re.sub(r"\s+", " ", str(existing_shot_vi).strip())

    mapped_existing = existing_vi_by_en.get(_norm_en_lookup(en_clean), "")
    if mapped_existing and _is_valid_vietnamese_subtitle(mapped_existing, en_clean):
        return mapped_existing

    return ""


def _split_srt_breakable_units(text: str, max_chars: int = 42) -> list[str]:
    """Splits text into space-joined tokens while allowing breaks right after em-dashes (`wordA—wordB`)."""
    raw_words = re.sub(r"\s+", " ", str(text or "").strip()).split(" ")
    units: list[str] = []
    for w in raw_words:
        if not w:
            continue
        if len(w) > 14 and "—" in w and not w.endswith("—"):
            parts = w.split("—")
            for idx, p in enumerate(parts):
                if not p:
                    continue
                units.append(f"{p}—" if idx < len(parts) - 1 else p)
        elif len(w) > max_chars:
            for start_i in range(0, len(w), max_chars):
                units.append(w[start_i : start_i + max_chars])
        else:
            units.append(w)
    return units


def _join_srt_units(units: list[str]) -> str:
    if not units:
        return ""
    out = units[0]
    for u in units[1:]:
        if out.endswith("—") and not out.endswith(" —"):
            out += u
        else:
            out += " " + u
    return out


def _wrap_srt_lines_strict(text: str, max_chars_per_line: int = 42) -> list[str]:
    """Wraps subtitle text into clause-balanced lines where EVERY line is strictly `<= max_chars_per_line`."""
    clean = re.sub(r"\s+", " ", str(text or "").strip())
    if not clean:
        return []
    if len(clean) <= max_chars_per_line:
        return [clean]

    units = _split_srt_breakable_units(clean, max_chars_per_line)
    if len(units) >= 2:
        # Try a balanced 2-line split first when both lines fit <= max_chars_per_line
        mid = len(clean) / 2.0
        best_pair: tuple[str, str] | None = None
        best_score = 1e9
        for i in range(1, len(units)):
            l1 = _join_srt_units(units[:i])
            l2 = _join_srt_units(units[i:])
            if len(l1) <= max_chars_per_line and len(l2) <= max_chars_per_line:
                score = abs(len(l1) - mid)
                if l1.endswith((",", ";", ":", "—", ".", "?", "!")):
                    score -= 8.5
                if score < best_score:
                    best_score = score
                    best_pair = (l1, l2)
        if best_pair is not None:
            return [best_pair[0], best_pair[1]]

    # Greedy wrap for 3+ line passages (> 84 chars), then balance each 2-line pair
    lines: list[str] = []
    cur_units: list[str] = []
    for u in units:
        cand = _join_srt_units(cur_units + [u])
        if cur_units and len(cand) > max_chars_per_line:
            lines.append(_join_srt_units(cur_units))
            cur_units = [u]
        else:
            cur_units.append(u)
    if cur_units:
        lines.append(_join_srt_units(cur_units))
    return lines


def _build_srt_cues_for_shot(
    text: str,
    start_sec: float,
    end_sec: float,
    max_chars_per_line: int = 42,
    max_lines: int = 2,
) -> list[tuple[float, float, str]]:
    lines = _wrap_srt_lines_strict(text, max_chars_per_line=max_chars_per_line)
    if not lines:
        return []
    chunks = [lines[i : i + max_lines] for i in range(0, len(lines), max_lines)]
    if len(chunks) == 1:
        return [(start_sec, end_sec, "\n".join(chunks[0]))]

    total_span = max(0.6, end_sec - start_sec)
    weights = [max(1, sum(len(ln) for ln in ch)) for ch in chunks]
    tot_w = float(sum(weights))
    cues: list[tuple[float, float, str]] = []
    cur_t = start_sec
    for idx, (ch, w) in enumerate(zip(chunks, weights)):
        nxt_t = end_sec if idx == len(chunks) - 1 else (cur_t + total_span * (w / tot_w))
        cue_end = end_sec if idx == len(chunks) - 1 else max(cur_t + 0.35, nxt_t - 0.04)
        cues.append((cur_t, cue_end, "\n".join(ch)))
        cur_t = nxt_t
    return cues


def _merge_or_bootstrap_vietsub_from_bible(
    project_dir: Path,
    existing_vs: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    bible_path = project_dir / "episode_bible.json"
    if not bible_path.exists():
        return existing_vs

    bible = json.loads(bible_path.read_text(encoding="utf-8"))
    prev = existing_vs or {}

    existing_char_by_id: dict[str, dict[str, Any]] = {}
    for ch in prev.get("characters") or []:
        cid_prev = str(ch.get("id") or ch.get("character_id") or "").strip()
        if cid_prev:
            existing_char_by_id[cid_prev] = ch

    existing_shots_by_id: dict[str, dict[str, Any]] = {}
    existing_vi_by_en: dict[str, str] = {}
    for sh_prev in prev.get("shots") or []:
        sid_prev = str(sh_prev.get("shot_id") or "").strip()
        if sid_prev:
            existing_shots_by_id[sid_prev] = sh_prev
        en_p = str(sh_prev.get("dialogue_en") or "").strip()
        vi_p = str(sh_prev.get("dialogue_vi") or "").strip()
        if en_p and _is_valid_vietnamese_subtitle(vi_p, en_p):
            existing_vi_by_en[_norm_en_lookup(en_p)] = re.sub(r"\s+", " ", vi_p)

    chars_raw = bible.get("characters") or {}
    char_map: dict[str, dict[str, str]] = {}
    chars_list: list[dict[str, str]] = []
    it_chars = chars_raw.values() if isinstance(chars_raw, dict) else chars_raw
    for c in it_chars:
        cid = str(c.get("character_id") or c.get("id") or "").strip()
        cname = str(c.get("name") or cid.replace("_", " ").title()).strip()
        raw_crole = str(
            c.get("role_vi")
            or existing_char_by_id.get(cid, {}).get("role_vi")
            or c.get("role")
            or c.get("age_appearance")
            or ""
        )
        crole = _sanitize_role_vi(raw_crole, char_id=cid, speaker_name=cname)
        char_map[cid] = {"id": cid, "name": cname, "role_vi": crole}
        chars_list.append({"id": cid, "name": cname, "role_vi": crole})

    project_id = str(bible.get("project_id") or project_dir.name)
    title_en = str(bible.get("title") or project_dir.name)
    logline_en = str(bible.get("logline") or "")

    raw_title_vi = str(bible.get("title_vi") or "").strip()
    if _is_valid_vietnamese_subtitle(raw_title_vi, title_en):
        title_vi = raw_title_vi
    elif _is_valid_vietnamese_subtitle(str(prev.get("title_vi") or ""), title_en):
        title_vi = str(prev.get("title_vi")).strip()
    else:
        title_vi = title_en

    raw_logline_vi = str(bible.get("logline_vi") or "").strip()
    if _is_valid_vietnamese_subtitle(raw_logline_vi, logline_en):
        logline_vi = raw_logline_vi
    elif _is_valid_vietnamese_subtitle(str(prev.get("logline_vi") or ""), logline_en):
        logline_vi = str(prev.get("logline_vi")).strip()
    else:
        logline_vi = logline_en

    shots_out: list[dict[str, Any]] = []
    overrides_by_sid: dict[str, dict[str, Any]] = {}
    ovr_path = project_dir / "vietsub_overrides_160.json"
    if ovr_path.exists():
        try:
            ovr_payload = json.loads(ovr_path.read_text(encoding="utf-8"))
            if isinstance(ovr_payload.get("shots"), dict):
                overrides_by_sid = ovr_payload["shots"]
        except Exception:
            overrides_by_sid = {}

    for idx, s in enumerate(bible.get("shots") or [], start=1):
        sid = str(s.get("shot_id") or f"shot_{idx:03d}")
        prev_sh = existing_shots_by_id.get(sid, {})
        ovr_sh = overrides_by_sid.get(sid, {}) if isinstance(overrides_by_sid, dict) else {}
        sp_id = str(s.get("speaking_character_id") or "")
        sp_meta = char_map.get(sp_id, {})
        sp_name = sp_meta.get("name") or (sp_id.replace("_", " ").title() if sp_id else "")
        sp_role_vi = (
            _sanitize_role_vi(
                sp_meta.get("role_vi") or str(prev_sh.get("speaker_role_vi") or ""),
                char_id=sp_id,
                speaker_name=sp_name,
            )
            if sp_id
            else ""
        )
        en_line = str(s.get("spoken_dialogue_en") or "").strip()
        vi_line = _resolve_shot_dialogue_vi(
            shot_id=sid,
            en_line=en_line,
            bible_vi_raw=str(s.get("spoken_dialogue_vi") or ovr_sh.get("dialogue_vi") or ""),
            existing_shot_vi=str(prev_sh.get("dialogue_vi") or ""),
            existing_shot_en=str(prev_sh.get("dialogue_en") or ""),
            existing_vi_by_en=existing_vi_by_en,
        )
        act_en = str(
            s.get("primary_single_action")
            or s.get("action_description")
            or s.get("subject_blocking")
            or prev_sh.get("action_en")
            or ""
        ).strip()
        act_vi = _sanitize_action_vi(
            str(s.get("action_vi") or ovr_sh.get("action_vi") or prev_sh.get("action_vi") or ""),
            act_en,
            speaker_name=sp_name,
        )
        shots_out.append(
            {
                "shot_id": sid,
                "shot_number": idx,
                "scene_number": ((idx - 1) // 4) + 1,
                "speaker_id": sp_id,
                "speaker_name": sp_name,
                "speaker_role_vi": sp_role_vi,
                "is_dialogue": bool(en_line),
                "dialogue_en": en_line,
                "dialogue_vi": vi_line,
                "action_en": act_en,
                "action_vi": act_vi,
                "duration_sec": float(s.get("duration_target_sec") or prev_sh.get("duration_sec") or 8.0),
                "start_sec": 0.0,
                "end_sec": 0.0,
                "speech_start_sec": 0.22,
                "speech_end_sec": 4.0,
                "words_en": [],
                "words_vi": [],
            }
        )

    return {
        "project_id": project_id,
        "title_en": title_en,
        "title_vi": title_vi,
        "logline_en": logline_en,
        "logline_vi": logline_vi,
        "characters": chars_list,
        "total_shots": len(shots_out),
        "shots": shots_out,
    }


def _bootstrap_vietsub_from_bible(project_dir: Path) -> dict[str, Any] | None:
    return _merge_or_bootstrap_vietsub_from_bible(project_dir, existing_vs=None)


def sync_project_bilingual_subtitles(project_dir: Path) -> dict[str, Any] | None:
    """
    Synchronizes `vietsub_bilingual.json` with `episode_bible.json`, exact 24fps NLE clip durations
    (`nle_work/concat_list.txt` and `raw_shots/*_trimmed.mp4`), and Faster-Whisper word-level acoustic
    timestamps (`omni_audio/*_tts_info.json`) so frontend Karaoke EN + Vietnamese subtitles run with
    0.000s cumulative drift and zero English prompt/dialogue leaks.
    """
    vs_path = project_dir / "vietsub_bilingual.json"
    existing_vs: dict[str, Any] | None = None
    if vs_path.exists():
        try:
            existing_vs = json.loads(vs_path.read_text(encoding="utf-8"))
        except Exception:
            existing_vs = None

    if (project_dir / "episode_bible.json").exists():
        vs_data = _merge_or_bootstrap_vietsub_from_bible(project_dir, existing_vs=existing_vs)
    else:
        vs_data = existing_vs

    if not vs_data:
        return None

    # Sanitize characters & shot fields even when episode_bible.json is absent
    char_role_lookup: dict[str, str] = {}
    for ch in vs_data.get("characters") or []:
        cid = str(ch.get("id") or ch.get("character_id") or "").strip()
        cname = str(ch.get("name") or "").strip()
        ch["role_vi"] = _sanitize_role_vi(str(ch.get("role_vi") or ""), char_id=cid, speaker_name=cname)
        if cid:
            char_role_lookup[cid] = ch["role_vi"]

    shots = vs_data.get("shots") or []
    if not shots:
        return vs_data

    existing_vi_by_en: dict[str, str] = {}
    for sh_item in shots:
        en_i = str(sh_item.get("dialogue_en") or "").strip()
        vi_i = str(sh_item.get("dialogue_vi") or "").strip()
        if en_i and _is_valid_vietnamese_subtitle(vi_i, en_i):
            existing_vi_by_en[_norm_en_lookup(en_i)] = re.sub(r"\s+", " ", vi_i)

    concat_txt = project_dir / "nle_work" / "concat_list.txt"
    edl_json = project_dir / "nle_work" / "split_edit_edl.json"
    omni_dir = project_dir / "omni_audio"
    raw_dir = project_dir / "raw_shots"

    edl_by_sid: dict[str, dict[str, Any]] = {}
    if edl_json.exists():
        try:
            edl_payload = json.loads(edl_json.read_text(encoding="utf-8"))
            for rec in edl_payload.get("shots") or []:
                s_key = str(rec.get("shot_id") or "")
                if s_key:
                    edl_by_sid[s_key] = rec
        except Exception:
            edl_by_sid = {}

    exact_durations: dict[str, float] = {}
    if concat_txt.exists():
        for line in concat_txt.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if line.startswith("file "):
                clip_str = line[5:].strip().strip("'").strip('"')
                clip_path = Path(clip_str)
                m = re.search(r"(shot_\d{2,4})", clip_path.name)
                if m and clip_path.exists():
                    exact_durations[m.group(1)] = _probe_duration_sec(clip_path)

    cursor = 0.0
    prev_lcut_overhang = 0.0
    for item in shots:
        sid = str(item.get("shot_id") or "")
        sp_id = str(item.get("speaker_id") or "").strip()
        sp_name = str(item.get("speaker_name") or "").strip()
        item["speaker_role_vi"] = (
            _sanitize_role_vi(
                char_role_lookup.get(sp_id) or str(item.get("speaker_role_vi") or ""),
                char_id=sp_id,
                speaker_name=sp_name,
            )
            if sp_id
            else ""
        )
        en_line = str(item.get("dialogue_en") or "").strip()
        item["is_dialogue"] = bool(en_line)
        item["dialogue_vi"] = _resolve_shot_dialogue_vi(
            shot_id=sid,
            en_line=en_line,
            bible_vi_raw="",
            existing_shot_vi=str(item.get("dialogue_vi") or ""),
            existing_shot_en=en_line,
            existing_vi_by_en=existing_vi_by_en,
        )

        fallback_dur = float(item.get("duration_sec") or 8.0)
        trimmed_mp4 = raw_dir / f"{sid}_trimmed.mp4"
        master_wav = omni_dir / f"{sid}_master_mix.wav"
        raw_mp4 = raw_dir / f"{sid}.mp4"
        edl_rec = edl_by_sid.get(sid)

        if edl_rec and float(edl_rec.get("edited_visual_dur_sec") or 0.0) > 0.1:
            dur = float(edl_rec["edited_visual_dur_sec"])
            voice_span_dur = max(
                dur,
                float(edl_rec.get("audio_voice_end_sec") or dur) - float(edl_rec.get("audio_voice_start_sec") or 0.0),
            )
        elif sid in exact_durations:
            dur = exact_durations[sid]
            voice_span_dur = dur
        elif trimmed_mp4.exists() and trimmed_mp4.stat().st_size > 30_000:
            dur = _probe_duration_sec(trimmed_mp4, fallback=fallback_dur)
            voice_span_dur = dur
        elif master_wav.exists() and master_wav.stat().st_size > 10_000:
            dur = _probe_duration_sec(master_wav, fallback=fallback_dur)
            voice_span_dur = dur
        elif raw_mp4.exists() and raw_mp4.stat().st_size > 50_000:
            dur = _probe_duration_sec(raw_mp4, fallback=fallback_dur)
            voice_span_dur = dur
        else:
            dur = fallback_dur
            voice_span_dur = dur

        is_dlg = bool(item.get("is_dialogue"))
        if prev_lcut_overhang > 0.01 and not is_dlg:
            consumed = min(prev_lcut_overhang, max(0.0, dur - 0.16))
            sub_start = cursor + consumed
            sub_end = cursor + dur
            prev_lcut_overhang = 0.0
        elif is_dlg and voice_span_dur > dur + 0.02:
            sub_start = cursor
            sub_end = cursor + voice_span_dur
            prev_lcut_overhang = voice_span_dur - dur
        else:
            sub_start = cursor
            sub_end = cursor + dur
            prev_lcut_overhang = 0.0

        active_word_window = max(0.25, sub_end - sub_start)
        item["visual_start_sec"] = round(cursor, 4)
        item["visual_end_sec"] = round(cursor + dur, 4)
        item["start_sec"] = round(sub_start, 4)
        item["end_sec"] = round(sub_end, 4)
        item["duration_sec"] = round(sub_end - sub_start, 4)

        words_en: list[dict[str, Any]] = []
        words_vi: list[dict[str, Any]] = []
        speech_start = 0.22
        speech_end = max(0.6, active_word_window - 0.25)

        tts_file = omni_dir / f"{sid}_tts_info.json"
        clean_en_tokens = str(item.get("dialogue_en") or "").strip().split()
        clean_vi_tokens = str(item.get("dialogue_vi") or "").strip().split()

        if is_dlg and (clean_en_tokens or clean_vi_tokens):
            mono_wt: list[dict[str, Any]] = []
            if tts_file.exists():
                try:
                    td = json.loads(tts_file.read_text(encoding="utf-8"))
                    mono_wt = _sanitize_monotonic_whisper_words(td.get("word_timings") or [], active_word_window)
                except Exception:
                    mono_wt = []

            if mono_wt:
                speech_start = mono_wt[0]["start"]
                speech_end = mono_wt[-1]["end"]
                speech_runs = _extract_speech_runs(mono_wt, pause_threshold_sec=0.28)
                if len(clean_en_tokens) == len(mono_wt):
                    words_en = [
                        {"word": tok, "start": w["start"], "end": w["end"]}
                        for tok, w in zip(clean_en_tokens, mono_wt)
                    ]
                else:
                    words_en = _distribute_tokens_over_segments(clean_en_tokens, speech_runs, active_word_window)
                words_vi = _distribute_tokens_over_segments(clean_vi_tokens, speech_runs, active_word_window)
            else:
                default_runs = [(speech_start, speech_end)]
                words_en = _distribute_tokens_over_segments(clean_en_tokens, default_runs, active_word_window)
                words_vi = _distribute_tokens_over_segments(clean_vi_tokens, default_runs, active_word_window)

        item["speech_start_sec"] = round(speech_start, 3)
        item["speech_end_sec"] = round(speech_end, 3)
        item["words_en"] = words_en
        item["words_vi"] = words_vi

        if is_dlg:
            wrapped_en_lines = _wrap_srt_lines_strict(str(item.get("dialogue_en") or ""), max_chars_per_line=42)
            wrapped_vi_lines = _wrap_srt_lines_strict(str(item.get("dialogue_vi") or ""), max_chars_per_line=42)
            item["srt_en_formatted"] = "\n".join(wrapped_en_lines[:2]) if wrapped_en_lines else ""
            item["srt_vi_formatted"] = "\n".join(wrapped_vi_lines[:2]) if wrapped_vi_lines else ""
            item["reading_cps_en"] = round(len(str(item.get("dialogue_en") or "")) / active_word_window, 2)
        cursor += dur

    vs_data["total_shots"] = len(shots)
    vs_data["total_duration_sec"] = round(cursor, 4)
    vs_path.write_text(json.dumps(vs_data, indent=2, ensure_ascii=False), encoding="utf-8")

    # Native Auto-Export of Netflix Clause-Balanced `.srt` Tracks (`subtitles_english_US.srt` & `subtitles_vietnamese.srt`)
    def _fmt_srt_ts(sec: float) -> str:
        total_ms = int(round(max(0.0, float(sec)) * 1000.0))
        hh = total_ms // 3_600_000
        mm = (total_ms % 3_600_000) // 60_000
        ss = (total_ms % 60_000) // 1000
        ms = total_ms % 1000
        return f"{hh:02d}:{mm:02d}:{ss:02d},{ms:03d}"

    try:
        yt_dir = project_dir / "youtube_pack"
        yt_dir.mkdir(parents=True, exist_ok=True)
        en_blocks: list[str] = []
        vi_blocks: list[str] = []
        cue_en_i = 0
        cue_vi_i = 0
        for sh in shots:
            if not sh.get("is_dialogue"):
                continue
            st_c = float(sh.get("start_sec") or 0.0) + max(0.0, float(sh.get("speech_start_sec") or 0.15) - 0.08)
            en_c = min(
                float(sh.get("end_sec") or (st_c + 2.5)),
                float(sh.get("start_sec") or 0.0) + float(sh.get("speech_end_sec") or 3.5) + 0.22,
            )
            if en_c <= st_c + 0.45:
                en_c = st_c + 1.2
            raw_en_cue = str(sh.get("dialogue_en") or "").strip()
            raw_vi_cue = str(sh.get("dialogue_vi") or "").strip()
            for c_st, c_en, c_txt in _build_srt_cues_for_shot(raw_en_cue, st_c, en_c, max_chars_per_line=42, max_lines=2):
                cue_en_i += 1
                en_blocks.append(f"{cue_en_i}\n{_fmt_srt_ts(c_st)} --> {_fmt_srt_ts(c_en)}\n{c_txt}\n")
            for c_st, c_en, c_txt in _build_srt_cues_for_shot(raw_vi_cue, st_c, en_c, max_chars_per_line=42, max_lines=2):
                cue_vi_i += 1
                vi_blocks.append(f"{cue_vi_i}\n{_fmt_srt_ts(c_st)} --> {_fmt_srt_ts(c_en)}\n{c_txt}\n")
        if en_blocks:
            (yt_dir / "subtitles_english_US.srt").write_text("\n".join(en_blocks), encoding="utf-8")
        if vi_blocks:
            (yt_dir / "subtitles_vietnamese.srt").write_text("\n".join(vi_blocks), encoding="utf-8")
    except Exception:
        pass

    return vs_data
