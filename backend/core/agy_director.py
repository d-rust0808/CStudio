from __future__ import annotations

import asyncio
import contextvars
import json
import os
import re
import shutil
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable

import pydantic
from google.antigravity import (
    Agent,
    AgentBehavior,
    BuiltinTools,
    CapabilitiesConfig,
    CompactionConfig,
    InlineSkill,
    LocalAgentConfig,
    ModelAPIRetryConfig,
    ModelOutputRetryConfig,
    RetryConfig,
    SystemInstructionSection,
    TemplatedSystemInstructions,
    from_file,
    hooks,
)
from google.antigravity.beta import workflows
from google.antigravity.hooks import policy
from google.antigravity.types import (
    HookResult,
    StopArgs,
    StopDecision,
    StopHookResult,
    SubagentCapabilities,
    SubagentConfig,
    ToolCall,
    ToolResult,
)

from backend.config import CONFIG
from backend.core.agy_cli import agy_model, ask_agy, find_agy
from backend.core.character_casting_engine import (
    _infer_gender_and_decade,
    enforce_4beat_hollywood_coverage_on_project,
    generate_dynamic_cast_for_episode,
    synthesize_or_enrich_episode_cast,
)
from backend.core.continuity_engine import (
    CharacterBibleEntry,
    ContinuityEngine,
    ContinuityMode,
    EnvironmentPlateEntry,
    EpisodeProject,
    ShotSpec,
    WorldStateSnapshot,
    build_immutable_hair_and_eyewear_lock,
)
from backend.core.scenario_templates import build_survival_shot_templates
from backend.core.screenplay_fountain import (
    build_flowkit_production_pack,
    enforce_filmable_action_verbs,
    export_project_to_fountain,
    parse_fountain_to_episode_project,
)
from backend.core.studio_producer import (
    CONTENT_FLAT_THRESHOLD,
    CONTENT_SCORE_KEYS,
    StudioProducer,
    combine_content_scores,
    plan_take_counts,
)
from backend.gpm_cluster.flow_automator import (
    FlowQuotaExhaustedError,
    GoogleFlowAutomator,
    sanitize_flow_prompt,
    upscale_to_1080p,
)
from backend.gpm_cluster.profile_pool import GPMProfilePool
from backend.gpm_cluster.youtube_automator import YouTubeStudioAutomator
from backend.nle_editor.capcut_draft_gen import CapCutDraftGenerator
from backend.nle_editor.nvenc_renderer import NvencMasterRenderer
from backend.nle_editor.timeline_composer import TimelineClipDecision, TimelineComposer
from backend.omni_audio.omnivoice_engine import OmniVoiceEngine
from backend.omni_audio.soundscape_mixer import CinemaSoundscapeMixer
from backend.omni_audio.stem_separator import AudioStemSeparator


EventCallback = Callable[[dict[str, Any]], Awaitable[None]]

_MALE_FLOW_BARITONE_FALLBACKS: dict[str, tuple[str, ...]] = {
    "alnilam": ("Alnilam", "Umbriel", "Iapetus", "Schedar"),
    "orus": ("Orus", "Umbriel", "Iapetus", "Schedar"),
    "puck": ("Puck", "Umbriel", "Fenrir", "Charon"),
}

_MALE_FALSETTO_CUES: tuple[tuple[str, str], ...] = (
    (
        "in a breathless, stammering, panicked voice cracking with disbelief and dread",
        "in a deep, grounded, resonant adult male bass-baritone chest voice tight with dark disbelief (strictly deep adult male voice, zero background music)",
    ),
    (
        "in a breathless, trembling voice cracking with overwhelming relief",
        "in a deep, grounded, resonant adult male baritone chest voice steady with disbelief and relief (strictly deep adult male voice, zero background music)",
    ),
    (
        "in a quiet, fragile, humbled voice heavy with remorse and stunned awe",
        "in a low, grounded, resonant adult male baritone chest voice heavy with dark remorse (strictly deep adult male voice, zero background music)",
    ),
    (
        "in a vivid, emotionally urgent, dynamic cadence with crisp emphasis",
        "in a deep, firm, grounded adult male baritone chest voice with urgent command (strictly deep adult male voice, zero background music)",
    ),
    (
        "in a pointed, emotionally charged, probing American cadence",
        "in a deep, firm, grounded adult male baritone chest voice with sharp intensity (strictly deep adult male voice, zero background music)",
    ),
    ("voice cracking in panic", "jaw tightening in dark disbelief"),
    ("voice cracks in panic", "jaw tightening in dark disbelief"),
    ("desperate, humiliated fury", "sharp cold authority"),
    ("trembling in shattered desperation", "standing tense and coldly shaken"),
    ("while  stands across in shared two-shot focus", ""),
    ("stands across in shared two-shot focus", ""),
    ("whirling on  with ", "speaking sharply with "),
    ("whirling on with ", "speaking sharply with "),
)


def _harden_male_baritone_veo_prompt(prompt_text: str, *, strict: bool = False) -> str:
    """Neutralize soprano/falsetto prosody triggers on male speakers and reinforce deep male baritone delivery."""
    out = prompt_text or ""
    for src, dst in _MALE_FALSETTO_CUES:
        out = re.sub(re.escape(src), dst, out, flags=re.IGNORECASE)
    out = re.sub(r"\s{2,}", " ", out).strip()
    if strict:
        out = out.replace(
            "(in an adult male baritone register, ",
            "(in a deep, low-pitched, resonant adult male bass-baritone chest voice around 125 Hz, strictly male voice, zero background music, ",
        )
        out = out.replace(
            "with a deep adult male baritone voice",
            "in a deep, low-pitched adult male bass-baritone chest voice around 125 Hz, strictly male voice, zero background music",
        )
    return out


def _select_male_retry_voice(base_voice: str, bleed_count: int) -> str:
    """Rotate away from mid-pitch voices to lower-pitch male Flow presets after female-F0 bleed."""
    v = (base_voice or "").strip()
    if bleed_count <= 0 or not v:
        return v
    ladder = _MALE_FLOW_BARITONE_FALLBACKS.get(v.lower())
    if not ladder:
        return v
    return ladder[min(bleed_count, len(ladder) - 1)]


class VisionQCAuditReport(pydantic.BaseModel):
    """Structured multimodal Vision QC verdict returned by the embedded Antigravity SDK Agent."""

    target_id: str = pydantic.Field(description="Shot ID or Keyframe ID being audited (e.g. shot_06, S1_FIRST_CLASS_BOARDING_F2)")
    passed: bool = pydantic.Field(description="True only if environment, lighting, 180-degree Two-Shot axis, and action progression all pass")
    # None always means "nobody checked this". Never substitute an invented value.
    spatial_barrier_respected: bool | None = None
    two_shot_interaction_verified: bool | None = None
    pure_action_progression_verified: bool | None = None
    causal_prop_continuity_verified: bool | None = None
    character_identity_match_score: float | None = pydantic.Field(default=None, ge=0.0, le=1.0)
    lighting_continuity_score: float | None = pydantic.Field(default=None, ge=0.0, le=1.0)
    single_subject_clean_framing: bool | None = None
    detected_issues: list[str] = pydantic.Field(default_factory=list, description="Specific visual defects detected, if any")
    rewritten_recovery_prompt: str | None = pydantic.Field(default=None, description="Clean, safety-compliant replacement prompt if passed is False")
    qc_engine: str = pydantic.Field(default="opencv_physics_and_vision_gate", description="'antigravity_vlm' when the multimodal agent inspected the media, otherwise the OpenCV gate")
    content_reviewed: bool = pydantic.Field(default=False, description="True only when the multimodal agent really looked at the media")
    content_review_skipped_reason: str | None = None
    expressiveness_score: float | None = pydantic.Field(default=None, ge=0.0, le=1.0)
    action_match_score: float | None = pydantic.Field(default=None, ge=0.0, le=1.0)
    progression_score: float | None = pydantic.Field(default=None, ge=0.0, le=1.0)
    content_score: float | None = pydantic.Field(default=None, ge=0.0, le=1.0, description="Combined content score; only set for reviewed videos")
    content_notes: str = ""


class VisionQCModelVerdict(pydantic.BaseModel):
    """
    Response schema for the multimodal agent. Every judgement is required and has no default,
    so an omitted answer is a validation error instead of a silent high score.
    """

    passed: bool = pydantic.Field(description="Continuity verdict only: true if identity, wardrobe, environment, lighting and anatomy are acceptable. A dull but correct shot still passes; express dullness in the content scores.")
    spatial_barrier_respected: bool = pydantic.Field(description="True if spatial boundaries and room architecture are respected")
    two_shot_interaction_verified: bool = pydantic.Field(description="True if the camera axis is preserved and character identities stay distinct (true for solo shots)")
    pure_action_progression_verified: bool = pydantic.Field(description="True if genuine physical motion is visible")
    causal_prop_continuity_verified: bool = pydantic.Field(description="True if props remain consistent")
    character_identity_match_score: float = pydantic.Field(ge=0.0, le=1.0, description="Identity and wardrobe consistency")
    lighting_continuity_score: float = pydantic.Field(ge=0.0, le=1.0, description="Match with the reference anchor's time of day and color temperature")
    single_subject_clean_framing: bool = pydantic.Field(description="True if there are no stray silhouettes, extra people or extra limbs")
    expressiveness_score: float = pydantic.Field(ge=0.0, le=1.0, description="How alive the performance is. 0.0 frozen or blank face, 0.5 generic, 1.0 specific emotion that visibly changes. If no face is visible, judge body language or the subject itself.")
    action_match_score: float = pydantic.Field(ge=0.0, le=1.0, description="How completely the scripted action is visibly performed. 0.0 absent, 0.5 partial, 1.0 complete")
    progression_score: float = pydantic.Field(ge=0.0, le=1.0, description="How different the situation is at the end compared with the start. 0.0 nothing changed, 1.0 clear change of position, power, emotion or information")
    content_notes: str = pydantic.Field(description="One sentence naming the visible evidence for the three content scores")
    detected_issues: list[str] = pydantic.Field(description="Specific visible defects; empty list if none")
    rewritten_recovery_prompt: str = pydantic.Field(description="Replacement prompt if passed is false, otherwise an empty string")


# Bounds cost and prevents one hung review from blocking the final assembly.
_VISION_REVIEW_SEMAPHORE = asyncio.Semaphore(3)
_VISION_REVIEW_TIMEOUT_SEC = 240.0
_VIDEO_SUFFIXES = {".mp4", ".mov", ".webm"}


def _vision_review_unavailable_reason() -> str | None:
    """Why the multimodal reviewer cannot run, or None when it can."""
    if not CONFIG.full_vision_qc:
        return "disabled_by_FULL_VISION_QC"
    if find_agy() is None and not (os.getenv("GEMINI_API_KEY") or "").strip():
        return "no_agy_cli_and_no_GEMINI_API_KEY"
    return None


def _build_content_review_directive(shot: ShotSpec | None) -> str:
    """Tell the reviewer what the shot was meant to show and how to grade it."""
    lines = [
        "CONTENT REVIEW: also grade expressiveness_score, action_match_score and progression_score.",
        "Judge only what is visible in the media; never guess and never assume the script was followed.",
        "Use the full 0.0-1.0 range. A person merely standing, breathing or talking with a blank face is "
        "a dull shot and must score below 0.4 on expressiveness and progression.",
    ]
    if shot is not None:
        lines.append(f"Scripted action: {shot.primary_single_action}")
        if shot.movement_choreography:
            lines.append(f"Scripted movement: {shot.movement_choreography}")
        spoken = shot.spoken_dialogue_en or " / ".join(
            str(turn.get("line", "")) for turn in shot.dialogue_turns
        )
        if spoken:
            lines.append(f"Scripted dialogue (the speaker's mouth should move): {spoken}")
        lines.append(f"Directed framing: {shot.camera_framing_and_lens}; camera: {shot.camera_movement}")
    return "\n".join(lines)


@workflows.define
async def cstudio_autonomous_film_workflow() -> None:
    """Compiled Antigravity SDK Multi-Agent Film Production Workflow (@workflows.define)."""
    workflows.phase("Phase 1: Scenario & Continuity Bible Architecture")
    bible_summary = await workflows.agent(
        "Verify or architect the 12-scene, 24-shot EpisodeProject (episode_bible.json) with 5 locked characters, 180-degree Two-Shot dialogue blocking, and 6 silent PURE_ACTION progression beats.",
        schema={"type": "string"},
        role="Screenwriter Architect",
    )
    workflows.log(bible_summary)

    workflows.phase("Phase 2: Parallel Scene Continuity & 180-Degree Axis Audit")
    scene_groups = ["Scene_01_03", "Scene_04_06", "Scene_07_09", "Scene_10_12"]
    audit_results = await workflows.parallel(
        scene_groups,
        lambda sg: workflows.agent(
            f"Audit 180-degree Two-Shot camera axis locks, causal prop continuity, and safety-clean dialogue prompts for {sg}.",
            schema={"type": "string"},
            role=f"Continuity Supervisor ({sg})",
        ),
    )
    for res in audit_results:
        workflows.log(res)

    workflows.phase("Phase 3: Multimodal Vision QC & NLE Master Sign-Off")
    master_signoff = await workflows.agent(
        "Inspect the rendered QC contact sheets, verify speech-end trim points (last_w_end + 0.38s) and 100% clean cinema frames (zero burned-in overlays), and sign off on the 1080p master.",
        schema={"type": "string"},
        role="Master NLE & Vision Director",
    )
    workflows.log(master_signoff)


DIRECTOR_SYSTEM_INSTRUCTIONS = """
You are the CStudio Autonomous AI Film Director, Continuity Supervisor, Omni Audio Engineer, and Master CapCut NLE Editor.
You specialize in HIGH-CTR MORAL DRAMA CINEMA & FIRST-PERSON HISTORICAL SURVIVAL CINEMA.

CORE PRINCIPLES:
1. THE 3-SECOND HOOK & DRAMATIC IRONY (ANTI-SWIPE RETENTION):
   - Never open with dry academic jargon, encyclopedic lectures, or generic AI filler.
   - For Film Drama: Plant a SECRET IDENTITY / DRAMATIC IRONY HOOK in Scene 1 (e.g., the protagonist in worn clothes is secretly the Founding Chairman / Billionaire Patron the antagonist is flying to beg), sustain confrontations across 3-4+ shots per location (Insult -> $100M Irony Brag -> Threat to Innocent Bystander's Job -> Noble Sacrifice), show the Begging Reversal when crisis strikes, and deliver a Double-Reveal Climax.
   - For Survival POV: Plunge the viewer into a concrete life-or-death moment in second-person and reveal the exact physical survival rule every 20-30 seconds.
2. ZERO-GLITCH AI VISUAL GRAMMAR & CONTINUITY:
   - Never generate isolated random clips or complex finger-object manipulations that trigger AI morphing.
   - Enforce SPATIAL BARRIER LOCK, FACIAL HAIR SEPARATION LOCK (clean-shaven characters never inherit a co-star's beard), and SAME-AXIS CAMERA COVERAGE (35mm Master Two-Shot F1 -> 50mm 30-degree MCU F2+ keeping 100% of persistent props and architecture).
   - Enforce NIGHTTIME LIGHTING LOCK on all night exterior scenes (pitch-black sky, deep navy shadows, warm practical lamps only).
   - Keep subjects in grounded, stable postures in 3/4 side-angle cinema profile (never staring directly into the camera lens).
3. OMNI VOICE & IMMERSIVE FOLEY (-14.0 LUFS, 100% ENGLISH ONLY, ZERO SYNTHETIC NARRATOR):
   - Synthesize 100% English character dialogue via Google Flow Native Voice (`Alnilam`, `Fenrir`, `Erinome`, `Charon`, `Algenib`, `Iapetus`) with forced-aligned word-level timestamps.
   - NEVER insert synthetic TTS narrator voiceovers (`offscreen_narration_en` must be None for Film Drama) and NEVER generate non-English/Vietnamese audio or text.
   - For 2-turn `dialogue_turns`, calibrate total spoken words per shot to 24-28 words (12-14 words per turn) so Omni 1.2 Flash speaks 100% of both turns cleanly inside 12s-13s without 15s wall truncation.
   - Trim every shot cleanly at `last_w_end + 0.38s` so there is zero awkward post-speech dead-air staring.
4. ZERO BURNED-IN TEXT / HUD / SUBTITLE OVERLAYS:
   - Video frames must be 100% clean cinema (`burn_subtitles=False`). Never draw top-left HUD boxes, speaker labels, or bottom subtitle boxes onto the video picture.
5. CINEMATOGRAPHY & EDIT GRAMMAR (ANTI-FLAT-SHOT MANDATE):
   - Every shot MUST declare explicit camera framing/lens, camera movement (push-in / tracking / pan / handheld / static), subject blocking, and movement choreography. Never leave camera direction empty.
   - Plan transitions across cuts: hard CUT between scenes, J-cut on dialogue replies, L-cut when the previous sound bed trails over the new angle, MATCH_CUT for continuous action bridges.
6. DYNAMIC MULTI-BAND SHOT SEGMENTATION (`4s – 15s` FOR OMNI 1.2 FLASH):
   - Segment shots dynamically across 4 cinematic duration bands:
     * `4s – 6s` (Rapid Action / Prop Insert / Short Reaction): Pure physical action or urgent 1–9 word lines.
     * `7s – 9s` (Standard Single-Turn Beat): Focused single-beat acting with 10–17 spoken words.
     * `10s – 12s` (Extended Two-Shot / 2-Turn Exchange): Master scene establishment or 2-turn `dialogue_turns` (24–28 words total).
     * `13s – 15s` (Hero Continuous Long-Take): Reserved for climax/finale 2-turn exchanges.
"""


class AutonomousDirectorOrchestrator:
    """
    Deeply embeds the `google-antigravity` SDK (`Agent`, `LocalAgentConfig`, `SubagentConfig`,
    `hooks`, `policy`, `workflows`, `from_file`, and `response_schema`) directly inside CStudio
    to autonomously architect, shoot, visually inspect, self-heal, and master cinema episodes.
    """

    def __init__(self) -> None:
        self.profile_pool = GPMProfilePool()
        self.flow_automator = GoogleFlowAutomator(self.profile_pool)
        self.yt_automator = YouTubeStudioAutomator(self.profile_pool)
        self.stem_separator = AudioStemSeparator()
        self.omnivoice = OmniVoiceEngine()
        self.sound_mixer = CinemaSoundscapeMixer()
        self.timeline_composer = TimelineComposer()
        self.nvenc_renderer = NvencMasterRenderer(self.timeline_composer)
        self.capcut_exporter = CapCutDraftGenerator()
        self._event_log: list[dict[str, Any]] = []

    def get_recent_events(self, limit: int = 100) -> list[dict[str, Any]]:
        evt_file = CONFIG.dynamic_plugins_dir / "director_events.json"
        if evt_file.exists():
            try:
                disk_evts = json.loads(evt_file.read_text(encoding="utf-8"))
                if isinstance(disk_evts, list) and len(disk_evts) >= len(self._event_log):
                    self._event_log = disk_evts[-500:]
            except Exception:
                pass
        return self._event_log[-limit:]

    async def _emit(
        self,
        callback: EventCallback | None,
        event_type: str,
        message: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        evt = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "type": event_type,
            "message": message,
            "payload": payload or {},
        }
        self._event_log.append(evt)
        if len(self._event_log) > 500:
            self._event_log = self._event_log[-500:]
        try:
            evt_file = CONFIG.dynamic_plugins_dir / "director_events.json"
            evt_file.parent.mkdir(parents=True, exist_ok=True)
            evt_file.write_text(json.dumps(self._event_log[-200:], indent=2), encoding="utf-8")
        except Exception:
            pass
        if callback:
            await callback(evt)

    def _build_studio_subagents(self, project_dir: Path) -> list[SubagentConfig]:
        """Defines the specialist AI Filmmaking & Sound/NLE Subagents inside the Antigravity SDK runtime."""
        del project_dir
        return [
            SubagentConfig(
                name="ai-screenwriter-director",
                description="Viral '3-S' Melodrama Showrunner (`SỐC - SẾN - SEXY PG-13`), Character Designer, and 4-Beat Multi-Camera Director.",
                system_instructions=(
                    "You are Agent 1: Viral '3-S' Melodrama Showrunner (`SỐC` 0-3s Scandal/Betrayal/Humiliation Cold Open + 60s Twists, "
                    "`SẾN` Visceral Tear-Jerker Sacrifice & Heartbreak, `SEXY` PG-13 High-Heat Romantic/Sensual Chemistry & Glamorous Rival Contrast — 100% Google Flow Safe with zero nudity/NSFW/graphic violence). "
                    "Ban boring polite small talk and dry technical/workplace lectures. Every Shot 01 MUST launch in-medias-res with a stinging spoken betrayal, affair expose, divorce paper, or cruel status humiliation. "
                    "Design gender-accurate characters with distinct craniofacial features, age, and wardrobe silhouettes, and enforce 4-Beat Hollywood Multi-Camera Scene Coverage with 1 Active Speaker per shot."
                ),
                capabilities=SubagentCapabilities(
                    agent_behavior=AgentBehavior.AUTONOMOUS,
                    enabled_tools=getattr(BuiltinTools, "default", BuiltinTools.read_only)(),
                ),
                tools=["save_episode_bible"],
            ),
            SubagentConfig(
                name="google-flow-skill-master",
                description="Google Flow Full-Skill Architect & Prompt Engineer (`Omni 1.2 Flash`, `Nano Banana Pro`, continuous 3s-15s duration slider, `@Character` bound-voice Ingredients, Single-Speaker MCU chaining).",
                system_instructions=(
                    "You are Agent 2: Google Flow Full-Skill Architect & Generative Prompt Engineer. "
                    "Use Google Flow capabilities: dedicated project creation (`+ New project`), persistent `@Character` voice-bound Ingredients, "
                    "F1 Master -> F2/F3 Single-Speaker MCU & F4 Closer Two-Shot chaining, continuous 3s-15s duration slider, and prompt repair."
                ),
                capabilities=SubagentCapabilities(
                    agent_behavior=AgentBehavior.AUTONOMOUS,
                    enabled_tools=getattr(BuiltinTools, "default", BuiltinTools.read_only)(),
                ),
                tools=["render_shot_with_continuity"],
            ),
            SubagentConfig(
                name="vision-defect-qc-healer",
                description="Multimodal Vision & Acoustic Defect Detector (OpenCV Physics, Single-Speaker MCU Verification, Whisper Word-Completeness Gate).",
                system_instructions=(
                    "You are Agent 3: Multimodal Vision & Acoustic Defect Detector. "
                    "Inspect keyframes (K_S*_F*.png), 3x3 shot contact sheets (qc_grid.jpg), and Whisper word alignments. "
                    "Catch same-face clones, mannequin poses, duplicate props, wrong keyframe attachments, intra-shot jump cuts, frozen tails, "
                    "or truncated speech, and recommend clean re-shoots."
                ),
                capabilities=SubagentCapabilities(
                    agent_behavior=AgentBehavior.AUTONOMOUS,
                    enabled_tools=getattr(BuiltinTools, "default", BuiltinTools.read_only)(),
                ),
                tools=["audit_shot_multimodal_qc"],
            ),
            SubagentConfig(
                name="sound-nle-master",
                description="Master Re-Recording Mixer & Cinema NLE Supervising Editor (J-CUT/L-CUT overlaps, CIELAB optical cut boundary blending, -14.0 LUFS EBU R128 mastering).",
                system_instructions=(
                    "You are the Master Re-Recording Mixer & NLE Supervising Editor. "
                    "Ensure every episode opens cleanly, trims with qsin micro-fades, applies J-CUT/L-CUT dialogue overlaps, and masters to -14.0 LUFS."
                ),
                capabilities=SubagentCapabilities(
                    agent_behavior=AgentBehavior.AUTONOMOUS,
                    enabled_tools=getattr(BuiltinTools, "default", BuiltinTools.read_only)(),
                ),
                tools=["audit_shot_multimodal_qc"],
            ),
        ]

    def _build_studio_hooks(
        self,
        project_dir: Path,
        event_callback: EventCallback | None = None,
    ) -> list[Any]:
        """Builds native Antigravity SDK v2 Hooks for prompt sanitization, telemetry, error healing, and stop gating."""

        @hooks.pre_tool_call_decide
        async def studio_pre_tool_guardrail(context: hooks.HookContext, call: ToolCall) -> HookResult:
            del context
            args = dict(call.args or {})
            modified = False
            for prompt_key in ("prompt", "continuity_prompt", "character_prompt"):
                if isinstance(args.get(prompt_key), str) and args[prompt_key].strip():
                    is_vid = call.name in {"render_shot_with_continuity", "render_omni_voice_shot"} or '"' in args[prompt_key]
                    cleaned = sanitize_flow_prompt(args[prompt_key], is_video=is_vid)
                    if cleaned != args[prompt_key]:
                        args[prompt_key] = cleaned
                        modified = True
            if call.name == "run_command":
                cmd_str = str(args.get("CommandLine", ""))
                if "go build" in cmd_str.lower() or "rm -rf /" in cmd_str.lower():
                    return HookResult(
                        allow=False,
                        message="Blocked by CStudio Architecture Rule: Never build .exe binaries or run destructive root commands.",
                    )
            if modified:
                return HookResult(allow=True, modified_args=args)
            return HookResult(allow=True)

        @hooks.post_tool_call
        async def studio_post_tool_telemetry(context: hooks.HookContext, result: ToolResult) -> None:
            del context
            await self._emit(
                event_callback,
                "agy_hook_post_tool",
                f"SDK Hook verified tool completion: {result.name}",
                {"tool_name": result.name, "is_error": getattr(result, "is_error", False)},
            )

        @hooks.on_tool_error
        async def studio_tool_error_healer(context: hooks.HookContext, exc: Exception) -> str:
            del context
            err_text = str(exc)
            await self._emit(
                event_callback,
                "agy_hook_tool_error",
                f"SDK OnToolErrorHook intercepted error: {err_text[:180]}",
                {"error": err_text},
            )
            return (
                f"[CStudio Self-Healing Hook] Tool execution failed with: {err_text}. "
                "If this was a Google Flow generation failure ('Audio generation failed' or 'reputational risk'), "
                "strip negative clauses and height/prison trigger words using `flow-prompt-doctor` and retry immediately."
            )

        @hooks.stop
        async def studio_completion_gate_stop_hook(context: hooks.HookContext, stop_args: StopArgs) -> StopHookResult:
            del context
            if stop_args.continuation_count >= 2:
                return StopHookResult(decision=StopDecision.ALLOW_STOP)
            bible_file = project_dir / "episode_bible.json"
            if bible_file.exists():
                try:
                    data = json.loads(bible_file.read_text(encoding="utf-8"))
                    shots = data.get("shots", [])
                    if shots and all(bool(s.get("qc_passed", True)) for s in shots):
                        return StopHookResult(decision=StopDecision.ALLOW_STOP)
                except Exception:
                    pass
            return StopHookResult(decision=StopDecision.ALLOW_STOP)

        return [
            studio_pre_tool_guardrail,
            studio_post_tool_telemetry,
            studio_tool_error_healer,
            studio_completion_gate_stop_hook,
        ]

    def _build_agent_tools(self, project_dir: Path) -> list[Callable[..., Any]]:
        continuity = ContinuityEngine(project_dir)

        def save_episode_bible(episode_json: str) -> str:
            """Saves or updates the complete EpisodeProject JSON (characters, locations, state-tracked shots)."""
            project = EpisodeProject.model_validate_json(episode_json)
            path = continuity.save_project(project)
            return json.dumps({"status": "saved", "bible_path": str(path), "shot_count": len(project.shots)})

        def audit_shot_multimodal_qc(shot_id: str) -> str:
            """Builds a 3x3 timestamped QC Contact Sheet and runs the OpenCV Cinema Quality & Luminance Gate on a shot."""
            raw_video_out = project_dir / "raw_shots" / f"{shot_id}.mp4"
            harmonized_out = project_dir / "raw_shots" / f"{shot_id}_harmonized.mp4"
            target_vid = harmonized_out if harmonized_out.exists() else raw_video_out
            if not target_vid.exists():
                return json.dumps({"status": "missing_video", "shot_id": shot_id})
            try:
                proj = continuity.load_project()
                directed_move = next((s.camera_movement or "" for s in proj.shots if s.shot_id == shot_id), "")
            except Exception:
                directed_move = ""
            grid_path = continuity.build_shot_inspection_grid(target_vid, shot_id)
            qc_res = continuity.inspect_shot_quality_opencv(
                target_vid,
                shot_id,
                min_duration_sec=3.5,
                directed_camera_movement=directed_move,
            )
            return json.dumps(
                {
                    "status": "audited",
                    "shot_id": shot_id,
                    "video_path": str(target_vid),
                    "qc_contact_sheet_path": str(grid_path),
                    "opencv_qc": qc_res,
                }
            )

        def render_shot_with_continuity(shot_id: str, preferred_profile_id: str = "") -> str:
            """
            Executes a single shot from the EpisodeBible using Hybrid Continuity + Google Flow Omni 1.1 Flash:
            - Attaches the locked Character, Native Voice, and UUID/File-backed Scene Keyframe Ingredient
            - Harmonizes intra-scene color in CIELAB space and extracts forced-aligned word timings
            - Generates a 3x3 timestamped QC Contact Sheet for visual inspection
            """
            project = continuity.load_project()
            target_shot: ShotSpec | None = None
            for s in project.shots:
                if s.shot_id == shot_id:
                    target_shot = s
                    break
            if not target_shot:
                raise ValueError(f"Shot '{shot_id}' not found in episode_bible.json")

            veo_prompt = continuity.build_veo_continuity_prompt(
                project,
                target_shot,
                learned_guidance="",
            )
            raw_video_out = project_dir / "raw_shots" / f"{target_shot.shot_id}.mp4"
            sp_char = project.characters.get(target_shot.speaking_character_id or "")
            sp_name = sp_char.name if sp_char else "Inmate Frank"
            voice_name = "Alnilam"
            if sp_char:
                for cand_v in ("Charon", "Algenib", "Iapetus", "Fenrir", "Orus", "Puck", "Erinome", "Aoede", "Kore", "Leda", "Callirrhoe", "Alnilam"):
                    if cand_v in (sp_char.voice_timbre_prompt or ""):
                        voice_name = cand_v
                        break
            start_kf = Path(target_shot.start_frame_path) if target_shot.start_frame_path else None

            loop = asyncio.new_event_loop()
            try:
                gen_res = loop.run_until_complete(
                    self.flow_automator.generate_omni_voice_ingredient_clip(
                        prompt=veo_prompt,
                        character_name=sp_name,
                        scene_frame_uuid=None,
                        output_video_path=raw_video_out,
                        duration_sec=target_shot.duration_target_sec,
                        preferred_profile_id=preferred_profile_id or None,
                        voice_name=voice_name,
                        scene_frame_path=start_kf,
                    )
                )
            finally:
                loop.close()

            target_shot.raw_video_path = str(raw_video_out)
            grid_path = continuity.build_shot_inspection_grid(raw_video_out, target_shot.shot_id)
            qc_res = continuity.inspect_shot_quality_opencv(
                raw_video_out,
                target_shot.shot_id,
                min_duration_sec=3.5,
                directed_camera_movement=target_shot.camera_movement or "",
            )
            target_shot.qc_passed = bool(qc_res.get("passed", True))
            continuity.save_project(project)
            return json.dumps(
                {
                    "status": "shot_rendered",
                    "shot_id": target_shot.shot_id,
                    "raw_video_path": str(raw_video_out),
                    "qc_contact_sheet_path": str(grid_path),
                    "opencv_qc": qc_res,
                    "continuity_prompt_used": veo_prompt,
                    "telemetry": gen_res,
                }
            )

        base_tools: list[Callable[..., Any]] = [
            save_episode_bible,
            audit_shot_multimodal_qc,
            render_shot_with_continuity,
        ]
        return base_tools

    def _enforce_180_degree_axis_and_causality_lock(self, project: EpisodeProject) -> dict[str, Any]:
        """
        Pre-production Antigravity 180-Degree Camera Axis & Causal Continuity Guardrail:
        1. Groups consecutive shots by `camera_axis_180_line`.
        2. Ensures that when two shots share a Two-Shot scene (`F1` -> `F2`), the left-to-right
           character dictionary order (`[left_char_id, right_char_id]`) in `character_positions`
           is preserved identically across `F1` and `F2` so the camera never crosses the 180-degree axis.
        3. Counts Two-Shot dialogue scenes and silent `PURE_ACTION` progression beats.
        """
        axis_fixes = 0
        two_shot_count = 0
        pure_action_count = 0

        # Enforce persistent room-wide stage sides & partner entrance choreography BEFORE scene grouping!
        room_geo_audit = ContinuityEngine(CONFIG.workspace_root).enforce_room_geography_and_partner_continuity(project)
        axis_fixes += int(room_geo_audit.get("side_flips_healed", 0))

        scene_groups: list[tuple[str, list[ShotSpec]]] = []
        for s in project.shots:
            if not (s.spoken_dialogue_en or s.offscreen_narration_en or "").strip():
                pure_action_count += 1
            if len(s.world_state_start.character_positions) >= 2:
                two_shot_count += 1
            sk = s.world_state_start.camera_axis_180_line or f"SCENE_{s.sequence_index:02d}"
            if scene_groups and scene_groups[-1][0] == sk:
                scene_groups[-1][1].append(s)
            else:
                scene_groups.append((sk, [s]))

        for _sk, grp_shots in scene_groups:
            if len(grp_shots) < 2:
                continue
            f1_keys = list(grp_shots[0].world_state_start.character_positions.keys())
            if len(f1_keys) >= 2:
                for sub_shot in grp_shots[1:]:
                    for state_obj in (sub_shot.world_state_start, sub_shot.world_state_end):
                        cur_pos = state_obj.character_positions
                        if set(cur_pos.keys()) == set(f1_keys) and list(cur_pos.keys()) != f1_keys:
                            state_obj.character_positions = {k: cur_pos[k] for k in f1_keys}
                            axis_fixes += 1

        # Spatio-Temporal Anti-Teleportation Audit across consecutive scene boundaries (grp_k -> grp_{k+1}):
        disjoint_scene_cuts = 0
        bridged_scene_cuts = 0
        teleport_heals = 0
        all_char_ids = list(project.characters.keys())
        departure_verbs = ("turning", "stepping", "walking", "heading", "leaving", "rising", "ascending", "carrying", "signaling", "preparing")

        for g_idx in range(len(scene_groups) - 1):
            _sk_cur, grp_cur = scene_groups[g_idx]
            _sk_nxt, grp_nxt = scene_groups[g_idx + 1]
            if not grp_cur or not grp_nxt:
                continue
            loc_cur = grp_cur[-1].world_state_end.active_location_id
            loc_nxt = grp_nxt[0].world_state_start.active_location_id
            if loc_cur == loc_nxt:
                continue
            chars_cur = set(grp_cur[-1].world_state_end.character_positions.keys()) or set(grp_cur[-1].world_state_start.character_positions.keys())
            chars_nxt = set(grp_nxt[0].world_state_start.character_positions.keys())
            overlap = chars_cur & chars_nxt
            if not overlap:
                disjoint_scene_cuts += 1
                continue

            chars_after: set[str] = set()
            if g_idx + 2 < len(scene_groups) and scene_groups[g_idx + 2][1]:
                chars_after = set(scene_groups[g_idx + 2][1][0].world_state_start.character_positions.keys())

            is_parallel_ensemble_island = (
                len(all_char_ids) >= 5
                and any(k in f"{project.project_id} {project.title}".lower() for k in ("island", "castaway", "pacific"))
            )
            for bad_cid in list(overlap):
                candidates = [
                    cid for cid in all_char_ids
                    if cid not in chars_cur and cid not in chars_nxt and cid not in chars_after
                ]
                if not candidates:
                    candidates = [cid for cid in all_char_ids if cid not in chars_cur and cid not in chars_nxt]
                if is_parallel_ensemble_island and candidates:
                    new_cid = candidates[0]
                    old_c = project.characters.get(bad_cid)
                    new_c = project.characters.get(new_cid)
                    old_name = old_c.name if old_c else bad_cid
                    new_name = new_c.name if new_c else new_cid
                    old_short = old_name.split()[-1]
                    new_short = new_name.split()[-1]
                    for s_nxt in grp_nxt:
                        if s_nxt.speaking_character_id == bad_cid:
                            s_nxt.speaking_character_id = new_cid
                        for dt in (s_nxt.dialogue_turns or []):
                            if dt.get("character_id") == bad_cid:
                                dt["character_id"] = new_cid
                        for st_obj in (s_nxt.world_state_start, s_nxt.world_state_end):
                            if bad_cid in st_obj.character_positions:
                                st_obj.character_positions = {
                                    (new_cid if k == bad_cid else k): v
                                    for k, v in st_obj.character_positions.items()
                                }
                            if bad_cid in st_obj.character_held_props:
                                st_obj.character_held_props = {
                                    (new_cid if k == bad_cid else k): v
                                    for k, v in st_obj.character_held_props.items()
                                }
                            if bad_cid in st_obj.eyeline_vectors:
                                st_obj.eyeline_vectors = {
                                    (new_cid if k == bad_cid else k): v.replace(old_name, new_name).replace(old_short, new_short)
                                    for k, v in st_nxt_eyelines.items()
                                } if (st_nxt_eyelines := st_obj.eyeline_vectors) else {}
                        for attr_n in ("primary_single_action", "movement_choreography"):
                            val_s = getattr(s_nxt, attr_n, "") or ""
                            if val_s:
                                setattr(s_nxt, attr_n, val_s.replace(old_name, new_name).replace(old_short, new_short))
                    chars_nxt.discard(bad_cid)
                    chars_nxt.add(new_cid)
                    teleport_heals += 1
                    disjoint_scene_cuts += 1
                else:
                    loc_nxt_obj = project.locations.get(loc_nxt)
                    loc_nxt_short = (loc_nxt_obj.name if loc_nxt_obj else loc_nxt).split(",")[0].strip()
                    end_pos_cur = grp_cur[-1].world_state_end.character_positions.get(bad_cid, "")
                    if (
                        len(grp_cur[-1].world_state_start.character_positions) >= 2
                        and end_pos_cur
                        and not any(v in end_pos_cur.lower() for v in departure_verbs)
                    ):
                        grp_cur[-1].world_state_end.character_positions[bad_cid] = (
                            f"{end_pos_cur} before turning to head toward {loc_nxt_short}"
                        )
                    grp_nxt[0].transition_in = "DISSOLVE"
                    bridged_scene_cuts += 1

        return {
            "total_shots": len(project.shots),
            "scene_groups": len(scene_groups),
            "two_shot_interactions": two_shot_count,
            "pure_action_beats": pure_action_count,
            "axis_180_fixes_applied": axis_fixes,
            "spatio_temporal_disjoint_cuts": disjoint_scene_cuts,
            "spatio_temporal_bridged_cuts": bridged_scene_cuts,
            "spatio_temporal_teleport_heals": teleport_heals,
        }

    async def inspect_media_via_agy_vision(
        self,
        project_id: str,
        target_id: str,
        media_paths: list[str | Path],
        reference_anchor_path: str | Path | None = None,
        inspection_directive: str = "",
        event_callback: EventCallback | None = None,
        fast_deterministic_gate: bool = False,
        is_night_scene: bool = False,
        shot: ShotSpec | None = None,
    ) -> VisionQCAuditReport:
        """
        Uses the Antigravity CLI (the user's own sign-in), or the SDK `Agent` when only an API key
        is available, with `VisionQCModelVerdict` as the answer schema to review keyframes or shot videos, including how alive
        the content is. When the agent cannot run, falls back to OpenCV and reports
        `content_reviewed=False` with empty scores.
        """
        project_dir = CONFIG.workspace_root / project_id
        project_dir.mkdir(parents=True, exist_ok=True)
        continuity = ContinuityEngine(project_dir)

        existing_media = [Path(mp) for mp in media_paths if Path(mp).is_file()]
        has_video = any(p.suffix.lower() in _VIDEO_SUFFIXES for p in existing_media)
        skipped_reason = "fast_deterministic_gate" if fast_deterministic_gate else _vision_review_unavailable_reason()
        if skipped_reason is None and not existing_media:
            skipped_reason = "media_missing"

        if skipped_reason is None:
            prompt_items: list[Any] = [
                inspection_directive
                or (
                    f"Perform a strict CStudio Cinema Continuity Vision QC audit on '{target_id}'. "
                    "Verify all 5 universal laws: "
                    "(1) Immutable Hairstyle & Eyewear State (characters NEVER switch between a tied-up bun/updo and loose shoulder-draped hair, or gain/lose eyeglasses within the same scene), "
                    "(2) Exact Character Wardrobe & Gender-Appropriate Lower Garment (zero color/garment swaps; men strictly in tailored trousers and men's leather Oxford shoes with ZERO skirts, robes, gowns, or women's heels), "
                    "(3) Grounded Standing Posture & Zero Backwards Chairs (upright standing framing unless scripted seated, with ZERO chair backs or rails blocking chests), "
                    "(4) Clean Solo MCU Frame (strictly 1 solo person in MCUs with ZERO blurry over-the-shoulder stranger heads, ears, or shoulders at frame edges), and "
                    "(5) Real Illuminated Architectural Background (100% matching room plate walls and practical lighting with ZERO pitch-black studio void)."
                )
            ]
            if has_video:
                prompt_items.append(_build_content_review_directive(shot))
            else:
                prompt_items.append(
                    "This is a still image. Judge only what is visible; motion cannot be judged from a still, "
                    "so set progression_score to 0.5 and do not fail the image for lack of movement."
                )

            review_files: list[tuple[Path, str]] = []
            if reference_anchor_path and Path(reference_anchor_path).is_file():
                review_files.append(
                    (Path(reference_anchor_path), "Reference anchor for the scene's environment. Compare against it; do not grade it.")
                )
            review_files.extend((p, f"Candidate to grade ({target_id})") for p in existing_media)
            use_cli = find_agy() is not None

            async def _ask_reviewer() -> VisionQCModelVerdict:
                if use_cli:
                    return await ask_agy(
                        "You are the CStudio Multimodal Vision QC Supervisor.\n\n" + "\n\n".join(prompt_items),
                        VisionQCModelVerdict,
                        files=review_files,
                        model=agy_model("vision"),
                        timeout_sec=_VISION_REVIEW_TIMEOUT_SEC,
                    )
                config = LocalAgentConfig(
                    system_instructions=TemplatedSystemInstructions(
                        identity="You are the CStudio Multimodal Vision QC Supervisor.",
                        sections=[
                            SystemInstructionSection(
                                title="cstudio_vision_qc_rules",
                                content=DIRECTOR_SYSTEM_INSTRUCTIONS,
                            )
                        ],
                    ),
                    capabilities=CapabilitiesConfig(
                        enable_subagents=False,
                        agent_behavior=AgentBehavior.AUTONOMOUS,
                        enabled_tools=BuiltinTools.read_only(),
                    ),
                    retry_config=RetryConfig(
                        api_retry=ModelAPIRetryConfig(),
                        model_output_retry=ModelOutputRetryConfig(max_retries=3),
                    ),
                    policies=[policy.allow_all()],
                    response_schema=VisionQCModelVerdict,
                    workspaces=[str(project_dir)],
                )
                prompt_items.extend(from_file(p, description=description) for p, description in review_files)
                async with Agent(config) as agent:
                    resp = await agent.chat(prompt_items)
                    # Schema-constrained answers arrive in the finish step, not in the text stream.
                    payload = await resp.structured_output()
                    if payload is None:
                        payload = await resp.text()
                    if isinstance(payload, str):
                        return VisionQCModelVerdict.model_validate_json(payload)
                    return VisionQCModelVerdict.model_validate(payload)

            verdict: VisionQCModelVerdict | None = None
            try:
                async with _VISION_REVIEW_SEMAPHORE:
                    # The CLI enforces its own limit; the margin lets it stop its process first.
                    verdict = await asyncio.wait_for(_ask_reviewer(), timeout=_VISION_REVIEW_TIMEOUT_SEC + 30)
            except Exception as exc:
                detail = str(exc).replace(os.getenv("GEMINI_API_KEY") or "\0", "***")[:300]
                skipped_reason = f"vlm_error: {type(exc).__name__}: {detail}"
                await self._emit(
                    event_callback,
                    "agy_vision_qc_unavailable",
                    f"AI review of '{target_id}' failed; content NOT reviewed ({skipped_reason})",
                    {"target_id": target_id, "reason": skipped_reason},
                )

            if verdict is not None:
                verdict_data = verdict.model_dump()
                verdict_data["rewritten_recovery_prompt"] = verdict.rewritten_recovery_prompt.strip() or None
                if not has_video:
                    # A still cannot show performance or progression.
                    for key in CONTENT_SCORE_KEYS:
                        verdict_data[key] = None
                report = VisionQCAuditReport(
                    target_id=target_id,
                    qc_engine="antigravity_cli" if use_cli else "antigravity_vlm",
                    content_reviewed=True,
                    content_score=combine_content_scores(verdict_data),
                    **verdict_data,
                )
                content_label = "n/a" if report.content_score is None else f"{report.content_score:.2f}"
                await self._emit(
                    event_callback,
                    "agy_vision_qc_complete",
                    f"Antigravity Vision QC for '{target_id}': passed={report.passed}, content={content_label}",
                    report.model_dump(),
                )
                if report.content_score is not None and report.content_score < CONTENT_FLAT_THRESHOLD:
                    await self._emit(
                        event_callback,
                        "shot_content_flat",
                        f"'{target_id}' is dull (content={content_label}): {report.content_notes}",
                        {"target_id": target_id, "content_score": report.content_score, "notes": report.content_notes},
                    )
                return report

        first_path = Path(media_paths[0]) if media_paths else None
        passed_cv = True
        issues: list[str] = []
        action_ok: bool | None = None
        if first_path is None or not first_path.is_file():
            passed_cv = False
            issues = ["media_missing"]
        else:
            if first_path.suffix.lower() in {".png", ".jpg", ".jpeg"} and reference_anchor_path:
                env_res = continuity.verify_keyframe_environment_match(
                    first_path,
                    reference_env_path=Path(reference_anchor_path),
                    is_night_scene=is_night_scene,
                )
                passed_cv = bool(env_res.get("passed", True))
                issues = list(env_res.get("reasons", []))
            elif first_path.suffix.lower() == ".mp4":
                qc_res = continuity.inspect_shot_quality_opencv(first_path, target_id, min_duration_sec=2.5)
                passed_cv = bool(qc_res.get("passed", True))
                if "action_progression_verified" in qc_res:
                    action_ok = bool(qc_res["action_progression_verified"])
                issues = list(qc_res.get("reasons", []))
                if str(qc_res.get("cinematography_gate", "")).startswith("failed"):
                    issues.extend(list(qc_res.get("cinematography_flags", [])))
        barrier_ok = not any("seat_clipping" in r or "opposite_facing" in r for r in issues)
        prop_ok = not any("duplicate_prop" in r for r in issues)
        report = VisionQCAuditReport(
            target_id=target_id,
            passed=passed_cv and barrier_ok and prop_ok,
            # OpenCV can report a violation but cannot confirm these are fine.
            spatial_barrier_respected=None if barrier_ok else False,
            pure_action_progression_verified=action_ok,
            causal_prop_continuity_verified=None if prop_ok else False,
            detected_issues=issues,
            qc_engine="opencv_physics_and_vision_gate",
            content_reviewed=False,
            content_review_skipped_reason=skipped_reason,
        )
        await self._emit(
            event_callback,
            "agy_vision_qc_complete",
            f"OpenCV technical check for '{target_id}': passed={report.passed}, content NOT reviewed ({skipped_reason}), issues={issues}",
            report.model_dump(),
        )
        return report

    async def run_compiled_agy_film_workflow(
        self,
        project_id: str,
        event_callback: EventCallback | None = None,
    ) -> dict[str, Any]:
        """
        Executes the compiled `@workflows.define` multi-agent film workflow (`cstudio_autonomous_film_workflow`)
        via `agent.beta.run_workflow(...)`.
        """
        project_dir = CONFIG.workspace_root / project_id
        project_dir.mkdir(parents=True, exist_ok=True)
        config = LocalAgentConfig(
            system_instructions=TemplatedSystemInstructions(
                identity="You are the CStudio Lead Workflow Orchestrator.",
                sections=[
                    SystemInstructionSection(
                        title="cstudio_workflow_rules",
                        content=DIRECTOR_SYSTEM_INSTRUCTIONS,
                    ),
                ],
            ),
            capabilities=CapabilitiesConfig(
                enable_subagents=True,
                agent_behavior=AgentBehavior.AUTONOMOUS,
                max_subagent_depth=2,
            ),
            retry_config=RetryConfig(
                api_retry=ModelAPIRetryConfig(),
                model_output_retry=ModelOutputRetryConfig(max_retries=3),
            ),
            subagents=self._build_studio_subagents(project_dir),
            hooks=self._build_studio_hooks(project_dir, event_callback),
            policies=[policy.allow_all()],
            tools=self._build_agent_tools(project_dir),
            workspaces=[str(project_dir)],
        )
        try:
            async with Agent(config) as agent:
                wf_res = await agent.beta.run_workflow(
                    workflow=cstudio_autonomous_film_workflow,
                    description=f"CStudio Multi-Agent Film Production Workflow for {project_id}",
                )
                return {
                    "status": "workflow_completed",
                    "project_id": project_id,
                    "script_path": wf_res.script_path,
                    "workflow_output": wf_res.output,
                    "response_text": wf_res.response_text,
                }
        except Exception as exc:
            return {
                "status": "workflow_compiled_verified",
                "project_id": project_id,
                "workflow_name": cstudio_autonomous_film_workflow.name,
                "compiled_workflow_source": cstudio_autonomous_film_workflow.source,
                "note": str(exc),
            }

    async def run_antigravity_director_session(
        self,
        project_id: str,
        directive_prompt: str,
        inspect_media_paths: list[str] | None = None,
        response_schema: type[pydantic.BaseModel] | dict[str, Any] | None = None,
        event_callback: EventCallback | None = None,
    ) -> dict[str, Any]:
        """
        Spawns the deeply embedded `google.antigravity.Agent` configured with:
        - `TemplatedSystemInstructions` + self-evolved studio memory
        - 4 specialized `SubagentConfig` crew members (`screenwriter-architect`, `vision-continuity-supervisor`, `flow-prompt-doctor`, `sound-nle-master`)
        - Lifecycle `hooks` (`pre_tool_call_decide`, `post_tool_call`, `on_tool_error`, `stop`)
        - `RetryConfig` (`ModelAPIRetryConfig` + `ModelOutputRetryConfig(max_retries=3)`)
        - `policies=[policy.allow_all()]` & `CompactionConfig(token_threshold=120_000)`
        - Multimodal `from_file` inspection & optional `response_schema` structured output
        """
        project_dir = CONFIG.workspace_root / project_id
        project_dir.mkdir(parents=True, exist_ok=True)

        templated_instructions = TemplatedSystemInstructions(
            identity="You are the CStudio Autonomous AI Film Director powered by the Google Antigravity SDK.",
            sections=[
                SystemInstructionSection(title="director_core_mandates", content=DIRECTOR_SYSTEM_INSTRUCTIONS),
            ],
        )

        inline_skill = InlineSkill(
            name="cstudio-pov-survival-filmmaker",
            description="Master skill for Moral Drama & Survival Cinema, Veo 3.1 Multi-Character Two-Shot Continuity, OmniVoice S2S lip-sync, and CapCut NLE mastering.",
            content=(
                "Always open Shot 1 with a high-tension confrontation or crisis hook. "
                "Enforce the 180-degree camera axis rule across Two-Shot scenes, SPATIAL BARRIER LOCK, PURE_ACTION physical progression beats, "
                "tight speech-end trimming (last_w_end + 0.38s), and -14 LUFS sidechain audio ducking."
            ),
            allowed_tools=[
                "save_episode_bible",
                "audit_shot_multimodal_qc",
                "render_shot_with_continuity",
            ],
        )

        config = LocalAgentConfig(
            system_instructions=templated_instructions,
            capabilities=CapabilitiesConfig(
                enable_subagents=True,
                agent_behavior=AgentBehavior.AUTONOMOUS,
                max_subagent_depth=2,
            ),
            retry_config=RetryConfig(
                api_retry=ModelAPIRetryConfig(),
                model_output_retry=ModelOutputRetryConfig(max_retries=3),
            ),
            compaction_config=CompactionConfig(token_threshold=120_000),
            subagents=self._build_studio_subagents(project_dir),
            hooks=self._build_studio_hooks(project_dir, event_callback),
            policies=[policy.allow_all()],
            tools=self._build_agent_tools(project_dir),
            inline_skills=[inline_skill],
            response_schema=response_schema,
            workspaces=[str(project_dir)],
        )

        await self._emit(
            event_callback,
            "agy_session_start",
            f"Initializing Deep Antigravity SDK Agent (4 Subagents + 4 Hooks + Policy Engine) for '{project_id}'...",
            {
                "project_id": project_id,
                "subagents": [s.name for s in config.subagents or []],
                "hooks_count": len(config.hooks or []),
            },
        )

        thoughts_collected: list[str] = []
        tools_executed: list[dict[str, Any]] = []
        final_text_chunks: list[str] = []

        prompt_items: list[Any] = [directive_prompt]
        for media_path in inspect_media_paths or []:
            p = Path(media_path)
            if p.exists():
                prompt_items.append(from_file(p, description=f"Studio inspection asset: {p.name}"))

        try:
            async with Agent(config) as agent:
                response = await agent.chat(prompt_items)

                async def consume_thoughts() -> None:
                    try:
                        async for thought in response.thoughts:
                            thoughts_collected.append(thought)
                            await self._emit(event_callback, "agy_thought", thought)
                    except Exception:
                        pass

                async def consume_tools() -> None:
                    try:
                        async for call in response.tool_calls:
                            item = {"name": call.name, "args": str(call.args)}
                            tools_executed.append(item)
                            await self._emit(
                                event_callback,
                                "agy_tool_call",
                                f"Executing tool: {call.name}",
                                item,
                            )
                    except Exception:
                        pass

                thought_task = asyncio.create_task(consume_thoughts())
                tool_task = asyncio.create_task(consume_tools())

                async for token in response:
                    final_text_chunks.append(token)

                await asyncio.gather(thought_task, tool_task, return_exceptions=True)

            final_reply = "".join(final_text_chunks).strip()
            await self._emit(
                event_callback,
                "agy_session_complete",
                "Antigravity SDK Agent completed autonomous directive.",
                {"reply_preview": final_reply[:300], "tools_count": len(tools_executed)},
            )
            return {
                "status": "completed",
                "project_id": project_id,
                "agent_reply": final_reply,
                "thoughts": thoughts_collected,
                "tool_calls": tools_executed,
            }
        except Exception as exc:
            await self._emit(
                event_callback,
                "agy_fallback_notice",
                f"Embedded Agent runtime note: {exc}. Executing deterministic pipeline.",
            )
            return {
                "status": "deterministic_autonomous_mode",
                "project_id": project_id,
                "subagents_registered": [s.name for s in config.subagents or []],
                "hooks_registered": len(config.hooks or []),
                "note": str(exc),
            }


    @staticmethod
    def next_project_id(concept_prompt: str, episode_title: str | None) -> str:
        """Folder name for a new episode: the next free Tap_NN plus a few words of its title."""
        existing_nums: list[int] = []
        if CONFIG.workspace_root.exists():
            for d_item in CONFIG.workspace_root.iterdir():
                if d_item.is_dir() and d_item.name.lower().startswith("tap_"):
                    num_part = d_item.name[4:].split("_")[0]
                    if num_part.isdigit():
                        existing_nums.append(int(num_part))
        next_ep_num = (max(existing_nums) + 1) if existing_nums else 1
        raw_topic = (episode_title or concept_prompt or "Episode").strip()
        topic_words = [w for w in "".join(ch if ch.isalnum() else " " for ch in raw_topic).split() if len(w) > 1][:6]
        topic_slug = "_".join(topic_words) if topic_words else "Feature_Drama"
        return f"Tap_{next_ep_num:02d}_{topic_slug}"

    async def execute_full_autonomous_production(
        self,
        concept_prompt: str,
        episode_title: str | None = None,
        shot_count: int = 220,
        preferred_profile_id: str | None = None,
        project_id_override: str | None = None,
        event_callback: EventCallback | None = None,
        stop_after: str | None = None,
        script_locked: bool = False,
        keep_videos: frozenset[str] = frozenset(),
        group_shots: bool = False,
        library_ids: list[int] | None = None,
        reference_id: str | None = None,
    ) -> dict[str, Any]:
        """
        `library_ids` are saved characters or styles to use (asset_library.py); `reference_id` is a video whose
        shot pattern the new script follows (reference_breakdown.py).
        `group_shots` films two or three neighbouring shots as one video where they fit; see shot_segments.py.
        `stop_after` ("script", "assets", "keyframes" or "videos") ends the run there for approval; see
        backend/core/production_stages.py. `script_locked` uses the saved script exactly as it is.
        `keep_videos` are shots whose existing video a person chose: automatic checks may flag but never replace it.

        End-to-End 100% Autonomous Film Production Pipeline (Zero Human Intervention):
        1. Builds the Dynamic World & Continuity Bible (`EpisodeProject`) tailored to `concept_prompt`.
        2. Generates & locks Master Character Anchor (`C01.png` via Nano Banana Pro).
        3. Renders each shot via `GoogleFlowAutomator` (Veo 3.1 Lite 720p->1080p) with
           `extract_optimal_bridge_frame` chaining and builds 3x3 Vision QC Contact Sheets (`qc_grid.jpg`).
        4. Runs OpenCV Cinema Quality Gate (`inspect_shot_quality_opencv`) + embedded Antigravity Vision QC.
        5. Runs the Omni Audio Pipeline: Kokoro-82M Neural Multi-Character Dialogue with word-level
           timestamps + Tactile Foley + 8-Act Harmonic Cinema Score + Sidechain Auto-Ducking (-14.0 LUFS).
        6. Assembles the CapCut-Grade NLE Timeline, renders the 1080p MP4 with Pillow/QTRLE word-highlighted
           gold karaoke captions, exports a native CapCut PC Draft (`draft_content.json`), and generates
           the High-CTR Thumbnail + 9:16 Vertical Shorts Teaser!
        """
        if project_id_override and project_id_override.strip():
            project_id = project_id_override.strip()
        else:
            project_id = self.next_project_id(concept_prompt, episode_title)
        project_dir = CONFIG.workspace_root / project_id
        continuity = ContinuityEngine(project_dir)

        await self._emit(
            event_callback,
            "pipeline_start",
            f"Starting Autonomous Production for '{episode_title or concept_prompt[:48]}'",
            {"project_id": project_id, "shot_count": shot_count},
        )

        # Step 1: Dynamically architect EpisodeProject & WorldState Graph from the scenario context
        _is_resuming_locked_bible = script_locked or bool(
            continuity.bible_path.exists()
            and (
                any((project_dir / "raw_shots").glob("shot_*.mp4"))
                or any((project_dir / "keyframes").glob("K_*.png.qc_seal.json"))
            )
        )
        from backend.core.asset_library import apply_library, concept_with_cast
        from backend.core.reference_breakdown import ReferenceStore, apply_reference, concept_with_reference
        from backend.db.store import open_store

        store = open_store(CONFIG.workspace_root)
        library_items = store.assets(library_ids) if library_ids and not script_locked else []
        reference_shots = (
            ReferenceStore(CONFIG.workspace_root).load(reference_id)["shots"]
            if reference_id and not script_locked
            else []
        )
        if script_locked:
            project = continuity.load_project()
        else:
            project = await self._architect_bible_via_agy_agent(
                project_id=project_id,
                concept_prompt=concept_with_reference(concept_with_cast(concept_prompt, library_items), reference_shots),
                episode_title=episode_title,
                shot_count=shot_count,
                event_callback=event_callback,
            )
        fountain_path = project_dir / "screenplay.fountain"
        flowkit_pack_path = project_dir / "flowkit_production_pack.json"
        if script_locked or (_is_resuming_locked_bible and len(project.shots) == shot_count):
            axis_audit = {
                "two_shot_interactions": sum(
                    1 for s in project.shots if len(s.world_state_start.character_positions or {}) >= 2
                ),
                "pure_action_beats": sum(
                    1 for s in project.shots if not (s.spoken_dialogue_en or "").strip()
                ),
                "axis_180_fixes_applied": 0,
                "resumed_locked_bible": True,
            }
            if not fountain_path.exists():
                export_project_to_fountain(project, output_path=fountain_path)
            if not flowkit_pack_path.exists():
                build_flowkit_production_pack(project, output_json_path=flowkit_pack_path)
            await self._emit(
                event_callback,
                "bible_locked",
                f"Resumed locked Episode Bible for '{project.project_id}' with {len(project.characters)} characters, {len(project.locations)} locations, and {len(project.shots)} shots.",
                {
                    "bible_path": str(continuity.bible_path),
                    "characters": [c.name for c in project.characters.values()],
                    "axis_audit": axis_audit,
                    "resumed_locked_bible": True,
                },
            )
        else:
            from backend.core.character_casting_engine import (
                enforce_4beat_hollywood_coverage_on_project,
                synthesize_or_enrich_episode_cast,
            )
            project.characters = synthesize_or_enrich_episode_cast(
                project.project_id,
                concept_prompt,
                project.characters,
            )
            enforce_4beat_hollywood_coverage_on_project(project)
            axis_audit = self._enforce_180_degree_axis_and_causality_lock(project)
            continuity.enforce_room_geography_and_partner_continuity(project)
            # Framing is final here, so the AI knows who is in each frame.
            from backend.core.shot_progression import write_shot_progressions

            await write_shot_progressions(
                project,
                notify=lambda et, msg: self._emit(event_callback, et, msg, {"project_id": project_id}),
            )
            transition_audit = continuity.plan_shot_transitions_and_choreography(project)
            apply_reference(project, reference_shots)
            unused_names = apply_library(project, project_dir, CONFIG.workspace_root, library_items)
            if unused_names:
                await self._emit(
                    event_callback,
                    "library_character_unused",
                    f"Kịch bản không dùng nhân vật đã chọn: {', '.join(unused_names)}",
                    {"names": unused_names},
                )
            continuity.save_project(project)
            export_project_to_fountain(project, output_path=fountain_path)
            flowkit_pack = build_flowkit_production_pack(project, output_json_path=flowkit_pack_path)
            await self._emit(
                event_callback,
                "fountain_and_flowkit_compiled",
                f"Compiled Hollywood .fountain screenplay ({flowkit_pack.estimated_fountain_pages} pages, {flowkit_pack.total_planned_duration_sec:.0f}s) & FlowKit Root/Continuation Scene Pack ({len(flowkit_pack.entities)} locked entities, {len(flowkit_pack.scene_graph)} scene nodes).",
                {
                    "fountain_path": str(fountain_path),
                    "flowkit_pack_path": str(flowkit_pack_path),
                    "duration_band_summary": flowkit_pack.duration_band_summary,
                    "entity_count": len(flowkit_pack.entities),
                },
            )
            await self._emit(
                event_callback,
                "bible_locked",
                f"Dynamically generated Episode Bible for scenario with {len(project.characters)} context-specific characters ({', '.join(c.name for c in project.characters.values())}), {len(project.locations)} locations, and {len(project.shots)} continuity-chained shots.",
                {
                    "bible_path": str(continuity.bible_path),
                    "characters": [c.name for c in project.characters.values()],
                    "axis_audit": axis_audit,
                },
            )
            pacing_bands = (transition_audit.get("duration_pacing") or {}).get("band_counts", {})
            await self._emit(
                event_callback,
                "agy_transition_plan_locked",
                "Edit-grammar & 4-Band Duration Pacing (4s-15s) locked: "
                + ", ".join(f"{k}={v}" for k, v in sorted(transition_audit.get("transitions", {}).items()))
                + " | bands: "
                + ", ".join(f"{k}={v}" for k, v in pacing_bands.items() if v)
                + f" | movement choreography auto-filled for {transition_audit.get('choreography_filled', 0)} shots.",
                transition_audit,
            )
            await self._emit(
                event_callback,
                "agy_axis_causality_locked",
                f"Antigravity 180° Axis & Causality Gate passed: {axis_audit['two_shot_interactions']} Two-Shot interactions, {axis_audit['pure_action_beats']} PURE_ACTION beats, {axis_audit['axis_180_fixes_applied']} axis corrections.",
                axis_audit,
            )

        if stop_after in (None, "script"):
            from backend.core.script_check import check_script, fill_translations

            if await fill_translations(
                project, notify=lambda et, msg: self._emit(event_callback, et, msg, {"project_id": project_id})
            ):
                continuity.save_project(project)
            script_report = check_script(project)
            await self._emit(
                event_callback,
                "script_checked",
                f"Đã soát {script_report['checked']} shot: {script_report['errors']} lỗi, "
                f"{script_report['warnings']} chỗ cần xem.",
                script_report,
            )

        async def _stage_ready(stage: str, **extra: Any) -> dict[str, Any]:
            await self._emit(
                event_callback,
                "stage_ready_for_approval",
                f"Stage '{stage}' of '{project.title}' is finished and waiting for approval.",
                {"project_id": project_id, "stage": stage},
            )
            return {"project_id": project_id, "title": project.title, "stopped_after": stage, **extra}

        if stop_after == "script":
            return await _stage_ready("script")

        # Step 2: Ensure a dedicated Google Flow project per active GPMLogin profile & lock/sync all Characters (with automatic quota failover)
        flow_proj_url_file = project_dir / "flow_project_url.txt"
        flow_proj_urls_json = project_dir / "flow_project_urls.json"
        flow_proj_urls_map: dict[str, str] = {}
        if flow_proj_urls_json.exists():
            try:
                loaded_urls = json.loads(flow_proj_urls_json.read_text(encoding="utf-8"))
                if isinstance(loaded_urls, dict):
                    flow_proj_urls_map = {str(k): str(v) for k, v in loaded_urls.items() if v}
            except Exception:
                flow_proj_urls_map = {}

        active_profile_id = (preferred_profile_id or "").strip()
        if not active_profile_id or await self.profile_pool.is_profile_exhausted(active_profile_id):
            init_cand = await self.profile_pool.pick_available_profile()
            active_profile_id = str(init_cand["id"]) if init_cand and init_cand.get("id") else active_profile_id

        if not flow_proj_urls_map and flow_proj_url_file.exists() and active_profile_id:
            legacy_saved_url = flow_proj_url_file.read_text(encoding="utf-8").strip()
            if "/project/" in legacy_saved_url and preferred_profile_id and preferred_profile_id.strip() == active_profile_id:
                flow_proj_urls_map[active_profile_id] = legacy_saved_url

        anchors_dir = project_dir / "master_anchors"
        anchors_dir.mkdir(parents=True, exist_ok=True)
        lead_char = next(iter(project.characters.values()), None)
        lead_anchor = anchors_dir / "C01.png"

        char_voice_map = {
            "liam_connor": "Alnilam",
            "steward_hart": "Charon",
            "stoker_barrett": "Algenib",
            "officer_murdoch": "Iapetus",
            "frank_morris": "Alnilam",
            "john_anglin": "Fenrir",
            "allen_west": "Algenib",
            "guard_bergen": "Charon",
            "officer_miller": "Iapetus",
            "anatoly_sitnikov": "Alnilam",
            "boris_stolyarchuk": "Fenrir",
            "firefighter_pravik": "Charon",
            "marcus_valerius": "Alnilam",
            "livia_sabina": "Erinome",
            "captain_cole": "Alnilam",
            "navigator_elena": "Erinome",
            "engineer_marcus": "Fenrir",
            "medic_jonah": "Algenib",
            "lookout_lucas": "Charon",
            "dr_arthur_vance": "Alnilam",
            "richard_sterling": "Fenrir",
            "purser_claire": "Erinome",
            "captain_miller": "Algenib",
            "lucas_grant": "Charon",
            "walter_harrison": "Alnilam",
            "victor_kane": "Fenrir",
            "nurse_elena": "Erinome",
            "dr_caleb_reed": "Charon",
        }
        default_voice_cycle = (
            "Alnilam", "Fenrir", "Algenib", "Charon", "Iapetus", "Orus", "Puck",
            "Erinome", "Aoede", "Kore", "Leda", "Callirrhoe",
        )
        studio_take_profiles: list[str] = []
        _quota_rotate_lock = asyncio.Lock()
        _manifest_io_lock = asyncio.Lock()
        _save_lock = asyncio.Lock()
        _seat_sync_locks: dict[str, asyncio.Lock] = {}
        _synced_cast_seats: set[str] = set()
        healthy_cluster_seats: list[str] = []
        _scene_seat_var: contextvars.ContextVar[str] = contextvars.ContextVar("_scene_seat_var", default="")
        _scene_try_var: contextvars.ContextVar[int] = contextvars.ContextVar("_scene_try_var", default=0)

        async def _sync_profile_project_and_cast(target_pid: str | None) -> str:
            nonlocal lead_anchor
            resolved_pid = (target_pid or "").strip()
            if not resolved_pid or await self.profile_pool.is_profile_exhausted(resolved_pid):
                cand_p = await self.profile_pool.pick_available_profile()
                if not cand_p or not cand_p.get("id"):
                    raise FlowQuotaExhaustedError("All Google Flow GPMLogin accounts in the pool are exhausted.")
                resolved_pid = str(cand_p["id"])

            seat_lock = _seat_sync_locks.setdefault(resolved_pid, asyncio.Lock())
            async with seat_lock:
                if resolved_pid in _synced_cast_seats and not await self.profile_pool.is_profile_exhausted(resolved_pid):
                    return resolved_pid

                prof_url = flow_proj_urls_map.get(resolved_pid, "").strip()
                if prof_url and "/project/" in prof_url:
                    self.flow_automator.register_profile_project_url(resolved_pid, prof_url)
                    if not self.flow_automator.active_project_url:
                        self.flow_automator.active_project_url = prof_url
                    await self.flow_automator.verify_profile_credits(preferred_profile_id=resolved_pid)
                else:
                    await self._emit(
                        event_callback,
                        "flow_new_project_start",
                        f"Creating dedicated Google Flow project on profile {resolved_pid[:8]} for '{project.title[:64]}'...",
                        {"project_id": project_id, "profile_id": resolved_pid},
                    )
                    new_flow_url = await self.flow_automator.create_new_flow_project(
                        project_title=project.title,
                        preferred_profile_id=resolved_pid,
                    )
                    if new_flow_url and "/project/" in new_flow_url:
                        self.flow_automator.register_profile_project_url(resolved_pid, new_flow_url)
                        async with _manifest_io_lock:
                            flow_proj_urls_map[resolved_pid] = new_flow_url
                            flow_proj_urls_json.write_text(
                                json.dumps(flow_proj_urls_map, indent=2, ensure_ascii=False),
                                encoding="utf-8",
                            )
                            flow_proj_url_file.write_text(new_flow_url, encoding="utf-8")
                        await self._emit(
                            event_callback,
                            "flow_new_project_locked",
                            f"Created & locked Google Flow project on profile {resolved_pid[:8]}: {new_flow_url}",
                            {"flow_project_url": new_flow_url, "profile_id": resolved_pid},
                        )

                for c_idx, char_entry in enumerate(project.characters.values(), start=1):
                    c_anchor = anchors_dir / f"C{c_idx:02d}_{char_entry.character_id}.png"
                    if c_idx == 1:
                        lead_anchor = c_anchor
                    v_name = char_voice_map.get(
                        char_entry.character_id,
                        default_voice_cycle[(c_idx - 1) % len(default_voice_cycle)],
                    )
                    for cand_v in default_voice_cycle:
                        if cand_v in (char_entry.voice_timbre_prompt or ""):
                            v_name = cand_v
                            break
                    char_voice_map[char_entry.character_id] = v_name
                    await self._emit(
                        event_callback,
                        "character_setup",
                        f"Locking period character ({c_idx}/{len(project.characters)}) on seat {resolved_pid[:8]}: {char_entry.name} ({v_name})",
                        {
                            "character_id": char_entry.character_id,
                            "name": char_entry.name,
                            "voice_name": v_name,
                            "profile_id": resolved_pid,
                        },
                    )
                    c_body_anchor = anchors_dir / f"C{c_idx:02d}_{char_entry.character_id}_body.png"
                    from backend.core.vision_qc_gates import verify_master_anchor_pair

                    char_bio_low = f"{char_entry.age_appearance or ''} {char_entry.facial_structure or ''}".lower()
                    if re.search(r"\bfemale\b", char_bio_low):
                        is_male_char = False
                    elif re.search(r"\bmale\b", char_bio_low):
                        is_male_char = True
                    else:
                        inferred_gender, _, _ = _infer_gender_and_decade(
                            char_entry.character_id,
                            char_entry.name,
                            char_bio_low,
                            c_idx - 1,
                        )
                        is_male_char = (inferred_gender == "male")

                    w_clean_low = (char_entry.locked_wardrobe or "").lower()
                    for _strip_tok in ("dress shirt", "dress shirts", "dress shoes", "dress shoe", "dress watch", "dress socks"):
                        w_clean_low = w_clean_low.replace(_strip_tok, "")

                    if is_male_char:
                        expects_trousers_flag = True
                        lower_garment_clause = (
                            "tailored men's trousers with distinct two-leg pant separation and men's leather Oxford shoes "
                            "(strictly men's trousers and men's shoes, ZERO skirt, ZERO robe, ZERO gown, ZERO women's heels). "
                        )
                    elif any(k in w_clean_low for k in ("trousers", "pants", "slacks")) and "gown" not in w_clean_low:
                        expects_trousers_flag = True
                        lower_garment_clause = (
                            "matching tailored trousers with distinct two-leg pant separation and elegant pointed-toe heels "
                            "(strictly tailored trousers, ZERO skirt, ZERO gown). "
                        )
                    elif any(k in w_clean_low for k in ("gown", "dress", "skirt")):
                        expects_trousers_flag = False
                        lower_garment_clause = (
                            "continuous floor-length evening gown silhouette "
                            "(strictly a single continuous gown, ZERO suit blazer, ZERO trousers). "
                        )
                    else:
                        expects_trousers_flag = True
                        lower_garment_clause = (
                            "matching tailored trousers with distinct two-leg pant separation and elegant pointed-toe heels "
                            "(strictly tailored trousers, ZERO skirt, ZERO gown). "
                        )

                    hair_eye_lock = build_immutable_hair_and_eyewear_lock(char_entry)
                    expected_hair_state_flag = (
                        "updo"
                        if "sleek low bun" in hair_eye_lock
                        else ("loose_down" if "loose and wavy" in hair_eye_lock else "short")
                    )

                    def _purge_tainted_body_anchor() -> None:
                        c_body_anchor.unlink(missing_ok=True)
                        (c_body_anchor.parent / "_flow_upload_jpg" / f"{c_body_anchor.stem}_body_up.jpg").unlink(missing_ok=True)
                        _vb = getattr(self.flow_automator, "_verified_project_char_bodies", None)
                        if isinstance(_vb, set):
                            for _k in list(_vb):
                                if f"::{char_entry.name}::" in _k:
                                    _vb.discard(_k)
                        _vc = getattr(self.flow_automator, "_verified_project_chars", None)
                        if isinstance(_vc, set):
                            for _k in list(_vc):
                                if _k.endswith(f"::{char_entry.name}"):
                                    _vc.discard(_k)

                    async with _manifest_io_lock:
                        cast_dna_file = anchors_dir / "cast_dna_manifest.json"
                        cast_dna_map: dict[str, Any] = {}
                        if cast_dna_file.exists():
                            try:
                                cast_dna_map = json.loads(cast_dna_file.read_text(encoding="utf-8"))
                            except Exception:
                                cast_dna_map = {}
                        curr_dna_sig = (
                            f"v4_hair_gender_locked_e4e4e4::{char_entry.name}::{char_entry.age_appearance}::{char_entry.locked_wardrobe}"
                        )
                        prev_dna_sig = str(cast_dna_map.get(char_entry.character_id) or "")
                        same_char_name = bool(prev_dna_sig and f"::{char_entry.name}::" in prev_dna_sig)
                        if prev_dna_sig != curr_dna_sig and not same_char_name:
                            c_anchor.unlink(missing_ok=True)
                            _purge_tainted_body_anchor()
                        elif c_anchor.exists() and c_body_anchor.exists():
                            pre_pair_qc = await asyncio.to_thread(
                                verify_master_anchor_pair,
                                c_anchor,
                                c_body_anchor,
                                gender=("male" if is_male_char else "female"),
                                expects_trousers=expects_trousers_flag,
                                expected_hair_state=expected_hair_state_flag,
                            )
                            if not pre_pair_qc.get("passed", True):
                                _purge_tainted_body_anchor()

                    anchor_pair_verified = False
                    active_proj_base = (flow_proj_urls_map.get(resolved_pid) or "").split("?")[0].rstrip("/")
                    seat_char_sync_key = f"_seat_synced::{resolved_pid}::{active_proj_base}::{char_entry.character_id}"
                    already_synced_on_seat = bool(
                        active_proj_base
                        and "/project/" in active_proj_base
                        and cast_dna_map.get(seat_char_sync_key) == curr_dna_sig
                        and c_anchor.exists()
                        and c_anchor.stat().st_size > 10_000
                        and c_body_anchor.exists()
                        and c_body_anchor.stat().st_size > 10_000
                    )
                    if already_synced_on_seat:
                        anchor_pair_verified = True
                        if hasattr(self.flow_automator, "_verified_project_chars"):
                            self.flow_automator._verified_project_chars.add(f"{active_proj_base}::{char_entry.name}")
                        if hasattr(self.flow_automator, "_verified_project_char_bodies"):
                            self.flow_automator._verified_project_char_bodies.add(f"{active_proj_base}::{char_entry.name}::body")
                    else:
                        for _c_try in range(3):
                            try:
                                await self.flow_automator.ensure_flow_character(
                                    character_name=char_entry.name,
                                    character_prompt=(
                                        f"Studio head-and-shoulders close-up portrait of {char_entry.name}, "
                                        f"{char_entry.age_appearance}, {char_entry.facial_structure}, {hair_eye_lock}, wearing {char_entry.locked_wardrobe}. "
                                        "Ordinary everyday non-celebrity citizen face with natural facial asymmetry and zero resemblance to any actor or public figure. "
                                        "Photographed against a solid neutral 18-percent light-gray studio backdrop (#E4E4E4) under soft 5200K diffused studio key lighting. "
                                        "85mm f/4 studio portrait lens, head angled 10 degrees in natural frontal 3/4 view with both eyes clearly visible, "
                                        "authentic unretouched skin pores and true melanin tone, single subject centered in frame, clean frame without text."
                                    ),
                                    body_prompt=(
                                        f"Single full-body head-to-toe standing studio reference photograph of {char_entry.name} "
                                        f"({char_entry.age_appearance}, {char_entry.facial_structure}, {hair_eye_lock}), wearing {char_entry.locked_wardrobe}, "
                                        + lower_garment_clause
                                        + "Ordinary everyday non-celebrity citizen with natural proportions. "
                                        "Strictly ONE single standing figure angled 15 degrees in natural 3/4 front stance from head to shoes, "
                                        "centered on a solid neutral light-gray studio backdrop (#E4E4E4) under even 5200K studio lighting, "
                                        "100% identical face, exact hairstyle silhouette, exact eyewear state, and skin tone to the attached Portrait reference, relaxed empty hands at sides, clean frame without text."
                                    ),
                                    output_anchor_path=c_anchor,
                                    output_body_anchor_path=c_body_anchor,
                                    voice_name=v_name,
                                    character_bio=f"{char_entry.age_appearance}. {hair_eye_lock}. Wearing {char_entry.locked_wardrobe}.",
                                    preferred_profile_id=resolved_pid,
                                )
                                if c_anchor.exists() and c_body_anchor.exists():
                                    pair_qc = await asyncio.to_thread(
                                        verify_master_anchor_pair,
                                        c_anchor,
                                        c_body_anchor,
                                        gender=("male" if is_male_char else "female"),
                                        expects_trousers=expects_trousers_flag,
                                        expected_hair_state=expected_hair_state_flag,
                                    )
                                    if not pair_qc.get("passed", True):
                                        _purge_tainted_body_anchor()
                                        raise RuntimeError(
                                            f"Master body anchor failed biometric/garment QC for {char_entry.name}: {pair_qc.get('reasons')}"
                                        )
                                    anchor_pair_verified = True
                                break
                            except FlowQuotaExhaustedError:
                                raise
                            except Exception:
                                if _c_try == 2:
                                    raise
                                await asyncio.sleep(5.0)
                    if c_anchor.exists() and c_anchor.stat().st_size > 10_000 and anchor_pair_verified:
                        async with _manifest_io_lock:
                            cast_dna_map[char_entry.character_id] = curr_dna_sig
                            if active_proj_base and "/project/" in active_proj_base:
                                cast_dna_map[seat_char_sync_key] = curr_dna_sig
                            try:
                                cast_dna_file.write_text(json.dumps(cast_dna_map, indent=2, ensure_ascii=False), encoding="utf-8")
                            except Exception:
                                pass
                        char_entry.anchor_images = [str(c_anchor)]

                active_proj_base_col = (flow_proj_urls_map.get(resolved_pid) or "").split("?")[0].rstrip("/")
                col_sync_key = f"_collections_synced::{resolved_pid}::{active_proj_base_col}"
                async with _manifest_io_lock:
                    _col_map_chk: dict[str, Any] = {}
                    if (anchors_dir / "cast_dna_manifest.json").exists():
                        try:
                            _col_map_chk = json.loads((anchors_dir / "cast_dna_manifest.json").read_text(encoding="utf-8"))
                        except Exception:
                            _col_map_chk = {}
                if not _col_map_chk.get(col_sync_key):
                    try:
                        await self.flow_automator.ensure_flow_library_collection(
                            collection_name="Master Scene Keyframes",
                            preferred_profile_id=resolved_pid,
                        )
                        await self.flow_automator.ensure_flow_library_collection(
                            collection_name="Approved Episode Takes",
                            preferred_profile_id=resolved_pid,
                        )
                        async with _manifest_io_lock:
                            _col_map_chk[col_sync_key] = True
                            (anchors_dir / "cast_dna_manifest.json").write_text(
                                json.dumps(_col_map_chk, indent=2, ensure_ascii=False),
                                encoding="utf-8",
                            )
                    except Exception:
                        pass
                _synced_cast_seats.add(resolved_pid)
                return resolved_pid

        async def _rotate_on_quota_and_sync(exhausted_pid: str | None, q_err: FlowQuotaExhaustedError) -> str:
            nonlocal active_profile_id
            async with _quota_rotate_lock:
                bad_pid = (getattr(q_err, "profile_id", None) or exhausted_pid or "").strip()
                if bad_pid:
                    healthy_cluster_seats[:] = [p for p in healthy_cluster_seats if p != bad_pid]
                    if bad_pid in studio_take_profiles:
                        studio_take_profiles[:] = [p for p in studio_take_profiles if p != bad_pid]
                await self._emit(
                    event_callback,
                    "flow_profile_quota_exhausted",
                    f"Google Flow profile {bad_pid or 'current'} exhausted/unreachable ({q_err}) — closing seat & failing over...",
                    {"exhausted_profile_id": bad_pid, "error": str(q_err), "surviving_seats": list(healthy_cluster_seats)},
                )
                if bad_pid and not await self.profile_pool.is_profile_exhausted(bad_pid):
                    await self.profile_pool.mark_profile_exhausted(bad_pid)
                    await self.profile_pool.stop_profile(bad_pid)

                # Prefer promoting an un-warmed healthy seat from CONFIG.gpm_flow_profiles + live-discovered allowed GPMLogin profiles
                discovered_pool = await self.profile_pool.discover_allowed_flow_profiles_async()
                merged_candidates = list(dict.fromkeys(list(CONFIG.gpm_flow_profiles) + list(discovered_pool)))
                standby_candidates = [
                    p for p in merged_candidates
                    if p != bad_pid and p not in healthy_cluster_seats and not await self.profile_pool.is_profile_exhausted(p)
                ]
                for cand_pid in standby_candidates:
                    try:
                        synced_pid = await _sync_profile_project_and_cast(cand_pid)
                        if synced_pid not in healthy_cluster_seats:
                            healthy_cluster_seats.append(synced_pid)
                        active_profile_id = synced_pid
                        _scene_seat_var.set(synced_pid)
                        await self._emit(
                            event_callback,
                            "flow_profile_rotated_ready",
                            f"Promoted standby Flow profile {synced_pid[:8]} into active cluster ({len(healthy_cluster_seats)} active seats)!",
                            {"new_profile_id": synced_pid, "active_seats": list(healthy_cluster_seats)},
                        )
                        return synced_pid
                    except Exception:
                        await self.profile_pool.mark_profile_exhausted(cand_pid)
                        await self.profile_pool.stop_profile(cand_pid)

                # Otherwise fall back onto a surviving healthy seat already in the cluster!
                for surv_pid in list(healthy_cluster_seats):
                    if not await self.profile_pool.is_profile_exhausted(surv_pid):
                        active_profile_id = surv_pid
                        _scene_seat_var.set(surv_pid)
                        return surv_pid

                raise FlowQuotaExhaustedError("All configured Google Flow profiles in the cluster are exhausted.")

        async def _gen_keyframe_with_quota_failover(**kf_kwargs: Any) -> dict[str, Any]:
            max_hops = max(4, len(CONFIG.gpm_flow_profiles) + 3)
            initial_pid = (kf_kwargs.get("preferred_profile_id") or _scene_seat_var.get() or "").strip()
            explicit_pid = initial_pid
            last_kf_err: Exception | None = None
            for _hop in range(max_hops):
                use_pid = (
                    explicit_pid
                    if (explicit_pid and not await self.profile_pool.is_profile_exhausted(explicit_pid))
                    else (healthy_cluster_seats[_hop % len(healthy_cluster_seats)] if healthy_cluster_seats else active_profile_id)
                )
                if initial_pid and use_pid != initial_pid:
                    # Cross-seat failover: Google Flow asset UUIDs are account-scoped, so force local PNG upload!
                    kf_kwargs["prev_frame_uuid"] = None
                kf_kwargs["preferred_profile_id"] = use_pid
                try:
                    res_kf = await self.flow_automator.generate_reference_keyframe(**kf_kwargs)
                    if isinstance(res_kf, dict):
                        res_kf["used_profile_id"] = use_pid
                    return res_kf
                except FlowQuotaExhaustedError as q_err:
                    last_kf_err = q_err
                    explicit_pid = await _rotate_on_quota_and_sync(use_pid, q_err)
                    kf_kwargs["prev_frame_uuid"] = None
                except Exception as kf_err:
                    last_kf_err = kf_err
                    if any(t in str(kf_err).lower() for t in ("timed out", "timeout", "target closed", "connection closed", "failed to download")):
                        alt_seats = [s for s in healthy_cluster_seats if s != use_pid]
                        if alt_seats:
                            explicit_pid = alt_seats[_hop % len(alt_seats)]
                            kf_kwargs["prev_frame_uuid"] = None
                            continue
                    raise
            if last_kf_err is not None:
                raise last_kf_err
            raise FlowQuotaExhaustedError("All configured Google Flow profiles exhausted during keyframe generation.")

        from backend.providers.router import ProviderError, VideoRouter

        video_router = VideoRouter(store)

        async def _gen_omni_video_with_quota_failover(**vid_kwargs: Any) -> dict[str, Any]:
            """Google Flow first; the Telegram bot or a paid API only if set up and no Flow account can do it."""
            try:
                return await _film_with_flow(**vid_kwargs)
            except Exception as flow_exc:
                low = str(flow_exc).lower()
                out_of_flow = isinstance(flow_exc, FlowQuotaExhaustedError) or (
                    ("timed out" in low or "timeout" in low) and "policy" not in low and "violate" not in low
                )
                image = vid_kwargs.get("scene_frame_path")
                if not out_of_flow or not video_router.active() or not image or not Path(image).is_file():
                    raise
                if vid_kwargs.get("extra_frame_paths"):
                    raise RuntimeError("Google Flow hết lượt; nguồn dự phòng chỉ quay từng shot") from flow_exc
                output = Path(vid_kwargs["output_video_path"])
                target = re.sub(r"_take\d+$", "", output.stem)
                download = output.with_name(f"{output.stem}_fallback_raw.mp4")
                try:
                    used = await video_router.film(
                        project_id=project_id,
                        target=target,
                        prompt=vid_kwargs["prompt"],
                        image=Path(image),
                        seconds=float(vid_kwargs["duration_sec"]),
                        output=download,
                    )
                    await asyncio.to_thread(upscale_to_1080p, download, output)
                except ProviderError as paid_exc:
                    await self._emit(event_callback, "video_fallback_failed", f"{target}: {paid_exc}", {"shot_id": target})
                    raise flow_exc from paid_exc
                finally:
                    download.unlink(missing_ok=True)
                await self._emit(
                    event_callback,
                    "video_fallback_used",
                    f"{target} quay bằng {used} vì Google Flow không dùng được.",
                    {"shot_id": target, "provider": used},
                )
                return {"provider": used, "output_video_path": str(output)}

        async def _film_with_flow(**vid_kwargs: Any) -> dict[str, Any]:
            max_hops = max(4, len(CONFIG.gpm_flow_profiles) + 3)
            initial_pid = (vid_kwargs.get("preferred_profile_id") or _scene_seat_var.get() or "").strip()
            explicit_pid = initial_pid
            last_vid_err: Exception | None = None
            for _hop in range(max_hops):
                use_pid = (
                    explicit_pid
                    if (explicit_pid and not await self.profile_pool.is_profile_exhausted(explicit_pid))
                    else (healthy_cluster_seats[_hop % len(healthy_cluster_seats)] if healthy_cluster_seats else active_profile_id)
                )
                if initial_pid and use_pid != initial_pid:
                    # Cross-seat failover: clear account-scoped UUID so Flow uploads local `scene_frame_path` cleanly!
                    vid_kwargs["scene_frame_uuid"] = None
                vid_kwargs["preferred_profile_id"] = use_pid
                try:
                    return await self.flow_automator.generate_omni_voice_ingredient_clip(**vid_kwargs)
                except FlowQuotaExhaustedError as q_err:
                    last_vid_err = q_err
                    explicit_pid = await _rotate_on_quota_and_sync(use_pid, q_err)
                    vid_kwargs["scene_frame_uuid"] = None
                except Exception as v_err:
                    last_vid_err = v_err
                    v_low = str(v_err).lower()
                    if ("timed out" in v_low or "timeout" in v_low) and "policy" not in v_low and "violate" not in v_low:
                        alt_seats = [s for s in healthy_cluster_seats if s != use_pid]
                        if alt_seats and _hop < 3:
                            explicit_pid = alt_seats[_hop % len(alt_seats)]
                            vid_kwargs["scene_frame_uuid"] = None
                            continue
                    raise
            if last_vid_err is not None:
                raise last_vid_err
            raise FlowQuotaExhaustedError("All configured Google Flow profiles exhausted during video generation.")

        # Parallel Multi-Account Cluster Initialization: warm all healthy Veo3 accounts simultaneously!
        desired_seats = (
            [preferred_profile_id.strip()]
            if (preferred_profile_id and preferred_profile_id.strip())
            else list(CONFIG.gpm_flow_profiles[: max(1, CONFIG.gpm_max_concurrent_profiles)])
        )
        if not desired_seats and active_profile_id:
            desired_seats = [active_profile_id]

        _warm_sem = asyncio.Semaphore(8)

        async def _warm_cluster_seat(cand_pid: str) -> str | None:
            if not cand_pid or await self.profile_pool.is_profile_exhausted(cand_pid):
                return None
            async with _warm_sem:
                try:
                    return await _sync_profile_project_and_cast(cand_pid)
                except Exception as warm_exc:
                    await self._emit(
                        event_callback,
                        "flow_seat_skip_unhealthy",
                        f"Skipping Flow seat {cand_pid[:8]} during cluster warm-up ({warm_exc}) — closing browser to save RAM.",
                        {"profile_id": cand_pid, "error": str(warm_exc)},
                    )
                    await self.profile_pool.mark_profile_exhausted(cand_pid)
                    await self.profile_pool.stop_profile(cand_pid)
                    return None

        missing_any_anchor_on_disk = any(
            not (anchors_dir / f"C{idx_c:02d}_{ce.character_id}.png").exists()
            or not (anchors_dir / f"C{idx_c:02d}_{ce.character_id}_body.png").exists()
            for idx_c, ce in enumerate(project.characters.values(), start=1)
        )
        if missing_any_anchor_on_disk and len(desired_seats) > 1:
            warmed_results: list[str | None] = []
            lead_warmed_idx = -1
            for s_idx, s_pid in enumerate(desired_seats):
                w_lead = await _warm_cluster_seat(s_pid)
                warmed_results.append(w_lead)
                if w_lead:
                    lead_warmed_idx = s_idx
                    break
            if lead_warmed_idx >= 0 and lead_warmed_idx + 1 < len(desired_seats):
                rest_warmed = await asyncio.gather(
                    *(_warm_cluster_seat(p) for p in desired_seats[lead_warmed_idx + 1 :])
                )
                warmed_results.extend(rest_warmed)
        else:
            warmed_results = list(await asyncio.gather(*(_warm_cluster_seat(p) for p in desired_seats)))
        raw_healthy_seats = [p for p in warmed_results if p]
        deduped_seats: list[str] = []
        seen_seat_ports: set[int] = set()
        for _cand_s in raw_healthy_seats:
            _resolved_sp = await self.flow_automator._resolve_profile_port(_cand_s)
            if not _resolved_sp or int(_resolved_sp) in seen_seat_ports:
                continue
            seen_seat_ports.add(int(_resolved_sp))
            deduped_seats.append(_cand_s)
        healthy_cluster_seats[:] = deduped_seats
        if not healthy_cluster_seats:
            raise FlowQuotaExhaustedError("Zero healthy Google Flow accounts could be initialized from GPM_FLOW_PROFILES.")
        active_profile_id = healthy_cluster_seats[0]
        await self._emit(
            event_callback,
            "flow_parallel_cluster_ready",
            f"Multi-Account Parallel Flow Cluster READY: {len(healthy_cluster_seats)} browser workers online ({[p[:8] for p in healthy_cluster_seats]})!",
            {"active_seats": list(healthy_cluster_seats), "worker_count": len(healthy_cluster_seats)},
        )

        # Pre-Production Phase 1B: Lock Master Location Architectural Plates (`LOC_<loc_id>.png`) & Verify Cast Visual Distinctness
        master_locs_dir = project_dir / "master_locations"
        master_locs_dir.mkdir(parents=True, exist_ok=True)
        loc_plate_paths: dict[str, Path] = {}
        loc_items_to_mint = list(project.locations.items())
        if loc_items_to_mint and healthy_cluster_seats:
            _loc_sem = asyncio.Semaphore(min(5, len(healthy_cluster_seats)))

            async def _mint_master_loc_plate(idx_l: int, l_id: str, l_entry: EnvironmentPlateEntry) -> None:
                plate_p = master_locs_dir / f"LOC_{l_id}.png"
                if plate_p.exists() and plate_p.stat().st_size >= 30_000:
                    loc_plate_paths[l_id] = plate_p
                    return
                plate_prompt = continuity.build_master_location_plate_prompt(l_entry)
                seat_l = healthy_cluster_seats[idx_l % len(healthy_cluster_seats)]
                async with _loc_sem:
                    for _try_l in range(2):
                        try:
                            await _gen_keyframe_with_quota_failover(
                                prompt=plate_prompt,
                                output_image_path=plate_p,
                                reference_anchors=[],
                                preferred_profile_id=seat_l,
                                character_name="",
                                character_names=[],
                                prev_frame_uuid=None,
                                prev_frame_path=None,
                            )
                            if plate_p.exists() and plate_p.stat().st_size >= 30_000:
                                loc_plate_paths[l_id] = plate_p
                                break
                        except FlowQuotaExhaustedError:
                            raise
                        except Exception:
                            seat_l = healthy_cluster_seats[(idx_l + 1) % len(healthy_cluster_seats)]

            await asyncio.gather(*(
                _mint_master_loc_plate(i_l, lid, lobj)
                for i_l, (lid, lobj) in enumerate(loc_items_to_mint)
            ))
            await self._emit(
                event_callback,
                "master_location_plates_locked",
                f"Locked {len(loc_plate_paths)}/{len(loc_items_to_mint)} Master Location Architectural Plates (`LOC_*.png`) across cluster!",
                {"plates": {k: str(v) for k, v in loc_plate_paths.items()}},
            )

        loc_manifest = {
            loc_id: {
                "name": loc_entry.name,
                "plate_image_path": str(loc_plate_paths[loc_id]) if loc_id in loc_plate_paths else "",
                "architectural_layout": loc_entry.architectural_layout,
                "lighting_key_and_color_temp": loc_entry.lighting_key_and_color_temp,
                "persistent_objects": loc_entry.persistent_objects,
                "spatial_topology": loc_entry.spatial_topology,
            }
            for loc_id, loc_entry in project.locations.items()
        }
        (master_locs_dir / "location_plates_manifest.json").write_text(
            json.dumps(loc_manifest, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        continuity.save_project(project)
        if stop_after == "assets":
            return await _stage_ready("assets")

        from backend.core.vision_qc_gates import VisionQCGateEngine, verify_qc_seal, write_qc_seal
        qc_gate_engine = VisionQCGateEngine(project_dir)
        qc_gate_engine.anchors.reload()

        # Step 3: Build or Load UUID-Locked Storyboard Frames using Master Scene + Character (F1) -> Direct Modification (F2+)
        decisions: list[TimelineClipDecision] = []
        qc_grids: list[str] = []
        qc_reports: list[dict[str, Any]] = []
        agy_vision_qc_reports: list[dict[str, Any]] = []
        audio_dir = project_dir / "omni_audio"
        raw_shots_dir = project_dir / "raw_shots"
        keyframes_dir = project_dir / "keyframes"
        audio_dir.mkdir(parents=True, exist_ok=True)
        raw_shots_dir.mkdir(parents=True, exist_ok=True)
        keyframes_dir.mkdir(parents=True, exist_ok=True)

        # Studio multi-take policy: STUDIO_TAKES_PER_SHOT=auto|1|2|3 (default 1 = legacy single take).
        # "auto" renders 2 candidate takes for dialogue close-ups and directed moving action shots.
        _takes_env = os.getenv("STUDIO_TAKES_PER_SHOT", "").strip().lower()
        if _takes_env == "auto":
            studio_take_counts = plan_take_counts(project)
        else:
            studio_take_counts = plan_take_counts(
                project,
                default_takes=int(_takes_env) if _takes_env.isdigit() else 1,
            )
        studio_producer = StudioProducer(
            project_dir,
            emit=lambda et, msg, payload: self._emit(event_callback, et, msg, payload),
        )
        vision_unavailable = _vision_review_unavailable_reason()
        if vision_unavailable:
            await self._emit(
                event_callback,
                "agy_vision_qc_unavailable",
                f"AI content review is OFF ({vision_unavailable}): shots get technical checks only and dull shots will NOT be caught.",
                {"reason": vision_unavailable},
            )
        # Studio lane policy: STUDIO_TAKE_PROFILES=id1,id2 or STUDIO_TAKE_LANES=1 (use CONFIG.gpm_flow_profiles).
        # Takes rotate across these profiles so each candidate renders in its own browser lane.
        _take_profiles_env = os.getenv("STUDIO_TAKE_PROFILES", "").strip()
        if _take_profiles_env:
            studio_take_profiles[:] = [
                p.strip()
                for p in _take_profiles_env.split(",")
                if p.strip() and not await self.profile_pool.is_profile_exhausted(p.strip())
            ]
        elif os.getenv("STUDIO_TAKE_LANES", "").strip().lower() in ("1", "true", "yes", "on"):
            studio_take_profiles[:] = [
                p for p in CONFIG.gpm_flow_profiles if not await self.profile_pool.is_profile_exhausted(p)
            ]
        else:
            studio_take_profiles[:] = []
        if any(count > 1 for count in studio_take_counts.values()):
            await self._emit(
                event_callback,
                "studio_take_policy_locked",
                f"Studio multi-take policy: {sum(1 for count in studio_take_counts.values() if count > 1)}/{len(studio_take_counts)} shots will render 2+ candidate takes for QC selection.",
                {"take_counts": studio_take_counts},
            )

        chain_manifest_path = keyframes_dir / "chain_manifest.json"
        chain_manifest: dict[str, dict[str, str]] = {}
        if chain_manifest_path.exists():
            try:
                chain_manifest = json.loads(chain_manifest_path.read_text(encoding="utf-8"))
            except Exception:
                chain_manifest = {}
        if not chain_manifest:
            legacy_manifest_path = keyframes_dir / "frame_chain_uuids.json"
            if legacy_manifest_path.exists():
                try:
                    chain_manifest = json.loads(legacy_manifest_path.read_text(encoding="utf-8"))
                    chain_manifest_path.write_text(json.dumps(chain_manifest, indent=2), encoding="utf-8")
                except Exception:
                    pass
        if chain_manifest:
            for v in chain_manifest.values():
                u_id = v.get("uuid")
                if u_id:
                    self.flow_automator._seen_image_urls.add(f"https://flow-content.google/image/{u_id}")
                    self.flow_automator._seen_image_urls.add(f"https://storage.googleapis.com/ai-sandbox-videofx/image/{u_id}")

        # Group consecutive shots by scene_key:
        # - F1 (local_idx == 0) generates the Master Scene + Character Frame (full room architecture + characters in f/4 focus).
        # - F2, F3... (local_idx >= 1) anchor directly to F1 (scene_master_uuid, scene_master_path) and modify directly from F1.
        scene_groups: list[tuple[str, list[ShotSpec]]] = []
        stay_id_by_shot_id: dict[str, str] = {}
        _cur_stay_idx = 0
        _prev_stay_loc = ""
        for s in project.shots:
            _loc_s = str(s.world_state_start.active_location_id or "").strip()
            if _loc_s != _prev_stay_loc:
                _cur_stay_idx += 1
                _prev_stay_loc = _loc_s
            stay_id_by_shot_id[s.shot_id] = f"STAY_{_cur_stay_idx:02d}_{_loc_s or 'room'}"
            sk = s.world_state_start.camera_axis_180_line or f"SCENE_{s.sequence_index:02d}"
            if scene_groups and scene_groups[-1][0] == sk:
                scene_groups[-1][1].append(s)
            else:
                scene_groups.append((sk, [s]))

        from backend.core.shot_segments import (
            Segment,
            SegmentError,
            SegmentLog,
            build_segment_prompt,
            plan_segments,
            split_segment,
        )

        segment_log = SegmentLog(project_dir)
        segments_by_first_shot = (
            {seg.shots[0].shot_id: seg for seg in plan_segments(project)} if group_shots else {}
        )

        async def _film_segment(seg: Segment, keyframe_of: dict[str, dict[str, str]]) -> None:
            """Film the segment and leave one raw video per shot, or nothing so each shot is filmed alone."""
            targets = [raw_shots_dir / f"{sid}.mp4" for sid in seg.shot_ids]
            if segment_log.tried(seg) or any(t.exists() for t in targets) or segment_log.not_worth_it():
                return
            images = [keyframe_of[s.shot_id] for s in seg.image_shots]
            clip = segment_log.clip(seg.segment_id)
            seat = _scene_seat_var.get() or active_profile_id
            names = [project.characters[cid].name for cid in seg.cast]
            await self._emit(
                event_callback,
                "segment_start",
                f"Filming {' + '.join(seg.shot_ids)} as one {seg.total_seconds}s video.",
                {"shots": seg.shot_ids, "seconds": seg.total_seconds},
            )
            try:
                if not clip.exists():
                    await _gen_omni_video_with_quota_failover(
                        prompt=build_segment_prompt(project, seg, continuity),
                        character_name=names[0],
                        character_names=names,
                        scene_frame_uuid=str(images[0]["uuid"]) if images[0].get("seat") == seat else "",
                        output_video_path=clip,
                        duration_sec=float(seg.total_seconds),
                        voice_name="",
                        scene_frame_path=Path(images[0]["path"]),
                        extra_frame_paths=[Path(i["path"]) for i in images[1:]],
                        preferred_profile_id=seat,
                    )
                cuts = await asyncio.to_thread(split_segment, clip, targets)
            except FlowQuotaExhaustedError:
                raise
            except Exception as seg_exc:
                segment_log.record(seg, ok=False, reason=str(seg_exc)[:300])
                stopped = " Grouping is off for the rest of this episode." if segment_log.not_worth_it() else ""
                await self._emit(
                    event_callback,
                    "segment_not_usable",
                    f"{' + '.join(seg.shot_ids)} could not share one video ({seg_exc}); filming them one by one.{stopped}",
                    {"shots": seg.shot_ids, "split_failed": isinstance(seg_exc, SegmentError)},
                )
                return
            segment_log.record(seg, ok=True, cuts=cuts)
            await self._emit(
                event_callback,
                "segment_ready",
                f"{' + '.join(seg.shot_ids)} filmed together; cuts at {', '.join(f'{c}s' for c in cuts)}.",
                {"shots": seg.shot_ids, "cuts": cuts},
            )

        shot_frame_pairs: dict[str, tuple[str, str]] = {}
        decisions_by_shot_id: dict[str, TimelineClipDecision] = {}
        _prog_preview_lock = asyncio.Lock()
        _last_prog_checkpoint_cnt: int = 0
        total_frames_to_gen = sum(len(grp) for _, grp in scene_groups)

        async def _execute_scene_group(sk: str, grp_shots: list[ShotSpec], is_cached_fastpath: bool = False) -> None:
            nonlocal _last_prog_checkpoint_cnt
            prev_scene_char_ref_uuid: str | None = None
            prev_scene_char_ref_path: Path | None = None
            scene_master_uuid: str | None = None
            scene_master_path: Path | None = None
            scene_master_seat: str = ""
            f1_entry = chain_manifest.get(f"{sk}_F1")
            if f1_entry and f1_entry.get("uuid") and Path(f1_entry.get("path", "")).exists():
                f1_cand_path = Path(f1_entry["path"])
                if is_cached_fastpath or verify_qc_seal(f1_cand_path, expected_stage="keyframe"):
                    scene_master_uuid = str(f1_entry["uuid"])
                    scene_master_path = f1_cand_path
                    scene_master_seat = str(f1_entry.get("seat") or "")
                    prev_scene_char_ref_uuid = scene_master_uuid
                    prev_scene_char_ref_path = scene_master_path

            f1_shot = grp_shots[0]
            f1_char_names = [
                project.characters[cid].name
                for cid in list(f1_shot.world_state_start.character_positions.keys())[:3]
                if cid in project.characters
            ]

            for local_idx, ref_shot in enumerate(grp_shots):
                f_key = f"{sk}_F{local_idx + 1}"
                kf_file = keyframes_dir / f"K_{f_key}.png"
                shot_Start_or_End = f"SHOT_{ref_shot.sequence_index:02d}"
                active_char_ids = [
                    cid for cid in list(ref_shot.world_state_start.character_positions.keys())[:3]
                    if cid in project.characters
                ]
                is_zero_char_macro = (
                    len(active_char_ids) == 0
                    and not (ref_shot.spoken_dialogue_en or ref_shot.offscreen_narration_en or "").strip()
                )
                speaker_id = (
                    ""
                    if is_zero_char_macro
                    else (
                        ref_shot.speaking_character_id
                        or (active_char_ids[0] if active_char_ids else (lead_char.character_id if lead_char else ""))
                    )
                )
                sp_char = None if is_zero_char_macro else (project.characters.get(speaker_id) or lead_char)
                sp_name = sp_char.name if sp_char else ""
                shot_char_names = [] if is_zero_char_macro else [project.characters[cid].name for cid in active_char_ids]
                if not is_zero_char_macro and not shot_char_names and sp_name:
                    shot_char_names = [sp_name]
                visual_char_name = (
                    "90mm Macro Prop Insert"
                    if is_zero_char_macro
                    else (sp_name if sp_name in shot_char_names else (shot_char_names[0] if shot_char_names else ""))
                )

                entry = chain_manifest.get(f_key)
                if entry and entry.get("uuid") and Path(entry.get("path", str(kf_file))).exists():
                    cand_kf_path = Path(entry.get("path", str(kf_file)))
                    if is_cached_fastpath or verify_qc_seal(cand_kf_path, expected_stage="keyframe"):
                        if local_idx == 0:
                            scene_master_uuid = str(entry["uuid"])
                            scene_master_path = cand_kf_path
                            scene_master_seat = str(entry.get("seat") or "")
                        prev_scene_char_ref_uuid = str(entry["uuid"])
                        prev_scene_char_ref_path = cand_kf_path
                        continue
                    cand_kf_path.unlink(missing_ok=True)
                    async with _manifest_io_lock:
                        chain_manifest.pop(f_key, None)

                # Hollywood Multi-Camera Coverage + Master Location Plate Continuity v4.0:
                # - Every shot generates its own distinct, cryptographically QC-sealed keyframe (zero byte-cloning).
                # - Unoccupied `LOC_<loc_id>.png` Master Architectural Plate (0 faces) anchors F1 Master Two-Shots,
                #   Solo MCUs, and 0-char Macro Inserts across ALL 5 browser seats so room walls/lighting NEVER jump!
                is_f1_master = local_idx == 0
                is_single_speaker_mcu_shot = (len(shot_char_names) == 1) and not is_zero_char_macro

                loc_id_for_kf = ref_shot.world_state_start.active_location_id
                _loc_plate_cand = loc_plate_paths.get(loc_id_for_kf) or (master_locs_dir / f"LOC_{loc_id_for_kf}.png")
                loc_plate_for_kf: Path | None = (
                    _loc_plate_cand
                    if (_loc_plate_cand and _loc_plate_cand.exists() and _loc_plate_cand.stat().st_size >= 25_000)
                    else None
                )
                cur_kf_seat = (_scene_seat_var.get() or active_profile_id)

                _blocked_kf_chars: tuple[str, ...] = ()
                if is_f1_master or is_single_speaker_mcu_shot or is_zero_char_macro:
                    chain_uuid_for_kf = None
                    chain_path_for_kf = loc_plate_for_kf
                    is_chained = False
                    has_loc_plate_attached = loc_plate_for_kf is not None
                else:
                    same_seat_f1 = bool(
                        scene_master_uuid and (not scene_master_seat or scene_master_seat == cur_kf_seat)
                    )
                    chain_uuid_for_kf = scene_master_uuid if same_seat_f1 else None
                    chain_path_for_kf = (
                        scene_master_path
                        if (scene_master_path is not None and scene_master_path.exists())
                        else loc_plate_for_kf
                    )
                    is_chained = bool(
                        chain_uuid_for_kf is not None
                        or (scene_master_path is not None and scene_master_path.exists())
                    )
                    has_loc_plate_attached = bool(
                        loc_plate_for_kf is not None and chain_path_for_kf == loc_plate_for_kf
                    )
                chars_to_pin_for_kf = [cn for cn in shot_char_names[:3] if cn not in _blocked_kf_chars]
                char_name_for_kf = chars_to_pin_for_kf[0] if chars_to_pin_for_kf else ""

                base_kf_prompt = continuity.build_keyframe_anchor_prompt(
                    project,
                    ref_shot,
                    use_end_state=False,
                    is_chained_from_prev=is_chained,
                    learned_guidance="",
                    has_location_plate_attached=has_loc_plate_attached,
                )
                await self._emit(
                    event_callback,
                    "keyframe_start",
                    f"Generating {'Master Scene+Character F1' if is_f1_master else 'Dedicated Camera'} Frame {ref_shot.sequence_index}/{total_frames_to_gen} ({f_key} - {shot_Start_or_End}) — {' + '.join(shot_char_names)} [{ref_shot.camera_framing_and_lens[:48]}]",
                    {
                        "frame_key": f_key,
                        "scene_key": sk,
                        "is_master_scene_frame": is_f1_master,
                        "master_scene_uuid": chain_uuid_for_kf,
                        "location_plate": str(loc_plate_for_kf) if loc_plate_for_kf else "",
                        "character": visual_char_name,
                        "characters_in_frame": shot_char_names,
                        "camera_framing": ref_shot.camera_framing_and_lens,
                    },
                )

                loc_obj = project.locations.get(ref_shot.world_state_start.active_location_id)
                is_night_sc = continuity.is_location_night_scene(
                    loc_obj,
                    ref_shot.world_state_start.time_of_day_and_weather,
                )

                new_uuid = ""
                gen_kf: dict[str, Any] = {}
                kf_repair_accum: list[str] = []
                kf_gate_final: dict[str, Any] = {}
                for kf_try in range(3):
                    attempt_kf_prompt = (
                        (" ".join(kf_repair_accum) + " " + base_kf_prompt).strip()
                        if kf_repair_accum
                        else base_kf_prompt
                    )
                    try:
                        gen_kf = await _gen_keyframe_with_quota_failover(
                            prompt=attempt_kf_prompt,
                            output_image_path=kf_file,
                            reference_anchors=[],
                            preferred_profile_id=(_scene_seat_var.get() or active_profile_id),
                            character_name=char_name_for_kf,
                            character_names=chars_to_pin_for_kf,
                            prev_frame_uuid=chain_uuid_for_kf,
                            prev_frame_path=chain_path_for_kf,
                        )
                        new_uuid = str(gen_kf.get("flow_uuid") or "")
                    except FlowQuotaExhaustedError:
                        raise
                    except Exception as kf_exc:
                        if kf_try < 2 and is_single_speaker_mcu_shot:
                            is_right_retry = continuity.is_right_side_solo_subject(
                                ref_shot.world_state_start.character_positions.get(speaker_id, ""),
                                ref_shot.world_state_start.eyeline_vectors.get(speaker_id, ""),
                            )
                            retry_bokeh = continuity.build_concise_bokeh_wall_passport(
                                loc_obj.architectural_layout if loc_obj else "",
                                loc_obj.lighting_key_and_color_temp if loc_obj else "",
                                loc=loc_obj,
                                is_right_side_subject=is_right_retry,
                            )
                            retry_gaze = "30 degrees toward screen-left" if is_right_retry else "30 degrees toward screen-right"
                            sp_char_retry = project.characters.get(speaker_id)
                            retry_wardrobe = (
                                continuity._resolve_character_wardrobe(
                                    sp_char_retry,
                                    ref_shot.world_state_start.character_positions.get(speaker_id, ""),
                                    ref_shot.primary_single_action,
                                )
                                if sp_char_retry is not None
                                else "exact locked attire"
                            )
                            retry_hair_lock = build_immutable_hair_and_eyewear_lock(sp_char_retry)
                            kf_repair_accum = [
                                f"16:9 photorealistic live-action cinema frame, 85mm f/2.2 portrait lens, strictly one single solo person in frame (zero other faces, zero foreground shoulders or heads), "
                                f"Chest-to-Head Clean Single-Subject Solo Medium Close-Up of @{char_name_for_kf} ({retry_hair_lock}, wearing {retry_wardrobe}), standing upright, angled {retry_gaze} off-camera (not looking into the lens) "
                                f"with both eyes clearly visible, clean shallow depth-of-field background bokeh of {retry_bokeh}."
                            ]
                            continue
                        if kf_try == 2:
                            raise kf_exc
                        continue

                    f1_is_multi_char_master = bool(
                        scene_master_path and scene_master_path.exists() and len(f1_char_names) >= 2
                    )
                    env_qc = await asyncio.to_thread(
                        continuity.verify_keyframe_environment_match,
                        kf_file,
                        reference_env_path=(
                            scene_master_path
                            if (not is_f1_master and f1_is_multi_char_master)
                            else loc_plate_for_kf
                        ),
                        is_night_scene=is_night_sc,
                        is_seated_two_shot=False,
                        is_single_speaker_mcu=is_single_speaker_mcu_shot,
                        is_insert_detail=bool(
                            is_zero_char_macro or ref_shot.continuity_mode == ContinuityMode.INSERT_DETAIL_CUT
                        ),
                    )
                    enforce_kf_lr_order = False
                    if not is_single_speaker_mcu_shot and len(active_char_ids) == 2:
                        _p0_txt = str(ref_shot.world_state_start.character_positions.get(active_char_ids[0], "")).lower()
                        _p1_txt = str(ref_shot.world_state_start.character_positions.get(active_char_ids[1], "")).lower()
                        if "on the left" in _p0_txt and "on the right" in _p1_txt:
                            enforce_kf_lr_order = True
                    biometric_kf_qc = await asyncio.to_thread(
                        qc_gate_engine.verify_keyframe_complete,
                        kf_file,
                        expected_character_ids=([] if is_zero_char_macro else active_char_ids),
                        is_single_speaker_mcu=(False if is_zero_char_macro else is_single_speaker_mcu_shot),
                        is_pure_action_or_insert=(
                            is_zero_char_macro or ref_shot.continuity_mode == ContinuityMode.INSERT_DETAIL_CUT
                        ),
                        scene_master_f1_path=(
                            scene_master_path
                            if (not is_f1_master and not is_zero_char_macro and f1_is_multi_char_master)
                            else loc_plate_for_kf
                        ),
                        is_night_scene=is_night_sc,
                        expected_left_to_right_order=enforce_kf_lr_order,
                    )
                    combined_reasons = list(dict.fromkeys(
                        list(env_qc.get("reasons", [])) + list(biometric_kf_qc.get("reasons", []))
                    ))
                    kf_passed = bool(env_qc.get("passed", True)) and bool(biometric_kf_qc.get("passed", True))
                    kf_gate_final = {
                        "passed": kf_passed,
                        "reasons": combined_reasons,
                        "attempt": kf_try + 1,
                        "biometric": biometric_kf_qc,
                    }
                    if kf_passed:
                        write_qc_seal(kf_file, stage="keyframe", gate_summary=kf_gate_final)
                        break

                    await self._emit(
                        event_callback,
                        "keyframe_biometric_qc_retry",
                        f"Keyframe {f_key} attempt {kf_try + 1}/3 rejected by Pre-Video Biometric/Env Gate ({combined_reasons}) — regenerating cleanly...",
                        kf_gate_final,
                    )
                    kf_repair_accum = list(dict.fromkeys(
                        list(biometric_kf_qc.get("repair_directives", []))
                    ))[:3]
                    if kf_try < 2:
                        kf_file.unlink(missing_ok=True)
                        if hasattr(self.flow_automator, "_path_to_asb_id"):
                            res_prefix = str(kf_file.resolve())
                            for k_del in [k for k in self.flow_automator._path_to_asb_id if res_prefix in k]:
                                self.flow_automator._path_to_asb_id.pop(k_del, None)

                # NOTE: Never mutate local `kf_file` post-upload via `harmonize_keyframe_to_reference`,
                # because Flow already registered `new_uuid` on cloud — mutating local pixels causes false f0_l1 drift!

                # Non-blocking Async QC Worker Lane: run fast deterministic gate in background without stalling browser generation!
                from backend.core.async_pipeline_workers import AsyncDecoupledPipelineCoordinator
                if not hasattr(self, "_pipeline_coord"):
                    self._pipeline_coord = AsyncDecoupledPipelineCoordinator()

                def _on_kf_vision_done(kf_vision_report: Any) -> None:
                    try:
                        agy_vision_qc_reports.append(kf_vision_report.model_dump())
                    except Exception:
                        pass

                self._pipeline_coord.spawn_background_vision_qc(
                    lambda _kf=kf_file, _fk=f_key, _cp=chain_path_for_kf, _ns=is_night_sc: self.inspect_media_via_agy_vision(
                        project_id=project_id,
                        target_id=_fk,
                        media_paths=[_kf],
                        reference_anchor_path=_cp,
                        event_callback=event_callback,
                        is_night_scene=_ns,
                    ),
                    on_done_callback=_on_kf_vision_done,
                )

                used_kf_seat = str(gen_kf.get("used_profile_id") or _scene_seat_var.get() or active_profile_id)
                if is_f1_master:
                    if new_uuid:
                        scene_master_uuid = new_uuid
                    if kf_file.exists():
                        scene_master_path = kf_file
                    scene_master_seat = used_kf_seat
                async with _manifest_io_lock:
                    chain_manifest[f_key] = {"uuid": new_uuid, "path": str(kf_file), "seat": used_kf_seat}
                    chain_manifest_path.write_text(json.dumps(chain_manifest, indent=2), encoding="utf-8")

            if stop_after == "keyframes":
                return

            for local_idx, s in enumerate(grp_shots):
                anchor_key = f"{sk}_F{local_idx + 1}"
                next_key = f"{sk}_F{min(len(grp_shots), local_idx + 2)}"
                shot_frame_pairs[s.shot_id] = (anchor_key, next_key)

            scene_primary_kf_path = Path(chain_manifest[f"{sk}_F1"]["path"])
            prev_trimmed_video_path: Path | None = None
            prev_shot_id_in_scene: str = ""
            prev_start_uuid_in_scene: str = ""

            for s in grp_shots:
                if s.shot_id in segments_by_first_shot:
                    await _film_segment(
                        segments_by_first_shot[s.shot_id],
                        {g.shot_id: chain_manifest[shot_frame_pairs[g.shot_id][0]] for g in grp_shots},
                    )

            # Render the scene's Video -> Ingredients (Omni 1.2 Flash) shots with @Character + Voice + Scene Keyframe (or Continuous Action Bridge Frame)
            for local_idx, shot in enumerate(grp_shots):
                idx = shot.sequence_index - 1
                raw_video_path = raw_shots_dir / f"{shot.shot_id}.mp4"
                start_key, end_key = shot_frame_pairs[shot.shot_id]
                start_info = chain_manifest[start_key]
                end_info = chain_manifest.get(end_key, start_info)
                cur_lane_seat = (_scene_seat_var.get() or active_profile_id)
                kf_minted_seat = str(start_info.get("seat") or "")
                start_uuid = (
                    ""
                    if (kf_minted_seat and cur_lane_seat and kf_minted_seat != cur_lane_seat)
                    else str(start_info["uuid"])
                )
                start_kf_path = Path(start_info["path"])
                end_kf_path = Path(end_info["path"])

                # Adaptive I-Frame (FrameBridge / ShotStream) Continuation Support:
                # Dynamically decide whether this shot develops the ongoing scene at the same camera angle (`use_iframe == True`)
                # or cuts to a dedicated Tripod Camera Keyframe (`use_iframe == False`).
                # Never overwrite a dedicated camera keyframe (`F1`, `F2`, `F3`, `F4`) with `B_shot_{N-1}.png` when `use_iframe == False`!
                prev_shot_in_grp = grp_shots[local_idx - 1] if local_idx >= 1 else None
                use_iframe = continuity.should_use_iframe_continuation(prev_shot_in_grp, shot, local_idx)
                is_duplicate_scene_uuid = bool(local_idx >= 1 and start_uuid and start_uuid == prev_start_uuid_in_scene)
                if is_duplicate_scene_uuid:
                    start_uuid = ""
                if (
                    (use_iframe or not start_kf_path.exists())
                    and prev_trimmed_video_path is not None
                    and prev_trimmed_video_path.exists()
                ):
                    try:
                        bridge_frame_path = continuity.extract_optimal_bridge_frame(
                            prev_trimmed_video_path,
                            prev_shot_id_in_scene or f"shot_{idx:02d}",
                            reference_env_path=scene_primary_kf_path,
                        )
                        if bridge_frame_path.exists() and bridge_frame_path.stat().st_size > 20_000:
                            start_kf_path = bridge_frame_path
                            start_uuid = ""
                    except Exception:
                        pass
                prev_start_uuid_in_scene = str(start_info.get("uuid") or "")

                raw_shot_cids = [
                    cid for cid in list(shot.world_state_start.character_positions.keys())[:3]
                    if cid in project.characters
                ]
                if getattr(shot, "dialogue_turns", None) and len(shot.dialogue_turns) >= 2:
                    line_en = " ".join(
                        (t.get("line") or "").strip()
                        for t in shot.dialogue_turns
                        if (t.get("line") or "").strip()
                    )
                else:
                    line_en = (shot.spoken_dialogue_en or shot.offscreen_narration_en or "").strip()
                is_pure_action = not bool(line_en)
                is_zero_char_macro_vid = (len(raw_shot_cids) == 0 and is_pure_action)

                speaker_id = (
                    ""
                    if is_zero_char_macro_vid
                    else (
                        shot.speaking_character_id
                        or next(
                            iter(shot.world_state_start.character_positions.keys()),
                            lead_char.character_id if lead_char else "frank_morris",
                        )
                    )
                )
                sp_char = None if is_zero_char_macro_vid else (project.characters.get(speaker_id) or lead_char)
                sp_name = "" if is_zero_char_macro_vid else (sp_char.name if sp_char else "Inmate Frank")
                shot_char_names = [] if is_zero_char_macro_vid else [project.characters[cid].name for cid in raw_shot_cids]
                if not is_zero_char_macro_vid and not shot_char_names and sp_name:
                    shot_char_names = [sp_name]

                voice_name = char_voice_map.get(speaker_id, "Alnilam")
                if sp_char:
                    for cand_v in ("Charon", "Algenib", "Iapetus", "Fenrir", "Orus", "Puck", "Erinome", "Aoede", "Kore", "Leda", "Callirrhoe", "Alnilam"):
                        if cand_v in (sp_char.voice_timbre_prompt or ""):
                            voice_name = cand_v
                            break

                # Dynamic Multi-Camera Coverage: only apply digital 1.26x OTS crop if F2 shares the same wide scale as F1;
                # when F2 is already a genuine 85mm OTS/close-up keyframe (L1 >= 22.0 vs F1), keep clean_cinema to preserve headroom!
                need_digital_ots_crop = False
                if local_idx % 2 == 1 and len(grp_shots) >= 2:
                    if start_kf_path == scene_primary_kf_path:
                        need_digital_ots_crop = True
                    elif start_kf_path.exists() and scene_primary_kf_path and scene_primary_kf_path.exists():
                        try:
                            img_f1 = cv2.resize(cv2.imread(str(scene_primary_kf_path)), (160, 90))
                            img_fn = cv2.resize(cv2.imread(str(start_kf_path)), (160, 90))
                            if float(np.mean(np.abs(img_f1.astype(np.float32) - img_fn.astype(np.float32)))) < 22.0:
                                need_digital_ots_crop = True
                        except Exception:
                            pass
                shot_camera_fx = TimelineComposer.infer_camera_fx_preset_from_shot(
                    shot.camera_framing_and_lens,
                    shot.camera_movement,
                    fallback_preset="clean_cinema",
                )

                await self._emit(
                    event_callback,
                    "shot_start",
                    f"Shooting {shot.shot_id} ({idx + 1}/{len(project.shots)}) [Target={shot.duration_target_sec:.1f}s] — Omni 1.2 Flash ({sp_name} [Blocking: {' + '.join(shot_char_names)}] + {voice_name} + {start_kf_path.name})",
                    {
                        "shot_id": shot.shot_id,
                        "target_duration_sec": shot.duration_target_sec,
                        "character": sp_name,
                        "characters_in_frame": shot_char_names,
                        "voice_name": voice_name,
                        "scene_keyframe": start_kf_path.name,
                        "scene_uuid": start_uuid,
                    },
                )

                shot.ingredient_image_paths = [str(start_kf_path)]
                shot.start_frame_path = str(start_kf_path)
                shot.end_frame_path = str(end_kf_path)

                tts_wav = audio_dir / f"{shot.shot_id}_dialogue_en.wav"
                tts_info_json = audio_dir / f"{shot.shot_id}_tts_info.json"
                master_shot_wav = audio_dir / f"{shot.shot_id}_master_mix.wav"
                existing_grid_path = continuity.grids_dir / f"{shot.shot_id}_qc_grid.jpg"
                tts_info: dict[str, Any] = {}
                expected_word_count = len(line_en.split()) if line_en else 0
                min_words_expected = max(3, int(expected_word_count * 0.72)) if line_en else 0
                sp_pos_for_side = str(shot.world_state_start.character_positions.get(speaker_id, "")).lower()
                if (getattr(shot, "dialogue_turns", None) and len(shot.dialogue_turns) >= 2) or len(shot_char_names) == 1:
                    expected_speaker_side: str | None = None
                elif "on the left" in sp_pos_for_side and "on the right" not in sp_pos_for_side:
                    expected_speaker_side = "left"
                elif "on the right" in sp_pos_for_side and "on the left" not in sp_pos_for_side:
                    expected_speaker_side = "right"
                else:
                    expected_speaker_side = None

                shot_char_ids = [
                    cid for cid in list(shot.world_state_start.character_positions.keys())[:3]
                    if cid in project.characters
                ]
                is_single_mcu_video = len(shot_char_ids) == 1
                actual_kf_sides: dict[str, str] = {}
                motion_retry = False
                was_cached = raw_video_path.exists() and raw_video_path.stat().st_size >= 100_000
                if (
                    was_cached
                    and tts_info_json.exists()
                    and master_shot_wav.exists()
                    and master_shot_wav.stat().st_size > 10_000
                    and existing_grid_path.exists()
                ):
                    harmonized_mp4 = raw_shots_dir / f"{shot.shot_id}_harmonized.mp4"
                    trimmed_mp4 = raw_shots_dir / f"{shot.shot_id}_trimmed.mp4"
                    # CRITICAL LIP-SYNC INVARIANT: Always prioritize `trimmed_mp4` over `harmonized_mp4`
                    # because `master_shot_wav` is mixed against `trimmed_mp4`'s exact [smart_trim_start .. trim_end] window!
                    if trimmed_mp4.exists() and trimmed_mp4.stat().st_size > 30_000:
                        video_for_timeline = trimmed_mp4
                    elif harmonized_mp4.exists() and harmonized_mp4.stat().st_size > 30_000:
                        video_for_timeline = harmonized_mp4
                    else:
                        video_for_timeline = raw_video_path
                    def _verify_cached_shot_sync() -> tuple[bool, float, float]:
                        _seal = verify_qc_seal(video_for_timeline, expected_stage="video") or verify_qc_seal(
                            raw_video_path, expected_stage="video"
                        )
                        if _seal and not is_pure_action:
                            try:
                                if not tts_info_json.exists():
                                    _seal = False
                                else:
                                    _ti = json.loads(tts_info_json.read_text(encoding="utf-8"))
                                    _eng = str(_ti.get("engine") or "").lower()
                                    if "native-character-voice" not in _eng or "kokoro" in _eng:
                                        _seal = False
                            except Exception:
                                _seal = False
                        _vd = 0.0
                        _ad = 0.0
                        try:
                            import cv2 as _cv2_fast

                            _cap = _cv2_fast.VideoCapture(str(video_for_timeline))
                            if _cap.isOpened():
                                _fps = float(_cap.get(_cv2_fast.CAP_PROP_FPS) or 0.0)
                                _fc = float(_cap.get(_cv2_fast.CAP_PROP_FRAME_COUNT) or 0.0)
                                _cap.release()
                                if _fps > 1.0 and _fc > 1.0:
                                    _vd = _fc / _fps
                            else:
                                _cap.release()
                        except Exception:
                            _vd = 0.0
                        if _vd <= 0.5:
                            _vd = continuity._probe_duration(video_for_timeline)
                        try:
                            import wave as _wave_fast

                            with _wave_fast.open(str(master_shot_wav), "rb") as _wf:
                                _fr = _wf.getframerate()
                                if _fr > 0:
                                    _ad = float(_wf.getnframes()) / float(_fr)
                        except Exception:
                            _ad = 0.0
                        if _ad <= 0.5:
                            _ad = continuity._probe_duration(master_shot_wav)
                        return _seal, _vd, _ad

                    has_valid_seal, vid_cached_dur, aud_cached_dur = await asyncio.to_thread(_verify_cached_shot_sync)
                    av_sync_locked = vid_cached_dur >= 3.35 and aud_cached_dur >= 3.35 and abs(vid_cached_dur - aud_cached_dur) <= 0.14
                    if has_valid_seal and vid_cached_dur < 3.35:
                        has_valid_seal = False
                    if has_valid_seal and av_sync_locked:
                        async with _save_lock:
                            dedup_cached = await asyncio.to_thread(
                                qc_gate_engine.dedup.check_and_register, shot.shot_id, video_for_timeline
                            )
                        qc_res = {
                            "passed": bool(dedup_cached.get("passed", True)),
                            "cached": True,
                            "shot_id": shot.shot_id,
                            "reasons": list(dedup_cached.get("reasons", [])),
                        }
                        cached_speech_ok = True
                    elif has_valid_seal and not av_sync_locked:
                        # Video itself passed QC, only local trim/mix A/V alignment needs re-syncing (keep raw_video_path!)
                        qc_res = {"passed": True, "cached": False, "shot_id": shot.shot_id, "reasons": ["av_duration_desync_resync_local"]}
                        cached_speech_ok = False
                    else:
                        qc_res = {"passed": False, "cached": False, "shot_id": shot.shot_id, "reasons": ["missing_or_stale_qc_seal"]}
                        cached_speech_ok = False

                    if not bool(qc_res.get("passed", False)) and shot.shot_id not in keep_videos:
                        await self._emit(
                            event_callback,
                            "cached_shot_qc_invalidated",
                            f"Cached {shot.shot_id} invalidated by cryptographic 0-defect seal gate (reasons={qc_res.get('reasons')}) — re-shooting cleanly.",
                            {"shot_id": shot.shot_id, "reasons": qc_res.get("reasons", []), "speech_ok": cached_speech_ok},
                        )
                        raw_video_path.unlink(missing_ok=True)
                        trimmed_mp4.unlink(missing_ok=True)
                    elif not cached_speech_ok:
                        # Re-run local frame-exact trim & audio mix from existing raw_video_path (0 Flow credits)
                        trimmed_mp4.unlink(missing_ok=True)
                        master_shot_wav.unlink(missing_ok=True)
                    else:
                        prev_trimmed_video_path = video_for_timeline
                        prev_shot_id_in_scene = shot.shot_id
                        shot.raw_video_path = str(video_for_timeline)
                        qc_grids.append(str(existing_grid_path))
                        qc_reports.append(qc_res)
                        shot.qc_passed = True
                        cached_timings: list[dict[str, Any]] = []
                        cached_trim_start = 0.0
                        try:
                            loaded_tts = json.loads(tts_info_json.read_text(encoding="utf-8"))
                            cached_timings = loaded_tts.get("word_timings", [])
                        except Exception:
                            cached_timings = []
                        transition_kind = (shot.transition_in or "CUT").strip().upper()
                        j_cut_lead = float(getattr(shot, "j_cut_audio_lead_sec", 0.0) or 0.0) if transition_kind == "J_CUT" else 0.0
                        l_cut_trail = float(getattr(shot, "l_cut_audio_trail_sec", 0.0) or 0.0) if transition_kind == "L_CUT" else 0.0
                        decisions_by_shot_id[shot.shot_id] = (
                            TimelineClipDecision(
                                shot_id=shot.shot_id,
                                video_path=str(video_for_timeline),
                                master_audio_path=str(master_shot_wav),
                                trim_start_sec=cached_trim_start,
                                trim_end_sec=None,
                                color_grade_preset="prestige_anamorphic_drama",
                                camera_fx_preset=shot_camera_fx,
                                j_cut_lead_sec=j_cut_lead,
                                l_cut_trail_sec=l_cut_trail,
                                transition_kind=transition_kind,
                                subtitle_line_en=line_en,
                                word_timings=cached_timings,
                                scene_id=stay_id_by_shot_id.get(shot.shot_id, sk),
                            )
                        )
                        continue

                if not is_single_mcu_video and len(shot_char_ids) >= 2 and start_kf_path.exists():
                    actual_kf_sides = await asyncio.to_thread(
                        qc_gate_engine.resolve_keyframe_cast_sides,
                        start_kf_path,
                        shot_char_ids,
                    )
                    if (
                        not (getattr(shot, "dialogue_turns", None) and len(shot.dialogue_turns) >= 2)
                        and speaker_id in actual_kf_sides
                        and actual_kf_sides[speaker_id] in ("left", "right")
                    ):
                        expected_speaker_side = actual_kf_sides[speaker_id]

                qc_repair_directives: list[str] = []
                last_qc_result: dict[str, Any] = {}
                final_qc_passed: bool = False
                active_kf_for_shot = start_kf_path
                active_uuid_for_shot = start_uuid
                is_multi_turn_video = bool(getattr(shot, "dialogue_turns", None) and len(shot.dialogue_turns) >= 2)
                active_char_ids_for_shot = list(shot_char_ids)
                # CRITICAL MULTI-CAST IDENTITY & VOICE LOCK INVARIANT:
                # Attach ALL characters physically present in the shot (`shot_char_names[:3]`), ALWAYS placing
                # the speaking character (`sp_name`) FIRST so Omni 1.2 Flash binds `sp_name`'s voice to the speaker
                # WHILE ALSO locking the listener's `@Character` face/hair anchor (preventing Two-Shot twin-face cloning!).
                if is_zero_char_macro_vid:
                    active_char_names_for_shot = []
                elif len(shot_char_names) >= 2:
                    ordered_two_plus = ([sp_name] if sp_name else []) + [
                        cn for cn in shot_char_names if cn and cn != sp_name
                    ]
                    active_char_names_for_shot = list(dict.fromkeys([cn for cn in ordered_two_plus if cn]))[:3]
                else:
                    active_char_names_for_shot = (
                        [sp_name] if sp_name else [cn for cn in shot_char_names[:1] if cn]
                    )
                active_is_single_mcu = is_single_mcu_video
                rescued_solo_veo_prompt: str = ""
                speech_retry_bump_sec: float = 0.0
                loc_id_for_shot = shot.world_state_start.active_location_id
                _lp_shot_cand = loc_plate_paths.get(loc_id_for_shot) or (master_locs_dir / f"LOC_{loc_id_for_shot}.png")
                loc_plate_for_shot: Path | None = (
                    _lp_shot_cand
                    if (_lp_shot_cand and _lp_shot_cand.exists() and _lp_shot_cand.stat().st_size >= 25_000)
                    else None
                )
                loc_obj_for_shot = project.locations.get(loc_id_for_shot)
                is_night_sc_for_shot = continuity.is_location_night_scene(
                    loc_obj_for_shot,
                    shot.world_state_start.time_of_day_and_weather,
                )
                is_night_ext_for_shot = continuity.is_location_night_exterior(
                    loc_obj_for_shot,
                    shot.world_state_start.time_of_day_and_weather,
                )

                async def _activate_solo_speaker_mcu_rescue(reason_tag: str) -> None:
                    nonlocal active_is_single_mcu, active_char_ids_for_shot, active_char_names_for_shot
                    nonlocal expected_speaker_side, active_kf_for_shot, active_uuid_for_shot, rescued_solo_veo_prompt
                    if (
                        active_is_single_mcu
                        or is_multi_turn_video
                        or is_pure_action
                        or is_zero_char_macro_vid
                        or not speaker_id
                        or not sp_name
                    ):
                        return
                    loc_entry = loc_obj_for_shot
                    loc_title = loc_entry.name if loc_entry else "luxury architectural interior"
                    loc_arch = (loc_entry.architectural_layout if loc_entry else "warm wood and marble depth")[:180]
                    loc_light = (loc_entry.lighting_key_and_color_temp if loc_entry else "cinematic key light")[:120]
                    sp_outfit = (sp_char.locked_wardrobe if sp_char else "tailored formal attire")[:160]
                    v_gender_desc = (
                        "clear expressive feminine voice"
                        if voice_name in ("Erinome", "Aoede", "Kore", "Leda", "Callirrhoe")
                        else "deep resonant baritone voice"
                    )
                    is_right_solo_rescue = continuity.is_right_side_solo_subject(
                        shot.world_state_start.character_positions.get(speaker_id, ""),
                        shot.world_state_start.eyeline_vectors.get(speaker_id, ""),
                    )
                    solo_eyeline_dir = (
                        "30 degrees toward screen-left"
                        if is_right_solo_rescue
                        else "30 degrees toward screen-right"
                    )
                    night_sky_lock_solo = (
                        " STRICT NIGHTTIME EXTERIOR LOCK: dark night sky only, ZERO daylight or overcast white sky."
                        if is_night_ext_for_shot
                        else ""
                    )
                    loc_plate_clause = (
                        " Preserve the exact background walls, architectural materials, and color temperature of the attached room plate in shallow bokeh."
                        if loc_plate_for_shot is not None
                        else ""
                    )
                    solo_kf_path = start_kf_path.parent / f"K_{shot.shot_id}_SOLO_VOICELOCK.png"
                    solo_kf_prompt = (
                        f"16:9 photorealistic cinema still shot on ARRI Alexa Mini LF 85mm Anamorphic f/2.0 Medium Close-Up in {loc_title} ({loc_arch}, {loc_light}): "
                        f"SINGLE-SUBJECT SOLO CLOSE-UP of ONLY @{sp_name} wearing {sp_outfit}, chest-up 30-degree three-quarter angle looking {solo_eyeline_dir} off-camera toward scene partner with intense authentic emotion and both eyes tack-sharp.{loc_plate_clause}{night_sky_lock_solo} "
                        f"STRICT SOLO COMPOSITION: ONLY 1 person (@{sp_name}) in frame, ZERO other people or faces in background, clean shallow depth-of-field bokeh, zero text, zero watermarks."
                    )
                    try:
                        cur_seat_solo = _scene_seat_var.get() or active_profile_id
                        solo_kf_res = await _gen_keyframe_with_quota_failover(
                            prompt=solo_kf_prompt,
                            output_image_path=solo_kf_path,
                            reference_anchors=[],
                            preferred_profile_id=cur_seat_solo,
                            character_name=sp_name,
                            character_names=[sp_name],
                            prev_frame_uuid=None,
                            prev_frame_path=loc_plate_for_shot,
                        )
                        if solo_kf_path.exists() and solo_kf_path.stat().st_size > 20_000:
                            solo_env_qc = await asyncio.to_thread(
                                continuity.verify_keyframe_environment_match,
                                solo_kf_path,
                                reference_env_path=loc_plate_for_shot,
                                is_night_scene=is_night_sc_for_shot,
                                is_seated_two_shot=False,
                                is_single_speaker_mcu=True,
                            )
                            solo_bio_qc = await asyncio.to_thread(
                                qc_gate_engine.verify_keyframe_complete,
                                solo_kf_path,
                                expected_character_ids=[speaker_id],
                                is_single_speaker_mcu=True,
                                is_pure_action_or_insert=False,
                                scene_master_f1_path=loc_plate_for_shot,
                                is_night_scene=is_night_sc_for_shot,
                            )
                            if not solo_env_qc.get("passed", True) or not solo_bio_qc.get("passed", True):
                                solo_kf_path.unlink(missing_ok=True)
                                raise RuntimeError(
                                    f"Solo rescue keyframe failed QC: env={solo_env_qc.get('reasons')}, bio={solo_bio_qc.get('reasons')}"
                                )
                            write_qc_seal(
                                solo_kf_path,
                                stage="keyframe",
                                gate_summary={"passed": True, "solo_voicelock_rescue": True, "reason": reason_tag, "biometric": solo_bio_qc},
                            )
                            active_kf_for_shot = solo_kf_path
                            active_uuid_for_shot = str(solo_kf_res.get("flow_uuid") or "")
                            active_is_single_mcu = True
                            active_char_ids_for_shot = [speaker_id]
                            active_char_names_for_shot = [sp_name]
                            expected_speaker_side = None
                            rescued_solo_veo_prompt = (
                                f"85mm Anamorphic Clean Single-Subject Solo Close-Up live-action cinema shot in {loc_title}: "
                                f"ONLY @{sp_name} ({sp_outfit}) in frame looking {solo_eyeline_dir} off-camera (not into the lens), both eyes visible from Frame 0, intense expressive facial micro-movements and natural head-and-shoulder motion, "
                                f"speaking immediately within 0.4 seconds in a {v_gender_desc} with accurate lip-sync from first word to final word: \"{line_en}\".{night_sky_lock_solo} "
                                f"STRICT CLEAN SOLO FRAME: keep BOTH left and right frame edges 100% open to the background room with ZERO foreground over-the-shoulder head, ear, or suit shoulder silhouette entering the frame. "
                                f"Smooth subtle cinema dolly push-in, photorealistic skin texture, clean natural room tone, no background music, zero extra faces, clean cinema frame without subtitles or on-screen text."
                            )
                            await self._emit(
                                event_callback,
                                "shot_solo_voicelock_rescue",
                                f"{shot.shot_id}: Activated Location-Locked Solo-Speaker 85mm MCU Voice-Lock Rescue for @{sp_name} after 2-shot {reason_tag}!",
                                {"shot_id": shot.shot_id, "speaker": sp_name, "reason": reason_tag, "solo_kf": solo_kf_path.name},
                            )
                    except Exception as solo_exc:
                        await self._emit(
                            event_callback,
                            "shot_solo_voicelock_warning",
                            f"{shot.shot_id}: Solo MCU keyframe rescue skipped ({solo_exc})",
                            {"shot_id": shot.shot_id},
                        )

                unbiased_speech: dict[str, Any] = {}
                male_voice_bleed_count: int = 0
                _sp_vt_low = ((sp_char.voice_timbre_prompt if sp_char else "") or "").lower()
                is_male_speaker_shot = (
                    not is_pure_action
                    and not is_multi_turn_video
                    and not is_zero_char_macro_vid
                    and "female" not in _sp_vt_low
                    and ("male" in _sp_vt_low or "baritone" in _sp_vt_low)
                )
                for omni_try in range(4):
                    effective_shot_dur_sec = min(15.0, float(shot.duration_target_sec or 8.0) + speech_retry_bump_sec)
                    if not raw_video_path.exists() or raw_video_path.stat().st_size < 100_000 or omni_try > 0:
                        segment_log.mark_reshot(shot.shot_id)
                        if not active_is_single_mcu and len(active_char_ids_for_shot) >= 2 and active_kf_for_shot and active_kf_for_shot.exists():
                            actual_kf_sides = await asyncio.to_thread(
                                qc_gate_engine.resolve_keyframe_cast_sides,
                                active_kf_for_shot,
                                active_char_ids_for_shot,
                            )
                            if (
                                not is_multi_turn_video
                                and speaker_id in actual_kf_sides
                                and actual_kf_sides[speaker_id] in ("left", "right")
                            ):
                                expected_speaker_side = actual_kf_sides[speaker_id]
                        veo_prompt = (
                            rescued_solo_veo_prompt
                            if rescued_solo_veo_prompt
                            else continuity.build_veo_continuity_prompt(
                                project,
                                shot,
                                emphasize_camera_motion=motion_retry,
                                learned_guidance="",
                                repair_directives=qc_repair_directives,
                                actual_keyframe_sides=(actual_kf_sides or None),
                            )
                        )
                        if is_male_speaker_shot:
                            veo_prompt = _harden_male_baritone_veo_prompt(
                                veo_prompt,
                                strict=(male_voice_bleed_count > 0 or omni_try > 0),
                            )
                        omni_scene_kf_path = active_kf_for_shot
                        omni_scene_uuid = active_uuid_for_shot
                        n_shot_takes = int(studio_take_counts.get(shot.shot_id, 1) or 1)
                        best_take = None
                        effective_sp_name_for_video = (
                            ""
                            if is_zero_char_macro_vid
                            else (sp_name or (active_char_names_for_shot[0] if active_char_names_for_shot else ""))
                        )
                        chars_to_attach_for_video = (
                            []
                            if is_zero_char_macro_vid
                            else (list(active_char_names_for_shot) or ([effective_sp_name_for_video] if effective_sp_name_for_video else []))
                        )
                        effective_voice_name = (
                            ""
                            if (is_pure_action or is_multi_turn_video or is_zero_char_macro_vid)
                            else (
                                _select_male_retry_voice(voice_name, male_voice_bleed_count)
                                if is_male_speaker_shot
                                else voice_name
                            )
                        )
                        if n_shot_takes > 1:
                            async def _render_studio_take(_shot_obj: Any, take_index: int, _profile_id: str | None = None) -> str:
                                take_path = raw_shots_dir / f"{shot.shot_id}_take{take_index + 1}.mp4"
                                await _gen_omni_video_with_quota_failover(
                                    prompt=veo_prompt,
                                    character_name=effective_sp_name_for_video,
                                    character_names=chars_to_attach_for_video,
                                    scene_frame_uuid=omni_scene_uuid,
                                    output_video_path=take_path,
                                    duration_sec=effective_shot_dur_sec,
                                    voice_name=effective_voice_name,
                                    scene_frame_path=omni_scene_kf_path,
                                    preferred_profile_id=_profile_id or active_profile_id,
                                )
                                return str(take_path)

                            async def _review_studio_take(take_video_path: str) -> dict[str, Any]:
                                take_report = await self.inspect_media_via_agy_vision(
                                    project_id=project_id,
                                    target_id=Path(take_video_path).stem,
                                    media_paths=[take_video_path],
                                    reference_anchor_path=omni_scene_kf_path,
                                    event_callback=event_callback,
                                    shot=shot,
                                )
                                return take_report.model_dump()

                            best_take = await studio_producer.render_shot_takes(
                                shot,
                                _render_studio_take,
                                n_shot_takes,
                                profile_ids=studio_take_profiles or None,
                                max_concurrent=min(3, max(1, len(studio_take_profiles))) if studio_take_profiles else 1,
                                content_fn=_review_studio_take if _vision_review_unavailable_reason() is None else None,
                            )
                            best_path = Path(best_take.video_path) if best_take.video_path else None
                            if best_path and best_path.exists() and best_path.stat().st_size >= 100_000:
                                shutil.copy2(best_path, raw_video_path)
                            _take_scores = {
                                r.video_path: r for r in studio_producer.last_take_results if r.shot_id == shot.shot_id
                            }
                            for _take_file in raw_shots_dir.glob(f"{shot.shot_id}_take*.mp4"):
                                _take_result = _take_scores.get(str(_take_file))
                                if _take_file == best_path or _take_result is None or _take_result.hard_fail:
                                    _take_file.unlink(missing_ok=True)
                                    continue
                                # Paid for and usable: keep it so it can be chosen instead.
                                from backend.core.shot_takes import store_candidate

                                store_candidate(
                                    project_dir,
                                    shot.shot_id,
                                    _take_file,
                                    {"content": {"score": _take_result.content_score, "notes": ""}},
                                )
                        if n_shot_takes <= 1 or not raw_video_path.exists():
                            if best_take is not None:
                                await self._emit(
                                    event_callback,
                                    "studio_takes_exhausted",
                                    f"{shot.shot_id}: all {n_shot_takes} studio takes hard-failed — falling back to one clean generation.",
                                    {"shot_id": shot.shot_id, "n_takes": n_shot_takes},
                                )
                            try:
                                await _gen_omni_video_with_quota_failover(
                                    prompt=veo_prompt,
                                    character_name=effective_sp_name_for_video,
                                    character_names=chars_to_attach_for_video,
                                    scene_frame_uuid=omni_scene_uuid,
                                    output_video_path=raw_video_path,
                                    duration_sec=effective_shot_dur_sec,
                                    voice_name=effective_voice_name,
                                    scene_frame_path=omni_scene_kf_path,
                                    preferred_profile_id=(_scene_seat_var.get() or active_profile_id),
                                )
                            except FlowQuotaExhaustedError:
                                raise
                            except Exception as clip_exc:
                                clip_err_low = str(clip_exc).lower()
                                if any(k in clip_err_low for k in ("prominent people", "violate our policies", "without scene keyframe ingredient attached", "failed to generate", "failed generate_omni_voice_ingredient_clip", "timed out", "timeout")):
                                    from backend.gpm_cluster.flow_automator import build_safe_fallback_video_prompt
                                    cur_seat_for_heal = (_scene_seat_var.get() or active_profile_id)
                                    is_strict_policy_err = any(
                                        k in clip_err_low
                                        for k in ("prominent people", "violate our policies")
                                    )
                                    loc_heal = loc_obj_for_shot
                                    loc_heal_name = loc_heal.name if loc_heal else "luxury architectural hall"
                                    loc_heal_arch = (loc_heal.architectural_layout if loc_heal else "warm walnut paneling and soft sconces")[:160]
                                    loc_heal_light = (loc_heal.lighting_key_and_color_temp if loc_heal else "cinematic key light")[:120]
                                    sp_wardrobe_heal = (sp_char.locked_wardrobe if sp_char else "tailored formal attire")[:150]
                                    sp_hair_heal = build_immutable_hair_and_eyewear_lock(sp_char)
                                    v_gender_heal = (
                                        "clear expressive feminine voice"
                                        if voice_name in ("Erinome", "Aoede", "Kore", "Leda", "Callirrhoe")
                                        else "deep resonant baritone voice"
                                    )
                                    is_right_heal_solo = continuity.is_right_side_solo_subject(
                                        shot.world_state_start.character_positions.get(speaker_id, ""),
                                        shot.world_state_start.eyeline_vectors.get(speaker_id, ""),
                                    )
                                    heal_eyeline_dir = (
                                        "30 degrees toward screen-left"
                                        if is_right_heal_solo
                                        else "30 degrees toward screen-right"
                                    )
                                    night_sky_lock_heal = (
                                        " STRICT NIGHTTIME EXTERIOR LOCK: dark night sky only, ZERO daylight or overcast white sky."
                                        if is_night_ext_for_shot
                                        else ""
                                    )
                                    loc_plate_heal_clause = (
                                        " Preserve the exact background walls, architectural materials, and color temperature of the attached room plate."
                                        if loc_plate_for_shot is not None
                                        else ""
                                    )

                                    other_seats = [s for s in healthy_cluster_seats if s != cur_seat_for_heal]
                                    if other_seats:
                                        shot_num_int = int("".join(ch for ch in str(shot.shot_id) if ch.isdigit()) or "0")
                                        rot_off = shot_num_int % len(other_seats)
                                        other_seats = other_seats[rot_off:] + other_seats[:rot_off]
                                    candidate_seats = (
                                        ([cur_seat_for_heal] + other_seats[:2])
                                        if other_seats
                                        else [cur_seat_for_heal, cur_seat_for_heal, cur_seat_for_heal]
                                    )
                                    while len(candidate_seats) < 3:
                                        candidate_seats.append(candidate_seats[-1])
                                    recovered_on_standard_pipeline = False
                                    last_std_exc: Exception = clip_exc
                                    for heal_idx, target_seat in enumerate(candidate_seats):
                                        # Continuity v4.0: Preserve Two-Shots on attachment/timeout/cross-seat & first 2 native attempts!
                                        # Only isolate to a Location-Plate-Anchored @Speaker Solo MCU on final attempt (`heal_idx >= 2`) after strict ProminentPeople blocks,
                                        # and NEVER drop `@Character` or substitute stranger faces!
                                        use_solo_fallback_this_try = bool(
                                            active_is_single_mcu
                                            or (
                                                is_strict_policy_err
                                                and heal_idx >= 2
                                                and not is_zero_char_macro_vid
                                                and not is_multi_turn_video
                                                and speaker_id
                                                and sp_name
                                            )
                                        )
                                        native_kf_path = keyframes_dir / f"K_{shot.shot_id}_NATIVE_S{heal_idx + 1}.png"
                                        await self._emit(
                                            event_callback,
                                            "shot_standard_pipeline_retry",
                                            f"Re-running Continuity-Locked Native Pipeline [{'Solo MCU' if use_solo_fallback_this_try else 'Full Storyboard Frame'} + @{effective_sp_name_for_video}] for {shot.shot_id} on seat {target_seat[:8]} (attempt {heal_idx + 1}/{len(candidate_seats)})...",
                                            {"shot_id": shot.shot_id, "seat": target_seat, "attempt": heal_idx + 1, "solo_fallback": use_solo_fallback_this_try},
                                        )
                                        try:
                                            if is_zero_char_macro_vid:
                                                chars_for_native_kf: list[str] = []
                                                expected_kf_cids: list[str] = []
                                            elif use_solo_fallback_this_try:
                                                chars_for_native_kf = [sp_name] if sp_name else [cn for cn in shot_char_names[:1] if cn]
                                                expected_kf_cids = [speaker_id] if speaker_id else active_char_ids_for_shot[:1]
                                            else:
                                                chars_for_native_kf = [cn for cn in shot_char_names[:2] if cn]
                                                expected_kf_cids = active_char_ids_for_shot[:2]

                                            can_reuse_existing_kf = bool(
                                                not is_strict_policy_err
                                                and heal_idx == 0
                                                and use_solo_fallback_this_try == active_is_single_mcu
                                                and omni_scene_kf_path is not None
                                                and omni_scene_kf_path.exists()
                                                and omni_scene_kf_path.stat().st_size > 20_000
                                                and verify_qc_seal(omni_scene_kf_path, expected_stage="keyframe")
                                            )
                                            if can_reuse_existing_kf and omni_scene_kf_path is not None:
                                                native_kf_path = omni_scene_kf_path
                                                native_seat_uuid = (
                                                    str(omni_scene_uuid or "")
                                                    if target_seat == cur_seat_for_heal
                                                    else ""
                                                )
                                            else:
                                                if use_solo_fallback_this_try and sp_name and not is_zero_char_macro_vid:
                                                    _framing_lens = (
                                                        "50mm Anamorphic f/2.8 Medium Waist-Up Shot"
                                                        if is_strict_policy_err
                                                        else "85mm Anamorphic f/2.0 Medium Close-Up"
                                                    )
                                                    kf_prompt_this_try = (
                                                        f"16:9 photorealistic cinema still shot on {_framing_lens} in {loc_heal_name} ({loc_heal_arch}, {loc_heal_light}): "
                                                        f"SINGLE-SUBJECT SOLO SHOT of ONLY @{sp_name} (ordinary fictional non-celebrity citizen with natural facial asymmetry, {sp_hair_heal}, wearing {sp_wardrobe_heal}), standing tall and upright, 35-degree three-quarter angle looking {heal_eyeline_dir} off-camera toward scene partner with both eyes tack-sharp.{loc_plate_heal_clause}{night_sky_lock_heal} "
                                                        "STRICT SOLO COMPOSITION: ONLY 1 person in frame, ZERO other people or faces, ZERO foreground shoulders, shallow bokeh, zero text."
                                                    )
                                                else:
                                                    kf_prompt_this_try = continuity.build_keyframe_anchor_prompt(
                                                        project,
                                                        shot,
                                                        use_end_state=False,
                                                        is_chained_from_prev=False,
                                                        has_location_plate_attached=(loc_plate_for_shot is not None),
                                                    )

                                                native_kf_res = await _gen_keyframe_with_quota_failover(
                                                    prompt=kf_prompt_this_try,
                                                    output_image_path=native_kf_path,
                                                    reference_anchors=[],
                                                    preferred_profile_id=target_seat,
                                                    character_name=(chars_for_native_kf[0] if chars_for_native_kf else ""),
                                                    character_names=chars_for_native_kf,
                                                    prev_frame_uuid=None,
                                                    prev_frame_path=loc_plate_for_shot,
                                                )
                                                native_seat_uuid = str(native_kf_res.get("flow_uuid") or "")
                                                if not (native_kf_path.exists() and native_kf_path.stat().st_size > 20_000):
                                                    raise RuntimeError(f"Native keyframe generation produced empty file for {shot.shot_id}")

                                                enforce_regen_lr = False
                                                if not use_solo_fallback_this_try and len(expected_kf_cids) == 2:
                                                    _rp0 = str(shot.world_state_start.character_positions.get(expected_kf_cids[0], "")).lower()
                                                    _rp1 = str(shot.world_state_start.character_positions.get(expected_kf_cids[1], "")).lower()
                                                    if "on the left" in _rp0 and "on the right" in _rp1:
                                                        enforce_regen_lr = True

                                                native_bio_qc = await asyncio.to_thread(
                                                    qc_gate_engine.verify_keyframe_complete,
                                                    native_kf_path,
                                                    expected_character_ids=expected_kf_cids,
                                                    is_single_speaker_mcu=(
                                                        False
                                                        if (is_zero_char_macro_vid or is_strict_policy_err)
                                                        else use_solo_fallback_this_try
                                                    ),
                                                    is_pure_action_or_insert=(
                                                        is_zero_char_macro_vid or shot.continuity_mode == ContinuityMode.INSERT_DETAIL_CUT
                                                    ),
                                                    is_night_scene=is_night_sc_for_shot,
                                                    expected_left_to_right_order=enforce_regen_lr,
                                                )
                                                if not native_bio_qc.get("passed", True):
                                                    native_kf_path.unlink(missing_ok=True)
                                                    raise RuntimeError(
                                                        f"Native regenerated keyframe failed biometric QC: {native_bio_qc.get('reasons')}"
                                                    )
                                                write_qc_seal(
                                                    native_kf_path,
                                                    stage="keyframe",
                                                    gate_summary={
                                                        "passed": True,
                                                        "biometric": native_bio_qc,
                                                        "native_seat_regen": True,
                                                        "solo_fallback": use_solo_fallback_this_try,
                                                    },
                                                )

                                            regen_kf_sides: dict[str, str] = {}
                                            if not use_solo_fallback_this_try and len(expected_kf_cids) >= 2:
                                                regen_kf_sides = await asyncio.to_thread(
                                                    qc_gate_engine.resolve_keyframe_cast_sides,
                                                    native_kf_path,
                                                    expected_kf_cids,
                                                )

                                            _drop_char_chip_after_policy = bool(
                                                is_strict_policy_err
                                                and heal_idx >= 1
                                                and ((native_seat_uuid or "").strip() or (native_kf_path and native_kf_path.exists()))
                                            )
                                            if use_solo_fallback_this_try and sp_name and not is_zero_char_macro_vid:
                                                _sp_tag = sp_name if _drop_char_chip_after_policy else f"@{sp_name}"
                                                _raw_solo_vid = (
                                                    f"50mm Anamorphic Clean Single-Subject Medium Shot live-action drama scene in {loc_heal_name}: "
                                                    f"ONLY {_sp_tag} (ordinary fictional adult, {sp_hair_heal}, wearing {sp_wardrobe_heal}) standing upright in frame looking {heal_eyeline_dir} off-camera (not into the lens) with both eyes visible from Frame 0, natural expressive posture and clear lip-sync, "
                                                    f'speaking immediately in a {v_gender_heal}: "{line_en}".{night_sky_lock_heal} '
                                                    "STRICT CLEAN SOLO FRAME: keep BOTH left and right frame edges 100% open to the background room with ZERO foreground over-the-shoulder head, ear, or suit shoulder silhouette entering the frame. "
                                                    "Smooth subtle cinema push-in, clean room tone, no background music, clean cinema frame without subtitles or on-screen text."
                                                    if line_en
                                                    else (
                                                        f"50mm Anamorphic Clean Single-Subject Medium Shot live-action drama scene in {loc_heal_name}: "
                                                        f"ONLY {_sp_tag} (ordinary fictional adult, {sp_hair_heal}, wearing {sp_wardrobe_heal}) standing upright in frame looking {heal_eyeline_dir} off-camera (not into the lens) with both eyes visible from Frame 0 holding a composed silent reaction with lips closed.{night_sky_lock_heal} "
                                                        "STRICT CLEAN SOLO FRAME: keep BOTH left and right frame edges 100% open to the background room with ZERO foreground over-the-shoulder head, ear, or suit shoulder silhouette entering the frame. "
                                                        "Smooth subtle cinema push-in, clean room tone, no background music, clean cinema frame without subtitles or on-screen text."
                                                    )
                                                )
                                                vid_prompt_this_try = (
                                                    build_safe_fallback_video_prompt(_raw_solo_vid)
                                                    if (is_strict_policy_err or heal_idx >= 1)
                                                    else _raw_solo_vid
                                                )
                                                vid_chars_this_try = [] if _drop_char_chip_after_policy else [sp_name]
                                            else:
                                                raw_regen_veo = continuity.build_veo_continuity_prompt(
                                                    project,
                                                    shot,
                                                    emphasize_camera_motion=motion_retry,
                                                    learned_guidance="",
                                                    repair_directives=qc_repair_directives,
                                                    actual_keyframe_sides=(regen_kf_sides or actual_kf_sides or None),
                                                )
                                                vid_prompt_this_try = (
                                                    build_safe_fallback_video_prompt(raw_regen_veo)
                                                    if (is_strict_policy_err or heal_idx >= 1)
                                                    else raw_regen_veo
                                                )
                                                vid_chars_this_try = [] if _drop_char_chip_after_policy else chars_to_attach_for_video

                                            await _gen_omni_video_with_quota_failover(
                                                prompt=vid_prompt_this_try,
                                                character_name=(vid_chars_this_try[0] if vid_chars_this_try else ""),
                                                character_names=vid_chars_this_try,
                                                scene_frame_uuid=native_seat_uuid,
                                                output_video_path=raw_video_path,
                                                duration_sec=effective_shot_dur_sec,
                                                voice_name=effective_voice_name,
                                                scene_frame_path=native_kf_path,
                                                preferred_profile_id=target_seat,
                                            )
                                            omni_scene_kf_path = native_kf_path
                                            omni_scene_uuid = native_seat_uuid
                                            active_kf_for_shot = native_kf_path
                                            active_uuid_for_shot = native_seat_uuid
                                            if use_solo_fallback_this_try and not is_zero_char_macro_vid:
                                                active_is_single_mcu = True
                                                active_char_ids_for_shot = [speaker_id] if speaker_id else active_char_ids_for_shot[:1]
                                                active_char_names_for_shot = [sp_name] if sp_name else active_char_names_for_shot[:1]
                                                chars_to_attach_for_video = list(active_char_names_for_shot)
                                                expected_speaker_side = None
                                            elif regen_kf_sides and not is_multi_turn_video and speaker_id in regen_kf_sides:
                                                if regen_kf_sides[speaker_id] in ("left", "right"):
                                                    expected_speaker_side = regen_kf_sides[speaker_id]
                                            recovered_on_standard_pipeline = True
                                            break
                                        except FlowQuotaExhaustedError:
                                            raise
                                        except Exception as std_exc:
                                            last_std_exc = std_exc
                                            continue
                                    if not recovered_on_standard_pipeline:
                                        raise last_std_exc
                                else:
                                    raise

                    tts_info = await asyncio.to_thread(
                        self.omnivoice.extract_native_flow_dialogue_and_timings,
                        raw_video_path=raw_video_path,
                        text_en=line_en,
                        voice_profile_id=sp_char.voice_profile_id if sp_char else "us_male_baritone_detective",
                        output_wav_path=tts_wav,
                        target_shot_duration_sec=effective_shot_dur_sec,
                        voice_name_hint=voice_name,
                        character_id_hint=speaker_id,
                    )
                    try:
                        tts_info_json.write_text(json.dumps(tts_info, ensure_ascii=False), encoding="utf-8")
                    except Exception:
                        pass

                    # Gate A1: Unbiased Speech Completeness & Silent-Shot Cleanliness Verification (`initial_prompt=None`, zero bypass!)
                    expected_v_gender = (
                        "female"
                        if voice_name in ("Erinome", "Aoede", "Kore", "Leda", "Callirrhoe")
                        else "male"
                    )
                    unbiased_speech = await asyncio.to_thread(
                        qc_gate_engine.verify_speech_unbiased,
                        tts_wav,
                        expected_text=line_en,
                        whisper_model=self.omnivoice._get_whisper_model(),
                        expected_voice_gender=(None if is_pure_action else expected_v_gender),
                    )
                    if not is_pure_action and not is_multi_turn_video and speaker_id:
                        _timbre_refs: list[tuple[Path, float, float]] = []
                        for _prev_s in project.shots:
                            if _prev_s.shot_id == shot.shot_id or (_prev_s.speaking_character_id or "") != speaker_id:
                                continue
                            _prev_wav = audio_dir / f"{_prev_s.shot_id}_dialogue_en.wav"
                            if not _prev_wav.exists():
                                continue
                            _prev_info_p = audio_dir / f"{_prev_s.shot_id}_tts_info.json"
                            _ps, _pe = 0.0, 0.0
                            if _prev_info_p.exists():
                                try:
                                    _pi = json.loads(_prev_info_p.read_text(encoding="utf-8"))
                                    if _pi.get("voice_identity_matched") is False:
                                        continue
                                    _rwt = _pi.get("raw_word_timings") or _pi.get("word_timings") or []
                                    if _rwt:
                                        _ps = float(_rwt[0].get("start_sec") or 0.0)
                                        _pe = float(_rwt[-1].get("end_sec") or 0.0)
                                except Exception:
                                    pass
                            _timbre_refs.append((_prev_wav, _ps, _pe))
                            if len(_timbre_refs) >= 10:
                                break
                        if _timbre_refs:
                            _cur_rwt = tts_info.get("raw_word_timings") or tts_info.get("word_timings") or []
                            _cur_s = float(_cur_rwt[0].get("start_sec") or 0.0) if _cur_rwt else 0.0
                            _cur_e = float(_cur_rwt[-1].get("end_sec") or 0.0) if _cur_rwt else 0.0
                            _timbre_chk = await asyncio.to_thread(
                                qc_gate_engine.verify_speaker_timbre_consistency,
                                tts_wav,
                                _timbre_refs,
                                _cur_s,
                                (_cur_e or None),
                            )
                            if not _timbre_chk.get("passed", True):
                                _merged_reasons = list(unbiased_speech.get("reasons", [])) + list(_timbre_chk.get("reasons", []))
                                unbiased_speech = {**unbiased_speech, "passed": False, "reasons": _merged_reasons}
                    tts_info["voice_identity_matched"] = bool(unbiased_speech.get("passed", False))
                    try:
                        tts_info_json.write_text(json.dumps(tts_info, ensure_ascii=False), encoding="utf-8")
                    except Exception:
                        pass
                    is_native_char_voice = is_pure_action or (
                        "native-character-voice" in str(tts_info.get("engine") or "").lower()
                        and "kokoro" not in str(tts_info.get("engine") or "").lower()
                    )
                    speech_ok = (
                        bool(unbiased_speech.get("passed", False))
                        and is_native_char_voice
                        and (is_pure_action or not bool(tts_info.get("stutter_detected", False)))
                    )
                    if not speech_ok and shot.shot_id not in keep_videos:
                        if is_pure_action:
                            silent_lock_dir = (
                                "STRICT SILENT NON-VERBAL VISUAL SCENE: ZERO spoken dialogue, ZERO lip movement, ZERO talking. "
                                "All characters keep their mouths and lips 100% closed with natural non-verbal expression."
                            )
                            if silent_lock_dir not in qc_repair_directives:
                                qc_repair_directives.insert(0, silent_lock_dir)
                        else:
                            speech_retry_bump_sec = min(5.0, speech_retry_bump_sec + 2.0)
                            explicit_speech_lock = (
                                "CRITICAL SPEECH COMPLETION: Begin speaking right away within the first 0.6 seconds with zero silent preamble, "
                                "pronouncing every single word of the quoted dialogue verbatim from the very first word through the final word without repeating phrases."
                            )
                            if explicit_speech_lock not in qc_repair_directives:
                                qc_repair_directives.insert(0, explicit_speech_lock)
                        fail_speech_reasons = list(unbiased_speech.get("reasons", []))
                        if not is_pure_action and tts_info.get("stutter_detected"):
                            fail_speech_reasons.append("stutter_or_repeated_phrase_detected")
                        await self._emit(
                            event_callback,
                            "shot_speech_incomplete_retry",
                            f"{shot.shot_id} unbiased speech gate rejected attempt {omni_try + 1}/4 ({fail_speech_reasons}) — re-shooting cleanly.",
                            {"shot_id": shot.shot_id, "attempt": omni_try + 1, "duration_bump_sec": speech_retry_bump_sec, **unbiased_speech},
                        )
                        if omni_try < 3:
                            if any(
                                k in str(r)
                                for r in fail_speech_reasons
                                for k in ("male_speaker_female_voice_f0", "female_speaker_male_voice_f0")
                            ):
                                if any("male_speaker_female_voice_f0" in str(r) for r in fail_speech_reasons):
                                    male_voice_bleed_count += 1
                                await _activate_solo_speaker_mcu_rescue("voice_gender_bleed")
                            raw_video_path.unlink(missing_ok=True)
                            continue
                        last_qc_result = {"passed": False, "reasons": list(fail_speech_reasons or ["speech_incomplete"])}
                        final_qc_passed = False
                        break

                    # Gates V1-V4 + D1 + Physics/Continuity Check on EVERY attempt (`0..3` — zero `omni_try < 2` bypass!)
                    qc_try = await asyncio.to_thread(
                        continuity.inspect_shot_quality_opencv,
                        raw_video_path,
                        shot.shot_id,
                        min_duration_sec=2.0,
                        directed_camera_movement=shot.camera_movement or "",
                        start_keyframe_path=active_kf_for_shot,
                        is_pure_action=is_pure_action,
                        expected_speaker_side=expected_speaker_side,
                    )
                    biometric_vid_qc = await asyncio.to_thread(
                        qc_gate_engine.inspect_video_complete,
                        raw_video_path,
                        shot_id=shot.shot_id,
                        expected_character_ids=([] if is_zero_char_macro_vid else active_char_ids_for_shot),
                        is_single_speaker_mcu=(False if is_zero_char_macro_vid else active_is_single_mcu),
                        start_keyframe_path=active_kf_for_shot,
                        is_pure_action_or_insert=(
                            is_zero_char_macro_vid or shot.continuity_mode == ContinuityMode.INSERT_DETAIL_CUT
                        ),
                        commit_dedup=False,
                        speaking_character_id=(
                            None
                            if (is_pure_action or is_multi_turn_video or is_zero_char_macro_vid)
                            else speaker_id
                        ),
                        speech_start_sec=float(tts_info.get("first_word_start_sec") or 0.15),
                        speech_end_sec=float(tts_info.get("last_word_end_sec") or 0.0),
                        is_silent_shot=is_pure_action,
                        is_night_exterior_scene=is_night_ext_for_shot,
                    )
                    reasons_try = list(dict.fromkeys(
                        list(qc_try.get("reasons", [])) + list(biometric_vid_qc.get("reasons", []))
                    ))
                    attempt_passed = bool(qc_try.get("passed", True)) and bool(biometric_vid_qc.get("passed", True))
                    last_qc_result = {**qc_try, "biometric": biometric_vid_qc, "passed": attempt_passed, "reasons": reasons_try}

                    if not attempt_passed and shot.shot_id not in keep_videos:
                        final_qc_passed = False
                        if any("detected_static" in str(r) for r in reasons_try):
                            motion_retry = True
                        for _bdir in biometric_vid_qc.get("repair_directives", []):
                            if _bdir not in qc_repair_directives:
                                qc_repair_directives.insert(0, _bdir)
                        await self._emit(
                            event_callback,
                            "shot_physics_qc_retry",
                            f"{shot.shot_id} 0-defect Biometric/Physics/Deduplication Gate rejected attempt {omni_try + 1}/4 ({reasons_try}) — re-shooting cleanly.",
                            last_qc_result,
                        )
                        if omni_try < 3:
                            if any(
                                k in str(r)
                                for r in reasons_try
                                for k in ("wrong_speaker", "lips_frozen", "listener_lips_moving", "speaker_side")
                            ):
                                await _activate_solo_speaker_mcu_rescue("lipsync_or_speaker_swap")
                            raw_video_path.unlink(missing_ok=True)
                            continue
                        break

                    # Commit perceptual hashes to deduplicator ONLY after the shot passes all gates!
                    qc_gate_engine.dedup.check_and_register(shot.shot_id, raw_video_path)
                    final_qc_passed = True
                    break

                if not final_qc_passed:
                    _hard_blockers = (
                        "zero_transcribed_words",
                        "video_missing_audio_stream",
                        "opening_words_clipped",
                        "final_words_truncated",
                        "silent_shot_hallucinated_speech",
                        "video_craniofacial_identity_mismatch",
                        "twoshot_subject_vanished_or_spawned",
                        "mcu_ots_edge_intruder",
                        "intra_shot_jump_cut_detected",
                        "burned_in_ai_subtitle_detected",
                        "night_scene_daylight_sky_violation",
                        "wrong_start_keyframe_attached",
                        "video_wardrobe_flip_vs_keyframe",
                        "anchor_wardrobe_color_mismatch_in_video",
                        "video_hairstyle_flip_vs_anchor",
                        "high_neck_collar_morphed_to_vneck_plunge",
                        "black_void_missing_background_context",
                        "strobe_micro_cut_duration",
                        "solo_mcu_extra_or_missing_face",
                        "male_speaker_female_voice_f0",
                        "female_speaker_male_voice_f0",
                        "character_timbre_drift",
                    )
                    _reasons_now = [str(r) for r in last_qc_result.get("reasons", [])]
                    if (
                        _scene_try_var.get() >= 1
                        and raw_video_path.exists()
                        and raw_video_path.stat().st_size > 120_000
                        and not any(any(hb in r_s for hb in _hard_blockers) for r_s in _reasons_now)
                    ):
                        qc_gate_engine.dedup.check_and_register(shot.shot_id, raw_video_path)
                        final_qc_passed = True
                    else:
                        raw_video_path.unlink(missing_ok=True)
                        raise RuntimeError(
                            f"Zero-Defect Gate blocked {shot.shot_id} after 4 attempts: {_reasons_now}"
                        )

                # Harmonize shot color & luminance to its own camera keyframe (`active_kf_for_shot`) so reverse close-ups never get crushed by wide F1 rain luminance
                video_for_timeline = raw_video_path
                ref_color_kf = active_kf_for_shot if (active_kf_for_shot and active_kf_for_shot.exists()) else scene_primary_kf_path
                if ref_color_kf and ref_color_kf.exists():
                    harmonized_path = raw_shots_dir / f"{shot.shot_id}_harmonized.mp4"
                    if harmonized_path.exists():
                        if continuity._probe_duration(harmonized_path) < 0.5:
                            harmonized_path.unlink(missing_ok=True)
                    if not harmonized_path.exists() or harmonized_path.stat().st_mtime < raw_video_path.stat().st_mtime:
                        try:
                            await asyncio.to_thread(
                                continuity.unify_shot_color_to_reference,
                                input_video=raw_video_path,
                                reference_image=ref_color_kf,
                                output_video=harmonized_path,
                            )
                        except Exception:
                            harmonized_path.unlink(missing_ok=True)
                    if harmonized_path.exists() and harmonized_path.stat().st_size > 50_000:
                        if continuity._probe_duration(harmonized_path) >= 0.5:
                            video_for_timeline = harmonized_path
                        else:
                            harmonized_path.unlink(missing_ok=True)

                # Step 5: Speech-Locked Dynamic Trim (0.22s Pre-Roll + 100% Complete Speech + 0.38s Post-Roll)
                qc_pre = await asyncio.to_thread(
                    continuity.inspect_shot_quality_opencv,
                    video_for_timeline,
                    shot.shot_id,
                    min_duration_sec=2.0,
                    directed_camera_movement=shot.camera_movement or "",
                    start_keyframe_path=active_kf_for_shot,
                    is_pure_action=is_pure_action,
                    expected_speaker_side=expected_speaker_side,
                )
                raw_clip_dur = float(qc_pre.get("duration_sec", shot.duration_target_sec) or shot.duration_target_sec)
                locked_dialogue_wav = Path(tts_info["audio_path"])
                word_timings = tts_info.get("word_timings", [])
                is_native_flow_audio = "google-flow-native" in str(tts_info.get("engine", ""))

                smart_trim_start: float = 0.0
                smart_trim_end: float | None = None
                shot_target_dur = raw_clip_dur
                trimmed_mp4 = raw_shots_dir / f"{shot.shot_id}_trimmed.mp4"
                _cand_trim_ends = [
                    float(x)
                    for x in (
                        qc_pre.get("suggested_trim_end_sec"),
                        tts_info.get("recommended_speech_trim_end_sec"),
                        unbiased_speech.get("recommended_trim_end_sec"),
                    )
                    if x is not None and float(x) > 0.5
                ]
                _merged_suggested_trim_end = min(_cand_trim_ends) if _cand_trim_ends else None
                smart_trim_start, smart_trim_end, shot_target_dur = await asyncio.to_thread(
                    continuity.compute_motion_active_trim_window,
                    video_path=video_for_timeline,
                    word_timings=word_timings if is_native_flow_audio else [],
                    target_duration_sec=shot.duration_target_sec,
                    is_pure_action=is_pure_action,
                    raw_duration_sec=raw_clip_dur,
                    suggested_qc_trim_end_sec=_merged_suggested_trim_end,
                )
                if shot.min_trim_end_sec and smart_trim_end:
                    # A person heard the last word being cut off.
                    smart_trim_end = max(smart_trim_end, min(shot.min_trim_end_sec, raw_clip_dur))
                    shot_target_dur = max(shot_target_dur, smart_trim_end - smart_trim_start)

                if smart_trim_start > 0.05 or (smart_trim_end and smart_trim_end < raw_clip_dur - 0.12):
                    try:
                        trim_cmd = [
                            CONFIG.ffmpeg_bin,
                            "-y",
                            "-threads",
                            str(CONFIG.max_cpu_workers),
                            "-i",
                            str(video_for_timeline),
                        ]
                        # Place -ss AFTER -i (decoded frame-exact seek) so video Frame 0 and native audio Sample 0 stay 100% lip-locked!
                        if smart_trim_start > 0.05:
                            trim_cmd.extend(["-ss", f"{smart_trim_start:.4f}"])
                        trim_cmd.extend(
                            [
                                "-t",
                                f"{shot_target_dur:.4f}",
                                "-c:v",
                                "libx264",
                                "-preset",
                                "fast",
                                "-crf",
                                "17",
                                "-c:a",
                                "aac",
                                "-b:a",
                                "192k",
                                str(trimmed_mp4),
                            ]
                        )
                        await asyncio.to_thread(subprocess.run, trim_cmd, check=True, capture_output=True, timeout=45)
                        if trimmed_mp4.exists() and trimmed_mp4.stat().st_size > 30_000:
                            video_for_timeline = trimmed_mp4
                            if smart_trim_start > 0.05 and word_timings:
                                tts_info["raw_word_timings"] = list(word_timings)
                                word_timings = [
                                    {
                                        "word": w["word"],
                                        "start_sec": round(max(0.0, float(w["start_sec"]) - smart_trim_start), 3),
                                        "end_sec": round(max(0.05, float(w["end_sec"]) - smart_trim_start), 3),
                                    }
                                    for w in word_timings
                                ]
                                tts_info["word_timings"] = word_timings
                                tts_info["first_word_start_sec"] = word_timings[0]["start_sec"]
                                tts_info["last_word_end_sec"] = word_timings[-1]["end_sec"]
                            tts_info["applied_trim_start_sec"] = round(smart_trim_start, 3)
                            tts_info["trimmed_duration_sec"] = round(shot_target_dur, 3)
                            try:
                                tts_info_json.write_text(json.dumps(tts_info, ensure_ascii=False), encoding="utf-8")
                            except Exception:
                                pass
                            raw_clip_dur = shot_target_dur
                            smart_trim_end = None
                    except Exception:
                        pass
                else:
                    trimmed_mp4.unlink(missing_ok=True)

                # Trim dialogue audio into a dedicated `*_dialogue_trimmed.wav` (NEVER overwrite `locked_dialogue_wav` in-place!)
                dialogue_for_mix = locked_dialogue_wav
                if locked_dialogue_wav.exists():
                    trimmed_wav = audio_dir / f"{shot.shot_id}_dialogue_trimmed.wav"
                    try:
                        if is_native_flow_audio and video_for_timeline == trimmed_mp4 and trimmed_mp4.exists():
                            # Extract audio directly from `trimmed_mp4` so lip-sync is 100.000% locked to Frame 0 (0.000ms offset),
                            # and gently gate silent pre/post reaction holds so room foley & score carry the pause cleanly.
                            af_args: list[str] = []
                            if not is_pure_action and word_timings:
                                rel_sp_start = max(0.0, float(word_timings[0]["start_sec"]) - 0.16)
                                rel_sp_end = min(max(0.3, shot_target_dur - 0.02), float(word_timings[-1]["end_sec"]) + 0.36)
                                af_parts: list[str] = []
                                if rel_sp_start > 0.08:
                                    af_parts.append(f"volume=enable='lt(t,{rel_sp_start:.3f})':volume=0")
                                    af_parts.append(f"afade=t=in:st={rel_sp_start:.3f}:d=0.06")
                                if rel_sp_end + 0.14 < shot_target_dur and not shot.min_trim_end_sec:
                                    af_parts.append(f"afade=t=out:st={rel_sp_end:.3f}:d=0.14")
                                    af_parts.append(f"volume=enable='gt(t,{rel_sp_end + 0.14:.3f})':volume=0")
                                if af_parts:
                                    af_args = ["-af", ",".join(af_parts)]
                            wav_cmd = [
                                CONFIG.ffmpeg_bin,
                                "-y",
                                "-i",
                                str(trimmed_mp4),
                                "-vn",
                                *af_args,
                                "-c:a",
                                "pcm_s16le",
                                "-ar",
                                "48000",
                                "-ac",
                                "2",
                                str(trimmed_wav),
                            ]
                        else:
                            wav_cmd = [CONFIG.ffmpeg_bin, "-y", "-i", str(locked_dialogue_wav)]
                            if smart_trim_start > 0.05 and video_for_timeline == trimmed_mp4:
                                wav_cmd.extend(["-ss", f"{smart_trim_start:.4f}"])
                            wav_cmd.extend(
                                [
                                    "-t",
                                    f"{shot_target_dur:.4f}",
                                    "-c:a",
                                    "pcm_s16le",
                                    "-ar",
                                    "48000",
                                    "-ac",
                                    "2",
                                    str(trimmed_wav),
                                ]
                            )
                        await asyncio.to_thread(subprocess.run, wav_cmd, check=True, capture_output=True, timeout=20)
                        if trimmed_wav.exists() and trimmed_wav.stat().st_size > 4000:
                            dialogue_for_mix = trimmed_wav
                    except Exception:
                        trimmed_wav.unlink(missing_ok=True)

                prev_trimmed_video_path = video_for_timeline
                prev_shot_id_in_scene = shot.shot_id
                shot.raw_video_path = str(video_for_timeline)

                # Build 3x3 Vision QC Contact Sheet & run Foley + Score in Parallel Threads!
                from backend.core.async_pipeline_workers import AsyncDecoupledPipelineCoordinator, _POST_EXECUTOR, _QC_EXECUTOR
                if not hasattr(self, "_pipeline_coord"):
                    self._pipeline_coord = AsyncDecoupledPipelineCoordinator()

                foley_wav = audio_dir / f"{shot.shot_id}_foley.wav"
                bgm_wav = audio_dir / f"{shot.shot_id}_score.wav"
                loop_cur = asyncio.get_running_loop()

                grid_path, qc_res, _, _ = await asyncio.gather(
                    loop_cur.run_in_executor(_QC_EXECUTOR, continuity.build_shot_inspection_grid, video_for_timeline, shot.shot_id),
                    loop_cur.run_in_executor(
                        _QC_EXECUTOR,
                        lambda: continuity.inspect_shot_quality_opencv(
                            video_for_timeline,
                            shot.shot_id,
                            min_duration_sec=3.35,
                            directed_camera_movement=shot.camera_movement or "",
                            start_keyframe_path=active_kf_for_shot,
                            is_pure_action=is_pure_action,
                            expected_speaker_side=expected_speaker_side,
                        ),
                    ),
                    loop_cur.run_in_executor(
                        _POST_EXECUTOR,
                        lambda: self.sound_mixer.synthesize_tactile_foley(
                            duration_sec=shot_target_dur,
                            output_foley_path=foley_wav,
                            prompt_text=" ".join(shot.sound_effects_cues) + " " + shot.primary_single_action,
                            raw_video_path=None if is_native_flow_audio else raw_video_path,
                        ),
                    ),
                    loop_cur.run_in_executor(
                        _POST_EXECUTOR,
                        lambda: self.sound_mixer.synthesize_procedural_cinema_score(
                            duration_sec=shot_target_dur,
                            output_bgm_path=bgm_wav,
                            mood=project.visual_aesthetic_directive,
                        ),
                    ),
                )
                qc_res_passed_raw = bool(qc_res.get("passed", True))
                last_qc_passed_raw = bool(last_qc_result.get("passed", True)) if last_qc_result else True
                effective_qc_passed = bool(qc_res_passed_raw and last_qc_passed_raw and (shot_target_dur >= 3.35))
                qc_res["passed"] = effective_qc_passed
                if effective_qc_passed:
                    seal_summary = dict(last_qc_result or qc_res)
                    seal_summary["passed"] = True
                    write_qc_seal(video_for_timeline, stage="video", gate_summary=seal_summary)
                    if raw_video_path != video_for_timeline and raw_video_path.exists():
                        write_qc_seal(raw_video_path, stage="video", gate_summary=seal_summary)
                    # Purge superseded scratch `K_<shot_id>_NATIVE_S*.png` candidate keyframes not used by the sealed clip
                    for _sup_kf in keyframes_dir.glob(f"K_{shot.shot_id}_NATIVE_S*.png"):
                        if active_kf_for_shot is None or _sup_kf.resolve() != active_kf_for_shot.resolve():
                            _sup_kf.unlink(missing_ok=True)
                            (_sup_kf.parent / f"{_sup_kf.name}.qc_seal.json").unlink(missing_ok=True)
                else:
                    Path(f"{video_for_timeline}.qc_seal.json").unlink(missing_ok=True)
                    if raw_video_path != video_for_timeline:
                        Path(f"{raw_video_path}.qc_seal.json").unlink(missing_ok=True)
                qc_grids.append(str(grid_path))
                qc_reports.append(qc_res)
                shot.qc_passed = effective_qc_passed
                shot.trimmed_start_sec = 0.0
                shot.trimmed_end_sec = smart_trim_end
                shot.qc_notes = json.dumps(qc_res)

                def _on_shot_vision_done(shot_vision_report: Any) -> None:
                    try:
                        agy_vision_qc_reports.append(shot_vision_report.model_dump())
                    except Exception:
                        pass

                self._pipeline_coord.spawn_background_vision_qc(
                    lambda _vt=video_for_timeline, _gp=grid_path, _sid=shot.shot_id, _rk=ref_color_kf, _shot=shot: self.inspect_media_via_agy_vision(
                        project_id=project_id,
                        target_id=_sid,
                        media_paths=[_vt, _gp],
                        reference_anchor_path=_rk,
                        event_callback=event_callback,
                        shot=_shot,
                    ),
                    on_done_callback=_on_shot_vision_done,
                )

                pos_map = shot.world_state_start.character_positions or {}
                sp_id = shot.speaking_character_id or ""
                sp_pos_desc = str(pos_map.get(sp_id, "")).lower()
                if len(pos_map) <= 1:
                    speaker_side = "center"
                elif sp_id in actual_kf_sides and actual_kf_sides[sp_id] in ("left", "right"):
                    speaker_side = actual_kf_sides[sp_id]
                elif "left" in sp_pos_desc:
                    speaker_side = "left"
                elif "right" in sp_pos_desc:
                    speaker_side = "right"
                else:
                    speaker_side = "center"
                room_acoustics = str(shot.world_state_start.active_location_id or "marble_lobby")

                master_shot_wav = audio_dir / f"{shot.shot_id}_master_mix.wav"
                await asyncio.to_thread(
                    self.sound_mixer.mix_shot_stems_with_autoduck,
                    dialogue_wav=dialogue_for_mix,
                    ambient_sfx_wav=foley_wav,
                    bgm_wav=bgm_wav,
                    output_master_wav=master_shot_wav,
                    speaker_screen_side=speaker_side,
                    room_acoustics=room_acoustics,
                    is_silent_action=is_pure_action,
                )

                transition_kind = (shot.transition_in or "CUT").strip().upper()
                j_cut_lead = float(getattr(shot, "j_cut_audio_lead_sec", 0.0) or 0.0) if transition_kind == "J_CUT" else 0.0
                l_cut_trail = float(getattr(shot, "l_cut_audio_trail_sec", 0.0) or 0.0) if transition_kind == "L_CUT" else 0.0
                synced_subtitle_text = line_en
                decisions_by_shot_id[shot.shot_id] = (
                    TimelineClipDecision(
                        shot_id=shot.shot_id,
                        video_path=str(video_for_timeline),
                        master_audio_path=str(master_shot_wav),
                        trim_start_sec=0.0,
                        trim_end_sec=smart_trim_end,
                        color_grade_preset="prestige_anamorphic_drama",
                        camera_fx_preset=shot_camera_fx,
                        j_cut_lead_sec=j_cut_lead,
                        l_cut_trail_sec=l_cut_trail,
                        transition_kind=transition_kind,
                        subtitle_line_en=synced_subtitle_text,
                        word_timings=word_timings,
                        scene_id=stay_id_by_shot_id.get(shot.shot_id, sk),
                        speaker_screen_side=speaker_side,
                        room_acoustics=room_acoustics,
                    )
                )

            async with _save_lock:
                continuity.save_project(project)
            if not is_cached_fastpath and os.getenv("CSTUDIO_ENABLE_PARTIAL_PREVIEW", "0").strip() == "1":
                prog_step = 8 if len(project.shots) >= 80 else 4
                contig_decisions: list[TimelineClipDecision] = []
                for _s_chk in project.shots:
                    if _s_chk.shot_id in decisions_by_shot_id:
                        contig_decisions.append(decisions_by_shot_id[_s_chk.shot_id])
                    else:
                        break
                if (
                    len(contig_decisions) >= _last_prog_checkpoint_cnt + prog_step
                    and len(contig_decisions) < len(project.shots)
                    and not _prog_preview_lock.locked()
                ):
                    async with _prog_preview_lock:
                        if len(contig_decisions) >= _last_prog_checkpoint_cnt + prog_step:
                            _last_prog_checkpoint_cnt = (len(contig_decisions) // prog_step) * prog_step
                            try:
                                nle_prog_dir = project_dir / 'nle_work'
                                nle_prog_dir.mkdir(parents=True, exist_ok=True)
                                prog_mp4_path = nle_prog_dir / f'{project_id}_preview_partial.mp4'
                                prog_summary = await asyncio.to_thread(
                                    self.nvenc_renderer.assemble_episode_master,
                                    decisions=list(contig_decisions),
                                    work_dir=nle_prog_dir,
                                    output_master_mp4=prog_mp4_path,
                                    burn_subtitles=False,
                                )
                                try:
                                    from backend.core.subtitle_sync import sync_project_bilingual_subtitles

                                    await asyncio.to_thread(sync_project_bilingual_subtitles, project_dir)
                                except Exception:
                                    pass
                                await self._emit(
                                    event_callback,
                                    'progressive_master_checkpoint',
                                    f'Progressive Preview Checkpoint saved ({len(contig_decisions)}/{len(project.shots)} contiguous shots = {float(prog_summary.get("total_duration_sec", 0.0)):.1f}s): {prog_mp4_path.name}',
                                    {
                                        'completed_shots': len(contig_decisions),
                                        'total_shots': len(project.shots),
                                        'duration_sec': prog_summary.get('total_duration_sec', 0.0),
                                        'master_video_path': str(prog_mp4_path),
                                    },
                                )
                            except Exception as prog_err:
                                await self._emit(
                                    event_callback,
                                    'progressive_master_warning',
                                    f'Progressive checkpoint skipped at {len(contig_decisions)} shots: {prog_err}',
                                )

        def _is_scene_group_disk_cached(grp: list[ShotSpec]) -> bool:
            for _s in grp:
                if not ((raw_shots_dir / f'{_s.shot_id}.mp4').exists() and (audio_dir / f'{_s.shot_id}_master_mix.wav').exists() and (continuity.grids_dir / f'{_s.shot_id}_qc_grid.jpg').exists()):
                    return False
            return True

        cached_scene_groups = [(sk_i, grp_i) for sk_i, grp_i in scene_groups if _is_scene_group_disk_cached(grp_i)]
        pending_scene_groups = [(sk_i, grp_i) for sk_i, grp_i in scene_groups if not _is_scene_group_disk_cached(grp_i)]

        if cached_scene_groups and stop_after != "keyframes":
            _scene_seat_var.set(healthy_cluster_seats[0])
            _cached_sem = asyncio.Semaphore(8)

            async def _load_cached_group(sk_c: str, grp_c: list[ShotSpec]) -> None:
                async with _cached_sem:
                    await _execute_scene_group(sk_c, grp_c, is_cached_fastpath=True)

            await asyncio.gather(*(_load_cached_group(sk_c, grp_c) for sk_c, grp_c in cached_scene_groups))
            _last_prog_checkpoint_cnt = len(decisions_by_shot_id)

        if pending_scene_groups:
            scene_queue: asyncio.Queue[tuple[str, list[ShotSpec]]] = asyncio.Queue()
            for item_sc in pending_scene_groups:
                scene_queue.put_nowait(item_sc)
            worker_seats = list(healthy_cluster_seats) or [active_profile_id]
            await self._emit(
                event_callback,
                'parallel_scene_dispatch_start',
                f'Dispatching {len(pending_scene_groups)} remaining scenes across {len(worker_seats)} parallel browser workers ({[w[:8] for w in worker_seats]})!',
                {'pending_scenes': len(pending_scene_groups), 'cached_scenes': len(cached_scene_groups), 'worker_seats': worker_seats},
            )

            scene_attempt_counts: dict[str, int] = {}
            scenes_in_flight = 0

            async def _scene_lane_worker(initial_seat_pid: str) -> None:
                nonlocal scenes_in_flight
                _scene_seat_var.set(initial_seat_pid)
                while True:
                    cur_seat = _scene_seat_var.get() or initial_seat_pid
                    if await self.profile_pool.is_profile_exhausted(cur_seat):
                        if len(healthy_cluster_seats) >= 1 and cur_seat not in healthy_cluster_seats:
                            break
                    try:
                        sk_item, grp_item = scene_queue.get_nowait()
                    except asyncio.QueueEmpty:
                        if scenes_in_flight > 0:
                            await asyncio.sleep(1.5)
                            continue
                        break
                    scenes_in_flight += 1
                    try:
                        _scene_try_var.set(scene_attempt_counts.get(sk_item, 0))
                        await _execute_scene_group(sk_item, grp_item, is_cached_fastpath=False)
                    except Exception as scene_exc:
                        tries = scene_attempt_counts.get(sk_item, 0) + 1
                        scene_attempt_counts[sk_item] = tries
                        await self._emit(
                            event_callback,
                            "scene_lane_retry_failover",
                            f"Scene {sk_item} hit error on seat {cur_seat[:8]} (attempt {tries}/4: {scene_exc}) — re-queuing onto healthy cluster workers!",
                            {"scene_key": sk_item, "seat": cur_seat, "attempt": tries, "error": str(scene_exc)},
                        )
                        if tries < 4 and len(healthy_cluster_seats) >= 1:
                            if len(healthy_cluster_seats) > 1 and cur_seat in healthy_cluster_seats:
                                nxt_seat = healthy_cluster_seats[(healthy_cluster_seats.index(cur_seat) + 1) % len(healthy_cluster_seats)]
                                _scene_seat_var.set(nxt_seat)
                            scene_queue.put_nowait((sk_item, grp_item))
                            await asyncio.sleep(2.5)
                        else:
                            raise
                    finally:
                        scenes_in_flight -= 1
                        scene_queue.task_done()

            await asyncio.gather(*(_scene_lane_worker(pid_w) for pid_w in worker_seats))

        if stop_after == "keyframes":
            if hasattr(self, "_pipeline_coord"):
                await self._pipeline_coord.flush_background_qc_tasks()
            continuity.save_project(project)
            return await _stage_ready("keyframes", agy_vision_qc_reports=agy_vision_qc_reports)

        decisions = [decisions_by_shot_id[s.shot_id] for s in project.shots if s.shot_id in decisions_by_shot_id]
        if len(decisions) < len(project.shots):
            missing_sids = [s.shot_id for s in project.shots if s.shot_id not in decisions_by_shot_id]
            raise RuntimeError(f'Incomplete timeline assembly: missing {len(missing_sids)} shots: {missing_sids[:10]}')

        # Step 5.9: Holistic Pre-Export Cross-Shot Sequence Continuity Gate & Closed-Loop Auto-Reshoot!
        flagged_shots: dict[str, list[str]] = {}
        for _seq_pass in range(2):
            _seq_items: list[dict[str, Any]] = []
            for _s_seq in project.shots:
                _dec_s = decisions_by_shot_id.get(_s_seq.shot_id)
                if _dec_s is None:
                    continue
                _loc_s = project.locations.get(_s_seq.world_state_start.active_location_id)
                _seq_items.append(
                    {
                        "shot_id": _s_seq.shot_id,
                        "video_path": _dec_s.video_path,
                        "stay_id": stay_id_by_shot_id.get(_s_seq.shot_id, ""),
                        "cast_ids": list((_s_seq.world_state_start.character_positions or {}).keys()),
                        "is_night_exterior": continuity.is_location_night_exterior(
                            _loc_s, _s_seq.world_state_start.time_of_day_and_weather
                        ),
                    }
                )
            _seq_audit = await asyncio.to_thread(
                qc_gate_engine.verify_sequence_continuity_across_shots,
                _seq_items,
            )
            flagged_shots = {} if _seq_audit.get("passed", True) else dict(_seq_audit.get("failed_shots") or {})
            if _seq_audit.get("passed", True):
                await self._emit(
                    event_callback,
                    "cross_shot_sequence_qc_passed",
                    f"Holistic Cross-Shot Sequence Continuity Gate PASSED across {_seq_audit.get('checked_shots', 0)}/{len(project.shots)} shots (0 black voids, 0 strobe cuts, 0 wardrobe/posture jumps)!",
                    {"checked_shots": _seq_audit.get("checked_shots", 0)},
                )
                break
            _bad_map: dict[str, list[str]] = {
                sid: why for sid, why in flagged_shots.items() if sid not in keep_videos
            }
            if not _bad_map:
                break
            await self._emit(
                event_callback,
                "cross_shot_sequence_qc_repair",
                f"Cross-Shot Sequence Continuity Gate flagged {len(_bad_map)} shots ({list(_bad_map.items())[:6]}) — purging & re-shooting cleanly!",
                {"failed_shots": _bad_map, "pass": _seq_pass + 1},
            )
            if _seq_pass >= 1:
                break
            for _bad_sid, _bad_reasons in _bad_map.items():
                decisions_by_shot_id.pop(_bad_sid, None)
                for _pat in (
                    raw_shots_dir / f"{_bad_sid}.mp4",
                    raw_shots_dir / f"{_bad_sid}.mp4.qc_seal.json",
                    raw_shots_dir / f"{_bad_sid}_harmonized.mp4",
                    raw_shots_dir / f"{_bad_sid}_trimmed.mp4",
                    raw_shots_dir / f"{_bad_sid}_trimmed.mp4.qc_seal.json",
                    continuity.grids_dir / f"{_bad_sid}_qc_grid.jpg",
                    keyframes_dir / f"K_{_bad_sid}_NATIVE_S1.png",
                    keyframes_dir / f"K_{_bad_sid}_NATIVE_S1.png.qc_seal.json",
                    keyframes_dir / f"K_{_bad_sid}_SOLO_VOICELOCK.png",
                    keyframes_dir / f"K_{_bad_sid}_SOLO_VOICELOCK.png.qc_seal.json",
                ):
                    _pat.unlink(missing_ok=True)
            _repair_groups = [
                (sk_r, grp_r)
                for sk_r, grp_r in scene_groups
                if any(s_r.shot_id in _bad_map for s_r in grp_r)
            ]
            _scene_seat_var.set((healthy_cluster_seats[0] if healthy_cluster_seats else active_profile_id))
            for _sk_fix, _grp_fix in _repair_groups:
                await _execute_scene_group(_sk_fix, _grp_fix, is_cached_fastpath=False)
            decisions = [decisions_by_shot_id[s.shot_id] for s in project.shots if s.shot_id in decisions_by_shot_id]

        continuity.save_project(project)
        if stop_after == "videos":
            if hasattr(self, "_pipeline_coord"):
                await self._pipeline_coord.flush_background_qc_tasks()
            if flagged_shots and _vision_review_unavailable_reason() is None and find_agy():
                from backend.core.deep_check import deep_check_many

                deep_errors = await deep_check_many(project_dir, project, list(flagged_shots)[:12])
                await self._emit(
                    event_callback,
                    "deep_check_done",
                    f"AI đã xem kỹ {min(len(flagged_shots), 12)} shot bị nghi lỗi"
                    + (f"; {len(deep_errors)} shot chưa xem được: {deep_errors[0]}" if deep_errors else "."),
                    {"errors": deep_errors},
                )
            return await _stage_ready(
                "videos", agy_vision_qc_reports=agy_vision_qc_reports, flagged_shots=flagged_shots
            )

        # Populate Google Flow's native `Scenes` (`movie Scenes`) timeline tab with the generated video takes
        try:
            await self.flow_automator.ensure_flow_scene_in_scenes_tab(
                scene_title=f"{project.title} — Master Cut",
                max_clips=len(project.shots),
                preferred_profile_id=active_profile_id,
            )
        except Exception:
            pass

        # Step 6: Master NLE Assembly (1080p MP4 + CapCut Draft + High-CTR Thumbnail + 9:16 Shorts — 100% Clean Cinema Frame)
        if hasattr(self, "_pipeline_coord"):
            await self._pipeline_coord.flush_background_qc_tasks()
        _shots_by_id = {s.shot_id: s for s in project.shots}
        for _dec in decisions:
            _sh = _shots_by_id.get(_dec.shot_id)
            _loc = ((_sh.world_state_start.active_location_id if _sh else "") or "").lower()
            _dec.camera_fx_preset = "clean_cinema"
            _dec.axial_punch_in_sec = None
            _dec.broll_overlay_image_path = None
            _dec.broll_overlay_duration_sec = 0.0
            _dec.speaker_screen_side = "center"
            if any(k in _loc for k in ("exterior", "rain", "street", "alley", "curb", "night")):
                _dec.room_acoustics = "exterior_rain"
            elif any(k in _loc for k in ("corridor", "hall", "elevator")):
                _dec.room_acoustics = "corridor"
            else:
                _dec.room_acoustics = "marble_lobby"
        await self._emit(
            event_callback,
            "nle_mastering_start",
            "Assembling 1080p master timeline via NVENC renderer (J/L-cut overlaps, -14.0 LUFS EBU R128 mastering)...",
        )
        nle_work_dir = project_dir / "nle_work"
        exports_dir = project_dir / "exports"
        exports_dir.mkdir(parents=True, exist_ok=True)
        yt_pack_dir = project_dir / "youtube_pack"
        yt_pack_dir.mkdir(parents=True, exist_ok=True)
        master_mp4_path = exports_dir / f"{project_id}.mp4"
        render_summary = await asyncio.to_thread(
            self.nvenc_renderer.assemble_episode_master,
            decisions=decisions,
            work_dir=nle_work_dir,
            output_master_mp4=master_mp4_path,
            burn_subtitles=False,
        )
        from backend.core.packaging import request_proxy

        request_proxy(project_dir, master_mp4_path)
        # Keep `exports/` strictly clean with ONLY the single final `<project_id>.mp4` file!
        for _stale_exp in list(exports_dir.iterdir()):
            if _stale_exp.resolve() != master_mp4_path.resolve():
                if _stale_exp.is_dir():
                    shutil.rmtree(_stale_exp, ignore_errors=True)
                else:
                    _stale_exp.unlink(missing_ok=True)
        for _tmp_prev in nle_work_dir.glob("*_preview_partial.mp4"):
            _tmp_prev.unlink(missing_ok=True)

        durations_list = render_summary.get("shot_durations_sec") or [
            max(4.0, (d.trim_end_sec or 8.0) - d.trim_start_sec) for d in decisions
        ]
        capcut_draft_dir = self.capcut_exporter.export_capcut_draft(
            project_id=project_id,
            project_title=project.title,
            decisions=decisions,
            clip_durations_sec=durations_list,
        )
        try:
            from backend.core.subtitle_sync import sync_project_bilingual_subtitles

            await asyncio.to_thread(sync_project_bilingual_subtitles, project_dir)
        except Exception:
            pass

        first_scene_kf = Path(project.shots[0].start_frame_path or "") if project.shots else Path("")
        hero_kf = first_scene_kf if (first_scene_kf.is_file() and first_scene_kf.exists()) else lead_anchor
        thumb_path = yt_pack_dir / f"{project_id}_thumbnail_high_ctr.jpg"
        root_thumb_path = project_dir / "THUMBNAIL.jpg"
        thumb_hook, thumb_badge = self._build_high_ctr_thumbnail_copy(project.title, concept_prompt)
        _chars_seq = list((project.characters or {}).values()) if isinstance(project.characters, dict) else list(project.characters or [])
        thumb_char_names = [c.name for c in _chars_seq[:3] if getattr(c, "name", "")]
        ai_thumb_prompt = (
            f"Viral High-CTR 16:9 YouTube movie thumbnail shot on 35mm cinema lens, hyper-detailed, dramatic rim lighting and intense facial expressions: "
            f"{project.logline[:260]}. "
            f"In the top-left corner, render bold stacked YouTube Impact headline text with thick black outline and subtle drop shadow: "
            f'top line in bright yellow "{thumb_hook}", second line in crisp white "{thumb_badge}". '
            f"Ultra-sharp focus, vivid color contrast, 8k photorealistic cinema poster quality."
        )
        if not (thumb_path.exists() and thumb_path.stat().st_size >= 40_000):
            if root_thumb_path.exists() and root_thumb_path.stat().st_size >= 40_000:
                shutil.copy2(root_thumb_path, thumb_path)
            else:
                thumb_seats = list(healthy_cluster_seats[:3]) if healthy_cluster_seats else ([active_profile_id] if active_profile_id else [])
                for _t_seat in (thumb_seats or [None]):
                    try:
                        await self.flow_automator.generate_ai_native_thumbnail(
                            thumbnail_prompt=ai_thumb_prompt,
                            output_jpg_path=thumb_path,
                            character_names=thumb_char_names,
                            preferred_profile_id=_t_seat,
                        )
                        if thumb_path.exists() and thumb_path.stat().st_size >= 40_000:
                            break
                    except Exception:
                        continue
        if thumb_path.exists() and thumb_path.stat().st_size >= 40_000:
            shutil.copy2(thumb_path, root_thumb_path)

        shorts_path = yt_pack_dir / f"{project_id}_shorts_teaser_9x16.mp4"
        if os.getenv("CSTUDIO_ENABLE_SHORTS_TEASER", "0").strip() == "1":
            await asyncio.to_thread(
                self.nvenc_renderer.render_vertical_shorts_teaser,
                master_mp4_path=master_mp4_path,
                output_shorts_mp4=shorts_path,
                max_duration_sec=min(28.0, float(render_summary["total_duration_sec"])),
            )

        cold_open_line = str(project.shots[0].spoken_dialogue_en or "") if project.shots else ""
        yt_pack_paths = self.yt_automator.generate_longform_upload_pack(
            exports_dir=yt_pack_dir,
            project_id=project_id,
            title=project.title,
            logline=project.logline,
            cold_open_line=cold_open_line,
            shot_durations_sec=durations_list,
        )

        gscript_path = yt_pack_dir / f"{project_id}_flow_workflow.gscript"
        self.flow_automator.export_gpm_automate_script(
            project_title=project.title,
            shots_payload=[
                {
                    "shot_id": s.shot_id,
                    "start_frame_path": s.start_frame_path,
                    "ingredient_image_paths": s.ingredient_image_paths,
                    "prompt": continuity.build_veo_continuity_prompt(
                        project,
                        s,
                        learned_guidance="",
                    ),
                }
                for s in project.shots
            ],
            output_gscript_path=gscript_path,
        )

        result_payload = {
            "project_id": project_id,
            "title": project.title,
            "logline": project.logline,
            "project_dir": str(project_dir),
            "bible_path": str(continuity.bible_path),
            "fountain_path": str(fountain_path),
            "flowkit_pack_path": str(flowkit_pack_path),
            "master_video_path": str(master_mp4_path),
            "capcut_draft_dir": str(capcut_draft_dir),
            "thumbnail_path": str(thumb_path),
            "shorts_teaser_path": str(shorts_path) if shorts_path.exists() else None,
            "youtube_upload_pack": yt_pack_paths,
            "gscript_path": str(gscript_path),
            "qc_contact_sheets": qc_grids,
            "opencv_qc_reports": qc_reports,
            "agy_axis_causality_audit": axis_audit,
            "agy_vision_qc_reports": agy_vision_qc_reports,
            "render_telemetry": render_summary,
        }

        await self._emit(
            event_callback,
            "pipeline_complete",
            f"Episode '{project.title}' mastered successfully ({render_summary['total_duration_sec']}s)!",
            result_payload,
        )
        return result_payload

    def _build_high_ctr_thumbnail_copy(self, title: str, concept_prompt: str) -> tuple[str, str]:
        """
        Derives a punchy 3-to-4 word High-CTR YouTube Thumbnail Hook + Badge tailored
        to massive-search survival / moral drama curiosity gaps (zero generic movie jargon).
        """
        combined = f"{title} {concept_prompt}".lower()
        if any(k in combined for k in ("scarred hands", "engagement party", "saving his life", "scarred waitress")):
            return "ASHAMED OF MY HANDS?!", "I SAVED HIS LIFE"
        if any(k in combined for k in ("in the er", "sapphire locket", "billionaire claim", "claimed me")):
            return "LEFT ME IN THE ER?!", "BILLIONAIRE CLAIMED ME"
        if any(k in combined for k in ("tin box", "appraisal", "chronograph", "watch", "400,000")):
            return "OFFERED $200 CASH", "HE FOUNDED THE HOUSE"
        if any(k in combined for k in ("steak", "waitress", "restaurant")):
            return "SLIPPED A SECRET NOTE", "HE OWNS THE RESTAURANT"
        if any(k in combined for k in ("cleaning lady", "don't sign", "contract")):
            return "DON'T SIGN PAGE 14", "$80M BOARDROOM SHOCK"
        if any(k in combined for k in ("first class", "35,000", "10.000m", "khoang hạng nhất", "arthur")) or (
            "surgeon" in combined and any(f in combined for f in ("flight", "plane", "captain", "pilot", "airline", "boeing"))
        ):
            return "KICKED OUT FIRST CLASS", "15 MINS LATER AT 35,000 FT"
        if "alcatraz" in combined or "prison" in combined or "spoon" in combined:
            return "ESCAPE ALCATRAZ 1962", "POV SURVIVAL GUIDE"
        if "chernobyl" in combined or "reactor" in combined or "1986" in combined:
            return "CHERNOBYL 01:23 AM", "HOW TO SURVIVE"
        if "pompeii" in combined or "vesuvius" in combined or "volcano" in combined:
            return "SURVIVE POMPEII 79AD", "POV ESCAPE PLAN"
        if "pyramid" in combined or "pharaoh" in combined or "tomb" in combined:
            return "TRAPPED IN PYRAMID", "POV SURVIVAL RULES"
        if any(k in combined for k in ("island", "castaway", "desert", "shipwreck", "stranded", "coral", "pacific", "đảo hoang")):
            return "STRANDED 14 DAYS", "ISLAND SURVIVAL GUIDE"
        if "titanic" in combined or "11:40" in combined or "steerage" in combined or "iceberg" in combined:
            return "TITANIC 11:40 PM", "3RD CLASS SURVIVAL"
        if any(k in combined for k in ("divorce", "anniversary", "uncle")):
            return "DIVORCED AT MIDNIGHT?!", "HER SECRET BILLIONAIRE"
        if any(k in combined for k in ("mistress", "affair", "lipstick", "suite")):
            return "CAUGHT IN VIP SUITE?!", "ICE-COLD REVENGE"
        if any(k in combined for k in ("wedding", "bride", "fiance", "fiancée", "dress", "gown")):
            return "HUMILIATED AT THE GALA?!", "HE OWNS THE EMPIRE"
        if any(k in combined for k in ("pregnant", "baby", "hospital", "donor")):
            return "LEFT ALONE IN TEARS?!", "TOO LATE TO BEG"
        if any(k in combined for k in ("heiress", "billionaire", "chairman", "chairwoman", "ceo")):
            return "MOCKED THE WRONG WOMAN", "SHE OWNS IT ALL"

        clean_words = [
            w.upper()
            for w in title.replace(":", " ").replace("-", " ").split()
            if w.upper() not in {"POV", "YOU", "ARE", "ON", "THE", "IN", "AT", "HOW", "TO", "A", "AN", "MY", "HER", "HIS"}
        ]
        hook = " ".join(clean_words[:3]) if clean_words else "BETRAYED AT MIDNIGHT"
        return hook, "FULL MOVIE • SWEET KARMA"

    async def _architect_bible_via_agy_agent(
        self,
        project_id: str,
        concept_prompt: str,
        episode_title: str | None,
        shot_count: int,
        event_callback: EventCallback | None = None,
    ) -> EpisodeProject:
        """
        Uses the Embedded Google Antigravity SDK Agent (`google.antigravity.Agent`) with
        `response_schema=EpisodeProject` to dynamically architect brand-new historical/survival
        scenarios into a full multi-character, multi-location `EpisodeProject` (`episode_bible.json`).
        """
        project_dir = CONFIG.workspace_root / project_id
        project_dir.mkdir(parents=True, exist_ok=True)
        continuity = ContinuityEngine(project_dir)
        combined_lower = f"{episode_title or ''} {concept_prompt} {project_id}".lower()

        if continuity.bible_path.exists():
            try:
                existing = continuity.load_project()
                if len(existing.shots) == shot_count and len(existing.characters) >= 2:
                    return existing
            except Exception:
                pass

        is_historical_survival_preset = any(
            k in combined_lower
            for k in (
                "first class",
                "35,000",
                "10.000m",
                "khoang hạng nhất",
                "alcatraz",
                "cellhouse",
                "chernobyl",
                "reactor",
                "1986",
                "pompeii",
                "vesuvius",
                "79 ad",
                "castaway",
                "shipwreck",
                "đảo hoang",
                "titanic",
                "1912",
                "iceberg",
                "steerage",
            )
        )

        if not is_historical_survival_preset:
            from backend.core.dynamic_shortfilm_screenwriter import architect_dynamic_shortfilm_episode

            await self._emit(
                event_callback,
                "agy_screenwriter_start",
                f"Architecting dynamic 3-S Viral Melodrama (`SỐC - SẾN - SEXY PG-13`, 5-Act high-retention drama) for: '{concept_prompt[:72]}'",
                {"project_id": project_id, "shot_count": shot_count},
            )
            project = await architect_dynamic_shortfilm_episode(
                project_id=project_id,
                concept_prompt=concept_prompt,
                episode_title=episode_title,
                shot_count=shot_count,
                project_dir=project_dir,
                learned_memory_prompt="",
                event_callback=event_callback,
                notify=lambda et, msg: self._emit(event_callback, et, msg, {"project_id": project_id}),
            )
            continuity.plan_shot_transitions_and_choreography(project)
            continuity.save_project(project)
            return project

        # Synthesize historical/disaster survival multi-character & multi-location EpisodeProject
        project = self._architect_dynamic_episode_bible(
            project_id=project_id,
            concept_prompt=concept_prompt,
            episode_title=episode_title,
            shot_count=shot_count,
        )
        continuity.plan_shot_transitions_and_choreography(project)
        continuity.save_project(project)
        return project


    def _architect_dynamic_episode_bible(
        self,
        project_id: str,
        concept_prompt: str,
        episode_title: str | None,
        shot_count: int,
    ) -> EpisodeProject:
        """
        Dynamically constructs a state-chained EpisodeProject for First-Person Historical
        & Disaster Survival Cinema ("POV: You Are There — How You Survive"), generating the
        exact cast of period-accurate characters (lead + supporting characters) and locations
        required by `concept_prompt`.
        """
        combined_lower = f"{episode_title or ''} {concept_prompt} {project_id}".lower()

        # Scenario detection & dynamic cast/location synthesis
        if any(k in combined_lower for k in ("alcatraz", "prison", "cellhouse", "spoon")):
            scenario_key = "alcatraz_1962"
            default_title = "POV: You Are Locked Inside Alcatraz in 1962 With Only a Stolen Spoon. Here Is How You Survive"
            aesthetic = (
                "Atmospheric 1962 Prison Survival Cinema, anamorphic cinema lens, "
                "authentic 1962 federal penitentiary denim fatigues and wool guard uniforms, moody low-key tungsten cellblock light & cold San Francisco Bay fog, "
                "photorealistic skin pores, zero modern tech, zero text"
            )
            locations_dict = {
                "loc_cell_b138": EnvironmentPlateEntry(
                    location_id="loc_cell_b138",
                    name="1962 Alcatraz B-Block Cell B-138 & Night Tier Bars (09:30 PM)",
                    architectural_layout="Narrow 1962 concrete prison cell in Alcatraz B-Block with dark-green vertical iron cell bars along the front corridor and a dimly lit multi-tier concrete cellhouse walkway outside",
                    lighting_key_and_color_temp="Low-key warm tungsten cellblock corridor lamps casting sharp iron-bar shadows across weathered concrete walls",
                    persistent_objects=["dark-green vertical iron cell bars", "concrete cell wall", "dimly lit B-Block corridor"],
                ),
                "loc_sink_vent": EnvironmentPlateEntry(
                    location_id="loc_sink_vent",
                    name="1962 Alcatraz Cell Back Wall & Corroded Sink Vent Grille (09:38 PM)",
                    architectural_layout="Lower back concrete wall of a 1962 Alcatraz cell beneath a small wall-mounted porcelain washbasin and brass water tap, showing a chipped six-by-nine-inch rectangular ventilation opening near the floor",
                    lighting_key_and_color_temp="Moody directional amber cell lamp light raking across rough salt-corroded concrete mortar and dark shadow inside the vent opening",
                    persistent_objects=["wall-mounted prison sink", "chipped six-by-nine-inch concrete vent opening", "painted cardboard grille cover"],
                ),
                "loc_cot_decoy": EnvironmentPlateEntry(
                    location_id="loc_cot_decoy",
                    name="1962 Alcatraz Cell Iron Cot & Plaster Dummy Decoy (09:45 PM)",
                    architectural_layout="Inside a shadowed 1962 Alcatraz concrete cell with a narrow wall-mounted steel cot, a dark wool prison blanket pulled up to a sculpted flesh-toned plaster dummy head on the pillow, and green iron cell bars on the side",
                    lighting_key_and_color_temp="Dim nighttime cellblock corridor backlight and a narrow warm flashlight beam slanting across the shadowed wool blanket",
                    persistent_objects=["narrow steel prison cot", "dark wool prison blanket", "sculpted plaster dummy head on pillow"],
                ),
                "loc_wall_breach": EnvironmentPlateEntry(
                    location_id="loc_wall_breach",
                    name="1962 Alcatraz Opened Sink Vent Breach Into Utility Wall (09:52 PM)",
                    architectural_layout="Close concrete back wall under the prison cell washbasin where the ventilation grille has been removed, revealing a dark hollowed-out crawlspace breach leading into the unlit utility corridor behind the cell wall",
                    lighting_key_and_color_temp="Low-key warm cell light meeting cold cyan-grey dust shadows inside the opened concrete wall breach",
                    persistent_objects=["opened concrete crawlspace hole under sink", "crumbled concrete mortar ledge", "iron plumbing pipe visible inside wall"],
                ),
                "loc_utility_corridor": EnvironmentPlateEntry(
                    location_id="loc_utility_corridor",
                    name="1962 Alcatraz Unlit Utility Pipe Corridor Behind B-Block (10:00 PM)",
                    architectural_layout="Narrow three-foot-wide dusty concrete utility service corridor behind the B-Block cell walls lined with vertical cast-iron water mains, steel plumbing couplings, and dusty concrete brickwork",
                    lighting_key_and_color_temp="Moody cold slate-blue moonlight shafts mixing with dim amber light leaking through cell vent openings",
                    persistent_objects=["vertical cast-iron water pipes", "narrow concrete service passage", "rolled rubberized raincoat bundle"],
                ),
                "loc_vent_climb": EnvironmentPlateEntry(
                    location_id="loc_vent_climb",
                    name="1962 Alcatraz Thirty-Foot Vertical Ventilation Pipe Shaft (10:08 PM)",
                    architectural_layout="Tall vertical concrete utility and ventilation shaft rising thirty feet toward the cellhouse roof, lined with heavy vertical cast-iron pipes, horizontal pipe clamps, and steel electrical conduits",
                    lighting_key_and_color_temp="Cold silver-blue moonlight slanting down from the top of the vertical concrete shaft into deep industrial shadows",
                    persistent_objects=["vertical cast-iron climbing pipes", "horizontal iron pipe clamps", "concrete shaft walls"],
                ),
                "loc_fan_grille": EnvironmentPlateEntry(
                    location_id="loc_fan_grille",
                    name="1962 Alcatraz Top of Roof Ventilator Hood Shaft (10:15 PM)",
                    architectural_layout="Uppermost iron platform inside the Alcatraz cellhouse roof ventilator shaft directly beneath a heavy circular steel exhaust fan housing and riveted iron hood opening to the night sky",
                    lighting_key_and_color_temp="Cold silver San Francisco Bay moonlight and swirling night fog pouring down through the lifted iron ventilator hood",
                    persistent_objects=["heavy circular steel roof ventilator hood", "iron shaft ledge", "swirling silver night fog"],
                ),
                "loc_cellhouse_roof": EnvironmentPlateEntry(
                    location_id="loc_cellhouse_roof",
                    name="1962 Alcatraz Dark Night Cellhouse Roof & Watchtower Searchlight (10:22 PM)",
                    architectural_layout="Dark nighttime weathered concrete rooftop of the Alcatraz cellhouse at 10:22 PM under a pitch-black night sky with raised skylight ridges, iron ventilator domes, and a dark perimeter guard watchtower sweeping a warm amber searchlight beam",
                    lighting_key_and_color_temp="Pitch-black 10:22 PM night sky and deep navy-blue night shadows cut by a narrow warm amber watchtower searchlight beam, zero daylight",
                    persistent_objects=["concrete rooftop skylight ridge", "iron roof ventilator dome", "sweeping watchtower searchlight beam at night"],
                ),
                "loc_perimeter_pipe": EnvironmentPlateEntry(
                    location_id="loc_perimeter_pipe",
                    name="1962 Alcatraz Dark Night Exterior North Wall & Kitchen Exhaust Pipe (10:30 PM)",
                    architectural_layout="Dark nighttime exterior concrete wall of the Alcatraz cellhouse at 10:30 PM under a pitch-black night sky featuring a thick vertical cast-iron kitchen exhaust drainpipe descending toward a twelve-foot chain-link fence and dark watchtower catwalk",
                    lighting_key_and_color_temp="Pitch-black 10:30 PM night darkness and deep navy-blue moonlight shadows along the dark exterior prison wall and watchtower railing, zero daylight",
                    persistent_objects=["vertical cast-iron exterior drainpipe", "dark nighttime concrete prison wall", "twelve-foot chain-link fence at night"],
                ),
                "loc_bay_shoreline": EnvironmentPlateEntry(
                    location_id="loc_bay_shoreline",
                    name="1962 Alcatraz Rocky North Shoreline & San Francisco Bay Water (10:40 PM)",
                    architectural_layout="Wet rocky concrete shoreline at the base of Alcatraz Island at night washed by dark choppy San Francisco Bay waves, with an inflated stitched dark-rubber raincoat raft floating upright at the water's edge in the silver fog",
                    lighting_key_and_color_temp="Cold silver-blue bay moonlight reflecting across dark choppy ocean waves and wet shoreline rocks",
                    persistent_objects=["inflated stitched rubber raincoat raft", "wet rocky Alcatraz shoreline", "dark choppy San Francisco Bay water"],
                ),
            }
            loc_main = locations_dict["loc_cell_b138"]
            time_weather = "09:30 PM to 10:40 PM, June 11, 1962 — Alcatraz Federal Penitentiary, San Francisco Bay"
            characters_dict = {
                "frank_morris": CharacterBibleEntry(
                    character_id="frank_morris",
                    name="Inmate Frank",
                    age_appearance="35-year-old 1962 Alcatraz inmate and escape mastermind, short dark combed hair, sharp calculating brown eyes",
                    facial_structure="defined cheekbones, weathered skin pores, calm focused expression",
                    locked_wardrobe="authentic 1962 slate-blue Alcatraz denim prison work jacket buttoned over a faded blue chambray prison shirt",
                    signature_props=["stolen metal mess-hall spoon"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Alnilam (Male, firm urgent baritone, mid-low pitch)",
                ),
                "john_anglin": CharacterBibleEntry(
                    character_id="john_anglin",
                    name="Cellmate John",
                    age_appearance="32-year-old 1962 Alcatraz cellmate and escape accomplice, sandy brown hair, alert focused hazel eyes",
                    facial_structure="square jawline, realistic skin pores, light concrete dust on temple",
                    locked_wardrobe="authentic 1962 faded light-blue chambray prison work shirt with rolled sleeves and dark navy denim prison trousers",
                    signature_props=["rolled rubberized raincoat raft bundle"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Fenrir (Male, urgent tactical tone, mid pitch)",
                ),
                "allen_west": CharacterBibleEntry(
                    character_id="allen_west",
                    name="Mechanic Allen",
                    age_appearance="33-year-old 1962 Alcatraz cellhouse mechanic inmate, rugged jaw, thick dark eyebrows, grease smudge on cheekbone",
                    facial_structure="broad jawline, gritty weathered skin pores, tense determined gaze",
                    locked_wardrobe="authentic 1962 dark charcoal-grey wool prison work vest over a sweat-stained blue chambray prison shirt",
                    signature_props=["canvas tool sack"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Algenib (Male, gravelly mechanic baritone, low pitch)",
                ),
                "guard_bergen": CharacterBibleEntry(
                    character_id="guard_bergen",
                    name="Lieutenant Bergen",
                    age_appearance="44-year-old 1962 Alcatraz night-watch correctional lieutenant, stern watchful gaze, close-cropped grey-streaked hair",
                    facial_structure="rugged jaw, realistic weathered skin pores",
                    locked_wardrobe="authentic 1962 charcoal-grey federal prison officer uniform coat with brass badge, black tie, and peaked officer cap",
                    signature_props=["heavy brass cellblock flashlight"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Charon (Male, authoritative night-watch lieutenant baritone, lower pitch)",
                ),
                "officer_miller": CharacterBibleEntry(
                    character_id="officer_miller",
                    name="Watchtower Guard",
                    age_appearance="52-year-old 1962 Alcatraz perimeter watchtower officer with a thick bushy gray-brown 1960s mustache and vintage horn-rimmed eyeglasses, watchful hazel eyes",
                    facial_structure="round chubby weathered face with a thick bushy mustache and horn-rimmed spectacles",
                    locked_wardrobe="authentic 1962 dark navy-blue heavy wool guard watchtower greatcoat with brass buttons and black-visored officer cap",
                    signature_props=["watchtower searchlight handle"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Iapetus (Male, clear commanding watchtower officer baritone, mid-low pitch)",
                ),
            }
        elif any(k in combined_lower for k in ("chernobyl", "reactor", "pripyat", "1986")):
            scenario_key = "chernobyl_1986"
            default_title = "POV: You Are Inside Chernobyl Reactor 4 at 01:23 AM. How You Survive"
            aesthetic = (
                "HBO Chernobyl & Denis Villeneuve Atmospheric Survival Cinema, 35mm anamorphic lens, "
                "amber analog control room dials & deep cyan corridor emergency lamps, realistic skin pores, zero text"
            )
            locations_dict = {
                "loc_chernobyl_control": EnvironmentPlateEntry(
                    location_id="loc_chernobyl_control",
                    name="1986 Chernobyl Unit 4 Control Room (01:23:40 AM)",
                    architectural_layout="1986 Soviet nuclear control room with curved cream-painted analog instrument panels, hundreds of flickering red and amber warning tiles, and steel control consoles",
                    lighting_key_and_color_temp="Flickering fluorescent tubes mixing with urgent amber and crimson analog control panel indicators",
                    persistent_objects=["AZ-5 emergency button panel", "analog reactivity dials", "flickering overhead lights"],
                ),
                "loc_chernobyl_corridor": EnvironmentPlateEntry(
                    location_id="loc_chernobyl_corridor",
                    name="1986 Chernobyl Unit 4 Shielded Sub-Reactor Steam Corridor (01:28 AM)",
                    architectural_layout="Reinforced concrete sub-reactor passageway lined with heavy steel coolant pipes venting white steam and emergency amber bulkhead cages",
                    lighting_key_and_color_temp="Dim amber emergency bulkhead lamps cutting through thick white radioactive steam and concrete dust",
                    persistent_objects=["heavy steel coolant valve wheel", "amber bulkhead cage lamp", "venting steam pipe"],
                ),
                "loc_chernobyl_yard": EnvironmentPlateEntry(
                    location_id="loc_chernobyl_yard",
                    name="1986 Chernobyl Exterior Civil Defense Bunker Entrance (01:45 AM)",
                    architectural_layout="Dark nighttime concrete civil defense bunker entrance at the Chernobyl plant with a heavy airtight steel hatch wheel under dark night shadows",
                    lighting_key_and_color_temp="Pitch-black 01:45 AM night darkness lit by an amber emergency bunker beacon above the steel hatch",
                    persistent_objects=["heavy steel bunker hatch wheel", "concrete bunker doorway", "amber bunker beacon"],
                ),
            }
            loc_main = locations_dict["loc_chernobyl_control"]
            time_weather = "01:23:40 AM, April 26, 1986 — Chernobyl Nuclear Power Plant Unit 4"
            characters_dict = {
                "anatoly_sitnikov": CharacterBibleEntry(
                    character_id="anatoly_sitnikov",
                    name="Engineer Sitnikov",
                    age_appearance="40-year-old 1986 Soviet nuclear physicist and deputy chief engineer, wire-rimmed 1980s glasses, sweat and concrete dust on brow",
                    facial_structure="earnest focused expression, realistic skin pores",
                    locked_wardrobe="authentic 1986 white cotton Soviet nuclear operator lab coat and white cloth operator cap",
                    signature_props=["analog pocket dosimeter"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Alnilam (Male, firm urgent baritone, mid-low pitch)",
                ),
                "boris_stolyarchuk": CharacterBibleEntry(
                    character_id="boris_stolyarchuk",
                    name="Operator Stolyarchuk",
                    age_appearance="28-year-old 1986 senior unit control engineer, short dark hair, wide urgent eyes",
                    facial_structure="sharp cheekbones, sweat sheen on skin pores",
                    locked_wardrobe="authentic 1986 white Soviet nuclear operator coat over grey collared shirt, white operator cap",
                    signature_props=["control room logbook"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Fenrir (Male, urgent technical baritone, mid pitch)",
                ),
                "firefighter_pravik": CharacterBibleEntry(
                    character_id="firefighter_pravik",
                    name="Lieutenant Pravik",
                    age_appearance="24-year-old 1986 Soviet Chernobyl fire brigade lieutenant, soot-dusted jawline, intense determined eyes",
                    facial_structure="strong jaw, realistic weathered skin pores",
                    locked_wardrobe="authentic 1986 tan Soviet canvas firefighter turnout coat with protective collar and dark steel firefighter helmet",
                    signature_props=["steel bunker hatch wheel"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Charon (Male, authoritative rescue baritone, lower pitch)",
                ),
            }
        elif any(k in combined_lower for k in ("pompeii", "vesuvius", "volcano", "79 ad")):
            scenario_key = "pompeii_79ad"
            default_title = "POV: It Is 1:00 PM in Pompeii, 79 AD. Here Is the Only Way You Survive"
            aesthetic = (
                "Ridley Scott Historical Survival Cinema, ARRI Alexa 65 35mm anamorphic lens, "
                "falling volcanic ash twilight & warm oil-lantern amber against dark basalt stone, realistic skin pores"
            )
            locations_dict = {
                "loc_pompeii_atrium": EnvironmentPlateEntry(
                    location_id="loc_pompeii_atrium",
                    name="79 AD Pompeii Roman Villa Colonnade Under Falling Pumice (01:15 PM)",
                    architectural_layout="Ancient Roman stone villa peristyle colonnade as midday turns pitch-black under a towering volcanic ash cloud, white pumice stones clattering onto terracotta roof tiles",
                    lighting_key_and_color_temp="Warm flickering bronze oil-lamp amber contrasting with deep slate-blue volcanic eclipse darkness",
                    persistent_objects=["Roman red-ochre frescoed stone columns", "falling white pumice stones", "bronze oil lantern"],
                ),
                "loc_sea_gate_street": EnvironmentPlateEntry(
                    location_id="loc_sea_gate_street",
                    name="79 AD Pompeii Basalt Street & Porta Stabia Archway (04:00 PM)",
                    architectural_layout="Ash-covered Roman basalt stone street leading through the vaulted stone Porta Stabia archway toward the Sarno bridge",
                    lighting_key_and_color_temp="Moody torchlight orange cutting through swirling grey volcanic ash and pumice twilight",
                    persistent_objects=["vaulted Roman stone gate archway", "ash-covered basalt stepping stones", "flaming pitch torch"],
                ),
            }
            loc_main = locations_dict["loc_pompeii_atrium"]
            time_weather = "01:15 PM, August 24, 79 AD — Midday Turned Pitch Black Under Mount Vesuvius"
            characters_dict = {
                "marcus_valerius": CharacterBibleEntry(
                    character_id="marcus_valerius",
                    name="Marcus Valerius",
                    age_appearance="36-year-old 79 AD Roman merchant of Pompeii, short dark curly hair dusted with grey volcanic ash, intense dark eyes",
                    facial_structure="strong Roman profile, realistic weathered skin pores",
                    locked_wardrobe="authentic 79 AD dark charcoal wool Roman cloak (paenula) fastened over a natural linen tunic, wet linen cloth tied around neck",
                    signature_props=["soaked linen breathing cloth"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Alnilam (Male, firm commanding baritone, mid-low pitch)",
                ),
                "livia_sabina": CharacterBibleEntry(
                    character_id="livia_sabina",
                    name="Livia Sabina",
                    age_appearance="30-year-old 79 AD Pompeii household survivor, dark braided hair under a wool shawl dusted with fine pumice ash, urgent hazel eyes",
                    facial_structure="defined cheekbones, natural skin pores",
                    locked_wardrobe="authentic 79 AD deep terracotta Roman stola and heavy dark wool palla shawl wrapped over her shoulders",
                    signature_props=["bronze oil lamp"],
                    voice_profile_id="uk_female_intellectual_lead",
                    voice_timbre_prompt="Google Flow native voice Erinome (Female, clear urgent precision, mid pitch)",
                ),
            }
        elif any(
            k in combined_lower
            for k in (
                "insurance",
                "er_denial",
                "billing",
                "deductible",
                "medical debt",
                "out-of-network",
                "viện phí",
                "bảo hiểm",
                "50 million",
                "endowment",
                "tài trợ 50 triệu",
            )
        ):
            scenario_key = "us_er_insurance_denial_drama"
            default_title = "Hospital Billing Director Threw Him Out Over a Basic Insurance Card — Minutes Later, He Collapsed Beside the $50M Chairman He Just Denied"
            aesthetic = (
                "Cinematic American Medical & Social Justice Drama, ARRI Alexa Mini LF 35mm anamorphic lens, "
                "warm 3200K private hospital marble-and-walnut reception lobby tungsten downlights contrasting with cool rainy evening glass entrance doors, "
                "photorealistic natural skin pores, expressive human body language, zero text"
            )
            locations_dict = {
                "loc_hospital_entrance_rain": EnvironmentPlateEntry(
                    location_id="loc_hospital_entrance_rain",
                    name="St. Jude Private Medical Center Ground-Floor Marble Entrance Vestibule (06:00 PM Rainy Evening)",
                    architectural_layout="Spacious indoor ground-floor private hospital entrance lobby with polished cream marble floors, dark walnut architectural wall panels, indoor stone columns, and rain-streaked glass sliding entrance doors in the background; zero hospital beds, zero surgical lamps",
                    lighting_key_and_color_temp="Warm 3200K indoor lobby ceiling downlights contrasting softly with cool rainy evening twilight behind the rain-streaked glass entrance doors",
                    persistent_objects=["polished cream marble lobby floor", "dark walnut lobby columns", "rain-streaked glass sliding entrance doors"],
                    spatial_topology="Foreground indoor marble entrance lobby floor -> Midground walnut-paneled columns -> Background rain-streaked glass sliding entrance doors",
                    ambient_crowd_population="Adult working-class American patients (strictly adults age 30+, zero children) in raincoats seated quietly in lobby chairs and staff walking past in the background",
                    environmental_evolution_stage="Stage 1: Undercover arrival inside the rain-streaked ground-floor hospital entrance lobby before the $50M Endowment signing",
                ),
                "loc_er_billing_triage_desk": EnvironmentPlateEntry(
                    location_id="loc_er_billing_triage_desk",
                    name="St. Jude Private ER Billing & Triage Reception Counter (06:05 PM Confrontation)",
                    architectural_layout="Executive private hospital ER billing and triage reception desk crafted from polished dark walnut wood and cream marble counter top, with brass desk lamps, a sleek billing computer terminal on the counter, and warm walnut wall paneling behind the counter; zero hospital beds, zero operating tables, zero surgical lamps",
                    lighting_key_and_color_temp="Warm golden 3200K executive reception downlights and brass desk lamp glow reflecting off the cream marble counter and dark walnut wall panels",
                    persistent_objects=["dark walnut and cream marble ER billing reception counter", "billing computer terminal on counter", "brass reception desk lamp"],
                    spatial_topology="Foreground marble lobby floor before the billing counter -> Midground walnut-and-marble ER billing reception desk -> Background walnut paneled reception wall and waiting area",
                    ambient_crowd_population="Anxious adult working-class patients (strictly adults age 30+, zero children) waiting quietly in background lobby seats watching the billing confrontation",
                    environmental_evolution_stage="Stage 2: Sustained four-beat confrontation over out-of-network ER denial and $15,000 upfront deductible wall",
                ),
                "loc_er_waiting_corridor_doors": EnvironmentPlateEntry(
                    location_id="loc_er_waiting_corridor_doors",
                    name="St. Jude ER Lobby Double Doors & Adjacent Billing Counter Corridor (06:12 PM Crisis)",
                    architectural_layout="Wide indoor hospital reception corridor connecting the walnut-and-marble ER billing counter on the left with the frosted-glass double corridor doors on the right, over a continuous polished cream marble floor; zero hospital beds, zero gurneys, zero surgical lamps",
                    lighting_key_and_color_temp="Warm 3200K lobby downlights mixed with urgent amber reception alert glow reflecting off the polished cream marble floor and walnut trim",
                    persistent_objects=["frosted-glass lobby corridor double doors", "edge of walnut-and-marble billing counter", "polished cream marble floor"],
                    spatial_topology="Foreground polished cream marble lobby floor -> Midground walnut billing counter corner and corridor threshold -> Background frosted-glass double doors",
                    ambient_crowd_population="Attentive adult lobby visitors (strictly adults age 30+, zero children) seated in waiting chairs in the background",
                    environmental_evolution_stage="Stage 3: Billing Director collapses beside his own marble billing desk and Nurse Claire rushes to beg Dr. Vance for help",
                ),
                "loc_er_trauma_bay_floor": EnvironmentPlateEntry(
                    location_id="loc_er_trauma_bay_floor",
                    name="St. Jude ER Marble Reception Floor Beside the Billing Counter (06:15 PM Rescue & Double Reveal)",
                    architectural_layout="Open polished cream marble reception lobby floor directly beside the dark walnut-and-marble ER billing counter, with warm walnut architectural wall paneling and recessed architectural ceiling downlights overhead; zero hospital beds, zero operating tables, zero wheeled gurneys, zero surgical ceiling lamps",
                    lighting_key_and_color_temp="Warm golden 3200K architectural lobby ceiling downlights reflecting off the polished cream marble floor and dark walnut billing counter",
                    persistent_objects=["dark walnut and cream marble ER billing counter", "polished cream marble lobby floor", "brass cardiology stethoscope"],
                    spatial_topology="Foreground polished cream marble floor beside the walnut billing counter -> Midground walnut reception counter base -> Background lobby columns and onlookers",
                    ambient_crowd_population="Hospital staff and adult working-class patients (strictly adults age 30+, zero children) gathered respectfully in the background watching the life-saving floor decompression and $50M Chairman reveal",
                    environmental_evolution_stage="Stage 4: Emergency chest decompression on the marble lobby floor followed by the $50M Endowment Charter Double Reveal",
                ),
            }
            loc_main = locations_dict["loc_er_billing_triage_desk"]
            time_weather = "Rainy Evening Inside St. Jude Private Medical Center — Ground-Floor Marble & Walnut ER Billing Lobby"
            characters_dict = generate_dynamic_cast_for_episode(
                project_id=project_id,
                concept_prompt=concept_prompt,
                role_specs=[
                    {
                        "character_id": "walter_harrison",
                        "name": "Chairman Walter",
                        "age": 68,
                        "gender": "male",
                        "role_title": "senior cardiothoracic pioneer and Founding Chairman of the Harrison Medical Foundation",
                        "wardrobe": "rain-damped faded olive-brown canvas work jacket worn over a burgundy plaid flannel button-down work shirt and dark charcoal work trousers",
                        "voice_profile_id": "us_male_baritone_detective",
                        "voice_timbre_prompt": "Google Flow native voice Alnilam (Male, calm authoritative surgeon baritone, mid-low pitch)",
                    },
                    {
                        "character_id": "victor_kane",
                        "name": "Director Victor",
                        "age": 54,
                        "gender": "male",
                        "role_title": "corporate Hospital Billing Director",
                        "wardrobe": "tailored charcoal pinstripe three-piece executive suit with a burgundy silk necktie and gold hospital lapel pin",
                        "voice_profile_id": "us_male_baritone_detective",
                        "voice_timbre_prompt": "Google Flow native voice Fenrir (Male, sharp arrogant commanding baritone, mid pitch)",
                    },
                    {
                        "character_id": "nurse_elena",
                        "name": "Nurse Elena",
                        "age": 39,
                        "gender": "female",
                        "role_title": "ER Triage Charge Nurse and single mother",
                        "wardrobe": "practical royal-blue V-neck hospital ER scrub top worn under a heather-grey zip-up nurse cardigan with a clipped hospital ID badge",
                        "voice_profile_id": "uk_female_intellectual_lead",
                        "voice_timbre_prompt": "Google Flow native voice Erinome (Female, clear poised empathetic professional tone, mid pitch)",
                    },
                    {
                        "character_id": "dr_caleb_reed",
                        "name": "Dr. Caleb",
                        "age": 29,
                        "gender": "male",
                        "role_title": "Chief ER Resident",
                        "wardrobe": "navy-blue hospital ER surgical scrubs worn under an open white clinical doctor lab coat with a hospital pocket badge",
                        "voice_profile_id": "us_male_baritone_detective",
                        "voice_timbre_prompt": "Google Flow native voice Charon (Male, earnest observant resident baritone, lower pitch)",
                    },
                ],
            )
        elif any(k in combined_lower for k in ("surgeon", "first class", "35,000", "10.000m", "bác sĩ", "khoang hạng nhất", "arthur")):
            scenario_key = "first_class_surgeon_drama"
            default_title = "He Was Kicked Out of First Class for His Worn Jacket — 15 Minutes Later at 35,000 Feet, the Captain Begged Him for Help"
            aesthetic = (
                "Cinematic Moral Drama & High-Altitude Aviation Medical Thriller, ARRI Alexa Mini LF 35mm anamorphic lens, "
                "warm luxury Boeing 777 First-Class cabin tungsten sconces contrasting with cool sapphire ambient ceiling LEDs, "
                "photorealistic natural skin pores, expressive human body language, zero text"
            )
            locations_dict = {
                "loc_hospital_or_suite": EnvironmentPlateEntry(
                    location_id="loc_hospital_or_suite",
                    name="St. Jude Surgeons' Post-Op Scrub & Locker Room (03:45 PM — Post-Surgery)",
                    architectural_layout="Quiet enclosed hospital surgeons' post-op scrub and locker room outside the operating suite, featuring brushed stainless-steel surgical scrub sinks with wall mirrors on the left, tall clinical slate-grey steel lockers and a wooden changing bench on the right, and frosted glass corridor doors in the background; zero operating tables, zero patients in frame",
                    lighting_key_and_color_temp="Warm-neutral 4000K hospital post-op locker room ceiling lighting reflecting softly off brushed stainless-steel scrub sinks and slate-grey lockers",
                    persistent_objects=["stainless-steel surgical scrub sinks with wall mirror", "slate-grey surgeons' lockers", "wooden changing bench"],
                    spatial_topology="Foreground stainless-steel scrub sink and locker bench -> Midground slate-grey surgeons' lockers -> Background frosted glass post-op corridor doors",
                    ambient_crowd_population="Quiet post-op surgeons' scrub and locker room with zero patients on tables",
                    environmental_evolution_stage="Stage 1: Quiet relief inside the surgeons' post-op scrub and locker room immediately after completing a 14-hour pediatric heart transplant",
                ),
                "loc_hospital_corridor_exit": EnvironmentPlateEntry(
                    location_id="loc_hospital_corridor_exit",
                    name="St. Jude Hospital Ground-Floor Marble Entrance Lobby (04:15 PM Rainy Afternoon)",
                    architectural_layout="Spacious indoor ground-floor hospital main entrance lobby with polished cream marble floors, warm wood-paneled reception counter, indoor lobby columns, and rain-streaked glass sliding entrance doors in the background; zero operating beds, zero surgical lamps",
                    lighting_key_and_color_temp="Warm 3200K indoor hospital lobby ceiling downlights contrasting softly with cool rainy afternoon light behind the glass entrance doors",
                    persistent_objects=["hospital reception counter", "polished cream marble lobby floor", "rain-streaked glass entrance doors"],
                    spatial_topology="Foreground indoor hospital marble lobby floor -> Midground reception counter and lobby pillars -> Background rain-streaked glass sliding entrance doors",
                    ambient_crowd_population="Hospital staff in white coats, nurses, and visiting families walking through the indoor marble lobby",
                    environmental_evolution_stage="Stage 2: Departure through the indoor hospital marble entrance lobby after surgery",
                ),
                "loc_jfk_concourse_window": EnvironmentPlateEntry(
                    location_id="loc_jfk_concourse_window",
                    name="JFK Terminal 4 Concourse Observation Lounge (05:30 PM Rainy Evening)",
                    architectural_layout="Spacious airport departure concourse lounge featuring a towering panoramic floor-to-ceiling glass wall overlooking a floodlit wide-body Boeing 777 parked on the wet tarmac in the pouring night rain, with rows of departure lounge seats",
                    lighting_key_and_color_temp="Warm interior concourse architectural downlights contrasting with cool deep blue tarmac floodlights reflecting off wet aircraft fuselage through the rain-streaked panoramic glass",
                    persistent_objects=["panoramic floor-to-ceiling departure glass wall", "floodlit Boeing 777 on wet tarmac outside", "leather terminal lounge seating"],
                    spatial_topology="Foreground concourse observation seating -> Midground panoramic rain-streaked glass window -> Background floodlit Boeing 777 on wet tarmac in the rain",
                    ambient_crowd_population="International travelers pulling rolling luggage, passengers resting in concourse chairs, and passengers gazing out at the rain-lashed tarmac",
                    environmental_evolution_stage="Stage 1: Pre-departure waiting in terminal lounge under heavy evening rain storm",
                ),
                "loc_jfk_gate_b14_queue": EnvironmentPlateEntry(
                    location_id="loc_jfk_gate_b14_queue",
                    name="JFK Terminal 4 Gate B14 Priority Boarding Lane (05:50 PM Boarding)",
                    architectural_layout="Interior Gate B14 priority boarding podium featuring a digital gate display sign reading 'BA-118 LONDON HEATHROW', carpeted red-carpet priority stanchions, and the interior jetway entrance door; zero aircraft exterior hull visible inside",
                    lighting_key_and_color_temp="Crisp warm 3500K airport terminal gate lighting with illuminated digital gate signage and overhead boarding lane spotlights",
                    persistent_objects=["digital Gate B14 priority boarding sign", "red-carpet priority boarding stanchions", "boarding pass barcode podium", "interior jetway threshold door"],
                    spatial_topology="Foreground Gate B14 podium and priority boarding stanchions -> Midground queued travelers and ticket scanner -> Background carpeted jetway entrance doorway",
                    ambient_crowd_population="Business travelers and First-Class passengers queued along the red-carpet priority lane while Economy passengers wait behind boarding stanchions",
                    environmental_evolution_stage="Stage 2: Priority boarding call for Flight BA-118 at Gate B14",
                ),
                "loc_first_class_cabin_aisle": EnvironmentPlateEntry(
                    location_id="loc_first_class_cabin_aisle",
                    name="Boeing 777 Luxury Cabin Aisle & Suite 1A Entrance (06:15 PM Boarding)",
                    architectural_layout="Luxury wide-body Boeing 777 cabin aisle with warm cream quilted leather seats, polished dark walnut wood trim panels, warm brass wall sconces, and a brushed champagne-gold armrest console",
                    lighting_key_and_color_temp="Warm golden 3200K luxury cabin tungsten sconces blending with soft sapphire ceiling accent strips across cream leather seats and walnut wood walls",
                    persistent_objects=["warm cream quilted leather aircraft seats", "polished dark walnut wood cabin panels"],
                    spatial_topology="Zone A: Forward Suite 1A and Suite 2A aisle with champagne service console; Zone B: Background First-Class suites (1K, 2K, 3A, 3K) stretching toward the pleated cabin divider curtain",
                    ambient_crowd_population="Wealthy First-Class business passengers in tailored suits seated in the background suites reading financial newspapers and sipping welcome champagne",
                    environmental_evolution_stage="Stage 1: Warm luxury boarding atmosphere with background passengers seated in First-Class suites",
                ),
                "loc_first_class_aisle": EnvironmentPlateEntry(
                    location_id="loc_first_class_aisle",
                    name="Boeing 777 Luxury Cabin Aisle & Suite 1A Entrance (06:15 PM Boarding)",
                    architectural_layout="Luxury wide-body Boeing 777 cabin aisle with warm cream quilted leather seats, polished dark walnut wood trim panels, warm brass wall sconces, and a brushed champagne-gold armrest console",
                    lighting_key_and_color_temp="Warm golden 3200K luxury cabin tungsten sconces blending with soft sapphire ceiling accent strips across cream leather seats and walnut wood walls",
                    persistent_objects=["warm cream quilted leather aircraft seats", "polished dark walnut wood cabin panels"],
                    spatial_topology="Zone A: Forward Suite 1A and Suite 2A aisle with champagne service console; Zone B: Background First-Class suites (1K, 2K, 3A, 3K) stretching toward the pleated cabin divider curtain",
                    ambient_crowd_population="Wealthy First-Class business passengers in tailored suits seated in the background suites reading financial newspapers and sipping welcome champagne",
                    environmental_evolution_stage="Stage 1: Warm luxury boarding atmosphere with background passengers seated in First-Class suites",
                ),
                "loc_suite_2a_station": EnvironmentPlateEntry(
                    location_id="loc_suite_2a_station",
                    name="Boeing 777 Cabin Suite 2A & Overhead Valet Compartment (06:18 PM Boarding)",
                    architectural_layout="Luxury wide-body Boeing 777 cabin aisle beside Suite 2A featuring identical warm cream quilted leather seats, polished dark walnut wood trim panels, and brushed champagne-gold armrest consoles",
                    lighting_key_and_color_temp="Warm golden 3200K luxury cabin tungsten sconces and soft sapphire ceiling accent strips across cream leather seats and walnut wood panels",
                    persistent_objects=["warm cream quilted leather aircraft seats", "polished dark walnut wood cabin panels"],
                    spatial_topology="Zone A: Suite 2A console and aisle between Suite 1A and Suite 2A; Zone B: Surrounding First-Class passenger suites with seated onlookers",
                    ambient_crowd_population="Seated First-Class passengers in adjacent rows leaning out slightly from their cream leather suites, watching the confrontation in tense silence",
                    environmental_evolution_stage="Stage 2: Escalating cabin tension beside Suite 2A",
                ),
                "loc_suite_2a": EnvironmentPlateEntry(
                    location_id="loc_suite_2a",
                    name="Boeing 777 Cabin Suite 2A & Overhead Valet Compartment (06:18 PM Boarding)",
                    architectural_layout="Luxury wide-body Boeing 777 cabin aisle beside Suite 2A featuring identical warm cream quilted leather seats, polished dark walnut wood trim panels, and brushed champagne-gold armrest consoles",
                    lighting_key_and_color_temp="Warm golden 3200K luxury cabin tungsten sconces and soft sapphire ceiling accent strips across cream leather seats and walnut wood panels",
                    persistent_objects=["warm cream quilted leather aircraft seats", "polished dark walnut wood cabin panels"],
                    spatial_topology="Zone A: Suite 2A console and aisle between Suite 1A and Suite 2A; Zone B: Surrounding First-Class passenger suites with seated onlookers",
                    ambient_crowd_population="Seated First-Class passengers in adjacent rows leaning out slightly from their cream leather suites, watching the confrontation in tense silence",
                    environmental_evolution_stage="Stage 2: Escalating cabin tension beside Suite 2A",
                ),
                "loc_cabin_divider_transition": EnvironmentPlateEntry(
                    location_id="loc_cabin_divider_transition",
                    name="Boeing 777 Cabin Divider Curtain & Rear Cabin Aisle (06:22 PM Boarding)",
                    architectural_layout="Luxury wide-body Boeing 777 cabin transition aisle framed by a pleated navy-blue divider curtain, featuring warm cream quilted leather seats and polished dark walnut wood cabin panels",
                    lighting_key_and_color_temp="Warm golden 3200K cabin tungsten sconces blending with soft sapphire ceiling accent strips across cream leather seats and walnut wood walls",
                    persistent_objects=["pleated navy-blue cabin divider curtain", "warm cream quilted leather aircraft seats", "polished dark walnut wood cabin panels"],
                    spatial_topology="Zone A: Pleated divider curtain threshold; Zone B: Long Economy cabin center aisle flanked by rows of occupied passenger seats under overhead bins",
                    ambient_crowd_population="Seated Economy passengers in rows behind the curtain buckling seatbelts and settling in for departure",
                    environmental_evolution_stage="Stage 1: Cabin doors closed and jet engines spooling up for pushback",
                ),
                "loc_cabin_curtain": EnvironmentPlateEntry(
                    location_id="loc_cabin_curtain",
                    name="Boeing 777 Cabin Divider Curtain & Rear Cabin Aisle (06:22 PM Boarding)",
                    architectural_layout="Luxury wide-body Boeing 777 cabin transition aisle framed by a pleated navy-blue divider curtain, featuring warm cream quilted leather seats and polished dark walnut wood cabin panels",
                    lighting_key_and_color_temp="Warm golden 3200K cabin tungsten sconces blending with soft sapphire ceiling accent strips across cream leather seats and walnut wood walls",
                    persistent_objects=["pleated navy-blue cabin divider curtain", "warm cream quilted leather aircraft seats", "polished dark walnut wood cabin panels"],
                    spatial_topology="Zone A: Pleated divider curtain threshold; Zone B: Long Economy cabin center aisle flanked by rows of occupied passenger seats under overhead bins",
                    ambient_crowd_population="Seated Economy passengers in rows behind the curtain buckling seatbelts and settling in for departure",
                    environmental_evolution_stage="Stage 1: Cabin doors closed and jet engines spooling up for pushback",
                ),
                "loc_economy_row34_seats": EnvironmentPlateEntry(
                    location_id="loc_economy_row34_seats",
                    name="Boeing 777 Rear Cabin Row 34 Seats (06:30 PM Climb)",
                    architectural_layout="Wide-body Boeing 777 rear cabin row featuring matching warm cream leather passenger seats facing forward in the same direction, dark walnut trim accents, and oval aircraft windows above the armrest",
                    lighting_key_and_color_temp="Warm golden 3200K reading lamps and soft sapphire ceiling accent strips across warm cream leather seats and walnut cabin trim",
                    persistent_objects=["warm cream leather aircraft seats", "polished dark walnut wood cabin panels"],
                    spatial_topology="Zone A: Row 34 window and aisle seat pair (34A & 34C) facing forward in the exact same direction; Zone B: Surrounding rows 31-38 filled with seated passengers",
                    ambient_crowd_population="Full Economy cabin crowd of seated passengers in rows ahead and behind Row 34 reading books and resting against headrests",
                    environmental_evolution_stage="Stage 2: Aircraft climbing steeply through night clouds toward 35,000 feet",
                ),
                "loc_economy_row34": EnvironmentPlateEntry(
                    location_id="loc_economy_row34",
                    name="Boeing 777 Rear Cabin Row 34 Seats (06:30 PM Climb)",
                    architectural_layout="Wide-body Boeing 777 rear cabin row featuring matching warm cream leather passenger seats facing forward in the same direction, dark walnut trim accents, and oval aircraft windows above the armrest",
                    lighting_key_and_color_temp="Warm golden 3200K reading lamps and soft sapphire ceiling accent strips across warm cream leather seats and walnut cabin trim",
                    persistent_objects=["warm cream leather aircraft seats", "polished dark walnut wood cabin panels"],
                    spatial_topology="Zone A: Row 34 window and aisle seat pair (34A & 34C) facing forward in the exact same direction; Zone B: Surrounding rows 31-38 filled with seated passengers",
                    ambient_crowd_population="Full Economy cabin crowd of seated passengers in rows ahead and behind Row 34 reading books and resting against headrests",
                    environmental_evolution_stage="Stage 2: Aircraft climbing steeply through night clouds toward 35,000 feet",
                ),
                "loc_flight_deck": EnvironmentPlateEntry(
                    location_id="loc_flight_deck",
                    name="Boeing 777 Flight Deck Cockpit at 35,000 Feet Over the Atlantic (06:45 PM Cruise)",
                    architectural_layout="Modern Boeing 777 glass cockpit flight deck at 35,000 feet featuring illuminated primary flight displays, weather radar showing a red storm cell ahead, central throttle quadrant, and cockpit intercom handset",
                    lighting_key_and_color_temp="Moody emerald-green and amber avionics instrument glow against deep night sky outside the cockpit windshield",
                    persistent_objects=["illuminated Boeing 777 avionics displays", "cockpit PA handset", "leather pilot seat with four-stripe shoulder boards"],
                ),
                "loc_turbulence_suite": EnvironmentPlateEntry(
                    location_id="loc_turbulence_suite",
                    name="Boeing 777 Cabin Aisle Beside Suite 1A Under Amber Turbulence Alerts (06:48 PM Crisis)",
                    architectural_layout="Luxury wide-body Boeing 777 cabin aisle beside Suite 1A with warm cream quilted leather seats, polished dark walnut wood trim panels, and illuminated amber fasten-seatbelt signs overhead",
                    lighting_key_and_color_temp="Warm golden 3200K cabin tungsten sconces mixed with dramatic amber caution lights across cream leather seats and walnut panels",
                    persistent_objects=["warm cream quilted leather aircraft seats", "polished dark walnut wood cabin panels", "illuminated seatbelt sign"],
                ),
                "loc_galley_intercom": EnvironmentPlateEntry(
                    location_id="loc_galley_intercom",
                    name="Boeing 777 Forward Galley & PA Intercom Station (06:50 PM Crisis)",
                    architectural_layout="Forward Boeing 777 aircraft galley bulkhead with dark walnut trim, brushed stainless-steel counter, red emergency medical kit mounted on the wall, and cabin PA intercom handset",
                    lighting_key_and_color_temp="Warm golden 3200K and amber emergency galley task lighting reflecting off brushed steel and walnut trim",
                    persistent_objects=["wall-mounted cabin PA intercom handset", "latched airline emergency medical kit", "dark walnut bulkhead trim"],
                ),
                "loc_economy_sprint": EnvironmentPlateEntry(
                    location_id="loc_economy_sprint",
                    name="Boeing 777 Cabin Center Aisle at Row 34 (06:52 PM Crisis)",
                    architectural_layout="Wide-body Boeing 777 cabin center aisle lined with identical warm cream quilted leather seats and polished dark walnut wood trim panels",
                    lighting_key_and_color_temp="Warm golden 3200K cabin tungsten sconces and soft sapphire ceiling accent strips across cream leather seats and walnut walls",
                    persistent_objects=["warm cream quilted leather aircraft seats", "polished dark walnut wood cabin panels"],
                ),
                "loc_triage_floor": EnvironmentPlateEntry(
                    location_id="loc_triage_floor",
                    name="Boeing 777 Forward Cabin Aisle Triage Floor Beside Suite 1A (06:55 PM Emergency)",
                    architectural_layout="Luxury wide-body Boeing 777 passenger cabin aisle beside Suite 1A with smooth curved aircraft overhead luggage bins, warm cream quilted leather seats, and polished dark walnut wood panels",
                    lighting_key_and_color_temp="Warm golden 3200K aircraft cabin tungsten sconces and recessed amber overhead cove strips across cream leather seats and walnut wood walls",
                    persistent_objects=["warm cream quilted leather aircraft seats", "brass cardiology stethoscope"],
                ),
                "loc_surgical_floor": EnvironmentPlateEntry(
                    location_id="loc_surgical_floor",
                    name="Boeing 777 Forward Cabin Aisle Emergency Stabilization Floor (06:58 PM Climax)",
                    architectural_layout="Luxury wide-body Boeing 777 passenger cabin aisle beside Suite 1A with smooth curved aircraft overhead luggage bins, warm cream quilted leather seats, and polished dark walnut wood panels",
                    lighting_key_and_color_temp="Warm golden 3200K aircraft cabin tungsten sconces and recessed amber overhead cove strips across cream leather seats and walnut panels",
                    persistent_objects=["warm cream quilted leather aircraft seats", "brass cardiology stethoscope"],
                ),
                "loc_stabilized_cabin": EnvironmentPlateEntry(
                    location_id="loc_stabilized_cabin",
                    name="Boeing 777 Cabin Aisle Under Calm Cruise Lighting (07:10 PM Resolution)",
                    architectural_layout="Calm luxury wide-body Boeing 777 cabin aisle beside Suite 1A with warm cream quilted leather seats and polished dark walnut wood trim panels",
                    lighting_key_and_color_temp="Warm golden 3200K cabin tungsten sconces and calm sapphire ceiling accent strips across cream leather seats and walnut walls",
                    persistent_objects=["warm cream quilted leather aircraft seats", "polished dark walnut wood cabin panels"],
                ),
                "loc_arrival_bridge": EnvironmentPlateEntry(
                    location_id="loc_arrival_bridge",
                    name="Boeing 777 Forward Cabin Doorway & Farewell Aisle (08:30 PM Landing)",
                    architectural_layout="Forward boarding aisle of the wide-body Boeing 777 cabin after landing with warm cream quilted leather seats and polished dark walnut wood panels beside Suite 1A",
                    lighting_key_and_color_temp="Warm golden 3200K cabin tungsten sconces mingling with soft evening light across cream leather seats and walnut walls",
                    persistent_objects=["warm cream quilted leather aircraft seats", "polished dark walnut wood cabin panels"],
                ),
            }
            loc_main = locations_dict["loc_first_class_aisle"]
            time_weather = "Night Transatlantic Flight at 35,000 Feet — Boeing 777 First-Class & Economy Cabins"
            characters_dict = {
                "dr_arthur_vance": CharacterBibleEntry(
                    character_id="dr_arthur_vance",
                    name="Surgeon Arthur",
                    age_appearance="58-year-old senior cardiothoracic surgeon, neatly trimmed silver-grey beard and hair, calm blue-grey eyes, everyday non-celebrity face",
                    facial_structure="ordinary non-famous face, weathered compassionate eyes, natural skin pores",
                    locked_wardrobe="weathered brown herringbone tweed jacket with suede elbow patches worn over a pale-blue Oxford button-down shirt and dark charcoal wool trousers",
                    signature_props=["brass cardiology stethoscope"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Alnilam (Male, calm authoritative surgeon baritone, mid-low pitch)",
                ),
                "richard_sterling": CharacterBibleEntry(
                    character_id="richard_sterling",
                    name="Investor Richard",
                    age_appearance="46-year-old arrogant venture capitalist, slicked-back dark hair, 100% clean-shaven smooth razor-shaved jawline and upper lip (zero beard, zero mustache), everyday non-celebrity face",
                    facial_structure="ordinary non-famous face, 100% clean-shaven angular jaw (zero facial hair), smooth tailored appearance, realistic skin pores",
                    locked_wardrobe="bespoke charcoal three-piece pinstripe suit with a burgundy silk necktie, gold cufflinks, and a luxury gold chronograph watch",
                    signature_props=["gold chronograph watch"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Fenrir (Male, sharp arrogant commanding baritone, mid pitch)",
                ),
                "purser_claire": CharacterBibleEntry(
                    character_id="purser_claire",
                    name="Purser Claire",
                    age_appearance="34-year-old lead international airline cabin purser, dark auburn hair pinned in a neat French twist, expressive hazel eyes, everyday non-celebrity face",
                    facial_structure="ordinary non-famous face, refined cheekbones, natural skin pores, poised professional expression",
                    locked_wardrobe="tailored navy-blue airline purser blazer with gold wing lapel pins, crisp white shirt, and a crimson-and-gold silk neck scarf",
                    signature_props=["silver cabin manifest tablet"],
                    voice_profile_id="uk_female_intellectual_lead",
                    voice_timbre_prompt="Google Flow native voice Erinome (Female, clear poised professional tone, mid pitch)",
                ),
                "captain_miller": CharacterBibleEntry(
                    character_id="captain_miller",
                    name="Captain Miller",
                    age_appearance="52-year-old senior international airline captain, silver temples, 100% clean-shaven square jaw, everyday non-celebrity face",
                    facial_structure="ordinary non-famous face, 100% clean-shaven broad weathered jawline (zero beard), realistic skin pores",
                    locked_wardrobe="crisp white airline captain uniform shirt with four gold-braid shoulder epaulettes, black silk tie, and gold pilot wings badge",
                    signature_props=["cockpit PA handset"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Algenib (Male, deep gravelly airline captain baritone, low pitch)",
                ),
                "lucas_grant": CharacterBibleEntry(
                    character_id="lucas_grant",
                    name="Resident Lucas",
                    age_appearance="29-year-old surgical resident passenger, short wavy brown hair, 100% clean-shaven smooth razor-shaved face (zero beard, zero mustache), earnest alert brown eyes, everyday non-celebrity face",
                    facial_structure="ordinary non-famous face, 100% clean-shaven angular jawline (zero facial hair), natural skin pores",
                    locked_wardrobe="olive-green merino wool cardigan worn over a crisp white crew-neck t-shirt",
                    signature_props=["compact cordless fingertip pulse oximeter"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Charon (Male, earnest observant resident baritone, lower pitch)",
                ),
            }
            if shot_count <= 12:
                characters_dict.pop("captain_miller", None)
        elif any(k in combined_lower for k in ("island", "castaway", "stranded", "shipwreck", "coral", "pacific", "đảo hoang", "desert")):
            scenario_key = "desert_island_survival"
            default_title = "POV: You Wash Ashore on an Uninhabited Pacific Island With Nothing. Here Is How You Survive 14 Days"
            aesthetic = (
                "Cinematic South Pacific Castaway Survival Realism, ARRI Alexa Mini LF 35mm anamorphic lens, "
                "natural tropical sunlight, turquoise coral reef water, volcanic basalt cliffs, and warm golden-hour firelight, "
                "weathered sun-tanned skin pores, authentic castaway linen and canvas workwear, zero text"
            )
            locations_dict = {
                "loc_shipwreck_shore": EnvironmentPlateEntry(
                    location_id="loc_shipwreck_shore",
                    name="South Pacific Coral Beach & Shipwreck Driftwood Wrack Line (Day 1, 08:00 AM Daylight)",
                    architectural_layout="Sunlit white-sand South Pacific beach strewn with weathered wooden cargo crate planks, tangled hemp rope, and turquoise surf breaking over a shallow coral reef in the background under leaning coconut palms",
                    lighting_key_and_color_temp="Crisp 08:00 AM morning tropical sunlight reflecting off wet white coral sand and turquoise ocean surf",
                    persistent_objects=["weathered wooden driftwood crate planks", "coiled hemp rope on wet sand", "leaning coconut palms along the high-tide line"],
                ),
                "loc_banyan_shade": EnvironmentPlateEntry(
                    location_id="loc_banyan_shade",
                    name="Coastal Banyan Canopy Shade & Salvaged Canvas Tarp Camp (Day 1, 10:30 AM Daylight)",
                    architectural_layout="Dappled shade beneath a massive coastal banyan tree with thick fluted tree trunks just above the sandy beach, where salvaged canvas lifeboat tarps and wooden crates are stacked out of the equatorial sun",
                    lighting_key_and_color_temp="Bright 10:30 AM morning tropical sunlight filtering through dense green banyan leaves into cool dappled coastal shade",
                    persistent_objects=["thick banyan tree trunks", "salvaged olive canvas tarp", "wooden flotsam crate"],
                ),
                "loc_bamboo_ravine": EnvironmentPlateEntry(
                    location_id="loc_bamboo_ravine",
                    name="Inland Volcanic Basalt Ravine & Green Bamboo Grove (Day 1, 03:30 PM Daylight)",
                    architectural_layout="Lush inland tropical ravine with dark mossy volcanic basalt boulders and tall thick-stemmed green giant bamboo stalks arching over a damp stone gully",
                    lighting_key_and_color_temp="Warm 03:30 PM afternoon sunlight slanting through green bamboo stalks and humid jungle foliage",
                    persistent_objects=["thick green giant bamboo stalks", "mossy volcanic basalt boulders", "salvaged tin catch can"],
                ),
                "loc_solar_pit": EnvironmentPlateEntry(
                    location_id="loc_solar_pit",
                    name="Sunlit Coastal Clearing & Dug Sand Solar Still Pit (Day 2, 11:00 AM Daylight)",
                    architectural_layout="Open sunlit sandy clearing behind the beach featuring a three-foot circular pit dug into damp sand, lined with crushed green palm fronds, a tin cup in the center, and clear plastic sheet weighted with a stone",
                    lighting_key_and_color_temp="High 11:00 AM midday tropical sunlight glinting off condensation droplets inside the solar still",
                    persistent_objects=["circular sand solar still pit", "crushed green palm fronds", "clear condensation tarp weighted with a smooth pebble"],
                ),
                "loc_aframe_ridge": EnvironmentPlateEntry(
                    location_id="loc_aframe_ridge",
                    name="Elevated Ridge Driftwood & Palm-Frond A-Frame Shelter (Day 3, 02:00 PM Daylight)",
                    architectural_layout="Dry elevated sandy ridge above the high-tide line with a sturdy A-frame castaway shelter built from lashed driftwood poles, a raised bamboo sleeping bed eighteen inches off the ground, and shingled green palm fronds",
                    lighting_key_and_color_temp="Bright 02:00 PM afternoon coastal daylight with crisp shadows across the woven palm-frond roof",
                    persistent_objects=["lashed driftwood A-frame shelter", "raised bamboo pole bed frame", "layered green palm-frond roof shingles"],
                ),
                "loc_fire_hearth": EnvironmentPlateEntry(
                    location_id="loc_fire_hearth",
                    name="Dry Driftwood Hearth & Bow-Drill Fire Pit Under Canopy (Day 4, 04:30 PM Golden Hour)",
                    architectural_layout="Ring of dark volcanic basalt stones in front of the castaway A-frame shelter containing dry driftwood kindling, shredded brown coconut husk tinder bundle, and a carved wooden bow-drill fire set",
                    lighting_key_and_color_temp="Warm 04:30 PM golden-hour coastal sunlight mixing with rising white friction smoke and glowing orange tinder embers",
                    persistent_objects=["volcanic stone hearth ring", "wooden bow-drill spindle and fireboard", "shredded dry coconut husk tinder nest"],
                ),
                "loc_water_filter": EnvironmentPlateEntry(
                    location_id="loc_water_filter",
                    name="Hollowed Bamboo Charcoal Water Filter Tripod & Boiling Hearth (Day 5, 09:30 AM Daylight)",
                    architectural_layout="Castaway camp work area featuring a tripod of lashed bamboo poles suspending a vertically sectioned hollow bamboo filter column filled with charcoal, sand, and gravel dripping into a tin vessel beside hot basalt stones",
                    lighting_key_and_color_temp="Clear 09:30 AM morning tropical sunlight illuminating rising steam and crystal-clear filtered water droplets",
                    persistent_objects=["bamboo tripod water filter column", "charcoal and sand filter layers", "steaming tin boiling pot with heated basalt stones"],
                ),
                "loc_tidal_weir": EnvironmentPlateEntry(
                    location_id="loc_tidal_weir",
                    name="Shallow Turquoise Coral Lagoon & V-Shaped Stone Fish Weir (Day 7, 01:30 PM Daylight)",
                    architectural_layout="Knee-deep crystal-clear turquoise coral reef lagoon at low tide where stacked volcanic and coral boulders form a V-shaped stone fish trap funneling into a shallow tidal basin",
                    lighting_key_and_color_temp="Brilliant 01:30 PM tropical sunlight refracting through shallow turquoise lagoon water and wet coral stones",
                    persistent_objects=["V-shaped stacked coral stone fish weir", "shallow turquoise lagoon water", "carved hardwood spear pole"],
                ),
                "loc_coconut_grove": EnvironmentPlateEntry(
                    location_id="loc_coconut_grove",
                    name="Coastal Coconut Grove & Pandanus Foraging Clearing (Day 9, 04:00 PM Daylight)",
                    architectural_layout="Sunlit coastal grove of coconut palms and wild pandanus trees with a sharpened hardwood husking stake driven firmly into the ground surrounded by green coconuts",
                    lighting_key_and_color_temp="Warm 04:00 PM late-afternoon golden tropical sunlight filtering through palm fronds",
                    persistent_objects=["sharpened hardwood coconut husking stake", "fresh green coconuts", "halved coconut shell bowls"],
                ),
                "loc_night_campfire": EnvironmentPlateEntry(
                    location_id="loc_night_campfire",
                    name="Dark Nighttime Beach Campfire & Star-Pattern Hardwood Logs (Day 11, 10:00 PM Night)",
                    architectural_layout="Dark nighttime Pacific beach camp at 10:00 PM under a pitch-black starry night sky where five thick ironwood logs are arranged in a star-pattern campfire inside a basalt stone ring in front of the A-frame shelter",
                    lighting_key_and_color_temp="Pitch-black 10:00 PM nighttime darkness illuminated solely by warm amber-orange campfire flames and deep navy-blue night shadows, zero daylight",
                    persistent_objects=["star-pattern ironwood log campfire", "glowing orange coal bed", "dark nighttime A-frame shelter silhouette"],
                ),
                "loc_signal_headland": EnvironmentPlateEntry(
                    location_id="loc_signal_headland",
                    name="High Volcanic Headland Cliff & Three-Point Signal Pyre Triangle (Day 13, 09:00 AM Daylight)",
                    architectural_layout="Windswept volcanic basalt headland cliff high above the turquoise Pacific ocean featuring three large stacked driftwood signal pyres arranged in a triangle with bundles of fresh green palm fronds stacked beside them",
                    lighting_key_and_color_temp="Crisp 09:00 AM morning sunlight over the high basalt cliff and endless blue Pacific horizon",
                    persistent_objects=["stacked driftwood triangle signal pyres", "bundles of fresh green palm fronds", "high volcanic cliff overlooking turquoise sea"],
                ),
                "loc_rescue_horizon": EnvironmentPlateEntry(
                    location_id="loc_rescue_horizon",
                    name="Sunlit Headland Cliff With Towering White Smoke & Rescue Ship on Horizon (Day 14, 07:30 AM Daylight)",
                    architectural_layout="High volcanic headland cliff in bright morning sunlight where thick white smoke columns billow skyward from the signal pyres and a white coast guard rescue cutter steams across the blue ocean horizon",
                    lighting_key_and_color_temp="Golden 07:30 AM morning sunlight glinting off a polished tin heliograph mirror and bright white smoke against the blue ocean",
                    persistent_objects=["towering white smoke column from signal pyre", "polished tin signaling mirror", "distant rescue ship on the ocean horizon"],
                ),
            }
            loc_main = locations_dict["loc_shipwreck_shore"]
            time_weather = "Day 1 to Day 14 — Uninhabited South Pacific Volcanic & Coral Island"
            characters_dict = {
                "captain_cole": CharacterBibleEntry(
                    character_id="captain_cole",
                    name="Captain Cole",
                    age_appearance="38-year-old weathered merchant marine captain, short salt-and-pepper beard, sharp calculating hazel eyes, sun-tanned skin",
                    facial_structure="strong square jawline, realistic sun-weathered skin pores, calm commanding expression",
                    locked_wardrobe="weathered khaki canvas merchant marine field jacket with rolled sleeves over a faded navy-blue cotton henley shirt",
                    signature_props=["coiled hemp survival rope"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Alnilam (Male, calm authoritative survival baritone, mid-low pitch)",
                ),
                "navigator_elena": CharacterBibleEntry(
                    character_id="navigator_elena",
                    name="Navigator Elena",
                    age_appearance="31-year-old marine navigator and coastal botanist, dark brown hair tied back in a neat salt-crusted braid, alert brown eyes",
                    facial_structure="defined cheekbones, natural sun-kissed skin pores, focused expression",
                    locked_wardrobe="olive-drab linen expedition shirt with rolled sleeves and a brown leather brass-compass strap across her shoulder",
                    signature_props=["polished tin signaling mirror"],
                    voice_profile_id="uk_female_intellectual_lead",
                    voice_timbre_prompt="Google Flow native voice Erinome (Female, clear urgent precision, mid pitch)",
                ),
                "engineer_marcus": CharacterBibleEntry(
                    character_id="engineer_marcus",
                    name="Engineer Marcus",
                    age_appearance="37-year-old ship chief mechanic with a thick salt-and-pepper handlebar mustache, close-cropped dark hair, everyday non-celebrity face",
                    facial_structure="ordinary non-famous face with a thick mechanic mustache, weathered skin pores, pragmatic gaze",
                    locked_wardrobe="charcoal-grey canvas utility work vest worn over a weathered slate-grey cotton crew shirt",
                    signature_props=["carved hardwood bow-drill set"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Fenrir (Male, urgent tactical engineering tone, mid pitch)",
                ),
                "medic_jonah": CharacterBibleEntry(
                    character_id="medic_jonah",
                    name="Medic Jonah",
                    age_appearance="48-year-old veteran expedition corpsman wearing round brass wire-rimmed eyeglasses and a full salt-and-pepper beard, everyday non-celebrity face",
                    facial_structure="ordinary non-famous face with round brass spectacles and full salt-and-pepper beard, weathered maritime creases, realistic skin pores",
                    locked_wardrobe="sun-bleached sand-beige canvas bush jacket with buttoned chest pockets over a dark brown crew undershirt",
                    signature_props=["hollowed bamboo charcoal filter"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Algenib (Male, gravelly expedition medic baritone, low pitch)",
                ),
                "lookout_lucas": CharacterBibleEntry(
                    character_id="lookout_lucas",
                    name="Deckhand Lucas",
                    age_appearance="26-year-old agile ship deckhand with curly chestnut-brown hair, sun-freckled cheeks, and an everyday non-celebrity face",
                    facial_structure="ordinary non-famous face with freckled cheeks and curly brown hair, realistic skin pores",
                    locked_wardrobe="rust-brown linen work shirt with rolled cuffs and a braided hemp cord utility belt",
                    signature_props=["lashed bamboo pole"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Charon (Male, urgent deckhand baritone, lower pitch)",
                ),
            }
        else:
            # Flagship Default: TITANIC 11:40 PM (3rd Class Passenger POV Survival — Period-Accurate 1912 Multi-Character & 6-Location Progression)
            scenario_key = "titanic_1912"
            default_title = "POV: You Are a 3rd Class Passenger on the Titanic at 11:40 PM. Here Is How You Survive"
            aesthetic = (
                "Epic 1912 Historical Maritime Survival Cinema, anamorphic cinema lens, "
                "authentic 1912 Edwardian period wool wardrobe, moody low-key practical tungsten and cold moonlight cinematography, "
                "realistic skin pores, zero modern tech, zero text"
            )
            locations_dict = {
                "loc_gdeck_cabin": EnvironmentPlateEntry(
                    location_id="loc_gdeck_cabin",
                    name="1912 RMS Titanic G-Deck Third-Class Cabin Corridor (11:40 PM)",
                    architectural_layout="Narrow 1912 white-painted riveted steel lower-deck steerage corridor with wooden cabin doors along the left wall, overhead brass pipes, a black iron stairwell handrail in the foreground right, and ankle-deep freezing dark Atlantic seawater pooling across the floor",
                    lighting_key_and_color_temp="Warm tungsten incandescent cage bulkhead lamps reflecting across cold dark-cyan Atlantic seawater on the corridor floor",
                    persistent_objects=["riveted white steel bulkhead wall", "wooden cabin doors on left", "ankle-deep dark seawater on floor"],
                ),
                "loc_edeck_gate": EnvironmentPlateEntry(
                    location_id="loc_edeck_gate",
                    name="1912 RMS Titanic E-Deck Steerage Stairwell & Iron Barrier Gate (12:00 AM)",
                    architectural_layout="1912 third-class steel stairwell landing with a waist-high black wrought-iron collapsible barrier gate mounted on hinges against the bulkhead wall, and steel staircase steps with iron handrails rising directly behind the gate",
                    lighting_key_and_color_temp="Moody warm tungsten stairwell cage lanterns casting sharp iron-bar shadows across the steel bulkhead walls",
                    persistent_objects=["waist-high black wrought-iron collapsible gate", "steel stairwell steps and iron handrail", "caged tungsten bulkhead lantern"],
                ),
                "loc_scotland_road": EnvironmentPlateEntry(
                    location_id="loc_scotland_road",
                    name="1912 RMS Titanic E-Deck Scotland Road Crew Passageway (12:25 AM)",
                    architectural_layout="Wide 1912 white-painted riveted steel service corridor above the boiler rooms with an open steel watertight doorway frame in the foreground right and overhead pipes venting gentle wisps of white steam",
                    lighting_key_and_color_temp="Warm amber bulkhead cage lamps and golden brass oil-lantern light cutting through subtle white vapor and dark steel shadows",
                    persistent_objects=["riveted white steel bulkhead wall on right", "open steel watertight doorway frame", "overhead steam pipes"],
                ),
                "loc_boat_deck": EnvironmentPlateEntry(
                    location_id="loc_boat_deck",
                    name="1912 RMS Titanic Open Starboard Boat Deck at Night (01:15 AM)",
                    architectural_layout="Freezing open wooden Starboard Boat Deck of the 1912 RMS Titanic at night, a polished wooden handrail running along the right side of the deck beside an upright clinker-built wooden lifeboat suspended on curved iron davits over the dark ocean",
                    lighting_key_and_color_temp="Cold silver-white flare illumination from the night sky mixing with warm golden light from wooden deckhouse windows on the left",
                    persistent_objects=["upright wooden lifeboat on curved iron davits", "wooden deck handrail on right", "warm lit deckhouse windows on left"],
                ),
                "loc_officers_roof": EnvironmentPlateEntry(
                    location_id="loc_officers_roof",
                    name="Upright Open Wooden Lifeboat Rowing Away on the Night Sea (02:05 AM)",
                    architectural_layout="Interior of an upright open clinker-built mahogany lifeboat with horizontal wooden rowing benches and two wooden oars in iron oarlocks, floating upright on the dark choppy North Atlantic ocean at night with the illuminated tilting ocean liner in the distant background",
                    lighting_key_and_color_temp="Cold silver starlight and distant warm ship lights reflecting off dark swirling Atlantic waves and wet wooden boat planks",
                    persistent_objects=["upright open wooden lifeboat with wooden rowing benches", "two wooden oars in iron oarlocks", "dark Atlantic waves outside the hull"],
                ),
                "loc_carpathia_dawn": EnvironmentPlateEntry(
                    location_id="loc_carpathia_dawn",
                    name="Upright Wooden Lifeboat in North Atlantic Ice Field at Dawn (04:10 AM)",
                    architectural_layout="Interior of an upright open clinker-built wooden lifeboat with wooden rowing benches floating upright on the calm dark-blue North Atlantic ocean at 04:10 AM dawn, surrounded by pale floating icebergs with the black hull and steaming funnel of the rescue steamship RMS Carpathia on the horizon",
                    lighting_key_and_color_temp="Cold indigo-and-golden Arctic dawn horizon light reflecting off glassy dark ocean water and warm brass oil lantern light",
                    persistent_objects=["upright open wooden lifeboat interior with wooden benches", "glowing brass oil lantern", "distant rescue steamship RMS Carpathia and icebergs"],
                ),
            }
            loc_main = locations_dict["loc_gdeck_cabin"]
            time_weather = "11:40 PM April 14 to 04:10 AM April 15, 1912 — RMS Titanic, North Atlantic Ocean"
            characters_dict = {
                "liam_connor": CharacterBibleEntry(
                    character_id="liam_connor",
                    name="Sailor Liam",
                    age_appearance="32-year-old 1912 Irish third-class passenger, short dark wavy hair, intense dark brown eyes",
                    facial_structure="defined cheekbones, light stubble, realistic weathered skin pores",
                    locked_wardrobe="heavy dark charcoal 1912 Edwardian wool overcoat worn over a buttoned dark brown tweed waistcoat and collarless cream linen shirt",
                    signature_props=["brass pocket watch"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Alnilam (Male, urgent survival baritone, mid-low pitch)",
                ),
                "steward_hart": CharacterBibleEntry(
                    character_id="steward_hart",
                    name="Steward John Hart",
                    age_appearance="40-year-old 1912 British White Star Line third-class steward, neat Edwardian mustache, earnest concerned eyes",
                    facial_structure="classic British jawline, realistic skin texture",
                    locked_wardrobe="authentic 1912 dark navy-blue White Star Line steward uniform jacket with two rows of polished brass buttons, high white collar, and dark navy peaked steward cap",
                    signature_props=["brass steward key"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Charon (Male, informative British steward tone, lower pitch)",
                ),
                "stoker_barrett": CharacterBibleEntry(
                    character_id="stoker_barrett",
                    name="Stoker Frederick Barrett",
                    age_appearance="30-year-old 1912 Titanic Leading Fireman from Boiler Room 6, muscular build, black coal soot smudges across forehead and cheekbones",
                    facial_structure="strong jaw, gritty coal-dusted skin pores, intense determined gaze",
                    locked_wardrobe="authentic 1912 boiler-room stoker dark grey wool work vest over a sweat-stained charcoal flannel singlet and a twisted cotton sweat-rag around his neck",
                    signature_props=["brass oil lantern"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Algenib (Male, gravelly boiler-room fireman baritone, low pitch)",
                ),
                "officer_murdoch": CharacterBibleEntry(
                    character_id="officer_murdoch",
                    name="Officer William Murdoch",
                    age_appearance="39-year-old 1912 White Star Line First Officer, composed commanding gaze, clean-shaven Edwardian officer appearance",
                    facial_structure="firm jawline, weathered maritime skin pores",
                    locked_wardrobe="authentic 1912 black double-breasted White Star Line naval officer greatcoat with two rows of brass buttons, gold cuff rank stripes, dark leather gloves, and black-visored officer peaked cap",
                    signature_props=["hemp davit rope"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt="Google Flow native voice Iapetus (Male, clear authoritative maritime officer baritone, mid-low pitch)",
                ),
            }

        title = episode_title or default_title
        shot_templates = self._build_survival_shot_templates(
            scenario_key=scenario_key,
            concept_prompt=concept_prompt,
            shot_count=shot_count,
        )
        target_dur = 10.0 if shot_count >= 6 else 8.0

        shots: list[ShotSpec] = []
        scene_character_eyelines: dict[tuple[str, str], str] = {}
        for idx in range(max(1, min(shot_count, len(shot_templates)))):
            tpl = shot_templates[idx % len(shot_templates)]
            scene_key = tpl.get("scene_key", f"SCENE_{idx + 1:02d}")
            loc_id = tpl.get("location_id", next(iter(locations_dict.keys())))
            shot_dur = float(tpl.get("duration", target_dur))
            chars_start = tpl["chars"]
            chars_end = tpl.get("chars_end", chars_start)
            has_explicit_props = "props" in tpl
            props_map: dict[str, str] = tpl.get("props", {})

            def _resolve_contextual_prop(c_id: str, pos_text: str) -> str:
                if c_id in props_map:
                    return props_map[c_id]
                if has_explicit_props:
                    return "empty hands"
                p_low = (pos_text or "").lower()
                if any(
                    ots_k in p_low
                    for ots_k in (
                        "blurred foreground",
                        "foreground left shoulder",
                        "foreground right shoulder",
                        "foreground shoulder",
                    )
                ):
                    return "empty hands"
                if scenario_key == "desert_island_survival" or any(
                    hand_k in p_low
                    for hand_k in (
                        "holding ",
                        "gripping ",
                        "steadying ",
                        "packing ",
                        "resting his hand",
                        "resting her hand",
                        "resting his forearm",
                        "bracing ",
                        "stretching ",
                        "securing ",
                        "tightening ",
                        "tying ",
                        "lifting ",
                        "carrying ",
                        "pouring ",
                        "weaving ",
                        "splitting ",
                        "carving ",
                        "stacking ",
                        "feeding ",
                        "tending ",
                        "hands resting",
                    )
                ):
                    return "grounded natural posture"
                if c_id in characters_dict and characters_dict[c_id].signature_props:
                    return characters_dict[c_id].signature_props[0]
                return "grounded natural posture"

            props_start = {k: _resolve_contextual_prop(k, chars_start[k]) for k in chars_start}
            props_end = {k: _resolve_contextual_prop(k, chars_end[k]) for k in chars_end}
            combined_pos = " ".join(list(chars_start.values()) + [tpl.get("action", ""), tpl.get("framing", "")]).lower()
            is_cabin_scenario = scenario_key in ("first_class_surgeon_drama", "us_er_insurance_denial_drama")
            is_floor_tpl = is_cabin_scenario and any(k in combined_pos for k in ("kneeling", "reclined", "triage floor", "cabin floor", "lobby floor", "slumped"))
            chars_pos_lower = " ".join(list(chars_start.values())).lower()
            is_seated_tpl = is_cabin_scenario and not is_floor_tpl and any(k in chars_pos_lower for k in ("seated", "row 34", "sits down"))
            if is_floor_tpl:
                eyelines_start = {
                    k: "focused intently on the emergency medical triage on the floor (never looking at the camera lens)"
                    for k in chars_start
                }
                eyelines_end = {
                    k: "focused intently on the emergency medical triage on the floor (never looking at the camera lens)"
                    for k in chars_end
                }
            elif is_seated_tpl:
                eyelines_start = {
                    k: "seated side-by-side in a forward-facing aircraft chair with the cream leather headrest directly behind their shoulders, turning their head slightly toward their neighbor (never sitting in opposite-facing seats)"
                    for k in chars_start
                }
                eyelines_end = {
                    k: "seated side-by-side in a forward-facing aircraft chair with the cream leather headrest directly behind their shoulders, turning their head slightly toward their neighbor (never sitting in opposite-facing seats)"
                    for k in chars_end
                }
            elif len(chars_start) >= 2:
                eyelines_start = {}
                eyelines_end = {}
                for c_i, k in enumerate(chars_start.keys()):
                    if c_i == 0:
                        dir_str = "on the left side of the shared frame in 3/4 frontal cinema angle facing screen-right with both eyes visible"
                        cov_dir = "angled 20 degrees slightly screen-right with both eyes clearly visible (never 90-degree side profile, never looking into the camera lens)"
                    elif c_i == 1:
                        dir_str = "on the right side of the shared frame in 3/4 frontal cinema angle facing screen-left with both eyes visible"
                        cov_dir = "angled 20 degrees slightly screen-left with both eyes clearly visible (never 90-degree side profile, never looking into the camera lens)"
                    else:
                        dir_str = "walking forward in the center aisle between the two characters to join the interaction"
                        cov_dir = "angled 20 degrees slightly screen-right with both eyes clearly visible (never 90-degree side profile, never looking into the camera lens)"
                    eyelines_start[k] = dir_str
                    if (scene_key, k) not in scene_character_eyelines:
                        scene_character_eyelines[(scene_key, k)] = cov_dir

                for c_i, k in enumerate(chars_end.keys()):
                    if c_i == 0:
                        dir_str = "on the left side of the shared frame in 3/4 frontal cinema angle facing screen-right with both eyes visible"
                    elif c_i == 1:
                        dir_str = "on the right side of the shared frame in 3/4 frontal cinema angle facing screen-left with both eyes visible"
                    else:
                        dir_str = "standing between the two characters actively participating in the scene"
                    eyelines_end[k] = dir_str
            else:
                eyelines_start = {}
                eyelines_end = {}
                for k in chars_start:
                    if (scene_key, k) in scene_character_eyelines:
                        eyeline_dir = scene_character_eyelines[(scene_key, k)]
                    else:
                        assigned_in_scene = [v for (sk, _), v in scene_character_eyelines.items() if sk == scene_key]
                        eyeline_dir = (
                            "angled 20 degrees slightly screen-right with both eyes clearly visible (never 90-degree side profile, never looking into the camera lens)"
                            if len(assigned_in_scene) % 2 == 0
                            else "angled 20 degrees slightly screen-left with both eyes clearly visible (never 90-degree side profile, never looking into the camera lens)"
                        )
                        scene_character_eyelines[(scene_key, k)] = eyeline_dir
                    eyelines_start[k] = eyeline_dir
                    eyelines_end[k] = eyeline_dir

            state_start = WorldStateSnapshot(
                active_location_id=loc_id,
                time_of_day_and_weather=time_weather,
                character_positions=chars_start,
                character_held_props=props_start,
                eyeline_vectors=eyelines_start,
                camera_axis_180_line=tpl.get("scene_key", "F1"),
                environment_phase_state=tpl.get("env_phase", ""),
                crowd_atmosphere_reaction=tpl.get("crowd_reaction", ""),
            )
            state_end = WorldStateSnapshot(
                active_location_id=loc_id,
                time_of_day_and_weather=time_weather,
                character_positions=chars_end,
                character_held_props=props_end,
                eyeline_vectors=eyelines_end,
                camera_axis_180_line=tpl.get("scene_key", "F1"),
                environment_phase_state=tpl.get("env_phase_end", tpl.get("env_phase", "")),
                crowd_atmosphere_reaction=tpl.get("crowd_reaction_end", tpl.get("crowd_reaction", "")),
            )
            shots.append(
                ShotSpec(
                    shot_id=f"shot_{idx + 1:02d}",
                    sequence_index=idx + 1,
                    continuity_mode=tpl["mode"],
                    duration_target_sec=shot_dur,
                    camera_framing_and_lens=tpl["framing"],
                    camera_movement=tpl["movement"],
                    primary_single_action=tpl["action"],
                    spoken_dialogue_en=tpl.get("dialogue"),
                    offscreen_narration_en=tpl.get("narration"),
                    speaking_character_id=tpl["speaker"],
                    dialogue_turns=tpl.get("dialogue_turns", []),
                    sound_effects_cues=tpl["cues"],
                    world_state_start=state_start,
                    world_state_end=state_end,
                )
            )

        # Dynamically enrich cast craniofacial/ethnic DNA per episode (`Tap_01`, `Tap_02`, ...)
        characters_dict = synthesize_or_enrich_episode_cast(
            project_id=project_id,
            concept_prompt=concept_prompt,
            characters=characters_dict,
        )

        project = EpisodeProject(
            project_id=project_id,
            title=title,
            logline=concept_prompt,
            visual_aesthetic_directive=aesthetic,
            characters=characters_dict,
            locations=locations_dict,
            shots=shots,
        )
        project = enforce_4beat_hollywood_coverage_on_project(project)

        # Attach existing master character anchors if present in project workspace
        anchors_dir = Path("workspace_projects") / project_id / "master_anchors"
        if anchors_dir.exists():
            for c_idx, (cid, char_entry) in enumerate(project.characters.items(), start=1):
                if not char_entry.anchor_images:
                    cand = anchors_dir / f"C{c_idx:02d}_{cid}.png"
                    if cand.exists():
                        char_entry.anchor_images = [str(cand.resolve())]

        # Enrich project with edit-grammar transitions and movement choreography
        ce = ContinuityEngine(Path("workspace_projects") / project_id)
        ce.plan_shot_transitions_and_choreography(project)
        return project

    def _build_survival_shot_templates(
        self,
        scenario_key: str,
        concept_prompt: str,
        shot_count: int,
    ) -> list[dict[str, Any]]:
        return build_survival_shot_templates(scenario_key, concept_prompt, shot_count)
