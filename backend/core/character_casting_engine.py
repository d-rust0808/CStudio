from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from backend.config import CONFIG
from backend.core.continuity_engine import CharacterBibleEntry, ContinuityMode, EpisodeProject


# ==============================================================================
# ORTHOGONAL CRANIOFACIAL & BIOMETRIC POOLS (ANTI-SAME-FACE ENGINE)
# ==============================================================================
# Every character in every episode is dynamically synthesized by selecting
# non-overlapping traits across 5 orthogonal biometric axes:
#   1. Ethnic Heritage & Complexion Undertone
#   2. Craniofacial Skull, Jawline, Cheekbone & Nasal Bone Geometry (>= 5 tokens)
#   3. Age Tier & Skin Micro-Texture (20s, 30s, 40s, 50s, 60s, 70s)
#   4. Hair & Facial-Hair Architecture
#   5. Eyewear Silhouette (orthogonal across all characters in the same episode)

_ETHNIC_PHENOTYPE_POOL: tuple[dict[str, str], ...] = (
    {
        "tag": "Anglo-American",
        "desc": "classic American Northern-European heritage with fair warm-undertone weathered craftsman complexion and visible natural skin grain",
    },
    {
        "tag": "Hispanic-American",
        "desc": "Mexican-American and Hispanic heritage with warm sun-toned olive-bronze complexion and authentic dermal texture",
    },
    {
        "tag": "Black American",
        "desc": "African-American heritage with warm deep-mahogany unretouched skin texture and natural dermal pores",
    },
    {
        "tag": "Italian-American",
        "desc": "Mediterranean Italian-American heritage with weathered warm-olive complexion and expressive dark features",
    },
    {
        "tag": "Celtic-American",
        "desc": "Irish-Scottish American heritage with fair ruddy-freckled complexion and unretouched natural skin pores",
    },
    {
        "tag": "Korean-American",
        "desc": "East-Asian Korean-American heritage with warm golden-ivory unretouched complexion and natural dermal texture",
    },
    {
        "tag": "South-Asian American",
        "desc": "South-Asian Indian-American heritage with warm bronze-umber complexion and crisp natural skin pores",
    },
    {
        "tag": "Midwestern American",
        "desc": "Midwestern Caucasian Euro-American heritage with balanced fair-tan complexion and crisp everyday facial planes",
    },
)

_MALE_CRANIOFACIAL_BONE_POOL: tuple[str, ...] = (
    "chiselled angular jawline with high sculpted malar cheekbones, deep-set intense eyes under level brows, straight classical nasal bridge, defined square chin, non-celebrity facial proportions",
    "oval mesocephalic facial structure with sturdy zygomatic cheekbones, prominent straight nasal bridge, firm lips, sculpted rounded chin, subtle mature creases, non-celebrity facial features",
    "sharp diamond-square facial geometry with strong mandibular gonial angles, piercing expressive eyelids, straight aristocratic nasal bridge, subtle laugh lines, non-celebrity facial proportions",
    "oval mesocephalic skull with high sculpted cheekbones, magnetic deep-set eyes under thick structured brows, straight nasal bridge, clean-cut square chin, non-celebrity features",
    "brachycephalic broad square jaw with natural mature contours, broad cheekbones, hooded expressive eyelids, straight broad nasal bridge, deep nasolabial character lines, non-celebrity proportions",
    "rectangular masculine facial bone structure with wide mandibular gonial angles, structured brow ridge, straight prominent nasal bridge, firm chin crease, non-celebrity proportions",
    "grounded oval forehead with sharp jawline, warm almond eyes, straight nasal bridge, balanced natural lips, defined chin, non-celebrity facial structure",
    "long sculpted executive face with high temporal planes, prominent high-bridged nose, deep-set orbital sockets, pronounced philtrum, firm angular chin, non-celebrity features",
)

_FEMALE_CRANIOFACIAL_BONE_POOL: tuple[str, ...] = (
    "sculpted heart-shaped face with high malar cheekbones, graceful V-tapered jawline, expressive luminous almond eyes, delicate straight nasal bridge, full natural Cupid's-bow lips, non-celebrity facial proportions",
    "poised oval facial structure with refined zygomatic cheekbones, sleek tapered chin, magnetic feline-angled eyelids, slender classical nasal bridge, naturally full lips, non-celebrity facial features",
    "striking diamond face shape with high sculpted cheekbones, delicate feminine jawline, deep expressive doe eyes under gracefully arched brows, refined subtly upturned nose, soft full lip contour, non-celebrity proportions",
    "soft oval-heart facial bone structure with warm sculpted cheeks, slender graceful jawline, bright expressive double-lid eyes, straight refined nasal bridge, balanced full lips, non-celebrity features",
    "aristocratic sculpted oval face with high cheekbone definition, clean feminine jaw contour, captivating deep-set almond eyes, straight slender nose, poised natural lips, non-celebrity facial proportions",
    "graceful mesocephalic face with softly contoured zygomatic arches, feminine tapered chin, warm upturned eyes, slender nasal bridge with faint natural freckles, soft full lips, non-celebrity features",
    "sleek angular-oval modelesque facial geometry with prominent high cheekbones, sculpted feminine jawline, sultry hooded almond eyelids, straight narrow nasal bridge, plush natural lips, non-celebrity proportions",
    "classic balanced oval face with gentle cheekbone lift, refined delicate chin, expressive eyes under neat arched brows, straight proportioned nose, soft natural smile contours, non-celebrity facial structure",
)

# Backward-compatible alias
_CRANIOFACIAL_BONE_POOL: tuple[str, ...] = _MALE_CRANIOFACIAL_BONE_POOL

_EYEWEAR_POOL: tuple[str, ...] = (
    "wearing classic thin round tortoiseshell eyeglasses",
    "natural expressive bare eyes with zero glasses or eyewear",
    "clear natural bare eyes with zero glasses or eyewear",
    "authentic bare eyes without spectacles or eyewear",
    "wearing subtle thin titanium reading spectacles",
    "open expressive bare eyes with no glasses",
    "steady natural bare eyes without eyewear",
)

_MALE_HAIR_BY_DECADE: dict[int, tuple[str, ...]] = {
    20: (
        "glossy jet-black hair styled in an effortless curtains side part, 100% clean-shaven sharp jawline (zero beard, zero mustache)",
        "textured dark-espresso executive crop fade with a crisp side part, 100% clean-shaven sculpted jawline (zero beard, zero mustache)",
    ),
    30: (
        "thick wavy dark-chestnut hair swept back in a sharp billionaire executive style, closely sculpted designer stubble beard",
        "sleek tailored raven-black hair with tapered temples, 100% clean-shaven razor-sharp jawline (zero beard, zero mustache)",
    ),
    40: (
        "distinguished salt-and-pepper dark hair with silver temples swept back neatly, closely trimmed sharp boxed beard",
        "tailored dark-espresso hair with a mature executive side part, neatly sculpted short dark beard and mustache",
    ),
    50: (
        "wavy dark-chestnut hair with subtle silver temples parted on the left, neatly trimmed short dark-brown boxed beard and mustache",
        "thick salt-and-pepper hair parted neatly on the side, closely trimmed dignified salt-and-pepper beard and mustache",
    ),
    60: (
        "thinning silver-grey hair combed neatly to the side with a fuller trimmed silver-grey walrus mustache and clean-shaven chin",
        "wavy silver-white hair parted on the left with neat sideburns and a closely trimmed short silver-white beard",
    ),
}

_FEMALE_HAIR_BY_DECADE: dict[int, tuple[str, ...]] = {
    20: (
        "glossy waist-length jet-black waves cascading softly over shoulders with delicate face-framing tendrils, worn loose and flowing down over shoulders (strictly NEVER tied up in a bun, chignon, or ponytail)",
        "sleek shoulder-length dark-espresso silk blowout, worn loose and flowing down over shoulders (strictly NEVER tied up in a bun, chignon, or ponytail)",
    ),
    30: (
        "voluminous wavy chestnut-auburn hair in a glamorous soft Hollywood wave, worn loose and flowing down over shoulders (strictly NEVER tied up in a bun, chignon, or ponytail)",
        "chic French chignon updo with delicate face-framing tendrils around sculpted cheekbones, pulled back and pinned neatly in a sleek bun with bare neck/shoulders (strictly NEVER worn loose or hanging down)",
    ),
    40: (
        "sculpted glossy dark-espresso chignon bun with sleek side-swept bangs framing high cheekbones, pulled back and pinned neatly in a sleek bun with bare neck/shoulders (strictly NEVER worn loose or hanging down)",
        "shoulder-length luminous dark-chestnut blowout with subtle silver highlights, worn loose and flowing down over shoulders (strictly NEVER tied up in a bun, chignon, or ponytail)",
    ),
    50: (
        "elegant silver-streaked chestnut French twist updo at the nape, pulled back and pinned neatly in a sleek bun with bare neck/shoulders (strictly NEVER worn loose or hanging down)",
        "chic shoulder-grazing salt-and-pepper blowout framing sculpted cheekbones, worn loose and flowing down over shoulders (strictly NEVER tied up in a bun, chignon, or ponytail)",
    ),
    60: (
        "graceful shoulder-grazing silver-white waves framing the jawline, worn loose and flowing down over shoulders (strictly NEVER tied up in a bun, chignon, or ponytail)",
        "braided silver-grey crown bun, pulled back and pinned neatly in a sleek bun with bare neck/shoulders (strictly NEVER worn loose or hanging down)",
    ),
}

_MALE_VOICE_POOL: tuple[tuple[str, str], ...] = (
    ("surgeon_arthur_baritone", "Google Flow native voice Alnilam (Male, calm authoritative baritone, mid-low pitch)"),
    ("investor_richard_arrogant", "Google Flow native voice Fenrir (Male, sharp commanding baritone, mid pitch)"),
    ("resident_lucas_earnest", "Google Flow native voice Charon (Male, earnest observant baritone, lower pitch)"),
    ("us_male_baritone_detective", "Google Flow native voice Algenib (Male, resonant gravelly baritone, low pitch)"),
    ("veteran_medic_gravel", "Google Flow native voice Iapetus (Male, crisp articulate tenor-baritone, mid pitch)"),
    ("executive_orus_baritone", "Google Flow native voice Orus (Male, measured warm executive baritone, mid-low pitch)"),
    ("apprentice_puck_tenor", "Google Flow native voice Puck (Male, natural youthful conversational tenor, mid pitch)"),
)

_FEMALE_VOICE_POOL: tuple[tuple[str, str], ...] = (
    ("uk_female_intellectual_lead", "Google Flow native voice Erinome (Female, clear poised empathetic professional tone, mid pitch)"),
    ("warm_female_aoede", "Google Flow native voice Aoede (Female, warm heartfelt grounded conversational tone, mid pitch)"),
    ("crisp_female_kore", "Google Flow native voice Kore (Female, composed sharp executive clarity, mid pitch)"),
    ("gentle_female_leda", "Google Flow native voice Leda (Female, soft sincere emotional resonance, mid-high pitch)"),
    ("mature_female_callirrhoe", "Google Flow native voice Callirrhoe (Female, calm dignified mature authority, mid-low pitch)"),
)

ALL_FLOW_NATIVE_VOICES: tuple[str, ...] = (
    "Alnilam",
    "Fenrir",
    "Charon",
    "Algenib",
    "Iapetus",
    "Orus",
    "Puck",
    "Erinome",
    "Aoede",
    "Kore",
    "Leda",
    "Callirrhoe",
)


def _episode_seed(project_id: str, concept_prompt: str = "") -> int:
    """Deterministic integer seed unique to each episode (`Tap_01`, `Tap_02`, ...)."""
    raw = f"{project_id.strip().lower()}::{concept_prompt.strip().lower()}"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return int(digest[:12], 16)


def _infer_gender_and_decade(char_id: str, name: str, text_blob: str, role_idx: int) -> tuple[str, int, bool]:
    low = f"{char_id} {name} {text_blob}".lower()
    age_m = re.search(r"\b(\d{2})-year-old\b", low)
    default_ages = (64, 49, 34, 27, 56, 42, 23, 69)
    has_explicit_age = bool(age_m)
    age = max(22, min(74, int(age_m.group(1)))) if age_m else default_ages[role_idx % len(default_ages)]

    # Check explicit gender tag first so backstory phrases like "his late wife" never misclassify a male character
    if re.search(r"\bfemale\b", low):
        return "female", age, has_explicit_age
    if re.search(r"\bmale\b", low):
        return "male", age, has_explicit_age

    name_and_id = f"{char_id} {name}".lower()
    female_name_or_role = (
        "woman", "nurse", "purser", "waitress", "maid", "housekeeper",
        "cleaning lady", "cleaner", "hostess", "matron", "matriarch", "mother-in-law", "heiress", "mistress", "bride",
        "fiancee", "fiancée", "claire", "elena", "eleanor", "livia", "sarah", "margaret", "catherine", "katherine",
        "rachel", "maya", "grace", "hannah", "olivia", "clara", "rosa", "diana", "nora", "camila",
        "valerie", "evelyn", "martha", "linda", "chloe", "sofia", "naomi", "tessa", "victoria",
        "vanessa", "brenda", "amara", "vivian", "celeste", "scarlett", "serena", "camille", "audrey",
        "beatrice", "genevieve", "helen", "patricia", "elizabeth", "caroline", "jacqueline", "madame", "sister ",
    )
    is_female = any(m in name_and_id for m in female_name_or_role) or (
        any(m in low for m in ("single-mother", "single mother", "female ", "heiress", "mistress", "pregnant", "bride"))
        and "his " not in low
    )
    return ("female" if is_female else "male"), age, has_explicit_age


def synthesize_or_enrich_episode_cast(
    project_id: str,
    concept_prompt: str,
    characters: dict[str, CharacterBibleEntry],
) -> dict[str, CharacterBibleEntry]:
    """
    Guarantees that EVERY episode (`Tap_01`, `Tap_02`, `Tap_03`, ...) has a 100% distinct,
    non-cloned cast of characters tailored to that episode's roles, with orthogonal:
      - Ethnic heritage & skin undertone
      - Craniofacial skull/jaw/cheekbone/nasal bone geometry (>= 5 anatomical tokens)
      - Age tier separation (20s / 30s / 50s / 60s) while strictly honoring explicit character ages
      - Eyewear & facial-hair silhouette (Law 8 Anti-Celebrity Guard on 60+ males)
      - Distinct Google Flow native voice binding
      - Safe `signature_props=["grounded natural posture"]` to prevent prop hallucinations
    Also records the episode cast in `cast_history_ledger.json` so consecutive episodes
    rotate across the biometric pools.
    """
    seed = _episode_seed(project_id, concept_prompt)
    ledger_path = CONFIG.dynamic_plugins_dir / "cast_history_ledger.json"
    ledger: dict[str, Any] = {}
    if ledger_path.exists():
        try:
            ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        except Exception:
            ledger = {}

    # Offset the biometric pools by episode index/seed so Tap_01, Tap_02, Tap_03...
    # automatically rotate across different craniofacial & ethnic combinations!
    ep_num_m = re.search(r"tap[_\-\s]*0*(\d+)", project_id.lower())
    ep_offset = (int(ep_num_m.group(1)) - 1) * 3 if ep_num_m else (seed % len(_ETHNIC_PHENOTYPE_POOL))

    used_ethnic_idx: set[int] = set()
    used_cranio_by_gender: dict[str, set[int]] = {"male": set(), "female": set()}
    used_eyewear_idx: set[int] = set()
    used_age_decades: set[int] = set()
    used_hair_by_bucket: dict[tuple[str, int], set[int]] = {}
    used_voice_names: set[str] = set()
    male_voice_idx = 0
    female_voice_idx = 0

    enriched: dict[str, CharacterBibleEntry] = {}
    for role_idx, (cid, entry) in enumerate(characters.items()):
        combined = f"{entry.age_appearance} {entry.facial_structure}".lower()
        gender, age_val, has_explicit_age = _infer_gender_and_decade(cid, entry.name, combined, role_idx)
        decade = min(60, max(20, (age_val // 10) * 10))
        if not has_explicit_age:
            while decade in used_age_decades and len(used_age_decades) < 5:
                age_val = ((decade + 10 - 20) % 50) + 24
                decade = min(60, max(20, (age_val // 10) * 10))
        used_age_decades.add(decade)

        # Check if character already has rich, explicit craniofacial & ethnic DNA (idempotent guard)
        has_ethnic = any(p["tag"].lower() in combined for p in _ETHNIC_PHENOTYPE_POOL) or any(
            k in combined for k in (
                "black american", "african-american", "anglo-american", "northern-european",
                "hispanic-american", "mexican-american", "celtic-american", "irish-american",
                "italian-american", "korean-american", "east-asian", "south-asian", "midwestern american",
            )
        )
        cranio_count = sum(
            1 for k in ("jaw", "cheekbone", "zygomatic", "nasal", "nose", "skull", "chin", "eyelid", "brow")
            if k in combined
        )

        # Pick non-overlapping pool indices for this character in this episode
        eth_idx = (ep_offset + role_idx) % len(_ETHNIC_PHENOTYPE_POOL)
        while eth_idx in used_ethnic_idx and len(used_ethnic_idx) < len(_ETHNIC_PHENOTYPE_POOL):
            eth_idx = (eth_idx + 1) % len(_ETHNIC_PHENOTYPE_POOL)
        used_ethnic_idx.add(eth_idx)

        cranio_pool = _FEMALE_CRANIOFACIAL_BONE_POOL if gender == "female" else _MALE_CRANIOFACIAL_BONE_POOL
        used_cranio_set = used_cranio_by_gender[gender]
        cranio_idx = (ep_offset + role_idx) % len(cranio_pool)
        while cranio_idx in used_cranio_set and len(used_cranio_set) < len(cranio_pool):
            cranio_idx = (cranio_idx + 1) % len(cranio_pool)
        used_cranio_set.add(cranio_idx)

        # Law 8 Anti-Celebrity Guard: 60+ males preferentially get an unused spectacles slot (0 or 4),
        # while young/glamorous female roles (<= 40) preferentially keep bare expressive eyes for 3-S allure.
        eye_idx = (ep_offset + role_idx) % len(_EYEWEAR_POOL)
        if gender == "male" and decade >= 60:
            for spec_slot in (0, 4):
                if spec_slot not in used_eyewear_idx:
                    eye_idx = spec_slot
                    break
        elif gender == "female" and decade <= 40:
            for bare_slot in (1, 2, 3, 5, 6):
                if bare_slot not in used_eyewear_idx:
                    eye_idx = bare_slot
                    break
        while eye_idx in used_eyewear_idx and len(used_eyewear_idx) < len(_EYEWEAR_POOL):
            eye_idx = (eye_idx + 1) % len(_EYEWEAR_POOL)
        used_eyewear_idx.add(eye_idx)

        if not has_ethnic:
            eth_info = _ETHNIC_PHENOTYPE_POOL[eth_idx]
            eyewear_desc = _EYEWEAR_POOL[eye_idx]
            if gender == "female":
                hair_opts = _FEMALE_HAIR_BY_DECADE.get(decade, _FEMALE_HAIR_BY_DECADE[30])
            else:
                hair_opts = _MALE_HAIR_BY_DECADE.get(decade, _MALE_HAIR_BY_DECADE[40])
            bucket_key = (gender, decade)
            seen_h = used_hair_by_bucket.setdefault(bucket_key, set())
            h_idx = (ep_offset + role_idx) % len(hair_opts)
            if h_idx in seen_h and len(seen_h) < len(hair_opts):
                for alt_h in range(len(hair_opts)):
                    if alt_h not in seen_h:
                        h_idx = alt_h
                        break
            seen_h.add(h_idx)
            hair_desc = hair_opts[h_idx]

            role_phrase = entry.age_appearance.strip()
            role_phrase = re.sub(r"^\d{2}-year-old\s+", "", role_phrase)
            entry.age_appearance = (
                f"{age_val}-year-old {eth_info['tag']} ({eth_info['desc']}), {role_phrase}, "
                f"{hair_desc}, {eyewear_desc}"
            )
        elif gender == "female" and "strictly never" not in (entry.age_appearance or "").lower():
            aa_low = (entry.age_appearance or "").lower()
            if any(k in aa_low for k in ("chignon", "updo", "bun", "french twist")):
                entry.age_appearance = (
                    f"{entry.age_appearance.rstrip(' .,')}, "
                    "pulled back and pinned neatly in a sleek bun with bare neck/shoulders (strictly NEVER worn loose or hanging down)"
                )
            elif any(k in aa_low for k in ("waves", "wavy", "swept", "cascading", "shoulder-length", "waist-length", "blowout")):
                entry.age_appearance = (
                    f"{entry.age_appearance.rstrip(' .,')}, "
                    "worn loose and flowing down over shoulders (strictly NEVER tied up in a bun, chignon, or ponytail)"
                )
        if cranio_count < 4:
            cranio_desc = cranio_pool[cranio_idx]
            entry.facial_structure = f"{cranio_desc}, authentic unretouched natural skin pores"

        # Sanitize any legacy celebrity-trigger facial tokens (Law 8 Anti-Celebrity Guard)
        if "small natural mole on left cheek" in (entry.facial_structure or ""):
            entry.facial_structure = entry.facial_structure.replace(
                "small natural mole on left cheek",
                "ordinary non-celebrity everyday facial proportions",
            )

        # Always isolate signature_props to prevent wristwatch/stethoscope duplicate hallucinations
        entry.signature_props = ["grounded natural posture"]

        # Ensure distinct Google Flow native voice binding across ALL characters in the episode
        existing_v_name = next(
            (vn for vn in ALL_FLOW_NATIVE_VOICES if vn in (entry.voice_timbre_prompt or "")),
            None,
        )
        pool = _FEMALE_VOICE_POOL if gender == "female" else _MALE_VOICE_POOL
        if existing_v_name and existing_v_name not in used_voice_names:
            used_voice_names.add(existing_v_name)
        else:
            picked_prof, picked_prompt = pool[0]
            for _step in range(len(pool)):
                idx_try = (female_voice_idx if gender == "female" else male_voice_idx) % len(pool)
                if gender == "female":
                    female_voice_idx += 1
                else:
                    male_voice_idx += 1
                cand_prof, cand_prompt = pool[idx_try]
                cand_v_name = next((vn for vn in ALL_FLOW_NATIVE_VOICES if vn in cand_prompt), "")
                if cand_v_name not in used_voice_names:
                    picked_prof, picked_prompt = cand_prof, cand_prompt
                    used_voice_names.add(cand_v_name)
                    break
            entry.voice_profile_id = picked_prof
            entry.voice_timbre_prompt = picked_prompt

        enriched[cid] = entry

    try:
        ledger[project_id] = {
            "episode_seed": seed,
            "cast_size": len(enriched),
            "characters": {
                cid: {
                    "name": c.name,
                    "age_appearance": c.age_appearance,
                    "facial_structure": c.facial_structure,
                    "locked_wardrobe": c.locked_wardrobe,
                    "voice": c.voice_timbre_prompt,
                }
                for cid, c in enriched.items()
            },
        }
        ledger_path.parent.mkdir(parents=True, exist_ok=True)
        ledger_path.write_text(json.dumps(ledger, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception:
        pass

    return enriched


def generate_dynamic_cast_for_episode(
    project_id: str,
    concept_prompt: str,
    role_specs: list[dict[str, Any]],
) -> dict[str, CharacterBibleEntry]:
    """
    Procedurally generates a brand-new, episode-specific cast of `CharacterBibleEntry` objects
    from lightweight role specifications (`character_id`, `name`, `role_title`, `gender`, `age`, `wardrobe`),
    automatically assigning orthogonal ethnic heritage, craniofacial bone geometry, age-matched hair,
    eyewear contrast, and Google Flow native voices per episode (`Tap_01`, `Tap_02`, `Tap_03`...).
    """
    raw_cast: dict[str, CharacterBibleEntry] = {}
    for idx, spec in enumerate(role_specs):
        cid = str(spec.get("character_id") or f"char_{idx + 1}")
        name = str(spec.get("name") or cid.replace("_", " ").title())
        age = int(spec.get("age") or (68, 54, 39, 29, 46, 62)[idx % 6])
        gender_hint = str(spec.get("gender") or "").strip().lower()
        gender_word = f"{gender_hint} " if gender_hint in ("male", "female") else ""
        role_title = str(spec.get("role_title") or "key protagonist")
        wardrobe = str(spec.get("wardrobe") or "grounded realistic contemporary attire")
        raw_cast[cid] = CharacterBibleEntry(
            character_id=cid,
            name=name,
            age_appearance=f"{age}-year-old {gender_word}{role_title}",
            facial_structure="",
            locked_wardrobe=wardrobe,
            signature_props=["grounded natural posture"],
            voice_profile_id=str(spec.get("voice_profile_id") or "us_male_baritone_detective"),
            voice_timbre_prompt=str(spec.get("voice_timbre_prompt") or ""),
        )
    return synthesize_or_enrich_episode_cast(project_id, concept_prompt, raw_cast)


def build_concise_visual_dna_tag(char: CharacterBibleEntry) -> str:
    """
    Dynamically extracts a concise, high-contrast biometric & hair/eyewear tag from ANY
    character's `age_appearance` (zero hardcoded character names across episodes).
    """
    raw = re.sub(r"\([^)]*\)", "", (char.age_appearance or "")).strip()
    raw = re.sub(r"\s+", " ", raw).strip(" ,.")
    if not raw:
        return f"matching the exact face and skin tone of @{char.name}"
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    concise = ", ".join(parts[:4]) if parts else raw[:180]
    if not concise.lower().startswith("the "):
        concise = f"the {concise}"
    return concise


def enforce_4beat_hollywood_coverage_on_project(project: EpisodeProject) -> EpisodeProject:
    """
    Universal 4-Beat Hollywood Multi-Camera Coverage Enforcer for ANY dynamically generated EpisodeProject:
      - Ensures every 4-shot block alternates between:
          * Two-Shot Master / Confrontation (`35mm` / `50mm` anamorphic, 2 characters in `character_positions`)
          * Single-Speaker Medium Close-Up (`50mm f/2.8 Chest-to-Head Single-Speaker MCU`, ONLY the active speaker in `character_positions`)
      - Enforces `1 Shot = 1 Active Speaker` (`len(dialogue_turns) <= 1`).
      - Prevents consecutive Single-Speaker MCUs on the same character (`0` same-speaker MCU jump-cuts).
    """
    if not project.shots or len(project.characters) < 2:
        return project

    char_ids = list(project.characters.keys())
    total = len(project.shots)

    for block_start in range(0, total, 4):
        block = project.shots[block_start : block_start + 4]
        if len(block) < 4:
            continue

        # Identify the primary speaker of each shot while strictly preserving silent PURE_ACTION / INSERT_DETAIL_CUT beats!
        speakers: list[str | None] = []
        silent_flags: list[bool] = []
        for s in block:
            has_speech = bool((s.spoken_dialogue_en or "").strip()) or bool(
                s.dialogue_turns and any((t.get("line") or "").strip() for t in s.dialogue_turns)
            )
            is_silent_beat = (
                s.continuity_mode in (ContinuityMode.PURE_ACTION, ContinuityMode.INSERT_DETAIL_CUT)
                and not has_speech
            ) or (not has_speech and s.speaking_character_id is None)
            if is_silent_beat:
                s.spoken_dialogue_en = None
                s.dialogue_turns = []
                silent_flags.append(True)
                present_cids = [c for c in (s.world_state_start.character_positions or {}) if c in project.characters]
                speakers.append(present_cids[0] if present_cids else char_ids[0])
                continue

            silent_flags.append(False)
            sp = (s.speaking_character_id or "").strip()
            if not sp or sp not in project.characters:
                present_cids = [c for c in (s.world_state_start.character_positions or {}) if c in project.characters]
                sp = present_cids[0] if present_cids else char_ids[0]
                s.speaking_character_id = sp
            # Enforce 1 Shot = 1 Active Speaker without losing first turn
            if s.dialogue_turns and len(s.dialogue_turns) > 1:
                first_turn = s.dialogue_turns[0]
                t_cid = str(first_turn.get("character_id") or sp)
                s.speaking_character_id = t_cid if t_cid in project.characters else sp
                s.spoken_dialogue_en = str(first_turn.get("line") or s.spoken_dialogue_en or "")
                s.dialogue_turns = [first_turn]
            speakers.append(s.speaking_character_id)

        shot3_is_new_scene = bool(
            block[2].continuity_mode == ContinuityMode.NEW_SCENE_ESTABLISHING
            or block[2].world_state_start.active_location_id != block[1].world_state_start.active_location_id
        )
        # Cinema v4.0 Coverage Law:
        # - Beat 0 (`local_idx == 0`) is the Master Establishing Two-Shot (`35mm` / `50mm`).
        # - Beats 1, 2, 3 (`local_idx in (1, 2, 3)`) are ALWAYS clean `85mm f/2.0` Single-Speaker Reverse MCUs
        #   (or `90mm` Zero-Character Macro Prop Inserts), eliminating axial 2-shot jump cuts, 3rd-character 2-shot morphs,
        #   and 2-shot lip-sync bleed!
        if shot3_is_new_scene:
            mcu_indices: tuple[int, ...] = (1, 3)
        else:
            mcu_indices = (1, 2, 3)

        # Gather a reference 2-character position map from the block
        ref_positions: dict[str, str] = {}
        for s in block:
            for cid, pos in (s.world_state_start.character_positions or {}).items():
                if cid in project.characters and cid not in ref_positions:
                    ref_positions[cid] = pos
        for cid in char_ids[:2]:
            if cid not in ref_positions:
                side = "standing on screen-left" if len(ref_positions) == 0 else "standing on screen-right"
                ref_positions[cid] = side

        # Anti-Twin-Beard Cross-Blend Law: when BOTH primary characters in a 4-shot block have beards
        # (e.g., Chairman Arthur + Director Caleb), wide 2-shots cause Omni 1.2 Flash to cross-blend their beards
        # (`twoshot_twin_face_clone_detected`). Stage all 4 alternating beats as clean solo power-angle MCUs (`0, 1, 2, 3`).
        block_pair_cids = list(ref_positions.keys())[:2]
        if len(block_pair_cids) == 2 and all(
            ("beard" in f"{project.characters[c].age_appearance or ''} {project.characters[c].facial_structure or ''}".lower())
            and not any(
                neg in f"{project.characters[c].age_appearance or ''} {project.characters[c].facial_structure or ''}".lower()
                for neg in ("clean-shaven", "zero beard", "no beard", "beard-free")
            )
            for c in block_pair_cids
        ):
            mcu_indices = (0, 1, 2, 3)

        prev_mcu_speaker: str | None = None
        for local_idx, shot in enumerate(block):
            sp = speakers[local_idx] or char_ids[0]
            is_silent_shot = silent_flags[local_idx]
            cname = project.characters[sp].name
            crole = project.characters[sp].age_appearance or ""
            is_mcu = (local_idx in mcu_indices) and (not is_silent_shot)
            # Prevent consecutive same-speaker Solo MCU jump-cuts (F2 == F3 on same speaker)
            if is_mcu and prev_mcu_speaker == sp:
                is_mcu = False

            narrative_progress = (block_start + local_idx) / max(1, total - 1)
            is_floor_emerg = any(
                k in f"{shot.primary_single_action or ''} {shot.spoken_dialogue_en or ''}".lower()
                for k in ("kneeling", "collapsed", "tamponade", "resuscitation", "oximeter")
            ) and narrative_progress >= 0.50

            if is_silent_shot:
                prev_mcu_speaker = None
                own_pos = {
                    cid: pos
                    for cid, pos in (shot.world_state_start.character_positions or {}).items()
                    if cid in project.characters
                }
                is_zero_char_insert = (
                    not own_pos
                    and (
                        shot.continuity_mode == ContinuityMode.INSERT_DETAIL_CUT
                        or any(
                            k in (shot.camera_framing_and_lens or "").lower()
                            for k in ("90mm macro", "100mm macro", "macro prop insert", "insert b-roll")
                        )
                    )
                )
                if is_zero_char_insert:
                    shot.world_state_start.character_positions = {}
                    shot.world_state_end.character_positions = {}
                    shot.world_state_start.eyeline_vectors = {}
                    shot.world_state_end.eyeline_vectors = {}
                    shot.continuity_mode = ContinuityMode.INSERT_DETAIL_CUT
                    shot.speaking_character_id = None
                    shot.spoken_dialogue_en = None
                    shot.duration_target_sec = max(3.5, min(6.0, float(shot.duration_target_sec or 4.0)))
                    continue
                if not own_pos:
                    own_pos = {sp: ref_positions.get(sp, "moving purposefully through the space")}
                if len(own_pos) == 1 and local_idx in (1, 2, 3) and shot.continuity_mode != ContinuityMode.INSERT_DETAIL_CUT:
                    (solo_cid, solo_raw_pos), = list(own_pos.items())
                    base_ref_pos = str(ref_positions.get(solo_cid, "") or solo_raw_pos).lower()
                    is_left_stage = ("left" in base_ref_pos) or (
                        solo_cid == next(iter(ref_positions.keys()), solo_cid) and "right" not in base_ref_pos
                    )
                    if is_left_stage:
                        stage_desc = "positioned in the left-center third in an open 30-degree reverse angle toward screen-right"
                        eyeline_desc = "eyeline locked steadily 30 degrees right-of-lens"
                    else:
                        stage_desc = "positioned in the right-center third in an open 30-degree reverse angle toward screen-left"
                        eyeline_desc = "eyeline locked steadily 30 degrees left-of-lens"
                    shot.world_state_start.character_positions = {solo_cid: stage_desc}
                    shot.world_state_end.character_positions = {solo_cid: stage_desc}
                    shot.world_state_start.eyeline_vectors = {solo_cid: eyeline_desc}
                    shot.world_state_end.eyeline_vectors = {solo_cid: eyeline_desc}
                    from backend.core.continuity_engine import ContinuityEngine
                    solo_cname = project.characters[solo_cid].name
                    all_cnames = [c.name for c in project.characters.values() if c and c.name]
                    shot.primary_single_action = ContinuityEngine.sanitize_clean_single_mcu_prompt(
                        shot.primary_single_action or "", solo_cname, all_cnames
                    )
                else:
                    shot.world_state_start.character_positions = dict(own_pos)
                    shot.world_state_end.character_positions = dict(
                        shot.world_state_end.character_positions or own_pos
                    )
                if shot.continuity_mode not in (ContinuityMode.PURE_ACTION, ContinuityMode.INSERT_DETAIL_CUT):
                    shot.continuity_mode = ContinuityMode.PURE_ACTION
                shot.speaking_character_id = None
                shot.spoken_dialogue_en = None
                shot.duration_target_sec = max(3.5, min(8.0, float(shot.duration_target_sec or 5.0)))
                continue

            emo_cam = infer_character_emotional_camera_grammar(
                character_id=sp,
                character_name=cname,
                character_role_desc=crole,
                dialogue_line=shot.spoken_dialogue_en or "",
                action_desc=shot.primary_single_action or "",
                beat_slot=local_idx,
                narrative_progress=narrative_progress,
                is_single_speaker_mcu=is_mcu,
                is_floor_emergency=is_floor_emerg,
            )

            # Preserve causal / narrative held props instead of wiping them!
            existing_prop_sp = (shot.world_state_start.character_held_props or {}).get(sp, "").strip()
            resolved_prop_sp = existing_prop_sp if existing_prop_sp else "grounded natural posture"

            if is_mcu:
                prev_mcu_speaker = sp
                base_pos = str(ref_positions.get(sp, "") or (shot.world_state_start.character_positions or {}).get(sp, "")).lower()
                is_left_stage = ("left" in base_pos) or (sp == next(iter(ref_positions.keys()), sp) and "right" not in base_pos)
                if is_left_stage:
                    stage_desc = "positioned in the left-center third in an open 30-degree reverse angle toward screen-right"
                    eyeline_desc = "eyeline locked steadily 30 degrees right-of-lens"
                else:
                    stage_desc = "positioned in the right-center third in an open 30-degree reverse angle toward screen-left"
                    eyeline_desc = "eyeline locked steadily 30 degrees left-of-lens"
                from backend.core.continuity_engine import ContinuityEngine
                all_cnames = [c.name for c in project.characters.values() if c and c.name]
                shot.primary_single_action = ContinuityEngine.sanitize_clean_single_mcu_prompt(
                    shot.primary_single_action or "", cname, all_cnames
                )
                shot.world_state_start.character_positions = {sp: stage_desc}
                shot.world_state_end.character_positions = {sp: stage_desc}
                shot.world_state_start.character_held_props = {sp: resolved_prop_sp}
                shot.world_state_end.character_held_props = {sp: resolved_prop_sp}
                shot.world_state_start.eyeline_vectors = {sp: eyeline_desc}
                shot.world_state_end.eyeline_vectors = {sp: eyeline_desc}
                shot.camera_framing_and_lens = emo_cam["framing"]
                shot.camera_movement = emo_cam["movement"]
                shot.continuity_mode = ContinuityMode.SHOT_REVERSE_SHOT
                if shot.duration_target_sec > 15.0:
                    shot.duration_target_sec = 14.0
            else:
                prev_mcu_speaker = None
                own_positions = {
                    cid: pos
                    for cid, pos in (shot.world_state_start.character_positions or {}).items()
                    if cid in project.characters
                }
                partner = next(
                    (c for c in own_positions if c != sp),
                    next((c for c in ref_positions if c != sp), char_ids[1 if sp == char_ids[0] and len(char_ids) > 1 else 0]),
                )
                if len(own_positions) >= 2:
                    two_cids = list(own_positions.keys())[:2]
                elif sp in ref_positions and partner in ref_positions and sp != partner:
                    two_cids = [c for c in ref_positions if c in (sp, partner)][:2]
                else:
                    two_cids = [sp, partner] if sp != partner else [sp]
                two_map = {
                    cid: own_positions.get(cid)
                    or ref_positions.get(cid)
                    or ("standing on screen-left" if idx_t == 0 else "standing on screen-right")
                    for idx_t, cid in enumerate(two_cids)
                }
                preserved_props = {
                    cid: (shot.world_state_start.character_held_props or {}).get(cid, "").strip() or "grounded natural posture"
                    for cid in two_map
                }
                shot.world_state_start.character_positions = dict(two_map)
                shot.world_state_end.character_positions = dict(two_map)
                shot.world_state_start.character_held_props = preserved_props
                shot.world_state_end.character_held_props = dict(preserved_props)
                shot.camera_framing_and_lens = emo_cam["framing"]
                shot.camera_movement = emo_cam["movement"]
                if local_idx == 0 or (local_idx == 2 and shot3_is_new_scene):
                    shot.continuity_mode = ContinuityMode.NEW_SCENE_ESTABLISHING
                else:
                    shot.continuity_mode = ContinuityMode.CONTINUOUS_ACTION_BRIDGE
                if shot.duration_target_sec > 15.0:
                    shot.duration_target_sec = 14.0

    try:
        from backend.core.continuity_engine import ContinuityEngine

        ContinuityEngine(CONFIG.workspace_root).enforce_room_geography_and_partner_continuity(project)
    except Exception:
        pass
    return project


def infer_character_emotional_camera_grammar(
    character_id: str,
    character_name: str,
    character_role_desc: str,
    dialogue_line: str,
    action_desc: str,
    beat_slot: int,
    narrative_progress: float,
    is_single_speaker_mcu: bool,
    is_floor_emergency: bool = False,
) -> dict[str, str]:
    """
    Hollywood Psychological Camera Angle & Movement Directing Engine:
    Maps the speaking character's archetype + instantaneous emotional state in the shot
    to a tailored vertical/horizontal camera angle, focal length, physical camera movement
    trajectory (for Google Flow Veo 3.1), and NLE optical motion preset (`camera_fx_preset`).
    """
    cid_low = f"{character_id} {character_name} {character_role_desc}".lower()
    text_low = f"{dialogue_line} {action_desc}".lower()
    rev_tag = "Solo " if is_single_speaker_mcu else ("Reverse " if beat_slot in (2, 3) else "")

    # 1. Classify Character Archetype (check antagonist BEFORE titan_authority so arrogant CEOs never get heroic framing)
    is_forensic_investigator = any(
        k in cid_low for k in ("caleb", "marcus", "eleanor", "counsel", "resident", "detective", "auditor", "engineer", "investigator", "lawyer")
    )
    is_antagonist = any(
        k in cid_low for k in ("ethan", "chloe", "evelyn", "graham", "director", "cole", "vp", "billing", "manager", "warden", "supervisor", "antagonist", "rival", "mistress", "ex-husband", "ungrateful")
    )
    is_titan_authority = (
        any(k in cid_low for k in ("walter", "victor", "thomas", "julian", "chairman", "founder", "admiral", "chief justice", "billionaire", "owner", "uncle"))
        and not is_forensic_investigator
        and not is_antagonist
    )
    is_empathetic_advocate = any(
        k in cid_low for k in ("elena", "clara", "wife", "bride", "nurse", "advocate", "mother", "sister", "caregiver", "clerk")
    )

    # 2. Detect Instantaneous Emotional State using strict word-boundary regexes (never matching "wait" inside "waitress"!)
    is_panic_or_collapse = bool(
        re.search(
            r"\b(?:impossible|forgive|sweat\w*|collaps\w*|terminated|arrest\w*|mercy|pale|trembl\w*|stammer\w*|can't\s+breathe|beg\w*|ruined|bankrupt|please\s+wait|don't\s+cancel)\b",
            text_low,
        )
    ) or (is_antagonist and narrative_progress >= 0.72)

    is_sovereign_judgment = bool(
        re.search(
            r"\b(?:charter|endowment|fifty\s+million|\$50|chairman|founded|bylaws|oath|authority|never\s+turn\s+away|i\s+was\s+the\s+man|my\s+restaurant|my\s+hospital|revoke\w*|patent|majority|effective\s+immediately|sign\s+it|get\s+in)\b",
            text_low,
        )
    ) or (is_titan_authority and narrative_progress >= 0.45)

    is_empathetic_plea = bool(
        re.search(
            r"\b(?:patient|dying|human|mercy|family|save|triage|compassion|protect|not\s+safe|don't\s+sign|do\s+not\s+eat|pay\s+rent|anniversary|five\s+years|pregnant|sacrific\w*|tears?|heart)\b",
            text_low,
        )
    )

    is_forensic_epiphany = bool(
        re.search(
            r"\b(?:ledger|signature|records?|vitals|tamponade|proof|verify|confirmed|look\s+at\s+this|audit|invoices?|kickbacks?|divorce\s+papers?|patent|trust|clause|transfer)\b",
            text_low,
        )
    )

    is_cathartic_resolution = narrative_progress >= 0.88 and not is_antagonist

    # 3. Handle Master Establishing Two-Shots (F1) & Closer Confrontation Two-Shots (F2/F3/F4)
    if not is_single_speaker_mcu:
        if is_floor_emergency:
            return {
                "emotion_mode": "LIFE_OR_DEATH_TRIAGE_URGENCY",
                "framing": (
                    "45-degree High-Angle 35mm Anamorphic Medium-Wide Triage Shot f/4 deep-focus angled down toward "
                    f"the floor stage capturing {character_name}'s dramatic physical turn"
                ),
                "movement": (
                    "Kinetic urgent Steadicam push-in with fluid 3D parallax tracking the floor confrontation"
                ),
                "camera_fx_preset": "triage_urgent_kinetic_track",
            }
        if beat_slot == 0:
            if is_cathartic_resolution:
                return {
                    "emotion_mode": "CATHARTIC_VINDICATION_RESOLUTION",
                    "framing": (
                        "Warm Golden-Hour 35mm Anamorphic Medium-Wide Master Shot f/4 deep-focus with slight -5 degree heroic upward angle "
                        f"framing {character_name} and the sunlit architectural space with tack-sharp faces"
                    ),
                    "movement": (
                        "Smooth crane pull-back and gentle Steadicam glide revealing the vindicated room atmosphere"
                    ),
                    "camera_fx_preset": "cathartic_crane_pullback",
                }
            if is_titan_authority:
                return {
                    "emotion_mode": "SOVEREIGN_MORAL_AUTHORITY",
                    "framing": (
                        "35mm Anamorphic Medium-Wide Master Shot f/4 deep-focus from a grounded -6 degree Low-Angle authority perspective "
                        f"anchoring {character_name}'s commanding presence in the architectural space with tack-sharp facial clarity"
                    ),
                    "movement": (
                        f"Smooth fluid Steadicam dolly push-in toward {character_name} with rich foreground-to-background parallax"
                    ),
                    "camera_fx_preset": "low_angle_sovereign_push",
                }
            if is_antagonist and not is_panic_or_collapse:
                return {
                    "emotion_mode": "ARROGANT_BUREAUCRATIC_DOMINANCE",
                    "framing": (
                        "35mm Anamorphic Medium-Wide Master Shot f/4 deep-focus with cold -5 degree power-angle symmetry "
                        f"framing {character_name}'s sharp confrontational stance with tack-sharp facial focus"
                    ),
                    "movement": (
                        "Smooth mechanical lateral dolly glide tracking horizontally with crisp spatial depth"
                    ),
                    "camera_fx_preset": "cold_corporate_lateral_glide",
                }
            return {
                "emotion_mode": "DRAMATIC_SCENE_ESTABLISHING",
                "framing": (
                    "35mm Anamorphic Medium-Wide Master Two-Shot f/4 deep-focus preserving 100% of the attached scene keyframe architecture "
                    f"and {character_name}'s expressive physical staging with tack-sharp faces"
                ),
                "movement": (
                    "Smooth fluid cinema dolly push-in with natural Steadicam breathing preserving the exact room architecture"
                ),
                "camera_fx_preset": "intimate_eye_level_empathy_float",
            }
        else:
            # Closer 50mm Waist-Up Shared Confrontation Two-Shot (F2, F3, or F4): visibly tighter & more fluid than F1!
            return {
                "emotion_mode": "HIGH_STAKES_CONFRONTATION_ORBIT",
                "framing": (
                    "50mm Anamorphic f/2.8 Power-Axis Waist-Up Medium Two-Shot framing both characters closer in shared emotional tension, "
                    f"preserving 100% of the room architecture and positions while highlighting both faces as {character_name} confronts the partner"
                ),
                "movement": (
                    "Smooth 12-degree circular arc-orbit dolly glide with subtle Steadicam push-in keeping both characters alive in shared frame"
                ),
                "camera_fx_preset": "confrontation_arc_orbit",
            }

    # 4. Single-Speaker Emotional Close-Ups (MCU — 85mm f/2.0 Fluid Cinema Portrait Coverage, ZERO stiff static tripod!)
    if is_titan_authority:
        if is_sovereign_judgment or narrative_progress >= 0.40:
            return {
                "emotion_mode": "SOVEREIGN_MORAL_AUTHORITY",
                "framing": (
                    f"85mm f/2.0 cinema portrait lens Heroic -6 Degree Low-Angle Open 3/4 {rev_tag}Chest-to-Head Medium Close-Up "
                    f"framing {character_name} against creamy shallow depth-of-field background bokeh with tack-sharp focus on both eyes"
                ),
                "movement": (
                    f"Smooth -6 degree low-angle sovereign dolly push-in toward {character_name} accentuating commanding facial authority"
                ),
                "camera_fx_preset": "low_angle_sovereign_push",
            }
        return {
            "emotion_mode": "QUIET_MAGNETIC_OBSERVATION",
            "framing": (
                f"85mm f/2.0 Intimate True Eye-Level Open 3/4 {rev_tag}Chest-to-Head Medium Close-Up "
                f"framing {character_name} against creamy shallow depth-of-field background bokeh with tack-sharp facial focus"
            ),
            "movement": (
                f"Subtle breathing Steadicam float with gentle slow push-in capturing {character_name}'s living micro-expressions"
            ),
            "camera_fx_preset": "intimate_eye_level_empathy_float",
        }

    if is_antagonist:
        if is_panic_or_collapse:
            return {
                "emotion_mode": "GUILT_PANIC_INSTITUTIONAL_COLLAPSE",
                "framing": (
                    f"85mm f/2.0 cinema portrait lens Psychological +16 Degree High-Angle Open 3/4 {rev_tag}Chest-to-Head Medium Close-Up "
                    f"framing {character_name} against shallow depth-of-field background bokeh with tack-sharp focus on both eyes"
                ),
                "movement": (
                    f"Tense handheld micro-tremor vertigo push-in capturing {character_name}'s unravelling panic and trembling jaw"
                ),
                "camera_fx_preset": "panic_high_angle_handheld_tremor",
            }
        return {
            "emotion_mode": "ARROGANT_BUREAUCRATIC_DOMINANCE",
            "framing": (
                f"85mm f/2.0 Cold -5 Degree Power-Angle Open 3/4 {rev_tag}Chest-to-Head Medium Close-Up "
                f"framing {character_name} against shallow depth-of-field background bokeh with tack-sharp facial clarity"
            ),
            "movement": (
                f"Smooth clinical lateral dolly glide across {character_name} highlighting sharp status arrogance and smirking eyes"
            ),
            "camera_fx_preset": "cold_corporate_lateral_glide",
        }

    if is_forensic_investigator or (is_forensic_epiphany and not is_empathetic_advocate):
        return {
            "emotion_mode": "FORENSIC_EPIPHANY_SHOCK_REALIZATION",
            "framing": (
                f"85mm f/2.0 3/4 Investigative Profile Open {rev_tag}Chest-to-Head Medium Close-Up "
                f"framing {character_name} against shallow depth-of-field background bokeh with tack-sharp focus on both eyes"
            ),
            "movement": (
                f"Smooth epiphany dolly push-in locking onto {character_name}'s sudden realization and incisive delivery"
            ),
            "camera_fx_preset": "forensic_revelation_snap_push",
        }

    if is_empathetic_advocate or is_empathetic_plea:
        return {
            "emotion_mode": "EMPATHETIC_PLEA_MORAL_COURAGE",
            "framing": (
                f"85mm f/2.0 Intimate True Eye-Level Open 3/4 {rev_tag}Chest-to-Head Medium Close-Up "
                f"framing {character_name} against warm shallow depth-of-field background bokeh with glistening catchlights in both eyes"
            ),
            "movement": (
                f"Intimate breathing Steadicam float and gentle empathy push-in capturing every trembling blink and raw emotion on {character_name}'s face"
            ),
            "camera_fx_preset": "intimate_eye_level_empathy_float",
        }

    return {
        "emotion_mode": "FOCUSED_DRAMATIC_INTENSITY",
        "framing": (
            f"85mm f/2.0 Intimate True Eye-Level Open 3/4 {rev_tag}Chest-to-Head Medium Close-Up "
            f"framing {character_name} against shallow depth-of-field background bokeh with tack-sharp focus on both eyes"
        ),
        "movement": (
            f"Smooth fluid Steadicam slow push-in capturing {character_name}'s expressive brow, breathing, and emotional vocal delivery"
        ),
        "camera_fx_preset": "low_angle_sovereign_push",
    }
