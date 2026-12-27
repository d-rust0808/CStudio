"""
CStudio Deterministic Vision, Craniofacial Biometric, Perceptual Deduplication & Unbiased Speech QC Gates
========================================================================================================
Implements Agent 10's empirically calibrated local CPU QC architecture (`<100ms` per keyframe/clip):
- Gate K1: Multi-Panel, Off-Center Split-Screen & Gutter-Border Rejector
- Gate K2: Foreground Cast Face Cardinality & Framing Geometry (`cv2.FaceDetectorYN` YuNet 227KB ONNX)
- Gate K3: 5-Landmark Ocular Span 90-Degree Flat Side-Profile Rejector (`eye_span_ratio < 0.22`)
- Gate K4: Cast Biometric Identity (`SFace` 128-D), Illumination-Compensated Malar Skin `CIELAB ΔE`,
           & Two-Shot Melanin Lightness Ordering Invariant (100% lighting-invariant race-swap guard)
- Gate K5: Ambient Scene Palette Coherence vs Scene Master `F1`
- Gate V1: Solo MCU Extra-Face & Outer-15% `CIELAB ΔE` / Dark-Mass OTS Back-of-Head Intruder Gate
- Gate V2: Two-Shot Temporal Subject Permanence & Frame-Edge Slice Gate
- Gate V3: Temporal 90-Degree Side-Profile Rejector
- Gate D1: Persistent Episode-Wide 64-bit DCT `pHash` + `dHash` + `SHA-256` Clip Deduplicator
- Gate A1: Unbiased `faster-whisper` (`initial_prompt=None`) Speech Completeness + Acoustic Tail Cutoff
           + Anti-Guillotine Trim Invariant (`trim_end >= last_word_end_sec + 0.22s`)
- Cryptographic `*.qc_seal.json` Verification (`verify_qc_seal` / `write_qc_seal`)
"""
from __future__ import annotations

import difflib
import hashlib
import json
import logging
import math
import re
import threading
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import av
import cv2
import numpy as np
import soundfile as sf
from scipy.optimize import linear_sum_assignment

logger = logging.getLogger("cstudio.vision_qc_gates")

QC_SCHEMA_VERSION = "2026.11.v3_strict"

YUNET_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_detection_yunet/face_detection_yunet_2023mar.onnx"
)
SFACE_URL = (
    "https://github.com/opencv/opencv_zoo/raw/main/models/"
    "face_recognition_sface/face_recognition_sface_2021dec.onnx"
)

_CONTRACTIONS_EXPAND = {
    "i'm": "i am",
    "i'd": "i would",
    "i'll": "i will",
    "i've": "i have",
    "you're": "you are",
    "you'd": "you would",
    "you'll": "you will",
    "you've": "you have",
    "he's": "he is",
    "she's": "she is",
    "it's": "it is",
    "we're": "we are",
    "we've": "we have",
    "we'll": "we will",
    "they're": "they are",
    "that's": "that is",
    "there's": "there is",
    "what's": "what is",
    "who's": "who is",
    "can't": "cannot",
    "won't": "will not",
    "don't": "do not",
    "doesn't": "does not",
    "didn't": "did not",
    "isn't": "is not",
    "aren't": "are not",
    "wasn't": "was not",
    "weren't": "were not",
    "wouldn't": "would not",
    "couldn't": "could not",
    "shouldn't": "should not",
    "haven't": "have not",
    "hasn't": "has not",
    "hadn't": "had not",
    "let's": "let us",
}

_ONES_WORDS = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
    "seventeen", "eighteen", "nineteen",
)
_TENS_WORDS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
_ORDINAL_LAST_WORD = {
    "one": "first", "two": "second", "three": "third", "four": "fourth", "five": "fifth",
    "six": "sixth", "seven": "seventh", "eight": "eighth", "nine": "ninth", "ten": "tenth",
    "eleven": "eleventh", "twelve": "twelfth", "twenty": "twentieth", "thirty": "thirtieth",
    "forty": "fortieth", "fifty": "fiftieth", "sixty": "sixtieth", "seventy": "seventieth",
    "eighty": "eightieth", "ninety": "ninetieth", "hundred": "hundredth", "thousand": "thousandth",
}
_ABBREV_TO_WORD: Dict[str, str] = {
    "mr": "mister", "mrs": "missus", "ms": "miss", "dr": "doctor", "st": "saint",
}


def _cardinal_under_1000(n: int) -> List[str]:
    parts: List[str] = []
    if n >= 100:
        parts.append(_ONES_WORDS[n // 100])
        parts.append("hundred")
        n %= 100
    if n >= 20:
        parts.append(_TENS_WORDS[n // 10])
        if n % 10:
            parts.append(_ONES_WORDS[n % 10])
    elif n > 0:
        parts.append(_ONES_WORDS[n])
    return parts


def _int_to_english_words(n: int) -> List[str]:
    if n == 0:
        return ["zero"]
    if n < 0 or n >= 1_000_000_000_000:
        return [str(n)]
    out: List[str] = []
    for scale_val, scale_name in ((1_000_000_000, "billion"), (1_000_000, "million"), (1_000, "thousand")):
        if n >= scale_val:
            out.extend(_cardinal_under_1000(n // scale_val))
            out.append(scale_name)
            n %= scale_val
    if n > 0:
        out.extend(_cardinal_under_1000(n))
    return out


def _expand_numeric_token(tok: str) -> List[str]:
    if tok in _ABBREV_TO_WORD:
        return _ABBREV_TO_WORD[tok].split()
    # Ordinal tokens (e.g. "8th" -> "eighth", "21st" -> "twenty first")
    m_ord = re.fullmatch(r"(\d+)(st|nd|rd|th)", tok)
    if m_ord:
        words = _int_to_english_words(int(m_ord.group(1)))
        if words:
            last = words[-1]
            words[-1] = _ORDINAL_LAST_WORD.get(last, last + "th")
        return words
    # Decade / numeric plurals (e.g. "1950s" -> "nineteen fifties", "50s" -> "fifties", "7s" -> "sevens")
    m_dec = re.fullmatch(r"(\d{1,4})s", tok)
    if m_dec:
        d_str = m_dec.group(1)
        words = _expand_numeric_token(d_str)
        if words and words[-1].endswith("y"):
            words[-1] = words[-1][:-1] + "ies"
        elif words:
            words[-1] = words[-1] + "s"
        return words
    if not tok.isdigit():
        return [tok]
    # Leading-zero codes (e.g. "04" -> "zero four")
    if len(tok) >= 2 and tok.startswith("0"):
        zeros = len(tok) - len(tok.lstrip("0"))
        rem = tok.lstrip("0")
        return ["zero"] * zeros + (_int_to_english_words(int(rem)) if rem else [])
    val = int(tok)
    # 4-digit spoken years (1500..2099, excluding 2000 which is "two thousand")
    if 1500 <= val <= 2099 and val != 2000:
        if 2001 <= val <= 2009:
            return ["two", "thousand", _ONES_WORDS[val % 100]]
        hi, lo = val // 100, val % 100
        if lo == 0:
            return _int_to_english_words(hi) + ["hundred"]
        if lo < 10:
            return _int_to_english_words(hi) + ["oh", _ONES_WORDS[lo]]
        return _int_to_english_words(hi) + _int_to_english_words(lo)
    return _int_to_english_words(val)


def _normalize_speech_tokens(text: str) -> List[str]:
    low = (text or "").lower().replace("’", "'").replace("‘", "'").strip()
    low = re.sub(r"\be\.\s*r\.\b", "er", low)
    low = re.sub(r"\bc\.\s*e\.\s*o\.\b", "ceo", low)
    low = re.sub(r"\bv\.\s*i\.\s*p\.\b", "vip", low)
    for k, v in _CONTRACTIONS_EXPAND.items():
        low = re.sub(rf"\b{re.escape(k)}\b", v, low)
    # Strip remaining possessive apostrophes ("Tuesday's" -> "tuesdays", "bread's" -> "breads")
    low = low.replace("'", "")
    # Expand currency FIRST ("$4 million", "$400,000", "$200") before comma-cardinal expansion
    low = re.sub(
        r"\$\s*(\d[\d,]*(?:\.\d+)?)\s*(million|billion|trillion|thousand)\b",
        r"\1 \2 dollars",
        low,
    )
    low = re.sub(r"\$\s*(\d+)m\b", r"\1 million dollars", low)
    low = re.sub(r"\$\s*(\d+)b\b", r"\1 billion dollars", low)
    low = re.sub(r"\$\s*(\d+)k\b", r"\1 grand", low)
    low = re.sub(r"\b(\d+)k\b", r"\1 grand", low)
    low = re.sub(r"\$\s*(\d[\d,]*)(?:\.00)?\b", r"\1 dollars", low)
    # Comma-grouped numbers ("1,800", "400,000") are ALWAYS cardinal quantities ("one thousand eight hundred"), NEVER 4-digit years!
    low = re.sub(
        r"\b(\d{1,3}(?:,\d{3})+)\b",
        lambda m: " ".join(_int_to_english_words(int(m.group(1).replace(",", "")))),
        low,
    )
    # Canonicalize "eleven hundred".."nineteen hundred" <-> "one thousand X hundred" so both forms match 100%
    _hundred_teens_map = {
        "eleven hundred": "one thousand one hundred",
        "twelve hundred": "one thousand two hundred",
        "thirteen hundred": "one thousand three hundred",
        "fourteen hundred": "one thousand four hundred",
        "fifteen hundred": "one thousand five hundred",
        "sixteen hundred": "one thousand six hundred",
        "seventeen hundred": "one thousand seven hundred",
        "eighteen hundred": "one thousand eight hundred",
        "nineteen hundred": "one thousand nine hundred",
    }
    for k_h, v_h in _hundred_teens_map.items():
        low = re.sub(rf"\b{k_h}\b", v_h, low)
    low = re.sub(r"\b(\d+)\s*%", r"\1 percent", low)
    low = re.sub(r"\b(\d{1,2}):00\b", r"\1", low)
    low = re.sub(r"\b(\d{1,2}):0(\d)\b", r"\1 oh \2", low)
    low = re.sub(r"\b(\d{1,2}):(\d{2})\b", r"\1 \2", low)
    low = re.sub(r"[^a-z0-9]+", " ", low)
    out: List[str] = []
    for tok in low.split():
        out.extend(_expand_numeric_token(tok))
    return out


# ==============================================================================
# 1. DATA STRUCTURES & CRYPTOGRAPHIC QC SEAL
# ==============================================================================


@dataclass
class DetectedFaceMetrics:
    box: Tuple[int, int, int, int]
    landmarks_5pt: Tuple[float, ...]
    score: float
    rel_h: float
    rel_w: float
    laplacian_var: float
    is_foreground: bool
    eye_span_ratio: float
    nose_outside_eyes: bool
    is_90deg_profile: bool
    edge_sliced: bool
    cie_lab: Tuple[float, float, float]
    ita_deg: float
    hair_flank_max: float = 0.0
    hair_flank_mean: float = 0.0
    sface_emb: Optional[np.ndarray] = field(default=None, repr=False)
    wardrobe_hist: Optional[np.ndarray] = field(default=None, repr=False)


@dataclass
class AnchorBiometricProfile:
    cast_id: str
    anchor_path: str
    cie_lab: Tuple[float, float, float]
    ita_deg: float
    sface_emb: Optional[np.ndarray]
    wardrobe_hist: Optional[np.ndarray]
    torso_ab: Optional[Tuple[float, float]] = None
    hair_flank_max: float = 0.0
    hair_flank_mean: float = 0.0
    crown_tex: float = 0.0
    expected_hair_state: str = ""
    expected_glasses: bool = False
    gender: str = ""
    expects_trousers: bool = True
    expects_high_neck: bool = False


def compute_face_hair_silhouette(
    bgr: np.ndarray,
    box: Tuple[int, int, int, int],
) -> Dict[str, float]:
    """
    Pixel-level jawline-to-shoulder `hair_flank_density` & crown/bun silhouette analyzer.
    Inspects left `[fx - 0.42*fw : fx + 0.06*fw]` & right `[fx + 0.94*fw : fx + 1.42*fw]`
    flanking strips over `y in [fy + 0.55*fh : fy + 1.28*fh]` (clipped to image bounds),
    measuring dark/rich hair occupancy (`L < 92` on studio `#E4E4E4` anchor excluding backdrop,
    or `L < max(68, face_mean_L * 0.58)` in scene frames), plus shoulder-skin exposure and
    crown/side-bun silhouette density.
    """
    fx, fy, fw, fh = box
    h, w = bgr.shape[:2]
    if fw < 8 or fh < 8 or h < 16 or w < 16:
        return {
            "hair_flank_max": 0.0,
            "hair_flank_mean": 0.0,
            "hair_flank_min": 0.0,
            "shoulder_tex_max": 0.0,
            "shoulder_skin_max": 0.0,
            "shoulder_skin_min": 0.0,
            "shoulder_skin_mean": 0.0,
            "crown_tex": 0.0,
            "crown_d": 0.0,
            "side_bun_max": 0.0,
            "is_studio": 0.0,
        }

    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    L = lab[:, :, 0]
    A = lab[:, :, 1]
    B = lab[:, :, 2]
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    grad = np.hypot(gx, gy)

    margin_w = max(6, int(0.10 * w))
    bg_l_med = float(np.median(L[int(0.08 * h) : int(0.72 * h), :margin_w]))
    bg_r_med = float(np.median(L[int(0.08 * h) : int(0.72 * h), max(0, w - margin_w) :]))
    bg_med_L = 0.5 * (bg_l_med + bg_r_med)
    is_studio = bg_l_med > 168.0 and bg_r_med > 168.0

    f_y0, f_y1 = max(0, fy + int(0.18 * fh)), min(h, fy + int(0.82 * fh))
    f_x0, f_x1 = max(0, fx + int(0.18 * fw)), min(w, fx + int(0.82 * fw))
    face_roi = lab[f_y0:f_y1, f_x0:f_x1]
    face_mean_L = float(np.mean(face_roi[:, :, 0])) if face_roi.size else 128.0
    face_a = float(np.median(face_roi[:, :, 1])) if face_roi.size else 136.0
    face_b = float(np.median(face_roi[:, :, 2])) if face_roi.size else 146.0

    # Spec flanking strips: y in [fy + 0.55*fh : fy + 1.28*fh], left [fx - 0.42*fw : fx + 0.06*fw], right [fx + 0.94*fw : fx + 1.42*fw]
    y0, y1 = max(0, int(fy + 0.55 * fh)), min(h, int(fy + 1.28 * fh))
    lx0, lx1 = max(0, int(fx - 0.42 * fw)), min(w, int(fx + 0.06 * fw))
    rx0, rx1 = max(0, int(fx + 0.94 * fw)), min(w, int(fx + 1.42 * fw))

    def _flank_frac(xa: int, xb: int, ya: int, yb: int) -> float:
        if xb <= xa + 2 or yb <= ya + 2:
            return 0.0
        pL = L[ya:yb, xa:xb]
        if is_studio:
            return float(np.mean((pL < 92.0) & (np.abs(pL - bg_med_L) > 24.0)))
        thr = max(68.0, face_mean_L * 0.58)
        return float(np.mean(pL < thr))

    left_d = _flank_frac(lx0, lx1, y0, y1)
    right_d = _flank_frac(rx0, rx1, y0, y1)
    flank_max = max(left_d, right_d)
    flank_mean = 0.5 * (left_d + right_d)
    flank_min = min(left_d, right_d)

    # Neck-to-shoulder drape & bare-skin exposure zone (y in [fy + 0.88*fh : fy + 1.32*fh])
    sy0, sy1 = max(0, int(fy + 0.88 * fh)), min(h, int(fy + 1.32 * fh))
    slx0, slx1 = max(0, int(fx - 0.35 * fw)), min(w, int(fx + 0.25 * fw))
    srx0, srx1 = max(0, int(fx + 0.75 * fw)), min(w, int(fx + 1.35 * fw))
    wy0, wy1 = max(0, int(fy - 0.35 * fh)), max(2, int(fy + 0.12 * fh))
    wlx0, wlx1 = max(0, int(fx - 0.60 * fw)), max(2, int(fx - 0.06 * fw))
    wrx0, wrx1 = min(w - 2, int(fx + 1.06 * fw)), min(w, int(fx + 1.60 * fw))

    def _shoulder_stats(xa: int, xb: int, ya: int, yb: int, wxa: int, wxb: int) -> Tuple[float, float]:
        if xb <= xa + 2 or yb <= ya + 2:
            return 0.0, 0.0
        pL = L[ya:yb, xa:xb]
        pA = A[ya:yb, xa:xb]
        pB = B[ya:yb, xa:xb]
        pg = grad[ya:yb, xa:xb]
        if is_studio:
            tex = float(np.mean((pL < 96.0) & (pg > 10.0)))
        else:
            tex = float(np.mean((pL < max(76.0, face_mean_L * 0.65)) & (pg > 16.0)))
        skin_mask = (np.abs(pA - face_a) < 12.0) & (np.abs(pB - face_b) < 15.0) & (pL > face_mean_L * 0.48)
        if not is_studio and wxb > wxa + 2 and wy1 > wy0 + 2:
            wL = L[wy0:wy1, wxa:wxb]
            wA = A[wy0:wy1, wxa:wxb]
            wB = B[wy0:wy1, wxa:wxb]
            wall_skin_like = float(
                np.mean((np.abs(wA - face_a) < 13.0) & (np.abs(wB - face_b) < 16.0) & (wL > face_mean_L * 0.45))
            )
            if wall_skin_like >= 0.25 and wL.size >= 16:
                med_wL = float(np.median(wL))
                med_wA = float(np.median(wA))
                med_wB = float(np.median(wB))
                wall_de = np.sqrt((pL - med_wL) ** 2 + (pA - med_wA) ** 2 + (pB - med_wB) ** 2)
                skin_mask = skin_mask & (wall_de > 15.5)
        skin = float(np.mean(skin_mask))
        return tex, skin

    sl_tex, sl_skin = _shoulder_stats(slx0, slx1, sy0, sy1, wlx0, wlx1)
    sr_tex, sr_skin = _shoulder_stats(srx0, srx1, sy0, sy1, wrx0, wrx1)

    # Crown height/density above forehead [fy - 0.45*fh : fy]
    cy0, cy1 = max(0, int(fy - 0.45 * fh)), max(1, int(fy))
    cx0, cx1 = max(0, int(fx + 0.08 * fw)), min(w, int(fx + 0.92 * fw))
    if cx1 > cx0 + 2 and cy1 > cy0 + 2:
        cL = L[cy0:cy1, cx0:cx1]
        cg = grad[cy0:cy1, cx0:cx1]
        crown_d = float(np.mean((cL < 92.0) & (np.abs(cL - bg_med_L) > 24.0))) if is_studio else float(np.mean(cL < max(68.0, face_mean_L * 0.58)))
        crown_tex = float(np.mean((cL < (96.0 if is_studio else max(80.0, face_mean_L * 0.65))) & (cg > (10.0 if is_studio else 15.0))))
    else:
        crown_d, crown_tex = 0.0, 0.0

    # Side-ear low-bun protrusion zone [fy + 0.35*fh : fy + 0.88*fh] outside temple/jaw
    by0, by1 = max(0, int(fy + 0.35 * fh)), min(h, int(fy + 0.88 * fh))
    blx0, blx1 = max(0, int(fx - 0.38 * fw)), max(1, int(fx - 0.02 * fw))
    brx0, brx1 = min(w - 1, int(fx + 1.02 * fw)), min(w, int(fx + 1.38 * fw))
    bun_l = _flank_frac(blx0, blx1, by0, by1)
    bun_r = _flank_frac(brx0, brx1, by0, by1)

    return {
        "hair_flank_max": round(flank_max, 4),
        "hair_flank_mean": round(flank_mean, 4),
        "hair_flank_min": round(flank_min, 4),
        "shoulder_tex_max": round(max(sl_tex, sr_tex), 4),
        "shoulder_skin_max": round(max(sl_skin, sr_skin), 4),
        "shoulder_skin_min": round(min(sl_skin, sr_skin), 4),
        "shoulder_skin_mean": round(0.5 * (sl_skin + sr_skin), 4),
        "crown_tex": round(crown_tex, 4),
        "crown_d": round(crown_d, 4),
        "side_bun_max": round(max(bun_l, bun_r), 4),
        "is_studio": 1.0 if is_studio else 0.0,
    }


def _infer_bible_cast_traits(char_rec: Optional[Dict[str, Any]], fallback_slug: str = "") -> Dict[str, Any]:
    """Deterministically derives `gender`, `expected_hair_state`, `expected_glasses`, and `expects_trousers` from `episode_bible.json`."""
    rec = char_rec or {}
    cid = str(rec.get("character_id") or fallback_slug or "").lower()
    name = str(rec.get("name") or fallback_slug.replace("_", " ")).lower()
    aa = str(rec.get("age_appearance") or "")
    fs = str(rec.get("facial_structure") or "")
    ward = str(rec.get("locked_wardrobe") or "")

    blob_raw = f"{aa} {fs}".lower()
    blob = re.sub(r"\([^)]*never[^)]*\)", " ", blob_raw)
    blob = re.sub(r"(?:strictly\s+)?never\s+[^,.;)]+", " ", blob)
    w_low = ward.lower()

    if re.search(r"\bfemale\b", blob_raw):
        gender = "female"
    elif re.search(r"\bmale\b", blob_raw):
        gender = "male"
    else:
        female_Hints = (
            "woman", "nurse", "purser", "waitress", "maid", "housekeeper", "hostess", "matron",
            "matriarch", "mother-in-law", "heiress", "mistress", "bride", "fiancee", "fiancée",
            "claire", "elena", "eleanor", "livia", "sarah", "margaret", "catherine", "katherine",
            "rachel", "maya", "grace", "hannah", "olivia", "clara", "rosa", "diana", "nora", "camila",
            "valerie", "evelyn", "martha", "linda", "chloe", "sofia", "naomi", "tessa", "victoria",
            "vanessa", "brenda", "amara", "vivian", "celeste", "scarlett", "serena", "camille", "audrey",
        )
        is_fem = any(t in f"{cid} {name}" or t in blob_raw for t in female_Hints) or any(
            k in w_low for k in ("evening gown", "gown", "halter", "stiletto", "pointed-toe heels")
        )
        gender = "female" if is_fem else "male"

    if any(k in blob for k in ("chignon", "updo", "french twist", "crown bun", "low bun", "sleek bun")) or re.search(r"\bbun\b", blob):
        expected_hair_state = "updo"
    elif gender == "female" and any(
        k in blob for k in ("waves", "wavy", "swept", "cascading", "shoulder-length", "shoulder-grazing", "waist-length", "blowout", "flowing", "loose")
    ):
        expected_hair_state = "loose_down"
    else:
        expected_hair_state = "short"

    eye_clean = re.sub(
        r"\b(?:zero|no|without)\s+(?:[a-z\-]+\s+){0,3}(?:eyeglasses|spectacles|glasses|eyewear)\b",
        " ",
        blob,
    )
    expected_glasses = bool(
        any(k in eye_clean for k in ("eyeglasses", "spectacles")) or re.search(r"\bglasses\b", eye_clean)
    )

    w_clean = w_low
    for _tok in ("dress shirt", "dress shirts", "dress shoes", "dress shoe", "dress watch", "dress socks"):
        w_clean = w_clean.replace(_tok, "")
    if gender == "male":
        expects_trousers = True
    elif any(k in w_clean for k in ("trousers", "pants", "slacks")) and "gown" not in w_clean:
        expects_trousers = True
    elif any(k in w_clean for k in ("gown", "dress", "skirt")):
        expects_trousers = False
    else:
        expects_trousers = True

    w_pos = re.sub(r"\([^)]*(?:never|not|zero|no|without)[^)]*\)", " ", w_low)
    w_pos = re.sub(r"(?:strictly\s+)?(?:never|not|zero|no|without)\s+[^,.;)]+", " ", w_pos)
    expects_high_neck = bool(
        any(k in w_pos for k in ("high-neck", "high neck", "halter", "turtleneck", "mock-neck"))
        and not any(k in w_pos for k in ("v-neck", "plunging", "sweetheart", "off-shoulder"))
    )

    return {
        "gender": gender,
        "expected_hair_state": expected_hair_state,
        "expected_glasses": expected_glasses,
        "expects_trousers": expects_trousers,
        "expects_high_neck": expects_high_neck,
    }


def _check_high_neck_collar_integrity(
    bgr: np.ndarray,
    face: DetectedFaceMetrics,
    prof: AnchorBiometricProfile,
) -> Optional[str]:
    """Rejects plunging V-neck morphs when a character's locked wardrobe specifies a high-neck halter/turtleneck."""
    if not prof.expects_high_neck or prof.torso_ab is None or face.box[3] < 85:
        return None
    h, w = bgr.shape[:2]
    fx, fy, fw, fh = face.box
    cy0, cy1 = min(h - 4, int(fy + 1.24 * fh)), min(h, int(fy + 1.68 * fh))
    cx0, cx1 = max(0, int(fx + 0.28 * fw)), min(w, int(fx + 0.72 * fw))
    if (cy1 - cy0) < 16 or (cx1 - cx0) < 16:
        return None
    patch_lab = cv2.cvtColor(bgr[cy0:cy1, cx0:cx1], cv2.COLOR_BGR2LAB).astype(np.float32)
    fL, fA, fB = face.cie_lab
    cv_fL = fL * 2.55
    cv_fA = fA + 128.0
    cv_fB = fB + 128.0
    skin_mask = (
        (np.abs(patch_lab[:, :, 1] - cv_fA) < 12.5)
        & (np.abs(patch_lab[:, :, 2] - cv_fB) < 15.5)
        & (patch_lab[:, :, 0] > max(32.0, cv_fL * 0.45))
    )
    skin_frac = float(np.mean(skin_mask))
    m_a, m_b = float(np.mean(patch_lab[:, :, 1])), float(np.mean(patch_lab[:, :, 2]))
    ab_to_gown = math.hypot(m_a - prof.torso_ab[0], m_b - prof.torso_ab[1])
    if skin_frac >= 0.38 and ab_to_gown >= 16.5:
        return f"high_neck_collar_morphed_to_vneck_plunge({prof.cast_id}:skin={skin_frac:.2f},dAB={ab_to_gown:.1f})"
    return None


def _check_scene_face_hairstyle_vs_anchor(
    bgr: np.ndarray,
    face: DetectedFaceMetrics,
    prof: AnchorBiometricProfile,
) -> Optional[str]:
    """
    Evaluates whether a detected character face in a keyframe or video frame violates its
    locked `expected_hair_state` (`'loose_down'` vs `'updo'`).
    """
    if not prof.expected_hair_state or prof.expected_hair_state == "short":
        return None
    hm = compute_face_hair_silhouette(bgr, face.box)
    flk_max = hm["hair_flank_max"]
    flk_min = hm["hair_flank_min"]
    flk_mean = hm["hair_flank_mean"]
    sh_tex = hm["shoulder_tex_max"]
    sh_skin_max = hm["shoulder_skin_max"]
    sh_skin_min = hm["shoulder_skin_min"]
    cr_tex = hm["crown_tex"]

    if prof.expected_hair_state == "loose_down":
        # When BOTH neck/shoulder flanks carry dense dark hair (`flk_max >= 0.48` and `flk_min >= 0.20`)
        # with textured waves (`sh_tex >= 0.36`) — or wide framing where small dark shoulder regions reduce
        # edge density (`face.rel_h < 0.22 and flk_min >= 0.24`) — hair is draped down across both sides
        # even if warm travertine/display walls mimic skin chrominance behind the shoulders.
        has_bilateral_draped_waves = (
            flk_max >= 0.48
            and flk_min >= 0.20
            and (sh_tex >= 0.36 or (face.rel_h < 0.22 and flk_min >= 0.24))
        )
        # Loose shoulder waves MUST drape over at least one shoulder/clavicle rather than pulling into a bare-necked bun:
        # 1) Bright/lit background where neither shoulder flank has dark hair (`flk_max < 0.42`)
        # 2) One shoulder is 100% bare (`flk_min < 0.05`, `flk_max < 0.62`) with high bare neck/shoulder skin (`sh_skin_max >= 0.30`, e.g. bun in exterior lighting; >=0.65 over one shoulder = asymmetric sweep)
        # 3) Profile/3-4 bun against dark room wall where nape/neck is bare (`sh_skin_max >= 0.50`) without textured shoulder curls (`sh_tex < 0.46`)
        # 4) Frontal pulled-back updo where BOTH neck/collarbone flanks expose bare skin (`sh_skin_min >= 0.17` and `sh_skin_max >= 0.37` and `cr_tex < 0.46`)
        if not has_bilateral_draped_waves and (
            flk_max < 0.42
            or (flk_min < 0.05 and flk_max < 0.48 and sh_skin_max >= 0.30)
            or (flk_max < 0.48 and sh_skin_max >= 0.50 and sh_tex < 0.46)
            or (face.rel_h >= 0.11 and flk_max < 0.48 and sh_skin_min >= 0.165 and sh_skin_max >= 0.37 and cr_tex < 0.52)
        ):
            return (
                f"{prof.cast_id}_loose_hair_pulled_into_bun("
                f"flk_max={flk_max:.2f},flk_min={flk_min:.2f},sh_skin=({sh_skin_min:.2f},{sh_skin_max:.2f}),sh_tex={sh_tex:.2f})"
            )
    elif prof.expected_hair_state == "updo":
        if hm["is_studio"] > 0.5 and flk_mean > 0.38:
            return f"{prof.cast_id}_updo_rendered_with_loose_shoulder_hair(flk_mean={flk_mean:.2f})"
        # High-crown unpinned bob/puff flip on close-up; exclude grey-streaked sleek updos whose crown texture stays below puffy-bob levels without side hair mass.
        if face.rel_h >= 0.30 and (cr_tex >= 0.56 or (cr_tex >= 0.44 and hm["hair_flank_mean"] > 0.30)):
            return f"{prof.cast_id}_updo_crown_bob_flip(crown_tex={cr_tex:.2f},sh_skin=({sh_skin_min:.2f},{sh_skin_max:.2f}))"
    return None


def _build_repair_directives(reasons: Sequence[str]) -> List[str]:
    directives: List[str] = []
    joined = " ".join(str(r) for r in reasons).lower()
    if "hairstyle_flip" in joined or "loose_hair_pulled_into_bun" in joined or "updo_" in joined:
        directives.append(
            "IMMUTABLE HAIRSTYLE & EYEWEAR CONTINUITY LOCK: keep every character's exact locked hairstyle state "
            "(loose flowing shoulder waves MUST drape visibly over shoulders and NEVER be tied in a bun; sleek low buns MUST stay pinned neatly with bare neck/shoulders) and exact eyewear state in every frame."
        )
    if "wrong_speaker_talking" in joined or "both_characters_talking" in joined:
        directives.append(
            "STRICT SINGLE ACTIVE SPEAKER IN TWO-SHOT: ONLY the named speaking character opens their mouth and speaks the quoted line aloud; "
            "the other listener in frame MUST keep their mouth and lips 100% closed in silent attentive reaction from start to finish."
        )
    if "lips_frozen_mute" in joined:
        directives.append(
            "CLEAR EXPRESSIVE LIP-SYNC ARTICULATION: the speaking character must visibly articulate every syllable of the quoted line with natural mouth and jaw movement."
        )
    if "silent_shot_" in joined:
        directives.append(
            "STRICT SILENT NON-VERBAL VISUAL BEAT: zero spoken words, zero whispers, and zero mouth talking; all characters keep lips completely closed."
        )
    if "expected=2" in joined or "expected=3" in joined or "twoshot_stage_axis_lr_swapped" in joined:
        directives.append(
            "TWO-CHARACTER MASTER MEDIUM TWO-SHOT: clearly frame BOTH named characters side-by-side on their locked "
            "screen-left and screen-right sides in full unobstructed view with both faces and both eyes clearly visible."
        )
    elif "ots_edge_intruder" in joined or "extra_or_missing_face" in joined or "face_count_mismatch" in joined:
        directives.append(
            "STRICT SINGLE-SUBJECT REVERSE MEDIUM CLOSE-UP: frame ONLY the single named speaker in a directional "
            "30-degree off-camera reverse gaze with unobstructed shallow-DOF background bokeh across both left and right edges "
            "and zero foreground shoulder, arm, or second person."
        )
    if "90deg" in joined or "profile" in joined:
        directives.append(
            "DIRECTIONAL 30-DEGREE 3/4 CONVERSATIONAL ANGLE: keep both eyes clearly visible in a natural 30-degree "
            "three-quarter turn across the conversation axis (never flat 90-degree side profile and never 0-degree lens stare)."
        )
    if "skin_tone" in joined or "craniofacial" in joined or "skin_contrast" in joined:
        directives.append(
            "LOCK EXACT CAST IDENTITY & NATURAL SKIN MELANIN TONE to the attached @Character studio reference."
        )
    if "duplicate" in joined:
        directives.append(
            "VARIED CINEMA BLOCKING: use a fresh distinct composition and subtle natural weight shift."
        )
    return directives


class QCGateVerdict(dict):
    """
    Hybrid typed verdict + JSON-serializable `dict` so callers can use EITHER
    `verdict.passed` / `verdict.reasons` OR `verdict["passed"]` / `verdict.get(...)` / `**verdict`.
    """

    def __init__(
        self,
        passed: bool,
        stage: str,
        reasons: Optional[List[str]] = None,
        metrics: Optional[Dict[str, Any]] = None,
        min_safe_trim_end_sec: Optional[float] = 0.0,
        recommended_trim_start_sec: Optional[float] = 0.0,
        recommended_trim_end_sec: Optional[float] = 0.0,
        repair_directives: Optional[List[str]] = None,
    ) -> None:
        r_list = list(reasons or [])
        m_dict = dict(metrics or {})
        rep_list = list(repair_directives) if repair_directives is not None else (
            _build_repair_directives(r_list) if not passed else []
        )
        super().__init__(
            passed=bool(passed),
            stage=str(stage),
            reasons=r_list,
            metrics=m_dict,
            min_safe_trim_end_sec=float(min_safe_trim_end_sec or 0.0),
            recommended_trim_start_sec=float(recommended_trim_start_sec or 0.0),
            recommended_trim_end_sec=float(recommended_trim_end_sec or 0.0),
            repair_directives=rep_list,
        )

    @property
    def passed(self) -> bool:
        return bool(self["passed"])

    @property
    def stage(self) -> str:
        return str(self["stage"])

    @property
    def reasons(self) -> List[str]:
        return self["reasons"]

    @property
    def metrics(self) -> Dict[str, Any]:
        return self["metrics"]

    @property
    def min_safe_trim_end_sec(self) -> float:
        return float(self["min_safe_trim_end_sec"])

    @property
    def recommended_trim_start_sec(self) -> float:
        return float(self["recommended_trim_start_sec"])

    @property
    def recommended_trim_end_sec(self) -> float:
        return float(self["recommended_trim_end_sec"])


def file_sha256(path: Path, chunk_size: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(chunk_size):
            h.update(chunk)
    return h.hexdigest()


def write_qc_seal(
    media_path: Path,
    verdict: Optional[Any] = None,
    extra: Optional[Dict[str, Any]] = None,
    *,
    stage: Optional[str] = None,
    gate_summary: Optional[Dict[str, Any]] = None,
) -> Path:
    seal_path = media_path.with_suffix(media_path.suffix + ".qc_seal.json")
    if isinstance(verdict, dict):
        passed_val = bool(verdict.get("passed", True))
        stage_val = str(stage or verdict.get("stage", "unknown"))
        reasons_val = list(verdict.get("reasons", []))
        metrics_val = dict(verdict.get("metrics", {}))
    elif verdict is not None:
        passed_val = bool(getattr(verdict, "passed", True))
        stage_val = str(stage or getattr(verdict, "stage", "unknown"))
        reasons_val = list(getattr(verdict, "reasons", []))
        metrics_val = dict(getattr(verdict, "metrics", {}))
    else:
        gs = dict(gate_summary or {})
        passed_val = bool(gs.get("passed", True))
        stage_val = str(stage or gs.get("stage", "unknown"))
        reasons_val = list(gs.get("reasons", []))
        metrics_val = gs

    payload = {
        "schema_version": QC_SCHEMA_VERSION,
        "media_file": media_path.name,
        "media_sha256": file_sha256(media_path) if media_path.exists() else "",
        "passed": passed_val,
        "stage": stage_val,
        "reasons": reasons_val,
        "metrics": metrics_val,
        **(extra or {}),
    }
    seal_path.parent.mkdir(parents=True, exist_ok=True)
    seal_path.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    return seal_path


def verify_qc_seal(
    media_path: Path,
    expected_stage: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    if not media_path.exists() or media_path.stat().st_size < 256:
        return None
    seal_path = media_path.with_suffix(media_path.suffix + ".qc_seal.json")
    if not seal_path.exists():
        return None
    try:
        data = json.loads(seal_path.read_text(encoding="utf-8"))
        if data.get("schema_version") != QC_SCHEMA_VERSION:
            return None
        if not bool(data.get("passed", False)):
            return None
        if expected_stage and data.get("stage") and data.get("stage") != expected_stage:
            return None
        if data.get("media_sha256") != file_sha256(media_path):
            return None
        return data
    except Exception:
        return None


# ==============================================================================
# 2. THREAD-SAFE OPENCV YUNET + SFACE + CONTAINMENT-NMS DETECTOR BACKEND
# ==============================================================================


class CraniofacialVisionBackend:
    """
    Uses OpenCV 4.14 native C++ `cv2.FaceDetectorYN` (YuNet, 227 KB ONNX, ~6ms/frame CPU)
    + optional `cv2.FaceRecognizerSF` (SFace, 36.9 MB ONNX) with automatic model caching
    in `backend/assets/models/` and deterministic Containment-NMS Haar fallback if offline.
    """

    def __init__(self, models_dir: Path, auto_download: bool = True) -> None:
        self.models_dir = models_dir
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._yunet: Optional[Any] = None
        self._sface: Optional[Any] = None
        self._init_models(auto_download=auto_download)

        hc = cv2.data.haarcascades
        self._c_front1 = cv2.CascadeClassifier(hc + "haarcascade_frontalface_default.xml")
        self._c_front2 = cv2.CascadeClassifier(hc + "haarcascade_frontalface_alt2.xml")
        self._c_prof = cv2.CascadeClassifier(hc + "haarcascade_profileface.xml")

    @property
    def has_yunet(self) -> bool:
        return self._yunet is not None

    @property
    def has_sface(self) -> bool:
        return self._sface is not None

    def _download_if_missing(self, url: str, dst: Path) -> bool:
        if dst.exists() and dst.stat().st_size > 50_000:
            return True
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "CStudio-QC/1.0"})
            data = urllib.request.urlopen(req, timeout=20).read()
            if len(data) > 50_000:
                tmp = dst.with_suffix(".tmp")
                tmp.write_bytes(data)
                tmp.replace(dst)
                return True
        except Exception as exc:
            logger.warning("Offline/failed bootstrap for %s: %s", dst.name, exc)
        return False

    def _init_models(self, auto_download: bool) -> None:
        yunet_path = self.models_dir / "face_detection_yunet_2023mar.onnx"
        sface_path = self.models_dir / "face_recognition_sface_2021dec.onnx"
        if auto_download:
            self._download_if_missing(YUNET_URL, yunet_path)
            self._download_if_missing(SFACE_URL, sface_path)
        if yunet_path.exists():
            try:
                self._yunet = cv2.FaceDetectorYN.create(str(yunet_path), "", (640, 360), 0.50, 0.30, 5000)
            except Exception as exc:
                logger.warning("YuNet init error: %s", exc)
        if sface_path.exists():
            try:
                self._sface = cv2.FaceRecognizerSF.create(str(sface_path), "")
            except Exception as exc:
                logger.warning("SFace init error: %s", exc)

    @staticmethod
    def _extract_skin_lab_ita(
        lab_img: np.ndarray, x: int, y: int, w: int, h: int
    ) -> Tuple[Tuple[float, float, float], float]:
        H, W = lab_img.shape[:2]
        cx0, cx1 = max(0, int(x + 0.22 * w)), min(W, int(x + 0.78 * w))
        cy0, cy1 = max(0, int(y + 0.18 * h)), min(H, int(y + 0.68 * h))
        if cx1 - cx0 < 4 or cy1 - cy0 < 4:
            return (50.0, 12.0, 16.0), 0.0
        patch = lab_img[cy0:cy1, cx0:cx1].reshape(-1, 3).astype(np.float32)
        L_c = patch[:, 0] * (100.0 / 255.0)
        a_c = patch[:, 1] - 128.0
        b_c = patch[:, 2] - 128.0
        skin_sel = (L_c > 18.0) & (L_c < 88.0) & (a_c > 3.0) & (b_c > 4.0)
        if np.count_nonzero(skin_sel) >= 20:
            Lm = float(np.percentile(L_c[skin_sel], 60))
            am = float(np.median(a_c[skin_sel]))
            bm = float(np.median(b_c[skin_sel]))
        else:
            Lm, am, bm = float(np.median(L_c)), float(np.median(a_c)), float(np.median(b_c))
        ita = math.degrees(math.atan2(Lm - 50.0, max(1.0, bm)))
        return (round(Lm, 2), round(am, 2), round(bm, 2)), round(ita, 2)

    @staticmethod
    def _extract_wardrobe_hist(bgr: np.ndarray, x: int, y: int, w: int, h: int) -> Optional[np.ndarray]:
        H, W = bgr.shape[:2]
        tx0, tx1 = max(0, int(x - 0.35 * w)), min(W, int(x + 1.35 * w))
        ty0, ty1 = min(H - 1, int(y + 1.05 * h)), min(H, int(y + 2.35 * h))
        if tx1 - tx0 < 20 or ty1 - ty0 < 20:
            return None
        torso_hsv = cv2.cvtColor(bgr[ty0:ty1, tx0:tx1], cv2.COLOR_BGR2HSV)
        hist = cv2.calcHist([torso_hsv], [0, 1, 2], None, [12, 8, 6], [0, 180, 0, 256, 0, 256])
        cv2.normalize(hist, hist)
        return hist.flatten()

    def detect_faces(
        self,
        bgr: np.ndarray,
        score_thr: float = 0.74,
        min_fg_rel_h: float = 0.095,
        compute_embeddings: bool = False,
    ) -> List[DetectedFaceMetrics]:
        H, W = bgr.shape[:2]
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
        results: List[DetectedFaceMetrics] = []

        if self._yunet is not None:
            in_w = 640
            in_h = max(64, int(round(640.0 * H / max(W, 1))))
            small = cv2.resize(bgr, (in_w, in_h), interpolation=cv2.INTER_AREA)
            sx, sy = W / float(in_w), H / float(in_h)
            with self._lock:
                self._yunet.setInputSize((in_w, in_h))
                self._yunet.setScoreThreshold(score_thr)
                _, raw = self._yunet.detect(small)

            if raw is not None:
                for row in raw:
                    r_full = row.copy()
                    r_full[0:14:2] *= sx
                    r_full[1:14:2] *= sy
                    x, y, w, h = float(r_full[0]), float(r_full[1]), float(r_full[2]), float(r_full[3])
                    score = float(r_full[14])
                    x0, y0 = max(0, int(x)), max(0, int(y))
                    x1, y1 = min(W, int(x + w)), min(H, int(y + h))
                    bw, bh = x1 - x0, y1 - y0
                    if bw < 16 or bh < 16:
                        continue

                    aspect_wh = bw / max(float(bh), 1.0)
                    is_border_box = (x0 <= 18) or (x1 >= W - 18)
                    if score < 0.84:
                        min_asp = 0.24 if is_border_box else 0.48
                        if not (min_asp <= aspect_wh <= 0.92):
                            continue
                        cx0, cx1 = max(0, int(x0 + 0.22 * bw)), min(W, int(x0 + 0.78 * bw))
                        cy0, cy1 = max(0, int(y0 + 0.18 * bh)), min(H, int(y0 + 0.68 * bh))
                        if cx1 - cx0 >= 4 and cy1 - cy0 >= 4:
                            p_lab = lab[cy0:cy1, cx0:cx1].reshape(-1, 3).astype(np.float32)
                            L_c = p_lab[:, 0] * (100.0 / 255.0)
                            a_c = p_lab[:, 1] - 128.0
                            b_c = p_lab[:, 2] - 128.0
                            skin_ratio = float(
                                np.mean((L_c > 16.0) & (L_c < 90.0) & (a_c > 2.5) & (b_c > 3.5))
                            )
                            if skin_ratio < 0.12:
                                continue

                    rel_h = h / max(H, 1)
                    rel_w = w / max(W, 1)
                    gray_roi = cv2.cvtColor(bgr[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
                    lap_var = float(cv2.Laplacian(gray_roi, cv2.CV_64F).var())
                    min_lap_thr = 2.5 if (is_border_box and rel_h >= 0.24) else 18.0
                    is_fg = (
                        (rel_h >= min_fg_rel_h)
                        and (lap_var >= min_lap_thr)
                        and not (rel_h < 0.14 and lap_var < 30.0)
                    )

                    re_x, re_y, le_x, le_y, no_x, no_y = (
                        float(r_full[4]),
                        float(r_full[5]),
                        float(r_full[6]),
                        float(r_full[7]),
                        float(r_full[8]),
                        float(r_full[9]),
                    )
                    eye_dx = abs(le_x - re_x)
                    eye_span_ratio = eye_dx / max(w, 1.0)
                    nose_out = (no_x < min(re_x, le_x) - 0.02 * w) or (no_x > max(re_x, le_x) + 0.02 * w)
                    is_prof90 = (eye_span_ratio < 0.22) or (nose_out and eye_span_ratio < 0.28)
                    edge_sliced = (x <= 8.0) or ((x + w) >= (W - 8.0))

                    cie_lab, ita_deg = self._extract_skin_lab_ita(lab, x0, y0, x1 - x0, y1 - y0)
                    emb = None
                    if compute_embeddings and is_fg and self._sface is not None:
                        try:
                            with self._lock:
                                aligned = self._sface.alignCrop(bgr, r_full.reshape(1, -1))
                                feat = self._sface.feature(aligned).flatten().astype(np.float32)
                                emb = feat / (np.linalg.norm(feat) + 1e-8)
                        except Exception:
                            emb = None

                    w_hist = (
                        self._extract_wardrobe_hist(bgr, x0, y0, x1 - x0, y1 - y0)
                        if compute_embeddings and is_fg
                        else None
                    )
                    h_flk_max, h_flk_mean = 0.0, 0.0
                    if is_fg:
                        _hm = compute_face_hair_silhouette(bgr, (x0, y0, x1 - x0, y1 - y0))
                        h_flk_max = _hm["hair_flank_max"]
                        h_flk_mean = _hm["hair_flank_mean"]
                    results.append(
                        DetectedFaceMetrics(
                            box=(x0, y0, x1 - x0, y1 - y0),
                            landmarks_5pt=tuple(float(v) for v in r_full[4:14]),
                            score=round(score, 4),
                            rel_h=round(rel_h, 4),
                            rel_w=round(rel_w, 4),
                            laplacian_var=round(lap_var, 2),
                            is_foreground=bool(is_fg),
                            eye_span_ratio=round(eye_span_ratio, 4),
                            nose_outside_eyes=bool(nose_out),
                            is_90deg_profile=bool(is_prof90),
                            edge_sliced=bool(edge_sliced),
                            cie_lab=cie_lab,
                            ita_deg=ita_deg,
                            hair_flank_max=h_flk_max,
                            hair_flank_mean=h_flk_mean,
                            sface_emb=emb,
                            wardrobe_hist=w_hist,
                        )
                    )
            results.sort(key=lambda f: f.box[0])
            return results

        return self._detect_faces_haar_containment_nms(bgr, lab, min_fg_rel_h)

    def _detect_faces_haar_containment_nms(
        self, bgr: np.ndarray, lab: np.ndarray, min_fg_rel_h: float
    ) -> List[DetectedFaceMetrics]:
        H, W = bgr.shape[:2]
        scale = 640.0 / max(W, 1)
        small = cv2.resize(bgr, (640, int(round(H * scale))), interpolation=cv2.INTER_AREA)
        clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8)).apply(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))
        min_sz = max(28, int(round(small.shape[0] * min_fg_rel_h)))
        cands = []
        for tag, cas, prio in [("f1", self._c_front1, 2.0), ("f2", self._c_front2, 2.0), ("pL", self._c_prof, 1.0)]:
            for (x, y, w, h) in cas.detectMultiScale(clahe, 1.08, 5, minSize=(min_sz, min_sz)):
                cands.append((int(x / scale), int(y / scale), int(w / scale), int(h / scale), tag, prio))
        for (x, y, w, h) in self._c_prof.detectMultiScale(cv2.flip(clahe, 1), 1.08, 5, minSize=(min_sz, min_sz)):
            rx = 640 - x - w
            cands.append((int(rx / scale), int(y / scale), int(w / scale), int(h / scale), "pR", 1.0))

        cands.sort(key=lambda c: (c[5], c[2] * c[3]), reverse=True)
        kept = []
        for (x, y, w, h, tag, prio) in cands:
            cx, cy = x + 0.5 * w, y + 0.5 * h
            if any(
                (max(0, min(x + w, kx + kw) - max(x, kx)) * max(0, min(y + h, ky + kh) - max(y, ky)))
                / max(1.0, min(w * h, kw * kh))
                > 0.50
                or math.hypot(cx - (kx + 0.5 * kw), cy - (ky + 0.5 * kh)) < 0.58 * max(w, kw)
                for (kx, ky, kw, kh, _, _) in kept
            ):
                continue
            kept.append((x, y, w, h, tag, prio))

        out: List[DetectedFaceMetrics] = []
        gray_full = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        for (x, y, w, h, tag, _) in kept:
            upper = gray_full[y : max(y + 2, y + int(0.60 * h)), x : max(x + 2, x + w)]
            uf = cv2.resize(upper, (64, 40), interpolation=cv2.INTER_AREA).astype(np.float32)
            s1, s2 = uf - uf.mean(), cv2.flip(uf, 1) - uf.mean()
            sym = float(np.sum(s1 * s2) / (np.linalg.norm(s1) * np.linalg.norm(s2) + 1e-6))
            cie_lab, ita = self._extract_skin_lab_ita(lab, x, y, w, h)
            out.append(
                DetectedFaceMetrics(
                    box=(x, y, w, h),
                    landmarks_5pt=(0.0,) * 10,
                    score=0.75,
                    rel_h=round(h / max(H, 1), 4),
                    rel_w=round(w / max(W, 1), 4),
                    laplacian_var=float(cv2.Laplacian(upper, cv2.CV_64F).var()),
                    is_foreground=(h / max(H, 1)) >= min_fg_rel_h,
                    eye_span_ratio=round(max(0.10, 0.45 * max(0.0, sym)), 4),
                    nose_outside_eyes=tag.startswith("p"),
                    is_90deg_profile=(tag.startswith("p") and sym < 0.35) or sym < 0.18,
                    edge_sliced=(x <= 8) or (x + w >= W - 8),
                    cie_lab=cie_lab,
                    ita_deg=ita,
                )
            )
        out.sort(key=lambda f: f.box[0])
        return out


# ==============================================================================
# 3. CAST ANCHOR BIOMETRIC REGISTRY (`master_anchors/C0X_*.png`)
# ==============================================================================


class AnchorBiometricRegistry:
    """Indexes `master_anchors/C0X_*.png` (+ `_body.png`) per episode."""

    def __init__(self, vision: CraniofacialVisionBackend, anchors_dir: Path) -> None:
        self.vision = vision
        self.anchors_dir = anchors_dir
        self.profiles: Dict[str, AnchorBiometricProfile] = {}
        self.reload()

    def reload(self) -> None:
        self.profiles.clear()
        if not self.anchors_dir.exists():
            return
        bible_chars: Dict[str, Dict[str, Any]] = {}
        bible_path = self.anchors_dir.parent / "episode_bible.json"
        if bible_path.exists():
            try:
                bible_raw = json.loads(bible_path.read_text(encoding="utf-8"))
                raw_chars = bible_raw.get("characters") or {}
                if isinstance(raw_chars, dict):
                    for k_c, v_c in raw_chars.items():
                        if isinstance(v_c, dict):
                            bible_chars[str(k_c).strip().lower()] = v_c
            except Exception:
                bible_chars = {}

        for png in sorted(self.anchors_dir.glob("C*.png")):
            if png.stem.endswith("_body"):
                continue
            bgr = cv2.imread(str(png))
            if bgr is None:
                continue
            faces = self.vision.detect_faces(bgr, score_thr=0.58, min_fg_rel_h=0.06, compute_embeddings=True)
            if not faces:
                continue
            f = max(faces, key=lambda item: item.rel_h)
            p_hair = compute_face_hair_silhouette(bgr, f.box)
            w_hist = f.wardrobe_hist
            t_ab: Optional[Tuple[float, float]] = None
            body_png = self.anchors_dir / f"{png.stem}_body.png"
            if body_png.exists():
                b_bgr = cv2.imread(str(body_png))
                if b_bgr is not None:
                    b_faces = self.vision.detect_faces(b_bgr, score_thr=0.52, min_fg_rel_h=0.04, compute_embeddings=True)
                    if b_faces:
                        bf_main = max(b_faces, key=lambda item: item.rel_h)
                        if bf_main.wardrobe_hist is not None:
                            w_hist = bf_main.wardrobe_hist
                        bh_i, bw_i = b_bgr.shape[:2]
                        bx_i, by_i, bfw_i, bfh_i = bf_main.box
                        ty0_b, ty1_b = min(bh_i - 8, by_i + int(1.25 * bfh_i)), min(bh_i, by_i + int(2.35 * bfh_i))
                        tx0_b, tx1_b = max(0, bx_i - int(0.15 * bfw_i)), min(bw_i, bx_i + int(1.15 * bfw_i))
                        if (ty1_b - ty0_b) >= 20 and (tx1_b - tx0_b) >= 20:
                            b_lab = cv2.cvtColor(b_bgr[ty0_b:ty1_b, tx0_b:tx1_b], cv2.COLOR_BGR2LAB).astype(np.float32)
                            t_ab = (round(float(np.mean(b_lab[:, :, 1])), 2), round(float(np.mean(b_lab[:, :, 2])), 2))

            short_id = png.stem.split("_")[0].upper()
            cid_slug = "_".join(png.stem.split("_")[1:]).lower()
            matched_bible = bible_chars.get(cid_slug)
            if matched_bible is None and cid_slug:
                for bk, bv in bible_chars.items():
                    if bk in cid_slug or cid_slug in bk:
                        matched_bible = bv
                        break
            traits = _infer_bible_cast_traits(matched_bible, fallback_slug=cid_slug)
            if not matched_bible:
                # Visual fallback if episode_bible.json does not exist yet
                if p_hair["hair_flank_max"] >= 0.65:
                    traits["expected_hair_state"] = "loose_down"
                elif traits["gender"] == "female" and p_hair["hair_flank_max"] <= 0.25:
                    traits["expected_hair_state"] = "updo"

            prof = AnchorBiometricProfile(
                cast_id=short_id,
                anchor_path=str(png),
                cie_lab=f.cie_lab,
                ita_deg=f.ita_deg,
                sface_emb=f.sface_emb,
                wardrobe_hist=w_hist,
                torso_ab=t_ab,
                hair_flank_max=p_hair["hair_flank_max"],
                hair_flank_mean=p_hair["hair_flank_mean"],
                crown_tex=p_hair["crown_tex"],
                expected_hair_state=traits["expected_hair_state"],
                expected_glasses=traits["expected_glasses"],
                gender=traits["gender"],
                expects_trousers=traits["expects_trousers"],
                expects_high_neck=traits["expects_high_neck"],
            )
            self.profiles[short_id] = prof
            self.profiles[png.stem.lower()] = prof
            if cid_slug:
                self.profiles[cid_slug] = prof

    def resolve(self, cast_token: str) -> Optional[AnchorBiometricProfile]:
        if not cast_token:
            return None
        tok = cast_token.strip()
        short = tok.split("_")[0].upper()
        if short in self.profiles:
            return self.profiles[short]
        low = re.sub(r"[^a-z0-9]+", "_", tok.lower()).strip("_")
        if low in self.profiles:
            return self.profiles[low]
        for k, v in self.profiles.items():
            if low and (low in k.lower() or k.lower() in low):
                return v
        honorifics = {"chairman", "matriarch", "director", "captain", "doctor", "nurse", "officer", "steward", "stoker", "madam", "mister"}
        sub_toks = [t for t in low.split("_") if len(t) >= 4 and t not in honorifics]
        for st_tok in sub_toks:
            for k, v in self.profiles.items():
                if st_tok in k.lower().split("_"):
                    return v
        return None


AnchorRegistry = AnchorBiometricRegistry
_SHARED_ANCHOR_VISION: Optional[CraniofacialVisionBackend] = None


def verify_master_anchor_pair(
    portrait_path: Path,
    body_path: Path,
    gender: str = "",
    expects_trousers: bool = True,
    expected_hair_state: str = "",
    vision_backend: Optional[CraniofacialVisionBackend] = None,
) -> Dict[str, Any]:
    """
    Validates `(C0X_name.png, C0X_name_body.png)` studio master anchor pair:
      1. Identity lock (`SFace cos_sim >= 0.45`) between portrait and full-body anchor.
      2. Foreground lower-garment silhouette check on `#E4E4E4` studio backdrop across the
         lower calf/shin zone (`72%..88%` of standing figure height): when `expects_trousers=True`
         (and ALWAYS for `gender == 'male'`), requires a clear two-leg studio-gray separation gap
         and rejects continuous wide skirt/dress/gown trapezoids!
      3. Portrait-vs-body hairstyle & head silhouette consistency (rejecting loose-vs-bun flips
         and severe bun/crown cropping such as `C05_margaret_cross_body.png`).
    """
    global _SHARED_ANCHOR_VISION
    portrait_path = Path(portrait_path)
    body_path = Path(body_path)
    if not portrait_path.exists() or not body_path.exists():
        return {"passed": False, "reasons": ["missing_portrait_or_body_anchor"]}

    p_bgr = cv2.imread(str(portrait_path))
    b_bgr = cv2.imread(str(body_path))
    if p_bgr is None or b_bgr is None:
        return {"passed": False, "reasons": ["unreadable_portrait_or_body_anchor"]}

    # Auto-infer traits from sibling episode_bible.json if caller omitted gender / hair state
    cid_slug = "_".join(portrait_path.stem.split("_")[1:]).lower()
    bible_path = portrait_path.parent.parent / "episode_bible.json"
    inferred: Dict[str, Any] = {}
    if bible_path.exists():
        try:
            b_data = json.loads(bible_path.read_text(encoding="utf-8"))
            c_map = b_data.get("characters") or {}
            rec = c_map.get(cid_slug)
            if rec is None and isinstance(c_map, dict):
                for bk, bv in c_map.items():
                    if bk.lower() == cid_slug or (cid_slug and cid_slug in bk.lower()):
                        rec = bv
                        break
            if isinstance(rec, dict):
                inferred = _infer_bible_cast_traits(rec, fallback_slug=cid_slug)
        except Exception:
            inferred = {}

    eff_gender = (gender or inferred.get("gender") or "").strip().lower()
    eff_hair_state = (expected_hair_state or inferred.get("expected_hair_state") or "").strip().lower()
    if eff_gender == "male":
        eff_expects_trousers = True
    elif "expects_trousers" in inferred and gender == "" and expects_trousers is True:
        eff_expects_trousers = bool(inferred["expects_trousers"])
    else:
        eff_expects_trousers = bool(expects_trousers)

    vb = vision_backend
    if vb is None:
        if _SHARED_ANCHOR_VISION is None:
            _SHARED_ANCHOR_VISION = CraniofacialVisionBackend(
                models_dir=(Path(__file__).resolve().parents[1] / "assets" / "models"),
                auto_download=True,
            )
        vb = _SHARED_ANCHOR_VISION

    p_faces = vb.detect_faces(p_bgr, score_thr=0.55, min_fg_rel_h=0.06, compute_embeddings=True)
    b_faces = vb.detect_faces(b_bgr, score_thr=0.50, min_fg_rel_h=0.04, compute_embeddings=True)
    if not p_faces or not b_faces:
        return {"passed": False, "reasons": ["missing_face_in_portrait_or_body_anchor"]}

    pf = max(p_faces, key=lambda item: item.rel_h)
    bf = max(b_faces, key=lambda item: item.rel_h)
    reasons: List[str] = []

    cos_sim = 0.0
    if pf.sface_emb is not None and bf.sface_emb is not None:
        cos_sim = float(np.dot(pf.sface_emb, bf.sface_emb))
        if cos_sim < 0.45:
            reasons.append(f"portrait_body_identity_mismatch(cos={cos_sim:.3f}<0.45)")

    # --- 1. Foreground standing silhouette segmentation on #E4E4E4 studio backdrop ---
    bh, bw = b_bgr.shape[:2]
    bx, by, bfw, bfh = bf.box
    bcx = bx + 0.5 * bfw
    b_lab = cv2.cvtColor(b_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    b_L = b_lab[:, :, 0]

    ml0, ml1 = int(0.06 * bw), max(int(0.06 * bw) + 4, int(0.22 * bw))
    mr0, mr1 = int(0.78 * bw), max(int(0.78 * bw) + 4, int(0.94 * bw))
    row_bg = 0.5 * (
        np.median(b_bgr[:, ml0:ml1, :].astype(np.float32), axis=1)
        + np.median(b_bgr[:, mr0:mr1, :].astype(np.float32), axis=1)
    )
    diff_map = np.linalg.norm(b_bgr.astype(np.float32) - row_bg[:, None, :], axis=2)
    fg_raw = np.zeros((bh, bw), dtype=np.uint8)
    x_lim0 = max(0, int(bcx - 2.5 * bfw))
    x_lim1 = min(bw, int(bcx + 2.5 * bfw))
    fg_mask_roi = (diff_map[6 : max(7, bh - 6), x_lim0:x_lim1] > 32.0) & ~(
        (diff_map[6 : max(7, bh - 6), x_lim0:x_lim1] < 68.0)
        & (b_L[6 : max(7, bh - 6), x_lim0:x_lim1] > 175.0)
    )
    fg_raw[6 : max(7, bh - 6), x_lim0:x_lim1] = fg_mask_roi.astype(np.uint8)
    fg_raw = cv2.morphologyEx(fg_raw, cv2.MORPH_OPEN, np.ones((3, 3), dtype=np.uint8))

    num_lbl, lbl_img, stats, _ = cv2.connectedComponentsWithStats(fg_raw, connectivity=8)
    seed_x = max(0, min(bw - 1, int(bcx)))
    seed_y = max(0, min(bh - 1, int(by + 2.0 * bfh)))
    chosen_lbl = int(lbl_img[seed_y, seed_x])
    if chosen_lbl == 0 and num_lbl > 1:
        # Pick largest component near horizontal center bcx
        best_area = 0
        for k_lbl in range(1, num_lbl):
            lx_k = int(stats[k_lbl, cv2.CC_STAT_LEFT])
            lw_k = int(stats[k_lbl, cv2.CC_STAT_WIDTH])
            area_k = int(stats[k_lbl, cv2.CC_STAT_AREA])
            if lx_k <= seed_x <= (lx_k + lw_k) and area_k > best_area:
                best_area = area_k
                chosen_lbl = k_lbl
    fg_fig = (lbl_img == chosen_lbl) if chosen_lbl > 0 else (fg_raw > 0)

    ys_fg = np.where(np.any(fg_fig, axis=1))[0]
    calf_fill_med = 0.0
    calf_gap_med = 0.0
    calf_gap_frac = 0.0
    if ys_fg.size >= 40:
        fig_top, fig_bot = int(ys_fg[0]), int(ys_fg[-1])
        fig_h = max(1, fig_bot - fig_top)
        cy0 = max(0, int(fig_top + 0.72 * fig_h))
        cy1 = min(bh, int(fig_top + 0.88 * fig_h))
        fills: List[float] = []
        gaps: List[int] = []
        min_gap_px = max(5, int(round(0.06 * bfw)))
        for ry in range(cy0, cy1):
            xs_r = np.where(fg_fig[ry])[0]
            if xs_r.size < 6:
                continue
            lx_r, rx_r = int(xs_r[0]), int(xs_r[-1])
            span_r = max(1, rx_r - lx_r + 1)
            fills.append(float(xs_r.size) / float(span_r))
            interior_bg = (~fg_fig[ry, lx_r : rx_r + 1]) & (b_L[ry, lx_r : rx_r + 1] > 165.0)
            gaps.append(int(np.sum(interior_bg)))
        if fills:
            calf_fill_med = float(np.median(fills))
            calf_gap_med = float(np.median(gaps))
            calf_gap_frac = float(np.mean([g >= min_gap_px for g in gaps]))
            if eff_expects_trousers:
                if calf_fill_med > 0.93 or calf_gap_frac < 0.30 or calf_gap_med < float(min_gap_px):
                    prefix_lbl = "male" if eff_gender == "male" else "trouser"
                    reasons.append(
                        f"{prefix_lbl}_body_skirt_or_missing_two_leg_separation("
                        f"fill={calf_fill_med:.3f},gap_med={calf_gap_med:.1f}px,gap_frac={calf_gap_frac:.2f})"
                    )

    # --- 2. Portrait-vs-Body hairstyle & head silhouette consistency ---
    p_hair = compute_face_hair_silhouette(p_bgr, pf.box)
    b_hair = compute_face_hair_silhouette(b_bgr, bf.box)
    if not eff_hair_state:
        if p_hair["hair_flank_max"] >= 0.65:
            eff_hair_state = "loose_down"
        elif eff_gender == "female" and p_hair["hair_flank_max"] <= 0.25:
            eff_hair_state = "updo"

    if eff_hair_state == "loose_down":
        if b_hair["hair_flank_max"] < 0.48:
            reasons.append(
                f"portrait_body_hairstyle_flip_loose_to_bun("
                f"p_flank={p_hair['hair_flank_max']:.2f},b_flank={b_hair['hair_flank_max']:.2f})"
            )
    elif eff_hair_state == "updo":
        if b_hair["hair_flank_max"] > 0.42:
            reasons.append(
                f"portrait_body_hairstyle_flip_updo_to_loose("
                f"p_flank={p_hair['hair_flank_max']:.2f},b_flank={b_hair['hair_flank_max']:.2f})"
            )
        elif (
            p_hair["side_bun_max"] >= 0.30
            and b_hair["side_bun_max"] < 0.66 * p_hair["side_bun_max"]
            and b_hair["crown_d"] < 0.65 * max(0.05, p_hair["crown_d"])
        ):
            reasons.append(
                f"portrait_body_hairstyle_silhouette_mismatch("
                f"p_bun={p_hair['side_bun_max']:.2f}->b_bun={b_hair['side_bun_max']:.2f},"
                f"p_crown={p_hair['crown_d']:.2f}->b_crown={b_hair['crown_d']:.2f})"
            )

    return {
        "passed": len(reasons) == 0,
        "reasons": reasons,
        "metrics": {
            "gender": eff_gender,
            "expects_trousers": eff_expects_trousers,
            "expected_hair_state": eff_hair_state,
            "identity_cos": round(cos_sim, 3),
            "calf_fill_med": round(calf_fill_med, 3),
            "calf_gap_med_px": round(calf_gap_med, 1),
            "calf_gap_frac": round(calf_gap_frac, 2),
            "portrait_flank_max": p_hair["hair_flank_max"],
            "body_flank_max": b_hair["hair_flank_max"],
            "portrait_side_bun": p_hair["side_bun_max"],
            "body_side_bun": b_hair["side_bun_max"],
            "portrait_crown_d": p_hair["crown_d"],
            "body_crown_d": b_hair["crown_d"],
        },
    }


# ==============================================================================
# 4. EPISODE-WIDE PERCEPTUAL CLIP DEDUPLICATOR (`pHash64 + dHash64 + SHA256`)
# ==============================================================================


class PerceptualClipDeduplicator:
    """Persistent episode-wide video clip deduplicator (Gate D1)."""

    def __init__(self, ledger_path: Optional[Path] = None) -> None:
        self.ledger_path = ledger_path
        self._entries: Dict[str, Dict[str, Any]] = {}
        if self.ledger_path is not None and self.ledger_path.exists():
            try:
                self._entries = json.loads(self.ledger_path.read_text(encoding="utf-8"))
            except Exception:
                self._entries = {}

    @staticmethod
    def phash64(bgr: np.ndarray) -> int:
        g = cv2.cvtColor(cv2.resize(bgr, (32, 32), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
        dct = cv2.dct(g)[:8, :8]
        med = float(np.median(dct[1:, 1:]))
        val = 0
        for b in (dct.flatten() > med):
            val = (val << 1) | int(b)
        return val

    @staticmethod
    def dhash64(bgr: np.ndarray) -> int:
        g = cv2.cvtColor(cv2.resize(bgr, (9, 8), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        diff = g[:, 1:] > g[:, :-1]
        val = 0
        for b in diff.flatten():
            val = (val << 1) | int(b)
        return val

    def check_and_register(
        self,
        shot_id: str,
        mp4_path: Path,
        allow_same_setup_reverse_cut: bool = True,
        commit: bool = True,
    ) -> Dict[str, Any]:
        mp4_path = Path(mp4_path)
        sampled_frames: List[np.ndarray] = []
        cap = cv2.VideoCapture(str(mp4_path))
        total_f = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if total_f > 0:
            for r in (0.06, 0.22, 0.40, 0.58, 0.76, 0.92):
                cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, min(total_f - 1, int(total_f * r))))
                ok, frm = cap.read()
                if ok and frm is not None:
                    sampled_frames.append(frm)
        cap.release()
        passed, reasons, sig = self.check_and_register_video(
            shot_id=shot_id,
            mp4_path=mp4_path,
            sampled_frames=sampled_frames,
            allow_same_setup_reverse_cut=allow_same_setup_reverse_cut,
            commit=commit,
        )
        return {"passed": passed, "reasons": reasons, **sig}

    def check_and_register_video(
        self,
        shot_id: str,
        mp4_path: Path,
        sampled_frames: Sequence[np.ndarray],
        allow_same_setup_reverse_cut: bool = True,
        commit: bool = True,
    ) -> Tuple[bool, List[str], Dict[str, Any]]:
        sha = file_sha256(mp4_path)
        phashes = [self.phash64(f) for f in sampled_frames]
        dhashes = [self.dhash64(f) for f in sampled_frames]
        reasons: List[str] = []

        for other_id, rec in self._entries.items():
            if other_id == shot_id:
                continue
            if rec.get("sha256") == sha:
                reasons.append(f"duplicate_clip_exact_sha256_of_{other_id}")
                continue
            o_ph = [int(x) for x in rec.get("phashes", [])]
            o_dh = [int(x) for x in rec.get("dhashes", [])]
            if not o_ph:
                continue
            min_ph = min((a ^ b).bit_count() for a in phashes for b in o_ph)
            n = min(len(phashes), len(o_ph))
            mean_ph = sum((phashes[i] ^ o_ph[i]).bit_count() for i in range(n)) / max(1, n)
            mean_dh = sum((dhashes[i] ^ o_dh[i]).bit_count() for i in range(n)) / max(1, n)

            if min_ph <= 5 and mean_ph <= 7.5:
                reasons.append(f"duplicate_clip_of_{other_id}(min_pHash={min_ph},mean={mean_ph:.1f})")
            elif not allow_same_setup_reverse_cut and mean_ph <= 11.5 and mean_dh <= 12.0:
                reasons.append(f"duplicate_clip_static_clone_of_{other_id}(mean_pHash={mean_ph:.1f},dHash={mean_dh:.1f})")

        passed = len(reasons) == 0
        sig = {"sha256": sha, "phashes": [str(x) for x in phashes], "dhashes": [str(x) for x in dhashes]}
        if passed and commit:
            self._entries[shot_id] = sig
            if self.ledger_path is not None:
                self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
                self.ledger_path.write_text(json.dumps(self._entries, indent=2), encoding="utf-8")
        return passed, reasons, sig


# ==============================================================================
# 5. UNIFIED KEYFRAME + VIDEO + UNBIASED SPEECH QC GATE ENGINE
# ==============================================================================


class VisionQCGateEngine:
    """Unified Deterministic QC Engine for Keyframes (K1-K5), Videos (V1-V3, D1), and Speech (A1)."""

    def __init__(self, project_dir: Path, models_dir: Optional[Path] = None, auto_download: bool = True) -> None:
        self.project_dir = project_dir
        resolved_models = models_dir or (Path(__file__).resolve().parents[1] / "assets" / "models")
        self.vision = CraniofacialVisionBackend(models_dir=resolved_models, auto_download=auto_download)
        self.anchors = AnchorBiometricRegistry(self.vision, project_dir / "master_anchors")
        self.dedup = PerceptualClipDeduplicator(project_dir / "qc_media_hashes.json")

    def verify_master_anchor_pair(
        self,
        portrait_path: Path,
        body_path: Path,
        gender: str = "",
        expects_trousers: bool = True,
        expected_hair_state: str = "",
    ) -> Dict[str, Any]:
        return verify_master_anchor_pair(
            portrait_path=portrait_path,
            body_path=body_path,
            gender=gender,
            expects_trousers=expects_trousers,
            expected_hair_state=expected_hair_state,
            vision_backend=self.vision,
        )

    @staticmethod
    def detect_split_screen_or_gutter(bgr: np.ndarray) -> List[str]:
        reasons: List[str] = []
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        H, W = gray.shape[:2]

        x0, x1 = int(0.18 * W), int(0.82 * W)
        col_diff = np.abs(gray[:, x0 + 1 : x1 + 1] - gray[:, x0:x1])
        col_mean = np.mean(col_diff, axis=0)
        col_p75 = np.percentile(col_diff, 25, axis=0)
        med_bg = float(np.median(col_mean)) + 1e-4
        peak_idx = int(np.argmax(col_mean))
        if float(col_mean[peak_idx]) > 30.0 and (float(col_mean[peak_idx]) / med_bg) > 3.8 and float(col_p75[peak_idx]) > 15.0:
            reasons.append(f"vertical_split_seam_at_x={x0 + peak_idx}(grad={col_mean[peak_idx]:.1f})")

        y0, y1 = int(0.20 * H), int(0.80 * H)
        row_diff = np.abs(gray[y0 + 1 : y1 + 1, :] - gray[y0:y1, :])
        row_mean = np.mean(row_diff, axis=1)
        row_p75 = np.percentile(row_diff, 25, axis=1)
        med_r = float(np.median(row_mean)) + 1e-4
        r_idx = int(np.argmax(row_mean))
        if float(row_mean[r_idx]) > 30.0 and (float(row_mean[r_idx]) / med_r) > 4.0 and float(row_p75[r_idx]) > 15.0:
            reasons.append(f"horizontal_split_seam_at_y={y0 + r_idx}(grad={row_mean[r_idx]:.1f})")

        col_std = np.std(gray[int(0.08 * H) : int(0.92 * H), x0:x1], axis=0)
        uniform_cols = np.where(col_std < 4.5)[0]
        if len(uniform_cols) >= 2:
            s_idx, e_idx = int(uniform_cols[0]), int(uniform_cols[-1])
            if 1 <= (e_idx - s_idx) <= 28 and s_idx > 2 and e_idx + 2 < len(col_std):
                left_step = float(np.mean(np.abs(gray[:, x0 + s_idx] - gray[:, x0 + s_idx - 2])))
                right_step = float(np.mean(np.abs(gray[:, x0 + e_idx + 2] - gray[:, x0 + e_idx])))
                if left_step > 22.0 and right_step > 22.0:
                    reasons.append(f"vertical_gutter_border_at_x={x0 + s_idx}")
        return reasons

    @staticmethod
    def _filter_foreground_by_optical_depth(
        faces: Sequence[DetectedFaceMetrics], expected_n: int
    ) -> List[DetectedFaceMetrics]:
        fg = [f for f in faces if f.is_foreground]
        if expected_n == 1 and len(fg) > 1:
            ranked = sorted(fg, key=lambda f: f.rel_h * f.score, reverse=True)
            primary = ranked[0]
            if primary.rel_h >= 0.20 and primary.score >= 0.84:
                kept = [primary]
                for f in ranked[1:]:
                    if f.rel_h >= 0.55 * primary.rel_h or (
                        f.laplacian_var >= 30.0 and f.score >= 0.84 and f.rel_h >= 0.16
                    ):
                        kept.append(f)
                fg = sorted(kept, key=lambda f: f.box[0])
        elif expected_n == 2 and len(fg) > 2:
            ranked = sorted(fg, key=lambda f: f.rel_h * f.score, reverse=True)
            top1, top2 = ranked[0], ranked[1]
            if top2.rel_h >= 0.065 and top2.score >= 0.80:
                kept = [top1, top2]
                for f in ranked[2:]:
                    if (
                        f.rel_h >= 0.72 * top2.rel_h
                        and f.rel_h >= 0.145
                        and f.laplacian_var >= 38.0
                        and f.score >= 0.87
                    ):
                        kept.append(f)
                fg = sorted(kept, key=lambda f: f.box[0])
        return fg

    def verify_keyframe_complete(
        self,
        keyframe_path: Path,
        expected_cast_ids: Sequence[str] = (),
        scene_master_f1_path: Optional[Path] = None,
        allow_90deg_profile: bool = False,
        is_pure_action_or_insert: bool = False,
        expected_left_to_right_order: bool = False,
        *,
        expected_character_ids: Optional[Sequence[str]] = None,
        is_single_speaker_mcu: Optional[bool] = None,
        is_night_scene: bool = False,
    ) -> QCGateVerdict:
        resolved_cast_ids = list(expected_character_ids if expected_character_ids is not None else expected_cast_ids)
        if is_single_speaker_mcu and len(resolved_cast_ids) != 1:
            resolved_cast_ids = resolved_cast_ids[:1] or ["solo_speaker"]
        expected_cast_ids = resolved_cast_ids
        if not keyframe_path.exists():
            return QCGateVerdict(passed=False, stage="keyframe", reasons=["missing_keyframe_file"])
        bgr = cv2.imread(str(keyframe_path))
        if bgr is None:
            return QCGateVerdict(passed=False, stage="keyframe", reasons=["corrupt_keyframe_image"])

        H, W = bgr.shape[:2]
        reasons: List[str] = []
        expected_n = len(expected_cast_ids)

        # Gate K1: Split-screen / multi-panel / gutter border
        reasons.extend(self.detect_split_screen_or_gutter(bgr))

        # Gate K2: Face & Person Cardinality (6.0% min face height in Medium-Wide Two-Shots, 13.5% in Solo MCU, 10.5% in explicit 50mm Waist-Up solo)
        is_explicit_wider_solo = expected_n == 1 and (is_single_speaker_mcu is False)
        fg_rel_h_thr = 0.105 if is_explicit_wider_solo else (0.135 if expected_n == 1 else 0.060)
        all_faces = self.vision.detect_faces(bgr, score_thr=0.76, min_fg_rel_h=fg_rel_h_thr, compute_embeddings=True)
        fg_faces = self._filter_foreground_by_optical_depth(all_faces, expected_n)
        if not is_pure_action_or_insert and expected_n in (1, 2):
            if len(fg_faces) != expected_n:
                reasons.append(
                    f"face_count_mismatch(expected={expected_n},detected_fg={len(fg_faces)},all={len(all_faces)})"
                )

        if not is_pure_action_or_insert and expected_n == 1 and len(fg_faces) == 1:
            f0 = fg_faces[0]
            cx = (f0.box[0] + 0.5 * f0.box[2]) / max(W, 1)
            if not (0.16 <= cx <= 0.84):
                reasons.append(f"solo_mcu_off_center(cx={cx:.2f})")
            min_solo_rel_h = 0.115 if is_explicit_wider_solo else 0.16
            if f0.rel_h < min_solo_rel_h:
                reasons.append(f"solo_mcu_too_wide(rel_h={f0.rel_h:.2f})")
            if f0.edge_sliced:
                reasons.append("solo_mcu_face_sliced_at_edge")

        if not is_pure_action_or_insert and expected_n == 2 and len(fg_faces) == 2:
            cx0 = (fg_faces[0].box[0] + 0.5 * fg_faces[0].box[2]) / max(W, 1)
            cx1 = (fg_faces[1].box[0] + 0.5 * fg_faces[1].box[2]) / max(W, 1)
            if abs(cx1 - cx0) < 0.18:
                reasons.append(f"twoshot_subjects_clustered(dx={abs(cx1 - cx0):.2f})")
            if fg_faces[0].edge_sliced or fg_faces[1].edge_sliced:
                reasons.append("twoshot_face_sliced_at_edge")

        # Gate K3: 90-Degree Flat Side Profile / Missing-Second-Eye Check
        # Strict on Solo MCU (`expected_n == 1`); in Two-Shots, actors naturally angle 45-70 degrees toward each other across the space,
        # so only flag Two-Shots if BOTH faces collapse into extreme ear-only silhouettes (`eye_span_ratio < 0.11`).
        if not allow_90deg_profile and not is_pure_action_or_insert:
            if expected_n == 1:
                for idx, f in enumerate(fg_faces):
                    if f.is_90deg_profile:
                        reasons.append(
                            f"flat_90deg_profile_missing_eye(face={idx},eye_span={f.eye_span_ratio:.3f},nose_out={f.nose_outside_eyes})"
                        )
            elif expected_n >= 2 and len(fg_faces) >= 2 and all(f.eye_span_ratio < 0.11 for f in fg_faces):
                reasons.append("twoshot_both_subjects_flat_90deg_profile")

        # Gate K4: Cast Biometric Identity, Illumination-Compensated Skin-Tone & Melanin Order
        if not self.anchors.profiles:
            self.anchors.reload()
        expected_profiles = [self.anchors.resolve(cid) for cid in expected_cast_ids]
        valid_profiles = [p for p in expected_profiles if p is not None]
        assignment_info: List[Dict[str, Any]] = []

        if len(fg_faces) == expected_n and len(valid_profiles) == expected_n and expected_n > 0:
            if expected_n == 2 and fg_faces[0].sface_emb is not None and fg_faces[1].sface_emb is not None:
                pair_cos = float(np.dot(fg_faces[0].sface_emb, fg_faces[1].sface_emb))
                if pair_cos > 0.55:
                    reasons.append(f"sameface_clone_syndrome_in_twoshot(cos_sim={pair_cos:.3f})")

            mean_obs_L = sum(f.cie_lab[0] for f in fg_faces) / expected_n
            mean_anc_L = sum(p.cie_lab[0] for p in valid_profiles) / expected_n
            scene_L_shift = max(-28.0, min(20.0, mean_obs_L - mean_anc_L))

            cost = np.zeros((expected_n, expected_n), dtype=np.float32)
            detail_grid: Dict[Tuple[int, int], Dict[str, float]] = {}
            for i, face in enumerate(fg_faces):
                for j, prof in enumerate(valid_profiles):
                    L_obs, a_obs, b_obs = face.cie_lab
                    L_anc, a_anc, b_anc = prof.cie_lab
                    de_comp = math.sqrt(
                        (0.45 * (L_obs - scene_L_shift - L_anc)) ** 2
                        + (a_obs - a_anc) ** 2
                        + (b_obs - b_anc) ** 2
                    )
                    cos_sim = (
                        float(np.dot(face.sface_emb, prof.sface_emb))
                        if (face.sface_emb is not None and prof.sface_emb is not None)
                        else 0.45
                    )
                    w_bhatt = (
                        float(cv2.compareHist(face.wardrobe_hist, prof.wardrobe_hist, cv2.HISTCMP_BHATTACHARYYA))
                        if (face.wardrobe_hist is not None and prof.wardrobe_hist is not None)
                        else 0.30
                    )
                    cost[i, j] = 0.50 * (1.0 - cos_sim) + 0.35 * (de_comp / 25.0) + 0.15 * w_bhatt
                    detail_grid[(i, j)] = {
                        "de_comp": round(de_comp, 2),
                        "cos_sim": round(cos_sim, 3),
                        "wardrobe_bhatt": round(w_bhatt, 3),
                    }

            row_ind, col_ind = linear_sum_assignment(cost)
            for r_i, c_j in zip(row_ind, col_ind):
                prof = valid_profiles[c_j]
                det_m = detail_grid[(r_i, c_j)]
                min_cos_thr = (
                    0.46
                    if expected_n == 1
                    else (0.26 if (int(fg_faces[r_i].box[3]) < 140 or is_night_scene) else 0.36)
                )
                assignment_info.append({"face_idx": int(r_i), "cast_id": prof.cast_id, **det_m})
                if det_m["de_comp"] > 20.5:
                    reasons.append(f"skin_tone_mismatch_{prof.cast_id}(dE_comp={det_m['de_comp']:.1f}>20.5)")
                if (
                    fg_faces[r_i].sface_emb is not None
                    and prof.sface_emb is not None
                    and det_m["cos_sim"] < min_cos_thr
                ):
                    reasons.append(f"craniofacial_identity_mismatch_{prof.cast_id}(cos={det_m['cos_sim']:.3f}<{min_cos_thr})")
                if expected_n >= 2 and len(valid_profiles) >= 2:
                    other_kf_cos = max(
                        (detail_grid[(r_i, _ok)]["cos_sim"] for _ok in range(len(valid_profiles)) if _ok != c_j),
                        default=-1.0,
                    )
                    if other_kf_cos - det_m["cos_sim"] >= 0.08 and other_kf_cos >= 0.36:
                        reasons.append(
                            f"twoshot_character_cloned_in_keyframe_{prof.cast_id}(own={det_m['cos_sim']:.3f}<other={other_kf_cos:.3f})"
                        )
                # Gate K9: Immutable Hairstyle Silhouette Lock vs Cast Anchor (loose shoulder waves vs pulled-back bun)
                if not is_pure_action_or_insert:
                    hair_issue = _check_scene_face_hairstyle_vs_anchor(bgr, fg_faces[r_i], prof)
                    if hair_issue:
                        reasons.append(f"hairstyle_flip_vs_anchor({hair_issue})")

            if expected_n == 2:
                f_k0, f_k1 = fg_faces[row_ind[0]], fg_faces[row_ind[1]]
                if f_k0.sface_emb is not None and f_k1.sface_emb is not None:
                    kf_pair_cos = float(np.dot(f_k0.sface_emb, f_k1.sface_emb))
                    if kf_pair_cos >= 0.50:
                        reasons.append(f"twoshot_twin_face_clone_in_keyframe(pair_cos={kf_pair_cos:.3f}>=0.50)")
                p0 = valid_profiles[col_ind[0]]
                p1 = valid_profiles[col_ind[1]]
                anc_diff = p0.cie_lab[0] - p1.cie_lab[0]
                obs_diff = f_k0.cie_lab[0] - f_k1.cie_lab[0]
                if abs(anc_diff) >= 13.0 and (anc_diff * obs_diff) <= 0:
                    reasons.append(
                        f"twoshot_skin_contrast_inverted({p0.cast_id}_vs_{p1.cast_id}:obs_dL={obs_diff:.1f},anc_dL={anc_diff:.1f})"
                    )
                if expected_left_to_right_order and list(col_ind) != [0, 1]:
                    reasons.append("twoshot_stage_axis_lr_swapped")

        # Gate K5: Ambient Scene Palette Coherence vs F1 Master
        # For Solo Reverse MCUs (`expected_n == 1`), compare against full F1 AND left/right halves of F1 so opposing
        # 180-degree walls (e.g. cool rainy doorway behind Left actor vs warm mahogany salon behind Right actor) both match cleanly.
        if scene_master_f1_path and scene_master_f1_path.exists() and scene_master_f1_path != keyframe_path:
            ref_bgr = cv2.imread(str(scene_master_f1_path))
            if ref_bgr is not None:
                cur_lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
                ref_lab = cv2.cvtColor(ref_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
                cur_a, cur_b = float(np.mean(cur_lab[:, :, 1])), float(np.mean(cur_lab[:, :, 2]))
                ab_drift_full = math.hypot(cur_a - float(np.mean(ref_lab[:, :, 1])), cur_b - float(np.mean(ref_lab[:, :, 2])))
                if expected_n == 1:
                    mid_x = max(1, ref_lab.shape[1] // 2)
                    ab_left = math.hypot(cur_a - float(np.mean(ref_lab[:, :mid_x, 1])), cur_b - float(np.mean(ref_lab[:, :mid_x, 2])))
                    ab_right = math.hypot(cur_a - float(np.mean(ref_lab[:, mid_x:, 1])), cur_b - float(np.mean(ref_lab[:, mid_x:, 2])))
                    ab_drift = min(ab_drift_full, ab_left, ab_right)
                    max_ab_thr = 17.0
                else:
                    ab_drift = ab_drift_full
                    max_ab_thr = 16.5
                if ab_drift > max_ab_thr:
                    reasons.append(f"ambient_color_temp_drift_from_f1(ab_drift={ab_drift:.1f})")

        # Gate K6: Reject daytime overcast/blue sky leaks inside nighttime scenes right at Keyframe stage
        if is_night_scene:
            sky_roi = bgr[int(0.02 * H) : int(0.28 * H), int(0.15 * W) : int(0.85 * W)]
            if sky_roi.size > 0:
                b_s, _g_s, r_s = cv2.split(sky_roi)
                gray_s = cv2.cvtColor(sky_roi, cv2.COLOR_BGR2GRAY)
                cool_bright = (gray_s >= 158) & (b_s.astype(np.int16) >= (r_s.astype(np.int16) - 10))
                if float(np.mean(cool_bright)) >= 0.22 and float(np.mean(gray_s)) >= 100.0:
                    reasons.append(
                        f"night_scene_daylight_sky_violation_in_keyframe(occ={float(np.mean(cool_bright)):.2f},gray={float(np.mean(gray_s)):.1f})"
                    )
        else:
            # Gate K7: Reject pitch-black void / missing room background context on indoor lit scenes
            kf_lab_chk = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
            up_L_kf = float(np.mean(kf_lab_chk[: int(0.42 * H), :, 0]))
            dark_void_kf = float(np.mean(kf_lab_chk[:, :, 0] < 16.0))
            if up_L_kf < 19.0 or dark_void_kf > 0.72:
                reasons.append(f"black_void_missing_background_context_in_keyframe(up_L={up_L_kf:.1f},void={dark_void_kf:.2f})")

        # Gate K8: Direct Cast Anchor Wardrobe Chrominance Lock for Solo MCUs (catches wrong dress/suit color even before video!)
        if expected_n == 1 and len(fg_faces) == 1 and expected_cast_ids:
            anc_p = self.anchors.resolve(str(expected_cast_ids[0]))
            if anc_p is not None and anc_p.torso_ab is not None:
                anc_sat = math.hypot(anc_p.torso_ab[0] - 128.0, anc_p.torso_ab[1] - 128.0)
                if anc_sat >= 11.5:
                    kfx, kfy, kfw, kfh = fg_faces[0].box
                    kty0, kty1 = min(H - 8, kfy + int(1.18 * kfh)), min(H, kfy + int(2.15 * kfh))
                    ktx0, ktx1 = max(0, kfx - int(0.12 * kfw)), min(W, kfx + int(1.12 * kfw))
                    if (kty1 - kty0) >= 24 and (ktx1 - ktx0) >= 24:
                        kf_t_lab = cv2.cvtColor(bgr[kty0:kty1, ktx0:ktx1], cv2.COLOR_BGR2LAB).astype(np.float32)
                        obs_ka, obs_kb = float(np.mean(kf_t_lab[:, :, 1])), float(np.mean(kf_t_lab[:, :, 2]))
                        anc_ab_diff = math.hypot(obs_ka - anc_p.torso_ab[0], obs_kb - anc_p.torso_ab[1])
                        if anc_ab_diff > 22.5:
                            reasons.append(
                                f"anchor_wardrobe_color_mismatch_in_keyframe({anc_p.cast_id}:ab_diff={anc_ab_diff:.1f}>22.5)"
                            )
                collar_err = _check_high_neck_collar_integrity(bgr, fg_faces[0], anc_p)
                if collar_err:
                    reasons.append(f"keyframe_{collar_err}")

        lap_sharpness = float(cv2.Laplacian(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())
        if lap_sharpness < 16.0:
            reasons.append(f"keyframe_blurry(lap_var={lap_sharpness:.1f})")

        verdict = QCGateVerdict(
            passed=(len(reasons) == 0),
            stage="keyframe",
            reasons=reasons,
            metrics={
                "detected_fg_faces": len(fg_faces),
                "expected_faces": expected_n,
                "assignments": assignment_info,
                "laplacian_var": round(lap_sharpness, 2),
            },
        )
        if verdict.passed:
            write_qc_seal(keyframe_path, verdict)
        return verdict

    inspect_keyframe = verify_keyframe_complete

    def resolve_keyframe_cast_sides(
        self,
        keyframe_path: Optional[Path],
        expected_cast_ids: Sequence[str],
    ) -> Dict[str, str]:
        """
        Determines the exact pixel-true screen side (`'left'`, `'right'`, or `'center'`)
        of each cast member inside `keyframe_path` via YuNet + SFace + CIELAB + wardrobe matching.
        Prevents any prompt/keyframe L-R mismatch from making the wrong character speak in a Two-Shot!
        """
        if not keyframe_path or not Path(keyframe_path).exists() or not expected_cast_ids:
            return {}
        if len(expected_cast_ids) == 1:
            return {str(expected_cast_ids[0]): "center"}
        bgr = cv2.imread(str(keyframe_path))
        if bgr is None:
            return {}
        if not self.anchors.profiles:
            self.anchors.reload()
        expected_n = len(expected_cast_ids)
        faces = self.vision.detect_faces(bgr, score_thr=0.68, min_fg_rel_h=0.055, compute_embeddings=True)
        fg = self._filter_foreground_by_optical_depth(faces, expected_n)
        if len(fg) < 2:
            return {}
        fg_sorted = sorted(fg, key=lambda f: f.box[0])
        valid = [(str(cid), self.anchors.resolve(str(cid))) for cid in expected_cast_ids]
        valid = [(cid, p) for cid, p in valid if p is not None]
        if len(valid) < 2:
            return {}
        mean_obs_L = sum(f.cie_lab[0] for f in fg_sorted) / len(fg_sorted)
        mean_anc_L = sum(p.cie_lab[0] for _, p in valid) / len(valid)
        scene_L_shift = max(-28.0, min(20.0, mean_obs_L - mean_anc_L))
        cost = np.zeros((len(fg_sorted), len(valid)), dtype=np.float32)
        for i, face in enumerate(fg_sorted):
            for j, (_, prof) in enumerate(valid):
                de_comp = math.sqrt(
                    (0.45 * (face.cie_lab[0] - scene_L_shift - prof.cie_lab[0])) ** 2
                    + (face.cie_lab[1] - prof.cie_lab[1]) ** 2
                    + (face.cie_lab[2] - prof.cie_lab[2]) ** 2
                )
                cos_sim = (
                    float(np.dot(face.sface_emb, prof.sface_emb))
                    if (face.sface_emb is not None and prof.sface_emb is not None)
                    else 0.40
                )
                w_bhatt = (
                    float(cv2.compareHist(face.wardrobe_hist, prof.wardrobe_hist, cv2.HISTCMP_BHATTACHARYYA))
                    if (face.wardrobe_hist is not None and prof.wardrobe_hist is not None)
                    else 0.30
                )
                cost[i, j] = 0.55 * (1.0 - cos_sim) + 0.30 * (de_comp / 25.0) + 0.15 * w_bhatt
        r_ind, c_ind = linear_sum_assignment(cost)
        W = max(1, bgr.shape[1])
        pairs: List[Tuple[float, str]] = []
        for r_i, c_j in zip(r_ind, c_ind):
            fc = fg_sorted[r_i]
            cx = (fc.box[0] + 0.5 * fc.box[2]) / float(W)
            pairs.append((cx, valid[c_j][0]))
        pairs.sort(key=lambda item: item[0])
        if len(pairs) == 2:
            return {pairs[0][1]: "left", pairs[1][1]: "right"}
        out: Dict[str, str] = {}
        for idx_p, (cx, cid) in enumerate(pairs):
            if idx_p == 0:
                out[cid] = "left"
            elif idx_p == len(pairs) - 1:
                out[cid] = "right"
            else:
                out[cid] = "center"
        return out

    @staticmethod
    def _load_pcm_16k_mono(audio_or_video_path: Path) -> Optional[np.ndarray]:
        """Loads an audio or video file into mono float32 16kHz PCM."""
        p = Path(audio_or_video_path)
        if not p.exists():
            return None
        if p.suffix.lower() in {".wav", ".flac", ".ogg"}:
            pcm, sr = sf.read(str(p), dtype="float32")
            if pcm.ndim > 1:
                pcm = pcm.mean(axis=1)
            dur_s = float(len(pcm)) / max(sr, 1)
            return pcm if sr == 16000 else cv2.resize(pcm.reshape(1, -1), (max(160, int(round(dur_s * 16000))), 1)).flatten()
        container = av.open(str(p))
        if not container.streams.audio:
            container.close()
            return None
        resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
        chunks = [rf.to_ndarray()[0] for frm in container.decode(audio=0) for rf in resampler.resample(frm)]
        container.close()
        return np.concatenate(chunks).astype(np.float32) if chunks else np.zeros(1600, dtype=np.float32)

    @staticmethod
    def _analyze_voiced_pitch_and_timbre(
        pcm_16k: np.ndarray,
        start_s: float = 0.0,
        end_s: Optional[float] = None,
    ) -> tuple[float, float, float, float]:
        """
        Measures (median_f0_hz, median_male_band_80_155_ratio, frac_f0_lt_155, median_spectral_centroid_hz)
        across voiced frames inside [start_s, end_s].
        """
        sr = 16000
        i0 = max(0, int(start_s * sr))
        i1 = min(len(pcm_16k), int(end_s * sr)) if end_s else len(pcm_16k)
        seg = pcm_16k[i0:i1]
        if len(seg) < 1600:
            return (0.0, 0.0, 0.0, 0.0)
        win, hop = 640, 320
        min_lag, max_lag = int(sr / 340.0), int(sr / 65.0)
        freqs = np.fft.rfftfreq(win, 1.0 / sr)
        hann = np.hanning(win).astype(np.float32)
        f0s: List[float] = []
        mbs: List[float] = []
        cents: List[float] = []
        for pos in range(0, len(seg) - win, hop):
            frame = seg[pos : pos + win]
            if float(np.sqrt(np.mean(frame * frame))) < 0.018:
                continue
            f0_centered = frame - float(np.mean(frame))
            corr = np.correlate(f0_centered, f0_centered, mode="full")[win - 1 :]
            if corr[0] <= 1e-7:
                continue
            corr = corr / corr[0]
            search = corr[min_lag : min(max_lag, len(corr))]
            if len(search) < 4:
                continue
            pk_idx = int(np.argmax(search)) + min_lag
            if float(corr[pk_idx]) >= 0.38:
                f0s.append(sr / float(pk_idx))
                spec = np.abs(np.fft.rfft(frame * hann))
                p2 = spec * spec
                tot = float(np.sum(p2)) + 1e-12
                mbs.append(float(np.sum(p2[(freqs >= 80.0) & (freqs <= 155.0)])) / tot)
                cents.append(float(np.sum(freqs * spec) / (float(np.sum(spec)) + 1e-12)))
        if len(f0s) < 4:
            return (0.0, 0.0, 0.0, 0.0)
        f0_arr = np.asarray(f0s, dtype=np.float32)
        return (
            round(float(np.median(f0_arr)), 1),
            round(float(np.median(mbs)), 4),
            round(float(np.mean(f0_arr < 155.0)), 3),
            round(float(np.median(cents)), 1),
        )

    @staticmethod
    def _estimate_voiced_f0_hz(pcm_16k: np.ndarray, start_s: float = 0.0, end_s: Optional[float] = None) -> float:
        return VisionQCGateEngine._analyze_voiced_pitch_and_timbre(pcm_16k, start_s, end_s)[0]

    @staticmethod
    def verify_speaker_timbre_consistency(
        audio_path: Path,
        reference_entries: List[tuple[Path, float, float]],
        speech_start_s: float = 0.0,
        speech_end_s: Optional[float] = None,
    ) -> QCGateVerdict:
        """
        Detects within-character voice swaps / wrong-actor timbres (e.g. an older raspy voice
        replacing a clean younger lead voice) against earlier verified takes of the same speaker.
        """
        pcm_cur = VisionQCGateEngine._load_pcm_16k_mono(Path(audio_path))
        if pcm_cur is None:
            return QCGateVerdict(passed=True, stage="speaker_timbre", metrics={"skipped": "missing_audio"})
        cur_f0, _, _, cur_cent = VisionQCGateEngine._analyze_voiced_pitch_and_timbre(
            pcm_cur, speech_start_s, speech_end_s or None
        )
        if cur_cent <= 0.0:
            return QCGateVerdict(passed=True, stage="speaker_timbre", metrics={"skipped": "no_voiced_frames"})
        ref_cents: List[float] = []
        for ref_p, r_s, r_e in reference_entries[:12]:
            pcm_r = VisionQCGateEngine._load_pcm_16k_mono(Path(ref_p))
            if pcm_r is None:
                continue
            _, _, _, r_cent = VisionQCGateEngine._analyze_voiced_pitch_and_timbre(pcm_r, r_s, r_e or None)
            if r_cent > 0.0:
                ref_cents.append(r_cent)
        if not ref_cents:
            return QCGateVerdict(passed=True, stage="speaker_timbre", metrics={"cur_cent_hz": cur_cent, "ref_count": 0})
        ref_med_cent = float(np.median(ref_cents))
        ratio = cur_cent / max(ref_med_cent, 1.0)
        reasons: List[str] = []
        if ratio >= 1.35:
            reasons.append(
                f"character_timbre_drift(cent={cur_cent:.0f}Hz vs ref={ref_med_cent:.0f}Hz,ratio={ratio:.2f}>=1.35)"
            )
        return QCGateVerdict(
            passed=(len(reasons) == 0),
            stage="speaker_timbre",
            reasons=reasons,
            metrics={
                "cur_f0_hz": cur_f0,
                "cur_cent_hz": cur_cent,
                "ref_cent_hz": round(ref_med_cent, 1),
                "cent_ratio": round(ratio, 3),
                "ref_count": len(ref_cents),
            },
        )

    @staticmethod
    def verify_silent_shot_clean(
        audio_or_video_path: Path,
        whisper_model: Any = None,
    ) -> QCGateVerdict:
        """
        Gate A1b: Verifies that a silent `PURE_ACTION` shot contains ZERO hallucinated spoken words.
        """
        if whisper_model is None or not audio_or_video_path or not Path(audio_or_video_path).exists():
            return QCGateVerdict(passed=True, stage="speech", metrics={"pure_action": True})
        p = Path(audio_or_video_path)
        if p.suffix.lower() in {".wav", ".flac", ".ogg"}:
            pcm, sr = sf.read(str(p), dtype="float32")
            if pcm.ndim > 1:
                pcm = pcm.mean(axis=1)
            dur_s = float(len(pcm)) / max(sr, 1)
            pcm_16k = pcm if sr == 16000 else cv2.resize(pcm.reshape(1, -1), (max(160, int(round(dur_s * 16000))), 1)).flatten()
        else:
            container = av.open(str(p))
            if not container.streams.audio:
                container.close()
                return QCGateVerdict(passed=True, stage="speech", metrics={"pure_action": True, "no_audio_stream": True})
            resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
            chunks = [rf.to_ndarray()[0] for frm in container.decode(audio=0) for rf in resampler.resample(frm)]
            container.close()
            pcm_16k = np.concatenate(chunks).astype(np.float32) if chunks else np.zeros(1600, dtype=np.float32)

        if len(pcm_16k) < 1600 or float(np.sqrt(np.mean(pcm_16k * pcm_16k))) < 0.0035:
            return QCGateVerdict(passed=True, stage="speech", metrics={"pure_action": True, "silent_rms": True})

        segments, _ = whisper_model.transcribe(
            pcm_16k,
            language="en",
            beam_size=2,
            word_timestamps=True,
            initial_prompt=None,
            condition_on_previous_text=False,
            vad_filter=True,
        )
        heard_words: List[str] = []
        for seg in segments:
            if float(getattr(seg, "no_speech_prob", 1.0)) < 0.62:
                for w in (seg.words or []):
                    if float(getattr(w, "probability", 1.0)) >= 0.30:
                        heard_words.append(str(w.word or "").strip())
        heard_str = " ".join(heard_words).strip()
        toks = _normalize_speech_tokens(heard_str)
        reasons: List[str] = []
        if len(toks) >= 2:
            reasons.append(f"silent_shot_hallucinated_speech(words={len(toks)},heard='{heard_str[:55]}')")
        return QCGateVerdict(
            passed=(len(reasons) == 0),
            stage="speech",
            reasons=reasons,
            metrics={"pure_action": True, "heard_words": len(toks), "heard_text": heard_str[:80]},
        )

    @staticmethod
    def verify_speech_unbiased(
        audio_or_video_path: Path,
        expected_dialogue: str = "",
        whisper_model: Any = None,
        *,
        expected_text: Optional[str] = None,
        expected_voice_gender: Optional[str] = None,
    ) -> QCGateVerdict:
        """
        Runs UNBIASED faster-whisper (`initial_prompt=None` — never primes missing words!)
        + contraction-normalized first-2 / last-2 word alignment + acoustic tail cutoff check
        + silent-shot zero-speech verification + F0 voice gender consistency gate.
        """
        resolved_text = expected_text if expected_text is not None else expected_dialogue
        gt_tokens = _normalize_speech_tokens(resolved_text)
        if not gt_tokens:
            return VisionQCGateEngine.verify_silent_shot_clean(audio_or_video_path, whisper_model=whisper_model)
        if whisper_model is None or not audio_or_video_path.exists():
            return QCGateVerdict(passed=False, stage="speech", reasons=["missing_audio_or_whisper_model"])

        if audio_or_video_path.suffix.lower() in {".wav", ".flac", ".ogg"}:
            pcm, sr = sf.read(str(audio_or_video_path), dtype="float32")
            if pcm.ndim > 1:
                pcm = pcm.mean(axis=1)
        else:
            container = av.open(str(audio_or_video_path))
            if not container.streams.audio:
                container.close()
                return QCGateVerdict(passed=False, stage="speech", reasons=["video_missing_audio_stream"])
            resampler = av.AudioResampler(format="fltp", layout="mono", rate=16000)
            chunks = []
            for frame in container.decode(audio=0):
                for rf in resampler.resample(frame):
                    chunks.append(rf.to_ndarray()[0])
            container.close()
            pcm = np.concatenate(chunks) if chunks else np.zeros(1600, dtype=np.float32)
            sr = 16000

        dur_sec = float(len(pcm)) / max(sr, 1)
        reasons: List[str] = []

        # 1. Acoustic Tail Cutoff Envelope Measurement (evaluated after ASR word-boundary alignment below)
        win = max(1, int(0.025 * sr))
        n_win = len(pcm) // win
        tail_rms_ratio = 0.0
        if n_win >= 6:
            rms = np.sqrt(np.mean(pcm[: n_win * win].reshape(n_win, win) ** 2, axis=1))
            voiced = rms[rms > 0.008]
            p70 = float(np.percentile(voiced, 70)) if len(voiced) else 1e-5
            tail_100ms = float(np.max(rms[-4:]))
            tail_rms_ratio = tail_100ms / max(p70, 1e-5)

        # 2. Unbiased faster-whisper transcription (initial_prompt=None)
        pcm_16k = (
            pcm
            if sr == 16000
            else cv2.resize(pcm.reshape(1, -1), (max(160, int(round(dur_sec * 16000))), 1)).flatten()
        )
        segments, _ = whisper_model.transcribe(
            pcm_16k,
            language="en",
            beam_size=3,
            word_timestamps=True,
            initial_prompt=None,
            condition_on_previous_text=False,
            vad_filter=False,
        )
        raw_words: List[Dict[str, Any]] = []
        for seg in segments:
            merged_seg_ws: List[Dict[str, Any]] = []
            for w in (seg.words or []):
                w_txt = str(w.word or "")
                if (
                    merged_seg_ws
                    and merged_seg_ws[-1]["word"].strip() == "$"
                    and re.match(r"^\s*\d", w_txt)
                ):
                    merged_seg_ws[-1]["word"] = "$" + w_txt.lstrip()
                    merged_seg_ws[-1]["end"] = float(w.end)
                elif (
                    merged_seg_ws
                    and re.match(r"^\s*,\d{3}(?!\d)", w_txt)
                    and re.search(r"\d\s*$", merged_seg_ws[-1]["word"])
                ):
                    merged_seg_ws[-1]["word"] = merged_seg_ws[-1]["word"].rstrip() + w_txt.lstrip()
                    merged_seg_ws[-1]["end"] = float(w.end)
                elif (
                    merged_seg_ws
                    and re.match(r"^\s*\$\s*\d", merged_seg_ws[-1]["word"])
                    and re.match(r"^\s*(million|billion|trillion|thousand)\b", w_txt, flags=re.IGNORECASE)
                ):
                    merged_seg_ws[-1]["word"] = merged_seg_ws[-1]["word"].rstrip() + " " + w_txt.lstrip()
                    merged_seg_ws[-1]["end"] = float(w.end)
                elif (
                    merged_seg_ws
                    and re.match(r"^\s*\.00(?!\d)", w_txt)
                    and re.search(r"\d\s*$", merged_seg_ws[-1]["word"])
                ):
                    merged_seg_ws[-1]["end"] = float(w.end)
                else:
                    merged_seg_ws.append({"word": w_txt, "start": float(w.start), "end": float(w.end)})
            for mw in merged_seg_ws:
                expanded = _normalize_speech_tokens(mw["word"])
                for sub_tok in expanded:
                    raw_words.append({"token": sub_tok, "start": mw["start"], "end": mw["end"]})

        if not raw_words:
            return QCGateVerdict(passed=False, stage="speech", reasons=["zero_transcribed_words"])

        # Merge open compounds in ASR when concatenated pair matches a ground-truth token (e.g. "rib"+"eye" -> "ribeye", "up"+"front" -> "upfront")
        gt_vocab = set(gt_tokens)
        merged_words: List[Dict[str, Any]] = []
        wi = 0
        while wi < len(raw_words):
            if wi + 1 < len(raw_words) and (raw_words[wi]["token"] + raw_words[wi + 1]["token"]) in gt_vocab:
                merged_words.append(
                    {
                        "token": raw_words[wi]["token"] + raw_words[wi + 1]["token"],
                        "start": raw_words[wi]["start"],
                        "end": raw_words[wi + 1]["end"],
                    }
                )
                wi += 2
            else:
                merged_words.append(raw_words[wi])
                wi += 1
        raw_words = merged_words

        asr_tokens = [w["token"] for w in raw_words]
        asr_vocab = set(asr_tokens)
        merged_gt: List[str] = []
        gi = 0
        while gi < len(gt_tokens):
            if gi + 1 < len(gt_tokens):
                cand_pair = gt_tokens[gi] + gt_tokens[gi + 1]
                if cand_pair in asr_vocab:
                    merged_gt.append(cand_pair)
                    gi += 2
                    continue
                fuzzy_pair_hit = next(
                    (
                        a_t
                        for a_t in asr_tokens[max(0, len(merged_gt) - 2) : len(merged_gt) + 4]
                        if len(cand_pair) >= 6
                        and len(a_t) >= 5
                        and a_t not in (gt_tokens[gi], gt_tokens[gi + 1])
                        and difflib.SequenceMatcher(None, cand_pair, a_t).ratio() >= 0.76
                    ),
                    None,
                )
                if fuzzy_pair_hit is not None:
                    merged_gt.append(fuzzy_pair_hit)
                    gi += 2
                    continue
            merged_gt.append(gt_tokens[gi])
            gi += 1
        gt_tokens = merged_gt

        sm = difflib.SequenceMatcher(None, gt_tokens, asr_tokens)
        matching_blocks = [b for b in sm.get_matching_blocks() if b.size > 0]
        matched_gt_indices = {idx_g for b in matching_blocks for idx_g in range(b.a, b.a + b.size)}
        # Credit near-homophone / proper-name spelling variants (e.g. "mateo"/"matteo", "sear"/"sere", "breads"/"bread") in aligned gaps
        used_asr_indices = {idx_a for b in matching_blocks for idx_a in range(b.b, b.b + b.size)}
        for idx_g, g_tok in enumerate(gt_tokens):
            if idx_g in matched_gt_indices:
                continue
            for idx_a, a_tok in enumerate(asr_tokens):
                if idx_a in used_asr_indices:
                    continue
                if abs(idx_a - idx_g) <= 3 and (
                    (len(g_tok) >= 3 and (
                        difflib.SequenceMatcher(None, g_tok, a_tok).ratio() >= 0.78
                        or g_tok.rstrip("s") == a_tok.rstrip("s")
                    ))
                    or {g_tok, a_tok} in ({"a", "one"}, {"zero", "oh"}, {"bucks", "dollars"}, {"grand", "thousand"})
                ):
                    matched_gt_indices.add(idx_g)
                    used_asr_indices.add(idx_a)
                    break

        matched_gt = len(matched_gt_indices)
        recall = matched_gt / max(1, len(gt_tokens))

        # Align last matched ground-truth token so trailing Whisper noise hallucinations don't shift last_end_sec
        aligned_last_idx = max(used_asr_indices) if used_asr_indices else (len(raw_words) - 1)

        def _fuzzy_edge_ok(gt_slice: List[str], asr_slice: List[str]) -> bool:
            if not gt_slice or not asr_slice:
                return False
            k = len(gt_slice)
            gt_joined = " ".join(gt_slice)
            # Check exact ordered subsequence match first (including currency synonyms like $200 -> dollars vs bucks)
            syn_pairs = ({"bucks", "dollars"}, {"grand", "thousand"}, {"a", "one"}, {"zero", "oh"})
            it = iter(asr_slice)
            if all(
                any(
                    tok == a
                    or {tok, a} in syn_pairs
                    or difflib.SequenceMatcher(None, tok, a).ratio() >= 0.80
                    for a in it
                )
                for tok in gt_slice
            ):
                return True
            # Slide sub-windows of length k-1..k+1 so extra adjacent context words never dilute SequenceMatcher ratio!
            best_r = difflib.SequenceMatcher(None, gt_joined, " ".join(asr_slice)).ratio()
            for w_len in range(max(1, k - 1), min(len(asr_slice), k + 1) + 1):
                for st_i in range(0, len(asr_slice) - w_len + 1):
                    sub = " ".join(asr_slice[st_i : st_i + w_len])
                    best_r = max(best_r, difflib.SequenceMatcher(None, gt_joined, sub).ratio())
            return best_r >= 0.72

        head_n = min(2, len(gt_tokens))
        tail_n = min(2, len(gt_tokens))
        # faster-whisper DTW routinely quantizes segment-0 word[0].start to 0.00s even when speech starts cleanly at ~0.12s;
        # when unbiased ASR (initial_prompt=None) hears the opening words accurately, they were not clipped off.
        first_ok = _fuzzy_edge_ok(gt_tokens[:head_n], asr_tokens[: head_n + 2])
        # Check tail against both the end of aligned block and end of ASR tokens
        tail_window = asr_tokens[max(0, aligned_last_idx - tail_n) : aligned_last_idx + 2]
        last_ok = _fuzzy_edge_ok(gt_tokens[-tail_n:], tail_window) or _fuzzy_edge_ok(
            gt_tokens[-tail_n:], asr_tokens[-(tail_n + 2) :]
        )
        last_end_sec = raw_words[aligned_last_idx]["end"]
        tail_margin_sec = dur_sec - last_end_sec

        # Only flag raw clip-end RMS energy as cutoff if speech did NOT already finish cleanly with >=0.42s margin
        # (Step 5 Dynamic Trim slices cleanly at `last_end_sec + 0.38s`, discarding post-speech room ambience).
        if tail_rms_ratio > 0.34 and not (recall >= 0.92 and last_ok and tail_margin_sec >= 0.42):
            reasons.append(f"acoustic_tail_cutoff_energy_spike(ratio={tail_rms_ratio:.2f}>0.34)")

        min_recall_thr = 0.75 if len(gt_tokens) <= 3 else 0.84
        if recall < min_recall_thr:
            reasons.append(f"low_speech_word_recall({recall:.2f}<{min_recall_thr})")
        for idx_g in range(len(gt_tokens) - 1):
            if (
                idx_g not in matched_gt_indices
                and (idx_g + 1) not in matched_gt_indices
                and len(gt_tokens[idx_g]) >= 5
                and len(gt_tokens[idx_g + 1]) >= 5
            ):
                reasons.append(f"dropped_consecutive_content_words({gt_tokens[idx_g]}_{gt_tokens[idx_g + 1]})")
                break
        if not first_ok:
            reasons.append(f"opening_words_clipped(expected={gt_tokens[:head_n]},got={asr_tokens[:head_n+2]})")
        if not last_ok:
            reasons.append(f"final_words_truncated(expected={gt_tokens[-tail_n:]},got={tail_window})")
        if tail_margin_sec < 0.075:
            reasons.append(f"speech_flush_against_eof(margin={tail_margin_sec:.3f}s<0.075s)")

        # Check voiced unscripted speech / echo AFTER aligned_last_idx FIRST:
        # Strip Whisper DTW stacked silence hallucinations (>11 words/sec or known YouTube caption phantoms);
        # if voiced & separated by >=0.35s clean gap, recommend surgical tail trim; if flush (<0.35s), hard reject!
        recommended_speech_trim_end: Optional[float] = None
        is_tail_dtw_phantom = False
        if aligned_last_idx < len(raw_words) - 1:
            extra_tail_ws = raw_words[aligned_last_idx + 1 :]
            ex_s0 = float(extra_tail_ws[0]["start"])
            ex_s1 = float(extra_tail_ws[-1]["end"])
            ex_span = max(0.0, ex_s1 - ex_s0)
            ex_mean_tok = ex_span / max(1, len(extra_tail_ws))
            ex_joined = " ".join(str(w["token"]).lower() for w in extra_tail_ws)
            is_known_wh_phantom = any(
                ph in ex_joined
                for ph in (
                    "next video",
                    "thank you",
                    "thanks for watching",
                    "thanks for listening",
                    "please subscribe",
                    "beadaholique",
                    "amara",
                    "subtitles by",
                )
            )
            gap_ex = ex_s0 - last_end_sec
            if ex_span <= 0.14 or (len(extra_tail_ws) >= 3 and ex_mean_tok <= 0.085) or is_known_wh_phantom:
                is_tail_dtw_phantom = True
            else:
                i_ex0 = max(0, int(ex_s0 * 16000))
                i_ex1 = min(len(pcm_16k), max(i_ex0 + 1600, int(ex_s1 * 16000)))
                ex_rms = float(np.sqrt(np.mean(pcm_16k[i_ex0:i_ex1] ** 2))) if i_ex1 > i_ex0 else 0.0
                if ex_rms < 0.016:
                    is_tail_dtw_phantom = True
                elif gap_ex >= 0.35:
                    recommended_speech_trim_end = round(min(last_end_sec + 0.34, ex_s0 - 0.06), 3)
                elif len(extra_tail_ws) >= 2:
                    reasons.append(f"unscripted_flush_tail_babble(gap={gap_ex:.2f}s,rms={ex_rms:.3f})")

        effective_asr_len = (
            (aligned_last_idx + 1)
            if (recommended_speech_trim_end is not None or is_tail_dtw_phantom)
            else len(asr_tokens)
        )
        extra_asr_words = max(0, effective_asr_len - len(gt_tokens))
        if extra_asr_words >= 6 and effective_asr_len > int(len(gt_tokens) * 1.42):
            reasons.append(
                f"extra_unscripted_words_spoken(extra={extra_asr_words},asr_len={effective_asr_len},gt_len={len(gt_tokens)})"
            )

        # Check mid-sentence repeated 3-grams (stutter / looped phrase inside aligned span)
        # Strip optional currency unit tokens ("dollars"/"dollar"/"bucks"/"usd") because Whisper ITN formats
        # spoken "four million" as "$4 million" (-> "four million dollars") even when "dollars" wasn't repeated.
        _currency_unit_noise = {"dollars", "dollar", "bucks", "usd"}
        aligned_asr_slice = [
            t for t in asr_tokens[: aligned_last_idx + 1] if t not in _currency_unit_noise
        ]
        stutter_gt_slice = [t for t in gt_tokens if t not in _currency_unit_noise]
        if len(aligned_asr_slice) >= 5 and len(stutter_gt_slice) >= 4:
            for idx_tri in range(len(aligned_asr_slice) - 2):
                tri = tuple(aligned_asr_slice[idx_tri : idx_tri + 3])
                if sum(len(x) for x in tri) < 9:
                    continue
                asr_tri_cnt = sum(
                    1 for j_t in range(len(aligned_asr_slice) - 2) if tuple(aligned_asr_slice[j_t : j_t + 3]) == tri
                )
                gt_tri_cnt = sum(
                    1 for j_t in range(len(stutter_gt_slice) - 2) if tuple(stutter_gt_slice[j_t : j_t + 3]) == tri
                )
                if asr_tri_cnt > max(1, gt_tri_cnt):
                    reasons.append(f"repeated_phrase_stutter({'_'.join(tri)})")
                    break

        f0_hz, male_band_med, frac_lt_155, _ = VisionQCGateEngine._analyze_voiced_pitch_and_timbre(
            pcm_16k, float(raw_words[0]["start"]), float(last_end_sec)
        )
        if f0_hz > 0 and expected_voice_gender:
            g_low = expected_voice_gender.strip().lower()
            is_male_chest_present = (frac_lt_155 >= 0.16) or (male_band_med >= 0.018 and frac_lt_155 >= 0.12)
            if g_low == "male" and (
                f0_hz > 208.0
                or (f0_hz > 178.0 and not is_male_chest_present)
                or (f0_hz > 168.0 and male_band_med < 0.012 and frac_lt_155 < 0.14)
            ):
                reasons.append(
                    f"male_speaker_female_voice_f0(f0={f0_hz:.1f}Hz,mb80_155={male_band_med:.3f},lt155={frac_lt_155:.2f})"
                )
            elif g_low == "female" and f0_hz < 138.0:
                reasons.append(f"female_speaker_male_voice_f0(f0={f0_hz:.1f}Hz<138Hz)")

        min_safe_end = min(dur_sec, last_end_sec + 0.22)
        return QCGateVerdict(
            passed=(len(reasons) == 0),
            stage="speech",
            reasons=reasons,
            min_safe_trim_end_sec=round(min_safe_end, 3),
            recommended_trim_end_sec=recommended_speech_trim_end,
            metrics={
                "dur_sec": round(dur_sec, 3),
                "first_word_start_sec": round(raw_words[0]["start"], 3),
                "last_word_end_sec": round(last_end_sec, 3),
                "tail_margin_sec": round(tail_margin_sec, 3),
                "tail_rms_ratio": round(tail_rms_ratio, 3),
                "word_recall": round(recall, 3),
                "first_words_ok": first_ok,
                "last_words_ok": last_ok,
                "f0_hz": f0_hz,
                "recommended_speech_trim_end_sec": recommended_speech_trim_end,
                "aligned_words": raw_words[: aligned_last_idx + 1],
            },
        )

    def _auto_resolve_keyframe_for_shot(self, shot_id: str) -> Optional[Path]:
        bible = self.project_dir / "episode_bible.json"
        if bible.exists():
            try:
                bdata = json.loads(bible.read_text(encoding="utf-8"))
                for sh in bdata.get("shots", []):
                    if sh.get("shot_id") == shot_id:
                        for key in ("start_frame_path", "start_keyframe_path", "keyframe_path", "anchor_frame_path"):
                            val = sh.get(key)
                            if val:
                                p = Path(val)
                                if not p.is_absolute():
                                    p = self.project_dir / p
                                if p.exists():
                                    return p
            except Exception:
                pass
        for cand_dir in ("continuity_frames", "frames", "keyframes"):
            d = self.project_dir / cand_dir
            if d.exists():
                for cand in sorted(d.glob(f"*{shot_id}*.png")):
                    return cand
        return None

    def _inspect_active_speaker_lipsync_24fps(
        self,
        video_path: Path,
        expected_cast_ids: Sequence[str],
        speaking_character_id: Optional[str],
        speech_start_sec: float,
        speech_end_sec: float,
        is_silent_shot: bool,
        dur: float,
    ) -> Tuple[List[str], List[Dict[str, Any]]]:
        """
        Gate V4: 24fps Biometric Per-Character Lip-Sync Attribution & Silent Lip-Stillness Gate.
        Tracks rigid upper-face (`TM_CCOEFF_NORMED >= 0.80`) frame-by-frame at 24fps (`dt=0.042s`)
        so head rotation drift cancels (<0.4px/frame) and ONLY active jaw/lip articulation stands out.
        Catches:
          1) Two-Shot Wrong-Speaker Talking (`listener` lip movement exceeds `speaker` lip movement).
          2) Two-Shot / Solo Speaker Frozen Mute Lips during spoken dialogue.
          3) Silent `PURE_ACTION` shot where a character visibly opens & closes an inner oral cavity.
        """
        s0 = max(0.10, float(speech_start_sec or 0.12))
        s1 = min(dur - 0.10, float(speech_end_sec) if (speech_end_sec and speech_end_sec > s0 + 0.5) else (dur - 0.10))
        if s1 - s0 < 0.55:
            return [], []

        container = av.open(str(video_path))
        if not container.streams.video:
            container.close()
            return [], []
        frames_24: List[np.ndarray] = []
        for fr in container.decode(video=0):
            ft = float(fr.time or 0.0)
            if ft < s0:
                continue
            if ft > s1 or len(frames_24) >= 128:
                break
            frames_24.append(cv2.resize(fr.to_ndarray(format="bgr24"), (640, 360), interpolation=cv2.INTER_AREA))
        container.close()
        if len(frames_24) < 12:
            return [], []

        H, W = frames_24[0].shape[:2]
        exp_n = max(1, len(expected_cast_ids))
        fg_thr = 0.11 if exp_n == 1 else 0.055
        mid_i = len(frames_24) // 2
        faces = self.vision.detect_faces(frames_24[mid_i], score_thr=0.62, min_fg_rel_h=fg_thr, compute_embeddings=True)
        fg = sorted(self._filter_foreground_by_optical_depth(faces, exp_n), key=lambda f: f.box[0])
        if not fg:
            return [], []

        if not self.anchors.profiles:
            self.anchors.reload()
        valid = [(str(cid), self.anchors.resolve(str(cid))) for cid in expected_cast_ids]
        valid = [(cid, p) for cid, p in valid if p is not None]
        cast_map: Dict[int, Tuple[str, float]] = {}
        if valid:
            mean_obs_L = sum(f.cie_lab[0] for f in fg) / len(fg)
            mean_anc_L = sum(p.cie_lab[0] for _, p in valid) / len(valid)
            scene_L_shift = max(-28.0, min(20.0, mean_obs_L - mean_anc_L))
            cost = np.zeros((len(fg), len(valid)), dtype=np.float32)
            sims = np.zeros((len(fg), len(valid)), dtype=np.float32)
            for i, fc in enumerate(fg):
                for j, (_, prof) in enumerate(valid):
                    de = math.sqrt(
                        (0.45 * (fc.cie_lab[0] - scene_L_shift - prof.cie_lab[0])) ** 2
                        + (fc.cie_lab[1] - prof.cie_lab[1]) ** 2
                        + (fc.cie_lab[2] - prof.cie_lab[2]) ** 2
                    )
                    cs = float(np.dot(fc.sface_emb, prof.sface_emb)) if (fc.sface_emb is not None and prof.sface_emb is not None) else 0.40
                    wb = float(cv2.compareHist(fc.wardrobe_hist, prof.wardrobe_hist, cv2.HISTCMP_BHATTACHARYYA)) if (fc.wardrobe_hist is not None and prof.wardrobe_hist is not None) else 0.30
                    cost[i, j] = 0.55 * (1.0 - cs) + 0.30 * (de / 25.0) + 0.15 * wb
                    sims[i, j] = cs
            r_ind, c_ind = linear_sum_assignment(cost)
            for ri, cj in zip(r_ind, c_ind):
                cast_map[int(ri)] = (valid[cj][0], round(float(sims[ri, cj]), 3))

        grays = [cv2.cvtColor(f, cv2.COLOR_BGR2GRAY) for f in frames_24]
        tracks: List[Dict[str, Any]] = []
        for fi, fc in enumerate(fg):
            cid, csim = cast_map.get(fi, ("unknown", 0.0))
            fx, fy, fw, fh = fc.box
            ux1, uy1 = max(0, fx + int(fw * 0.18)), max(0, fy + int(fh * 0.14))
            ux2, uy2 = min(W, fx + int(fw * 0.82)), min(H, fy + int(fh * 0.52))
            uw, uh = ux2 - ux1, uy2 - uy1
            if uw < 12 or uh < 10:
                continue
            lm = fc.landmarks_5pt
            if len(lm) >= 10 and lm[6] > 0:
                mcx, mcy = 0.5 * (lm[6] + lm[8]), 0.5 * (lm[7] + lm[9])
                mw_b, mh_b = max(12, int(fw * 0.44)), max(10, int(fh * 0.26))
                mxr1, mxr2 = int(mcx - mw_b * 0.5) - ux1, int(mcx + mw_b * 0.5) - ux1
                myr1, myr2 = int(mcy - mh_b * 0.45) - uy1, int(mcy + mh_b * 0.55) - uy1
            else:
                mxr1, mxr2 = int(fw * 0.24) + fx - ux1, int(fw * 0.76) + fx - ux1
                myr1, myr2 = int(fh * 0.64) + fy - uy1, int(fh * 0.90) + fy - uy1

            pos: Dict[int, Tuple[int, int]] = {mid_i: (ux1, uy1)}
            cx, cy = ux1, uy1
            for t in range(mid_i + 1, len(grays)):
                tpl = grays[t - 1][cy : cy + uh, cx : cx + uw]
                sx1, sy1, sx2, sy2 = max(0, cx - 6), max(0, cy - 6), min(W, cx + uw + 6), min(H, cy + uh + 6)
                sr_img = grays[t][sy1:sy2, sx1:sx2]
                if sr_img.shape[0] < uh or sr_img.shape[1] < uw:
                    break
                _, mv, _, ml = cv2.minMaxLoc(cv2.matchTemplate(sr_img, tpl, cv2.TM_CCOEFF_NORMED))
                if mv < 0.80:
                    break
                cx, cy = sx1 + ml[0], sy1 + ml[1]
                pos[t] = (cx, cy)
            cx, cy = ux1, uy1
            for t in range(mid_i - 1, -1, -1):
                tpl = grays[t + 1][cy : cy + uh, cx : cx + uw]
                sx1, sy1, sx2, sy2 = max(0, cx - 6), max(0, cy - 6), min(W, cx + uw + 6), min(H, cy + uh + 6)
                sr_img = grays[t][sy1:sy2, sx1:sx2]
                if sr_img.shape[0] < uh or sr_img.shape[1] < uw:
                    break
                _, mv, _, ml = cv2.minMaxLoc(cv2.matchTemplate(sr_img, tpl, cv2.TM_CCOEFF_NORMED))
                if mv < 0.80:
                    break
                cx, cy = sx1 + ml[0], sy1 + ml[1]
                pos[t] = (cx, cy)

            net_24: List[float] = []
            lip_r_24: List[float] = []
            ts_keys = sorted(pos.keys())
            for k in range(len(ts_keys) - 1):
                a, b = ts_keys[k], ts_keys[k + 1]
                if b != a + 1:
                    continue
                xa, ya = pos[a]
                xb, yb = pos[b]
                ua = grays[a][ya : ya + uh, xa : xa + uw].astype(np.float32)
                ub = grays[b][yb : yb + uh, xb : xb + uw].astype(np.float32)
                ud = float(np.mean(np.abs(ua - ub)))
                ma = grays[a][max(0, ya + myr1) : min(H, ya + myr2), max(0, xa + mxr1) : min(W, xa + mxr2)].astype(np.float32)
                mb = grays[b][max(0, yb + myr1) : min(H, yb + myr2), max(0, xb + mxr1) : min(W, xb + mxr2)].astype(np.float32)
                if ma.shape != mb.shape or ma.size < 36:
                    continue
                md = float(np.mean(np.abs(ma - mb)))
                net_24.append(max(0.0, md - 0.95 * ud))
                lip_r_24.append(md / max(0.8, ud))

            tracks.append({
                "cast_id": cid,
                "side": "left" if (fx + 0.5 * fw) < W * 0.5 else "right",
                "cos_sim": csim,
                "n": len(net_24),
                "net24_p85": round(float(np.percentile(net_24, 85)), 3) if len(net_24) >= 6 else 0.0,
                "lipr24_p85": round(float(np.percentile(lip_r_24, 85)), 3) if len(lip_r_24) >= 6 else 0.0,
            })

        v4_reasons: List[str] = []
        if not is_silent_shot and speaking_character_id:
            sp_t = next((t for t in tracks if t["cast_id"] == speaking_character_id), None)
            oth_t = [t for t in tracks if t["cast_id"] != speaking_character_id and t["n"] >= 14]
            if len(expected_cast_ids) >= 2 and sp_t and sp_t["n"] >= 14:
                if oth_t:
                    mx_o = max(oth_t, key=lambda x: x["net24_p85"])
                    if (
                        mx_o["net24_p85"] > sp_t["net24_p85"] * 1.15
                        and mx_o["lipr24_p85"] > sp_t["lipr24_p85"] * 1.08
                        and mx_o["net24_p85"] >= 3.2
                    ):
                        v4_reasons.append(
                            f"wrong_speaker_talking_in_twoshot(listener={mx_o['cast_id']}_net={mx_o['net24_p85']:.2f}_lipr={mx_o['lipr24_p85']:.2f}"
                            f">speaker={speaking_character_id}_net={sp_t['net24_p85']:.2f}_lipr={sp_t['lipr24_p85']:.2f})"
                        )
                if not v4_reasons and sp_t["net24_p85"] < 1.50 and sp_t["lipr24_p85"] < 1.80:
                    v4_reasons.append(
                        f"speaker_lips_frozen_mute_in_twoshot(speaker={speaking_character_id}_net={sp_t['net24_p85']:.2f}_lipr={sp_t['lipr24_p85']:.2f})"
                    )
            elif len(expected_cast_ids) == 1 and sp_t and sp_t["n"] >= 16:
                if sp_t["net24_p85"] < 0.85 and sp_t["lipr24_p85"] < 1.40:
                    v4_reasons.append(
                        f"solo_speaker_lips_frozen_mute(speaker={speaking_character_id}_net={sp_t['net24_p85']:.2f}_lipr={sp_t['lipr24_p85']:.2f})"
                    )
        return v4_reasons, tracks

    @staticmethod
    def detect_burned_in_subtitle_gibberish(frames: Sequence[Tuple[float, np.ndarray]]) -> Tuple[int, List[str]]:
        """
        Gate V5: Detects Veo-hallucinated burned-in subtitle / caption text (including 1-word captions
        like 'Vanessa.') in the lower frame band (`y = 0.82H .. 0.97H, x = 0.20W .. 0.80W`).
        Empirically calibrated across 20 Cinema v4.2 shots: clean shots score 0..1 word_blobs (0 hits),
        single-word captions ('Vanessa.') score 9 word_blobs, span=0.243, peak=0.0391.
        """
        hits = 0
        details: List[str] = []
        for ts, bgr in frames:
            H, W = bgr.shape[:2]
            roi = bgr[int(0.82 * H) : int(0.97 * H), int(0.20 * W) : int(0.80 * W)]
            if roi.size == 0:
                continue
            gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
            b_ch, g_ch, r_ch = cv2.split(roi)
            max_c = np.maximum(np.maximum(b_ch, g_ch), r_ch)
            min_c = np.minimum(np.minimum(b_ch, g_ch), r_ch)
            white_glyph = (gray >= 210) & ((max_c.astype(np.int16) - min_c.astype(np.int16)) <= 28)
            gx = np.abs(cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3))
            sharp_stroke = white_glyph & (gx >= 105.0)
            row_density = np.mean(sharp_stroke, axis=1)
            if row_density.size == 0:
                continue
            peak_row = float(np.max(row_density))
            med_row = float(np.median(row_density))
            r_idx = int(np.argmax(row_density))
            b0, b1 = max(0, r_idx - 15), min(roi.shape[0], r_idx + 16)
            band = (white_glyph[b0:b1, :].astype(np.uint8)) * 255
            band_gray = gray[b0:b1, :]
            num_lbl, _, stats, _ = cv2.connectedComponentsWithStats(band, connectivity=8)
            letter_blobs = 0
            xs: List[int] = []
            contrast_blobs: List[Tuple[int, int, int, int, int]] = []
            for k in range(1, num_lbl):
                xl = int(stats[k, cv2.CC_STAT_LEFT])
                yt = int(stats[k, cv2.CC_STAT_TOP])
                bw = int(stats[k, cv2.CC_STAT_WIDTH])
                bh = int(stats[k, cv2.CC_STAT_HEIGHT])
                area = int(stats[k, cv2.CC_STAT_AREA])
                if 2 <= bw <= 42 and 6 <= bh <= 34 and 8 <= area <= 520:
                    letter_blobs += 1
                    xs.append(xl)
                    pad_x0, pad_x1 = max(0, xl - 4), min(band_gray.shape[1], xl + bw + 4)
                    bg_p25 = float(np.percentile(band_gray[:, pad_x0:pad_x1], 25))
                    if bg_p25 <= 95.0:
                        contrast_blobs.append((xl, yt, bw, bh, area))
            contrast_blobs.sort(key=lambda t: t[0])
            best_cluster: List[Tuple[int, int, int, int, int]] = []
            for i in range(len(contrast_blobs)):
                cy_i = contrast_blobs[i][1] + contrast_blobs[i][3] * 0.5
                cl = [contrast_blobs[i]]
                prev_r = contrast_blobs[i][0] + contrast_blobs[i][2]
                for j in range(i + 1, len(contrast_blobs)):
                    cy_j = contrast_blobs[j][1] + contrast_blobs[j][3] * 0.5
                    gap = contrast_blobs[j][0] - prev_r
                    if -3 <= gap <= 28 and abs(cy_j - cy_i) <= 10.0:
                        cl.append(contrast_blobs[j])
                        prev_r = max(prev_r, contrast_blobs[j][0] + contrast_blobs[j][2])
                if len(cl) > len(best_cluster):
                    best_cluster = cl
            word_blobs = len(best_cluster)
            word_span = (
                ((best_cluster[-1][0] + best_cluster[-1][2]) - best_cluster[0][0]) / max(1.0, float(roi.shape[1]))
                if word_blobs >= 2
                else 0.0
            )
            span_w = (max(xs) - min(xs)) / max(1.0, float(roi.shape[1])) if len(xs) >= 6 else 0.0
            if (word_blobs >= 4 and word_span >= 0.065 and peak_row >= max(0.014, med_row * 3.5)) or (
                letter_blobs >= 9 and word_blobs >= 3 and span_w >= 0.18 and peak_row >= max(0.015, med_row * 3.8)
            ):
                hits += 1
                details.append(f"t={ts:.2f}s(wblobs={word_blobs},wspan={word_span:.2f},blobs={letter_blobs})")
        return hits, details

    def inspect_video_complete(
        self,
        first_arg: Any = None,
        second_arg: Any = None,
        start_keyframe_path: Optional[Path] = None,
        expected_cast_ids: Sequence[str] = (),
        min_safe_speech_end_sec: float = 0.0,
        legacy_opencv_qc_res: Optional[Dict[str, Any]] = None,
        allow_90deg_profile: bool = False,
        is_pure_action_or_insert: bool = False,
        allow_same_setup_reverse_cut: bool = True,
        commit_dedup: bool = True,
        *,
        shot_id: Optional[str] = None,
        video_path: Optional[Path] = None,
        expected_character_ids: Optional[Sequence[str]] = None,
        is_single_speaker_mcu: Optional[bool] = None,
        speaking_character_id: Optional[str] = None,
        speech_start_sec: float = 0.0,
        speech_end_sec: float = 0.0,
        is_silent_shot: bool = False,
        is_night_exterior_scene: bool = False,
    ) -> QCGateVerdict:
        # Support both `(video_path, shot_id=...)` and `(shot_id, video_path, ...)`
        if isinstance(first_arg, Path) or (isinstance(first_arg, str) and str(first_arg).lower().endswith((".mp4", ".mkv", ".mov"))):
            resolved_video_path = Path(first_arg)
            resolved_shot_id = str(shot_id or second_arg or resolved_video_path.stem)
        else:
            resolved_shot_id = str(shot_id or first_arg)
            resolved_video_path = Path(video_path if video_path is not None else second_arg)

        shot_id = resolved_shot_id
        video_path = resolved_video_path
        resolved_cast = list(expected_character_ids if expected_character_ids is not None else expected_cast_ids)
        if is_single_speaker_mcu and len(resolved_cast) != 1:
            resolved_cast = resolved_cast[:1] or ["solo_speaker"]
        expected_cast_ids = resolved_cast

        if not video_path.exists() or video_path.stat().st_size < 20_000:
            return QCGateVerdict(passed=False, stage="video", reasons=["missing_or_empty_video"])

        if start_keyframe_path is None:
            start_keyframe_path = self._auto_resolve_keyframe_for_shot(shot_id)
        kf_bgr = cv2.imread(str(start_keyframe_path)) if start_keyframe_path and Path(start_keyframe_path).exists() else None
        container = av.open(str(video_path))
        if not container.streams.video:
            container.close()
            return QCGateVerdict(passed=False, stage="video", reasons=["missing_video_stream"])
        vs = container.streams.video[0]
        dur = float(vs.duration * vs.time_base) if vs.duration else 6.0
        sample_ratios = (0.04, 0.12, 0.22, 0.35, 0.50, 0.65, 0.80, 0.92)
        sample_ts = [dur * r for r in sample_ratios]

        frames: List[Tuple[float, np.ndarray]] = []
        idx = 0
        for frame in container.decode(video=0):
            if frame.time is not None and idx < len(sample_ts) and frame.time >= sample_ts[idx] - 0.04:
                frames.append((round(float(frame.time), 2), frame.to_ndarray(format="bgr24")))
                idx += 1
                if idx >= len(sample_ts):
                    break
        container.close()
        if len(frames) < 4:
            return QCGateVerdict(passed=False, stage="video", reasons=["too_few_decodable_video_frames"])

        reasons: List[str] = []
        expected_n = len(expected_cast_ids)
        H, W = frames[0][1].shape[:2]
        # Frame 0 baseline catches temporal mid-shot intruders; start_kf_lab catches giant dark Frame-0 OTS stranger silhouettes (occ >= 0.41)
        kf_lab = cv2.cvtColor(frames[0][1], cv2.COLOR_BGR2LAB).astype(np.float32)
        start_kf_lab = (
            cv2.cvtColor(cv2.resize(kf_bgr, (W, H), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB).astype(np.float32)
            if kf_bgr is not None
            else None
        )

        fg_counts: List[int] = []
        prof90_frames = 0
        edge_sliced_frames = 0
        ots_intruder_hits: List[str] = []
        ots_first_ts: Optional[float] = None

        mw = int(0.15 * W)
        y0, y1 = int(0.08 * H), int(0.92 * H)

        fg_rel_h_thr = 0.135 if expected_n == 1 else 0.060
        if not self.anchors.profiles:
            self.anchors.reload()
        expected_vid_profiles = [self.anchors.resolve(cid) for cid in expected_cast_ids]
        valid_vid_profiles = [p for p in expected_vid_profiles if p is not None and p.sface_emb is not None]
        best_vid_cos_per_cast: Dict[str, float] = {p.cast_id: -1.0 for p in valid_vid_profiles}
        max_vid_fh_per_cast: Dict[str, int] = {p.cast_id: 0 for p in valid_vid_profiles}
        vid_hair_flip_hits: Dict[str, List[str]] = {p.cast_id: [] for p in valid_vid_profiles}
        vid_collar_hits: List[str] = []
        vid_twin_clone_hits: List[str] = []
        vid_clone_dominance_hits: Dict[str, List[str]] = {p.cast_id: [] for p in valid_vid_profiles}

        for f_idx_loop, (ts, bgr) in enumerate(frames):
            need_emb = bool(valid_vid_profiles and not is_pure_action_or_insert and f_idx_loop in (1, 3, 5))
            faces = self.vision.detect_faces(bgr, score_thr=0.72, min_fg_rel_h=fg_rel_h_thr, compute_embeddings=need_emb)
            fg = self._filter_foreground_by_optical_depth(faces, expected_n)
            fg_counts.append(len(fg))
            if need_emb and fg:
                if expected_n >= 2 and len(fg) >= 2:
                    for _i_f in range(len(fg)):
                        for _j_f in range(_i_f + 1, len(fg)):
                            if fg[_i_f].sface_emb is not None and fg[_j_f].sface_emb is not None:
                                _p_cos = float(np.dot(fg[_i_f].sface_emb, fg[_j_f].sface_emb))
                                if _p_cos >= 0.50:
                                    vid_twin_clone_hits.append(f"@{ts}s(pair_cos={_p_cos:.3f})")

                if len(valid_vid_profiles) >= 2 and len(fg) >= 2:
                    # 1-to-1 Exclusive Bipartite Cast Assignment so two characters NEVER match the same face
                    # and a cloned face matching the OTHER character much stronger is deterministically rejected!
                    emb_fgs = [fc_v for fc_v in fg if fc_v.sface_emb is not None]
                    if len(emb_fgs) >= 2:
                        sim_mat = np.zeros((len(emb_fgs), len(valid_vid_profiles)), dtype=np.float32)
                        for _ri, _fc in enumerate(emb_fgs):
                            for _cj, _pv in enumerate(valid_vid_profiles):
                                sim_mat[_ri, _cj] = float(np.dot(_fc.sface_emb, _pv.sface_emb))
                        r_assn, c_assn = linear_sum_assignment(-sim_mat)
                        for _ri, _cj in zip(r_assn, c_assn):
                            p_v = valid_vid_profiles[int(_cj)]
                            fc_assigned = emb_fgs[int(_ri)]
                            own_cs = float(sim_mat[int(_ri), int(_cj)])
                            other_cs = max(
                                (float(sim_mat[int(_ri), _ok]) for _ok in range(len(valid_vid_profiles)) if _ok != int(_cj)),
                                default=-1.0,
                            )
                            if own_cs > best_vid_cos_per_cast[p_v.cast_id]:
                                best_vid_cos_per_cast[p_v.cast_id] = own_cs
                                max_vid_fh_per_cast[p_v.cast_id] = max(max_vid_fh_per_cast[p_v.cast_id], int(fc_assigned.box[3]))
                            if other_cs - own_cs >= 0.10 and other_cs >= 0.38:
                                vid_clone_dominance_hits[p_v.cast_id].append(
                                    f"@{ts}s(own={own_cs:.3f}<other={other_cs:.3f})"
                                )
                            if own_cs >= 0.34 and int(fc_assigned.box[3]) >= 90:
                                v_hair_err = _check_scene_face_hairstyle_vs_anchor(bgr, fc_assigned, p_v)
                                if v_hair_err:
                                    vid_hair_flip_hits[p_v.cast_id].append(f"@{ts}s:{v_hair_err}")
                                v_col_err = _check_high_neck_collar_integrity(bgr, fc_assigned, p_v)
                                if v_col_err:
                                    vid_collar_hits.append(f"@{ts}s:{v_col_err}")
                else:
                    for p_v in valid_vid_profiles:
                        best_fc_for_pv: Optional[DetectedFaceMetrics] = None
                        best_cs_now = -1.0
                        for fc_v in fg:
                            if fc_v.sface_emb is not None and p_v.sface_emb is not None:
                                cs_v = float(np.dot(fc_v.sface_emb, p_v.sface_emb))
                                if cs_v > best_vid_cos_per_cast[p_v.cast_id]:
                                    best_vid_cos_per_cast[p_v.cast_id] = cs_v
                                    max_vid_fh_per_cast[p_v.cast_id] = max(max_vid_fh_per_cast[p_v.cast_id], int(fc_v.box[3]))
                                if cs_v > best_cs_now:
                                    best_cs_now = cs_v
                                    best_fc_for_pv = fc_v
                        if best_fc_for_pv is not None and (best_cs_now >= 0.34 or (expected_n == 1 and len(fg) == 1)):
                            v_hair_err = _check_scene_face_hairstyle_vs_anchor(bgr, best_fc_for_pv, p_v)
                            if v_hair_err:
                                vid_hair_flip_hits[p_v.cast_id].append(f"@{ts}s:{v_hair_err}")
                            v_col_err = _check_high_neck_collar_integrity(bgr, best_fc_for_pv, p_v)
                            if v_col_err:
                                vid_collar_hits.append(f"@{ts}s:{v_col_err}")

            if expected_n == 1:
                if any(f.is_90deg_profile for f in fg):
                    prof90_frames += 1
            elif len(fg) >= 2 and all(f.eye_span_ratio < 0.11 for f in fg):
                prof90_frames += 1
            if any(f.edge_sliced for f in fg):
                edge_sliced_frames += 1

            if not is_pure_action_or_insert and expected_n == 1 and kf_lab is not None:
                cur_lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
                cur_gray_ots = cv2.cvtColor(bgr[y0:y1, :], cv2.COLOR_BGR2GRAY)
                gx_ots = cv2.Sobel(cur_gray_ots, cv2.CV_32F, 1, 0, ksize=3)
                gy_ots = cv2.Sobel(cur_gray_ots, cv2.CV_32F, 0, 1, ksize=3)
                grad_ots = cv2.magnitude(gx_ots, gy_ots)
                mw_ots = int(0.18 * W)
                for side, sl, x_check in [
                    ("L", slice(0, mw_ots), lambda box: (box[0] - 2.30 * box[2]) < mw_ots),
                    ("R", slice(W - mw_ots, W), lambda box: (box[0] + 3.30 * box[2]) > W - mw_ots),
                ]:
                    primary_overlaps = any(
                        x_check(f.box) and (0.10 * W < (f.box[0] + 0.5 * f.box[2]) < 0.90 * W) for f in fg
                    )
                    if primary_overlaps:
                        continue
                    cur_s = cur_lab[y0:y1, sl]
                    kf_s = kf_lab[y0:y1, sl]
                    grad_s = grad_ots[:, sl]
                    de_map = np.sqrt(np.sum((cur_s - kf_s) ** 2, axis=2))
                    bh = max(1, de_map.shape[0] // 5)
                    max_blk_de = max(float(np.mean(de_map[i * bh : (i + 1) * bh])) for i in range(5))
                    dark_mask = (cur_s[:, :, 0] < 42.0) & ((kf_s[:, :, 0] - cur_s[:, :, 0]) > 18.0)
                    dark_occ = float(np.mean(dark_mask))
                    sh_split = int(0.55 * dark_mask.shape[0])
                    upper_occ = float(np.mean(dark_mask[:sh_split, :])) if sh_split > 0 else dark_occ
                    shoulder_occ = float(np.mean(dark_mask[sh_split:, :])) if sh_split < dark_mask.shape[0] else dark_occ
                    dark_grad_mean = float(np.mean(grad_s[dark_mask])) if np.any(dark_mask) else 99.0
                    # True foreground OTS intruder must include upper head/neck silhouette (`upper_occ >= 0.16`)
                    # and optical foreground bokeh smoothness (`dark_grad_mean < 22.0`, not sharp bookshelves/window frames)
                    hit_this_side = False
                    if (
                        max_blk_de >= 38.0
                        and dark_occ >= 0.30
                        and upper_occ >= 0.16
                        and shoulder_occ >= 0.38
                        and dark_grad_mean < 22.0
                    ):
                        ots_intruder_hits.append(
                            f"{side}@{ts}s(dE={max_blk_de:.1f},d_occ={dark_occ:.2f},u_occ={upper_occ:.2f},sh_occ={shoulder_occ:.2f})"
                        )
                        hit_this_side = True
                        if ots_first_ts is None or float(ts) < ots_first_ts:
                            ots_first_ts = float(ts)
                    # 1b) Start-Keyframe baseline check: catches giant blurred OTS silhouette absent in start keyframe
                    if not hit_this_side and start_kf_lab is not None:
                        skf_s = start_kf_lab[y0:y1, sl]
                        skf_de_map = np.sqrt(np.sum((cur_s - skf_s) ** 2, axis=2))
                        skf_max_de = max(float(np.mean(skf_de_map[i * bh : (i + 1) * bh])) for i in range(5))
                        skf_dark = (cur_s[:, :, 0] < 38.0) & ((skf_s[:, :, 0] - cur_s[:, :, 0]) > 16.0)
                        skf_d_occ = float(np.mean(skf_dark))
                        skf_u_occ = float(np.mean(skf_dark[:sh_split, :])) if sh_split > 0 else skf_d_occ
                        skf_sh_occ = float(np.mean(skf_dark[sh_split:, :])) if sh_split < skf_dark.shape[0] else skf_d_occ
                        skf_grad_mean = float(np.mean(grad_s[skf_dark])) if np.any(skf_dark) else 99.0
                        if (
                            skf_max_de >= 95.0
                            and skf_d_occ >= 0.54
                            and skf_u_occ >= 0.24
                            and skf_sh_occ >= 0.66
                            and skf_grad_mean < 22.0
                        ):
                            ots_intruder_hits.append(f"{side}_vs_kf@{ts}s(dE={skf_max_de:.1f},sh={skf_sh_occ:.2f})")

                # 1c) Solo MCU Wardrobe Chrominance Lock vs Start Keyframe (catches crimson suit -> emerald dress swaps!)
                if f_idx_loop in (0, 3) and start_kf_lab is not None and fg:
                    fx_w, fy_w, fw_w, fh_w = fg[0].box
                    tx0, tx1 = max(0, fx_w - int(0.15 * fw_w)), min(W, fx_w + int(1.15 * fw_w))
                    ty0, ty1 = min(H - 8, fy_w + int(1.12 * fh_w)), min(H, fy_w + int(2.15 * fh_w))
                    if (tx1 - tx0) >= 24 and (ty1 - ty0) >= 24:
                        cur_torso_ab = cur_lab[ty0:ty1, tx0:tx1, 1:].mean(axis=(0, 1))
                        # Compare against the primary face's torso region in start_kf_lab (or center-lower torso if shifted)
                        skf_ty0, skf_ty1 = int(0.56 * H), int(0.95 * H)
                        skf_tx0, skf_tx1 = int(0.24 * W), int(0.76 * W)
                        if kf_bgr is not None:
                            kf_faces_w = self.vision.detect_faces(kf_bgr, score_thr=0.65, min_fg_rel_h=0.12, compute_embeddings=False)
                            if kf_faces_w:
                                kfx, kfy, kfw, kfh = max(kf_faces_w, key=lambda it: it.rel_h).box
                                sx_kf, sy_kf = W / float(max(1, kf_bgr.shape[1])), H / float(max(1, kf_bgr.shape[0]))
                                skf_tx0 = max(0, int((kfx - 0.15 * kfw) * sx_kf))
                                skf_tx1 = min(W, int((kfx + 1.15 * kfw) * sx_kf))
                                skf_ty0 = min(H - 8, int((kfy + 1.12 * kfh) * sy_kf))
                                skf_ty1 = min(H, int((kfy + 2.15 * kfh) * sy_kf))
                        if (skf_tx1 - skf_tx0) >= 24 and (skf_ty1 - skf_ty0) >= 24:
                            skf_torso_ab = start_kf_lab[skf_ty0:skf_ty1, skf_tx0:skf_tx1, 1:].mean(axis=(0, 1))
                            torso_ab_diff = float(np.linalg.norm(cur_torso_ab - skf_torso_ab))
                            if torso_ab_diff > 21.0 and not any("video_wardrobe_flip_vs_keyframe" in r for r in reasons):
                                reasons.append(f"video_wardrobe_flip_vs_keyframe(torso_ab_diff={torso_ab_diff:.1f}>21.0)")

                # 2) Optically blurred foreground OTS head/ear/cheek clipped at the left/right border in Solo MCU
                if self.vision._yunet is not None:
                    in_w = 640
                    in_h = max(64, int(round(640.0 * H / max(W, 1))))
                    small_b = cv2.resize(bgr, (in_w, in_h), interpolation=cv2.INTER_AREA)
                    sx_b, sy_b = W / float(in_w), H / float(in_h)
                    with self.vision._lock:
                        self.vision._yunet.setInputSize((in_w, in_h))
                        self.vision._yunet.setScoreThreshold(0.38)
                        _, raw_b = self.vision._yunet.detect(small_b)
                    if raw_b is not None:
                        for rb in raw_b:
                            bx0 = max(0, int(float(rb[0]) * sx_b))
                            by0 = max(0, int(float(rb[1]) * sy_b))
                            bx1 = min(W, int((float(rb[0]) + float(rb[2])) * sx_b))
                            by1 = min(H, int((float(rb[1]) + float(rb[3])) * sy_b))
                            b_sc = float(rb[14])
                            b_rel_h = (by1 - by0) / max(float(H), 1.0)
                            b_asp = (bx1 - bx0) / max(float(by1 - by0), 1.0)
                            b_cx = 0.5 * (bx0 + bx1)
                            touches_edge = (bx0 <= 28) or (bx1 >= W - 28)
                            distinct_from_fg = (not fg) or all(
                                abs(b_cx - (f.box[0] + 0.5 * f.box[2])) >= 0.26 * W for f in fg
                            )
                            if touches_edge and distinct_from_fg and b_rel_h >= 0.26 and (0.20 <= b_asp <= 0.88):
                                b_side = "L" if bx0 <= 28 else "R"
                                ots_intruder_hits.append(
                                    f"{b_side}_ots_head@{ts}s(sc={b_sc:.2f},rh={b_rel_h:.2f})"
                                )
                                if b_sc >= 0.44:
                                    # High-confidence blurred OTS head at edge counts doubly
                                    ots_intruder_hits.append(
                                        f"{b_side}_ots_head_hi@{ts}s(sc={b_sc:.2f})"
                                    )

        twoshot_tail_trim_end: Optional[float] = None
        if not is_pure_action_or_insert and expected_n == 1:
            bad_cnt = sum(1 for c in fg_counts if c != 1)
            extra_fg = sum(1 for c in fg_counts if c > 1)
            if extra_fg >= 2 or bad_cnt >= 3 or (fg_counts and fg_counts[0] == 0):
                reasons.append(f"solo_mcu_extra_or_missing_face(counts={fg_counts})")
            if len(ots_intruder_hits) >= 2:
                reasons.append(f"mcu_ots_edge_intruder({','.join(ots_intruder_hits[:3])})")

        elif not is_pure_action_or_insert and expected_n == 2:
            active_cutoff_ts = max(min_safe_speech_end_sec, dur * 0.62) if min_safe_speech_end_sec > 0 else (dur * 0.78)
            active_fg_counts = [
                fg_counts[idx_f]
                for idx_f in range(len(fg_counts))
                if idx_f == 0 or float(frames[idx_f][0]) <= active_cutoff_ts
            ]
            vanished_active_cnt = sum(1 for c in active_fg_counts if c < 2)
            two_total_cnt = sum(1 for c in fg_counts if c >= 2)
            crowd_cnt = sum(1 for c in fg_counts if c >= 4)
            if (
                (vanished_active_cnt >= 3 and two_total_cnt < 4)
                or two_total_cnt < 3
                or crowd_cnt >= 3
                or (fg_counts and fg_counts[0] < 2 and vanished_active_cnt >= 2 and two_total_cnt < 4)
            ):
                reasons.append(f"twoshot_subject_vanished_or_spawned(counts={fg_counts})")
            elif fg_counts and fg_counts[-1] < 2:
                # Trim post-speech tail departure cleanly so both subjects stay visible throughout the trimmed clip
                for idx_tail in range(len(fg_counts) - 1, 0, -1):
                    if fg_counts[idx_tail] < 2 and float(frames[idx_tail][0]) > active_cutoff_ts:
                        twoshot_tail_trim_end = max(active_cutoff_ts + 0.12, float(frames[idx_tail][0]) - 0.10)
                    else:
                        break

        if not is_pure_action_or_insert and edge_sliced_frames >= 2:
            reasons.append(f"actor_face_sliced_at_frame_edge(frames={edge_sliced_frames}/{len(frames)})")

        if not allow_90deg_profile and not is_pure_action_or_insert and prof90_frames >= 3:
            reasons.append(f"video_flat_90deg_side_profile(frames={prof90_frames}/{len(frames)})")

        if not is_pure_action_or_insert and vid_twin_clone_hits:
            reasons.append(f"twoshot_twin_face_clone_detected({','.join(vid_twin_clone_hits[:2])})")

        if not is_pure_action_or_insert and vid_clone_dominance_hits:
            for cast_k, dom_hits in vid_clone_dominance_hits.items():
                if dom_hits:
                    reasons.append(f"twoshot_character_cloned_into_other_cast_{cast_k}({','.join(dom_hits[:2])})")

        if not is_pure_action_or_insert and best_vid_cos_per_cast:
            for cast_k, best_cs_val in best_vid_cos_per_cast.items():
                max_fh_k = max_vid_fh_per_cast.get(cast_k, 999)
                if expected_n == 1:
                    eff_vid_cos_thr = 0.45
                elif 0 < max_fh_k < 115 or is_night_exterior_scene:
                    eff_vid_cos_thr = 0.25
                else:
                    eff_vid_cos_thr = 0.34
                if best_cs_val >= 0.0 and best_cs_val < eff_vid_cos_thr:
                    reasons.append(
                        f"video_craniofacial_identity_mismatch_{cast_k}(cos={best_cs_val:.3f}<{eff_vid_cos_thr})"
                    )

        lipsync_tracks_v4: List[Dict[str, Any]] = []
        if not is_pure_action_or_insert and (speaking_character_id or is_silent_shot):
            v4_reasons, lipsync_tracks_v4 = self._inspect_active_speaker_lipsync_24fps(
                video_path=video_path,
                expected_cast_ids=expected_cast_ids,
                speaking_character_id=speaking_character_id,
                speech_start_sec=speech_start_sec,
                speech_end_sec=speech_end_sec,
                is_silent_shot=is_silent_shot,
                dur=dur,
            )
            reasons.extend(v4_reasons)

        # Gate V5: Reject Veo-hallucinated burned-in subtitle / caption text (even 1-word captions on 1 frame)
        sub_hits, sub_details = self.detect_burned_in_subtitle_gibberish(frames)
        if sub_hits >= 1:
            reasons.append(f"burned_in_ai_subtitle_detected(hits={sub_hits},{';'.join(sub_details[:2])})")

        # Gate V6: Reject daytime overcast/blue sky leaks inside nighttime exterior scenes (e.g. 08:10 PM storm portico)
        if is_night_exterior_scene and frames:
            day_sky_frames = 0
            for _ts_n, bgr_n in frames[:5]:
                hn, wn = bgr_n.shape[:2]
                sky_roi = bgr_n[int(0.02 * hn) : int(0.28 * hn), int(0.15 * wn) : int(0.85 * wn)]
                if sky_roi.size == 0:
                    continue
                b_s, g_s, r_s = cv2.split(sky_roi)
                gray_s = cv2.cvtColor(sky_roi, cv2.COLOR_BGR2GRAY)
                # Cool/neutral bright daylight sky (excludes warm golden indoor chandeliers where R >> B)
                cool_bright = (gray_s >= 158) & (b_s.astype(np.int16) >= (r_s.astype(np.int16) - 10))
                if float(np.mean(cool_bright)) >= 0.24 and float(np.mean(gray_s)) >= 102.0:
                    day_sky_frames += 1
            if day_sky_frames >= 2:
                reasons.append(f"night_scene_daylight_sky_violation(frames={day_sky_frames}/5)")
        elif frames:
            # Gate V7: Reject pitch-black void / missing room background context on indoor lit scenes
            void_hits = 0
            for _ts_v, bgr_v in frames[:4]:
                hv, wv = bgr_v.shape[:2]
                lab_v = cv2.cvtColor(bgr_v, cv2.COLOR_BGR2LAB).astype(np.float32)
                up_L_v = float(np.mean(lab_v[: int(0.42 * hv), :, 0]))
                void_r_v = float(np.mean(lab_v[:, :, 0] < 15.0))
                if up_L_v < 18.0 or void_r_v > 0.74:
                    void_hits += 1
            if void_hits >= 2:
                reasons.append(f"black_void_missing_background_context(frames={void_hits}/4)")

        # Gate V8: Direct Cast Anchor Wardrobe Chrominance Lock on Solo MCU video (catches outfit swap even if keyframe drifted!)
        if not is_pure_action_or_insert and expected_n == 1 and valid_vid_profiles and frames:
            anc_v = valid_vid_profiles[0]
            if anc_v.torso_ab is not None and math.hypot(anc_v.torso_ab[0] - 128.0, anc_v.torso_ab[1] - 128.0) >= 11.5:
                v_ab_diffs: List[float] = []
                for _ts_w, bgr_w in (frames[0], frames[min(3, len(frames) - 1)]):
                    hw, ww = bgr_w.shape[:2]
                    fcs_w = self.vision.detect_faces(bgr_w, score_thr=0.68, min_fg_rel_h=0.12, compute_embeddings=False)
                    if fcs_w:
                        fxw, fyw, fww, fhw = max(fcs_w, key=lambda x: x.rel_h).box
                        wty0, wty1 = min(hw - 8, fyw + int(1.18 * fhw)), min(hw, fyw + int(2.15 * fhw))
                        wtx0, wtx1 = max(0, fxw - int(0.12 * fww)), min(ww, fxw + int(1.12 * fww))
                        if (wty1 - wty0) >= 24 and (wtx1 - wtx0) >= 24:
                            w_lab = cv2.cvtColor(bgr_w[wty0:wty1, wtx0:wtx1], cv2.COLOR_BGR2LAB).astype(np.float32)
                            v_ab_diffs.append(
                                math.hypot(
                                    float(np.mean(w_lab[:, :, 1])) - anc_v.torso_ab[0],
                                    float(np.mean(w_lab[:, :, 2])) - anc_v.torso_ab[1],
                                )
                            )
                if v_ab_diffs and max(v_ab_diffs) > 23.0:
                    reasons.append(
                        f"anchor_wardrobe_color_mismatch_in_video({anc_v.cast_id}:ab_diff={max(v_ab_diffs):.1f}>23.0)"
                    )

        # Gate V9: Minimum Cinema Shot Duration Gate (zero 2.25s strobe micro-cuts!)
        if dur < 3.35:
            reasons.append(f"strobe_micro_cut_duration(dur={dur:.2f}s<3.35s)")

        # Gate V9b: Reject synthetic digital black pillarbox / letterbox bars inside 16:9 frame
        if frames:
            pillar_hits: List[str] = []
            for _ts_pb, bgr_pb in frames:
                hp, wp = bgr_pb.shape[:2]
                bw_pb = max(4, int(0.032 * wp))
                bh_pb = max(4, int(0.032 * hp))
                g_pb = cv2.cvtColor(bgr_pb, cv2.COLOR_BGR2GRAY).astype(np.float32)
                c_mean_pb = float(np.mean(g_pb[int(0.25 * hp) : int(0.75 * hp), int(0.25 * wp) : int(0.75 * wp)]))
                if c_mean_pb >= 18.0:
                    l_m, l_s = float(np.mean(g_pb[:, :bw_pb])), float(np.std(g_pb[:, :bw_pb]))
                    r_m, r_s = float(np.mean(g_pb[:, wp - bw_pb :])), float(np.std(g_pb[:, wp - bw_pb :]))
                    t_m, t_s = float(np.mean(g_pb[:bh_pb, :])), float(np.std(g_pb[:bh_pb, :]))
                    b_m, b_s = float(np.mean(g_pb[hp - bh_pb :, :])), float(np.std(g_pb[hp - bh_pb :, :]))
                    if (l_m < 4.5 and l_s < 3.5 and r_m < 4.5 and r_s < 3.5) or (
                        t_m < 4.5 and t_s < 3.5 and b_m < 4.5 and b_s < 3.5
                    ):
                        pillar_hits.append(f"@{_ts_pb:.2f}s")
            if pillar_hits:
                reasons.append(f"video_black_pillarbox_or_letterbox_bars({','.join(pillar_hits[:3])})")

        # Gate V10: Temporal Hairstyle & Neckline Continuity Lock vs Cast Anchor (catches loose->bun, updo->bob, or halter->V-neck flips!)
        if not is_pure_action_or_insert:
            for cast_k_h, h_hits in vid_hair_flip_hits.items():
                if len(h_hits) >= 2:
                    reasons.append(f"video_hairstyle_flip_vs_anchor({h_hits[0]})")
            if len(vid_collar_hits) >= 2:
                reasons.append(f"video_{vid_collar_hits[0]}")

        suggested_trim_end = dur
        if twoshot_tail_trim_end is not None and twoshot_tail_trim_end > 0:
            suggested_trim_end = min(suggested_trim_end, twoshot_tail_trim_end)
        if ots_first_ts is not None and ots_first_ts > 0.40:
            suggested_trim_end = min(suggested_trim_end, max(0.0, ots_first_ts - 0.18))
        if legacy_opencv_qc_res:
            if not bool(legacy_opencv_qc_res.get("passed", True)):
                reasons.extend(legacy_opencv_qc_res.get("reasons", ["legacy_opencv_qc_failed"]))
            leg_trim_end = float(legacy_opencv_qc_res.get("recommended_trim_end_sec") or dur)
            if leg_trim_end > 0:
                suggested_trim_end = min(suggested_trim_end, leg_trim_end)

        if min_safe_speech_end_sec > 0.0 and suggested_trim_end < (min_safe_speech_end_sec - 0.02):
            reasons.append(
                f"visual_defect_before_speech_end(defect_trim={suggested_trim_end:.2f}s<speech_end={min_safe_speech_end_sec:.2f}s)"
            )

        dedup_indices = [0, 1, 3, 4, 6, 7] if len(frames) >= 8 else list(range(len(frames)))
        dedup_frames = [frames[i][1] for i in dedup_indices]
        dedup_ok, dedup_reasons, dedup_sig = self.dedup.check_and_register_video(
            shot_id=shot_id,
            mp4_path=video_path,
            sampled_frames=dedup_frames,
            allow_same_setup_reverse_cut=allow_same_setup_reverse_cut,
            commit=(commit_dedup and len(reasons) == 0),
        )
        if not dedup_ok:
            reasons.extend(dedup_reasons)

        return QCGateVerdict(
            passed=(len(reasons) == 0),
            stage="video",
            reasons=reasons,
            min_safe_trim_end_sec=min_safe_speech_end_sec,
            recommended_trim_end_sec=max(suggested_trim_end, min_safe_speech_end_sec),
            metrics={
                "fg_counts": fg_counts,
                "prof90_frames": prof90_frames,
                "edge_sliced_frames": edge_sliced_frames,
                "ots_intruder_hits": ots_intruder_hits,
                "lipsync_tracks_v4": lipsync_tracks_v4,
                "phash0": dedup_sig["phashes"][0] if dedup_sig.get("phashes") else "",
            },
        )

    def verify_sequence_continuity_across_shots(
        self,
        sequence_items: Sequence[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Pre-Export Holistic Sequence Continuity Gate (Cross-Shot Editor Audit):
        Audits the contiguous timeline `(shot_1 .. shot_N)` BEFORE NLE master export so
        single-shot tunnel vision can NEVER let sequence jumps reach `exports/`:
          1. `strobe_micro_cut_duration`: Rejects any clip `< 3.35s` ('chuyển cảnh nhảy như ngựa').
          2. `black_void_missing_background_context` / `missing_human_character_in_shot`:
             Rejects disembodied dark-void inserts ('tự nhiên đen xì k có bối cảnh').
          3. `cross_shot_room_lighting_jump`: Enforces background room luma/chrominance coherence
             across consecutive shots in the same `stay_id`.
          4. `cross_shot_same_character_wardrobe_flip` & `cross_shot_posture_or_scale_jump`:
             Enforces consistent outfit chrominance and standing head-height/scale for every
             character across Solo MCUs within the same room stay.
        """
        if not self.anchors.profiles:
            self.anchors.reload()

        failed_shots: Dict[str, List[str]] = {}
        prev_stay_id = ""
        prev_up_L: Optional[float] = None
        prev_room_ab: Optional[Tuple[float, float]] = None
        last_solo_by_stay_char: Dict[Tuple[str, str], Dict[str, float]] = {}
        last_hair_by_stay_char: Dict[Tuple[str, str], Dict[str, Any]] = {}

        for item in sequence_items:
            sid = str(item.get("shot_id") or "")
            vpath = Path(str(item.get("video_path") or ""))
            stay_id = str(item.get("stay_id") or "")
            cast_ids = [str(c) for c in (item.get("cast_ids") or []) if str(c)]
            is_night_ext = bool(item.get("is_night_exterior", False))
            issues: List[str] = []

            if not vpath.exists() or vpath.stat().st_size < 20_000:
                failed_shots[sid] = ["missing_video_clip_for_sequence_gate"]
                continue

            cap = cv2.VideoCapture(str(vpath))
            if not cap.isOpened():
                failed_shots[sid] = ["unreadable_video_clip_for_sequence_gate"]
                continue

            fps = float(cap.get(cv2.CAP_PROP_FPS) or 24.0)
            n_fr = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            dur = n_fr / max(1.0, fps)
            if dur < 3.35:
                issues.append(f"strobe_micro_cut_duration(dur={dur:.2f}s<3.35s)")

            sampled_bgrs: List[np.ndarray] = []
            for r_pos in (0.12, 0.50, 0.85):
                cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, min(max(0, n_fr - 1), int(r_pos * n_fr))))
                ok_f, bgr_f = cap.read()
                if ok_f and bgr_f is not None:
                    sampled_bgrs.append(bgr_f)
            cap.release()

            if not sampled_bgrs:
                failed_shots[sid] = ["zero_decoded_frames_in_sequence_gate"]
                continue

            mid_bgr = sampled_bgrs[len(sampled_bgrs) // 2]
            H, W = mid_bgr.shape[:2]
            mid_lab = cv2.cvtColor(mid_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
            up_L = float(np.mean(mid_lab[: int(0.45 * H), :, 0]))
            void_r = float(np.mean(mid_lab[:, :, 0] < 15.0))
            room_a = float(np.mean(mid_lab[: int(0.45 * H), :, 1]))
            room_b = float(np.mean(mid_lab[: int(0.45 * H), :, 2]))

            if not is_night_ext and (up_L < 18.0 or void_r > 0.74):
                issues.append(f"black_void_missing_background_context(up_L={up_L:.1f},void={void_r:.2f})")

            fg_per_sample: List[List[DetectedFaceMetrics]] = []
            fg_thr = 0.13 if len(cast_ids) == 1 else 0.06
            mid_idx_s = len(sampled_bgrs) // 2
            for s_idx, sb in enumerate(sampled_bgrs):
                fcs = self.vision.detect_faces(
                    sb,
                    score_thr=0.68,
                    min_fg_rel_h=fg_thr,
                    compute_embeddings=(s_idx == mid_idx_s and len(cast_ids) >= 2),
                )
                fg_per_sample.append(self._filter_foreground_by_optical_depth(fcs, max(1, len(cast_ids))))

            if cast_ids and all(len(fg_s) == 0 for fg_s in fg_per_sample):
                issues.append("missing_human_character_in_shot(0_fg_faces)")
            elif len(cast_ids) == 1 and len(fg_per_sample[0]) == 0:
                issues.append("opening_frame_back_of_head_missing_face")

            if stay_id and stay_id == prev_stay_id and prev_up_L is not None and prev_room_ab is not None:
                luma_jump = abs(up_L - prev_up_L)
                chroma_jump = math.hypot(room_a - prev_room_ab[0], room_b - prev_room_ab[1])
                # 180-deg reverse angles in skyline-window or bright-ceiling-chandelier suites vs dark walls naturally swing up to ~80 Luma; catch only true location flips.
                if luma_jump > 88.0 or chroma_jump > 26.0:
                    issues.append(f"cross_shot_room_lighting_jump(dL={luma_jump:.1f},dAB={chroma_jump:.1f})")

            # Cross-shot hairstyle consistency across BOTH Solo MCUs and Two-Shots within the same room stay
            mid_fg_all = fg_per_sample[len(fg_per_sample) // 2] or fg_per_sample[0]
            matched_mid_cast: List[Tuple[str, DetectedFaceMetrics, Optional[AnchorBiometricProfile]]] = []
            if len(cast_ids) == 1 and mid_fg_all:
                matched_mid_cast.append(
                    (cast_ids[0], max(mid_fg_all, key=lambda x: x.rel_h), self.anchors.resolve(cast_ids[0]))
                )
            elif len(cast_ids) >= 2 and mid_fg_all:
                used_f_idx: set[int] = set()
                for cid_m in cast_ids:
                    prof_m = self.anchors.resolve(cid_m)
                    if prof_m is None or prof_m.sface_emb is None:
                        continue
                    best_fi, best_cs_m = -1, -1.0
                    for fi_m, fc_m in enumerate(mid_fg_all):
                        if fi_m in used_f_idx or fc_m.sface_emb is None:
                            continue
                        cs_m = float(np.dot(fc_m.sface_emb, prof_m.sface_emb))
                        if cs_m > best_cs_m:
                            best_cs_m, best_fi = cs_m, fi_m
                    if best_fi >= 0 and best_cs_m >= 0.34:
                        used_f_idx.add(best_fi)
                        matched_mid_cast.append((cid_m, mid_fg_all[best_fi], prof_m))

            for cid_h, fc_h, prof_h in matched_mid_cast:
                hm_seq = compute_face_hair_silhouette(mid_bgr, fc_h.box)
                if prof_h is not None:
                    anc_h_err = _check_scene_face_hairstyle_vs_anchor(mid_bgr, fc_h, prof_h)
                    if anc_h_err:
                        issues.append(f"cross_shot_hairstyle_flip({cid_h}:vs_anchor:{anc_h_err})")
                prev_h = last_hair_by_stay_char.get((stay_id, cid_h))
                if prev_h is not None and (prof_h is None or prof_h.expected_hair_state in ("loose_down", "updo")):
                    exp_state = prof_h.expected_hair_state if prof_h is not None else "loose_down"
                    crown_jump = abs(hm_seq["crown_tex"] - float(prev_h["crown_tex"]))
                    skin_rise = hm_seq["shoulder_skin_mean"] - float(prev_h["shoulder_skin_mean"])
                    flk_drop = float(prev_h["hair_flank_max"]) - hm_seq["hair_flank_max"]
                    flk_gain = hm_seq["hair_flank_max"] - float(prev_h["hair_flank_max"])
                    # Directional check prevents wide-2-shot -> MCU close-up gain in hair coverage from flagging as a bun flip.
                    hair_flipped = False
                    if exp_state == "loose_down":
                        hair_flipped = (flk_drop >= 0.45 and skin_rise >= 0.22) or (crown_jump >= 0.25 and skin_rise >= 0.28)
                    else:
                        hair_flipped = (flk_gain >= 0.45 and hm_seq["hair_flank_max"] >= 0.65)
                    if hair_flipped:
                        issues.append(
                            f"cross_shot_hairstyle_flip({cid_h}_vs_{prev_h['shot_id']}:"
                            f"dCrown={crown_jump:.2f},dSkin={abs(skin_rise):.2f},dFlank={max(abs(flk_drop), abs(flk_gain)):.2f})"
                        )
                if not any("hairstyle_flip" in x for x in issues):
                    last_hair_by_stay_char[(stay_id, cid_h)] = {
                        "shot_id": sid,
                        "crown_tex": hm_seq["crown_tex"],
                        "shoulder_skin_mean": hm_seq["shoulder_skin_mean"],
                        "hair_flank_max": hm_seq["hair_flank_max"],
                    }

            if len(cast_ids) == 1:
                cid = cast_ids[0]
                mid_fg = fg_per_sample[len(fg_per_sample) // 2] or fg_per_sample[0]
                if mid_fg:
                    f_main = max(mid_fg, key=lambda x: x.rel_h)
                    fx, fy, fw, fh = f_main.box
                    face_cy = (fy + 0.5 * fh) / float(max(1, H))
                    face_rh = float(f_main.rel_h)
                    ty0, ty1 = min(H - 8, fy + int(1.18 * fh)), min(H, fy + int(2.15 * fh))
                    tx0, tx1 = max(0, fx - int(0.12 * fw)), min(W, fx + int(1.12 * fw))
                    obs_ta, obs_tb = 128.0, 128.0
                    has_torso = (ty1 - ty0) >= 24 and (tx1 - tx0) >= 24
                    if has_torso:
                        t_patch = mid_lab[ty0:ty1, tx0:tx1]
                        obs_ta = float(np.mean(t_patch[:, :, 1]))
                        obs_tb = float(np.mean(t_patch[:, :, 2]))
                        anc_p = self.anchors.resolve(cid)
                        if anc_p is not None and anc_p.torso_ab is not None:
                            if math.hypot(anc_p.torso_ab[0] - 128.0, anc_p.torso_ab[1] - 128.0) >= 11.5:
                                anc_d = math.hypot(obs_ta - anc_p.torso_ab[0], obs_tb - anc_p.torso_ab[1])
                                if anc_d > 23.0:
                                    issues.append(f"anchor_wardrobe_color_mismatch({anc_p.cast_id}:dAB={anc_d:.1f})")

                    prev_char = last_solo_by_stay_char.get((stay_id, cid))
                    if prev_char is not None:
                        if has_torso and prev_char.get("has_torso", 0.0) > 0.5:
                            w_jump = math.hypot(obs_ta - prev_char["ta"], obs_tb - prev_char["tb"])
                            if w_jump > 20.5:
                                issues.append(f"cross_shot_same_character_wardrobe_flip({cid}:dAB={w_jump:.1f})")
                        cy_jump = abs(face_cy - prev_char["cy"])
                        rh_ratio = max(face_rh, prev_char["rh"]) / max(0.05, min(face_rh, prev_char["rh"]))
                        if cy_jump > 0.22 or rh_ratio > 2.25:
                            issues.append(
                                f"cross_shot_posture_or_scale_jump({cid}:dCY={cy_jump:.2f},rh_ratio={rh_ratio:.2f})"
                            )
                    if not issues:
                        last_solo_by_stay_char[(stay_id, cid)] = {
                            "cy": face_cy,
                            "rh": face_rh,
                            "ta": obs_ta,
                            "tb": obs_tb,
                            "has_torso": 1.0 if has_torso else 0.0,
                        }

            if issues:
                failed_shots[sid] = issues
            else:
                prev_stay_id = stay_id
                prev_up_L = up_L
                prev_room_ab = (room_a, room_b)

        return {
            "passed": len(failed_shots) == 0,
            "checked_shots": len(sequence_items),
            "failed_shots": failed_shots,
        }
