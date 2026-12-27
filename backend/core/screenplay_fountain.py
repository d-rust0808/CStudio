from __future__ import annotations

import json
import math
from pathlib import Path
import re
from typing import Any
import pydantic

from backend.core.continuity_engine import (
    CharacterBibleEntry,
    ContinuityEngine,
    ContinuityMode,
    EnvironmentPlateEntry,
    EpisodeProject,
    ShotSpec,
    WorldStateSnapshot,
)


# ==============================================================================
# 1. HOLLYWOOD SCREENWRITER SKILL RULES (gaojesse999/ai-scripts "No Unfilmables")
# ==============================================================================
# The camera can ONLY capture what can be SEEN (physical movement, posture,
# facial muscles, prop interaction) and HEARD (spoken dialogue, tactile foley).
# Internal thoughts/feelings ("realizing", "thinking about", "feeling afraid")
# cause video diffusion models to render frozen staring faces or random gestures.
_UNFILMABLE_REPLACEMENTS: tuple[tuple[re.Pattern[str], str], ...] = tuple(
    (re.compile(pat, flags=re.IGNORECASE), repl)
    for pat, repl in (
        (r"\brealizing\s+(?:that\s+)?[^,.;]+,\s*", "narrowing his eyes in sharp focus, "),
        (r"\brealizes\s+(?:that\s+)?[^,.;]+", "locks his jaw and focuses intently"),
        (r"\bthinking\s+about\s+[^,.;]+,\s*", "keeping a steady focused gaze, "),
        (r"\bwondering\s+(?:if|whether|how)\s+[^,.;]+,\s*", "scanning the surroundings alertly, "),
        (r"\bfeeling\s+(?:terrified|afraid|panicked|anxious|worried)\b", "breathing rapidly with tense shoulders"),
        (r"\bfeeling\s+(?:relieved|hopeful|confident|determined)\b", "exhaling steadily with a firm nod"),
        (r"\bknowing\s+(?:that\s+)?[^,.;]+,\s*", "moving with deliberate urgency, "),
        (r"\bremembering\s+[^,.;]+,\s*", "holding a steady gaze off-frame, "),
        (r"\bdeciding\s+to\s+", "moving decisively to "),
        (r"\b Internally\s+[^,.;]+,\s*", ""),
    )
)


def enforce_filmable_action_verbs(action_text: str) -> str:
    """
    Applies the `gaojesse999/ai-scripts` (`screenwriter-skill`) Hollywood rule:
    'Action verbs only, zero internal thoughts.' Converts any unfilmable mental/internal
    states into concrete physical actions visible to the camera lens.
    """
    text = (action_text or "").strip()
    if not text:
        return text
    for pat, repl in _UNFILMABLE_REPLACEMENTS:
        text = pat.sub(repl, text)
    text = re.sub(r"\s{2,}", " ", text).strip(" ,")
    if text and text[0].islower():
        text = text[0].upper() + text[1:]
    return text


def infer_emotional_micro_expression_and_vocal_delivery(
    action_text: str,
    dialogue_text: str | None = None,
    scene_key: str = "",
    shot_index: int = 0,
    total_shots: int = 24,
) -> dict[str, str]:
    """
    Veo 3.1 / Omni 1.2 Flash Anatomical Micro-Expression & Vocal Delivery Engine
    (synthesized from `gaojesse999/ai-scripts` + Google Flow Omni 1.2 Flash acting grammar):
    Instead of generic mood words ('sad', 'urgent', 'speaks aloud'), maps each dramatic beat into:
    1. `facial_micro_expression`: `[Initial anatomical state] transitioning into [Secondary emotional state]`
       (eye behavior, pupil/eyelid movement, jaw/lip micro-tremors, breathing).
    2. `vocal_delivery`: Acoustic vocal texture & breath qualifier placed immediately before `"..."`
       so Google Flow's bound Character Voice modulates with authentic human emotion.
    3. `listener_micro_reaction`: Non-verbal acting beat for listening partner(s) in Two-Shots.
    """
    combined = f"{action_text or ''} {dialogue_text or ''} {scene_key or ''}".lower()
    is_silent = not (dialogue_text or "").strip()

    # 1. Shameless Cheating, Gold-Digger Taunt & Cruel Status Smirk (SỐC / Antagonist — evaluated FIRST so antagonists sliding divorce papers smirk coldly!)
    if any(
        k in combined
        for k in (
            "scoffs", "sneer", "smirk", "smugly", "mocking", "pathetic", "worthless", "charity case", "penniless",
            "out of my league", "belongs in my world", "celebrate tonight", "slides a cream leather divorce folder",
            "fifty-thousand-dollar tip", "security, throw", "security, escort", "security, stop", "blocking my",
            "disdain", "haughtily", "castoff", "stalker", "old rag", "back corner", "two hundred", "pocket change",
            "arrogant", "condescending", "dismissive", "beaming with greed",
        )
    ):
        res = {
            "facial_micro_expression": (
                "upper lip curling into a shameless, condescending smirk—one eyebrow arching mockingly as the head tilts "
                "with cruel status arrogance and cold, glittering eyes"
            ),
            "vocal_delivery": "in a biting, mocking, arrogant cadence dripping with shameless contempt",
            "listener_micro_reaction": "jaw clenching sharply as glistening eyes narrow with fierce restraint while keeping lips tightly closed",
            "post_line_beat": "holds a smug, narrow-eyed sneer with a slight mocking lift of the chin and closed lips",
            "keyframe_expression": "sharp condescending smirk with one arched eyebrow, tilted chin, and mocking eyes",
        }
        if is_silent:
            res["vocal_delivery"] = "completely silent with lips closed (zero spoken words)"
        return res

    # 2. Caught-Red-Handed Panic, Ruin & Kneeling Collapse (evaluated BEFORE heartbreak so kneeling ex-husbands sound panicked, not noble!)
    if any(
        k in combined
        for k in (
            "impossible!", "wait—no", "you're the chairman", "doctor vance?!", "ruined", "bankrupt", "evaporates",
            "kneels", "sinks onto his knees", "pleads in a broken", "please don't", "have mercy", "ash-pale",
            "stammers", "trembling in terror", "federal compliance", "where did you get my", "stole four million",
            "forgive me—tell victor", "tear up the divorce",
        )
    ):
        res = {
            "facial_micro_expression": (
                "eyes flying wide in sheer terror as blood drains from the face—rapid panicked blinking, "
                "throat swallowing convulsively, and lower jaw trembling in stunned dread"
            ),
            "vocal_delivery": "in a breathless, stammering, panicked voice cracking with disbelief and dread",
            "listener_micro_reaction": "watching the collapse with an ice-cold, unblinking sovereign gaze and closed lips",
            "post_line_beat": "presses trembling lips shut in pale, wide-eyed panic with rapid shallow chest breathing",
            "keyframe_expression": "visibly shaken expression with wide panicked eyes, pale tense features, and stunned dread",
        }
        if is_silent:
            res["vocal_delivery"] = "completely silent with lips closed (zero spoken words)"
        return res

    # 2B. Dry-Eyed Sovereign Composure & Quiet Aristocratic Power (evaluated BEFORE Heartbreak/Tears so composed heroines NEVER cry by accident!)
    if any(
        k in combined
        for k in (
            "dry-eyed", "gladly, julian", "gladly", "sovereign poise", "sovereign grace", "sovereign steel",
            "sovereign angle", "without looking back in shame", "step aside", "cleared my calendar",
            "annulment waiver", "terminate the free", "replaceable draftsman", "real sovereign gold never chips",
            "never chips", "serene authority", "unbothered",
        )
    ):
        res = {
            "facial_micro_expression": (
                "calm, dry-eyed sovereign gaze with relaxed brows and an unshakeable, razor-subtle knowing half-smile—"
                "strictly zero tears, zero crying, and zero sad brow furrowing, radiating quiet aristocratic composure"
            ),
            "vocal_delivery": "in a calm, crystal-clear, unhurried voice of effortless sovereign composure",
            "listener_micro_reaction": "stiffening in startled silence with narrowed eyes and tightly closed lips",
            "post_line_beat": "holds a serene, dry-eyed, unshakeable gaze with lips gently closed in total poise",
            "keyframe_expression": "calm dry-eyed aristocratic poise with relaxed brows, clear steady eyes, and a subtle composed expression (zero tears)",
        }
        if is_silent:
            res["vocal_delivery"] = "completely silent with lips closed (zero spoken words)"
        return res

    # 3. Visceral Heartbreak, Betrayal & Held-Back Tears Turning to Steel (SẾN / Betrayed Heroine)
    if any(
        k in combined
        for k in (
            "glistening eyes", "unshed", "crying", "broke my heart", "stood behind you", "bring your mistress",
            "threw me out", "gave up everything", "pregnant", "wedding band", "pawned", "humiliated",
            "invisible", "never loved", "one-dollar annual license", "died on those marble steps",
            "never once saw me", "shivering slightly",
        )
    ):
        res = {
            "facial_micro_expression": (
                "glistening eyes brimming with unshed tears as inner brows draw upward in raw heartbreak—"
                "chin quivering briefly before hardening into fierce, icy dignity with a sharp steadying breath"
            ),
            "vocal_delivery": "in a quiet, trembling voice thick with raw heartbreak that hardens into steel",
            "listener_micro_reaction": "stiffening visibly with widened eyes and a tense swallow while keeping lips tightly closed",
            "post_line_beat": "presses lips closed with glistening, unblinking eyes burning with quiet resolve and a deep chest breath",
            "keyframe_expression": "visibly emotional expression with glistening tear-rimmed eyes, drawn inner brows, and trembling dignity",
        }
        if is_silent:
            res["vocal_delivery"] = "completely silent with lips closed (zero spoken words)"
        return res

    # 4. Ice-Cold Billionaire / Sovereign Judgment & Quiet Menace
    if any(
        k in combined
        for k in (
            "effective immediately", "terminated", "revoke", "chairman", "majority", "my company", "touch her again",
            "apologize to her", "on your knees", "audit", "in your words", "i was the man", "every cent", "boardroom",
            "security, escort", "blacklisted", "charter",
        )
    ):
        res = {
            "facial_micro_expression": (
                "razor-sharp unblinking gaze locking onto the target—jaw muscle flexing once before settling into "
                "devastating, ice-cold sovereign authority as the head leans half an inch forward"
            ),
            "vocal_delivery": "in an ice-cold, velvety, commanding voice where every syllable lands like a gavel",
            "listener_micro_reaction": "recoiling half a step with wide, fearful eyes and tightly closed lips",
            "post_line_beat": "locks a cold, piercing, unshakeable gaze with lips firmly closed in total command",
            "keyframe_expression": "commanding sovereign expression with razor-sharp narrowed eyes and set jaw",
        }
        if is_silent:
            res["vocal_delivery"] = "completely silent with lips closed (zero spoken words)"
        return res

    # 5. Protective Alpha Rescue & Magnetic Romantic Chemistry (SEXY PG-13)
    if any(
        k in combined
        for k in (
            "umbrella", "coat over her shoulders", "by the waist", "rolls-royce", "limousine", "sedan", "you're safe",
            "come with me", "never let anyone hurt", "chin up", "whisper", "close to", "my wife", "my fiancée",
            "take my hand", "let me carry", "warmth",
        )
    ):
        res = {
            "facial_micro_expression": (
                "intense dark eyes softening into fiercely protective warmth—brows relaxing as a subtle, magnetic "
                "half-smile touches the corner of the mouth while leaning protectively closer"
            ),
            "vocal_delivery": "in a low, warm, resonant voice charged with protective intimacy",
            "listener_micro_reaction": "breath catching visibly as eyes widen with stunned emotion and softened brows, lips gently closed",
            "post_line_beat": "holds an intimate, protective gaze with softened eyes and a warm, reassuring presence",
            "keyframe_expression": "intense protective warmth in the eyes with a subtle magnetic expression",
        }
        if is_silent:
            res["vocal_delivery"] = "completely silent with lips closed (zero spoken words)"
        return res

    # 6. Fierce Moral Defiance & Heroine Counter-Strike
    if any(
        k in combined
        for k in (
            "i built", "my patent", "my signature", "keep your", "never beg", "watch what happens", "regret this",
            "took back", "done pretending", "truth", "hidden note", "do not sign", "don't sign", "flagged",
        )
    ):
        res = {
            "facial_micro_expression": (
                "brows knitting with fierce moral fire as the chin lifts—eyes flashing with fearless clarity and "
                "earned vindication, every facial muscle alive with conviction"
            ),
            "vocal_delivery": "in a clear, electrifying, fearless voice ringing with quiet power",
            "listener_micro_reaction": "blinking rapidly in startled shock with parted brows and closed lips",
            "post_line_beat": "lifts chin slightly with blazing, fearless eyes and a resolute closed-mouth expression",
            "keyframe_expression": "fierce resolute expression with lifted chin, intense focused brows, and blazing eyes",
        }
        if is_silent:
            res["vocal_delivery"] = "completely silent with lips closed (zero spoken words)"
        return res

    if is_silent:
        return {
            "facial_micro_expression": (
                "eyes alive with shifting emotional subtext, brows tightening subtly before a slow expressive blink and visible chest breath with lips closed"
            ),
            "vocal_delivery": "completely silent with lips closed (zero spoken words)",
            "listener_micro_reaction": "reacting visibly through expressive eyes and subtle head tilt with lips closed",
            "post_line_beat": "holds an expressive emotional gaze with natural breathing",
            "keyframe_expression": "expressive dramatic tension in the eyes and brows with lips closed",
        }

    if any(k in combined for k in ("rescue cutter", "rescue launch", "rescue ship", "carpathia", "everyone goes home", "horizon!")):
        return {
            "facial_micro_expression": (
                "expression transitions from weathered exhaustion into stunned, emotional disbelief—"
                "eyes glistening with unshed tears of relief, lower lip trembling slightly before lifting into a breathless smile"
            ),
            "vocal_delivery": "in a breathless, trembling voice cracking with overwhelming relief",
            "listener_micro_reaction": "eyes widening as the jaw softens, exhaling a deep, shaky breath of relief",
        }
    if any(k in combined for k in ("you are chairman arthur vance", "humiliated you", "forgive me", "forgive my arrogance", "remorse", "humbled", "ashamed", "never your worth")):
        return {
            "facial_micro_expression": (
                "eyes widening in stunned realization before softening into raw vulnerability—"
                "eyelids fluttering downward in quiet humility, swallowing hard as the head bows deeply in contrition"
            ),
            "vocal_delivery": "in a quiet, fragile, humbled voice heavy with remorse and stunned awe",
            "listener_micro_reaction": "maintaining a warm, compassionate gaze with a gentle, forgiving nod",
        }
    if any(k in combined for k in ("scoffs", "disdain", "blocking my", "frayed tweed", "worn-out tweed", "haughtily", "hospital clerk", "hundred-million-dollar contract", "wings stripped")):
        return {
            "facial_micro_expression": (
                "chin tilts upward with a cold, dismissive sneer—brows drawing together as the eyes narrow in sharp status disdain with a visible throbbing pulse along the right neck vein"
            ),
            "vocal_delivery": "in a sharp, clipped, condescending cadence dripping with entitlement",
            "listener_micro_reaction": "holding a steady, unblinking gaze with a subtle tightening of the jaw and calm composure",
        }
    if any(k in combined for k in ("cell b-", "iron cell bars", "night patrol", "plaster dummy", "10:00 pm", "star pattern")):
        return {
            "facial_micro_expression": (
                "eyes darting alertly across the shadows with pupils dilated, jaw clenched tight, breathing controlled and silent"
            ),
            "vocal_delivery": "in a tense, hushed undertone barely above a breath",
            "listener_micro_reaction": "leaning in slightly with an alert, unblinking gaze",
        }
    if any(k in combined for k in ("drains two liters", "tropical sun", "save every drop", "parched")):
        return {
            "facial_micro_expression": (
                "sun-weathered brow furrowed under a sheen of sweat, parched lips parting to draw a slow steadying breath, swallowing visibly"
            ),
            "vocal_delivery": "in a hoarse, sun-parched voice heavy with physical fatigue",
            "listener_micro_reaction": "listening intently with a slow, serious nod",
        }
    if any(k in combined for k in ("cannot breathe", "chest is crushing", "get a doctor", "gasping for breath", "acute distress")):
        return {
            "facial_micro_expression": (
                "eyes wide with sudden respiratory terror, skin pale and glistening with cold sweat, jaw straining as the chest heaves for air"
            ),
            "vocal_delivery": "in a choked, gasping, panicked wheeze",
            "listener_micro_reaction": "leaning in with urgent alarm, hands steadying the patient's shoulders",
        }
    if any(k in combined for k in ("lung is collapsing", "beg doctor vance", "releasing the chest pressure", "trapped air is crushing")):
        return {
            "facial_micro_expression": (
                "brows locked in intense life-or-death clinical focus, eyes tracking vital signs without blinking, jaw set with surgical command"
            ),
            "vocal_delivery": "in a crisp, commanding, high-urgency medical cadence",
            "listener_micro_reaction": "nodding sharply in coordinated medical focus while bracing the patient",
        }
    if any(k in combined for k in ("expanding again", "ninety-seven percent", "saved his life", "restored lung sounds")):
        return {
            "facial_micro_expression": (
                "tense brow melting into astonished, joyful relief—eyes brightening as a grateful smile breaks across the face"
            ),
            "vocal_delivery": "in an exhaled, awe-struck voice brimming with relief",
            "listener_micro_reaction": "exhaling a long, quiet breath of surgical satisfaction with a gentle nod",
        }
    if any(k in combined for k in ("so sorry, doctor", "apologizes earnestly", "forced us to yield", "sits on the airline board")):
        return {
            "facial_micro_expression": (
                "brows drawing together in sincere professional regret, eyes softening with apologetic empathy and deep respect"
            ),
            "vocal_delivery": "in a soft, apologetic, deeply respectful tone",
            "listener_micro_reaction": "offering a gentle, reassuring smile and a calm, understanding nod",
        }
    if any(k in combined for k in ("neck vein is severely distended", "gladly sit in coach", "keep the medical kit ready", "heading into chest failure")):
        return {
            "facial_micro_expression": (
                "expression remains unshaken and clinically observant—calm eyes narrowing slightly in diagnostic focus before settling into composed dignity"
            ),
            "vocal_delivery": "in a calm, measured, authoritative surgeon's baritone",
            "listener_micro_reaction": "listening with wide-eyed gravity and a slow, attentive nod",
        }
    if any(k in combined for k in ("valve reconstruction succeeded", "speaks warmly", "exact same flight to london", "surgical symposium")):
        return {
            "facial_micro_expression": (
                "weathered eyes crinkling with warm post-surgical relief and collegial pride, shoulders relaxing with a gentle, reassuring smile"
            ),
            "vocal_delivery": "in a warm, resonant, composed baritone",
            "listener_micro_reaction": "smiling with earnest admiration and a respectful, affirmative nod",
        }
    if any(k in combined for k in ("orange flame", "ember", "bow-drill", "rolling boil", "drip clean", "condensation")):
        return {
            "facial_micro_expression": (
                "expression shifts from intense, unblinking concentration to gritty satisfaction—brows relaxing as warm light reflects in the eyes"
            ),
            "vocal_delivery": "in a low, focused, gritty cadence",
            "listener_micro_reaction": "watching the physical task closely, eyes tracking the movement with quiet intensity",
        }
    if any(k in combined for k in ("honeybees", "basalt ravine", "fresh rainwater", "solar still", "three-foot pit")):
        return {
            "facial_micro_expression": (
                "eyes scanning the terrain with keen analytical focus, brow lifting slightly with resourceful discovery before settling into purposeful resolve"
            ),
            "vocal_delivery": "in a clear, measured, resourceful tone",
            "listener_micro_reaction": "following the gesture with an attentive, calculating gaze and a supportive nod",
        }
    if any(k in combined for k in ("distress triangle", "three timber pyres", "white smoke", "headland", "rule of three")):
        return {
            "facial_micro_expression": (
                "windswept brow furrowed in high-stakes determination, eyes scanning the open horizon with fierce hope"
            ),
            "vocal_delivery": "in a commanding, resonant voice projecting over the cliff wind",
            "listener_micro_reaction": "squinting toward the horizon with a resolute, determined nod",
        }
    if any(k in combined for k in ("bamboo platform", "palm fronds", "shingles", "monsoon rain", "a-frame")):
        return {
            "facial_micro_expression": (
                "jaw set with steady craftsmanship, eyes narrowing to check the structural alignment before exhaling a satisfied breath"
            ),
            "vocal_delivery": "in a grounded, instructive, steady voice",
            "listener_micro_reaction": "bracing the structure steadily while nodding in coordinated rhythm",
        }
    if any(k in combined for k in ("reef fish", "v-shaped weir", "parrotfish", "tidal", "lagoon")):
        return {
            "facial_micro_expression": (
                "eyes narrowing against the bright water glare with patient tactical focus, corners of the mouth lifting in quiet confidence"
            ),
            "vocal_delivery": "in a calm, tactical, assured cadence",
            "listener_micro_reaction": "watching the tidal channel intently with a poised, ready stance",
        }
    if any(k in combined for k in ("do not eat", "not safe", "don't sign", "do not sign", "please read", "whisper", "secret note", "flagged")):
        return {
            "facial_micro_expression": (
                "eyes darting briefly with quiet moral urgency before locking gaze steadily, brows knit in protective concern"
            ),
            "vocal_delivery": "in a hushed, urgent, clear low voice",
            "listener_micro_reaction": "stiffening slightly in silent realization with lips closed",
        }
    if any(k in combined for k in ("lost my job", "pay rent", "two months", "eviction", "twenty miles", "tired", "would have known")):
        return {
            "facial_micro_expression": (
                "eyes carrying honest working-class exhaustion and quiet unyielding dignity, a faint dry exhale before steadying the chin"
            ),
            "vocal_delivery": "in a candid, unsentimental, quietly emotional American voice",
            "listener_micro_reaction": "listening with deep, quiet empathy and lips gently closed",
        }
    if any(k in combined for k in ("back corner", "quite full", "holdup", "charity", "shelter", "my restaurant", "my building", "security")):
        return {
            "facial_micro_expression": (
                "chin tilted slightly with cold bureaucratic arrogance and tightened jaw, eyes narrowing dismissively"
            ),
            "vocal_delivery": "in a clipped, curt, patronizing tone",
            "listener_micro_reaction": "absorbing the slight with calm, unblinking restraint and closed lips",
        }
    if any(k in combined for k in ("i was the man", "terminated", "eleven months", "audit", "in your words", "effective right now")):
        return {
            "facial_micro_expression": (
                "unshakeable quiet authority, steady unblinking gaze, zero theatrics as every word lands with measured gravity"
            ),
            "vocal_delivery": "in a calm, quiet, devastatingly measured baritone",
            "listener_micro_reaction": "freezing in stunned silence as color drains from the expression",
        }
    if any(k in combined for k in ("smell like", "sweetheart", "your father", "proud of you", "finally full", "welcome", "thank you")):
        return {
            "facial_micro_expression": (
                "eyes softening with genuine human warmth, corners of the mouth lifting in a subtle, earned smile"
            ),
            "vocal_delivery": "in a warm, natural, conversational tone",
            "listener_micro_reaction": "returning a quiet, appreciative nod with a soft closed-mouth smile",
        }
    if any(k in combined for k in ("sank at dawn", "freezing water", "death sentence", "gave way", "falling coconut")):
        return {
            "facial_micro_expression": (
                "eyes wide with adrenaline and sharp focus, a quick intake of breath, jaw set firmly as muscles tense for immediate action"
            ),
            "vocal_delivery": "in a tight, urgent, breathless rasp",
            "listener_micro_reaction": "tensing the shoulders with an alert, focused gaze",
        }
    # Dynamic beat-varied expressive fallback (NEVER robotic deadpan!)
    beat_mod = int(shot_index) % 4
    if "?" in (dialogue_text or ""):
        return {
            "facial_micro_expression": (
                "brows lifting in probing emotional intensity as the head leans slightly forward, eyes searching the partner's face before narrowing for the truth"
            ),
            "vocal_delivery": "in a pointed, emotionally charged, probing American cadence",
            "listener_micro_reaction": "tensing visibly around the eyes with a subtle shift of weight and closed lips",
            "post_line_beat": "holds an expectant, searching gaze with raised brows and natural breathing",
            "keyframe_expression": "searching, emotionally engaged expression with lifted brows and intense eye contact",
        }
    if "!" in (dialogue_text or "") or "—" in (dialogue_text or ""):
        return {
            "facial_micro_expression": (
                "eyes flashing with urgent dramatic intensity, brows drawing together with animated cheek and jaw tension as the shoulders lean into the moment"
            ),
            "vocal_delivery": "in a vivid, emotionally urgent, dynamic cadence with crisp emphasis",
            "listener_micro_reaction": "eyes widening slightly in visible emotional reaction while keeping lips closed",
            "post_line_beat": "presses lips closed while holding an intense, emotionally charged gaze",
            "keyframe_expression": "high-stakes dramatic intensity in the brows and eyes",
        }
    if beat_mod in (0, 2):
        return {
            "facial_micro_expression": (
                "expressive brows shifting with living subtext, eyes glistening with authentic human feeling as a subtle micro-nod punctuates the thought"
            ),
            "vocal_delivery": "in an expressive, emotionally resonant, lived-in American voice",
            "listener_micro_reaction": "reacting with expressive eye micro-movements and a subtle head tilt while keeping lips closed",
            "post_line_beat": "presses lips gently closed while eyes remain vividly expressive with lingering emotion",
            "keyframe_expression": "warmly expressive, emotionally alive eyes and natural brow tension",
        }
    return {
        "facial_micro_expression": (
            "eyes narrowing slightly with sharp emotional candor before softening at the temples, subtle head tilt and visible breath giving life to every word"
        ),
        "vocal_delivery": "in a candid, emotionally textured, deeply human cadence",
        "listener_micro_reaction": "absorbing every word with visible brow and eye micro-reactions and closed lips",
        "post_line_beat": "presses lips closed with a lingering, emotionally expressive gaze and natural chest breath",
        "keyframe_expression": "vividly engaged human expression with active eyes and subtle brow focus",
    }


# ==============================================================================
# 2. FLOWKIT ENTITY REGISTRY & ROOT/CONTINUATION SCENE GRAPH (crisng95/flowkit)
# ==============================================================================
class FlowKitEntity(pydantic.BaseModel):
    """Fixed-once entity declaration (Character, Location, or Signature Prop) for FlowKit consistency."""

    entity_id: str
    entity_type: str  # "character" | "location" | "prop"
    name: str
    visual_descriptor: str
    locked_attributes: dict[str, Any] = pydantic.Field(default_factory=dict)


class FlowKitSceneNode(pydantic.BaseModel):
    """
    FlowKit Scene Node representing either a `ROOT_SCENE` (F1 Master Scene + Character Anchor)
    or a `CONTINUATION_SCENE` (F2+ inheriting environment/lighting/frame from its Root or previous shot).
    """

    shot_id: str
    sequence_index: int
    scene_group_id: str
    node_kind: str  # "ROOT_SCENE" | "CONTINUATION_SCENE" | "FRAME_BRIDGE_CONTINUATION"
    parent_shot_id: str | None = None
    inherit_environment_from_shot_id: str | None = None
    extract_last_frame_from_shot_id: str | None = None
    duration_sec: int = 8
    duration_band: str = "BAND_2_STANDARD_BEAT_7_9S"
    transition_in: str = "CUT"
    location_entity_id: str
    character_entity_ids: list[str] = pydantic.Field(default_factory=list)
    prop_entity_ids: list[str] = pydantic.Field(default_factory=list)
    speaking_character_id: str | None = None
    voice_name: str = ""
    fountain_slugline: str = ""
    filmable_action: str = ""
    facial_micro_expression: str = ""
    vocal_delivery: str = ""
    spoken_dialogue: str = ""
    dialogue_turns: list[dict[str, str]] = pydantic.Field(default_factory=list)
    omni12_prompt: str = ""


class FlowKitProductionPack(pydantic.BaseModel):
    """Complete structured production pack combining ScriptHis + ScriptBreak + FlowKit."""

    project_id: str
    title: str
    logline: str
    video_model: str = "Omni 1.2 Flash"
    image_model: str = "Nano Banana Pro / Nano Banana 2.1"
    estimated_fountain_pages: float = 3.0
    total_planned_duration_sec: float = 180.0
    duration_band_summary: dict[str, int] = pydantic.Field(default_factory=dict)
    entities: dict[str, FlowKitEntity] = pydantic.Field(default_factory=dict)
    scene_graph: list[FlowKitSceneNode] = pydantic.Field(default_factory=list)


# ==============================================================================
# 3. SCRIPTHIS / LAIRES .FOUNTAIN COMPILER & SCRIPTBREAK PARSER
# ==============================================================================
def classify_duration_band_name(dur_sec: int | float) -> str:
    d = int(round(float(dur_sec or 8.0)))
    if d <= 6:
        return "BAND_1_RAPID_ACTION_4_6S"
    if d <= 9:
        return "BAND_2_STANDARD_BEAT_7_9S"
    if d <= 12:
        return "BAND_3_EXTENDED_SCENE_10_12S"
    return "BAND_4_HERO_LONG_TAKE_13_15S"


def _infer_int_ext_prefix(loc: EnvironmentPlateEntry | None, action_text: str) -> str:
    combined = f"{loc.name if loc else ''} {loc.architectural_layout if loc else ''} {action_text}".lower()
    if any(
        k in combined
        for k in (
            "beach",
            "island",
            "shore",
            "ocean",
            "reef",
            "cliff",
            "headland",
            "lagoon",
            "grove",
            "ravine",
            "rooftop",
            "roof",
            "exterior",
            "boat deck",
            "yard",
            "harbor",
            "ridge",
            "hearth",
            "fire pit",
            "camp",
            "clearing",
            "canopy",
            "pyre",
            "pit",
            "tripod",
            "street",
            "colonnade",
            "tarmac",
        )
    ):
        return "EXT."
    return "INT."


def export_project_to_fountain(project: EpisodeProject, output_path: Path | None = None) -> str:
    """
    Exports an `EpisodeProject` into an industry-standard `.fountain` screenplay
    (`abengkris/scripthis` + `justingibbs/laires` + `gaojesse999/ai-scripts` format)
    complete with Character Grounding Bible notes, FlowKit Root/Continuation metadata,
    4-Band `Omni 1.2 Flash` duration tags (`3s..15s`), filmable action blocks, parentheticals,
    and edit-grammar transitions (`> DISSOLVE TO:`, `> J-CUT TO:`, `> L-CUT TO:`, `> MATCH CUT TO:`).
    """
    total_dur = sum(float(s.duration_target_sec or 8.0) for s in project.shots)
    est_pages = round(total_dur / 60.0, 2)

    lines: list[str] = [
        f"Title: {project.title}",
        "Credit: Written & Directed by",
        "Author: CStudio Autonomous AI Film Director (ScriptHis + FlowKit Engine)",
        "Format: Fountain Screenplay + FlowKit Omni 1.2 Flash Production Spec",
        f"Estimated Runtime: {total_dur:.0f} sec (~{est_pages:.1f} Fountain pages @ 1 page = 60s)",
        "",
        "/* ==========================================================================",
        "   CHARACTER GROUNDING BIBLE (abengkris/scripthis Lock)",
        "   ========================================================================== */",
    ]

    for cid, ch in project.characters.items():
        props_str = ", ".join(ch.signature_props) if ch.signature_props else "none"
        lines.append(
            f"[[CHARACTER_BIBLE: id={cid} | name={ch.name} | age={ch.age_appearance} | "
            f"wardrobe={ch.locked_wardrobe} | props={props_str} | voice={ch.voice_timbre_prompt}]]"
        )
    lines.append("")
    lines.append("FADE IN:")
    lines.append("")

    ce = ContinuityEngine(output_path.parent if output_path else Path("."))
    current_scene_key = ""
    root_shot_for_scene: dict[str, str] = {}

    for idx, shot in enumerate(project.shots):
        sk = shot.world_state_start.camera_axis_180_line or f"SCENE_{shot.sequence_index:02d}"
        loc_id = shot.world_state_start.active_location_id
        loc = project.locations.get(loc_id)
        dur_int = max(3, min(15, int(round(float(shot.duration_target_sec or 8.0)))))
        band_name = classify_duration_band_name(dur_int)

        is_root = sk != current_scene_key
        if is_root:
            current_scene_key = sk
            root_shot_for_scene[sk] = shot.shot_id
            prefix = _infer_int_ext_prefix(loc, shot.primary_single_action)
            loc_heading = (loc.name if loc else sk).upper()
            lines.append(f"{prefix} {loc_heading} #{sk}#")
            lines.append("")
            if loc:
                lines.append(
                    f"[[LOCATION_ENTITY: id={loc.location_id} | layout={loc.architectural_layout} | lighting={loc.lighting_key_and_color_temp}]]"
                )
                lines.append("")

        node_kind = (
            "ROOT_SCENE"
            if is_root
            else (
                "FRAME_BRIDGE_CONTINUATION"
                if shot.continuity_mode == ContinuityMode.CONTINUOUS_ACTION_BRIDGE
                else "CONTINUATION_SCENE"
            )
        )
        parent_ref = None if is_root else root_shot_for_scene.get(sk)
        lines.append(
            f"[[SHOT_SPEC: id={shot.shot_id} | kind={node_kind} | root_anchor={parent_ref or shot.shot_id} | "
            f"duration={dur_int}s | band={band_name} | lens={shot.camera_framing_and_lens} | move={shot.camera_movement}]]"
        )

        clean_action = enforce_filmable_action_verbs(shot.primary_single_action)
        choreo = enforce_filmable_action_verbs(shot.movement_choreography or "")
        action_block = f"[{dur_int}s — {shot.camera_framing_and_lens}; {shot.camera_movement}] {clean_action}."
        if choreo and choreo.lower() not in clean_action.lower():
            action_block += f" {choreo}."
        lines.append(action_block)
        lines.append("")

        spoken = (shot.spoken_dialogue_en or "").strip().strip('"')
        narration = (shot.offscreen_narration_en or "").strip().strip('"')
        sp_char = project.characters.get(shot.speaking_character_id or "")
        sp_cue = (sp_char.name if sp_char else (shot.speaking_character_id or "NARRATOR")).upper()

        if getattr(shot, "dialogue_turns", None) and len(shot.dialogue_turns) >= 2:
            for t_idx, turn in enumerate(shot.dialogue_turns):
                t_cid = turn.get("character_id", "") or shot.speaking_character_id or ""
                t_line = (turn.get("line") or "").strip().strip('"')
                if not t_line:
                    continue
                t_char = project.characters.get(t_cid)
                t_cue = (t_char.name if t_char else (t_cid or "NARRATOR")).upper()
                t_emo = infer_emotional_micro_expression_and_vocal_delivery(
                    action_text=shot.primary_single_action if t_idx == 0 else t_line,
                    dialogue_text=t_line,
                    scene_key=sk if t_idx == 0 else "",
                    shot_index=idx + t_idx,
                    total_shots=len(project.shots),
                )
                eyeline = shot.world_state_start.eyeline_vectors.get(t_cid, "")
                eyeline_tag = ""
                if "screen-right" in eyeline.lower():
                    eyeline_tag = ", 3/4 profile facing screen-right"
                elif "screen-left" in eyeline.lower():
                    eyeline_tag = ", 3/4 reverse profile facing screen-left"
                short_parenthetical = f"{t_emo['vocal_delivery']}{eyeline_tag}; {t_emo['facial_micro_expression']}"
                lines.append(f"@{t_cue}")
                lines.append(f"({short_parenthetical})")
                lines.append(t_line)
                lines.append("")
        elif spoken:
            emo = infer_emotional_micro_expression_and_vocal_delivery(
                action_text=shot.primary_single_action,
                dialogue_text=spoken,
                scene_key=sk,
                shot_index=idx,
                total_shots=len(project.shots),
            )
            eyeline = shot.world_state_start.eyeline_vectors.get(shot.speaking_character_id or "", "")
            eyeline_tag = ""
            if "screen-right" in eyeline.lower():
                eyeline_tag = ", 3/4 profile facing screen-right"
            elif "screen-left" in eyeline.lower():
                eyeline_tag = ", 3/4 reverse profile facing screen-left"
            short_parenthetical = f"{emo['vocal_delivery']}{eyeline_tag}; {emo['facial_micro_expression']}"
            lines.append(f"@{sp_cue}")
            lines.append(f"({short_parenthetical})")
            lines.append(spoken)
            lines.append("")
        elif narration:
            lines.append(f"@{sp_cue} (V.O.)")
            lines.append("(off-screen narrator voice-over; on-screen mouths closed)")
            lines.append(narration)
            lines.append("")

        # Transition to next shot
        if idx < len(project.shots) - 1:
            next_shot = project.shots[idx + 1]
            t_in = (next_shot.transition_in or "CUT").strip().upper()
            if t_in == "DISSOLVE":
                lines.append("> DISSOLVE TO:")
            elif t_in == "J_CUT":
                lines.append("> J-CUT TO:")
            elif t_in == "L_CUT":
                lines.append("> L-CUT TO:")
            elif t_in == "MATCH_CUT":
                lines.append("> MATCH CUT TO:")
            else:
                lines.append("> CUT TO:")
            lines.append("")

    lines.append("> FADE OUT.")
    fountain_doc = "\n".join(lines).strip() + "\n"
    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(fountain_doc, encoding="utf-8")
    return fountain_doc


def build_flowkit_production_pack(
    project: EpisodeProject,
    output_json_path: Path | None = None,
) -> FlowKitProductionPack:
    """
    Compiles an `EpisodeProject` into a `FlowKitProductionPack` (`crisng95/flowkit` + `scriptbreak` +
    `zysilm-ai/gemini-video-producer-skill` architecture):
    1. Declares all fixed Entities once (`characters`, `locations`, `props`).
    2. Builds the `ROOT_SCENE` -> `CONTINUATION_SCENE` / `FRAME_BRIDGE_CONTINUATION` dependency graph
       so continuation shots deterministically inherit their Root Scene's master frame UUID (`F1`) or extract
       the terminal frame of Shot `N-1` (`extract_last_frame_from_shot_id`).
    3. Computes the 4-band duration distribution (`4s–6s`, `7s–9s`, `10s–12s`, `13s–15s`) and `Omni 1.2 Flash` prompts.
    """
    # Only run transition planning if shots do not already have transitions planned
    if project.shots and not getattr(project.shots[0], "transition_type", None):
        ce = ContinuityEngine(output_json_path.parent if output_json_path else Path("."))
        ce.plan_shot_transitions_and_choreography(project)

    entities: dict[str, FlowKitEntity] = {}
    for cid, ch in project.characters.items():
        entities[f"char:{cid}"] = FlowKitEntity(
            entity_id=f"char:{cid}",
            entity_type="character",
            name=ch.name,
            visual_descriptor=f"{ch.age_appearance}, {ch.facial_structure}, wearing {ch.locked_wardrobe}",
            locked_attributes={
                "wardrobe": ch.locked_wardrobe,
                "voice_timbre": ch.voice_timbre_prompt,
                "signature_props": list(ch.signature_props),
                "anchor_images": list(ch.anchor_images),
            },
        )
        for p_idx, prop_name in enumerate(ch.signature_props):
            pid = f"prop:{cid}_{p_idx + 1}"
            entities[pid] = FlowKitEntity(
                entity_id=pid,
                entity_type="prop",
                name=prop_name,
                visual_descriptor=prop_name,
                locked_attributes={"owner_character_id": cid},
            )

    for lid, loc in project.locations.items():
        entities[f"loc:{lid}"] = FlowKitEntity(
            entity_id=f"loc:{lid}",
            entity_type="location",
            name=loc.name,
            visual_descriptor=f"{loc.architectural_layout}. Lighting: {loc.lighting_key_and_color_temp}",
            locked_attributes={
                "spatial_topology": loc.spatial_topology,
                "ambient_crowd": loc.ambient_crowd_population,
                "persistent_objects": list(loc.persistent_objects),
            },
        )

    band_summary: dict[str, int] = {
        "BAND_1_RAPID_ACTION_4_6S": 0,
        "BAND_2_STANDARD_BEAT_7_9S": 0,
        "BAND_3_EXTENDED_SCENE_10_12S": 0,
        "BAND_4_HERO_LONG_TAKE_13_15S": 0,
    }
    scene_nodes: list[FlowKitSceneNode] = []
    root_shot_by_scene: dict[str, str] = {}
    prev_shot_id: str | None = None

    for shot in project.shots:
        shot.primary_single_action = enforce_filmable_action_verbs(shot.primary_single_action)
        if shot.movement_choreography:
            shot.movement_choreography = enforce_filmable_action_verbs(shot.movement_choreography)

        sk = shot.world_state_start.camera_axis_180_line or f"SCENE_{shot.sequence_index:02d}"
        loc_id = shot.world_state_start.active_location_id
        loc = project.locations.get(loc_id)
        is_root = sk not in root_shot_by_scene
        if is_root:
            root_shot_by_scene[sk] = shot.shot_id

        if is_root:
            node_kind = "ROOT_SCENE"
            inherit_env = None
            extract_frame_from = None
        elif shot.continuity_mode == ContinuityMode.CONTINUOUS_ACTION_BRIDGE and prev_shot_id:
            node_kind = "FRAME_BRIDGE_CONTINUATION"
            inherit_env = root_shot_by_scene[sk]
            extract_frame_from = prev_shot_id
        else:
            node_kind = "CONTINUATION_SCENE"
            inherit_env = root_shot_by_scene[sk]
            extract_frame_from = None

        dur_int = max(3, min(15, int(round(float(shot.duration_target_sec or 8.0)))))
        band_name = classify_duration_band_name(dur_int)
        band_summary[band_name] = band_summary.get(band_name, 0) + 1

        char_eids = [f"char:{c}" for c in shot.world_state_start.character_positions.keys() if f"char:{c}" in entities]
        prop_eids: list[str] = []
        for c_key, held in shot.world_state_start.character_held_props.items():
            if held and held not in ("empty hands", "grounded natural posture"):
                prop_eids.append(f"prop:{c_key}:{held}")

        sp_char = project.characters.get(shot.speaking_character_id or "")
        v_name = "Alnilam"
        if sp_char:
            for cand_v in ("Charon", "Algenib", "Iapetus", "Fenrir", "Erinome", "Alnilam"):
                if cand_v in (sp_char.voice_timbre_prompt or ""):
                    v_name = cand_v
                    break

        prefix = _infer_int_ext_prefix(loc, shot.primary_single_action)
        slugline = f"{prefix} {(loc.name if loc else sk).upper()} #{sk}#"
        emo_meta = infer_emotional_micro_expression_and_vocal_delivery(
            action_text=shot.primary_single_action,
            dialogue_text=(shot.spoken_dialogue_en or shot.offscreen_narration_en or ""),
            scene_key=sk,
            shot_index=shot.sequence_index - 1,
            total_shots=len(project.shots),
        )
        omni_prompt = ce.build_veo_continuity_prompt(project, shot)

        scene_nodes.append(
            FlowKitSceneNode(
                shot_id=shot.shot_id,
                sequence_index=shot.sequence_index,
                scene_group_id=sk,
                node_kind=node_kind,
                parent_shot_id=prev_shot_id if not is_root else None,
                inherit_environment_from_shot_id=inherit_env,
                extract_last_frame_from_shot_id=extract_frame_from,
                duration_sec=dur_int,
                duration_band=band_name,
                transition_in=(shot.transition_in or "CUT").strip().upper(),
                location_entity_id=f"loc:{loc_id}",
                character_entity_ids=char_eids,
                prop_entity_ids=prop_eids,
                speaking_character_id=shot.speaking_character_id,
                voice_name=v_name if (shot.spoken_dialogue_en or shot.offscreen_narration_en) else "",
                fountain_slugline=slugline,
                filmable_action=shot.primary_single_action,
                spoken_dialogue=(shot.spoken_dialogue_en or shot.offscreen_narration_en or "").strip(),
                dialogue_turns=list(getattr(shot, "dialogue_turns", None) or []),
                facial_micro_expression=emo_meta["facial_micro_expression"],
                vocal_delivery=emo_meta["vocal_delivery"],
                omni12_prompt=omni_prompt,
            )
        )
        prev_shot_id = shot.shot_id

    total_dur = round(sum(float(n.duration_sec) for n in scene_nodes), 1)
    pack = FlowKitProductionPack(
        project_id=project.project_id,
        title=project.title,
        logline=project.logline,
        estimated_fountain_pages=round(total_dur / 60.0, 2),
        total_planned_duration_sec=total_dur,
        duration_band_summary=band_summary,
        entities=entities,
        scene_graph=scene_nodes,
    )
    if output_json_path is not None:
        output_json_path.parent.mkdir(parents=True, exist_ok=True)
        output_json_path.write_text(pack.model_dump_json(indent=2), encoding="utf-8")
    return pack


_SLUGLINE_RE = re.compile(r"^(?:INT\.|EXT\.|INT/EXT\.|I/E\.|\.)\s*(.+?)(?:\s*#([A-Za-z0-9_]+)#)?$", re.IGNORECASE)
_CHAR_BIBLE_NOTE_RE = re.compile(r"^\[\[CHARACTER_BIBLE:\s*(.+?)\]\]$")
_LOC_NOTE_RE = re.compile(r"^\[\[LOCATION_ENTITY:\s*(.+?)\]\]$")
_SHOT_SPEC_NOTE_RE = re.compile(r"^\[\[SHOT_SPEC:\s*(.+?)\]\]$")
_BRACKET_META_RE = re.compile(r"^\[(\d+)s\s*[—\-]\s*([^;\]]+);\s*([^\]]+)\]\s*(.+)$")


def _parse_kv_note(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for part in raw.split("|"):
        if "=" in part:
            k, v = part.split("=", 1)
            out[k.strip()] = v.strip()
    return out


def parse_fountain_to_episode_project(
    fountain_text: str,
    project_id: str = "ep_from_fountain",
    default_aesthetic: str = "Photorealistic 35mm Anamorphic Cinema, natural skin pores, zero text",
) -> EpisodeProject:
    """
    ScriptBreak Parser (`fountain` -> `EpisodeProject`):
    Parses a standard `.fountain` screenplay (written by a human, `scripthis`, `laires`, or CStudio)
    into a ready-to-shoot `EpisodeProject` (`episode_bible.json`), extracting:
    - Character Bible entries (`[[CHARACTER_BIBLE: ...]]` or `@CHARACTER` cues)
    - Location plates (`INT./EXT.` sluglines + `[[LOCATION_ENTITY: ...]]`)
    - Shots with filmable action verbs, spoken dialogue, transitions, and 4-Band `Omni 1.2 Flash` durations (`4s–15s`).
    """
    title = "Untitled Fountain Episode"
    characters: dict[str, CharacterBibleEntry] = {}
    locations: dict[str, EnvironmentPlateEntry] = {}
    shots: list[ShotSpec] = []

    raw_lines = (fountain_text or "").splitlines()
    for ln in raw_lines[:12]:
        if ln.lower().startswith("title:"):
            title = ln.split(":", 1)[1].strip() or title
        cb_m = _CHAR_BIBLE_NOTE_RE.match(ln.strip())
        if cb_m:
            kv = _parse_kv_note(cb_m.group(1))
            cid = kv.get("id") or re.sub(r"[^a-z0-9]+", "_", kv.get("name", "char").lower()).strip("_")
            characters[cid] = CharacterBibleEntry(
                character_id=cid,
                name=kv.get("name", cid.replace("_", " ").title()),
                age_appearance=kv.get("age", "35-year-old cinema protagonist, realistic skin pores"),
                facial_structure="defined cheekbones, natural skin texture",
                locked_wardrobe=kv.get("wardrobe", "weathered expedition jacket over dark shirt"),
                signature_props=[p.strip() for p in kv.get("props", "").split(",") if p.strip() and p.strip() != "none"],
                voice_profile_id="us_male_baritone_detective",
                voice_timbre_prompt=kv.get("voice", "Google Flow native voice Alnilam"),
            )

    # Second pass for body
    for ln in raw_lines:
        s = ln.strip()
        cb_m = _CHAR_BIBLE_NOTE_RE.match(s)
        if cb_m:
            kv = _parse_kv_note(cb_m.group(1))
            cid = kv.get("id") or re.sub(r"[^a-z0-9]+", "_", kv.get("name", "char").lower()).strip("_")
            if cid not in characters:
                characters[cid] = CharacterBibleEntry(
                    character_id=cid,
                    name=kv.get("name", cid.replace("_", " ").title()),
                    age_appearance=kv.get("age", "35-year-old cinema protagonist, realistic skin pores"),
                    facial_structure="defined cheekbones, natural skin texture",
                    locked_wardrobe=kv.get("wardrobe", "weathered expedition jacket over dark shirt"),
                    signature_props=[p.strip() for p in kv.get("props", "").split(",") if p.strip() and p.strip() != "none"],
                    voice_profile_id="us_male_baritone_detective",
                    voice_timbre_prompt=kv.get("voice", "Google Flow native voice Alnilam"),
                )
        loc_m = _LOC_NOTE_RE.match(s)
        if loc_m:
            kv = _parse_kv_note(loc_m.group(1))
            lid = kv.get("id", f"loc_{len(locations) + 1:02d}")
            locations[lid] = EnvironmentPlateEntry(
                location_id=lid,
                name=lid.replace("_", " ").title(),
                architectural_layout=kv.get("layout", "Cinematic environment"),
                lighting_key_and_color_temp=kv.get("lighting", "Natural cinematic lighting"),
            )

    current_scene_key = "S01_SCENE"
    current_loc_id = next(iter(locations.keys()), "loc_01")
    pending_shot_meta: dict[str, str] = {}
    pending_transition = "CUT"
    i = 0
    n = len(raw_lines)

    in_boneyard = False
    while i < n:
        line = raw_lines[i].strip()
        if "/*" in line:
            if "*/" not in line:
                in_boneyard = True
            i += 1
            continue
        if in_boneyard:
            if "*/" in line:
                in_boneyard = False
            i += 1
            continue
        if not line or line.lower().startswith(("title:", "credit:", "author:", "format:", "estimated runtime:", "fade in:", "fade out")):
            i += 1
            continue

        slug_m = _SLUGLINE_RE.match(line)
        if slug_m and not line.startswith("[["):
            heading_txt = slug_m.group(1).strip()
            current_scene_key = slug_m.group(2) or f"S{len(locations) + 1:02d}_{re.sub(r'[^A-Z0-9]+', '_', heading_txt.upper())[:24].strip('_')}"
            # Look ahead for [[LOCATION_ENTITY:...]]
            if i + 2 < n and _LOC_NOTE_RE.match(raw_lines[i + 2].strip()):
                kv = _parse_kv_note(_LOC_NOTE_RE.match(raw_lines[i + 2].strip()).group(1))  # type: ignore[union-attr]
                current_loc_id = kv.get("id", current_loc_id)
                if current_loc_id in locations:
                    locations[current_loc_id].name = heading_txt
            else:
                current_loc_id = f"loc_{re.sub(r'[^a-z0-9]+', '_', heading_txt.lower())[:24].strip('_')}"
                if current_loc_id not in locations:
                    locations[current_loc_id] = EnvironmentPlateEntry(
                        location_id=current_loc_id,
                        name=heading_txt,
                        architectural_layout=heading_txt,
                        lighting_key_and_color_temp="Natural cinematic lighting",
                    )
            i += 1
            continue

        if _LOC_NOTE_RE.match(line) or _CHAR_BIBLE_NOTE_RE.match(line):
            i += 1
            continue

        spec_m = _SHOT_SPEC_NOTE_RE.match(line)
        if spec_m:
            pending_shot_meta = _parse_kv_note(spec_m.group(1))
            i += 1
            continue

        if line.startswith(">") or line.endswith("TO:"):
            t_raw = line.lstrip("> ").rstrip(":.").upper()
            if "FADE OUT" in t_raw:
                i += 1
                continue
            if "DISSOLVE" in t_raw:
                pending_transition = "DISSOLVE"
            elif "J-CUT" in t_raw or "J_CUT" in t_raw:
                pending_transition = "J_CUT"
            elif "L-CUT" in t_raw or "L_CUT" in t_raw:
                pending_transition = "L_CUT"
            elif "MATCH" in t_raw:
                pending_transition = "MATCH_CUT"
            else:
                pending_transition = "CUT"
            i += 1
            continue

        # Action paragraph (optionally followed by @CHARACTER + dialogue)
        action_text = line.lstrip("!")
        lens_str = pending_shot_meta.get("lens", "Medium 3/4 side-angle 35mm cinema lens")
        move_str = pending_shot_meta.get("move", "Slow steady dolly push-in")
        dur_str = pending_shot_meta.get("duration", "").rstrip("s")
        br_m = _BRACKET_META_RE.match(action_text)
        if br_m:
            dur_str = dur_str or br_m.group(1)
            lens_str = br_m.group(2).strip()
            move_str = br_m.group(3).strip()
            action_text = br_m.group(4).strip()

        action_text = enforce_filmable_action_verbs(action_text)
        i += 1

        # Check if next non-empty block is a Character dialogue cue (`@NAME` or `UPPERCASE NAME`)
        while i < n and not raw_lines[i].strip():
            i += 1

        speaker_id: str | None = None
        spoken_line: str | None = None
        narration_line: str | None = None
        parsed_turns: list[dict[str, str]] = []

        while i < n:
            while i < n and not raw_lines[i].strip():
                i += 1
            if i >= n:
                break
            cand_cue = raw_lines[i].strip()
            is_char_cue = cand_cue.startswith("@") or (
                cand_cue.isupper()
                and len(cand_cue) <= 42
                and not cand_cue.startswith(("INT.", "EXT.", ">", "[["))
                and not cand_cue.endswith("TO:")
            )
            if not is_char_cue:
                break
            is_vo = "(V.O.)" in cand_cue.upper()
            clean_cue = re.sub(r"\(.*?\)", "", cand_cue.lstrip("@")).strip()
            matched_cid = next(
                (cid for cid, c in characters.items() if c.name.upper() == clean_cue.upper() or cid.upper() == clean_cue.upper()),
                None,
            )
            if not matched_cid:
                matched_cid = re.sub(r"[^a-z0-9]+", "_", clean_cue.lower()).strip("_") or "protagonist"
                if matched_cid not in characters:
                    voice_cycle = ("Alnilam", "Fenrir", "Algenib", "Charon", "Iapetus", "Erinome")
                    v_pick = voice_cycle[len(characters) % len(voice_cycle)]
                    characters[matched_cid] = CharacterBibleEntry(
                        character_id=matched_cid,
                        name=clean_cue.title(),
                        age_appearance="35-year-old cinema character, realistic skin pores",
                        facial_structure="defined jawline, natural skin texture",
                        locked_wardrobe="authentic period work jacket over collared shirt",
                        signature_props=[],
                        voice_profile_id="us_male_baritone_detective",
                        voice_timbre_prompt=f"Google Flow native voice {v_pick}",
                    )
            if speaker_id is None:
                speaker_id = matched_cid
            i += 1
            # Optional parenthetical
            if i < n and raw_lines[i].strip().startswith("(") and raw_lines[i].strip().endswith(")"):
                i += 1
            dlg_parts: list[str] = []
            while i < n and raw_lines[i].strip() and not raw_lines[i].strip().startswith((">", "[[", "INT.", "EXT.", "@")):
                dlg_parts.append(raw_lines[i].strip())
                i += 1
            joined_dlg = " ".join(dlg_parts).strip()
            if is_vo:
                narration_line = f"{narration_line} {joined_dlg}".strip() if narration_line else joined_dlg
            else:
                spoken_line = f"{spoken_line} {joined_dlg}".strip() if spoken_line else joined_dlg
                if joined_dlg:
                    parsed_turns.append({"character_id": matched_cid, "line": joined_dlg})

        if not characters:
            characters["protagonist"] = CharacterBibleEntry(
                character_id="protagonist",
                name="Protagonist",
                age_appearance="35-year-old cinema lead, realistic skin pores",
                facial_structure="defined cheekbones, natural skin texture",
                locked_wardrobe="weathered expedition jacket",
                signature_props=[],
                voice_profile_id="us_male_baritone_detective",
                voice_timbre_prompt="Google Flow native voice Alnilam",
            )
        if not locations:
            locations[current_loc_id] = EnvironmentPlateEntry(
                location_id=current_loc_id,
                name="Main Scene Location",
                architectural_layout="Cinematic location",
                lighting_key_and_color_temp="Natural cinematic lighting",
            )

        active_cid = speaker_id or next(iter(characters.keys()))
        seq_idx = len(shots) + 1
        kind_meta = pending_shot_meta.get("kind", "")
        is_first_in_scene = not shots or shots[-1].world_state_start.camera_axis_180_line != current_scene_key
        if kind_meta == "FRAME_BRIDGE_CONTINUATION":
            c_mode = ContinuityMode.CONTINUOUS_ACTION_BRIDGE
        elif is_first_in_scene or kind_meta == "ROOT_SCENE":
            c_mode = ContinuityMode.NEW_SCENE_ESTABLISHING
        else:
            c_mode = ContinuityMode.SHOT_REVERSE_SHOT

        wc = len((spoken_line or narration_line or "").split())
        if dur_str and dur_str.isdigit():
            dur_val = float(max(3, min(15, int(dur_str))))
        elif wc == 0:
            dur_val = 5.0
        else:
            dur_val = float(max(5, min(15, int(math.ceil(wc / 2.65)) + 1)))

        state_snap = WorldStateSnapshot(
            active_location_id=current_loc_id,
            time_of_day_and_weather="Cinematic period lighting",
            character_positions={active_cid: action_text},
            character_held_props={active_cid: "grounded natural posture"},
            eyeline_vectors={
                active_cid: "in 3/4 side-angle cinema profile facing screen-right (never looking at the camera lens)"
            },
            camera_axis_180_line=current_scene_key,
        )
        shots.append(
            ShotSpec(
                shot_id=pending_shot_meta.get("id") or f"shot_{seq_idx:02d}",
                sequence_index=seq_idx,
                continuity_mode=c_mode,
                duration_target_sec=dur_val,
                camera_framing_and_lens=lens_str,
                camera_movement=move_str,
                primary_single_action=action_text,
                spoken_dialogue_en=spoken_line,
                offscreen_narration_en=narration_line,
                dialogue_turns=parsed_turns if len(parsed_turns) >= 2 else [],
                speaking_character_id=active_cid,
                sound_effects_cues=["natural environmental acoustics"],
                world_state_start=state_snap,
                world_state_end=state_snap.model_copy(deep=True),
                transition_in=pending_transition,
            )
        )
        pending_shot_meta = {}
        pending_transition = "CUT"

    proj = EpisodeProject(
        project_id=project_id,
        title=title,
        logline=title,
        visual_aesthetic_directive=default_aesthetic,
        characters=characters,
        locations=locations,
        shots=shots,
    )
    ce = ContinuityEngine(Path("workspace_projects") / project_id)
    ce.plan_shot_transitions_and_choreography(proj)
    return proj
