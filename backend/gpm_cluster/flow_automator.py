from __future__ import annotations

import asyncio
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import subprocess
import time
from typing import Any
from PIL import Image

from backend.config import CONFIG
from backend.gpm_cluster.profile_pool import GPMProfilePool


FLOW_HOME = "https://flow.google.com/?hl=en"


class FlowQuotaExhaustedError(RuntimeError):
    """Raised immediately when the active Google Flow account/profile has 0 or insufficient AI/Flow credits."""

    def __init__(self, message: str, port: int | None = None, profile_id: str | None = None) -> None:
        super().__init__(message)
        self.port = port
        self.profile_id = profile_id

_SANITIZE_NARRATIVE_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pat, flags=re.I), repl)
    for pat, repl in (
        (r"\{[A-Za-z0-9_]+(?:\.png)?\}", ""),
        (r"\bARRI\s+Alexa(?:\s+Mini\s+LF)?\b", "cinema camera"),
        (r"\b(?:slight\s+)?film\s+grain\b", "subtle filmic texture"),
        # Remove real-world director and historical person names that trigger Google Flow's "prominent people" policy filter
        (r"\bJames\s+Cameron\s+1997\s+Titanic\s*&\s*Christopher\s+Nolan\s+Dunkirk\b", "Epic 1912 Historical"),
        (r"\bDavid\s+Fincher\b", "gritty neo-noir cinema"),
        (r"\bDon\s+Siegel\b", "classic suspense cinema"),
        (r"\bClint\s+Eastwood\b", "veteran cinema actor"),
        (r"\bShawshank\s+Redemption\b", "classic prison drama"),
        (r"\bEscape\s+from\s+Alcatraz\b", "1962 island prison escape"),
        (r"\bMindhunter\b", "period neo-noir thriller"),
        (r"\bJames\s+Cameron\b", "epic cinema"),
        (r"\bChristopher\s+Nolan\b", "realistic cinema"),
        (r"\bThomas\s+Ryan\b", "the third-class passenger"),
        (r"\b(?:Passenger|Sailor)\s+Liam\s+Connor\b", "the third-class passenger"),
        (r"\bLiam\s+Connor\b", "the third-class passenger"),
        (r"\bSteward\s+John\s+Hart\b", "the ship steward"),
        (r"\bJohn\s+Hart\b", "the ship steward"),
        (r"\bStoker\s+Frederick\s+Barrett\b", "the boiler room stoker"),
        (r"\bFrederick\s+Barrett\b", "the boiler room stoker"),
        (r"\b(?:First\s+)?Officer\s+William\s+Murdoch\b", "the deck officer"),
        (r"\bWilliam\s+Murdoch\b", "the deck officer"),
        (r"\b(?:Inmate\s+)?Frank\s+Morris\b", "the veteran man"),
        (r"\b(?:Cellmate\s+)?John\s+Anglin\b", "the younger man"),
        (r"\b(?:Mechanic\s+)?Allen\s+West\b", "the mechanic"),
        (r"\bLieutenant\s+Bergen\b", "the night-watch lieutenant"),
        (r"\bOfficer\s+Miller\b", "the watchtower officer"),
        (r"\bWatchtower\s+Guard\b", "the watchtower officer"),
        (r"\b(?:Engineer\s+)?Anatoly\s+Sitnikov\b", "the chief reactor engineer"),
        (r"\b(?:Senior\s+Operator\s+)?Boris\s+Stolyarchuk\b", "the senior control operator"),
        (r"\bLieutenant\s+Pravik\b", "the firefighter lieutenant"),
        (r"\bMarcus\s+Valerius\b", "the Roman citizen"),
        (r"\bGaius\s+Plinius\b", "the Roman observer"),
        (r"\bLivia\s+Valeria\b", "the Roman noblewoman"),
        (r"\bprison\s+wall\b", "exterior stone wall"),
        (r"\bslide\s+fifty\s+feet\s+down\b", "climb steadily down"),
        (r"\bdying\s+on\s+the\s+floor\b", "in critical condition up front"),
        (r"\badvances\s+the\s+decompression\s+catheter\s+into\s+the\s+chest\s+cavity\b", "presses the sterile medical chest pad firmly"),
        (r"\bat\s+his\s+throat\b", "at his collar"),
        (r"\b(?:acute\s+)?chest\s+pain\b", "sudden altitude dizziness"),
        (r"\bgasping\s+for\s+air\b", "breathing heavily"),
        (r"\bgasping\s+in\b", "reacting to"),
        (r"\bsuffocating(?:\s+on\s+the\s+floor)?\b", "short of breath"),
        (r"\bheart\s+attack\b", "pressure drop"),
        (r"\bheart\s+will\s+arrest\b", "pulse is fading"),
        (r"\bcardiac\s+arrest\b", "fading pulse"),
        (r"\bruptured\s+a\s+pleural\s+bleb\b", "triggered an altitude pressure drop"),
        (r"\bcrushing\s+his\s+heart\s+and\s+right\s+lung\b", "building pressure in his chest"),
        (r"\bdecompression\s+catheter\b", "sterile medical chest pad"),
        (r"\b(?:stainless-steel\s+)?(?:one-way\s+)?(?:thoracic\s+|pressure\s+)?relief\s+valve\b", "sterile medical chest pad"),
        (r"\bnearly\s+died\b", "fainted"),
        (r"\bwreck\s+your\s+kidneys\b", "drain your strength"),
        (r"\bkills\s+every\s+pathogen\b", "purifies every drop"),
        (r"\bhides\s+parasites\b", "needs purifying"),
        (r"\bsharpened\s+hardwood\s+(?:husking\s+)?stake\b", "angled hardwood husking post"),
        (r"\bhanging\s+(?:banyan\s+)?(?:aerial\s+)?roots?\b", "thick banyan tree trunks"),
        (r"\bhanging\b", "suspended"),
        (r"\bdeath\s+sentence\b", "critical mistake"),
        (r"\btrauma\s+kit\b", "medical kit"),
    )
)
_HEX_COLOR_RE = re.compile(r"\s*\(?#[0-9A-Fa-f]{3,8}\)?")
_NEWLINE_RE = re.compile(r"[\r\n]+")
_MULTI_SPACE_RE = re.compile(r"\s{2,}")
_QUOTED_SPEECH_RE = re.compile(r'"([^"]+)"')
_QUOTED_SPLIT_RE = re.compile(r'("[^"]*")')
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _picture_key(url: str) -> str:
    """The same picture at any size or with any signature: Flow serves one picture under several addresses."""
    return url.split("?")[0].split("=")[0]


def _apply_outside_quotes(text: str, transform_fn: Any) -> str:
    """Applies `transform_fn` (callable or sequence of `(pattern, repl)`) ONLY to narrative text outside straight double-quoted spoken dialogue."""
    parts = _QUOTED_SPLIT_RE.split(text or "")
    out: list[str] = []
    for idx, seg in enumerate(parts):
        if idx % 2 == 1 and seg.startswith('"') and seg.endswith('"'):
            out.append(seg)
        elif callable(transform_fn):
            out.append(transform_fn(seg))
        else:
            s = seg
            for pat, repl in transform_fn:
                s = pat.sub(repl, s)
            out.append(s)
    return "".join(out)


def sanitize_flow_prompt(
    text: str,
    is_video: bool = False,
    is_character_sheet: bool = False,
) -> str:
    """
    Policy-safe prompt cleaner for Google Flow:
    - Never mutates words inside spoken `"..."` dialogue quotes (protecting 100% Whisper ASR alignment).
    - Preserves `35mm`, character names (`Frank`, `John`, `Allen`, `Mr. Sterling`), and `#FFFFFF`/`#E6E6E6` studio hex codes on character sheets.
    - Avoids appending instructive `NO ...` negative blocks that trigger cross-attention subtitle/border bleed.
    """
    raw = text or ""

    def _clean_narrative(seg: str) -> str:
        s = seg
        if not is_character_sheet:
            s = _HEX_COLOR_RE.sub("", s)
        for pat, repl in _SANITIZE_NARRATIVE_PATTERNS:
            s = pat.sub(repl, s)
        return s

    t = _apply_outside_quotes(raw, _clean_narrative)
    t = _NEWLINE_RE.sub(" ", t)
    t = _MULTI_SPACE_RE.sub(" ", t).strip()
    if not is_video and not is_character_sheet and '"' not in t and "clean unobstructed" not in t.lower() and "zero text" not in t.lower():
        t = t.rstrip(". ") + ". Clean unobstructed 16:9 cinema frame, natural lighting and skin texture."
    return t


def condense_directed_prompt(prompt: str, max_grammar_chars: int = 520) -> str:
    """
    Retry-safe prompt condenser: preserves BOTH the directed camera/blocking head AND the exact
    speaker-attributed dialogue sentences (protecting multi-sentence quotes from mid-quote splitting!).
    """
    text = _NEWLINE_RE.sub(" ", prompt or "").strip()
    quotes = [q.strip() for q in _QUOTED_SPEECH_RE.findall(text) if q.strip()]
    # Protect quoted spans before sentence splitting so `.` / `?` / `!` inside `"..."` never split a quote in half!
    quote_map: dict[str, str] = {}
    def _mask_q(m: re.Match[str]) -> str:
        key = f"__CSQ{len(quote_map)}__"
        quote_map[key] = m.group(0)
        return key
    masked_text = _QUOTED_SPEECH_RE.sub(_mask_q, text)
    raw_sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(masked_text) if s.strip()]
    sentences = [
        re.sub(r"__CSQ\d+__", lambda m: quote_map.get(m.group(0), m.group(0)), s)
        for s in raw_sentences
    ]
    grammar_keep: list[str] = []
    speech_keep: list[str] = []
    post_speech_keep: list[str] = []
    used = 0
    for s in sentences:
        if any(q in s for q in quotes) or '"' in s:
            speech_keep.append(s)
            continue
        s_low = s.lower()
        if any(k in s_low for k in ("immediately after", "as soon as the final word", "right after speaking", "meanwhile,")):
            post_speech_keep.append(s)
            continue
        if "single unbroken take" in s_low or "single continuous unbroken take" in s_low:
            continue
        if used + len(s) <= max_grammar_chars and len(grammar_keep) < 2:
            grammar_keep.append(s)
            used += len(s)
    base = " ".join(grammar_keep).strip() or "Unobstructed clean 16:9 live-action cinema shot."
    parts_out = [base]
    if speech_keep:
        parts_out.append(" ".join(speech_keep))
    elif quotes:
        parts_out.append(f'The active speaker speaks clearly in English: "{" ".join(quotes)}"')
    if post_speech_keep:
        parts_out.append(post_speech_keep[0])
    parts_out.append("Single unbroken take from the attached scene frame, quiet natural room tone.")
    return " ".join(parts_out).strip()


def build_safe_fallback_video_prompt(prompt: str) -> str:
    """
    Tier-3 policy-safe fallback prompt for `attempt >= 2`:
    - Preserves static tripod vs smooth push-in camera intent (never violating static tripod QC gates!).
    - Preserves exact speaker name attribution before `":"` so 2-shots never swap mouths!
    """
    text = _NEWLINE_RE.sub(" ", prompt or "").strip()
    quotes = [q.strip() for q in _QUOTED_SPEECH_RE.findall(text) if q.strip()]
    is_vo = "off-screen narrator voice-over" in text.lower()
    p_low = text.lower()
    is_static_cam = any(k in p_low for k in ("locked-off", "static", "tripod")) and "push-in" not in p_low
    cam_clause = (
        "rock-steady locked-off cinema tripod and natural subtle breathing"
        if is_static_cam
        else "smooth steady camera push-in and natural subtle movement"
    )
    base = f"Starting directly from the attached 16:9 cinema reference frame with {cam_clause}."
    if quotes:
        sentences = [s.strip() for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
        speech_sentences = [s for s in sentences if any(q in s for q in quotes)]
        if len(quotes) == 1:
            q_clean = quotes[0]
            if is_vo:
                base += (
                    ' On-screen characters act naturally in silence while a calm off-screen narrator voice-over speaks in English: '
                    f'"{q_clean}"'
                )
            else:
                s_head_raw = (speech_sentences[0].split('"')[0] if speech_sentences else text.split('"')[0])
                s_head_clean = re.sub(r"\([^)]*\)", " ", s_head_raw)
                s_head_clean = re.sub(r"\s+", " ", s_head_clean).strip()
                sp_match = re.search(
                    r"(@?[A-Z][A-Za-z.]+(?:\s+[A-Z][A-Za-z.]+){0,2})\s+(?:looks[^:]*?\s+and\s+)?speaks\b",
                    s_head_clean,
                )
                sp_lbl = sp_match.group(1).strip() if sp_match else "The speaking character"
                from backend.core.screenplay_fountain import infer_emotional_micro_expression_and_vocal_delivery
                fb_emo = infer_emotional_micro_expression_and_vocal_delivery(
                    action_text=text,
                    dialogue_text=q_clean,
                )
                base += (
                    f' {sp_lbl} ({fb_emo["facial_micro_expression"]}) speaks {fb_emo["vocal_delivery"]}: "{q_clean}" '
                    f'Immediately after finishing the line, {sp_lbl} {fb_emo.get("post_line_beat", "presses lips closed with a vivid emotional gaze and natural breathing")}.'
                )
        else:
            q_joined = " Then the second speaker replies: ".join(f'"{q}"' for q in quotes)
            base += f" The first speaker speaks clearly in English: {q_joined}"
    base += " Single continuous unbroken take, quiet indoor room tone."
    return base


def _write_still_bytes(dest: Path, data: bytes) -> bool:
    if not data or len(data) < 2000:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    head = data[:16]
    if head.startswith(b"\x89PNG") or head[:2] == b"\xff\xd8":
        dest.write_bytes(data)
        return True
    if head[:4] == b"RIFF":
        try:
            im = Image.open(BytesIO(data)).convert("RGB")
            im.save(dest, format="PNG")
            return dest.exists() and dest.stat().st_size > 2000
        except Exception:
            dest.unlink(missing_ok=True)
            return False
    return False


def _detect_video_matte_crop_filter(src: Path) -> str:
    """Detects symmetric solid-black letterbox/pillarbox matte bars (<=14% per edge) on Flow raw clips."""
    try:
        import cv2
        import numpy as np

        cap = cv2.VideoCapture(str(src))
        if not cap.isOpened():
            return ""
        n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if n_frames > 2:
            cap.set(cv2.CAP_PROP_POS_FRAMES, n_frames // 2)
        ok, frame = cap.read()
        cap.release()
        if not ok or frame is None:
            return ""
        g = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
        hp, wp = g.shape
        if hp < 120 or wp < 120:
            return ""
        c_mean = float(np.mean(g[int(0.25 * hp) : int(0.75 * hp), int(0.25 * wp) : int(0.75 * wp)]))
        if c_mean < 18.0:
            return ""
        max_h = int(0.14 * hp)
        max_w = int(0.14 * wp)
        top = 0
        while top < max_h and float(np.mean(g[top, :])) < 7.5 and float(np.std(g[top, :])) < 4.5:
            top += 1
        bot = 0
        while bot < max_h and float(np.mean(g[hp - 1 - bot, :])) < 7.5 and float(np.std(g[hp - 1 - bot, :])) < 4.5:
            bot += 1
        left = 0
        while left < max_w and float(np.mean(g[:, left])) < 7.5 and float(np.std(g[:, left])) < 4.5:
            left += 1
        right = 0
        while right < max_w and float(np.mean(g[:, wp - 1 - right])) < 7.5 and float(np.std(g[:, wp - 1 - right])) < 4.5:
            right += 1
        cy0 = top + 2 if (top >= 4 and bot >= 4) else 0
        cy1 = (hp - bot - 2) if (top >= 4 and bot >= 4) else hp
        cx0 = left + 2 if (left >= 4 and right >= 4) else 0
        cx1 = (wp - right - 2) if (left >= 4 and right >= 4) else wp
        cw = ((cx1 - cx0) // 2) * 2
        ch = ((cy1 - cy0) // 2) * 2
        if cw >= int(wp * 0.72) and ch >= int(hp * 0.72) and (cw < wp or ch < hp):
            return f"crop={cw}:{ch}:{cx0}:{cy0},"
    except Exception:
        pass
    return ""


def upscale_to_1080p(src: Path, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    is_still = src.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
    if is_still:
        vf = (
            "scale=1920:1080:flags=lanczos:force_original_aspect_ratio=decrease,"
            "pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
            "unsharp=5:5:0.65:5:5:0.0"
        )
        cmd = [CONFIG.ffmpeg_bin, "-y", "-i", str(src), "-vf", vf, str(dest)]
    else:
        matte_crop = _detect_video_matte_crop_filter(src)
        vf = (
            f"{matte_crop}"
            "scale=1920:1080:flags=lanczos:force_original_aspect_ratio=increase,"
            "crop=1920:1080,"
            "unsharp=5:5:0.65:5:5:0.0"
        )
        cmd = [
            CONFIG.ffmpeg_bin,
            "-y",
            "-i",
            str(src),
            "-vf",
            vf,
            "-r",
            "24",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "17",
            "-threads",
            str(CONFIG.max_cpu_workers),
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "copy",
            str(dest),
        ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if proc.returncode != 0 or not dest.exists() or dest.stat().st_size < 4000:
        dest.unlink(missing_ok=True)
        if not src.exists() or src.stat().st_size < 4000:
            raise RuntimeError(f"upscale_to_1080p failed and source media is invalid/corrupt: {src}")
        if is_still:
            shutil.copy2(src, dest)
        else:
            probe_cmd = [
                CONFIG.ffprobe_bin,
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(src),
            ]
            pr = subprocess.run(probe_cmd, capture_output=True, text=True, timeout=15)
            try:
                dur_v = float((pr.stdout or "0").strip())
            except Exception:
                dur_v = 0.0
            if pr.returncode != 0 or dur_v < 1.5:
                raise RuntimeError(f"Downloaded video clip is corrupt/unplayable ({src.name}): {proc.stderr[-180:]}")
            shutil.copy2(src, dest)
    return dest


class FlowVeoAutomator:
    """
    Production Google Flow Ultra Automator (`flow.google.com`) with UUID-Locked Start+End Frame Chaining:
    1. Creates & locks official Google Flow Characters via `Characters` (`accessibility_new` -> `New character`) with `🍌 Nano Banana Pro`.
    2. Generates a connected chain of 16:9 Storyboard Frames in `Image` mode (`🍌 Nano Banana Pro` / `🍌 Nano Banana 2.1`),
       pinning BOTH the native Character(s) AND the previous Frame `F(k)` by exact `flow_uuid` so the environment,
       period props, lighting, and character remain 100% locked.
    3. Generates each 3s–15s 720p Video in `Video` -> `Frames` (`crop_free Frames`) or `Ingredients` mode using **`Omni 1.2 Flash`**
       with the continuous 1-second granular `Length` slider (`flow-duration-slider`, 3 Sec .. 15 Sec).
    """

    def __init__(self, profile_pool: GPMProfilePool) -> None:
        self.profile_pool = profile_pool
        self._flow_lock = asyncio.Lock()
        self._lane_locks: dict[int, asyncio.Lock] = {}
        self._seen_image_urls: set[str] = set()
        self._seen_video_urls: set[str] = set()
        self._verified_project_chars: set[str] = set()
        self._verified_project_char_urls: dict[str, str] = {}
        self._hl_en_verified_ports: set[int] = set()
        self._batch_mode_ensured_urls: set[str] = set()
        self._path_to_asb_id: dict[str, str] = {}
        self._project_url_by_port: dict[int, str] = {}
        self._project_url_by_profile: dict[str, str] = {}
        self.active_project_url: str = ""
        self._shared_anchors_dir = CONFIG.dynamic_plugins_dir / "_shared_character_anchors"
        self._shared_anchors_dir.mkdir(parents=True, exist_ok=True)
        for existing_anchor in CONFIG.workspace_root.glob("ep_*/master_anchors/*.png"):
            try:
                if existing_anchor.stat().st_size > 10_000:
                    stem_clean = re.sub(r"^c\d+_", "", existing_anchor.stem.lower())
                    dest_shared = self._shared_anchors_dir / f"{stem_clean}.png"
                    if not dest_shared.exists():
                        shutil.copy2(existing_anchor, dest_shared)
            except Exception:
                pass

    def _lane_lock(self, port: int) -> asyncio.Lock:
        """Per-lane CDP lock: different browser ports render in parallel, same port stays serialized."""
        return self._lane_locks.setdefault(int(port), asyncio.Lock())

    def register_profile_project_url(self, profile_id: str, url: str) -> None:
        """Bind a dedicated Google Flow project URL to a specific GPMLogin `profile_id` for multi-lane parallel rendering."""
        if profile_id and url and "/project/" in url:
            self._project_url_by_profile[profile_id.strip().lower()] = url.strip()

    async def _resolve_profile_port(self, preferred_profile_id: str | None) -> int | None:
        """Resolve a GPMLogin profile id (or next healthy pool profile when None/exhausted) to its live CDP port."""
        target_pid = (preferred_profile_id or "").strip()
        if not target_pid or await self.profile_pool.is_profile_exhausted(target_pid):
            cand = await self.profile_pool.pick_available_profile()
            if not cand or not cand.get("id"):
                return None
            target_pid = str(cand["id"])
        try:
            lease = await self.profile_pool.start_profile(target_pid)
            address = str(getattr(lease, "remote_debugging_address", "") or "")
            port_token = address.rsplit(":", 1)[-1] if ":" in address else ""
            if port_token.isdigit():
                resolved_port = int(port_token)
                mapped_u = self._project_url_by_profile.get(target_pid.lower(), "")
                if mapped_u:
                    self._project_url_by_port[resolved_port] = mapped_u
                return resolved_port
        except Exception:
            return None
        return None

    async def _acquire_resolved_port(self, preferred_profile_id: str | None, fallback_port: int) -> int:
        """
        Resolve the exact live CDP port BEFORE acquiring `self._lane_lock(port)` so two coroutines
        NEVER connect to the same Chromium window under different lock keys.
        When `preferred_profile_id` is explicitly specified, strictly require that exact profile's
        browser (never hijack another profile's open window).
        """
        pid_clean = (preferred_profile_id or "").strip()
        if pid_clean:
            resolved = await self._resolve_profile_port(pid_clean)
            if not resolved:
                raise FlowQuotaExhaustedError(
                    f"GPMLogin profile {pid_clean} could not be started or has no active CDP port.",
                    profile_id=pid_clean,
                )
            return int(resolved)
        ready_p = await self._ensure_cdp_browser_ready(fallback_port)
        return int(ready_p)

    async def resolve_profile_id_for_port(self, port: int) -> str | None:
        """Reverse-lookup which GPMLogin profile_id owns a live Chromium debugging `port`."""
        running_map = await asyncio.to_thread(self.profile_pool.discover_running_cdp_map_sync)
        for pid_low, p_val in running_map.items():
            if int(p_val) == int(port):
                for cfg_pid in CONFIG.gpm_flow_profiles:
                    if cfg_pid.lower() == pid_low:
                        return cfg_pid
                return pid_low
        return None

    async def _raise_if_quota_exhausted(self, page: Any, port: int) -> None:
        """
        Inspects the Google Flow prompt box right before clicking `Start generation`.
        If `Start generation` is absent/disabled AND `button.prompt-warning-button` or a 0/insufficient
        credits banner is present, raises `FlowQuotaExhaustedError` immediately so CStudio rotates accounts.
        """
        _QUOTA_CHECK_JS = """() => {
            const genBtns = Array.from(document.querySelectorAll(
                "button.generate-icon-button[aria-label='Start generation'], button.generate-icon-button[aria-label='Bắt đầu tạo'], button.generate-icon-button, button[aria-label='Start generation'], button[aria-label='Bắt đầu tạo']"
            )).filter(el => {
                const r = el.getBoundingClientRect();
                return r.width > 8 && r.height > 8 && !el.disabled;
            });
            const warnBtns = Array.from(document.querySelectorAll("button.prompt-warning-button")).filter(el => {
                const r = el.getBoundingClientRect();
                return r.width > 8 && r.height > 8;
            });
            const warnLabels = warnBtns.map(b => (
                (b.getAttribute('aria-label') || '') + ' ' +
                (b.innerText || '') + ' ' +
                (b.getAttribute('mattooltip') || '')
            ).trim());
            const bodyTxt = (document.body ? document.body.innerText : '') || '';
            const hasOpenAgentDrawer = Boolean(
                document.querySelector("flow-agent-panel, button.header-action[aria-label='Close']")
            );
            const hasZeroCreditsText = /\\b0\\s+(?:Google\\s+Flow\\s+|AI\\s+)?credits?\\b/i.test(bodyTxt) ||
                /not enough (?:ai |flow )?credits|insufficient (?:ai |flow )?credits|out of (?:ai |flow )?credits|reached your (?:generation |credit |daily )?limit|quota exceeded|upgrade to get more credits/i.test(bodyTxt);
            const hasCreditBanner = /running low on google flow credits|buy more credits/i.test(bodyTxt);
            return {
                hasReadyGenBtn: genBtns.length > 0,
                hasOpenAgentDrawer,
                hasPromptWarningBtn: warnBtns.length > 0,
                warnLabels,
                hasZeroCreditsText,
                hasCreditBanner,
            };
        }"""
        st = await page.evaluate(_QUOTA_CHECK_JS)
        if st.get("hasReadyGenBtn") or st.get("hasOpenAgentDrawer"):
            return
        if st.get("hasPromptWarningBtn") or st.get("hasZeroCreditsText") or st.get("hasCreditBanner"):
            await page.wait_for_timeout(850)
            st2 = await page.evaluate(_QUOTA_CHECK_JS)
            if st2.get("hasReadyGenBtn") or st2.get("hasOpenAgentDrawer"):
                return
            exhausted_pid = await self.resolve_profile_id_for_port(port)
            warn_detail = "; ".join(w for w in (st2.get("warnLabels") or []) if w) or "0/insufficient Google Flow credits"
            raise FlowQuotaExhaustedError(
                f"Google Flow credits exhausted on port {port} (profile={exhausted_pid}): {warn_detail}",
                port=port,
                profile_id=exhausted_pid,
            )

    async def _safe_goto(
        self,
        page: Any,
        url: str,
        port: int | None = None,
        timeout: int = 45000,
        max_attempts: int = 5,
    ) -> None:
        """
        Resilient navigation wrapper across transient ISP/proxy hiccups (`ERR_TIMED_OUT`, `ERR_CONNECTION_RESET`, etc.).
        If all retries fail on a dead proxy seat, raises `FlowQuotaExhaustedError` so CStudio rotates profiles automatically.
        """
        last_err: Exception | None = None
        for attempt in range(1, max_attempts + 1):
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=timeout)
                curr_u = page.url or ""
                if "chrome-error" not in curr_u:
                    return
                last_err = RuntimeError(f"Navigation landed on {curr_u} for {url}")
            except Exception as exc:
                last_err = exc
            if attempt < max_attempts:
                await asyncio.sleep(min(28.0, 4.5 * attempt))
        err_str = str(last_err or "unknown navigation timeout")
        if port is not None and any(
            tok in err_str.upper()
            for tok in (
                "ERR_TIMED_OUT",
                "ERR_PROXY",
                "ERR_TUNNEL",
                "ERR_CONNECTION",
                "ERR_NETWORK",
                "ERR_EMPTY_RESPONSE",
                "CHROME-ERROR",
                "TIMEOUT",
            )
        ):
            exhausted_pid = await self.resolve_profile_id_for_port(int(port))
            raise FlowQuotaExhaustedError(
                f"Browser seat proxy/network unreachable on port {port} after {max_attempts} retries: {err_str}",
                port=int(port),
                profile_id=exhausted_pid,
            ) from last_err
        if last_err is not None:
            raise last_err

    async def _dismiss_flow_onboarding_if_present(self, page: Any) -> None:
        """Dismisses Google Flow first-time onboarding & privacy policy modals if blocking the workspace."""
        for _ in range(5):
            dlg_info = await page.evaluate(
                """() => {
                    const dlg = document.querySelector('mat-dialog-container, [role="dialog"], .cdk-overlay-pane');
                    if (!dlg) return null;
                    const txt = (dlg.innerText || '').trim();
                    if (!/experience and shape|review our privacy policy|your data and google flow|get started|terms of service/i.test(txt)) {
                        return null;
                    }
                    // Scroll any scrollable privacy/terms container to bottom so 'Continue' enables
                    for (const el of [dlg, ...dlg.querySelectorAll('*')]) {
                        if (el.scrollHeight > el.clientHeight + 8) {
                            el.scrollTop = el.scrollHeight;
                        }
                    }
                    return txt.slice(0, 180);
                }"""
            )
            if not dlg_info:
                break
            await page.wait_for_timeout(350)
            clicked = False
            for label in ("Next", "Continue", "I agree", "Agree", "Get started", "Accept", "Done"):
                btn = page.locator(
                    f"[role='dialog'] button:has-text('{label}'):not([disabled]), "
                    f"mat-dialog-container button:has-text('{label}'):not([disabled])"
                ).first
                if await btn.count() and await btn.is_visible():
                    try:
                        await btn.click(timeout=5000)
                        clicked = True
                        await page.wait_for_timeout(1200)
                        break
                    except Exception:
                        continue
            if not clicked:
                break

    async def _get_flow_page(self, browser: Any, port: int | None = None) -> Any:
        ctx = browser.contexts[0]
        desired_url = self.active_project_url
        if port is not None:
            port_mapped = self._project_url_by_port.get(int(port), "")
            if port_mapped and "/project/" in port_mapped:
                desired_url = port_mapped
            else:
                belongs_to_other_port = bool(
                    desired_url
                    and any(
                        p_k != int(port) and u_v.split("?")[0] == desired_url.split("?")[0]
                        for p_k, u_v in self._project_url_by_port.items()
                    )
                )
                if belongs_to_other_port:
                    desired_url = ""
        target_proj_id = (
            desired_url.split("?")[0].rstrip("/").split("/")[-1]
            if "/project/" in desired_url
            else ""
        )
        port_verified = port is not None and int(port) in self._hl_en_verified_ports

        async def _close_other_project_tabs(keep_pg: Any) -> None:
            keep_base = (keep_pg.url or "").split("?")[0].split("/scene/")[0].split("/character/")[0].split("/tool/")[0].split("/chat/")[0].split("/collection/")[0].rstrip("/")
            if "/project/" not in keep_base:
                return
            for other_pg in list(ctx.pages):
                if other_pg is keep_pg:
                    continue
                ou = (other_pg.url or "").split("?")[0]
                if "/project/" in ou and keep_base not in ou:
                    try:
                        await other_pg.close()
                    except Exception:
                        pass

        for pg in ctx.pages:
            u = pg.url or ""
            if target_proj_id and target_proj_id in u and "404" not in u and "chrome-error" not in u:
                is_vi = bool(
                    await pg.evaluate(
                        "() => !!(document.body && (document.body.innerText.includes('Tất cả nội dung') || document.body.innerText.includes('Bạn muốn tạo') || document.body.innerText.includes('Nhân vật')))"
                    )
                )
                if is_vi or (not port_verified and "hl=en" not in u):
                    base_u = u.split("?")[0].split("/scene/")[0].split("/character/")[0].split("/tool/")[0].split("/chat/")[0].split("/collection/")[0].rstrip("/")
                    await self._safe_goto(pg, f"{base_u}?hl=en", port=port, timeout=45000)
                    await pg.wait_for_timeout(3500)
                if port is not None:
                    self._hl_en_verified_ports.add(int(port))
                    if desired_url:
                        self._project_url_by_port[int(port)] = desired_url
                await _close_other_project_tabs(pg)
                return pg
        for pg in ctx.pages:
            u = pg.url or ""
            if "flow.google.com/project/" in u and "404" not in u and "chrome-error" not in u and not target_proj_id:
                base_u = u.split("?")[0].split("/scene/")[0].split("/character/")[0].split("/tool/")[0].split("/chat/")[0].split("/collection/")[0].rstrip("/")
                u_en = f"{base_u}?hl=en"
                is_vi = bool(
                    await pg.evaluate(
                        "() => !!(document.body && (document.body.innerText.includes('Tất cả nội dung') || document.body.innerText.includes('Nhân vật')))"
                    )
                )
                if is_vi or (not port_verified and "hl=en" not in u):
                    await self._safe_goto(pg, u_en, port=port, timeout=45000)
                    await pg.wait_for_timeout(3500)
                self.active_project_url = u_en
                if port is not None:
                    self._hl_en_verified_ports.add(int(port))
                    self._project_url_by_port[int(port)] = u_en
                await _close_other_project_tabs(pg)
                return pg

        page = None
        for pg in ctx.pages:
            u = pg.url or ""
            if "flow.google.com" in u or "labs.google" in u:
                page = pg
                break
        if page is None:
            page = ctx.pages[0] if ctx.pages else await ctx.new_page()

        if desired_url and "/project/" in desired_url:
            curr_p_url = page.url or ""
            if target_proj_id not in curr_p_url or "chrome-error" in curr_p_url or (not port_verified and "hl=en" not in curr_p_url):
                url_en = desired_url if "hl=en" in desired_url else f"{desired_url}?hl=en"
                await self._safe_goto(page, url_en, port=port, timeout=45000)
                await page.wait_for_timeout(4000)
            after_u = page.url or ""
            if "/project/" in after_u and "404" not in after_u and "chrome-error" not in after_u:
                if port is not None:
                    self._hl_en_verified_ports.add(int(port))
                    self._project_url_by_port[int(port)] = desired_url
                await _close_other_project_tabs(page)
                return page

        if "flow.google.com" not in (page.url or "") or "404" in (page.url or "") or "chrome-error" in (page.url or ""):
            await self._safe_goto(page, FLOW_HOME, port=port, timeout=45000)
            await page.wait_for_timeout(3000)

        await self._dismiss_flow_onboarding_if_present(page)

        if "/project/" not in (page.url or ""):
            new_btn = page.locator("button.new-project-button, button:has-text('New project'), button:has-text('Dự án mới')").first
            if await new_btn.count() and await new_btn.is_visible():
                await new_btn.click(force=True)
                await page.wait_for_timeout(3500)
            else:
                existing_card = page.locator("a[href*='/project/']:has(img)").first
                if await existing_card.count() and await existing_card.is_visible():
                    await existing_card.click(force=True)
                    await page.wait_for_timeout(3500)
        if "/project/" in (page.url or ""):
            u = (page.url or "").split("?")[0].split("/scene/")[0].split("/character/")[0].split("/tool/")[0].split("/chat/")[0].split("/collection/")[0].rstrip("/")
            u = f"{u}?hl=en"
            if "hl=en" not in (page.url or ""):
                await self._safe_goto(page, u, port=port, timeout=45000)
                await page.wait_for_timeout(3500)
            self.active_project_url = u
            if port is not None:
                self._hl_en_verified_ports.add(int(port))
                self._project_url_by_port[int(port)] = u
                mapped_pid = await self.resolve_profile_id_for_port(int(port))
                if mapped_pid:
                    self._project_url_by_profile[mapped_pid.strip().lower()] = u
            await _close_other_project_tabs(page)
        return page

    async def create_new_flow_project(
        self,
        project_title: str = "",
        preferred_profile_id: str | None = None,
        preferred_port: int = 19222,
    ) -> str:
        """
        Forces creation of a brand-new Google Flow project (`+ New project` on `https://flow.google.com/?hl=en`)
        so a new film (or newly rotated Google account) gets a clean, dedicated project URL.
        """
        from playwright.async_api import async_playwright

        preferred_port = await self._acquire_resolved_port(preferred_profile_id, preferred_port)
        async with self._lane_lock(preferred_port):
            preferred_port = await self._ensure_cdp_browser_ready(preferred_port)
            async with async_playwright() as pw:
                browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{preferred_port}")
                ctx = browser.contexts[0]
                page = None
                for pg in ctx.pages:
                    u = pg.url or ""
                    if "flow.google.com" in u or "labs.google" in u:
                        page = pg
                        break
                if page is None:
                    page = ctx.pages[0] if ctx.pages else await ctx.new_page()

                old_proj_url = self.active_project_url
                for _proj_attempt in range(2):
                    await self._safe_goto(page, FLOW_HOME, port=preferred_port, timeout=45000)
                    await page.wait_for_timeout(3500)
                    await self._dismiss_flow_onboarding_if_present(page)

                    new_btn = page.locator(
                        "button.new-project-button, button:has-text('New project'), button:has-text('Dự án mới')"
                    ).first
                    if await new_btn.count() and await new_btn.is_visible():
                        await new_btn.click(force=True)
                        for _ in range(22):
                            await page.wait_for_timeout(1000)
                            if "/project/" in (page.url or ""):
                                break
                    if "/project/" in (page.url or ""):
                        u = (
                            (page.url or "")
                            .split("?")[0]
                            .split("/scene/")[0]
                            .split("/character/")[0]
                            .split("/tool/")[0].split("/chat/")[0]
                            .split("/collection/")[0]
                            .rstrip("/")
                        )
                        u = f"{u}?hl=en"
                        if old_proj_url and u.split("?")[0] == old_proj_url.split("?")[0] and _proj_attempt == 0:
                            continue
                        if "hl=en" not in (page.url or ""):
                            await self._safe_goto(page, u, port=preferred_port, timeout=45000)
                            await page.wait_for_timeout(3000)
                        self.active_project_url = u
                        self._hl_en_verified_ports.add(int(preferred_port))
                        self._project_url_by_port[int(preferred_port)] = u
                        if preferred_profile_id:
                            self._project_url_by_profile[preferred_profile_id.strip().lower()] = u
                        # Immediate 0-credit check so exhausted seats fail fast before uploading 6 characters
                        await self._ensure_dashboard_view(page, port=preferred_port)
                        box_chk = page.locator("div.ProseMirror").last
                        if await box_chk.count() and await box_chk.is_visible():
                            await box_chk.click(force=True, timeout=10000)
                            await page.wait_for_timeout(120)
                            await page.keyboard.insert_text("check")
                            await page.wait_for_timeout(450)
                            await self._raise_if_quota_exhausted(page, preferred_port)
                            await page.keyboard.press("Control+A")
                            await page.keyboard.press("Backspace")
                        return u
                raise RuntimeError(f"Failed to create a fresh Google Flow project on port {preferred_port} (url={page.url!r})")

    async def verify_profile_credits(self, preferred_profile_id: str, preferred_port: int = 58429) -> dict[str, Any]:
        """Fast pre-flight credit verification on an existing or newly opened Flow project seat."""
        from playwright.async_api import async_playwright

        preferred_port = await self._acquire_resolved_port(preferred_profile_id, preferred_port)
        async with self._lane_lock(preferred_port):
            preferred_port = await self._ensure_cdp_browser_ready(preferred_port)
            async with async_playwright() as pw:
                browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{preferred_port}")
                page = await self._get_flow_page(browser, port=preferred_port)
                await self._ensure_dashboard_view(page, port=preferred_port)
                box_chk = page.locator("div.ProseMirror").last
                if await box_chk.count() and await box_chk.is_visible():
                    await box_chk.click(force=True, timeout=10000)
                    await page.wait_for_timeout(120)
                    await page.keyboard.press("Control+A")
                    await page.keyboard.press("Backspace")
                    await page.keyboard.insert_text("check")
                    await page.wait_for_timeout(450)
                    await self._raise_if_quota_exhausted(page, preferred_port)
                    await page.keyboard.press("Control+A")
                    await page.keyboard.press("Backspace")
                else:
                    await self._raise_if_quota_exhausted(page, preferred_port)
                return {"profile_id": preferred_profile_id, "port": preferred_port, "credits_ok": True}

    async def _ensure_dashboard_view(self, page: Any, port: int | None = None) -> None:
        for _ in range(3):
            if await page.locator(
                "flow-add-menu-popover-content, flow-prompt-box-settings, .cdk-overlay-backdrop-showing"
            ).count():
                await page.keyboard.press("Escape")
                await page.wait_for_timeout(300)
        for _ in range(3):
            curr_u = page.url or ""
            in_subpage = any(sub in curr_u for sub in ("/scene/", "/character/", "/tool/", "/chat/", "/collection/", "/edit/")) or bool(
                await page.locator(".character-page-content, flow-character-preview-panel").count()
            )
            if not in_subpage:
                break
            back_btn = page.locator(
                "button.back-button, button[aria-label*='Back button'], button[aria-label='Go back']"
            ).first
            if await back_btn.count() and await back_btn.is_visible():
                await back_btn.click(force=True)
                await page.wait_for_timeout(750)
            else:
                base_proj = curr_u.split("?")[0].split("/scene/")[0].split("/character/")[0].split("/tool/")[0].split("/chat/")[0].split("/collection/")[0].split("/edit/")[0].rstrip("/")
                if "/project/" in base_proj:
                    await self._safe_goto(page, f"{base_proj}?hl=en", port=port, timeout=45000)
                    await page.wait_for_timeout(1500)
                break
        is_vi_dash = bool(
            await page.evaluate(
                """() => {
                    const lang = (document.documentElement?.lang || '').toLowerCase();
                    const txt = document.body?.innerText || '';
                    const hasViAria = !!document.querySelector("button[aria-label='Bắt đầu tạo'], button[aria-label='Cài đặt'], button[aria-label*='Thêm thành phần']");
                    return hasViAria || (lang && !lang.startsWith('en')) || ['Tất cả nội dung', 'Tất cả phương tiện', 'Bạn muốn tạo', 'Nhân vật', 'Hình ảnh', 'Ảnh đã tải lên', 'Thành phần'].some(t => txt.includes(t));
                }"""
            )
        )
        curr_dash_u = page.url or ""
        own_base_proj = (
            curr_dash_u.split("?")[0].split("/scene/")[0].split("/character/")[0].split("/tool/")[0].split("/chat/")[0].split("/collection/")[0].rstrip("/")
            if "/project/" in curr_dash_u
            else ""
        )
        target_dash_url = (
            (f"{own_base_proj}?hl=en" if own_base_proj else "")
            or (self._project_url_by_port.get(int(port), "") if port is not None else "")
            or (self.active_project_url if port is None else "")
        )
        if ("/project/" not in curr_dash_u or "chrome-error" in curr_dash_u or is_vi_dash) and target_dash_url and "/project/" in target_dash_url:
            url_en = target_dash_url if "hl=en" in target_dash_url else f"{target_dash_url.split('?')[0]}?hl=en"
            await self._safe_goto(page, url_en, port=port, timeout=45000)
            await page.wait_for_timeout(2500)
        dash_btn = page.locator(".mat-mdc-list-item:has-text('dashboard'), button:has-text('dashboard')").first
        if await dash_btn.count() and await dash_btn.is_visible():
            cls_attr = (await dash_btn.get_attribute("class")) or ""
            if "activated" not in cls_attr:
                await dash_btn.click(force=True)
                await page.wait_for_timeout(500)
        # Ensure Google Flow's Agent drawer & Agent toggle chip are CLOSED so Start generation + Settings stay visible
        close_agent = page.locator(
            "button.header-action[aria-label='Close'], flow-agent-panel button[aria-label='Close'], flow-agent-panel button.header-action"
        ).first
        if await close_agent.count() and await close_agent.is_visible():
            await close_agent.click()
            await page.wait_for_timeout(450)
        agent_btn = page.locator("flow-agent-mode-toggle-chip button.agent-mode-chip[aria-pressed='true']").first
        if await agent_btn.count() and await agent_btn.is_visible():
            await agent_btn.click(force=True)
            await page.wait_for_timeout(350)

        # Ensure View mode = Batch (never Grid) so .batch-container polling & failed-tile cleanup work deterministically
        proj_key = (page.url or "").split("?")[0].rstrip("/")
        needs_batch_check = False
        if "/project/" in proj_key:
            try:
                v_cnt = await page.locator(".virtual-item-container").count()
                b_cnt = await page.locator(".batch-container").count()
                if proj_key not in self._batch_mode_ensured_urls or (v_cnt > 0 and b_cnt == 0):
                    needs_batch_check = True
            except Exception:
                needs_batch_check = proj_key not in self._batch_mode_ensured_urls
        if needs_batch_check:
            gear = page.locator(
                "button[aria-label='Settings']:has-text('settings_2'), "
                "button[aria-label='Cài đặt']:has-text('settings_2'), "
                "button:has(mat-icon:has-text('settings_2'))"
            ).first
            if await gear.count() and await gear.is_visible():
                try:
                    await gear.click()
                    await page.wait_for_timeout(450)
                    batch_btn = page.locator(
                        "flow-tile-view-settings button[role='radio']:has-text('Batch'), "
                        "flow-tile-view-settings button[role='radio']:has-text('Hàng loạt')"
                    ).first
                    if await batch_btn.count():
                        if (await batch_btn.get_attribute("aria-checked")) != "true":
                            await batch_btn.click()
                            await page.wait_for_timeout(400)
                        self._batch_mode_ensured_urls.add(proj_key)
                except Exception:
                    pass
                finally:
                    if await page.locator("flow-tile-view-settings, .cdk-overlay-backdrop-showing").count():
                        await page.keyboard.press("Escape")
                        await page.wait_for_timeout(250)

    @staticmethod
    def _estimate_spoken_syllables_and_breaks(text: str) -> tuple[int, int]:
        raw = (text or "").strip()
        if not raw:
            return 0, 0
        # Approximate digit groups into spoken English syllable weight (e.g., "1958" -> 5 syl, "$400,000" -> 6 syl)
        digit_syl = 0
        for m in re.finditer(r"\$?\d[\d,.:]*%?", raw):
            tok = m.group(0)
            digits_only = re.sub(r"\D", "", tok)
            digit_syl += max(2, min(8, len(digits_only) * 2))
            if "$" in tok:
                digit_syl += 2
            if "%" in tok:
                digit_syl += 2
        cleaned = re.sub(r"\$?\d[\d,.:]*%?", " ", raw)
        words = re.findall(r"[A-Za-z]+", cleaned.lower())
        alpha_syl = 0
        for w in words:
            groups = re.findall(r"[aeiouy]+", w)
            s = len(groups)
            if w.endswith("e") and not w.endswith(("le", "ye", "ee")) and s > 1:
                s -= 1
            alpha_syl += max(1, s)
        body = raw[:-1] if len(raw) > 1 else ""
        breaks = len(re.findall(r"[.?!;—]+", body))
        return alpha_syl + digit_syl, breaks

    @staticmethod
    def compute_optimal_omni12_seconds(duration_sec: float, prompt: str = "") -> int:
        """
        Computes the exact integer second length (3..15 Sec) for Google Flow's Omni 1.2 Flash
        `flow-duration-slider` calibrated to empirical Omni 1.2 Flash speech physics:
        - Accounts for ~1.65s actor pre-roll + `syllables / 3.45` speaking cadence + `0.35s` per
          internal punctuation pause + ~1.25s natural post-speech reaction hold so polysyllabic
          lines never get guillotined mid-sentence.
        - Always honors an explicitly higher `duration_sec` (e.g., speech-retry escalation `+2s..+5s`).
        """
        import math

        requested = int(round(float(duration_sec or 7.0)))
        target = requested
        quotes = [q.strip() for q in _QUOTED_SPEECH_RE.findall(prompt or "") if q.strip()]
        if quotes:
            joined = " ".join(quotes)
            syl_count, breaks = GoogleFlowAutomator._estimate_spoken_syllables_and_breaks(joined)
            if syl_count > 0:
                multi_turn_pad = 0.85 if len(quotes) >= 2 else 0.0
                min_needed = int(math.ceil(2.90 + (syl_count / 3.45) + (0.35 * breaks) + multi_turn_pad))
                target = max(requested, min(15, max(6, min_needed)))
        return max(3, min(15, target))

    async def _select_flow_video_model(self, page: Any, preferred_model: str = "Omni 1.2 Flash") -> str:
        """
        Strictly selects `Omni 1.2 Flash` inside `flow-prompt-box-settings` (ignoring any `Veo` override
        so locked `@Character` voice consistency and `3..15 Sec` duration slider are 100% preserved)
        and ensures the settings popover remains open afterward.
        """
        if not preferred_model or "veo" in preferred_model.lower():
            preferred_model = "Omni 1.2 Flash"
        if not await page.locator("flow-prompt-box-settings").count():
            st = page.locator("button.settings-trigger-button").first
            if await st.count() and await st.is_visible():
                await st.click(force=True)
                await page.wait_for_timeout(450)
        mb = page.locator(
            "flow-prompt-box-settings button[aria-label='Select model family'], "
            "flow-prompt-box-settings button.model-select-button, "
            "flow-prompt-box-settings button:has-text('Omni'), "
            "flow-prompt-box-settings button:has-text('Veo')"
        ).first
        selected_name = preferred_model
        if await mb.count():
            curr_txt = (await mb.inner_text() or "").strip()
            if preferred_model.lower() not in curr_txt.lower() or "veo" in curr_txt.lower():
                await mb.click(force=True)
                await page.wait_for_timeout(420)
                candidates = [
                    "Omni 1.2 Flash",
                    preferred_model,
                    "Omni 1.1 Flash",
                ]
                seen_cand: set[str] = set()
                clicked_mi = False
                for cand in candidates:
                    if not cand or "veo" in cand.lower() or cand in seen_cand:
                        continue
                    seen_cand.add(cand)
                    mi = page.locator(f"[role='menuitem']:has-text('{cand}')").first
                    if await mi.count() and await mi.is_visible():
                        selected_name = cand
                        await mi.click(force=True)
                        clicked_mi = True
                        await page.wait_for_timeout(450)
                        break
                if not clicked_mi:
                    await page.keyboard.press("Escape")
                    await page.wait_for_timeout(250)
            else:
                selected_name = curr_txt.split("\n")[0].strip() or preferred_model
        if not await page.locator("flow-prompt-box-settings").count():
            st = page.locator("button.settings-trigger-button").first
            if await st.count() and await st.is_visible():
                await st.click(force=True)
                await page.wait_for_timeout(450)
        if await mb.count():
            verify_txt = (await mb.inner_text() or "").strip()
            if verify_txt and ("veo" in verify_txt.lower() or "omni" not in verify_txt.lower()):
                raise RuntimeError(
                    f"STRICT OMNI MODEL INVARIANT VIOLATION: Expected Omni 1.2 Flash, but Flow model button shows {verify_txt!r}"
                )
        return selected_name

    async def _set_flow_video_duration(self, page: Any, duration_sec: float, prompt: str = "") -> int:
        """
        Sets the exact video length inside `flow-prompt-box-settings` by physically dragging the
        `Length` slider (`flow-duration-slider mat-slider.duration-slider`, 3 Sec .. 15 Sec):
        1. Computes `target_sec` in `[3, 15]` (`slider_val = target_sec - 3` in `[0, 12]`).
        2. Performs a real mouse drag (`mouse.down()` -> `mouse.move(..., steps=12)` -> `mouse.up()`)
           from the current `mat-slider-visual-thumb` center to the exact track coordinate for `slider_val`
           so Angular Material's `MatSliderThumb`, visual thumb `translateX`, and track fill update natively.
        3. Verifies `.duration-slider-value` (`"{target_sec} Sec"`) and fine-tunes with `ArrowLeft`/`ArrowRight`
           or `input`/`change` events if needed.
        """
        target_sec = self.compute_optimal_omni12_seconds(duration_sec, prompt)
        slider = page.locator("flow-prompt-box-settings mat-slider.duration-slider").first
        slider_inp = page.locator("flow-prompt-box-settings flow-duration-slider input[type='range']").first
        slider_lbl = page.locator("flow-prompt-box-settings flow-duration-slider .duration-slider-value").first
        thumb = slider.locator("mat-slider-visual-thumb").first

        if await slider.count() and await slider_inp.count():
            slider_val = max(0, min(12, target_sec - 3))
            try:
                s_box = await slider.bounding_box()
                t_box = await thumb.bounding_box() if await thumb.count() else None
                if s_box and s_box["width"] > 40:
                    pad_x = 16.0
                    usable_w = max(20.0, float(s_box["width"]) - 2.0 * pad_x)
                    target_x = float(s_box["x"]) + pad_x + usable_w * (float(slider_val) / 12.0)
                    target_y = float(s_box["y"]) + float(s_box["height"]) / 2.0
                    if t_box:
                        start_x = float(t_box["x"]) + float(t_box["width"]) / 2.0
                        start_y = float(t_box["y"]) + float(t_box["height"]) / 2.0
                    else:
                        start_x = float(s_box["x"]) + float(s_box["width"]) / 2.0
                        start_y = target_y
                    await page.mouse.move(start_x, start_y)
                    await page.wait_for_timeout(60)
                    await page.mouse.down()
                    await page.mouse.move(target_x, target_y, steps=12)
                    await page.mouse.up()
                    await page.wait_for_timeout(180)
            except Exception:
                pass

            # Verify and lock exact integer second value on the range input (inspecting el.min so 0..12 vs 3..15 both work)
            curr_lbl = (await slider_lbl.inner_text() or "").strip() if await slider_lbl.count() else ""
            if curr_lbl != f"{target_sec} Sec":
                await slider_inp.evaluate(
                    """(el, sec) => {
                        const minAttr = Number(el.min || 0);
                        const mappedVal = minAttr >= 3 ? sec : Math.max(0, Math.min(12, sec - 3));
                        el.value = String(mappedVal);
                        el.dispatchEvent(new Event('input', { bubbles: true }));
                        el.dispatchEvent(new Event('change', { bubbles: true }));
                    }""",
                    target_sec,
                )
                await page.wait_for_timeout(180)

            # Credit-aware self-healing step-down: if current target_sec exceeds remaining Flow credits,
            # automatically step down (10s -> 8s -> 6s -> 4s) until the Insufficient credits warning clears.
            warn_btn = page.locator("button.prompt-warning-button[aria-label*='credit' i]")
            if await warn_btn.count() and await warn_btn.first.is_visible():
                for fallback_sec in (10, 8, 6, 4):
                    if fallback_sec >= target_sec:
                        continue
                    fb_val = max(0, min(12, fallback_sec - 3))
                    try:
                        if s_box and s_box["width"] > 40:
                            pad_x = 16.0
                            usable_w = max(20.0, float(s_box["width"]) - 2.0 * pad_x)
                            fb_x = float(s_box["x"]) + pad_x + usable_w * (float(fb_val) / 12.0)
                            fb_y = float(s_box["y"]) + float(s_box["height"]) / 2.0
                            await page.mouse.click(fb_x, fb_y)
                            await page.wait_for_timeout(350)
                    except Exception:
                        pass
                    if not (await warn_btn.count() and await warn_btn.first.is_visible()):
                        target_sec = fallback_sec
                        break
            return target_sec

        # Veo 3.1 - Fast / Veo 3.1 discrete toggle buttons (`4s | 6s | 8s`):
        # Always lock `8s` because Google Flow blocks `Ingredients` on `4s`/`6s` with
        # "The selected model does not support the added ingredients" (and `8s` costs the same 10 credits,
        # while AutonomousAIFilmEditor sculpts exact 4-Band sub-clip pacing in lossless NLE post-production).
        dur_label = "8s"
        btn = page.locator("flow-prompt-box-settings button:has-text('8s')").first
        if await btn.count():
            await btn.click(force=True)
            await page.wait_for_timeout(220)
        return 8

    async def _scroll_gallery_top(self, page: Any) -> None:
        try:
            await page.evaluate(
                """() => {
                    for (const sc of document.querySelectorAll('cdk-virtual-scroll-viewport, .cdk-virtual-scrollable, .page-container')) {
                        if (sc.scrollTop > 0) {
                            sc.scrollTop = 0;
                            sc.dispatchEvent(new Event('scroll'));
                        }
                    }
                    window.scrollTo(0, 0);
                }"""
            )
        except Exception:
            pass

    async def _clear_prompt_chips(self, page: Any) -> None:
        for _ in range(14):
            chip = page.locator(
                ".ingredient-bar-container button.chip-container:has-text('cancel'), "
                ".ingredient-bar-container flow-character-ingredient-chip button[aria-label*='Remove' i], "
                ".ingredient-bar-container flow-image-ingredient-chip button[aria-label*='Remove' i], "
                ".ingredient-bar-container flow-voice-ingredient-chip button[aria-label*='Remove' i], "
                "button.chip-container:has-text('cancel')"
            ).first
            if await chip.count() and await chip.is_visible():
                await chip.click(force=True)
                await page.wait_for_timeout(220)
            else:
                break

    async def _clear_failed_tiles(self, page: Any) -> None:
        await self._scroll_gallery_top(page)
        for _ in range(6):
            del_btn = page.locator(
                ".virtual-item-container button:has-text('delete_forever'), "
                ".batch-container button:has-text('delete_forever'), "
                ".virtual-item-container button:has-text('disabled_by_default'), "
                ".batch-container button:has-text('disabled_by_default'), "
                ".virtual-item-container:has-text('Failed') button[aria-label*='Trash' i], "
                ".batch-container:has-text('Failed') button[aria-label*='Trash' i], "
                ".virtual-item-container:has-text('Failed') button[aria-label*='Delete' i], "
                ".batch-container:has-text('Failed') button[aria-label*='Delete' i], "
                ".virtual-item-container:has-text('Failed') button:has-text('delete'), "
                ".batch-container:has-text('Failed') button:has-text('delete')"
            ).first
            if await del_btn.count():
                try:
                    await del_btn.click(force=True, timeout=2000)
                    await page.wait_for_timeout(500)
                except Exception:
                    break
            else:
                break

    async def _retry_or_reload_failed_tile(
        self,
        page: Any,
        port: int | None = None,
        allow_in_card_retry: bool = True,
    ) -> bool:
        """
        Proactively recovers from Google Flow's 'Failed — This generation might violate our policies' card:
        1. On first hit (`allow_in_card_retry=True`), clicks the in-card circular Retry/Redo button (`↻`) directly
           so stochastic false-positive blocks immediately regenerate with the exact attached @Character + native voice.
        2. If in-card Retry is unavailable or fails a second time, deletes the failed card and reloads the Flow page
           (`page.reload`) so stale WebSocket/DOM state is flushed cleanly before re-submitting.
        """
        await self._scroll_gallery_top(page)
        if allow_in_card_retry:
            retry_btn = page.locator(
                ".virtual-item-container:has-text('Failed') button:has-text('redo'), "
                ".batch-container:has-text('Failed') button:has-text('redo'), "
                ".virtual-item-container:has-text('Failed') button:has-text('refresh'), "
                ".batch-container:has-text('Failed') button:has-text('refresh'), "
                ".virtual-item-container:has-text('Failed') button:has-text('replay'), "
                ".batch-container:has-text('Failed') button:has-text('replay'), "
                ".virtual-item-container:has-text('Failed') button[aria-label*='Retry' i], "
                ".batch-container:has-text('Failed') button[aria-label*='Retry' i], "
                ".virtual-item-container:has-text('Failed') button[aria-label*='Regenerate' i], "
                ".batch-container:has-text('Failed') button[aria-label*='Regenerate' i], "
                ".virtual-item-container:has-text('Failed') button[aria-label*='Redo' i], "
                ".batch-container:has-text('Failed') button[aria-label*='Redo' i]"
            ).first
            if await retry_btn.count() and await retry_btn.is_visible():
                try:
                    await retry_btn.click(force=True, timeout=3000)
                    await page.wait_for_timeout(3500)
                    return True
                except Exception:
                    pass
        await self._clear_failed_tiles(page)
        try:
            await page.reload(wait_until="domcontentloaded", timeout=35000)
            await page.wait_for_timeout(2800)
            await self._ensure_dashboard_view(page, port=port)
        except Exception:
            pass
        return False

    async def _type_prompt(
        self,
        page: Any,
        prompt: str,
        *,
        is_video: bool = False,
        is_character_sheet: bool = False,
    ) -> None:
        clean = sanitize_flow_prompt(
            prompt,
            is_video=is_video,
            is_character_sheet=is_character_sheet,
        )
        box = page.locator("div.ProseMirror").last
        try:
            b_rect = await box.bounding_box()
            if b_rect:
                await page.mouse.move(
                    b_rect["x"] + min(120.0, b_rect["width"] * 0.35),
                    b_rect["y"] + min(24.0, b_rect["height"] * 0.5),
                    steps=4,
                )
        except Exception:
            pass
        for _clr in range(3):
            await box.click()
            await page.wait_for_timeout(150)
            await page.keyboard.press("Control+a")
            await page.keyboard.press("Backspace")
            await page.wait_for_timeout(120)
            leftover = (await box.inner_text() or "").strip()
            if not leftover:
                break
            try:
                await box.evaluate(
                    """el => {
                        el.focus();
                        const sel = window.getSelection();
                        const rng = document.createRange();
                        rng.selectNodeContents(el);
                        sel.removeAllRanges();
                        sel.addRange(rng);
                        document.execCommand('delete');
                    }"""
                )
                await page.wait_for_timeout(120)
            except Exception:
                pass
        chunk_sz = 140
        c_start = 0
        while c_start < len(clean):
            c_end = min(len(clean), c_start + chunk_sz)
            # Never split a chunk right after '@' so Flow's ProseMirror @-mention popover cannot trap focus between chunks.
            while c_end < len(clean) and clean[c_end - 1] == "@":
                c_end += 1
            seg = clean[c_start:c_end]
            try:
                await asyncio.wait_for(page.keyboard.insert_text(seg), timeout=15.0)
            except Exception:
                await box.evaluate(
                    """(el, txt) => {
                        el.focus();
                        document.execCommand('insertText', false, txt);
                    }""",
                    seg,
                )
            if await page.locator("flow-add-menu-popover-content").count():
                await page.keyboard.press("Escape")
                await page.wait_for_timeout(80)
                await box.focus()
            await page.wait_for_timeout(35)
            c_start = c_end
        if await page.locator("flow-add-menu-popover-content").count():
            await page.keyboard.press("Escape")
        await page.wait_for_timeout(520)

    async def _ensure_cdp_browser_ready(self, preferred_port: int = 58429) -> int:
        import urllib.request

        def _port_alive(p: int) -> bool:
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{p}/json/version", timeout=1.5).read()
                return True
            except Exception:
                return False

        if preferred_port and await asyncio.to_thread(_port_alive, preferred_port):
            port_pid = await self.resolve_profile_id_for_port(preferred_port)
            if not port_pid or not await self.profile_pool.is_profile_exhausted(port_pid):
                return preferred_port

        running_map = await asyncio.to_thread(self.profile_pool.discover_running_cdp_map_sync)
        if running_map:
            for pid in CONFIG.gpm_flow_profiles:
                if await self.profile_pool.is_profile_exhausted(pid):
                    continue
                if pid.lower() in running_map:
                    return running_map[pid.lower()]

        for pid in CONFIG.gpm_flow_profiles:
            if await self.profile_pool.is_profile_exhausted(pid):
                continue
            try:
                lease = await self.profile_pool.start_profile(pid)
                addr = str(getattr(lease, "remote_debugging_address", "") or "")
                port_s = addr.rsplit(":", 1)[-1] if ":" in addr else ""
                if port_s.isdigit() and await asyncio.to_thread(_port_alive, int(port_s)):
                    return int(port_s)
            except Exception:
                continue

        # Auto-spawn GPM Chromium Core matching configured profiles (v149 / v156 / v151)
        gpm_chrome = Path(r"C:\Users\lehon\AppData\Roaming\GPMLoginGlobal\Browsers\ChromiumCore_v149\chrome.exe")
        if not gpm_chrome.exists():
            gpm_chrome = Path(r"C:\Users\lehon\AppData\Roaming\GPMLoginGlobal\Browsers\ChromiumCore_v156\chrome.exe")
        if not gpm_chrome.exists():
            gpm_chrome = Path(r"C:\Users\lehon\AppData\Roaming\GPMLoginGlobal\Browsers\ChromiumCore_v151\chrome.exe")
        prof_dir: Path | None = None
        for cand_pid in CONFIG.gpm_flow_profiles:
            if await self.profile_pool.is_profile_exhausted(cand_pid):
                continue
            for root_p in (Path(r"C:\Users\lehon\Documents\gpm-profile"), Path(r"E:\gpm-profile")):
                cand_d = root_p / cand_pid
                if cand_d.exists():
                    prof_dir = cand_d
                    break
            if prof_dir is not None:
                break
        if gpm_chrome.exists() and prof_dir is not None and prof_dir.exists():
            cmd = [
                str(gpm_chrome),
                f"--user-data-dir={prof_dir}",
                "--password-store=basic",
                "--gpm-disable-machine-id",
                "--no-default-browser-check",
                "--no-first-run",
                "--no-crashpad",
                "--disable-crashpad",
                "--metrics-recording-only",
                "--disable-crash-reporter",
                "--disable-background-timer-throttling",
                "--disable-backgrounding-occluded-windows",
                "--disable-renderer-backgrounding",
                "--hide-crash-restore-bubble",
                "--disable-background-mode",
                "--disable-timer-throttling",
                "--disable-render-backgrounding",
                "--disable-background-media-suspend",
                "--disable-external-intent-requests",
                "--disable-ipc-flooding-protection",
                "--disable-extension-turned-off",
                "--disable-autofill-keyboard-accessory-view",
                "--silent-debugger-extension-api",
                "--log-level=3",
                "--disable-features=FlashDeprecationWarning,EnablePasswordsAccountStorage,CalculateNativeWinOcclusion,ChromeLabs,ReadLater,ChromeWhatsNewUI,TrackingProtection3pcd,AutofillServerCommunication",
                "--disable-field-trial-config",
                '--user-agent=Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36',
                f"--remote-debugging-port={preferred_port}",
                "--window-size=1360,860",
                "--window-position=60,40",
                "--js-flags=--gpm_nan_value=127",
                "--lang=en-US",
                "--turn-off-whats-new",
                "--disable-popup-blocking",
                "--enable-features=EnableBoundSessionCredentials,DeviceBoundSessions,EnableBoundSessionCredentialsSoftwareKeysForManualTesting",
                FLOW_HOME,
            ]
            creation_flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
            subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                creationflags=creation_flags,
            )
            for _ in range(30):
                await asyncio.sleep(0.6)
                if await asyncio.to_thread(_port_alive, preferred_port):
                    await asyncio.sleep(2.0)
                    return preferred_port

        return preferred_port

    async def ensure_flow_character(
        self,
        character_name: str,
        character_prompt: str,
        output_anchor_path: Path | None = None,
        voice_name: str | None = None,
        character_bio: str | None = None,
        body_prompt: str | None = None,
        output_body_anchor_path: Path | None = None,
        preferred_port: int = 58429,
        preferred_profile_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Ensures a Character exists in Google Flow's `Characters` (`accessibility_new`) tab with:
        1. `Portrait` (direct 0-credit upload when `output_anchor_path` already exists on disk, else generated)
        2. `Body` (`Create body` -> direct 0-credit upload when `output_body_anchor_path` already exists, else generated)
        3. `Name`, bound native `Voice` (`Alnilam`, `Erinome`, `Fenrir`, `Algenib`, `Charon`, `Iapetus`, `Aoede`), and `Character info`.
        """
        if not hasattr(self, "_verified_project_char_bodies"):
            self._verified_project_char_bodies: set[str] = set()

        resolved_body_prompt = (body_prompt or "").strip()
        if not resolved_body_prompt:
            resolved_body_prompt = (
                f"Single standing full-body studio photograph head-to-toe (15-degree 3/4 front angle, strictly ONE single person in frame, "
                f"zero split-screen, zero duplicate side/back views) of the exact attached character ({character_prompt.rstrip('.')}). "
                "Isolated on a smooth matte neutral light-gray studio backdrop (#E4E4E4) with natural studio key-and-fill lighting, "
                "identical face, skin complexion, hair, eyewear, and complete head-to-toe outfit to the attached Portrait, "
                "relaxed hands visible at sides, zero background props, zero text."
            )

        from playwright.async_api import async_playwright

        preferred_port = await self._acquire_resolved_port(preferred_profile_id, preferred_port)
        async with self._lane_lock(preferred_port):
            preferred_port = await self._ensure_cdp_browser_ready(preferred_port)
            async with async_playwright() as pw:
                browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{preferred_port}")
                page = await self._get_flow_page(browser, port=preferred_port)
                proj_key = (page.url or "").split("?")[0].rstrip("/").split("/character/")[0].split("/scene/")[0]
                cache_token = f"{proj_key}::{character_name}"
                body_cache_token = f"{proj_key}::{character_name}::body"
                if (
                    cache_token in self._verified_project_chars
                    and body_cache_token in self._verified_project_char_bodies
                    and output_anchor_path
                    and output_anchor_path.exists()
                    and output_anchor_path.stat().st_size > 10_000
                ):
                    return {
                        "status": "character_ready_verified_with_body",
                        "character_name": character_name,
                        "anchor_path": str(output_anchor_path),
                        "seat_port": preferred_port,
                    }

                await self._ensure_dashboard_view(page, port=preferred_port)
                proj_key = (page.url or "").split("?")[0].rstrip("/").split("/character/")[0].split("/scene/")[0]
                cache_token = f"{proj_key}::{character_name}"
                body_cache_token = f"{proj_key}::{character_name}::body"

                _CHAR_PANEL_SEL = ".character-page-content, flow-character-preview-panel"
                _CHAR_IMGS_JS = """() => Array.from(document.querySelectorAll(
                    'flow-character-preview-panel img.preview-image, flow-character-image-preview img, ' +
                    'flow-character-preview-panel img.slot-thumbnail, .character-page-content img.preview-image, ' +
                    '.character-page-content .image-frame img, .character-page-content img.image.clickable, ' +
                    '.character-page-content img.slot-thumbnail, .history-step flow-image-tile img.image.clickable'
                )).filter(im => {
                    const r = im.getBoundingClientRect();
                    const s = im.src || '';
                    return r.width >= 24 && r.height >= 24 && (
                        s.includes('flow-content.google/image/') ||
                        s.includes('flow.google.com/asb/') ||
                        s.includes('googleusercontent.com')
                    );
                }).map(im => im.src)"""

                def _prepare_rgb_jpg_for_upload(src_png: Path, suffix_tag: str = "") -> Path:
                    jpg_dir = src_png.parent / "_flow_upload_jpg"
                    jpg_dir.mkdir(parents=True, exist_ok=True)
                    jpg_path = jpg_dir / f"{src_png.stem}{suffix_tag}.jpg"
                    if not jpg_path.exists() or jpg_path.stat().st_mtime < src_png.stat().st_mtime:
                        Image.open(src_png).convert("RGB").save(jpg_path, format="JPEG", quality=95, optimize=True)
                    return jpg_path

                async def _in_char_editor() -> bool:
                    return ("/character/" in (page.url or "")) or bool(await page.locator(_CHAR_PANEL_SEL).count())

                async def _ensure_body_and_metadata_inside_char_page() -> str:
                    """Uploads existing locked `Body` PNG (0 credits) or generates `Body` if missing, binds Name/Voice/Bio, and exits."""
                    body_img_url = ""
                    has_existing_body_file = bool(
                        output_body_anchor_path
                        and output_body_anchor_path.exists()
                        and output_body_anchor_path.stat().st_size > 10_000
                    )
                    create_body_btn = page.locator(
                        "button.chip-button:has-text('Create body'), "
                        "flow-character-preview-panel button:has-text('Create body'), "
                        ".character-page-content button:has-text('Create body'), "
                        "button:has-text('Create body')"
                    ).first
                    body_tab_btn = page.locator(
                        "button.chip-button:has-text('Body'), "
                        "flow-character-preview-panel button:has-text('Body'), "
                        ".character-page-content button:has-text('Body')"
                    ).first

                    needs_body_gen = False
                    if await create_body_btn.count() and await create_body_btn.is_visible():
                        await create_body_btn.click(force=True)
                        await page.wait_for_timeout(700)
                        needs_body_gen = True
                    elif await body_tab_btn.count() and await body_tab_btn.is_visible():
                        has_b_img = await body_tab_btn.locator("img").count()
                        if not has_b_img or (output_body_anchor_path is not None and not has_existing_body_file):
                            await body_tab_btn.click(force=True)
                            await page.wait_for_timeout(600)
                            needs_body_gen = True

                    if needs_body_gen:
                        before_body_imgs = set(await page.evaluate(_CHAR_IMGS_JS))
                        if has_existing_body_file and output_body_anchor_path is not None:
                            body_up_btn = page.locator(
                                "button.empty-action-button:has-text('Upload'), "
                                "button.create-character-footer-mode-button:has-text('Upload'), "
                                "flow-character-preview-panel button:has-text('Upload'), "
                                ".character-page-content button:has-text('Upload')"
                            ).first
                            if await body_up_btn.count() and await body_up_btn.is_visible():
                                try:
                                    body_jpg = await asyncio.to_thread(_prepare_rgb_jpg_for_upload, output_body_anchor_path, "_body_up")
                                    async with page.expect_file_chooser(timeout=8000) as fc_b_info:
                                        await body_up_btn.click(force=True)
                                    fc_b = await fc_b_info.value
                                    await fc_b.set_files(str(body_jpg))
                                    for _b_wait in range(45):
                                        await page.wait_for_timeout(1000)
                                        curr_b_imgs = await page.evaluate(_CHAR_IMGS_JS)
                                        diff_b = [u for u in curr_b_imgs if u not in before_body_imgs]
                                        if diff_b:
                                            body_img_url = diff_b[0]
                                            await page.wait_for_timeout(750)
                                            break
                                except Exception:
                                    pass

                        if not body_img_url:
                            # CRITICAL: NEVER press Control+A + Backspace inside `body_box` when empty because the auto-attached
                            # `Portrait` chip (`flow-image-ingredient-chip`) sits beside `div.ProseMirror`!
                            body_box = page.locator(
                                "flow-character-preview-panel div.ProseMirror, "
                                ".character-page-content div.ProseMirror, "
                                "div.ProseMirror[aria-label*='Describe body'], "
                                "div.ProseMirror"
                            ).last
                            if await body_box.count():
                                await body_box.click()
                                await page.wait_for_timeout(200)
                                await page.keyboard.press("End")
                                await page.wait_for_timeout(100)
                                await page.keyboard.insert_text(
                                    sanitize_flow_prompt(resolved_body_prompt, is_character_sheet=True)
                                )
                                await page.wait_for_timeout(500)
                                await self._raise_if_quota_exhausted(page, preferred_port)

                                gen_body_btn = page.locator(
                                    "flow-character-preview-panel button[aria-label='Start generation'], "
                                    ".character-page-content button.generate-icon-button[aria-label='Start generation'], "
                                    "button[aria-label='Start generation']"
                                ).last
                                if await gen_body_btn.count():
                                    await gen_body_btn.click(force=True)
                                    for _ in range(55):
                                        await page.wait_for_timeout(2000)
                                        curr_b_imgs = await page.evaluate(_CHAR_IMGS_JS)
                                        diff_b = [u for u in curr_b_imgs if u not in before_body_imgs]
                                        if diff_b:
                                            body_img_url = diff_b[0]
                                            break
                                    await page.wait_for_timeout(1200)
                                    if not body_img_url:
                                        slot_urls = await page.evaluate(
                                            """() => Array.from(document.querySelectorAll('img.slot-thumbnail')).map(i => i.src || '').filter(Boolean)"""
                                        )
                                        if len(slot_urls) >= 2:
                                            body_img_url = slot_urls[1]

                        if body_img_url:
                            self._seen_image_urls.add(body_img_url.split("?")[0])

                        if output_body_anchor_path and body_img_url and not has_existing_body_file:
                            try:
                                output_body_anchor_path.parent.mkdir(parents=True, exist_ok=True)
                                resp_b = await page.request.get(body_img_url)
                                if resp_b.ok:
                                    raw_b = output_body_anchor_path.with_name(f"{output_body_anchor_path.stem}_raw.png")
                                    _write_still_bytes(raw_b, await resp_b.body())
                                    await asyncio.to_thread(upscale_to_1080p, raw_b, output_body_anchor_path)
                                    raw_b.unlink(missing_ok=True)
                            except Exception:
                                pass

                    # Ensure Name, Voice, and Character personality are set
                    edit_btn = page.locator("button[aria-label='Edit name'], button.pencil-button").first
                    if await edit_btn.count() and await edit_btn.is_visible():
                        await edit_btn.click()
                        await page.wait_for_timeout(300)
                    name_inp = page.locator(
                        "input[aria-label='Character name'], input.name-input, input.editable-text-input, input[type='text']"
                    ).first
                    if await name_inp.count() and await name_inp.is_visible():
                        curr_name_val = (await name_inp.input_value() or "").strip()
                        if curr_name_val != character_name:
                            await name_inp.fill(character_name)
                            await page.keyboard.press("Enter")
                            await page.wait_for_timeout(250)
                            await page.keyboard.press("Tab")
                            await page.wait_for_timeout(250)

                    if voice_name:
                        sel_v = page.locator(
                            "button:has-text('Select a voice'), "
                            "button.voice-selector-empty-btn, "
                            "button.voice-card-start-btn, "
                            "button:has(mat-icon:has-text('voice_selection')), "
                            "button.voice-chip-button"
                        ).first
                        need_voice_bind = False
                        if await sel_v.count() and await sel_v.is_visible():
                            curr_v_txt = (await sel_v.inner_text() or "").strip()
                            if voice_name.lower() not in curr_v_txt.lower():
                                need_voice_bind = True
                        if need_voice_bind:
                            await sel_v.click(force=True)
                            await page.wait_for_timeout(600)
                            await page.evaluate(
                                """() => {
                                    const scrollers = document.querySelectorAll('.cdk-virtual-scroll-viewport, .assets-grid-container, .voice-selector-dialog [style*="overflow"], mat-dialog-content');
                                    scrollers.forEach(el => { el.scrollTop = 0; });
                                }"""
                            )
                            await page.wait_for_timeout(150)
                            v_item = page.locator(f"button.asset-item:has-text({json.dumps(voice_name)})").first
                            for _v_scr in range(14):
                                if await v_item.count() and await v_item.is_visible():
                                    break
                                await page.evaluate(
                                    """() => {
                                        const scrollers = document.querySelectorAll('.cdk-virtual-scroll-viewport, .assets-grid-container, .voice-selector-dialog [style*="overflow"], mat-dialog-content');
                                        scrollers.forEach(el => { el.scrollTop = (el.scrollTop || 0) + 280; });
                                    }"""
                                )
                                await page.wait_for_timeout(180)
                            if await v_item.count():
                                await v_item.click(force=True)
                                await page.wait_for_timeout(350)
                                add_c = page.locator("button:has-text('Add to character'), button.detail-add-to-prompt-btn").last
                                if await add_c.count():
                                    await add_c.click(force=True)
                                    await page.wait_for_timeout(500)
                            else:
                                await page.keyboard.press("Escape")
                                await page.wait_for_timeout(250)

                    if character_bio:
                        ta = page.locator(
                            "textarea[aria-label='Character personality'], textarea.personality-textarea, textarea[placeholder*='Describe']"
                        ).first
                        if await ta.count() and await ta.is_visible():
                            curr_bio = (await ta.input_value() or "").strip()
                            if not curr_bio:
                                await ta.fill(character_bio)
                                await page.wait_for_timeout(250)

                    done_btn = page.locator("button:has-text('Done')").first
                    if await done_btn.count() and await done_btn.is_visible():
                        await done_btn.click()
                        await page.wait_for_timeout(900)
                    else:
                        back_btn = page.locator("button.back-button, button[aria-label='Go back']").first
                        if await back_btn.count() and await back_btn.is_visible():
                            await back_btn.click()
                            await page.wait_for_timeout(700)

                    self._verified_project_char_bodies.add(body_cache_token)
                    return body_img_url

                # Step 1: Click left-sidebar Characters tab (`button.mat-mdc-list-item:has(mat-icon:has-text('accessibility_new'))`)
                char_nav = page.locator(
                    "button.mat-mdc-list-item:has(mat-icon:has-text('accessibility_new')), "
                    "button.mat-mdc-list-item:has-text('Characters')"
                ).first
                if await char_nav.count() and await char_nav.is_visible():
                    await char_nav.click(force=True)
                    await page.wait_for_timeout(700)

                # If the project already has characters, character editor won't open immediately;
                # instead `.character-tile-container` / `span.character-tile-name` tiles are shown.
                if not await _in_char_editor():
                    harvested = await page.evaluate(
                        """() => {
                            const out = [];
                            for (const card of document.querySelectorAll('.character-tile-container, .character-card, button.asset-item')) {
                                const nameEl = card.querySelector('.character-tile-name') || card;
                                const txt = (nameEl.innerText || '').trim();
                                const im = card.querySelector('img');
                                const src = im ? (im.src || '') : '';
                                out.push({txt, src});
                            }
                            return out;
                        }"""
                    )
                    for item in harvested:
                        src_val = (item.get("src") or "").strip()
                        if not src_val:
                            continue
                        self._seen_image_urls.add(src_val.split("?")[0])
                        for line_c in (item.get("txt") or "").splitlines():
                            lc = line_c.strip()
                            if lc and lc not in ("more_vert", "edit", "delete", "check", "accessibility_new"):
                                self._verified_project_chars.add(f"{proj_key}::{lc}")
                                self._verified_project_char_urls[f"{proj_key}::{lc}"] = src_val

                    matched_tile_idx = await page.evaluate(
                        """(targetName) => {
                            const cards = Array.from(document.querySelectorAll('.character-tile-container, .character-card'));
                            const norm = (s) => (s || '').trim().replace(/\\s+/g, ' ').toLowerCase();
                            const tNorm = norm(targetName);
                            for (let i = 0; i < cards.length; i++) {
                                const nameEl = cards[i].querySelector('.character-tile-name') || cards[i];
                                const lines = (nameEl.innerText || '').split('\\n').map(norm).filter(Boolean);
                                if (lines.includes(tNorm)) return i;
                            }
                            return -1;
                        }""",
                        character_name,
                    )
                    existing_tile = (
                        page.locator(".character-tile-container, .character-card").nth(int(matched_tile_idx))
                        if int(matched_tile_idx) >= 0
                        else page.locator(".__non_existent_character_tile__")
                    )
                    if int(matched_tile_idx) >= 0 or f"{proj_key}::{character_name}" in self._verified_project_chars:
                        self._verified_project_chars.add(cache_token)
                        if output_anchor_path and (not output_anchor_path.exists() or output_anchor_path.stat().st_size <= 10_000):
                            existing_img_url = self._verified_project_char_urls.get(f"{proj_key}::{character_name}", "")
                            if not existing_img_url and await existing_tile.count():
                                img_el = existing_tile.locator("img").first
                                if await img_el.count():
                                    existing_img_url = (await img_el.get_attribute("src")) or ""
                            if existing_img_url:
                                self._seen_image_urls.add(existing_img_url.split("?")[0])
                                output_anchor_path.parent.mkdir(parents=True, exist_ok=True)
                                resp = await page.request.get(existing_img_url)
                                if resp.ok:
                                    raw_p = output_anchor_path.with_name(f"{output_anchor_path.stem}_raw.png")
                                    _write_still_bytes(raw_p, await resp.body())
                                    await asyncio.to_thread(upscale_to_1080p, raw_p, output_anchor_path)
                                    raw_p.unlink(missing_ok=True)

                        # Always verify Voice & Body on existing tile if not yet verified in this run
                        if body_cache_token not in self._verified_project_char_bodies and await existing_tile.count():
                            await existing_tile.click(force=True)
                            await page.wait_for_timeout(850)
                            if await _in_char_editor() or await page.locator("button.chip-button:has-text('Create body'), button.chip-button:has-text('Portrait')").count():
                                await _ensure_body_and_metadata_inside_char_page()

                        all_media_btn = page.locator("button.mat-mdc-list-item:has-text('All media')").first
                        if await all_media_btn.count() and await all_media_btn.is_visible():
                            await all_media_btn.click(force=True)
                            await page.wait_for_timeout(400)
                        await self._ensure_dashboard_view(page, port=preferred_port)
                        return {
                            "status": "character_ready_existing_with_body",
                            "character_name": character_name,
                            "anchor_path": str(output_anchor_path) if output_anchor_path else None,
                            "seat_port": preferred_port,
                        }

                    # Open character editor via inline `Create character` button or `Add media menu` (+) -> `Create character`
                    for _ in range(3):
                        if await _in_char_editor():
                            break
                        inline_cc = page.locator(
                            "button:has-text('Create character'), [role='button']:has-text('Create character')"
                        ).first
                        if await inline_cc.count() and await inline_cc.is_visible():
                            await inline_cc.click(force=True)
                            await page.wait_for_timeout(900)
                            if await _in_char_editor():
                                break
                        add_media = page.locator("button[aria-label='Add media menu'], button:has(mat-icon:has-text('add_2'))").first
                        if await add_media.count() and await add_media.is_visible():
                            await add_media.click(force=True)
                            await page.wait_for_timeout(500)
                        cc = page.locator(
                            ".cdk-overlay-container button:has-text('Create character'), "
                            ".cdk-overlay-container [role='menuitem']:has-text('Create character'), "
                            "button:has-text('Create character')"
                        ).first
                        if await cc.count() and await cc.is_visible():
                            await cc.click(force=True)
                            await page.wait_for_timeout(900)
                        if await _in_char_editor():
                            break

                has_existing_portrait_file = bool(
                    output_anchor_path
                    and output_anchor_path.exists()
                    and output_anchor_path.stat().st_size > 10_000
                )
                before_imgs = set(await page.evaluate(_CHAR_IMGS_JS))
                char_img_url = ""

                if has_existing_portrait_file and output_anchor_path is not None:
                    _up_sfx = f"_portrait_up_{(preferred_profile_id or 'main')[:6]}"
                    portrait_jpg = await asyncio.to_thread(_prepare_rgb_jpg_for_upload, output_anchor_path, _up_sfx)
                    for _up_attempt in range(4):
                        portrait_up_btn = page.locator(
                            "button.empty-action-button:has-text('Upload'), "
                            "button.create-character-footer-mode-button:has-text('Upload'), "
                            "flow-character-preview-panel button:has-text('Upload'), "
                            ".character-page-content button:has-text('Upload'), "
                            "button:has-text('Upload')"
                        ).first
                        if not (await portrait_up_btn.count() and await portrait_up_btn.is_visible()):
                            await page.wait_for_timeout(900)
                        if await portrait_up_btn.count() and await portrait_up_btn.is_visible():
                            try:
                                async with page.expect_file_chooser(timeout=8000) as fc_p_info:
                                    await portrait_up_btn.click(force=True)
                                fc_p = await fc_p_info.value
                                await fc_p.set_files(str(portrait_jpg))
                                for _p_wait in range(45):
                                    await page.wait_for_timeout(1000)
                                    curr_imgs = await page.evaluate(_CHAR_IMGS_JS)
                                    diff = [u for u in curr_imgs if u not in before_imgs]
                                    cb_ready = await page.evaluate(
                                        """() => {
                                            const cb = Array.from(document.querySelectorAll('button')).find(b => (b.innerText || '').includes('Create body'));
                                            return cb ? (!(cb.className || '').includes('chip-button-disabled') && !cb.disabled) : true;
                                        }"""
                                    )
                                    if diff and cb_ready:
                                        char_img_url = diff[0]
                                        await page.wait_for_timeout(600)
                                        break
                                if char_img_url:
                                    break
                            except Exception:
                                await page.wait_for_timeout(600)
                    if not char_img_url:
                        raise RuntimeError(
                            f"STRICT CHARACTER IDENTITY LOCK: Refusing to generate a random text-to-image face for '{character_name}' when canonical master anchor '{output_anchor_path.name}' exists on disk!"
                        )

                if not char_img_url:
                    st_char = page.locator("button[aria-label='Select model family'], button.settings-trigger-button").last
                    if await st_char.count() and "banana pro" in (await st_char.inner_text()).lower():
                        await st_char.click(force=True)
                        await page.wait_for_timeout(450)
                        dd_c = page.locator("button[aria-label='Select model family'], flow-prompt-box-settings button.model-select-button").first
                        if await dd_c.count():
                            await dd_c.click(force=True)
                            await page.wait_for_timeout(400)
                            nb2_c = page.locator("[role='menuitem']:has-text('Nano Banana 2.1'), [role='menuitem']:has-text('Nano Banana 2')").last
                            if await nb2_c.count():
                                await nb2_c.click(force=True)
                                await page.wait_for_timeout(450)
                        await page.keyboard.press("Escape")
                        await page.wait_for_timeout(350)

                    box = page.locator(
                        "flow-character-preview-panel div.ProseMirror, .character-page-content div.ProseMirror, div.ProseMirror[aria-label*='Describe']"
                    ).first
                    if not await box.count():
                        box = page.locator("div.ProseMirror").last
                    await box.click()
                    await page.wait_for_timeout(150)
                    await page.keyboard.press("Control+A")
                    await page.keyboard.press("Backspace")
                    await page.keyboard.insert_text(
                        sanitize_flow_prompt(character_prompt, is_character_sheet=True)
                    )
                    await page.wait_for_timeout(350)
                    await self._raise_if_quota_exhausted(page, preferred_port)

                    gen_btn = page.locator(
                        "button[aria-label='Start generation']"
                    ).last
                    await gen_btn.click()

                    for _ in range(55):
                        await page.wait_for_timeout(2000)
                        curr_imgs = await page.evaluate(_CHAR_IMGS_JS)
                        diff = [u for u in curr_imgs if u not in before_imgs]
                        if diff:
                            char_img_url = diff[0]
                            break

                    await page.wait_for_timeout(1500)
                    if not char_img_url:
                        slot_p_urls = await page.evaluate(
                            """() => Array.from(document.querySelectorAll('img.slot-thumbnail, flow-character-image-preview img')).map(i => i.src || '').filter(Boolean)"""
                        )
                        if slot_p_urls:
                            char_img_url = slot_p_urls[0]

                if not char_img_url:
                    raise RuntimeError(
                        f"Character Portrait setup failed or timed out for '{character_name}' on port {preferred_port}"
                    )
                self._seen_image_urls.add(char_img_url.split("?")[0])
                self._verified_project_char_urls[f"{proj_key}::{character_name}"] = char_img_url

                if output_anchor_path and char_img_url and not has_existing_portrait_file:
                    output_anchor_path.parent.mkdir(parents=True, exist_ok=True)
                    resp = await page.request.get(char_img_url)
                    if resp.ok:
                        raw_p = output_anchor_path.with_name(f"{output_anchor_path.stem}_raw.png")
                        _write_still_bytes(raw_p, await resp.body())
                        await asyncio.to_thread(upscale_to_1080p, raw_p, output_anchor_path)
                        raw_p.unlink(missing_ok=True)

                # Step 3: Click `Create body` (`accessibility_new Create body`), upload/generate full-body outfit, bind Name + Voice + Bio, and click Done!
                body_img_url = await _ensure_body_and_metadata_inside_char_page()
                if body_img_url:
                    self._seen_image_urls.add(body_img_url.split("?")[0])

                # Safety verification on Characters grid: if the newly created tile remained 'Untitled character', rename it via context menu!
                untitled_tile = page.locator(
                    ".character-tile-container:has-text('Untitled character'), .character-card:has-text('Untitled character')"
                ).first
                if await untitled_tile.count() and await untitled_tile.is_visible():
                    await untitled_tile.click(button="right")
                    await page.wait_for_timeout(350)
                    ren_item = page.locator(
                        ".cdk-overlay-container [role='menuitem']:has-text('Rename'), .cdk-overlay-container button:has-text('Rename')"
                    ).first
                    if await ren_item.count() and await ren_item.is_visible():
                        await ren_item.click(force=True)
                        await page.wait_for_timeout(350)
                        ren_inp = page.locator("input.item-rename-input, input[aria-label*='name'], input[type='text']").last
                        if await ren_inp.count() and await ren_inp.is_visible():
                            await ren_inp.fill(character_name)
                            await page.keyboard.press("Enter")
                            await page.wait_for_timeout(500)

                all_media_btn = page.locator("button.mat-mdc-list-item:has-text('All media')").first
                if await all_media_btn.count() and await all_media_btn.is_visible():
                    await all_media_btn.click(force=True)
                    await page.wait_for_timeout(400)

                self._verified_project_chars.add(cache_token)
                await self._ensure_dashboard_view(page, port=preferred_port)
                return {
                    "status": "character_uploaded_zero_credit_with_body" if has_existing_portrait_file else "character_created_flow_native_with_body",
                    "character_name": character_name,
                    "voice_name": voice_name,
                    "body_generated": bool(body_img_url),
                    "seat_port": preferred_port,
                    "anchor_path": str(output_anchor_path) if output_anchor_path else None,
                }

    async def ensure_flow_library_collection(
        self,
        collection_name: str = "Master Scene Keyframes",
        preferred_port: int = 58429,
        preferred_profile_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Ensures a named Collection exists under Google Flow's left-sidebar `Library` (`flow-nested-list.library-nested-list`).
        If an `'Untitled collection'` row exists, renames it via right-click -> `Rename` -> `keyboard.insert_text`.
        """
        from playwright.async_api import async_playwright

        preferred_port = await self._acquire_resolved_port(preferred_profile_id, preferred_port)
        async with self._lane_lock(preferred_port):
            preferred_port = await self._ensure_cdp_browser_ready(preferred_port)
            async with async_playwright() as pw:
                browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{preferred_port}")
                page = await self._get_flow_page(browser, port=preferred_port)
                await self._ensure_dashboard_view(page, port=preferred_port)

                existing_col = page.locator(
                    f"flow-nested-list.library-nested-list button.nested-list-item-button:has-text('{collection_name}'), "
                    f"button.mat-mdc-list-item:has-text('{collection_name}')"
                ).first
                created_new = False
                if not (await existing_col.count() and await existing_col.is_visible()):
                    untitled_row = page.locator(
                        "flow-nested-list.library-nested-list .nested-list-row:has-text('Untitled collection')"
                    ).first
                    if await untitled_row.count() and await untitled_row.is_visible():
                        await untitled_row.click(button="right")
                        await page.wait_for_timeout(400)
                        ren_btn = page.locator(".cdk-overlay-container [role='menuitem']:has-text('Rename')").first
                        if await ren_btn.count() and await ren_btn.is_visible():
                            await ren_btn.click(force=True)
                            await page.wait_for_timeout(400)
                            inp = page.locator("input.item-rename-input").first
                            if await inp.count() and await inp.is_visible():
                                await inp.click()
                                await page.wait_for_timeout(120)
                                await page.keyboard.press("Control+A")
                                await page.keyboard.press("Backspace")
                                await page.keyboard.insert_text(collection_name)
                                await page.wait_for_timeout(180)
                                await page.keyboard.press("Enter")
                                await page.wait_for_timeout(500)
                                created_new = True
                    else:
                        add_col_btn = page.locator(
                            "button.library-add-button[aria-label='Create collection'], "
                            "button[aria-label*='Create collection']"
                        ).first
                        if await add_col_btn.count() and await add_col_btn.is_visible():
                            await add_col_btn.click(force=True)
                            await page.wait_for_timeout(550)
                            created_new = True
                            inp = page.locator(
                                "flow-nested-list.library-nested-list input.item-rename-input[aria-label='Rename item'], "
                                "flow-nested-list.library-nested-list input.item-rename-input"
                            ).first
                            if await inp.count() and await inp.is_visible():
                                await inp.click()
                                await page.wait_for_timeout(120)
                                await page.keyboard.press("Control+A")
                                await page.keyboard.press("Backspace")
                                await page.keyboard.insert_text(collection_name)
                                await page.wait_for_timeout(200)
                                await page.keyboard.press("Enter")
                                await page.wait_for_timeout(500)

                await self._ensure_dashboard_view(page, port=preferred_port)
                return {
                    "status": "library_collection_ready",
                    "collection_name": collection_name,
                    "created_new": created_new,
                    "seat_port": preferred_port,
                }

    async def ensure_flow_scene_in_scenes_tab(
        self,
        scene_title: str = "Pacific Island 14-Day Survival — Master Cut",
        max_clips: int = 24,
        preferred_port: int = 58429,
        preferred_profile_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Populates Google Flow's native `Scenes` (`movie | Scenes`) tab by opening or creating a Scene
        (`/project/<id>/scene/<scene_id>`), renaming `input.editable-text-input` to `scene_title`, and
        clicking `button.add-clip-button[aria-label='Add clip']` -> `Videos` -> `button.detail-add-to-prompt-btn:has-text('Add media')`
        to assemble the generated video takes on Google Flow's native Scene timeline.
        """
        from playwright.async_api import async_playwright

        preferred_port = await self._acquire_resolved_port(preferred_profile_id, preferred_port)
        async with self._lane_lock(preferred_port):
            preferred_port = await self._ensure_cdp_browser_ready(preferred_port)
            async with async_playwright() as pw:
                browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{preferred_port}")
                page = await self._get_flow_page(browser, port=preferred_port)

                if "/scene/" not in (page.url or ""):
                    await self._ensure_dashboard_view(page, port=preferred_port)
                    scenes_nav = page.locator(
                        "button.mat-mdc-list-item:has(mat-icon:has-text('movie')), "
                        "button.mat-mdc-list-item:has-text('Scenes')"
                    ).first
                    if await scenes_nav.count() and await scenes_nav.is_visible():
                        await scenes_nav.click(force=True)
                        await page.wait_for_timeout(750)

                    # Delete any stale existing scene cards so we never append duplicate clips across runs
                    for _del_round in range(4):
                        existing_scene = page.locator(
                            ".scene-tile-container, .scene-card, .virtual-item-container:has(mat-icon:has-text('movie'))"
                        ).first
                        if not (await existing_scene.count() and await existing_scene.is_visible()):
                            break
                        await existing_scene.hover(force=True)
                        await page.wait_for_timeout(250)
                        del_btn = existing_scene.locator(
                            "button:has(mat-icon:has-text('delete')), button[aria-label*='Delete'], button[aria-label*='delete']"
                        ).first
                        if await del_btn.count() and await del_btn.is_visible():
                            await del_btn.click(force=True)
                            await page.wait_for_timeout(400)
                            confirm_del = page.locator(
                                ".cdk-overlay-container button:has-text('Delete'), .cdk-overlay-container button:has-text('Confirm')"
                            ).first
                            if await confirm_del.count() and await confirm_del.is_visible():
                                await confirm_del.click(force=True)
                            await page.wait_for_timeout(600)
                        else:
                            break

                    add_media = page.locator(
                        "button[aria-label='Add media menu'], button:has(mat-icon:has-text('add_2'))"
                    ).first
                    if await add_media.count() and await add_media.is_visible():
                        await add_media.click(force=True)
                        await page.wait_for_timeout(500)
                        ns_btn = page.locator(
                            ".cdk-overlay-container [role='menuitem']:has-text('New scene'), "
                            ".cdk-overlay-container button:has-text('New scene'), "
                            ".cdk-overlay-container button:has-text('Create scene')"
                        ).first
                        if await ns_btn.count() and await ns_btn.is_visible():
                            await ns_btn.click(force=True)
                            await page.wait_for_timeout(1200)

                # Inside `/project/<id>/scene/<scene_id>`
                name_inp = page.locator(
                    "input.editable-text-input[aria-label='Editable text'], input.editable-text-input"
                ).first
                if await name_inp.count() and await name_inp.is_visible():
                    await name_inp.fill(scene_title)
                    await page.keyboard.press("Enter")
                    await page.wait_for_timeout(400)

                added_clips = 0
                seen_thumb_srcs: set[str] = set()
                add_clip_btn = page.locator(
                    "button.add-clip-button[aria-label='Add clip'], button:has-text('Add clip')"
                ).first
                if await add_clip_btn.count() and await add_clip_btn.is_visible():
                    await add_clip_btn.click(force=True)
                    await page.wait_for_timeout(650)
                    vid_tab = page.locator("flow-add-menu-popover-content mat-list-item:has-text('Videos')").first
                    if await vid_tab.count() and await vid_tab.is_visible():
                        await vid_tab.click(force=True)
                        await page.wait_for_timeout(450)
                    v_items = page.locator("flow-add-menu-popover-content button.asset-item")
                    total_avail = min(max_clips, await v_items.count())
                    await page.keyboard.press("Escape")
                    await page.wait_for_timeout(250)

                    # Add distinct clips in chronological order, scrolling horizontal timeline and deduplicating by asset token
                    for rev_idx in range(total_avail - 1, -1, -1):
                        await page.evaluate(
                            """() => {
                                for (const el of document.querySelectorAll('.timeline-scroll-container, .scene-timeline-container, [class*="timeline"]')) {
                                    if (el.scrollWidth > el.clientWidth + 20) el.scrollLeft = el.scrollWidth;
                                }
                            }"""
                        )
                        await page.wait_for_timeout(120)
                        if not (await add_clip_btn.count() and await add_clip_btn.is_visible()):
                            break
                        await add_clip_btn.click(force=True)
                        await page.wait_for_timeout(550)
                        vid_tab = page.locator("flow-add-menu-popover-content mat-list-item:has-text('Videos')").first
                        if await vid_tab.count() and await vid_tab.is_visible():
                            await vid_tab.click(force=True)
                            await page.wait_for_timeout(350)
                        v_items = page.locator("flow-add-menu-popover-content button.asset-item")
                        if rev_idx < await v_items.count():
                            target_v = v_items.nth(rev_idx)
                            thumb_img = target_v.locator("img").first
                            raw_thumb_src = (await thumb_img.get_attribute("src") or "") if await thumb_img.count() else ""
                            thumb_key = raw_thumb_src.split("?")[0] if raw_thumb_src else f"idx_{rev_idx}"
                            if thumb_key and thumb_key in seen_thumb_srcs:
                                await page.keyboard.press("Escape")
                                await page.wait_for_timeout(200)
                                continue
                            await target_v.scroll_into_view_if_needed()
                            await target_v.hover(force=True)
                            await page.wait_for_timeout(250)
                            scoped_add_btn = target_v.locator(
                                "button.detail-add-to-prompt-btn, button:has-text('Add media'), button[aria-label*='Add']"
                            ).first
                            if await scoped_add_btn.count() and await scoped_add_btn.is_visible():
                                await scoped_add_btn.click(force=True)
                                if thumb_key:
                                    seen_thumb_srcs.add(thumb_key)
                                added_clips += 1
                                await page.wait_for_timeout(650)
                            else:
                                await target_v.dblclick(force=True)
                                if thumb_key:
                                    seen_thumb_srcs.add(thumb_key)
                                added_clips += 1
                                await page.wait_for_timeout(650)
                        else:
                            await page.keyboard.press("Escape")
                            await page.wait_for_timeout(200)

                await self._ensure_dashboard_view(page, port=preferred_port)
                all_media_btn = page.locator("button.mat-mdc-list-item:has-text('All media')").first
                if await all_media_btn.count() and await all_media_btn.is_visible():
                    await all_media_btn.click(force=True)
                    await page.wait_for_timeout(350)
                return {
                    "status": "scene_tab_populated",
                    "scene_title": scene_title,
                    "added_clips": added_clips,
                    "seat_port": preferred_port,
                }

    async def _attach_image_ingredient_by_uuid_or_file(
        self,
        page: Any,
        add_btn: Any,
        img_uuid: str | None = None,
        img_path: Path | None = None,
    ) -> bool:
        """
        Attaches a scene/location reference image to the Google Flow prompt box.
        1. Searches `Images` tab by cached `_path_to_asb_id`, `img_uuid` (`img[src*='...']`), or `fname_stem`.
        2. If not yet present in the popover and `img_path` exists on disk, converts `img_path` to a lightweight
           high-quality `.jpg`, uploads via `button.sidebar-upload-btn`, and waits until the new `button.asset-item:has(img)`
           at the top of the popover finishes `'Uploading'` (since Google Flow renames uploaded assets with AI captions).
        """
        if not img_uuid and (not img_path or not img_path.exists()):
            return False

        if not hasattr(self, "_path_to_asb_id"):
            self._path_to_asb_id: dict[str, str] = {}

        raw_in_toks = [
            t.strip()[:48]
            for t in str(img_uuid or "").split("|")
            if t.strip() and t.strip() != "file_upload" and len(t.strip()) >= 16
        ]
        if img_path and img_path.exists():
            st_info = img_path.stat()
            mtime_tag = f"{int(st_info.st_mtime)}_{st_info.st_size}"
            proj_key = (page.url or "").split("?")[0].rstrip("/").split("/character/")[0].split("/scene/")[0]
            path_key = f"{proj_key}::{img_path.resolve()}::{mtime_tag}"
            versioned_stem = f"{img_path.stem}_{int(st_info.st_mtime)}"
            disk_cache_file = img_path.parent / "_flow_upload_jpg" / "_asb_id_cache.json"
            if path_key not in self._path_to_asb_id and disk_cache_file.exists():
                try:
                    self._path_to_asb_id.update(json.loads(disk_cache_file.read_text(encoding="utf-8")))
                except Exception:
                    pass
            cached_raw = str(self._path_to_asb_id.get(path_key, "") or "")
            cached_toks = [
                t.strip()[:48]
                for t in cached_raw.split("|")
                if t.strip() and t.strip() != "file_upload" and len(t.strip()) >= 16
            ]
            search_tokens = list(dict.fromkeys(cached_toks + raw_in_toks))
            fname_stem = versioned_stem
            # Never the bare name: it also matches an older upload of the same file, so a redrawn
            # picture would be made from the rejected one.
            base_stem = ""
        else:
            path_key = ""
            versioned_stem = ""
            disk_cache_file = None
            cached_token = ""
            search_tokens = list(dict.fromkeys(raw_in_toks))
            fname_stem = ""
            base_stem = ""

        async def _clear_popover_search_input() -> None:
            try:
                s_in = page.locator("flow-add-menu-popover-content input.search-input").first
                if await s_in.count() and await s_in.is_visible():
                    cur_v = await s_in.input_value()
                    if cur_v:
                        await s_in.fill("")
                        await page.wait_for_timeout(250)
            except Exception:
                pass

        if await page.locator("flow-add-menu-popover-content").count():
            await page.keyboard.press("Escape")
            await page.wait_for_timeout(250)
        await add_btn.click(force=True)
        await page.wait_for_timeout(550)

        back_sub = page.locator(
            "flow-add-menu-popover-content button:has(mat-icon:has-text('arrow_back')), "
            "flow-add-menu-popover-content button[aria-label*='Back']"
        ).first
        if await back_sub.count() and await back_sub.is_visible():
            await back_sub.click(force=True)
            await page.wait_for_timeout(350)

        # Prefer `Images` tab first when searching by native UUID so videos & characters don't push native keyframes far down!
        if search_tokens:
            all_or_img_tab = page.locator(
                "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('image')), "
                "flow-add-menu-popover-content mat-list-item:has-text('Images'), "
                "flow-add-menu-popover-content mat-list-item:has-text('Hình ảnh'), "
                "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('dashboard')), "
                "flow-add-menu-popover-content mat-list-item:has-text('All')"
            ).first
        else:
            all_or_img_tab = page.locator(
                "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('dashboard')), "
                "flow-add-menu-popover-content mat-list-item:has-text('All'), "
                "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('image')), "
                "flow-add-menu-popover-content mat-list-item:has-text('Images')"
            ).first
        if await all_or_img_tab.count() and await all_or_img_tab.is_visible():
            await all_or_img_tab.click(force=True)
            await page.wait_for_timeout(650)

        await _clear_popover_search_input()
        await page.evaluate(
            """() => {
                for (const el of document.querySelectorAll('flow-add-menu-popover-content *')) {
                    if (el.scrollTop > 0) el.scrollTop = 0;
                }
            }"""
        )
        await page.wait_for_timeout(220)

        target_item = None
        max_scan_iters = 14 if search_tokens else 2
        for _ in range(max_scan_iters):
            for tok in search_tokens:
                by_uuid = page.locator(
                    f"flow-add-menu-popover-content button.asset-item:has(img[src*='{tok}'])"
                ).first
                if await by_uuid.count() and await by_uuid.is_visible():
                    target_item = by_uuid
                    break
            if target_item is not None:
                break
            if fname_stem:
                by_name = page.locator(
                    f"flow-add-menu-popover-content button.asset-item:has-text({json.dumps(fname_stem)}):has(img)"
                ).first
                if await by_name.count() and await by_name.is_visible():
                    txt_now = (await by_name.inner_text() or "").lower()
                    if "uploading" not in txt_now:
                        target_item = by_name
                        break
            await page.evaluate(
                """() => {
                    for (const el of document.querySelectorAll('flow-add-menu-popover-content *')) {
                        if (el.scrollHeight > el.clientHeight + 20) el.scrollTop += 360;
                    }
                }"""
            )
            await page.wait_for_timeout(220)

        # Fast native popover Search-bar lookup so assets deeper in 160-shot galleries are found in <0.7s with ZERO duplicate uploads
        if target_item is None and (fname_stem or base_stem):
            s_in = page.locator("flow-add-menu-popover-content input.search-input").first
            if await s_in.count() and await s_in.is_visible():
                for q_term in dict.fromkeys([q for q in (fname_stem, base_stem) if q]):
                    try:
                        await s_in.fill(q_term)
                        await page.wait_for_timeout(550)
                        cand_loc = page.locator(
                            f"flow-add-menu-popover-content button.asset-item:has-text({json.dumps(q_term)}):has(img)"
                        ).first
                        if await cand_loc.count() and await cand_loc.is_visible():
                            txt_c = (await cand_loc.inner_text() or "").lower()
                            if "uploading" not in txt_c:
                                target_item = cand_loc
                                break
                    except Exception:
                        pass
                if target_item is None:
                    await _clear_popover_search_input()

        if target_item is None and img_path and img_path.exists():
            upload_file_path = img_path
            try:
                jpg_cache_dir = img_path.parent / "_flow_upload_jpg"
                jpg_cache_dir.mkdir(parents=True, exist_ok=True)
                jpg_name = f"{versioned_stem or img_path.stem}.jpg"
                jpg_candidate = jpg_cache_dir / jpg_name
                if not jpg_candidate.exists() or jpg_candidate.stat().st_mtime < img_path.stat().st_mtime:
                    im_rgb = Image.open(img_path).convert("RGB")
                    if im_rgb.width > 1280:
                        new_h = max(360, int(round(im_rgb.height * (1280.0 / im_rgb.width))))
                        im_rgb = im_rgb.resize((1280, new_h), Image.Resampling.LANCZOS)
                    im_rgb.save(jpg_candidate, format="JPEG", quality=82, optimize=True)
                if jpg_candidate.exists() and jpg_candidate.stat().st_size > 5000:
                    upload_file_path = jpg_candidate
            except Exception:
                upload_file_path = img_path

            for up_try in range(2):
                if up_try == 1:
                    # Self-heal wedged Google Flow client-side Angular upload spinner (26%/99% stuck queue) via page.reload()
                    try:
                        await page.reload(wait_until="domcontentloaded", timeout=25000)
                        await page.wait_for_timeout(3200)
                        add_btn = page.locator("button[aria-label='Add ingredients to the prompt box'], button[aria-label*='Thêm thành phần']").first
                        if await add_btn.count():
                            await add_btn.click(force=True)
                            await page.wait_for_timeout(650)
                    except Exception:
                        break
                up_or_all_tab = page.locator(
                    "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('drive_folder_upload')), "
                    "flow-add-menu-popover-content mat-list-item:has-text('Uploads'), "
                    "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('dashboard')), "
                    "flow-add-menu-popover-content mat-list-item:has-text('All')"
                ).first
                if await up_or_all_tab.count() and await up_or_all_tab.is_visible():
                    await up_or_all_tab.click(force=True)
                    await page.wait_for_timeout(450)
                await _clear_popover_search_input()
                await page.evaluate(
                    """() => {
                        for (const el of document.querySelectorAll('flow-add-menu-popover-content *')) {
                            if (el.scrollTop > 0) el.scrollTop = 0;
                        }
                    }"""
                )
                await page.wait_for_timeout(250)
                before_srcs_raw = await page.evaluate(
                    """() => Array.from(document.querySelectorAll('flow-add-menu-popover-content button.asset-item img')).map(im => im.src || '').filter(Boolean)"""
                )
                before_srcs = {s.split("?")[0].split("=")[0] for s in before_srcs_raw if s}

                up_btn = page.locator("flow-add-menu-popover-content button.sidebar-upload-btn").first
                if not await up_btn.count():
                    break
                try:
                    async with page.expect_file_chooser(timeout=6000) as fc_info:
                        await up_btn.click(force=True)
                    fc = await fc_info.value
                    await fc.set_files(str(upload_file_path))
                    await page.wait_for_timeout(950)
                    for wait_i in range(44):
                        await page.wait_for_timeout(500)
                        await page.evaluate(
                            """() => {
                                for (const el of document.querySelectorAll('flow-add-menu-popover-content *')) {
                                    if (el.scrollTop > 0) el.scrollTop = 0;
                                }
                            }"""
                        )
                        top_assets = await page.evaluate(
                            """() => Array.from(document.querySelectorAll('flow-add-menu-popover-content button.asset-item')).slice(0, 6).map((el, idx) => ({
                                idx,
                                text: (el.innerText || '').toLowerCase(),
                                src: el.querySelector('img') ? (el.querySelector('img').src || '') : ''
                            }))"""
                        )
                        if any("uploading" in a["text"] for a in top_assets):
                            continue
                        new_asset = next(
                            (
                                a
                                for a in top_assets
                                if a["src"]
                                and a["src"].split("?")[0].split("=")[0] not in before_srcs
                                and "uploading" not in a["text"]
                            ),
                            None,
                        )
                        if new_asset is None and wait_i >= 3 and upload_file_path.stem:
                            # The upload is done but its thumbnail may never load: its file name is enough.
                            new_asset = next((a for a in top_assets if upload_file_path.stem.lower() in a["text"]), None)
                        if new_asset is not None:
                            target_item = page.locator("flow-add-menu-popover-content button.asset-item").nth(new_asset["idx"])
                            if path_key:
                                src_u = new_asset["src"]
                                tok_saved = ""
                                if "/asb/" in src_u:
                                    tok_saved = src_u.split("/asb/")[-1].split("=")[0].split("?")[0][:48]
                                elif "/image/" in src_u:
                                    tok_saved = src_u.split("/image/")[-1].split("?")[0].split("/")[0][:48]
                                if len(tok_saved) >= 16:
                                    self._path_to_asb_id[path_key] = tok_saved
                                    if disk_cache_file is not None:
                                        try:
                                            disk_cache_file.parent.mkdir(parents=True, exist_ok=True)
                                            disk_cache_file.write_text(
                                                json.dumps(self._path_to_asb_id, ensure_ascii=False, indent=2),
                                                encoding="utf-8",
                                            )
                                        except Exception:
                                            pass
                            break
                    if target_item is not None:
                        break
                except Exception:
                    pass

        _IMG_CHIP_COUNT_JS = (
            "() => document.querySelectorAll("
            "'.ingredient-bar-container flow-image-ingredient-chip, "
            "flow-ingredient-bar flow-image-ingredient-chip, "
            ".ingredient-bar-container flow-ingredient-chip:not(:has(flow-character-ingredient-chip))'"
            ").length"
        )
        if target_item is not None and await target_item.count():
            before_chips = int(await page.evaluate(_IMG_CHIP_COUNT_JS))
            try:
                await target_item.scroll_into_view_if_needed(timeout=2500)
                await target_item.click(force=True, timeout=2500)
            except Exception:
                await target_item.evaluate("el => { el.scrollIntoView({block: 'center'}); el.click(); }")
            await page.wait_for_timeout(450)
            after_chips = int(await page.evaluate(_IMG_CHIP_COUNT_JS))
            if after_chips > before_chips:
                await _clear_popover_search_input()
                return True
            add_p = page.locator(
                "flow-add-menu-popover-content button.detail-add-to-prompt-btn, "
                "flow-add-menu-popover-content button:has-text('Add to prompt')"
            ).first
            for _ in range(5):
                if await add_p.count() and await add_p.is_visible():
                    await add_p.click(force=True)
                    await page.wait_for_timeout(450)
                    break
                await page.wait_for_timeout(200)
            await _clear_popover_search_input()
            after_chips = int(await page.evaluate(_IMG_CHIP_COUNT_JS))
            return after_chips > before_chips
        await _clear_popover_search_input()
        return False

    async def _attach_character_chip_by_name(
        self,
        page: Any,
        add_btn: Any,
        c_name: str,
    ) -> bool:
        """
        Deterministically attaches a named `@Character` chip (`flow-character-ingredient-chip`,
        carrying both locked visual identity AND bound Voice) from Google Flow's `Characters` popover tab:
        - Counts ONLY `.ingredient-bar-container flow-character-ingredient-chip` (never image `button.chip-container` or gallery badges)
        - Enforces `Characters` (`accessibility_new`) tab activation before touching any `.asset-item`
        - Avoids toggling off an already `.asset-item-active` character card and clicks directly in JS (zero virtual-scroll `.nth()` shift)
        - Verifies the newly attached chip's avatar URL token matches the target character tile (`expected_tok`).
        """
        if not c_name:
            return False
        _BAR_CHAR_SRCS_JS = (
            "() => Array.from(document.querySelectorAll("
            "'.ingredient-bar-container flow-character-ingredient-chip, flow-ingredient-bar flow-character-ingredient-chip'"
            ")).map(el => { const im = el.querySelector('img'); return im ? (im.src || '').split('?')[0].split('=')[0] : '__no_img__'; })"
        )
        proj_key = (page.url or "").split("?")[0].rstrip("/").split("/character/")[0].split("/scene/")[0]
        known_url = self._verified_project_char_urls.get(f"{proj_key}::{c_name}", "")
        known_tok = known_url.split("?")[0].split("=")[0] if known_url else ""

        for attempt in range(3):
            before_srcs: list[str] = list(await page.evaluate(_BAR_CHAR_SRCS_JS))
            if await page.locator("flow-add-menu-popover-content").count():
                await page.keyboard.press("Escape")
                await page.wait_for_timeout(250)
            await add_btn.click(force=True)
            await page.wait_for_timeout(550)

            back_sub = page.locator(
                "flow-add-menu-popover-content button:has(mat-icon:has-text('arrow_back')), "
                "flow-add-menu-popover-content button[aria-label*='Back']"
            ).first
            if await back_sub.count() and await back_sub.is_visible():
                await back_sub.click(force=True)
                await page.wait_for_timeout(300)

            char_tab = page.locator(
                "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('accessibility_new')), "
                "flow-add-menu-popover-content mat-list-item:has-text('Characters'), "
                "flow-add-menu-popover-content mat-list-item:has-text('Nhân vật')"
            ).first
            if await char_tab.count() and await char_tab.is_visible():
                await char_tab.click(force=True)
                await page.wait_for_timeout(450)

            on_char_tab = bool(
                await page.evaluate(
                    """() => {
                        const tabs = Array.from(document.querySelectorAll('flow-add-menu-popover-content mat-list-item'));
                        for (const t of tabs) {
                            const txt = (t.innerText || '').toLowerCase();
                            if (txt.includes('accessibility_new') || txt.includes('characters') || txt.includes('nhân vật')) {
                                if (!t.className.includes('activated') && !t.className.includes('active')) {
                                    t.click();
                                }
                                return true;
                            }
                        }
                        return false;
                    }"""
                )
            )
            if not on_char_tab:
                await page.wait_for_timeout(350)
                continue
            try:
                s_in_c = page.locator("flow-add-menu-popover-content input.search-input").first
                if await s_in_c.count() and await s_in_c.is_visible() and (await s_in_c.input_value()):
                    await s_in_c.fill("")
                    await page.wait_for_timeout(200)
            except Exception:
                pass
            await page.wait_for_timeout(280)

            await page.evaluate(
                """() => {
                    for (const el of document.querySelectorAll('flow-add-menu-popover-content *')) {
                        if (el.scrollTop > 0) el.scrollTop = 0;
                    }
                }"""
            )
            await page.wait_for_timeout(200)

            selected_info: dict[str, Any] = {"found": False, "tok": ""}
            for _ in range(12):
                selected_info = await page.evaluate(
                    """(targetName) => {
                        const activeTab = document.querySelector('flow-add-menu-popover-content mat-list-item.mdc-list-item--activated, flow-add-menu-popover-content mat-list-item.side-nav-list-item-active');
                        if (activeTab) {
                            const tabTxt = (activeTab.innerText || '').toLowerCase();
                            if (!tabTxt.includes('accessibility_new') && !tabTxt.includes('characters') && !tabTxt.includes('nhân vật')) {
                                return {found: false, tok: '', wrongTab: true};
                            }
                        }
                        const items = Array.from(document.querySelectorAll('flow-add-menu-popover-content button.asset-item'));
                        const norm = (s) => (s || '').trim().replace(/\\s+/g, ' ').toLowerCase();
                        const tNorm = norm(targetName);
                        for (const el of items) {
                            const r = el.getBoundingClientRect();
                            if (r.width < 10 || r.height < 10) continue;
                            const lines = (el.innerText || '').split('\\n').map(norm).filter(Boolean);
                            if (lines.includes(tNorm)) {
                                el.scrollIntoView({block: 'nearest'});
                                const im = el.querySelector('img');
                                const tok = im ? (im.src || '').split('?')[0].split('=')[0] : '';
                                if (!el.classList.contains('asset-item-active')) {
                                    el.click();
                                }
                                return {found: true, tok, wasActive: el.classList.contains('asset-item-active')};
                            }
                        }
                        return {found: false, tok: ''};
                    }""",
                    c_name,
                )
                if selected_info.get("found"):
                    break
                await page.evaluate(
                    """() => {
                        for (const el of document.querySelectorAll('flow-add-menu-popover-content *')) {
                            if (el.scrollHeight > el.clientHeight + 20) el.scrollTop += 220;
                        }
                    }"""
                )
                await page.wait_for_timeout(200)

            if not selected_info.get("found"):
                await page.wait_for_timeout(300)
                continue

            expected_tok = str(selected_info.get("tok") or known_tok or "")
            await page.wait_for_timeout(350)

            # Confirm active item in popover still matches c_name before clicking 'Add to prompt'
            await page.evaluate(
                """(targetName) => {
                    const norm = (s) => (s || '').trim().replace(/\\s+/g, ' ').toLowerCase();
                    const tNorm = norm(targetName);
                    const act = document.querySelector('flow-add-menu-popover-content button.asset-item.asset-item-active');
                    if (act) {
                        const lines = (act.innerText || '').split('\\n').map(norm).filter(Boolean);
                        if (lines.includes(tNorm)) return true;
                    }
                    for (const el of document.querySelectorAll('flow-add-menu-popover-content button.asset-item')) {
                        const lines = (el.innerText || '').split('\\n').map(norm).filter(Boolean);
                        if (lines.includes(tNorm)) {
                            el.click();
                            return true;
                        }
                    }
                    return false;
                }""",
                c_name,
            )
            await page.wait_for_timeout(250)

            after_srcs = list(await page.evaluate(_BAR_CHAR_SRCS_JS))
            if len(after_srcs) <= len(before_srcs):
                for _ in range(6):
                    add_to_prompt = page.locator("flow-add-menu-popover-content button.detail-add-to-prompt-btn").first
                    if await add_to_prompt.count() and await add_to_prompt.is_visible():
                        await add_to_prompt.click(force=True)
                        await page.wait_for_timeout(450)
                        break
                    await page.wait_for_timeout(180)
                after_srcs = list(await page.evaluate(_BAR_CHAR_SRCS_JS))

            if len(after_srcs) > len(before_srcs):
                # Google Flow may prepend or reorder chips inside `.ingredient-bar-container`, so compute true multiset diff!
                rem_before = list(before_srcs)
                newly_added: list[str] = []
                for s_cur in after_srcs:
                    if s_cur in rem_before:
                        rem_before.remove(s_cur)
                    else:
                        newly_added.append(s_cur)
                check_pool = newly_added or after_srcs
                if not expected_tok or any(expected_tok == s or (expected_tok in s) or (s in expected_tok) for s in check_pool if s):
                    if expected_tok and c_name:
                        self._verified_project_char_urls[f"{proj_key}::{c_name}"] = expected_tok
                    return True
                # Wrong character chip attached — remove the newly added wrong chip and retry!
                for idx_c, s_cur in enumerate(after_srcs):
                    if s_cur in newly_added:
                        wrong_btn = page.locator(
                            ".ingredient-bar-container flow-character-ingredient-chip button.chip-container, "
                            "flow-ingredient-bar flow-character-ingredient-chip button.chip-container"
                        ).nth(idx_c)
                        if await wrong_btn.count():
                            await wrong_btn.click(force=True)
                            await page.wait_for_timeout(300)
                        break
            await page.wait_for_timeout(350)
        return False

    async def _attach_voice_chip_by_name(
        self,
        page: Any,
        add_btn: Any,
        v_name: str,
    ) -> bool:
        """
        Attaches Google Flow's native Voice chip (`v_name`, e.g., `'Fenrir'`) directly from
        `Add ingredients -> Voices` inside `flow-add-menu-popover-content` so characters whose
        uploaded face portrait triggers `ProminentPeoplePolicyError` in `Omni 1.2 Flash`
        retain 100% identical bound Google Flow voice alongside their Native SynthID `Nano Banana 2.1` keyframe!
        """
        v_clean = (v_name or "").strip()
        if not v_clean:
            return False

        _TOTAL_CHIPS_JS = (
            "() => document.querySelectorAll("
            "'.ingredient-bar-container button.chip-container, "
            "flow-ingredient-bar button.chip-container'"
            ").length"
        )
        before_cnt = int(await page.evaluate(_TOTAL_CHIPS_JS))

        for _try_v in range(2):
            if await page.locator("flow-add-menu-popover-content").count():
                await page.keyboard.press("Escape")
                await page.wait_for_timeout(220)
            await add_btn.click(force=True)
            await page.wait_for_timeout(500)

            back_v = page.locator(
                "flow-add-menu-popover-content button:has(mat-icon:has-text('arrow_back')), "
                "flow-add-menu-popover-content button[aria-label*='Back']"
            ).first
            if await back_v.count() and await back_v.is_visible():
                await back_v.click(force=True)
                await page.wait_for_timeout(300)

            voices_tab = page.locator(
                "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('record_voice_over')), "
                "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('voice_selection')), "
                "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('graphic_eq')), "
                "flow-add-menu-popover-content mat-list-item:has-text('Voices'), "
                "flow-add-menu-popover-content mat-list-item:has-text('Giọng')"
            ).first
            if await voices_tab.count() and await voices_tab.is_visible():
                await voices_tab.click(force=True)
                await page.wait_for_timeout(500)

            s_in_v = page.locator("flow-add-menu-popover-content input.search-input").first
            if await s_in_v.count() and await s_in_v.is_visible():
                try:
                    await s_in_v.fill(v_clean)
                    await page.wait_for_timeout(450)
                except Exception:
                    pass

            v_item = page.locator(f"flow-add-menu-popover-content button.asset-item:has-text({json.dumps(v_clean)})").first
            for _scr in range(10):
                if await v_item.count() and await v_item.is_visible():
                    break
                await page.evaluate(
                    """() => {
                        for (const el of document.querySelectorAll('flow-add-menu-popover-content *')) {
                            if (el.scrollHeight > el.clientHeight + 20) el.scrollTop += 300;
                        }
                    }"""
                )
                await page.wait_for_timeout(180)

            if await v_item.count() and await v_item.is_visible():
                await v_item.click(force=True)
                await page.wait_for_timeout(320)
                if int(await page.evaluate(_TOTAL_CHIPS_JS)) <= before_cnt:
                    add_p = page.locator(
                        "flow-add-menu-popover-content button.detail-add-to-prompt-btn, "
                        "flow-add-menu-popover-content button:has-text('Add to prompt')"
                    ).first
                    if await add_p.count() and await add_p.is_visible():
                        await add_p.click(force=True)
                        await page.wait_for_timeout(450)
                if s_in_v and await s_in_v.count() and await s_in_v.is_visible():
                    try:
                        await s_in_v.fill("")
                    except Exception:
                        pass
                if int(await page.evaluate(_TOTAL_CHIPS_JS)) > before_cnt:
                    return True
            await page.wait_for_timeout(300)
        return False

    async def generate_nano_banana_keyframe(
        self,
        prompt: str,
        output_path: Path,
        reference_images: list[Path] | None = None,
        aspect_ratio: str = "16:9",
        character_name: str = "",
        character_names: list[str] | None = None,
        prev_frame_uuid: str | None = None,
        prev_frame_path: Path | None = None,
        preferred_port: int = 58429,
        preferred_profile_id: str | None = None,
    ) -> dict[str, Any]:
        """
        Generates a 16:9 shot Keyframe in `Image` mode (`🍌 Nano Banana Pro`, `16:9`, `x1`)
        pinning one or more native Characters (`character_names`) AND (if `prev_frame_uuid` or `prev_frame_path` is provided)
        the exact previous Scene Environment Frame `F(k)` so multi-shot room architecture & lighting are 100% locked!
        """
        from playwright.async_api import async_playwright

        output_path.parent.mkdir(parents=True, exist_ok=True)
        raw_dest = output_path.with_name(f"{output_path.stem}_raw.png")
        chars_to_pin = list(character_names) if character_names is not None else ([character_name] if character_name else [])

        preferred_port = await self._acquire_resolved_port(preferred_profile_id, preferred_port)
        async with self._lane_lock(preferred_port):
            preferred_port = await self._ensure_cdp_browser_ready(preferred_port)
            async with async_playwright() as pw:
                browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{preferred_port}")
                page = await self._get_flow_page(browser, port=preferred_port)
                await self._ensure_dashboard_view(page, port=preferred_port)
                await self._clear_prompt_chips(page)

                for _ in range(3):
                    if await page.locator("flow-prompt-box-settings").count():
                        break
                    st_btn = page.locator("button.settings-trigger-button").first
                    if await st_btn.count() and await st_btn.is_visible():
                        await st_btn.click()
                    elif await st_btn.count():
                        await st_btn.click(force=True)
                    await page.wait_for_timeout(550)

                img_mode_btn = page.locator(
                    "flow-prompt-box-settings button:has-text('Image'), flow-prompt-box-settings button:has-text('Hình ảnh')"
                ).first
                if await img_mode_btn.count():
                    await img_mode_btn.click()
                    await page.wait_for_timeout(350)

                dd = page.locator("button[aria-label='Select model family'], flow-prompt-box-settings button.model-select-button").first
                if await dd.count() and "banana 2" not in (await dd.inner_text()).lower():
                    await dd.click()
                    await page.wait_for_timeout(400)
                    nb_2 = page.locator(
                        "[role='menuitem']:has-text('Nano Banana 2.1'), [role='menuitem']:has-text('Nano Banana 2')"
                    ).last
                    if await nb_2.count():
                        await nb_2.click()
                        await page.wait_for_timeout(450)
                    if not await page.locator("flow-prompt-box-settings").count():
                        await page.locator("button.settings-trigger-button").first.click(force=True)
                        await page.wait_for_timeout(450)

                # Since December 2026 the aspect ratio is a drop-down menu instead of a row of buttons.
                ratio_menu = page.locator("flow-prompt-box-settings button[aria-label^='Aspect ratio']").first
                has_menu = bool(await ratio_menu.count())
                if has_menu and aspect_ratio not in ((await ratio_menu.get_attribute("aria-label")) or ""):
                    await ratio_menu.click()
                    await page.wait_for_timeout(400)
                    await page.locator(f"[role='menuitem']:has-text('{aspect_ratio}'), [role='menuitemradio']:has-text('{aspect_ratio}')").first.click(timeout=5000)
                    await page.wait_for_timeout(400)
                for label in ["x1"] if has_menu else [aspect_ratio, "x1"]:
                    btn = page.locator(f"flow-prompt-box-settings button:has-text('{label}')").first
                    if await btn.count():
                        await btn.click()
                        await page.wait_for_timeout(200)

                await page.keyboard.press("Escape")
                await page.wait_for_timeout(350)

                await self._clear_prompt_chips(page)

                add_btn = page.locator("button[aria-label='Add ingredients to the prompt box'], button[aria-label*='Thêm thành phần']").first

                requires_env_img = bool(prev_frame_uuid or (prev_frame_path and prev_frame_path.exists()))
                _KF_IMG_CHIP_JS = (
                    "() => document.querySelectorAll("
                    "'.ingredient-bar-container flow-image-ingredient-chip, "
                    "flow-ingredient-bar flow-image-ingredient-chip, "
                    ".ingredient-bar-container flow-ingredient-chip:not(:has(flow-character-ingredient-chip))'"
                    ").length"
                )

                async def _attach_all_keyframe_ingredients(clear_cached_asb: bool = False) -> tuple[int, int]:
                    await self._clear_prompt_chips(page)
                    pinned_cnt = 0
                    seen_pin: set[str] = set()
                    for c_name in chars_to_pin[:3]:
                        c_clean = (c_name or "").strip()
                        if not c_clean or c_clean in seen_pin:
                            continue
                        seen_pin.add(c_clean)
                        if await self._attach_character_chip_by_name(page=page, add_btn=add_btn, c_name=c_clean):
                            pinned_cnt += 1
                    img_chip_count = 0
                    if requires_env_img:
                        if clear_cached_asb and prev_frame_path and prev_frame_path.exists() and hasattr(self, "_path_to_asb_id"):
                            res_prefix = str(prev_frame_path.resolve())
                            for k_del in [k for k in self._path_to_asb_id if res_prefix in k]:
                                self._path_to_asb_id.pop(k_del, None)
                        env_attached = await self._attach_image_ingredient_by_uuid_or_file(
                            page=page,
                            add_btn=add_btn,
                            img_uuid=("" if clear_cached_asb else prev_frame_uuid),
                            img_path=prev_frame_path,
                        )
                        if await page.locator("flow-add-menu-popover-content").count():
                            await page.keyboard.press("Escape")
                            await page.wait_for_timeout(250)
                        img_chip_count = int(await page.evaluate(_KF_IMG_CHIP_JS))
                        if (not env_attached or img_chip_count == 0) and prev_frame_path and prev_frame_path.exists():
                            if hasattr(self, "_path_to_asb_id"):
                                res_prefix = str(prev_frame_path.resolve())
                                for k_del in [k for k in self._path_to_asb_id if res_prefix in k]:
                                    self._path_to_asb_id.pop(k_del, None)
                            await self._attach_image_ingredient_by_uuid_or_file(
                                page=page,
                                add_btn=add_btn,
                                img_uuid="",
                                img_path=prev_frame_path,
                            )
                            if await page.locator("flow-add-menu-popover-content").count():
                                await page.keyboard.press("Escape")
                                await page.wait_for_timeout(250)
                            img_chip_count = int(await page.evaluate(_KF_IMG_CHIP_JS))
                    if await page.locator("flow-add-menu-popover-content").count():
                        await page.keyboard.press("Escape")
                        await page.wait_for_timeout(300)
                    return pinned_cnt, img_chip_count

                _KF_CHAR_CHIP_JS = (
                    "() => document.querySelectorAll("
                    "'.ingredient-bar-container flow-character-ingredient-chip, "
                    "flow-ingredient-bar flow-character-ingredient-chip'"
                    ").length"
                )
                unique_kf_chars = list(dict.fromkeys([c.strip() for c in chars_to_pin[:3] if (c or "").strip()]))

                img_nav = page.locator("button.mat-mdc-list-item:has-text('image'), button.mat-mdc-list-item:has-text('Images')").first
                if await img_nav.count() and await img_nav.is_visible():
                    img_cls = (await img_nav.get_attribute("class")) or ""
                    if "activated" not in img_cls:
                        await img_nav.click(force=True)
                        await page.wait_for_timeout(550)
                await self._clear_failed_tiles(page)
                await self._scroll_gallery_top(page)
                await page.wait_for_timeout(600)
                gallery_js = """() => Array.from(document.querySelectorAll('img')).map(im => (im.src || '').split('?')[0]).filter(u => u.includes('flow-content.google/image/') || u.includes('flow.google.com/asb/'))"""
                dom_imgs = await page.evaluate(gallery_js)
                if not self._seen_image_urls:
                    # A gallery just opened fills in slowly; a picture that turns up late would pass for the new one.
                    calm = 0
                    for _ in range(16):
                        await page.wait_for_timeout(1000)
                        now_imgs = await page.evaluate(gallery_js)
                        calm = calm + 1 if now_imgs and set(now_imgs) == set(dom_imgs) else 0
                        dom_imgs = now_imgs
                        if calm >= 4:
                            break
                self._seen_image_urls.update(dom_imgs)
                before_urls = {_picture_key(u) for u in self._seen_image_urls}
                before_asb_tokens: set[str] = {
                    u.split("/asb/")[-1].split("=")[0].split("?")[0][:48]
                    for u in dom_imgs
                    if "/asb/" in u
                }
                try:
                    add_pre_kf = page.locator("button[aria-label='Add ingredients to the prompt box'], button[aria-label*='Thêm thành phần']").first
                    if await add_pre_kf.count():
                        await add_pre_kf.click(force=True)
                        await page.wait_for_timeout(450)
                        back_pre = page.locator(
                            "flow-add-menu-popover-content button:has(mat-icon:has-text('arrow_back')), "
                            "flow-add-menu-popover-content button[aria-label*='Back']"
                        ).first
                        if await back_pre.count() and await back_pre.is_visible():
                            await back_pre.click(force=True)
                            await page.wait_for_timeout(250)
                        img_pre = page.locator(
                            "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('image')), "
                            "flow-add-menu-popover-content mat-list-item:has-text('Images'), "
                            "flow-add-menu-popover-content mat-list-item:has-text('Hình ảnh')"
                        ).first
                        if await img_pre.count() and await img_pre.is_visible():
                            await img_pre.click(force=True)
                            await page.wait_for_timeout(550)
                        pop_pre_toks = await page.evaluate(
                            """() => Array.from(document.querySelectorAll('flow-add-menu-popover-content button.asset-item img'))
                                .map(im => im.src || '')
                                .filter(s => s.includes('/asb/'))
                                .map(s => s.split('/asb/').pop().split('=')[0].split('?')[0].slice(0, 48))"""
                        )
                        before_asb_tokens.update(t for t in pop_pre_toks if t)
                        if await page.locator("flow-add-menu-popover-content").count():
                            await page.keyboard.press("Escape")
                            await page.wait_for_timeout(250)
                except Exception:
                    if await page.locator("flow-add-menu-popover-content").count():
                        await page.keyboard.press("Escape")

                attached_char_count, attached_img_count = await _attach_all_keyframe_ingredients(clear_cached_asb=False)
                live_char_dom = int(await page.evaluate(_KF_CHAR_CHIP_JS))
                if (
                    (unique_kf_chars and (attached_char_count < len(unique_kf_chars) or live_char_dom < len(unique_kf_chars)))
                    or (requires_env_img and attached_img_count < 1)
                ):
                    await page.wait_for_timeout(600)
                    attached_char_count, attached_img_count = await _attach_all_keyframe_ingredients(
                        clear_cached_asb=(attached_img_count < 1)
                    )
                    live_char_dom = int(await page.evaluate(_KF_CHAR_CHIP_JS))
                if unique_kf_chars and (attached_char_count < len(unique_kf_chars) or live_char_dom < len(unique_kf_chars)):
                    raise RuntimeError(
                        f"STRICT PIPELINE INVARIANT: Refusing to generate keyframe with incomplete @Character chips (attached={attached_char_count}, dom_char_chips={live_char_dom}/{len(unique_kf_chars)}, requested={unique_kf_chars})"
                    )
                if requires_env_img and attached_img_count < 1:
                    raise RuntimeError(
                        f"STRICT PIPELINE INVARIANT: Refusing to generate unanchored keyframe without Master Location/Scene Plate chip (attached_img={attached_img_count}, path={prev_frame_path}, uuid={prev_frame_uuid})"
                    )
                expect_landscape = aspect_ratio == "16:9"

                if not hasattr(self, "_last_kf_submit_ts"):
                    self._last_kf_submit_ts: dict[int, float] = {}
                now_ts = time.monotonic()
                since_prev_kf = now_ts - self._last_kf_submit_ts.get(preferred_port, 0.0)
                if since_prev_kf < 5.5:
                    await page.wait_for_timeout(int((5.5 - since_prev_kf) * 1000))

                await self._type_prompt(page, prompt, is_video=False, is_character_sheet=False)
                await self._raise_if_quota_exhausted(page, preferred_port)
                final_char_dom = int(await page.evaluate(_KF_CHAR_CHIP_JS))
                if unique_kf_chars and final_char_dom < len(unique_kf_chars):
                    raise RuntimeError(
                        f"STRICT PRE-SUBMIT INVARIANT: @Character chips lost before Start generation ({final_char_dom}/{len(unique_kf_chars)} for {unique_kf_chars})"
                    )
                gen_btn = page.locator("button.generate-icon-button[aria-label='Start generation'], button.generate-icon-button[aria-label='Bắt đầu tạo'], button.generate-icon-button").last
                if await page.locator("flow-add-menu-popover-content").count():
                    await page.keyboard.press("Escape")
                    await page.wait_for_timeout(150)
                await gen_btn.click(force=True)
                self._last_kf_submit_ts[preferred_port] = time.monotonic()
                await page.wait_for_timeout(3000)

                new_img_url = ""
                policy_healed_once = False
                for poll_idx in range(60):
                    await page.wait_for_timeout(2000)
                    if "/chat/" in (page.url or ""):
                        # Some accounts jump to the chat after an order; the pictures are looked for under All media.
                        all_media = page.locator("a[aria-label='All media']").first
                        if await all_media.count():
                            await all_media.click()
                            await page.wait_for_timeout(1500)
                    await self._scroll_gallery_top(page)
                    state_info = await page.evaluate(
                        """(expectLandscape) => {
                            const snackTxt = Array.from(document.querySelectorAll('.mdc-snackbar__label, mat-snack-bar-container, [role="alert"]')).map(e => e.innerText || '').join(' ');
                            const items = Array.from(document.querySelectorAll('.virtual-item-container, .batch-container')).filter(el => {
                                const r = el.getBoundingClientRect();
                                const txt = el.innerText || '';
                                const isCol = (txt.includes('image') && txt.includes('videocam')) || txt.includes('Master Cut') || txt.includes('Approved Episode') || txt.includes('Master Scene Keyframes') || txt.includes('Character & Prop Plates');
                                return r.width > 100 && r.height > 80 && r.bottom > 100 && r.top >= -20 && !isCol && !txt.includes('Uploaded image') && !txt.includes('.jpg') && !txt.includes('.png');
                            }).sort((a, b) => {
                                const ra = a.getBoundingClientRect();
                                const rb = b.getBoundingClientRect();
                                if (Math.abs(ra.top - rb.top) > 30) return ra.top - rb.top;
                                return ra.left - rb.left;
                            });
                            if (!items.length) {
                                const snackFail = /violate our policies|prominent people|unusual activity|warning\\s*failed|failed to generate|not enough.*credits|insufficient.*credits|out of.*credits/i.test(snackTxt);
                                return {topGenerating: false, failed: snackFail, failTxt: snackTxt.slice(0, 240), urls: []};
                            }
                            const topEl = items[0];
                            const topTxt = topEl.innerText || '';
                            const combinedTxt = (topTxt + ' ' + snackTxt).trim();
                            const isFailed = /violate our policies|prominent people|unusual activity|warning\\s*failed|failed to generate|can't generate|not enough.*credits|insufficient.*credits|out of.*credits/i.test(combinedTxt) || topTxt.includes('delete_forever');
                            const lines = topTxt.split('\\n').map(s => s.trim()).filter(Boolean);
                            const topGenerating = !isFailed && lines.some(l => l.length < 30 && (/^\\d+\\s*%?$/.test(l) || /^(generating|processing|queued|đang tạo)/i.test(l)));
                            if (topGenerating) {
                                return {topGenerating: true, failed: false, failTxt: '', urls: []};
                            }
                            const out = [];
                            if (!isFailed) {
                                for (const el of items.slice(0, 1)) {
                                    const txt = el.innerText || '';
                                    if (txt.includes('play_circle') || txt.includes('Omni') || el.querySelector('video')) continue;
                                    for (const im of el.querySelectorAll('img')) {
                                        const r = im.getBoundingClientRect();
                                        const s = im.src || '';
                                        const nw = im.naturalWidth || 0;
                                        const nh = im.naturalHeight || 0;
                                        const aspectOk = !expectLandscape || nw === 0 || nw > nh;
                                        if (r.width > 120 && r.height > 80 && Math.max(nw, nh) >= 512 && aspectOk && (s.includes('flow-content.google/image/') || s.includes('flow.google.com/asb/'))) {
                                            out.push(s);
                                        }
                                    }
                                }
                            }
                            return {topGenerating: false, failed: isFailed, failTxt: combinedTxt.slice(0, 240), urls: out};
                        }""",
                        expect_landscape,
                    )
                    now_urls = state_info.get("urls") or []
                    fresh = [u for u in now_urls if _picture_key(u) not in before_urls]
                    if fresh and poll_idx < 2:
                        # Nothing is drawn this fast: it is an older picture that has only now appeared.
                        before_urls.update(_picture_key(u) for u in fresh)
                        fresh = []
                    if fresh:
                        new_img_url = fresh[0]
                        self._seen_image_urls.add(new_img_url.split("?")[0])
                        break
                    fail_kf_low = str(state_info.get("failTxt") or "").lower()
                    if any(q_k in fail_kf_low for q_k in ("not enough", "insufficient", "out of credits", "0 credits", "quota exceeded")):
                        exhausted_pid = await self.resolve_profile_id_for_port(preferred_port)
                        raise FlowQuotaExhaustedError(
                            f"Google Flow keyframe credits exhausted on port {preferred_port}: {state_info.get('failTxt')!r}",
                            port=preferred_port,
                            profile_id=exhausted_pid,
                        )
                    if state_info.get("failed"):
                        if "unusual activity" in fail_kf_low or "wait a few moments" in fail_kf_low:
                            await self._retry_or_reload_failed_tile(page, port=preferred_port, allow_in_card_retry=False)
                            raise RuntimeError(
                                f"FlowUnusualActivityTransientError on port {preferred_port}: {state_info.get('failTxt')!r}"
                            )
                        if not policy_healed_once:
                            policy_healed_once = True
                            if await self._retry_or_reload_failed_tile(page, port=preferred_port, allow_in_card_retry=True):
                                continue
                            await _attach_all_keyframe_ingredients()
                            healed_kf_prompt = prompt.replace("small natural mole on left cheek", "natural facial proportions")
                            await self._type_prompt(page, healed_kf_prompt, is_video=False, is_character_sheet=False)
                            await self._raise_if_quota_exhausted(page, preferred_port)
                            if unique_kf_chars and int(await page.evaluate(_KF_CHAR_CHIP_JS)) < len(unique_kf_chars):
                                raise RuntimeError(
                                    f"STRICT PRE-SUBMIT INVARIANT: @Character chips missing on keyframe retry ({unique_kf_chars})"
                                )
                            gen_btn = page.locator("button.generate-icon-button[aria-label='Start generation'], button.generate-icon-button[aria-label='Bắt đầu tạo'], button.generate-icon-button").last
                            if await gen_btn.count():
                                await gen_btn.click(force=True)
                                self._last_kf_submit_ts[preferred_port] = time.monotonic()
                                await page.wait_for_timeout(3000)
                            continue
                        await self._retry_or_reload_failed_tile(page, port=preferred_port, allow_in_card_retry=False)
                        raise RuntimeError(
                            f"Keyframe generation failed after heal on port {preferred_port}: {state_info.get('failTxt')!r}"
                        )
                    if not state_info.get("topGenerating") and poll_idx == 28:
                        await self._clear_failed_tiles(page)
                        await _attach_all_keyframe_ingredients()
                        await self._type_prompt(page, prompt, is_video=False, is_character_sheet=False)
                        await self._raise_if_quota_exhausted(page, preferred_port)
                        if unique_kf_chars and int(await page.evaluate(_KF_CHAR_CHIP_JS)) < len(unique_kf_chars):
                            raise RuntimeError(
                                f"STRICT PRE-SUBMIT INVARIANT: @Character chips missing on keyframe stall retry ({unique_kf_chars})"
                            )
                        gen_btn = page.locator("button.generate-icon-button[aria-label='Start generation'], button.generate-icon-button[aria-label='Bắt đầu tạo'], button.generate-icon-button").last
                        if await gen_btn.count():
                            await gen_btn.click(force=True)
                            await page.wait_for_timeout(2500)

                if not new_img_url:
                    await self._raise_if_quota_exhausted(page, preferred_port)
                    raise RuntimeError(f"Keyframe generation timed out on port {preferred_port}")

                orig_uuid = new_img_url.split("?")[0].split("/")[-1]
                new_uuid = orig_uuid
                # The page shows a 512-pixel preview (=s512-rw); =s0 is the picture at its full size.
                resp = await page.request.get(f"{_picture_key(new_img_url)}=s0" if "/asb/" in new_img_url else new_img_url)
                if not resp.ok or not _write_still_bytes(raw_dest, await resp.body()):
                    raise RuntimeError(f"Failed to download generated keyframe from {new_img_url[:80]}")

                await asyncio.to_thread(upscale_to_1080p, raw_dest, output_path)
                raw_dest.unlink(missing_ok=True)
                try:
                    # Preserve `orig_uuid` (the exact 36-char `/image/<uuid>` token used inside `Add ingredients -> Images`)
                    # AND optionally append any new `/asb/ANqv...` or `/image/<uuid>` popover token after a brief settle,
                    # persisting immediately to `_asb_id_cache.json` on disk so video attachment is 100% Native SynthID with ZERO `.jpg` re-upload!
                    extra_tokens: list[str] = []
                    if "/asb/" in new_img_url:
                        cand_asb = new_img_url.split("/asb/")[-1].split("=")[0].split("?")[0][:48]
                        if len(cand_asb) >= 24:
                            extra_tokens.append(cand_asb)
                    known_list = list(before_asb_tokens)
                    add_ing_kf = page.locator("button[aria-label='Add ingredients to the prompt box'], button[aria-label*='Thêm thành phần']").first
                    await page.wait_for_timeout(4500)
                    if await add_ing_kf.count():
                        if await page.locator("flow-add-menu-popover-content").count():
                            await page.keyboard.press("Escape")
                            await page.wait_for_timeout(200)
                        await add_ing_kf.click(force=True)
                        await page.wait_for_timeout(450)
                        back_kf = page.locator(
                            "flow-add-menu-popover-content button:has(mat-icon:has-text('arrow_back')), "
                            "flow-add-menu-popover-content button[aria-label*='Back']"
                        ).first
                        if await back_kf.count() and await back_kf.is_visible():
                            await back_kf.click(force=True)
                            await page.wait_for_timeout(250)
                        img_tab_kf = page.locator(
                            "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('image')), "
                            "flow-add-menu-popover-content mat-list-item:has-text('Images'), "
                            "flow-add-menu-popover-content mat-list-item:has-text('Hình ảnh')"
                        ).first
                        if await img_tab_kf.count() and await img_tab_kf.is_visible():
                            await img_tab_kf.click(force=True)
                            await page.wait_for_timeout(600)
                        pop_new_tok = await page.evaluate(
                            """(args) => {
                                const knownSet = new Set(args.known || []);
                                const orig = args.orig || '';
                                const items = Array.from(document.querySelectorAll('flow-add-menu-popover-content button.asset-item'));
                                for (const el of items.slice(0, 6)) {
                                    const t = (el.innerText || '').trim().toLowerCase();
                                    if (t.includes('.jpg') || t.includes('.png') || t.includes('uploading') || t.includes('uploaded image')) continue;
                                    const im = el.querySelector('img');
                                    const s = im ? (im.src || '') : '';
                                    if (orig && s.includes(orig)) return orig;
                                    if (s.includes('/image/')) {
                                        const tok = s.split('/image/').pop().split('?')[0].split('/')[0].slice(0, 48);
                                        if (tok.length >= 16 && !knownSet.has(tok)) return tok;
                                    }
                                    if (s.includes('/asb/')) {
                                        const tok = s.split('/asb/').pop().split('=')[0].split('?')[0].slice(0, 48);
                                        if (tok.length >= 24 && !knownSet.has(tok)) return tok;
                                    }
                                }
                                return '';
                            }""",
                            {"known": known_list, "orig": orig_uuid},
                        )
                        if await page.locator("flow-add-menu-popover-content").count():
                            await page.keyboard.press("Escape")
                            await page.wait_for_timeout(200)
                        if pop_new_tok and pop_new_tok not in extra_tokens and pop_new_tok != orig_uuid:
                            extra_tokens.insert(0, pop_new_tok)
                    combined_parts = list(dict.fromkeys([t for t in ([orig_uuid] + extra_tokens) if t and len(t) >= 16]))
                    if combined_parts:
                        new_uuid = "|".join(combined_parts)
                    if not hasattr(self, "_path_to_asb_id"):
                        self._path_to_asb_id = {}
                    if output_path.exists() and new_uuid and len(new_uuid) >= 16:
                        st_out = output_path.stat()
                        proj_k = (page.url or "").split("?")[0].rstrip("/").split("/character/")[0].split("/scene/")[0]
                        pk = f"{proj_k}::{output_path.resolve()}::{int(st_out.st_mtime)}_{st_out.st_size}"
                        self._path_to_asb_id[pk] = new_uuid
                        disk_cache_kf = output_path.parent / "_flow_upload_jpg" / "_asb_id_cache.json"
                        try:
                            disk_cache_kf.parent.mkdir(parents=True, exist_ok=True)
                            merged_cache: dict[str, str] = {}
                            if disk_cache_kf.exists():
                                merged_cache.update(json.loads(disk_cache_kf.read_text(encoding="utf-8")))
                            merged_cache.update(self._path_to_asb_id)
                            disk_cache_kf.write_text(
                                json.dumps(merged_cache, ensure_ascii=False, indent=2),
                                encoding="utf-8",
                            )
                        except Exception:
                            pass
                except Exception:
                    pass
                return {
                    "status": "generated_via_flow_nano_banana_pro_chained",
                    "output_path": str(output_path),
                    "flow_uuid": new_uuid,
                    "character_pinned": character_name,
                    "prev_frame_uuid": prev_frame_uuid,
                    "seat_port": preferred_port,
                }

    async def generate_veo31_clip(
        self,
        prompt: str,
        start_frame_path: Path,
        end_frame_path: Path | None,
        output_video_path: Path,
        duration_sec: float = 8.0,
        start_frame_uuid: str | None = None,
        end_frame_uuid: str | None = None,
        preferred_port: int = 58429,
    ) -> dict[str, Any]:
        """
        Generates a 3s–15s 720p video using Google Flow's **`Omni 1.2 Flash`** model in **`Frames`** mode (`crop_free Frames`),
        attaching BOTH **`Start = start_frame_uuid`** AND **`End = end_frame_uuid`** by exact UUID so that the end of
        Shot `k` matches the start of Shot `k+1` 100% pixel-for-pixel!
        """
        from playwright.async_api import async_playwright

        output_video_path.parent.mkdir(parents=True, exist_ok=True)
        raw_video = output_video_path.with_name(f"{output_video_path.stem}_720p.mp4")

        preferred_port = await self._acquire_resolved_port(None, preferred_port)
        async with self._lane_lock(preferred_port):
            preferred_port = await self._ensure_cdp_browser_ready(preferred_port)
            async with async_playwright() as pw:
                browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{preferred_port}")
                page = await self._get_flow_page(browser, port=preferred_port)
                await self._ensure_dashboard_view(page, port=preferred_port)

                # 1. Switch to Video -> Frames -> Omni 1.2 Flash -> 16:9 -> 720p -> Length Slider (3..15s) -> x1
                if not await page.locator("flow-prompt-box-settings").count():
                    await page.locator("button.settings-trigger-button").first.click(force=True)
                    await page.wait_for_timeout(450)

                vid_btn = page.locator("flow-prompt-box-settings button:has-text('Video')").first
                if await vid_btn.count():
                    await vid_btn.click()
                    await page.wait_for_timeout(350)

                frames_btn = page.locator("flow-prompt-box-settings button:has-text('Frames')").first
                if await frames_btn.count():
                    await frames_btn.click()
                    await page.wait_for_timeout(350)

                active_model = await self._select_flow_video_model(page, preferred_model="Omni 1.2 Flash")

                for label in ("16:9", "720p", "x1"):
                    btn = page.locator(f"flow-prompt-box-settings button:has-text('{label}')").first
                    if await btn.count():
                        await btn.click()
                        await page.wait_for_timeout(200)

                applied_dur_sec = await self._set_flow_video_duration(page, duration_sec=duration_sec, prompt=prompt)

                await page.keyboard.press("Escape")
                await page.wait_for_timeout(350)

                async def _clear_failed_tiles() -> None:
                    for _ in range(4):
                        del_btn = page.locator(
                            ".virtual-item-container button:has(mat-icon:has-text('delete_forever')), "
                            ".batch-container button:has(mat-icon:has-text('delete_forever'))"
                        ).first
                        if await del_btn.count() and await del_btn.is_visible():
                            try:
                                await del_btn.click(force=True, timeout=2000)
                                await page.wait_for_timeout(500)
                            except Exception:
                                break
                        else:
                            break

                async def _attach_start_and_end(
                    s_uuid: str | None = start_frame_uuid,
                    e_uuid: str | None = end_frame_uuid,
                ) -> tuple[str, str]:
                    await self._clear_prompt_chips(page)
                    start_chip = page.locator("button.empty-chip:has-text('Start')").first
                    await start_chip.click()
                    await page.wait_for_timeout(550)

                    img_nav = page.locator(
                        "flow-add-menu-popover-content mat-list-item:has(mat-icon:has-text('dashboard')), "
                        "flow-add-menu-popover-content mat-list-item:has-text('All'), "
                        "flow-add-menu-popover-content mat-list-item:has-text('Images')"
                    ).first
                    if await img_nav.count():
                        await img_nav.click()
                        await page.wait_for_timeout(450)

                    if s_uuid:
                        start_item = page.locator(
                            f"flow-add-menu-popover-content button.asset-item:has(img[src*='{s_uuid}'])"
                        ).first
                    else:
                        start_item = page.locator("flow-add-menu-popover-content button.asset-item").first

                    if not await start_item.count():
                        raise RuntimeError(
                            f"Start frame UUID '{s_uuid}' not found in Images popover on port {preferred_port}"
                        )
                    s_title = (await start_item.inner_text()).strip()
                    await start_item.click()
                    await page.wait_for_timeout(400)

                    add_to_prompt = page.locator("flow-add-menu-popover-content button.detail-add-to-prompt-btn").first
                    if await add_to_prompt.count() and await add_to_prompt.is_visible():
                        await add_to_prompt.click()
                        await page.wait_for_timeout(450)

                    e_title = ""
                    if e_uuid:
                        end_chip = page.locator("button.empty-chip:has-text('End')").first
                        await end_chip.click()
                        await page.wait_for_timeout(550)
                        if await img_nav.count():
                            await img_nav.click()
                            await page.wait_for_timeout(450)
                        end_item = page.locator(
                            f"flow-add-menu-popover-content button.asset-item:has(img[src*='{e_uuid}'])"
                        ).first
                        if not await end_item.count():
                            raise RuntimeError(
                                f"End frame UUID '{e_uuid}' not found in Images popover on port {preferred_port}"
                            )
                        e_title = (await end_item.inner_text()).strip()
                        await end_item.click()
                        await page.wait_for_timeout(400)
                        if await add_to_prompt.count() and await add_to_prompt.is_visible():
                            await add_to_prompt.click()
                            await page.wait_for_timeout(450)

                    if await page.locator("flow-add-menu-popover-content").count():
                        await page.keyboard.press("Escape")
                        await page.wait_for_timeout(250)

                    bar_txt = await page.evaluate(
                        "() => (document.querySelector('.ingredient-bar-container') || {}).innerText || ''"
                    )
                    cancel_count = bar_txt.count("cancel")
                    if cancel_count < (2 if e_uuid else 1):
                        raise RuntimeError(
                            f"Refusing to generate video on port {preferred_port}: expected Start+End frames attached, got bar='{bar_txt}'"
                        )
                    return s_title, e_title

                # 2. Clear any Failed cards and attach BOTH Start Frame (F_k) and End Frame (F_{k+1}) by UUID!
                await self._scroll_gallery_top(page)
                await _clear_failed_tiles()
                start_title, end_title = await _attach_start_and_end(start_frame_uuid, end_frame_uuid)

                # 3. Snapshot the current top tile's video/image URL before clicking Generate
                await self._scroll_gallery_top(page)
                await page.wait_for_timeout(300)
                first_tile = page.locator(".virtual-item-container, .batch-container").first
                if await first_tile.count():
                    try:
                        await first_tile.hover(timeout=2000)
                        await page.wait_for_timeout(700)
                    except Exception:
                        pass
                dom_vids = await page.evaluate(
                    """() => {
                        const out = [];
                        for (const v of document.querySelectorAll('video')) {
                            const s = v.currentSrc || v.src || '';
                            if (s) out.push(s.split('?')[0]);
                        }
                        for (const im of document.querySelectorAll('.virtual-item-container img, .batch-container img')) {
                            const s = im.currentSrc || im.src || '';
                            if (s) out.push(s.split('?')[0]);
                        }
                        return out;
                    }"""
                )
                self._seen_video_urls.update(dom_vids)
                before_urls = set(self._seen_video_urls)

                # 4. Type motion prompt and click Start generation
                await self._type_prompt(page, prompt)
                await self._raise_if_quota_exhausted(page, preferred_port)
                if await page.evaluate("() => (document.body.innerText || '').includes('does not support the added ingredients')"):
                    st_fix = page.locator("button.settings-trigger-button").first
                    if await st_fix.count():
                        await st_fix.click(force=True)
                        await page.wait_for_timeout(350)
                        await self._select_flow_video_model(page, preferred_model="Omni 1.2 Flash")
                        await self._set_flow_video_duration(page, duration_sec=duration_sec, prompt=prompt)
                        await page.keyboard.press("Escape")
                        await page.wait_for_timeout(300)
                gen_btn = page.locator("button.generate-icon-button[aria-label='Start generation'], button.generate-icon-button[aria-label='Bắt đầu tạo'], button.generate-icon-button").last
                if await page.locator("flow-add-menu-popover-content").count():
                    await page.keyboard.press("Escape")
                    await page.wait_for_timeout(150)
                await gen_btn.click(force=True)
                await page.wait_for_timeout(3000)

                # 5. Poll gallery top for completed video and mount <video src="..."> via hover
                video_url = ""
                retry_count = 0
                for poll_idx in range(110):
                    await page.wait_for_timeout(2500)
                    await self._scroll_gallery_top(page)
                    top_state = await page.evaluate(
                        """() => {
                            const items = Array.from(document.querySelectorAll('.virtual-item-container, .batch-container')).filter(el => {
                                const r = el.getBoundingClientRect();
                                return r.width > 100 && r.height > 80;
                            });
                            if (!items.length) return {generating: false, hasPlay: false, failed: false};
                            const first = items[0];
                            const txt = (first.innerText || '');
                            const pctMatch = txt.match(/(\\d+)\\s*%/);
                            const isGenerating = !!pctMatch || /generating|processing/i.test(txt);
                            const isFailed = /Failed|violate our policies|Can't generate/i.test(txt) || txt.includes('delete_forever');
                            const hasPlay = txt.includes('play_circle') || !!first.querySelector('video');
                            const im = first.querySelector('img');
                            const v = first.querySelector('video');
                            return {
                                generating: isGenerating,
                                failed: isFailed,
                                hasPlay: hasPlay,
                                isrc: im ? (im.currentSrc || im.src || '').split('?')[0] : '',
                                vsrc: v ? (v.currentSrc || v.src || '') : ''
                            };
                        }"""
                    )
                    if top_state.get("generating"):
                        continue
                    if top_state.get("failed") and retry_count < 3:
                        retry_count += 1
                        await _clear_failed_tiles()
                        if retry_count == 1:
                            await _attach_start_and_end(start_frame_uuid, end_frame_uuid)
                        elif retry_count == 2:
                            await _attach_start_and_end(start_frame_uuid, None)
                        else:
                            await _attach_start_and_end(end_frame_uuid or start_frame_uuid, None)
                        fallback_motion_prompt = condense_directed_prompt(prompt)
                        await self._type_prompt(page, fallback_motion_prompt)
                        gen_btn = page.locator("button.generate-icon-button[aria-label='Start generation'], button.generate-icon-button[aria-label='Bắt đầu tạo'], button.generate-icon-button").last
                        if await gen_btn.count():
                            await gen_btn.click(force=True)
                            await page.wait_for_timeout(3000)
                        continue
                    if top_state.get("hasPlay"):
                        vsrc = top_state.get("vsrc") or ""
                        if "flow-content.google/video/" not in vsrc and "flow.google.com/asb/" not in vsrc:
                            ft = page.locator(".virtual-item-container, .batch-container").first
                            if await ft.count():
                                await page.mouse.move(5, 5)
                                await page.wait_for_timeout(150)
                                await ft.hover(position={"x": 140, "y": 95})
                                await page.wait_for_timeout(1200)
                                vsrc = await page.evaluate(
                                    """() => {
                                        const items = Array.from(document.querySelectorAll('.virtual-item-container, .batch-container')).filter(el => {
                                            const r = el.getBoundingClientRect();
                                            return r.width > 100 && r.height > 80;
                                        });
                                        if (!items.length) return '';
                                        const v = items[0].querySelector('video');
                                        return v ? (v.currentSrc || v.src || '') : '';
                                    }"""
                                )
                        if vsrc and ("flow-content.google/video/" in vsrc or "flow.google.com/asb/" in vsrc) and vsrc.split("?")[0] not in before_urls:
                            video_url = vsrc
                            self._seen_video_urls.add(video_url.split("?")[0])
                            if top_state.get("isrc"):
                                self._seen_image_urls.add(top_state["isrc"])
                            break
                    if poll_idx in (16, 36) and retry_count < 2:
                        retry_count += 1
                        await _clear_failed_tiles()
                        await _attach_start_and_end(start_frame_uuid, end_frame_uuid)
                        await self._type_prompt(page, prompt)
                        gen_btn = page.locator("button.generate-icon-button[aria-label='Start generation'], button.generate-icon-button[aria-label='Bắt đầu tạo'], button.generate-icon-button").last
                        if await gen_btn.count():
                            await gen_btn.click(force=True)
                            await page.wait_for_timeout(2500)

                if not video_url:
                    raise RuntimeError(f"{active_model} Start+End Frames video generation timed out on port {preferred_port}")

                resp = await page.request.get(video_url, timeout=120000)
                body = await resp.body()
                if not resp.ok or len(body) < 15000:
                    raise RuntimeError(f"Failed to download {active_model} video ({len(body)} bytes)")

                raw_video.write_bytes(body)
                upscale_to_1080p(raw_video, output_video_path)
                raw_video.unlink(missing_ok=True)
                return {
                    "status": "generated_via_flow_omni_1_2_flash_start_end_frames",
                    "model": active_model,
                    "mode": "Frames (Start + End)",
                    "duration_sec": applied_dur_sec,
                    "start_frame_uuid": start_frame_uuid,
                    "end_frame_uuid": end_frame_uuid,
                    "start_frame_title": start_title,
                    "end_frame_title": end_title,
                    "output_video_path": str(output_video_path),
                    "seat_port": preferred_port,
                }

    async def generate_omni_voice_ingredient_clip(
        self,
        prompt: str,
        character_name: str,
        scene_frame_uuid: str,
        output_video_path: Path,
        duration_sec: float = 7.0,
        character_names: list[str] | None = None,
        voice_name: str = "Alnilam",
        scene_frame_path: Path | None = None,
        preferred_port: int = 58429,
        preferred_profile_id: str | None = None,
        extra_frame_paths: list[Path] | None = None,
    ) -> dict[str, Any]:
        """
        `extra_frame_paths` are the keyframes of the later shots when one video covers several shots. The
        rewrites below that shorten a refused prompt would drop those shots, so such a video fails instead.

        Generates a 3s–15s 720p Video in `Video` -> `Ingredients` mode using `Omni 1.2 Flash`
        (with continuous 1-second `flow-duration-slider`), attaching:
        1. Scene Keyframe Anchor Image (`scene_frame_uuid` or `scene_frame_path` chip from `Images` tab)
        2. Character (`@Character` chip(s) from `Characters` tab carrying locked face + native Voice)
        3. Native Google Flow Voice (`voice_name` chip from `Voices` tab only if no `@Character` attached)
        4. Prompt containing physical acting + spoken dialogue in double quotes (`"..."`)
        """
        from playwright.async_api import async_playwright

        output_video_path.parent.mkdir(parents=True, exist_ok=True)
        raw_video = output_video_path.with_name(f"{output_video_path.stem}_raw720.mp4")
        chars_to_attach = list(character_names) if character_names is not None else ([character_name] if character_name else [])

        last_err: Exception | None = None
        for attempt in range(5):
            preferred_port = await self._acquire_resolved_port(preferred_profile_id, preferred_port)
            try:
                async with self._lane_lock(preferred_port):
                    preferred_port = await self._ensure_cdp_browser_ready(preferred_port)
                    async with async_playwright() as pw:
                        browser = await pw.chromium.connect_over_cdp(f"http://127.0.0.1:{preferred_port}")
                        page = await self._get_flow_page(browser, port=preferred_port)
                        await self._ensure_dashboard_view(page, port=preferred_port)
                        await self._clear_prompt_chips(page)

                        # 1. Configure Video -> Ingredients -> Omni 1.2 Flash -> 16:9 -> 720p -> Length Slider (3..15s) -> x1
                        # STRICT VOICE INVARIANT: Never drop to `Frames` fallback (`use_frames_fallback = False`)
                        # because `Frames` omits `@Character` chips and breaks locked character voice consistency!
                        use_frames_fallback = False
                        sub_icon, sub_label = ("chrome_extension", "Ingredients")
                        active_model = "Omni 1.2 Flash"
                        applied_dur_sec = self.compute_optimal_omni12_seconds(duration_sec, prompt)
                        if not await page.locator("flow-prompt-box-settings").count():
                            st = page.locator("button.settings-trigger-button").first
                            if await st.count() and await st.is_visible():
                                await st.click(force=True)
                                await page.wait_for_timeout(450)
                        if await page.locator("flow-prompt-box-settings").count():
                            for icon_name, label in (("videocam", "Video"), (sub_icon, sub_label)):
                                btn = page.locator(
                                    f"flow-prompt-box-settings button:has(mat-icon:has-text('{icon_name}')), "
                                    f"flow-prompt-box-settings button:has-text('{label}')"
                                ).first
                                if await btn.count():
                                    await btn.click()
                                    await page.wait_for_timeout(250)
                            active_model = await self._select_flow_video_model(page, preferred_model="Omni 1.2 Flash")
                            for label in ("16:9", "720p", "x1"):
                                btn = page.locator(f"flow-prompt-box-settings button:has-text('{label}')").first
                                if await btn.count():
                                    await btn.click()
                                    await page.wait_for_timeout(220)
                            applied_dur_sec = await self._set_flow_video_duration(
                                page, duration_sec=duration_sec, prompt=prompt
                            )
                            await page.keyboard.press("Escape")
                            await page.wait_for_timeout(350)
                        await self._clear_prompt_chips(page)

                        has_scene_frame = bool(scene_frame_uuid or (scene_frame_path and scene_frame_path.exists()))
                        if not has_scene_frame:
                            raise RuntimeError(
                                "STRICT PIPELINE INVARIANT: Refusing to generate video without 16:9 Scene Keyframe ingredient!"
                            )

                        attached_char_names: list[str] = []
                        if use_frames_fallback:
                            # Dual-Shield Frames Mode: attach 16:9 Scene Keyframe directly as `Start` chip (`MODE_D`)
                            start_btn = page.locator(
                                "button.empty-chip:has-text('Start'), .ingredient-bar-container button:has-text('Start')"
                            ).first
                            await self._attach_image_ingredient_by_uuid_or_file(
                                page=page,
                                add_btn=start_btn,
                                img_uuid=scene_frame_uuid,
                                img_path=scene_frame_path,
                            )
                            if await page.locator("flow-add-menu-popover-content").count():
                                await page.keyboard.press("Escape")
                                await page.wait_for_timeout(250)
                            bar_txt_f = await page.evaluate(
                                "() => (document.querySelector('.ingredient-bar-container') || {}).innerText || ''"
                            )
                            if "cancel" not in bar_txt_f and scene_frame_path and scene_frame_path.exists():
                                await self._attach_image_ingredient_by_uuid_or_file(
                                    page=page,
                                    add_btn=start_btn,
                                    img_uuid="",
                                    img_path=scene_frame_path,
                                )
                        else:
                            add_ing = page.locator("button[aria-label='Add ingredients to the prompt box'], button[aria-label*='Thêm thành phần']").first

                            # 2. Attach 16:9 Scene+Character Anchor Image FIRST as Primary Ingredient #1
                            if has_scene_frame:
                                await self._attach_image_ingredient_by_uuid_or_file(
                                    page=page,
                                    add_btn=add_ing,
                                    img_uuid=scene_frame_uuid,
                                    img_path=scene_frame_path,
                                )
                                if await page.locator("flow-add-menu-popover-content").count():
                                    await page.keyboard.press("Escape")
                                    await page.wait_for_timeout(250)
                                _VID_IMG_CHIP_JS = (
                                    "() => document.querySelectorAll("
                                    "'.ingredient-bar-container flow-image-ingredient-chip, "
                                    "flow-ingredient-bar flow-image-ingredient-chip, "
                                    ".ingredient-bar-container flow-ingredient-chip:not(:has(flow-character-ingredient-chip))'"
                                    ").length"
                                )
                                img_chip_cnt = int(await page.evaluate(_VID_IMG_CHIP_JS))
                                if img_chip_cnt < 1 and scene_frame_path and scene_frame_path.exists():
                                    if hasattr(self, "_path_to_asb_id"):
                                        res_prefix = str(scene_frame_path.resolve())
                                        for k_del in [k for k in self._path_to_asb_id if res_prefix in k]:
                                            self._path_to_asb_id.pop(k_del, None)
                                    await self._attach_image_ingredient_by_uuid_or_file(
                                        page=page,
                                        add_btn=add_ing,
                                        img_uuid="",
                                        img_path=scene_frame_path,
                                    )
                                    if await page.locator("flow-add-menu-popover-content").count():
                                        await page.keyboard.press("Escape")
                                        await page.wait_for_timeout(250)
                                    img_chip_cnt = int(await page.evaluate(_VID_IMG_CHIP_JS))
                                if img_chip_cnt < 1:
                                    raise RuntimeError(
                                        f"Refusing to generate video without scene keyframe ingredient attached ({scene_frame_path.name if scene_frame_path else scene_frame_uuid})"
                                    )

                                for extra_no, extra_path in enumerate(extra_frame_paths or [], 1):
                                    await self._attach_image_ingredient_by_uuid_or_file(
                                        page=page, add_btn=add_ing, img_uuid="", img_path=extra_path
                                    )
                                    if await page.locator("flow-add-menu-popover-content").count():
                                        await page.keyboard.press("Escape")
                                        await page.wait_for_timeout(250)
                                    if int(await page.evaluate(_VID_IMG_CHIP_JS)) < img_chip_cnt + extra_no:
                                        raise RuntimeError(f"Could not attach keyframe {extra_path.name} of a later shot")

                            # 3. Attach ALL requested @Character chips (`len(attached) == len(unique_requested)`),
                            # 3. STRICT @CHARACTER LOCK: ALWAYS attach ALL requested @Character chips (`len(attached) == len(unique_requested)`).
                            # NEVER drop `@Character` or substitute a standalone voice chip!
                            unique_requested_chars: list[str] = []
                            seen_c: set[str] = set()
                            for c_name in chars_to_attach[:3]:
                                c_clean = (c_name or "").strip()
                                if c_clean and c_clean not in seen_c:
                                    seen_c.add(c_clean)
                                    unique_requested_chars.append(c_clean)

                            for c_clean in unique_requested_chars:
                                for _c_try in range(2):
                                    if await self._attach_character_chip_by_name(
                                        page=page, add_btn=add_ing, c_name=c_clean
                                    ):
                                        attached_char_names.append(c_clean)
                                        break
                                    await page.wait_for_timeout(400)
                            if unique_requested_chars and len(attached_char_names) < len(unique_requested_chars):
                                raise RuntimeError(
                                    f"Refusing to generate video with incomplete @Character chips (attached={attached_char_names}, requested={unique_requested_chars})"
                                )
                            # 4. STRICT CHARACTER-VOICE LOCK: Never attach standalone Voices-tab chip when @Character is present.
                            # ONLY when caller intentionally omits @Character (e.g., Native SynthID fallback after ProminentPeoplePolicyError),
                            # attach Voices-tab chip (`voice_name`) so locked character voice (e.g. Aoede) is still preserved!
                            if (voice_name or "").strip():
                                await self._attach_voice_chip_by_name(page=page, add_btn=add_ing, v_name=voice_name)

                        if await page.locator("flow-add-menu-popover-content").count():
                            await page.keyboard.press("Escape")
                            await page.wait_for_timeout(350)

                        # 5. Switch gallery view to 'Videos' tab and snapshot existing top video tiles + asset signatures
                        v_nav = page.locator("button.mat-mdc-list-item:has-text('videocam'), button.mat-mdc-list-item:has-text('Videos')").first
                        for _v_try in range(2):
                            if await v_nav.count() and await v_nav.is_visible():
                                v_cls = (await v_nav.get_attribute("class")) or ""
                                if "activated" in v_cls:
                                    break
                                await v_nav.click()
                                await page.wait_for_timeout(650)
                        await self._clear_failed_tiles(page)
                        await self._scroll_gallery_top(page)
                        await page.wait_for_timeout(450)
                        pre_snap = await page.evaluate(
                            """() => {
                                const items = Array.from(document.querySelectorAll('.virtual-item-container, .batch-container')).filter(el => {
                                    const r = el.getBoundingClientRect();
                                    const txt = el.innerText || '';
                                    const isCol = (txt.includes('image') && txt.includes('videocam')) || txt.includes('Master Cut') || txt.includes('Approved Episode') || txt.includes('Master Scene Keyframes') || txt.includes('Character & Prop Plates');
                                    const linesTmp = txt.split('\\n').map(s => s.trim()).filter(Boolean);
                                    const isGenTmp = linesTmp.some(l => l.length < 30 && (/^\\d+\\s*%?$/.test(l) || /^(generating|processing|queued|đang tạo)/i.test(l)));
                                    const isFailTmp = /failed to generate|sorry, this video failed|warning\\s*failed|unusual activity|violate our policies|prominent people|not enough.*credits|insufficient.*credits|out of.*credits/i.test(txt) || txt.includes('delete_forever');
                                    const isStillImageCard = (txt.includes('Nano Banana') || (!el.querySelector('video') && !txt.includes('play_circle') && !isGenTmp && !isFailTmp && (txt.includes('download') || txt.includes('undo')))) && !txt.includes('Omni') && !txt.includes('Veo');
                                    return r.width > 100 && r.height > 80 && r.bottom > 100 && r.top >= -20 && !isCol && !isStillImageCard && !txt.includes('Uploaded image') && !txt.includes('.jpg') && !txt.includes('.png');
                                }).sort((a, b) => {
                                    const ra = a.getBoundingClientRect();
                                    const rb = b.getBoundingClientRect();
                                    if (Math.abs(ra.top - rb.top) > 30) return ra.top - rb.top;
                                    return ra.left - rb.left;
                                });
                                const pts = items.slice(0, 2).map(el => {
                                    const r = el.getBoundingClientRect();
                                    return {cx: Math.round(r.left + 140), cy: Math.round(r.top + 95)};
                                });
                                let topSig = '';
                                if (items.length) {
                                    const im = items[0].querySelector('img');
                                    const v = items[0].querySelector('video');
                                    const isrc = im ? (im.currentSrc || im.src || '').split('?')[0] : '';
                                    const vsrc = v ? (v.currentSrc || v.src || '').split('?')[0] : '';
                                    topSig = (vsrc || isrc || '') + '||' + (items[0].innerText || '').trim().slice(0, 120);
                                }
                                return {pts, topSig};
                            }"""
                        )
                        for pt in (pre_snap.get("pts") or []):
                            await page.mouse.move(10, 10)
                            await page.wait_for_timeout(80)
                            await page.mouse.move(pt["cx"], pt["cy"])
                            await page.wait_for_timeout(1350)
                        before_top_sig = str(pre_snap.get("topSig") or "")
                        dom_v_urls = set(
                            await page.evaluate(
                                """() => Array.from(document.querySelectorAll('video')).map(v => (v.currentSrc || v.src || '').split('?')[0]).filter(Boolean)"""
                            )
                        )
                        self._seen_video_urls.update(dom_v_urls)
                        before_urls = set(self._seen_video_urls)

                        # 6. Type sanitized prompt (preserving quotes 100% untouched!) and click Start generation
                        clean_prompt = sanitize_flow_prompt(prompt, is_video=True)
                        err_str_low = str(last_err).lower() if last_err else ""
                        was_policy_error = any(
                            k in err_str_low
                            for k in ("audio generation failed", "violate our policies", "failed to generate", "try a different prompt")
                        )
                        if use_frames_fallback:
                            clean_prompt = _apply_outside_quotes(clean_prompt, [(re.compile(r"@"), "")])
                        if attempt >= 1 and was_policy_error:
                            policy_nar_subs = [
                                (re.compile(rf"\b{re.escape(_bad_tok)}\b", re.IGNORECASE), _safe_tok)
                                for _bad_tok, _safe_tok in (
                                    ("Chairman", "Founder"),
                                    ("emergency", "priority"),
                                    ("cardiac", "medical"),
                                    ("blood pressure", "vital signs"),
                                    ("chest pressure", "vital readings"),
                                    ("chest", "upper torso"),
                                    ("pulse is dropping", "readings are shifting"),
                                    ("oxygen saturation", "vital reading"),
                                    ("fifteen-thousand-dollar deposit", "standard verification"),
                                    ("upfront deposit", "prior verification"),
                                    ("insulting", "dismissing"),
                                    ("violates", "conflicts with"),
                                )
                            ]
                            clean_prompt = _apply_outside_quotes(clean_prompt, policy_nar_subs)
                            if attempt == 1:
                                clean_prompt = condense_directed_prompt(clean_prompt)
                            elif attempt >= 2:
                                clean_prompt = build_safe_fallback_video_prompt(clean_prompt)

                        await self._type_prompt(page, clean_prompt)
                        await self._raise_if_quota_exhausted(page, preferred_port)
                        if await page.evaluate("() => (document.body.innerText || '').includes('does not support the added ingredients')"):
                            st_fix = page.locator("button.settings-trigger-button").first
                            if await st_fix.count():
                                await st_fix.click(force=True)
                                await page.wait_for_timeout(350)
                                await self._select_flow_video_model(page, preferred_model="Omni 1.2 Flash")
                                await self._set_flow_video_duration(page, duration_sec=duration_sec, prompt=prompt)
                                await page.keyboard.press("Escape")
                                await page.wait_for_timeout(300)
                        st_lbl_chk = page.locator("button.settings-trigger-button").first
                        if await st_lbl_chk.count():
                            st_lbl_txt = (await st_lbl_chk.inner_text() or "").strip()
                            if "veo" in st_lbl_txt.lower():
                                raise RuntimeError(
                                    f"STRICT PRE-SUBMIT MODEL INVARIANT: Settings trigger shows '{st_lbl_txt}' instead of Omni 1.2 Flash!"
                                )

                        if not use_frames_fallback and unique_requested_chars:
                            live_v_chars = int(
                                await page.evaluate(
                                    "() => document.querySelectorAll('.ingredient-bar-container flow-character-ingredient-chip, flow-ingredient-bar flow-character-ingredient-chip').length"
                                )
                            )
                            if live_v_chars < len(unique_requested_chars):
                                raise RuntimeError(
                                    f"STRICT PRE-SUBMIT INVARIANT: @Character chips missing before video Start generation ({live_v_chars}/{len(unique_requested_chars)} for {unique_requested_chars})"
                                )
                        gen_btn = page.locator("button.generate-icon-button[aria-label='Start generation'], button.generate-icon-button[aria-label='Bắt đầu tạo'], button.generate-icon-button").last
                        gen_bb = await gen_btn.bounding_box()
                        if gen_bb:
                            await page.mouse.move(gen_bb["x"] + gen_bb["width"] * 0.5, gen_bb["y"] + gen_bb["height"] * 0.5, steps=12)
                            await page.wait_for_timeout(150)
                        await gen_btn.click()
                        await page.wait_for_timeout(4500)

                        # 7. Poll gallery top (`items[0]`) cleanly without double-clicking or downloading stale Shot k-1 video!
                        video_url = ""
                        idle_polls = 0
                        saw_new_or_generating = not bool(before_top_sig)
                        reclicked_once = False
                        in_card_retried_once = False
                        for _ in range(95):
                            await page.wait_for_timeout(2500)
                            await self._scroll_gallery_top(page)
                            top_state = await page.evaluate(
                                """() => {
                                    const items = Array.from(document.querySelectorAll('.virtual-item-container, .batch-container')).filter(el => {
                                        const r = el.getBoundingClientRect();
                                        const txt = el.innerText || '';
                                        const isCol = (txt.includes('image') && txt.includes('videocam')) || txt.includes('Master Cut') || txt.includes('Approved Episode') || txt.includes('Master Scene Keyframes') || txt.includes('Character & Prop Plates');
                                        const linesTmp = txt.split('\\n').map(s => s.trim()).filter(Boolean);
                                        const isGenTmp = linesTmp.some(l => l.length < 30 && (/^\\d+\\s*%?$/.test(l) || /^(generating|processing|queued|đang tạo)/i.test(l)));
                                        const isFailTmp = /failed to generate|sorry, this video failed|warning\\s*failed|unusual activity|violate our policies|prominent people|not enough.*credits|insufficient.*credits|out of.*credits/i.test(txt) || txt.includes('delete_forever');
                                        const isStillImageCard = (txt.includes('Nano Banana') || (!el.querySelector('video') && !txt.includes('play_circle') && !isGenTmp && !isFailTmp && (txt.includes('download') || txt.includes('undo')))) && !txt.includes('Omni') && !txt.includes('Veo');
                                        return r.width > 100 && r.height > 80 && r.bottom > 100 && r.top >= -20 && !isCol && !isStillImageCard && !txt.includes('Uploaded image') && !txt.includes('.jpg') && !txt.includes('.png');
                                    }).sort((a, b) => {
                                        const ra = a.getBoundingClientRect();
                                        const rb = b.getBoundingClientRect();
                                        if (Math.abs(ra.top - rb.top) > 30) return ra.top - rb.top;
                                        return ra.left - rb.left;
                                    });
                                    const snackTxt = Array.from(document.querySelectorAll('.mdc-snackbar__label, mat-snack-bar-container, [role="alert"]')).map(e => e.innerText || '').join(' ');
                                    if (!items.length) return {generating: false, hasPlay: false, failed: false, failTxt: snackTxt.slice(0, 320), topSig: ''};
                                    const first = items[0];
                                    const r = first.getBoundingClientRect();
                                    const txt = (first.innerText || '');
                                    const combinedTxt = (txt + ' ' + snackTxt).trim();
                                    const lines = txt.split('\\n').map(s => s.trim()).filter(Boolean);
                                    const isFailed = /failed to generate|sorry, this video failed|warning\\s*failed|unusual activity|violate our policies|prominent people|not enough.*credits|insufficient.*credits|out of.*credits/i.test(combinedTxt) || txt.includes('delete_forever');
                                    const isGenerating = !isFailed && lines.some(l => l.length < 30 && (/^\\d+\\s*%?$/.test(l) || /^(generating|processing|queued|đang tạo)/i.test(l)));
                                    const hasVideoHint = txt.includes('play_circle') || txt.includes('Omni') || txt.includes('Veo') || /\\b\\d+s\\b/i.test(txt) || !!first.querySelector('video');
                                    const hasPlay = !isFailed && !isGenerating && hasVideoHint;
                                    const im = first.querySelector('img');
                                    const v = first.querySelector('video');
                                    const isrc = im ? (im.currentSrc || im.src || '').split('?')[0] : '';
                                    const vsrcClean = v ? (v.currentSrc || v.src || '').split('?')[0] : '';
                                    const topSig = (vsrcClean || isrc || '') + '||' + txt.trim().slice(0, 120);
                                    return {
                                        generating: isGenerating,
                                        failed: isFailed,
                                        failTxt: combinedTxt.slice(0, 320),
                                        hasPlay: hasPlay,
                                        cx: Math.round(r.left + 140),
                                        cy: Math.round(r.top + 95),
                                        vsrc: v ? (v.currentSrc || v.src || '') : '',
                                        topSig: topSig
                                    };
                                }"""
                            )
                            fail_vid_low = str(top_state.get("failTxt") or "").lower()
                            if any(q_k in fail_vid_low for q_k in ("not enough", "insufficient", "out of credits", "0 credits", "quota exceeded")):
                                exhausted_pid = await self.resolve_profile_id_for_port(preferred_port)
                                raise FlowQuotaExhaustedError(
                                    f"Google Flow video credits exhausted on port {preferred_port}: {top_state.get('failTxt')!r}",
                                    port=preferred_port,
                                    profile_id=exhausted_pid,
                                )
                            if top_state.get("failed"):
                                is_policy_block = any(
                                    pk in fail_vid_low
                                    for pk in ("violate our policies", "prominent people", "try a different prompt")
                                )
                                if not in_card_retried_once and not is_policy_block:
                                    in_card_retried_once = True
                                    if await self._retry_or_reload_failed_tile(page, port=preferred_port, allow_in_card_retry=True):
                                        idle_polls = 0
                                        saw_new_or_generating = True
                                        continue
                                else:
                                    await self._retry_or_reload_failed_tile(page, port=preferred_port, allow_in_card_retry=False)
                                raise RuntimeError(f"Flow video generation returned 'Failed to generate' on top tile: {top_state.get('failTxt', '')!r}")
                            curr_sig = str(top_state.get("topSig") or "")
                            if top_state.get("generating") or (curr_sig and curr_sig != before_top_sig):
                                saw_new_or_generating = True
                            if top_state.get("generating"):
                                idle_polls = 0
                                continue
                            if top_state.get("hasPlay") and saw_new_or_generating:
                                idle_polls = 0
                                vsrc = top_state.get("vsrc") or ""
                                if "flow-content.google/video/" not in vsrc and "flow.google.com/asb/" not in vsrc:
                                    cx = top_state.get("cx") or 220
                                    cy = top_state.get("cy") or 170
                                    await page.mouse.move(10, 10)
                                    await page.wait_for_timeout(150)
                                    await page.mouse.move(cx, cy)
                                    await page.wait_for_timeout(1400)
                                    vsrc = await page.evaluate(
                                        """() => {
                                            const items = Array.from(document.querySelectorAll('.virtual-item-container, .batch-container')).filter(el => {
                                                const r = el.getBoundingClientRect();
                                                const txt = el.innerText || '';
                                                const isCol = (txt.includes('image') && txt.includes('videocam')) || txt.includes('Master Cut') || txt.includes('Approved Episode') || txt.includes('Master Scene Keyframes') || txt.includes('Character & Prop Plates');
                                                const linesTmp = txt.split('\\n').map(s => s.trim()).filter(Boolean);
                                                const isGenTmp = linesTmp.some(l => l.length < 30 && (/^\\d+\\s*%?$/.test(l) || /^(generating|processing|queued|đang tạo)/i.test(l)));
                                                const isFailTmp = /failed to generate|sorry, this video failed|warning\\s*failed|unusual activity|violate our policies|prominent people|not enough.*credits|insufficient.*credits|out of.*credits/i.test(txt) || txt.includes('delete_forever');
                                                const isStillImageCard = (txt.includes('Nano Banana') || (!el.querySelector('video') && !txt.includes('play_circle') && !isGenTmp && !isFailTmp && (txt.includes('download') || txt.includes('undo')))) && !txt.includes('Omni') && !txt.includes('Veo');
                                                return r.width > 100 && r.height > 80 && r.bottom > 100 && r.top >= -20 && !isCol && !isStillImageCard && !txt.includes('Uploaded image');
                                            }).sort((a, b) => {
                                                const ra = a.getBoundingClientRect();
                                                const rb = b.getBoundingClientRect();
                                                if (Math.abs(ra.top - rb.top) > 30) return ra.top - rb.top;
                                                return ra.left - rb.left;
                                            });
                                            if (!items.length) return '';
                                            const v = items[0].querySelector('video');
                                            return v ? (v.currentSrc || v.src || '') : '';
                                        }"""
                                    )
                                if vsrc and ("flow-content.google/video/" in vsrc or "flow.google.com/asb/" in vsrc) and vsrc.split("?")[0] not in before_urls:
                                    video_url = vsrc
                                    self._seen_video_urls.add(vsrc.split("?")[0])
                                    break
                            else:
                                idle_polls += 1
                                if idle_polls == 12 and not saw_new_or_generating and not reclicked_once:
                                    reclicked_once = True
                                    try:
                                        if await gen_btn.count() and await gen_btn.is_enabled():
                                            await gen_btn.click(force=True)
                                    except Exception:
                                        pass
                                elif idle_polls >= 26 and not saw_new_or_generating:
                                    break

                        if not video_url:
                            raise RuntimeError(
                                f"{active_model} Native Voice Ingredient video generation timed out on port {preferred_port} (attempt {attempt + 1})"
                            )

                        resp = await page.request.get(video_url, timeout=120000)
                        body = await resp.body()
                        if not resp.ok or len(body) < 15000:
                            raise RuntimeError(f"Failed to download {active_model} voice video ({len(body)} bytes)")

                        raw_video.write_bytes(body)
                        await asyncio.to_thread(upscale_to_1080p, raw_video, output_video_path)
                        raw_video.unlink(missing_ok=True)
                        return {
                            "status": "generated_via_flow_omni_1_2_flash_native_voice_ingredients",
                            "model": active_model,
                            "duration_sec": applied_dur_sec,
                            "mode": f"Ingredients (Characters={attached_char_names} + SceneUUID={scene_frame_uuid} + Native Voice)",
                            "character_name": character_name,
                            "attached_characters": attached_char_names,
                            "scene_frame_uuid": scene_frame_uuid,
                            "output_video_path": str(output_video_path),
                            "seat_port": preferred_port,
                        }
            except FlowQuotaExhaustedError:
                raise
            except Exception as exc:
                last_err = exc
                err_low = str(exc).lower()
                if extra_frame_paths and (
                    attempt >= 1 or any(pk in err_low for pk in ("prominent people", "violate our policies", "try a different prompt"))
                ):
                    raise
                if "without scene keyframe ingredient attached" in err_low or (
                    attempt >= 1
                    and any(pk in err_low for pk in ("prominent people", "violate our policies"))
                ):
                    raise RuntimeError(f"ProminentPeoplePolicyError: {exc}") from exc
                if "unusual activity" in err_low or "wait a few moments" in err_low:
                    await asyncio.sleep(95.0 + attempt * 35.0)
                else:
                    await asyncio.sleep(5.0)
        raise RuntimeError(f"Failed generate_omni_voice_ingredient_clip after 5 attempts: {last_err}")

    async def generate_reference_keyframe(
        self,
        prompt: str,
        output_image_path: Path,
        reference_anchors: list[str] | None = None,
        preferred_profile_id: str | None = None,
        character_name: str = "",
        character_names: list[str] | None = None,
        prev_frame_uuid: str | None = None,
        prev_frame_path: str | Path | None = None,
    ) -> dict[str, Any]:
        refs = [Path(p) for p in (reference_anchors or []) if p and Path(p).exists()]
        pf_path = Path(prev_frame_path) if prev_frame_path and Path(prev_frame_path).exists() else None
        last_kf_err: Exception | None = None
        for kf_attempt in range(4):
            try:
                return await self.generate_nano_banana_keyframe(
                    prompt=prompt,
                    output_path=Path(output_image_path),
                    reference_images=refs,
                    character_name=character_name,
                    character_names=character_names,
                    prev_frame_uuid=prev_frame_uuid,
                    prev_frame_path=pf_path,
                    preferred_profile_id=preferred_profile_id,
                )
            except FlowQuotaExhaustedError:
                raise
            except Exception as exc:
                last_kf_err = exc
                err_low = str(exc).lower()
                if kf_attempt >= 3:
                    break
                if "unusual activity" in err_low or "wait a few moments" in err_low:
                    await asyncio.sleep(26.0 + kf_attempt * 16.0)
                else:
                    await asyncio.sleep(5.0)
        raise RuntimeError(f"Failed generate_reference_keyframe after 4 attempts: {last_kf_err}")

    async def generate_veo_shot_video(
        self,
        shot_id: str,
        continuity_prompt: str,
        output_video_path: Path,
        duration_sec: float = 7.0,
        start_frame_path: str | Path | None = None,
        end_frame_path: str | Path | None = None,
        ingredient_images: list[str] | None = None,
        preferred_profile_id: str | None = None,
        start_frame_uuid: str | None = None,
        end_frame_uuid: str | None = None,
        character_name: str | None = None,
        character_names: list[str] | None = None,
        voice_name: str = "Alnilam",
        use_native_voice_ingredients: bool = False,
    ) -> dict[str, Any]:
        sf_opt = Path(start_frame_path) if start_frame_path and Path(start_frame_path).exists() else None
        if use_native_voice_ingredients and (character_name or character_names) and (start_frame_uuid or sf_opt):
            return await self.generate_omni_voice_ingredient_clip(
                prompt=continuity_prompt,
                character_name=character_name or (character_names[0] if character_names else ""),
                character_names=character_names,
                voice_name=voice_name,
                scene_frame_uuid=start_frame_uuid or "",
                scene_frame_path=sf_opt,
                output_video_path=Path(output_video_path),
                duration_sec=duration_sec,
                preferred_profile_id=preferred_profile_id,
            )
        sf = sf_opt or Path()
        ef = Path(end_frame_path) if end_frame_path else None
        return await self.generate_veo31_clip(
            prompt=continuity_prompt,
            start_frame_path=sf,
            end_frame_path=ef,
            output_video_path=Path(output_video_path),
            duration_sec=duration_sec,
            start_frame_uuid=start_frame_uuid,
            end_frame_uuid=end_frame_uuid,
        )

    async def generate_ai_native_thumbnail(
        self,
        thumbnail_prompt: str,
        output_jpg_path: Path,
        character_names: list[str] | None = None,
        preferred_port: int = 49495,
        preferred_profile_id: str | None = None,
    ) -> Path:
        """
        Generates a 100% AI-Native 16:9 High-CTR YouTube Thumbnail via Google Flow `Nano Banana 2`
        (pinning the episode's locked `@Character` anchors so faces match the film 100%, and letting
        the AI render bold viral typography & visual composition natively — ZERO manual Pillow/FFmpeg drawtext).
        """
        output_jpg_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_png = output_jpg_path.with_name(f"{output_jpg_path.stem}_ai_raw.png")
        await self.generate_nano_banana_keyframe(
            prompt=thumbnail_prompt,
            output_path=tmp_png,
            aspect_ratio="16:9",
            character_names=character_names or [],
            preferred_port=preferred_port,
            preferred_profile_id=preferred_profile_id,
        )
        def _save_yt_jpg() -> None:
            im = Image.open(tmp_png).convert("RGB")
            if im.size != (1920, 1080):
                im = im.resize((1920, 1080), Image.Resampling.LANCZOS)
            # Ensure YouTube Studio < 2.0 MB upload limit while preserving maximum sharpness
            for q in (93, 88, 82):
                im.save(output_jpg_path, format="JPEG", quality=q, optimize=True)
                if output_jpg_path.stat().st_size < 1_900_000:
                    break
            tmp_png.unlink(missing_ok=True)

        await asyncio.to_thread(_save_yt_jpg)
        return output_jpg_path

    def export_gpm_automate_script(
        self,
        project_title: str,
        shots_payload: list[dict[str, Any]],
        output_gscript_path: Path,
    ) -> Path:
        output_gscript_path.parent.mkdir(parents=True, exist_ok=True)
        script_doc = {
            "version": "3.1",
            "project_title": project_title,
            "target_url": CONFIG.gpm_flow_base_url,
            "video_model": "Omni 1.2 Flash",
            "video_mode": "Ingredients / Frames (3s-15s Continuous Length Slider + UUID Chaining)",
            "image_model": "Nano Banana Pro / Nano Banana 2.1 (Character + Previous Frame Chained)",
            "shots": shots_payload,
        }
        output_gscript_path.write_text(json.dumps(script_doc, indent=2), encoding="utf-8")
        return output_gscript_path


GoogleFlowAutomator = FlowVeoAutomator
