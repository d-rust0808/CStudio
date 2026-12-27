from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from backend.config import CONFIG

_CAPTION_FONT_CACHE: dict[int, ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}


COLOR_GRADE_FILTERS: dict[str, str] = {
    "prestige_anamorphic_drama": (
        "colorbalance=rs=-0.03:gs=-0.01:bs=0.04:rm=0.02:gm=0.00:bm=-0.02:rh=0.05:gh=0.02:bh=-0.04,"
        "eq=contrast=1.07:saturation=1.05:gamma=0.99,"
        "vignette=PI/7.5,"
        "noise=c0s=2.2:c0f=t+u"
    ),
    "teal_orange_thriller": (
        "colorbalance=rs=-0.04:gs=-0.01:bs=0.05:rh=0.05:gh=0.02:bh=-0.04,"
        "eq=contrast=1.06:saturation=1.05,"
        "vignette=PI/7.5,"
        "noise=c0s=2.2:c0f=t+u"
    ),
    "neo_noir_high_contrast": (
        "colorbalance=rs=-0.04:bs=0.05,"
        "eq=contrast=1.11:saturation=0.90:brightness=-0.01,"
        "vignette=PI/6.5,"
        "noise=c0s=2.6:c0f=t+u"
    ),
    "bleach_bypass_scifi": (
        "colorbalance=gs=0.02:bs=0.05,"
        "eq=contrast=1.10:saturation=0.86,"
        "vignette=PI/7,"
        "noise=c0s=2.6:c0f=t+u"
    ),
    "warm_golden_hour": (
        "colorbalance=rm=0.05:gm=0.02:bm=-0.04,"
        "eq=contrast=1.05:saturation=1.07,"
        "vignette=PI/7.5,"
        "noise=c0s=2.0:c0f=t+u"
    ),
}

# True ARRI Fluid-Head Cubic Smoothstep Curves (`p = min(t/6.0, 1)`, `s = p*p*(3 - 2*p)`):
# Eliminates drunken horizontal `sin(t)` boat wobble in favor of monotonic cinema dolly motion!
_CLEAN_1080P_VF = "scale=1920:1080:flags=lanczos,unsharp=3:3:0.35:3:3:0.0"
_SUBTLE_PUSH_IN_VF = (
    "scale=2036:1145:flags=lanczos,"
    "crop=w=1920:h=1080:"
    "x='(iw-ow)*0.50':"
    "y='(ih-oh)*(0.36-0.14*(min(t/6.0\\,1)*min(t/6.0\\,1)*(3-2*min(t/6.0\\,1))))',"
    "unsharp=3:3:0.38:3:3:0.0"
)
_SOVEREIGN_LOW_ANGLE_PUSH_VF = (
    "scale=2044:1150:flags=lanczos,"
    "crop=w=1920:h=1080:"
    "x='(iw-ow)*0.50':"
    "y='(ih-oh)*(0.44-0.22*(min(t/5.8\\,1)*min(t/5.8\\,1)*(3-2*min(t/5.8\\,1))))',"
    "unsharp=3:3:0.40:3:3:0.0"
)
_SUBTLE_PULL_BACK_VF = (
    "scale=2036:1145:flags=lanczos,"
    "crop=w=1920:h=1080:"
    "x='(iw-ow)*0.50':"
    "y='(ih-oh)*(0.20+0.18*(min(t/6.2\\,1)*min(t/6.2\\,1)*(3-2*min(t/6.2\\,1))))',"
    "unsharp=3:3:0.35:3:3:0.0"
)
_BREATHING_FLOAT_VF = (
    "scale=1984:1116:flags=lanczos,"
    "crop=w=1920:h=1080:"
    "x='(iw-ow)*(0.50+0.12*sin(t*0.38))':"
    "y='(ih-oh)*(0.30-0.08*min(t/6.5\\,1))',"
    "unsharp=3:3:0.35:3:3:0.0"
)
_LATERAL_GLIDE_VF = (
    "scale=2032:1143:flags=lanczos,"
    "crop=w=1920:h=1080:"
    "x='(iw-ow)*(0.22+0.56*(min(t/6.5\\,1)*min(t/6.5\\,1)*(3-2*min(t/6.5\\,1))))':"
    "y='(ih-oh)*0.26',"
    "unsharp=3:3:0.36:3:3:0.0"
)
_HANDHELD_TENSION_VF = (
    "scale=2008:1130:flags=lanczos,"
    "crop=w=1920:h=1080:"
    "x='(iw-ow)*(0.50+0.20*sin(t*1.65)+0.08*cos(t*2.9))':"
    "y='(ih-oh)*(0.28+0.14*cos(t*1.4))',"
    "unsharp=3:3:0.36:3:3:0.0"
)
_MACRO_INSERT_LOCK_VF = (
    "scale=1992:1120:flags=lanczos,"
    "crop=w=1920:h=1080:"
    "x='(iw-ow)*0.50':"
    "y='(ih-oh)*(0.50-0.18*(min(t/3.6\\,1)*min(t/3.6\\,1)*(3-2*min(t/3.6\\,1))))',"
    "unsharp=5:5:0.46:3:3:0.0"
)

CAMERA_FX_FILTERS: dict[str, str] = {
    "clean_cinema": _BREATHING_FLOAT_VF,
    "wide_anchor_100": _CLEAN_1080P_VF,
    "macro_insert_lock": _MACRO_INSERT_LOCK_VF,
    "anamorphic_letterbox": _BREATHING_FLOAT_VF,
    "ots_left_focus_126": _SUBTLE_PUSH_IN_VF,
    "left_speaker_ots_130": _SUBTLE_PUSH_IN_VF,
    "ots_right_focus_126": _SUBTLE_PUSH_IN_VF,
    "right_speaker_ots_130": _SUBTLE_PUSH_IN_VF,
    "center_medium_closeup_124": _SUBTLE_PUSH_IN_VF,
    "center_medium_118": _BREATHING_FLOAT_VF,
    "center_closeup_132": _SUBTLE_PUSH_IN_VF,
    "handheld_tension_shake": _HANDHELD_TENSION_VF,
    "flashback_bloom": "scale=1920:1080:flags=lanczos,eq=brightness=0.02:contrast=1.05",
    "cold_open_cinema_intro": _SUBTLE_PUSH_IN_VF,
    "low_angle_sovereign_push": _SOVEREIGN_LOW_ANGLE_PUSH_VF,
    "cold_corporate_lateral_glide": _LATERAL_GLIDE_VF,
    "panic_high_angle_handheld_tremor": _HANDHELD_TENSION_VF,
    "intimate_eye_level_empathy_float": _BREATHING_FLOAT_VF,
    "forensic_revelation_snap_push": _SUBTLE_PUSH_IN_VF,
    "triage_urgent_kinetic_track": _HANDHELD_TENSION_VF,
    "confrontation_arc_orbit": _LATERAL_GLIDE_VF,
    "cathartic_crane_pullback": _SUBTLE_PULL_BACK_VF,
}


@dataclass
class TimelineClipDecision:
    shot_id: str
    video_path: str
    master_audio_path: str
    trim_start_sec: float = 0.35
    trim_end_sec: float | None = None
    color_grade_preset: str = "teal_orange_thriller"
    camera_fx_preset: str = "clean_cinema"
    custom_ffmpeg_vf: str | None = None
    j_cut_lead_sec: float = 0.25
    l_cut_trail_sec: float = 0.25
    transition_kind: str = "CUT"
    subtitle_line_en: str = ""
    word_timings: list[dict[str, Any]] = field(default_factory=list)
    scene_id: str = ""
    broll_overlay_image_path: str | None = None
    broll_overlay_start_sec: float = 0.0
    broll_overlay_duration_sec: float = 0.0
    broll_crop_mode: str = "macro_detail"
    axial_punch_in_sec: float | None = None
    speaker_screen_side: str = "center"
    room_acoustics: str = "marble_lobby"


class TimelineComposer:
    """
    Translates the Antigravity Agent's high-level CapCut-grade editing decisions
    into frame-accurate filterchains and external SubStation Alpha (.ass) captions
    (with zero burned-in text boxes on the video frame).
    """

    @staticmethod
    def infer_camera_fx_preset_from_shot(
        framing_text: str,
        movement_text: str,
        fallback_preset: str = "clean_cinema",
    ) -> str:
        """
        Maps a shot's emotional camera angle & movement directive to the matching
        24fps NLE optical motion filter (`CAMERA_FX_FILTERS`).
        """
        comb = f"{framing_text or ''} {movement_text or ''}".lower()
        if any(k in comb for k in ("90mm macro", "macro close-up", "macro insert", "insert shot")):
            return "macro_insert_lock"
        if any(k in comb for k in ("+16 degree high-angle", "+15 degree", "+14 degree", "dutch tilt", "handheld micro-tremor", "vertigo push-in", "panic")):
            return "panic_high_angle_handheld_tremor"
        if any(k in comb for k in ("-8 degree low-angle", "-10 degree", "-12 degree", "sovereign", "pedestal-up", "quiet titan", "-6 degree low-angle")):
            return "low_angle_sovereign_push"
        if any(k in comb for k in ("85mm f/2.0 intimate true eye-level", "empathy push-in", "breathing steadicam float")):
            return "intimate_eye_level_empathy_float"
        if any(k in comb for k in ("3/4 investigative profile", "epiphany dolly push-in", "rack-focus lock")):
            return "forensic_revelation_snap_push"
        if any(k in comb for k in ("12-degree circular arc-orbit", "arc-orbit", "power-axis medium two-shot")):
            return "confrontation_arc_orbit"
        if any(k in comb for k in ("crane pull-back", "pedestal rise revealing", "golden-hour")):
            return "cathartic_crane_pullback"
        if any(k in comb for k in ("45-degree high-angle", "triage", "resuscitation", "kinetic urgent")):
            return "triage_urgent_kinetic_track"
        if any(k in comb for k in ("cold -5 degree power-angle", "mechanical lateral dolly", "clinical lateral")):
            return "cold_corporate_lateral_glide"
        return fallback_preset

    @staticmethod
    def infer_word_synced_axial_punch_in_sec(decision: TimelineClipDecision) -> float | None:
        """
        Disabled mid-shot step-function crop punch-in (`50mm -> 65mm`):
        Instant 1-frame crop jumps inside a shot create jarring close/far camera jumps.
        """
        return None

    def build_shot_video_filter(self, decision: TimelineClipDecision, pts_scale: float = 1.0) -> str:
        pts_clause = f"setpts={pts_scale:.6f}*(PTS-STARTPTS)," if abs(pts_scale - 1.0) > 0.005 else "setpts=PTS-STARTPTS,"
        if decision.custom_ffmpeg_vf:
            return f"{pts_clause}{decision.custom_ffmpeg_vf}"
        fx_key = decision.camera_fx_preset or "clean_cinema"
        cam_vf = CAMERA_FX_FILTERS.get(fx_key, CAMERA_FX_FILTERS["clean_cinema"])
        col_vf = COLOR_GRADE_FILTERS.get(decision.color_grade_preset, COLOR_GRADE_FILTERS["teal_orange_thriller"])
        return f"{pts_clause}{cam_vf},{col_vf},format=yuv420p"

    def generate_capcut_style_ass_subtitles(
        self,
        clips: list[TimelineClipDecision],
        clip_durations: list[float],
        output_ass_path: Path,
        edl_records: list[dict[str, Any]] | None = None,
    ) -> Path:
        """
        Generates an Advanced SubStation Alpha (.ass) subtitle file featuring
        clean theatrical typography synchronized to word-level timestamps
        (including L-Cut voiceover spans from `split_edit_edl.json`).
        """
        output_ass_path.parent.mkdir(parents=True, exist_ok=True)
        header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: CapCutCinema,Arial,48,&H00FFFFFF,&H0012C4FF,&H00000000,&H80000000,-1,0,0,0,100,100,0.8,0,1,3.0,1.5,2,120,120,84,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
        events: list[str] = []
        cursor_sec = 0.0
        for idx_c, (clip, dur) in enumerate(zip(clips, clip_durations)):
            edl_rec = edl_records[idx_c] if (edl_records and idx_c < len(edl_records)) else None
            base_st = float(edl_rec["audio_voice_start_sec"]) if edl_rec else cursor_sec
            voice_span_dur = (
                max(dur, float(edl_rec["audio_voice_end_sec"]) - base_st)
                if edl_rec
                else dur
            )
            text = (clip.subtitle_line_en or "").strip()
            if text:
                wt_list = [
                    w for w in (clip.word_timings or [])
                    if isinstance(w, dict) and str(w.get("word", "")).strip()
                ]
                chunk_size = 7
                anim_tag = r"{\fad(60,60)}"
                if wt_list:
                    for i in range(0, len(wt_list), chunk_size):
                        sub_wt = wt_list[i : i + chunk_size]
                        chunk_txt = " ".join(str(w["word"]).strip() for w in sub_wt)
                        rel_st = max(0.0, float(sub_wt[0].get("start_sec", 0.08)))
                        rel_et = min(voice_span_dur - 0.04, max(rel_st + 0.35, float(sub_wt[-1].get("end_sec", voice_span_dur - 0.1))))
                        st = base_st + rel_st
                        et = base_st + rel_et
                        if et > st:
                            safe_chunk = chunk_txt.replace("{", "").replace("}", "")
                            events.append(
                                f"Dialogue: 0,{self._fmt_ass_time(st)},{self._fmt_ass_time(et)},CapCutCinema,,0,0,0,,{anim_tag}{safe_chunk}"
                            )
                else:
                    words = text.split()
                    chunks = [" ".join(words[i : i + chunk_size]) for i in range(0, len(words), chunk_size)]
                    chunk_dur = max(0.8, (voice_span_dur - 0.3) / max(1, len(chunks)))
                    for idx, chunk in enumerate(chunks):
                        st = base_st + 0.1 + idx * chunk_dur
                        et = min(base_st + voice_span_dur - 0.05, st + chunk_dur)
                        if et > st:
                            safe_chunk = chunk.replace("{", "").replace("}", "")
                            events.append(
                                f"Dialogue: 0,{self._fmt_ass_time(st)},{self._fmt_ass_time(et)},CapCutCinema,,0,0,0,,{anim_tag}{safe_chunk}"
                            )
            cursor_sec += dur

        output_ass_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")
        return output_ass_path

    def _fmt_ass_time(self, seconds: float) -> str:
        total_cs = max(0, int(round(seconds * 100)))
        cs = total_cs % 100
        total_s = total_cs // 100
        s = total_s % 60
        total_m = total_s // 60
        m = total_m % 60
        h = total_m // 60
        return f"{h}:{m:02d}:{s:02d}.{cs:02d}"
