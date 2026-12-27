"""
Dynamic Short-Film Screenwriter & Multi-Location Episode Architect (`Seeds of Hope` Standard)
=============================================================================================
Replaces rigid 4-character / 4-location static templates with a true per-episode dynamic
dramatic engine designed for high-retention YouTube Short Films (8 to 35 minutes):

1. DYNAMIC PER-EPISODE CAST (`4` to `8` Characters — Never Locked to 4):
   - Organically determines the exact characters required by each episode's story
     (Undercover Protagonist, Honest Whistleblower/Worker, Corrupt Gatekeeper, Conflicted
     Insider/Chef/Supervisor, Trusted Investigator/Security Chief, Secondary Antagonist/Witness).
   - Assigns orthogonal craniofacial bone geometry, ethnicity, age decade, wardrobe, and
     unique Google Flow native voices (`Alnilam`, `Fenrir`, `Charon`, `Algenib`, `Iapetus`,
     `Orus`, `Puck`, `Erinome`, `Aoede`, `Kore`, `Leda`, `Callirrhoe`).

2. DYNAMIC MULTI-LOCATION WORLD PROGRESSION (`6` to `12` Locations — Never Locked to 4):
   - Every act physically moves through real spaces (Exterior Arrival -> Main Floor ->
     Corner Booth/Bay -> Back Kitchen/Supply Room -> Late-Night Bus Stop/Study ->
     Morning SUV Convoy / Boardroom Reckoning).

3. AUTHENTIC `SEEDS OF HOPE` HUMAN DIALOGUE & PHYSICAL CAUSALITY:
   - Concise, emotionally grounded spoken English (`6–13 words` per shot, `5s–6.5s` brisk cuts).
   - Zero robotic legal/medical textbook lectures; every scene turns on physical props and
     human subtext (a folded warning note under a water glass, a rigged vendor contract,
     a free roadside repair, stolen staff transport stipends).

4. HIERARCHICAL 2-PASS AI SCREENWRITING + COMPLETE 5-ACT SCALING:
   - Pass 1 architects the `ShortFilmBlueprint` (dynamic cast + dynamic locations + scene outline).
   - Pass 2 writes shots in compact scene batches so 20–35 minute episodes (`180–300 shots`)
     never hit LLM JSON output truncation limits.
   - Always preserves a 100% complete 5-Act dramatic arc (Hook -> Secret Kindness ->
     Quiet Investigation -> Morning Trap -> Cold Reveal & Karma) at ANY target runtime.
"""

from __future__ import annotations

import math
import os
import re
from pathlib import Path
from typing import Any

import pydantic
from pydantic import BaseModel, Field

from backend.core.character_casting_engine import (
    ALL_FLOW_NATIVE_VOICES,
    enforce_4beat_hollywood_coverage_on_project,
    generate_dynamic_cast_for_episode,
    synthesize_or_enrich_episode_cast,
)
from backend.core.continuity_engine import (
    CharacterBibleEntry,
    ContinuityMode,
    EnvironmentPlateEntry,
    EpisodeProject,
    ShotSpec,
    WorldStateSnapshot,
)


# ==============================================================================
# STRUCTURED SCHEMAS FOR HIERARCHICAL 2-PASS AI SCREENWRITING
# ==============================================================================

class BlueprintCharacterSpec(BaseModel):
    character_id: str = Field(..., description="snake_case unique ID, e.g. 'julian_mercer'")
    name: str = Field(..., description="2-word natural character name, e.g. 'Julian Mercer' or 'Waitress Clara'")
    age: int = Field(..., ge=22, le=74)
    gender: str = Field(..., description="'male' or 'female'")
    role_title: str = Field(..., description="Dramatic role in this specific episode")
    wardrobe: str = Field(..., description="Specific photorealistic outfit locked across the episode")


class BlueprintLocationSpec(BaseModel):
    location_id: str = Field(..., description="snake_case location ID, e.g. 'loc_rainy_valet_canopy'")
    name: str = Field(..., description="Descriptive location name & time of day")
    architectural_layout: str = Field(..., description="Photorealistic architectural materials, foreground/midground/background layout; zero text")
    lighting_key_and_color_temp: str = Field(..., description="Color temperature and practical light sources")
    persistent_objects: list[str] = Field(default_factory=list, description="3 stationary scene props")


class BlueprintSceneBeat(BaseModel):
    scene_key: str = Field(..., description="Unique scene key, e.g. 'S01_RAINY_ENTRANCE_ARRIVAL'")
    act_number: int = Field(..., ge=1, le=5)
    location_id: str = Field(..., description="Must match one of locations.location_id")
    char_a_id: str = Field(..., description="First active character ID in this scene (screen-left)")
    char_b_id: str = Field(..., description="Second active character ID in this scene (screen-right)")
    causal_prop: str = Field(..., description="Specific physical prop driving the scene, e.g. 'folded paper warning note'")
    dramatic_goal: str = Field(..., description="What changes emotionally and causally in this scene")


class ShortFilmBlueprint(BaseModel):
    title: str
    logline: str
    visual_aesthetic: str
    characters: list[BlueprintCharacterSpec] = Field(..., min_length=4, max_length=8)
    locations: list[BlueprintLocationSpec] = Field(..., min_length=5, max_length=12)
    scenes: list[BlueprintSceneBeat] = Field(..., min_length=5)


class GeneratedBeatLine(BaseModel):
    speaker_id: str
    spoken_english: str = Field(
        default="",
        description="Natural American dialogue (1 to 13 words, mixing 1-5w micro-lines with 6-13w subtext lines) OR empty string '' for a silent visual cinema beat",
    )
    physical_action: str = Field(..., description="Concrete visible physical gesture/action with props, no inner thoughts")


class SceneBatchScript(BaseModel):
    scene_key: str
    four_beat_lines: list[GeneratedBeatLine] = Field(..., min_length=4, max_length=4)


class MultiSceneBatchResponse(BaseModel):
    scenes: list[SceneBatchScript]


# ==============================================================================
# SEEDS-OF-HOPE MULTI-ARCHETYPE DRAMATIC BLUEPRINTS (5 TO 6 CHARACTERS, 7 TO 8 LOCATIONS)
# ==============================================================================

def _get_curated_dramatic_archetype(concept_prompt: str, episode_title: str | None = None) -> dict[str, Any] | None:
    """
    Returns an optional generic dramatic template or None so the AI screenwriter
    generates a fresh custom cast, locations, and script directly from concept_prompt.
    """
    low = f"{episode_title or ''} {concept_prompt}".lower()

    if any(k in low for k in ("steak", "restaurant", "waitress", "diner", "kitchen", "nhà hàng", "phục vụ", "bít tết")):
        return {
            "archetype_id": "steakhouse_secret_note",
            "title": episode_title or "Undercover Billionaire Orders Steak At His Own Restaurant — Then Waitress Slips A Note That Froze Him",
            "logline": "When billionaire hospitality founder Julian Mercer visits his flagship steakhouse in a rain-soaked work coat, a corrupt manager humiliates him and orders spoiled beef served—until a trembling waitress slips a handwritten warning under his glass.",
            "aesthetic": "Cinematic American Human Moral Drama, ARRI Alexa Mini LF 35mm & 85mm prime lenses, warm amber steakhouse booths contrasting with cool rain-streaked glass and brushed stainless-steel kitchen prep tables, natural skin pores, zero text",
            "cast_specs": [
                {
                    "character_id": "julian_mercer",
                    "name": "Julian Mercer",
                    "age": 62,
                    "gender": "male",
                    "role_title": "quiet undercover billionaire founder of Mercer Hospitality Group",
                    "wardrobe": "rain-damped faded olive-brown canvas work coat worn over a charcoal flannel button-down shirt and dark work trousers",
                },
                {
                    "character_id": "clara_vance",
                    "name": "Waitress Clara",
                    "age": 31,
                    "gender": "female",
                    "role_title": "honest single-mother waitress working double shifts",
                    "wardrobe": "pale-blue short-sleeve restaurant server dress with a crisp white waist apron and small silver name pin",
                },
                {
                    "character_id": "marcus_sterling",
                    "name": "Manager Marcus",
                    "age": 47,
                    "gender": "male",
                    "role_title": "arrogant corrupt restaurant general manager skimming supplier invoices",
                    "wardrobe": "tailored midnight-navy three-piece executive suit with a crimson silk tie and silver pocket square",
                },
                {
                    "character_id": "chef_mateo",
                    "name": "Chef Mateo",
                    "age": 39,
                    "gender": "male",
                    "role_title": "conflicted veteran sous-chef pressured by management",
                    "wardrobe": "double-breasted white cotton chef coat with rolled sleeves and a charcoal kitchen apron",
                },
                {
                    "character_id": "vanessa_cole",
                    "name": "Hostess Vanessa",
                    "age": 26,
                    "gender": "female",
                    "role_title": "judgmental front-desk maitre d' hostess",
                    "wardrobe": "sleek black tailored hostess blazer over a satin blouse",
                },
                {
                    "character_id": "david_thorne",
                    "name": "Auditor David",
                    "age": 53,
                    "gender": "male",
                    "role_title": "Mercer Group Head of Forensic Audit and Corporate Security",
                    "wardrobe": "structured charcoal wool overcoat over a crisp white dress shirt and slate-grey tie",
                },
            ],
            "locations": [
                ("loc_rainy_canopy", "Aurelia Prime Steakhouse Rain-Streaked Entrance Canopy (07:00 PM)", "Upscale urban steakhouse entrance lobby with warm mahogany double doors, brass umbrella stand, polished travertine floor, and rain-streaked street glass behind", "Warm 3000K brass wall sconces contrasting with cool blue evening rain outside glass doors", ["mahogany entrance doors", "brass hostess podium", "rain-streaked street window"]),
                ("loc_hostess_stand", "Main Dining Room & Velvet Rope Hostess Podium (07:05 PM)", "Plush fine-dining steakhouse floor with white-linen tables, warm amber chandelier glow, dark walnut wainscoting, and a carved mahogany reservation podium", "Warm golden 2900K dining room chandeliers and soft table candle glow", ["mahogany reservation podium", "leather-bound menu folder", "white-linen dining tables"]),
                ("loc_corner_table_12", "Dim Corner Table Twelve Beside the Kitchen Swing Door (07:15 PM)", "Small cramped corner table with white tablecloth, crystal water glass, bread basket, and brushed-brass kitchen swing doors in the soft-focus background", "Low warm amber wall lamp casting intimate shadows across the white tablecloth", ["crystal water glass on white linen", "folded paper warning note", "porcelain dinner plate"]),
                ("loc_stainless_kitchen", "Brushed Stainless-Steel Steakhouse Kitchen Pass (07:25 PM)", "Commercial fine-dining kitchen pass with brushed stainless-steel prep counters, copper heat lamps, hanging cast-iron pans, and stainless shelving", "Crisp 4200K overhead kitchen work lights mixing with warm amber pass-through heat lamps", ["stainless-steel plating counter", "seasoned ribeye platter", "order ticket rail"]),
                ("loc_dry_storage_office", "Glass-Walled Back Office & Supplier Ledger Desk (08:00 PM)", "Compact back-corridor manager office with walnut desk, glowing spreadsheet monitor, stacked meat-supplier invoice binders, and frosted hallway glass", "Cool monitor glow mixing with warm 3200K desk lamp shadows", ["leather supplier invoice binder", "walnut manager desk", "frosted office glass door"]),
                ("loc_rainy_bus_stop", "Rain-Swept Sidewalk Shelter Outside the Restaurant (09:45 PM)", "Wet city sidewalk shelter under glowing streetlamps beside a parked black luxury sedan, rain mist glistening on asphalt", "Moody sodium-amber streetlamp light meeting cool blue night rain reflections", ["wet glass bus shelter bench", "folded umbrella", "parked black executive sedan"]),
                ("loc_morning_briefing_floor", "Sunlit Steakhouse Main Floor Pre-Opening Staff Lineup (09:00 AM Next Morning)", "Spacious fine-dining room in crisp morning sunlight streaming through tall street windows across neatly set white-linen tables", "Crisp 4800K morning daylight streaming across polished walnut wood and white linen", ["head dining table", "black leather audit portfolio", "folded paper warning note"]),
                ("loc_executive_board_dining", "Private Oak Founders' Dining Suite (09:30 AM Reckoning)", "Elegant private dining suite with a long oak table, framed historic founder photographs on wainscot walls, and tall brass-trimmed windows", "Warm morning sunlight balanced with soft architectural ceiling downlights", ["long oak founders table", "new General Manager contract folder", "restaurant master key ring"]),
            ],
            "scenes": [
                # ACT I: Silent Cold Open & Immediate Status Test (Zero Undercover Exposition!)
                ("S01_COLD_OPEN_HOSTESS_SNUB", 1, "loc_rainy_canopy", "julian_mercer", "vanessa_cole", "leather-bound menu", [
                    ("julian_mercer", "", "pushes open the rain-streaked mahogany entrance door in his damp olive work coat and steps quietly into the warm amber lobby as Hostess Vanessa eyes his boots"),
                    ("vanessa_cole", "Soup kitchen is three blocks east, sir. Reservations only tonight.", "looks up from the mahogany hostess podium with a cold dismissive stare"),
                    ("julian_mercer", "Half your tables are empty, miss. I can pay.", "stands calmly before the hostess stand with hands relaxed at his sides"),
                    ("vanessa_cole", "Our dress code protects guests who actually belong in this room.", "closes the leather menu folder sharply against the podium"),
                ]),
                ("S02_MANAGER_CORNER_TABLE", 1, "loc_hostess_stand", "marcus_sterling", "julian_mercer", "reservation tablet", [
                    ("marcus_sterling", "Walk him out to the sidewalk, Vanessa. Look at that coat.", "strides up to the podium adjusting his crimson silk tie with an arrogant smirk"),
                    ("julian_mercer", "Just came in out of the rain for a ribeye.", "turns toward Marcus with quiet observant composure"),
                    ("marcus_sterling", "Stick him by the kitchen swing door. Cash upfront.", "points dismissively toward the cramped dim corner beside the service doors"),
                    ("julian_mercer", "Cash is fine.", "places crisp bills onto the mahogany stand without breaking eye contact"),
                ]),
                # ACT II: Kindness & Behind-Closed-Doors Corruption
                ("S03_CLARA_WARM_WELCOME", 2, "loc_corner_table_12", "clara_vance", "julian_mercer", "crystal water glass", [
                    ("clara_vance", "Sorry about the draft by this door, sir. Warm bread's on me.", "sets a crystal water glass and warm bread basket gently onto Table Twelve"),
                    ("julian_mercer", "You're the first person here to look me in the eye, Clara.", "glances at her small silver name pin and nods with quiet warmth"),
                    ("clara_vance", "Everyone hungry deserves the same respect at my tables.", "writes his order neatly on her small server notepad"),
                    ("julian_mercer", "Medium rare ribeye, please. No rush tonight.", "hands back the menu with a gentle understated nod"),
                ]),
                ("S04_KITCHEN_SPOILED_MEAT_ORDER", 2, "loc_stainless_kitchen", "marcus_sterling", "chef_mateo", "graying ribeye tray", [
                    ("marcus_sterling", "Don't waste prime ribeye on Table Twelve. Sear Tuesday's expired tray.", "pushes a stainless tray of dull beef across the brushed-steel kitchen pass"),
                    ("chef_mateo", "Marcus, that batch turned sour! You'll put an old man in the ER.", "steps back from the steel counter frowning deeply at the tray"),
                    ("marcus_sterling", "Drown it in peppercorn sauce or pack your knives tonight.", "leans across the pass lowering his voice to a cold threat"),
                    ("chef_mateo", "", "stares down at the steel tongs under the copper heat lamp with his jaw clenched in silent dread"),
                ]),
                ("S05_CLARA_OVERHEARS_AND_WRITES_NOTE", 2, "loc_stainless_kitchen", "clara_vance", "marcus_sterling", "folded paper receipt", [
                    ("clara_vance", "Mr. Sterling, I can't serve spoiled meat. Let me comp a fresh cut.", "steps into the kitchen pass gripping her order pad tightly"),
                    ("marcus_sterling", "Touch that cooler and you're fired before Friday's rent is due.", "turns sharply on Clara pointing toward the dining room swing door"),
                    ("clara_vance", "Yes, sir.", "lowers her gaze while discreetly tearing a blank slip from her receipt pad"),
                    ("marcus_sterling", "Plate it fast. Corporate arrives at nine sharp tomorrow morning.", "adjusts his French cuffs smugly and walks toward his glass office"),
                ]),
                ("S06_THE_NOTE_SLIPPED_AT_TABLE_12", 2, "loc_corner_table_12", "clara_vance", "julian_mercer", "handwritten warning note", [
                    ("clara_vance", "Please look under your water glass before taking a bite, sir.", "sets the porcelain plate down and slips a tiny folded note beneath his crystal glass"),
                    ("julian_mercer", "Clara? Your hands are shaking.", "watches her pale face as she glances nervously toward the back corridor"),
                    ("clara_vance", "Don't eat it. Please just walk out—I need this job.", "whispers barely above room tone before stepping quickly away"),
                    ("julian_mercer", "", "unfolds the small penciled note low against the white linen tablecloth, his expression freezing in complete silence"),
                ]),
                # ACT III: Quiet Investigation & Midpoint Identity Reveal
                ("S07_CHEF_MATEO_INVOICE_PROOF", 3, "loc_dry_storage_office", "chef_mateo", "clara_vance", "supplier invoice binder", [
                    ("chef_mateo", "He left cash on the linen and walked out untouched. Good.", "meets Clara outside the back storage corridor holding a thick supplier binder"),
                    ("clara_vance", "Right doesn't pay rent, Mateo, but I couldn't poison him.", "folds her white apron with trembling fingers in the dim hallway"),
                    ("chef_mateo", "Take these duplicate meat invoices. Marcus skimmed eighty grand this quarter.", "presses a folded supplier ledger copy firmly into Clara's palm"),
                    ("clara_vance", "", "tucks the folded invoice sheet deep into her apron pocket and nods once in silent resolve"),
                ]),
                ("S08_RAINY_SEDAN_FOUNDER_REVEAL", 3, "loc_rainy_bus_stop", "david_thorne", "julian_mercer", "folded warning note", [
                    ("david_thorne", "Mr. Mercer, that waitress just walked six blocks to the night bus.", "sits beside Julian inside the parked black sedan watching the rain-swept shelter"),
                    ("julian_mercer", "Six words in pencil saved the founder from his own kitchen, David.", "holds Clara's creased warning note beneath the warm cabin map light"),
                    ("david_thorne", "Audit confirmed it. Sterling billed Mercer Group for prime and bought rejected lots.", "hands Julian a leather audit binder showing mismatched supplier signatures"),
                    ("julian_mercer", "Bring the board folder at nine sharp. Nobody warns Marcus.", "closes the leather audit binder quietly, eyes fixed on the steakhouse sign"),
                ]),
                # ACT IV: Morning VIP Trap & Escalation
                ("S09_MORNING_FAKE_WELCOME", 4, "loc_morning_briefing_floor", "marcus_sterling", "vanessa_cole", "champagne welcome tray", [
                    ("marcus_sterling", "Founder Julian Mercer arrives in ten minutes. Every glass spotless!", "paces the sunlit dining room barking orders in his pressed three-piece suit"),
                    ("vanessa_cole", "Clara just clocked in, sir—and Table Twelve left that steak untouched.", "leans in eagerly beside the hostess stand pointing toward Clara"),
                    ("marcus_sterling", "Perfect. Firing dead weight in front of corporate shows discipline.", "straightens his lapels with a cold self-satisfied grin"),
                    ("vanessa_cole", "", "turns toward the tall street windows as black executive sedans pull silently against the morning curb"),
                ]),
                ("S10_MARCUS_HUMILIATES_CLARA_PUBLICLY", 4, "loc_morning_briefing_floor", "marcus_sterling", "clara_vance", "apron and name pin", [
                    ("marcus_sterling", "Apron off, Clara. You cost this dining room a check last night.", "confronts Clara in the center of the sunlit floor before the silent staff"),
                    ("clara_vance", "You ordered spoiled beef served to an older guest. I said no.", "stands tall in her pale-blue server dress with steady composure"),
                    ("marcus_sterling", "Hold on—why is that guy from Table Twelve walking ahead of Audit?", "freezes mid-gesture as Julian steps through the mahogany doors in a tailored overcoat"),
                    ("clara_vance", "Sir... from Table Twelve?", "parts her lips in quiet shock as Auditor David steps respectfully aside for Julian"),
                ]),
                # ACT V: Verbatim Callback Reckoning & 1-Month Epilogue
                ("S11_THE_NOTE_ON_THE_TABLE_REVEAL", 5, "loc_morning_briefing_floor", "julian_mercer", "marcus_sterling", "creased warning note", [
                    ("julian_mercer", "", "walks unhurriedly to the sunlit head table and sets Clara's creased pencil note flat onto the white linen in dead silence"),
                    ("marcus_sterling", "Mr. Mercer?! Sir—if I had known that was you—", "stammers backward, all color draining from his face beside the table"),
                    ("julian_mercer", "Stick him by the kitchen swing door. Cash upfront. Remember?", "places the forged meat-supplier ledger open directly beside the pencil note"),
                    ("marcus_sterling", "Please, Mr. Mercer, let me explain in the office!", "reaches desperately toward the oak chair with shaking hands"),
                ]),
                ("S12_SECURITY_REMOVAL_AND_CHEF_WITNESS", 5, "loc_morning_briefing_floor", "david_thorne", "chef_mateo", "audit portfolio", [
                    ("david_thorne", "Keys and badge on the linen, Mr. Sterling. Fraud unit is waiting.", "steps between Marcus and Julian holding open the signed termination order"),
                    ("chef_mateo", "Every invoice in that binder is real, Mr. Mercer. He threatened us all.", "steps forward from the kitchen doorway holding the backup ledger copy"),
                    ("david_thorne", "Escort Mr. Sterling and Ms. Cole off the premises now.", "gestures firmly toward the front doors as Marcus drops his key ring"),
                    ("chef_mateo", "We'll scrub this kitchen clean today, Chef.", "nods respectfully to Julian with restored pride"),
                ]),
                ("S13_ONE_MONTH_LATER_EPILOGUE", 5, "loc_executive_board_dining", "julian_mercer", "clara_vance", "General Manager contract", [
                    ("clara_vance", "One month in, Mr. Mercer, and every table is booked.", "welcomes Julian into the sunlit oak dining suite wearing a tailored navy manager blazer"),
                    ("julian_mercer", "Skills can be taught, Clara. Integrity in the dark cannot.", "slides the permanent General Manager partnership folder across the oak table"),
                    ("clara_vance", "Nobody at these doors will ever be judged by their coat again.", "rests her hand warmly over the brass master key ring"),
                    ("julian_mercer", "", "raises a crystal water glass toward Clara with a quiet proud smile as warm morning sunlight fills the dining room"),
                ]),
            ],
        }

    if any(k in low for k in ("cleaning lady", "cleaner", "don't sign", "contract", "boardroom", "lao công", "hợp đồng")):
        return {
            "archetype_id": "cleaning_lady_contract_warning",
            "title": episode_title or "Cleaning Lady Whispered To The Billionaire 'Don't Sign That' — What He Did Next Stunned The Entire Board",
            "logline": "Moments before signing an $80 million acquisition late at night, billionaire CEO Damon Whitmore notices the night-shift cleaning lady staring at Page 14—and her whispered four-word warning unmasks a betrayal inside his own boardroom.",
            "aesthetic": "Cinematic Corporate Thriller & Human Dignity Drama, ARRI Alexa Mini LF 35mm & 85mm prime lenses, sleek Manhattan skyline glass boardrooms with warm walnut tables and moody evening tungsten accents, natural skin pores, zero text",
            "cast_specs": [
                {"character_id": "damon_whitmore", "name": "Damon Whitmore", "age": 55, "gender": "male", "role_title": "self-made billionaire founder of Whitmore Capital", "wardrobe": "tailored dark-charcoal wool suit jacket worn open over a crisp white dress shirt with loosened navy tie"},
                {"character_id": "rosa_delgado", "name": "Cleaner Rosa", "age": 48, "gender": "female", "role_title": "night-shift office cleaner and former certified forensic auditor", "wardrobe": "practical royal-blue utility zip smock over a neat grey collared shirt with rubber cleaning gloves tucked in pocket"},
                {"character_id": "preston_hayes", "name": "Partner Preston", "age": 44, "gender": "male", "role_title": "scheming Managing Partner orchestrating a hidden debt trap", "wardrobe": "bespoke pinstripe navy three-piece suit with gold collar bar and burgundy tie"},
                {"character_id": "victoria_shaw", "name": "Counsel Victoria", "age": 37, "gender": "female", "role_title": "external shell-company acquisition lawyer in league with Preston", "wardrobe": "sharp ivory designer blazer over a black silk blouse"},
                {"character_id": "hannah_brooks", "name": "Auditor Hannah", "age": 32, "gender": "female", "role_title": "trusted senior compliance investigator at Whitmore Capital", "wardrobe": "slate-grey tailored wool blazer over a pale-blue Oxford blouse"},
            ],
            "locations": [
                ("loc_skyline_boardroom", "42nd-Floor Glass Boardroom Overlooking Night Skyline (08:30 PM)", "Executive glass-walled boardroom with a polished dark walnut conference table, leather chairs, stacked acquisition binders, and city skyline lights outside", "Warm 3200K recessed table downlights contrasting with cool sapphire city skyline glow", ["thick acquisition contract binder", "silver fountain pen", "polished walnut board table"]),
                ("loc_janitor_corridor", "Executive Reception Hallway & Night Cleaning Cart (08:45 PM)", "Quiet marble-and-walnut executive hallway outside the boardroom with a rolling yellow janitor cart and frosted glass partitions", "Soft 3500K evening architectural cove lighting", ["rolling night cleaning cart", "microfiber cloth", "frosted glass partition"]),
                ("loc_preston_corner_office", "Preston's Corner Glass Office (09:00 PM)", "Luxury corner executive office with floor-to-ceiling windows, credenza bar, and glowing laptop screen", "Moody amber desk lamp light against dark evening skyline", ["crystal whiskey decanter", "redline contract draft", "executive leather chair"]),
                ("loc_shredder_supply_room", "Sub-Floor Copy & Document Shredder Room (09:30 PM)", "Enclosed corporate copy room with industrial paper shredder bins, steel shelving, and fluorescent task lamp", "Crisp 4000K overhead utility lamp casting sharp shadows", ["unshredded appendix pages", "blue recycling bin", "industrial document shredder"]),
                ("loc_damon_private_study", "Damon's Quiet Wood-Paneled Founder Study (11:00 PM)", "Warm mahogany-paneled founder study with leather armchairs, brass banker's lamp, and spread-out financial schedules", "Warm golden 2900K brass banker's lamp glow", ["highlighted Page 14 schedule", "brass banker's lamp", "forensic ledger laptop"]),
                ("loc_morning_signing_room", "Sunlit 42nd-Floor Boardroom Full Partner Signing (09:00 AM)", "Glass boardroom flooded with crisp morning sunlight across the long walnut table surrounded by leather chairs", "Crisp 5000K morning daylight across walnut wood and glass", ["unsigned $80M contract", "red compliance audit folder", "executive nameplate"]),
            ],
            "scenes": [
                ("S01_LATE_NIGHT_PRESSURE", 1, "loc_skyline_boardroom", "preston_hayes", "damon_whitmore", "silver fountain pen", [
                    ("preston_hayes", "", "slides the thick acquisition contract and silver fountain pen across the gleaming walnut board table under the night skyline"),
                    ("damon_whitmore", "Eighty million dollars deserves ten quiet minutes without rushing my pen, Preston.", "loosens his tie and flips slowly through the dense financial schedules"),
                    ("preston_hayes", "Wire cutoff is ten sharp. Waiting lets rival funds poach it.", "taps the signature tab impatiently with his gold cufflink gleaming"),
                    ("damon_whitmore", "Leave the binder open. Give me ten minutes.", "waves Preston calmly toward the glass boardroom doors"),
                ]),
                ("S02_CONDESCENSION_IN_HALLWAY", 1, "loc_janitor_corridor", "preston_hayes", "rosa_delgado", "cleaning spray bottle", [
                    ("preston_hayes", "Keep that cart out of the boardroom—and don't touch the table.", "brushes past Cleaner Rosa in the hallway without slowing his stride"),
                    ("rosa_delgado", "Of course, sir.", "steps politely aside gripping the handle of her night cleaning cart"),
                    ("preston_hayes", "People who scrub floors don't belong near eighty-million-dollar paperwork.", "glances back coldly before walking down the corridor"),
                    ("rosa_delgado", "", "pauses beside the hallway recycling bin as her eyes lock onto a torn offshore debt schedule sticking out of the top"),
                ]),
                ("S03_THE_WHISPER_AT_THE_TABLE", 2, "loc_skyline_boardroom", "rosa_delgado", "damon_whitmore", "acquisition contract Page 14", [
                    ("rosa_delgado", "Excuse me, Mr. Whitmore... please don't sign that contract tonight.", "pauses beside the walnut table wiping the credenza, speaking in a quiet urgent whisper"),
                    ("damon_whitmore", "Wait—what did you just say to me, ma'am?", "halts his silver fountain pen half an inch above the signature line"),
                    ("rosa_delgado", "Footnote nine on Page fourteen shifts forty million in hidden Cayman debt onto your firm.", "points briefly without touching the page, eyes darting toward the glass hallway"),
                    ("damon_whitmore", "You spotted an offshore debt swap from three feet away? Who are you?", "stares up at Rosa in complete, silent astonishment"),
                ]),
                ("S04_ROSA_HIDDEN_PAST", 2, "loc_skyline_boardroom", "damon_whitmore", "rosa_delgado", "torn schedule draft", [
                    ("rosa_delgado", "I audited corporate mergers in Bogota for twelve years before moving here.", "pulls the discarded draft page from her smock pocket and sets it beside the binder"),
                    ("damon_whitmore", "This draft page doesn't match the clean version Preston put in front of me.", "compares both sheets side by side, jaw tightening as he sees the swapped numbers"),
                    ("rosa_delgado", "Mr. Hayes told the lawyer you never read past Page Three after eight.", "folds her hands quietly in front of her blue cleaning smock"),
                    ("damon_whitmore", "Show me where the rest of that draft went right now, Rosa.", "closes the contract binder silently without signing a single letter"),
                ]),
                ("S05_SHREDDER_ROOM_APPENDIX", 2, "loc_shredder_supply_room", "rosa_delgado", "damon_whitmore", "unshredded appendix pages", [
                    ("rosa_delgado", "Here—Preston's paralegal jammed the shredder at seven and left the bin unlocked.", "lifts a clipped stack of unshredded Cayman debt pages from the blue copy-room bin"),
                    ("damon_whitmore", "Wire transfer routing straight to Hayes Family Holdings in George Town.", "holds the stamped schedule beneath the crisp overhead utility lamp"),
                    ("rosa_delgado", "If security sees me holding partner files, they'll call the police on me.", "glances anxiously toward the copy-room door"),
                    ("damon_whitmore", "", "places the unshredded appendix inside his suit jacket and gives Rosa a calm, protective nod"),
                ]),
                ("S06_SECRET_COLLUSION_EXPOSED", 3, "loc_preston_corner_office", "victoria_shaw", "preston_hayes", "redline contract draft", [
                    ("victoria_shaw", "Did he sign it, Preston? My Cayman escrow closes at noon sharp.", "paces before the dark glass window holding her leather briefcase"),
                    ("preston_hayes", "He's reading alone right now. Three million clears into our account by lunch.", "pours a glass at the credenza with an arrogant laugh"),
                    ("victoria_shaw", "If compliance ever pulls that original appendix from the shredder bin, we're finished.", "glances tensely toward the hallway door"),
                    ("preston_hayes", "Only the night cleaner has keys to that bin—and she barely speaks.", "raises his glass smugly toward the Manhattan skyline"),
                ]),
                ("S07_MIDNIGHT_FORENSIC_AUDIT", 3, "loc_damon_private_study", "hannah_brooks", "rosa_delgado", "forensic ledger laptop", [
                    ("hannah_brooks", "Mr. Whitmore, she's right. That Cayman creditor belongs to Preston's brother-in-law.", "turns her glowing laptop toward Damon and Rosa under the brass banker's lamp"),
                    ("rosa_delgado", "Clause Twelve triggers the forty-million penalty the second your wire clears.", "traces the exact cross-reference column with quiet precision"),
                    ("hannah_brooks", "Outgoing wires are frozen, and federal fraud counsel joins us at nine sharp.", "types rapidly to lock the firm's treasury authorization"),
                    ("damon_whitmore", "Rosa, hang up that blue smock tonight. Tomorrow morning, you sit beside me.", "looks across the mahogany desk at Rosa with profound respect"),
                ]),
                ("S08_HALLWAY_SAFE_DEPARTURE", 3, "loc_janitor_corridor", "damon_whitmore", "rosa_delgado", "rolling night cleaning cart", [
                    ("rosa_delgado", "I still need to finish mopping the forty-second floor before midnight, sir.", "reaches habitually toward the yellow handle of her night cleaning cart"),
                    ("damon_whitmore", "Your mopping shifts are over, Ms. Delgado. My driver is taking you home.", "places a gentle hand over the cart handle to stop her"),
                    ("rosa_delgado", "Nobody in this building has called me Ms. Delgado in four years.", "blinks back sudden emotion under the soft hallway lights"),
                    ("damon_whitmore", "", "buttons his charcoal suit jacket and gestures respectfully toward the private executive elevator"),
                ]),
                ("S09_MORNING_BOARDROOM_TRAP", 4, "loc_morning_signing_room", "preston_hayes", "victoria_shaw", "unsigned $80M contract", [
                    ("preston_hayes", "Good morning, Damon! Victoria has wire instructions ready for your signed copy.", "stands beaming at the sunlit boardroom table holding out his hand"),
                    ("victoria_shaw", "Why is the night cleaner sitting in a partner's leather chair?", "frowns sharply as Rosa sits composed in a tailored dark navy blazer"),
                    ("preston_hayes", "Damon, is this a joke? Have building services clear the room!", "snaps his fingers impatiently toward the glass doors"),
                    ("damon_whitmore", "Sit down, Preston. Ms. Delgado is presenting Footnote Nine before anyone touches a pen.", "slides the unshredded Cayman debt schedule into the center of the walnut table"),
                ]),
                ("S10_THE_BOARDROOM_RECKONING", 5, "loc_morning_signing_room", "damon_whitmore", "preston_hayes", "red compliance audit folder", [
                    ("rosa_delgado", "Footnote Nine hides forty-two million in defaulted debt routed to Mr. Hayes's trust.", "opens the red compliance folder calmly before Preston and Victoria"),
                    ("preston_hayes", "That's—that's an outdated clerical draft! Victoria, tell him!", "stumbles back into his chair, sweat breaking across his forehead"),
                    ("damon_whitmore", "People who scrub floors don't belong near paperwork. Wasn't that your line?", "stands at the head of the table, voice quiet and devastating"),
                    ("preston_hayes", "", "stares down at his own stamped Cayman wire schedule in paralyzed silence"),
                ]),
                ("S11_COUNSEL_COLLAPSE_AND_REMOVAL", 5, "loc_morning_signing_room", "hannah_brooks", "victoria_shaw", "wire routing printout", [
                    ("hannah_brooks", "Metadata shows your login swapped Page Fourteen at six-forty last night, Counsel.", "sets the timestamped server audit log directly in front of Victoria"),
                    ("victoria_shaw", "Preston promised the founder never checks schedules! I want my attorney!", "snaps her ivory briefcase shut with trembling hands"),
                    ("hannah_brooks", "Federal investigators are waiting by the elevators for both of you right now.", "opens the glass boardroom door as corporate security steps inside"),
                    ("victoria_shaw", "", "lowers her head in disgrace and walks stiffly past the silent boardroom table"),
                ]),
                ("S12_ROSA_VP_APPOINTMENT", 5, "loc_morning_signing_room", "damon_whitmore", "rosa_delgado", "executive nameplate", [
                    ("damon_whitmore", "Whitmore Capital needs eyes that read what crooked partners try to bury.", "places a brushed-brass Senior Forensic Auditor nameplate before Rosa"),
                    ("rosa_delgado", "Mr. Whitmore... my son's surgery bills—this changes our entire life.", "presses a hand to her chest, voice trembling with emotion"),
                    ("damon_whitmore", "Our executive medical plan covers your son today, plus your signing bonus.", "shakes Rosa's hand warmly across the sunlit walnut table"),
                    ("rosa_delgado", "", "smiles through grateful tears beside the sunlit Manhattan skyline as Damon nods with quiet pride"),
                ]),
            ],
        }

    if any(k in low for k in ("mechanic", "garage", "car", "suv", "stranded", "tire", "sửa xe", "gara")):
        return {
            "archetype_id": "roadside_mechanic_ten_suvs",
            "title": episode_title or "Poor Mechanic Fixed A Stranded Old Man's Car For Free — Next Morning, 10 Black SUVs Surrounded His Garage",
            "logline": "Facing eviction by dusk, honest mechanic Eli Carter refuses the last twenty dollars of a stranded elderly driver—unaware the old man owns the largest commercial fleet in the state.",
            "aesthetic": "Cinematic Heartland American Moral Drama, ARRI Alexa Mini LF 35mm & 85mm prime lenses, sunlit weathered brick auto garage with warm golden-hour dust motes and gleaming black executive SUVs, natural skin pores, zero text",
            "cast_specs": [
                {"character_id": "eli_carter", "name": "Mechanic Eli", "age": 29, "gender": "male", "role_title": "honest struggling independent auto mechanic", "wardrobe": "grease-smudged navy cotton mechanic work shirt with rolled sleeves over a white tee and dark canvas work pants"},
                {"character_id": "harold_vance", "name": "Harold Vance", "age": 70, "gender": "male", "role_title": "undercover billionaire founder of Vance National Logistics driving his late wife's vintage sedan", "wardrobe": "simple weathered tan windbreaker over a soft plaid button-down shirt and khaki slacks"},
                {"character_id": "bruce_keller", "name": "Landlord Bruce", "age": 51, "gender": "male", "role_title": "predatory commercial landlord trying to seize Eli's corner garage lot", "wardrobe": "flashy tan linen blazer over a black polo shirt with a heavy gold chain"},
                {"character_id": "maya_carter", "name": "Sister Maya", "age": 24, "gender": "female", "role_title": "Eli's younger sister managing the shop's unpaid ledger", "wardrobe": "olive utility overshirt over a striped cotton top"},
                {"character_id": "director_reid", "name": "Director Reid", "age": 46, "gender": "male", "role_title": "Chief Fleet Operations Officer for Vance Logistics", "wardrobe": "crisp dark-navy corporate suit with silver fleet lapel pin"},
            ],
            "locations": [
                ("loc_highway_shoulder", "Sun-Baked County Highway Shoulder & Steaming Vintage Sedan (02:00 PM)", "Two-lane rural American asphalt highway shoulder bordered by dry grass with a classic dark-blue sedan parked with hood raised", "Bright 5200K afternoon sunlight glinting off chrome bumper and rising radiator wisp", ["raised sedan hood", "steel socket wrench", "plastic water jug"]),
                ("loc_carter_garage_bay", "Carter's Classic Auto Repair Brick Service Bay (03:15 PM)", "Weathered red-brick single-bay neighborhood auto shop with hydraulic lift, red steel tool chest, concrete oil stains, and open roll-up door", "Warm afternoon sunlight slanting through the open garage bay onto steel tools", ["red steel mechanic tool chest", "cracked alternator belt", "vintage dark-blue sedan"]),
                ("loc_garage_office_desk", "Cramped Glass-Partitioned Shop Office & Past-Due Notice Desk (04:30 PM)", "Small cluttered shop office with metal desk, past-due eviction envelope, wall calendar, and parts invoices", "Warm 3200K desk lamp mixing with late-afternoon window light", ["red eviction notice envelope", "shop ledger notebook", "tin cash box"]),
                ("loc_sunset_forecourt", "Golden-Hour Gravel Forecourt Outside Carter's Garage (05:45 PM)", "Gravel garage forecourt beside vintage gas pump island bathed in warm amber sunset light", "Rich 2800K golden-hour sunset casting long shadows across gravel", ["twenty-dollar bill", "repaired sedan keys", "red shop rag"]),
                ("loc_dawn_suv_convoy", "Morning Garage Forecourt Lined With Black Executive SUVs (08:00 AM Next Day)", "Carter's brick garage forecourt surrounded by a row of gleaming black luxury SUVs parked in crisp formation under morning sun", "Crisp 4800K morning sunlight reflecting off polished black SUV hoods", ["row of black luxury SUVs", "leather fleet maintenance contract", "padlock chain"]),
            ],
            "scenes": [
                ("S01_HIGHWAY_BREAKDOWN", 1, "loc_highway_shoulder", "eli_carter", "harold_vance", "steel socket wrench", [
                    ("eli_carter", "", "pulls up onto the sun-baked highway shoulder and walks toward Harold's steaming vintage sedan carrying his red steel socket box"),
                    ("harold_vance", "Two tow shops quoted me six hundred cash just to hook it.", "wipes his brow beside the raised hood in his weathered tan windbreaker"),
                    ("eli_carter", "Alternator bracket snapped clean. Let's roll her half a mile to my bay.", "inspects the belt pulley carefully with grease-stained hands"),
                    ("harold_vance", "Thank you, son. This sedan belonged to my late wife.", "rests a quiet grateful hand on the classic blue fender"),
                ]),
                ("S02_LANDLORD_EVICTION_THREAT", 2, "loc_garage_office_desk", "bruce_keller", "maya_carter", "red eviction notice", [
                    ("bruce_keller", "Eight thousand past due by nine tomorrow, Maya, or my crew padlocks that bay door.", "slaps a red eviction envelope onto the cluttered metal shop desk"),
                    ("maya_carter", "You hiked our rent forty percent because the highway developer wants this corner lot!", "stands behind the desk clutching the shop ledger tightly"),
                    ("bruce_keller", "Charity oil changes don't build empires, sweetheart. Tell your brother to start packing his wrenches.", "smirks over his sunglasses and saunters out toward the forecourt"),
                    ("maya_carter", "Eli, we only have nine hundred left in the tin—you have to charge full labor today.", "turns anxiously toward the open service bay doorway"),
                ]),
                ("S03_FREE_REPAIR_AT_SUNSET", 2, "loc_sunset_forecourt", "harold_vance", "eli_carter", "twenty-dollar bill", [
                    ("harold_vance", "I left my wallet at the hotel, son—all I have in my pocket is forty dollars.", "holds out two worn twenty-dollar bills beside the purring sedan at sunset"),
                    ("eli_carter", "Keep it for gas and supper, Mr. Vance. I welded a spare bracket from my shelf.", "wipes his hands on a red shop rag and gently folds Harold's hand closed"),
                    ("harold_vance", "I heard that man in the tan blazer yelling about your lease. Take something, Eli.", "looks earnestly into Eli's eyes under the golden sunset light"),
                    ("eli_carter", "My dad built this shop on one rule: never squeeze a man stranded on the road.", "hands Harold the polished car keys with a warm, tired smile"),
                ]),
                ("S04_DAWN_PADLOCK_CONFRONTATION", 4, "loc_dawn_suv_convoy", "bruce_keller", "eli_carter", "padlock chain", [
                    ("bruce_keller", "Nine o'clock, Carter! Step away from the roll-up door while I snap this padlock shut.", "walks onto the forecourt rattling a heavy steel chain and brass padlock"),
                    ("eli_carter", "Give us till Friday, Bruce—every tool my father owned is inside that bay.", "stands squarely in front of the garage door alongside Sister Maya"),
                    ("bruce_keller", "Hold on—why are ten black SUVs turning into my lot right now?", "lowers the chain in shock as gleaming black SUVs pull onto the gravel forecourt"),
                    ("maya_carter", "Eli... look who just stepped out of the lead vehicle!", "gasps softly pointing toward the center black SUV"),
                ]),
                ("S05_TEN_SUVS_FLEET_REVEAL", 5, "loc_dawn_suv_convoy", "harold_vance", "bruce_keller", "fleet maintenance contract", [
                    ("harold_vance", "Put that padlock away, Mr. Keller. Vance Logistics bought your commercial mortgage at eight-thirty this morning.", "steps forward in a tailored overcoat beside Director Reid holding the property deed"),
                    ("bruce_keller", "Harold Vance?! Of Vance National Freight? Sir, we can partner on redeveloping this whole corner!", "drops the steel chain onto the gravel, expression flipping into desperate flattery"),
                    ("director_reid", "Your predatory lease defaults are under review, Mr. Keller. Clear off Mr. Carter's driveway.", "hands Bruce the formal mortgage acquisition notice without a smile"),
                    ("harold_vance", "Eli, I run four hundred regional trucks—and I haven't met an honest mechanic in years.", "turns warmly to Eli and Maya holding a thick leather fleet contract"),
                ]),
                ("S06_REGIONAL_FLEET_CONTRACT_PAYOFF", 5, "loc_carter_garage_bay", "harold_vance", "eli_carter", "signed fleet contract", [
                    ("harold_vance", "Three-year exclusive fleet maintenance contract, fifty thousand upfront to expand into three bays.", "places the signed Vance Logistics contract onto Eli's red steel tool chest"),
                    ("eli_carter", "Mr. Vance... yesterday I only welded a twelve-dollar bracket on an old sedan.", "stares at the contract check with Maya holding his arm in tears"),
                    ("harold_vance", "You refused a stranger's last forty dollars on the day you were losing everything.", "clasps Eli's grease-worn hand with deep fatherly respect"),
                    ("maya_carter", "Dad's name stays over that bay door, Eli. We made it.", "smiles through tears in the sunlit brick doorway"),
                ]),
            ],
        }

    if any(k in low for k in ("maid", "20 miles", "cameras", "housekeeper", "mansion", "giúp việc", "camera")):
        return {
            "archetype_id": "maid_walked_twenty_miles",
            "title": episode_title or "Maid Walked 20 Miles To Work Every Day — Billionaire Followed Her And Froze When He Saw Why",
            "logline": "After reviewing his estate's dawn security cameras, widowed tech billionaire Nathan Cross discovers his quiet housekeeper arriving with bleeding blisters—and following her uncovers both a cruel theft inside his home and a heartbreaking sacrifice.",
            "aesthetic": "Cinematic Emotional Human Drama, ARRI Alexa Mini LF 35mm & 85mm prime lenses, sunlit stone estate interiors contrasting with dusty rural county roads and a warm community pediatric clinic, natural skin pores, zero text",
            "cast_specs": [
                {"character_id": "nathan_cross", "name": "Nathan Cross", "age": 48, "gender": "male", "role_title": "quiet observant tech billionaire and estate owner", "wardrobe": "understated navy cashmere crewneck sweater over a white collared shirt and dark slacks"},
                {"character_id": "amara_okafor", "name": "Maid Amara", "age": 33, "gender": "female", "role_title": "devoted estate housekeeper walking miles before dawn", "wardrobe": "classic black short-sleeve housekeeping dress with crisp white collar and white waist apron"},
                {"character_id": "brenda_holt", "name": "Supervisor Brenda", "age": 52, "gender": "female", "role_title": "cruel head estate manager pocketing staff transport allowances", "wardrobe": "burgundy tweed blazer with pearl brooch over a black skirt"},
                {"character_id": "dr_samir_patel", "name": "Dr. Samir", "age": 44, "gender": "male", "role_title": "compassionate community clinic physician", "wardrobe": "white clinical coat over a light-blue dress shirt and dark tie"},
                {"character_id": "liam_brooks", "name": "Security Liam", "age": 40, "gender": "male", "role_title": "Nathan's trusted head of estate security and driver", "wardrobe": "dark charcoal suit with discreet security lapel pin"},
            ],
            "locations": [
                ("loc_estate_monitor_study", "Oak-Paneled Estate Study & Dawn Security Camera Desk (05:45 AM)", "Quiet oak-paneled residential study with wide curved security monitor displaying the iron front gate at dawn", "Soft cool monitor glow meeting warm early-morning desk lamp light", ["curved security monitor", "ceramic coffee mug", "leather household payroll folder"]),
                ("loc_estate_kitchen", "Sunlit Marble Estate Kitchen & Staff Ledger Counter (07:30 AM)", "Grand marble-and-oak estate kitchen with copper cookware, island counter, and staff timecard clipboard", "Crisp 4600K morning sunlight through arched garden windows", ["staff timecard clipboard", "linen polishing cloth", "canvas tote bag"]),
                ("loc_county_road_shoulder", "Dusty Sun-Scorched County Road Shoulder (04:30 PM)", "Long rural two-lane road bordered by tall grass and oak trees with a black SUV observing quietly from a distance", "Warm afternoon golden sunlight across asphalt and dry grass", ["worn canvas tote bag", "scuffed walking flats", "black SUV windshield"]),
                ("loc_community_clinic_lobby", "Modest Community Medical Clinic Reception Desk (05:30 PM)", "Clean modest neighborhood medical clinic reception counter with warm wood trim and payment receipt book", "Warm 3500K indoor clinic lighting", ["clinic receipt book", "cash envelope", "medical treatment chart"]),
                ("loc_estate_morning_hall", "Grand Limestone Estate Entrance Hall (08:30 AM Reckoning)", "Elegant limestone residential entrance hall with sweeping staircase, oak console table, and tall sunlit windows", "Bright morning daylight illuminating limestone floor and oak console", ["stolen transport ledger", "guest cottage keys", "clinic paid-in-full receipt"]),
            ],
            "scenes": [
                ("S01_DAWN_CAMERA_DISCOVERY", 1, "loc_estate_monitor_study", "nathan_cross", "liam_brooks", "security monitor footage", [
                    ("nathan_cross", "", "leans close to the curved oak-study security monitor in pre-dawn silence watching Amara limp slowly up the dark road toward the iron gates"),
                    ("liam_brooks", "Every morning this month, sir—yet Brenda bills six hundred monthly for staff shuttles.", "opens the leather household expense binder with a quiet frown"),
                    ("nathan_cross", "Look at her ankle. She wrapped a bandage outside the gate.", "keeps his eyes fixed on the monitor, jaw tightening"),
                    ("liam_brooks", "Say the word and I pull the bank records.", "stands ready beside the mahogany desk"),
                ]),
                ("S02_BRENDA_KITCHEN_BULLYING", 2, "loc_estate_kitchen", "brenda_holt", "amara_okafor", "staff timecard clipboard", [
                    ("brenda_holt", "Two minutes past six, Amara. I'm docking an hour off Friday's envelope for tardiness.", "taps her pen sharply against the staff clipboard in the sunlit marble kitchen"),
                    ("amara_okafor", "The county bridge was closed for repairs, Ms. Holt. I ran the last two miles.", "stands quietly in her crisp black-and-white apron hiding her sore ankle"),
                    ("brenda_holt", "Complain once to Mr. Cross and I'll replace you before noon. Back to the silver pantry.", "snaps the clipboard shut with a cold domineering glare"),
                    ("amara_okafor", "Yes, ma'am. Everything will shine before Mr. Cross comes downstairs.", "picks up her polishing cloth without a single bitter word"),
                ]),
                ("S03_FOLLOWING_ON_COUNTY_ROAD", 3, "loc_county_road_shoulder", "liam_brooks", "nathan_cross", "canvas tote bag", [
                    ("liam_brooks", "That's mile twelve, Mr. Cross. She bypassed the bus stop completely—she didn't even spend two dollars.", "drives slowly at a respectful distance down the sunlit county road"),
                    ("nathan_cross", "Every dollar I budgeted for staff transport went straight into Brenda's pocket.", "watches through the windshield as Amara shifts her canvas tote bag onto her bruised shoulder"),
                    ("liam_brooks", "Wait—she isn't turning toward the apartments. She's walking into St. Luke's Community Clinic.", "signals gently toward the modest brick clinic ahead"),
                    ("nathan_cross", "Park across the lot, Liam. I need to understand what she's carrying alone.", "unbuckles his seatbelt with quiet solemnity"),
                ]),
                ("S04_CLINIC_TRUTH_REVEALED", 3, "loc_community_clinic_lobby", "nathan_cross", "dr_samir_patel", "clinic receipt book", [
                    ("dr_samir_patel", "Amara walks twenty miles round-trip so every bus dollar goes toward her sister's respiratory therapy.", "speaks softly to Nathan at the quiet clinic counter after Amara steps inside"),
                    ("nathan_cross", "She works ten hours on marble floors at my house and never once asked for an advance.", "looks down at the handwritten clinic receipt log in stunned silence"),
                    ("dr_samir_patel", "Without next week's deposit, we have to transfer her sister to state ward.", "rests his hand sympathetically on the medical chart"),
                    ("nathan_cross", "Put the entire year of treatment on my personal card tonight, Doctor. Zero balance left.", "places his black metal card firmly onto the clinic counter"),
                ]),
                ("S05_ESTATE_HALL_RECKONING", 5, "loc_estate_morning_hall", "nathan_cross", "brenda_holt", "stolen transport ledger", [
                    ("brenda_holt", "Mr. Cross! Amara arrived three minutes late—I already wrote her termination notice for you.", "smiles smugly in the limestone hall holding out a pink slip"),
                    ("nathan_cross", "Funny, Brenda. My bank shows eighteen thousand paid to a shuttle company registered to your husband.", "sets the audited bank ledger onto the oak console table"),
                    ("brenda_holt", "Sir—that was an administrative pooling arrangement—I have worked here six years!", "backs up a step, her composed mask shattering instantly"),
                    ("liam_brooks", "Police fraud detectives are at the gatehouse, Ms. Holt. Leave your estate keys right here.", "steps beside the front doors opening them wide"),
                ]),
                ("S06_AMARA_LIFE_CHANGING_PAYOFF", 5, "loc_estate_morning_hall", "nathan_cross", "amara_okafor", "paid-in-full clinic receipt", [
                    ("nathan_cross", "Your sister's clinic care is paid in full, Amara—and the east garden house is yours.", "hands Amara the stamped clinic receipt and brass cottage keys"),
                    ("amara_okafor", "Mr. Cross... how did you know about St. Luke's? I can't accept a house—", "covers her mouth as tears spill down her cheeks"),
                    ("nathan_cross", "You walked twenty miles a day in silence for family. Now you manage this household.", "offers a warm reassuring nod in the sunlit hall"),
                    ("amara_okafor", "God bless you, sir... my sister gets to come home healthy.", "holds the receipt close to her heart in overwhelming relief"),
                ]),
            ],
        }

    is_ep004_er_romance = any(k in low for k in ("nora", "sabrina", "roman mercer", "ex's birthday", "celebrate his ex", "pay my bill"))
    if not is_ep004_er_romance and any(k in low for k in ("hospital", "triage", "insurance", "billing", "deductible", "surgeon", "bệnh viện", "viện phí", "bác sĩ")) and (
        re.search(r"\b(?:insurance|billing|triage|deductible|endowment|er_denial|walter)\b", low) is not None
        or any(k in low for k in ("viện phí", "bảo hiểm"))
    ):
        return {
            "archetype_id": "hospital_undercover_founder",
            "title": episode_title or "Undercover Hospital Founder Denied At His Own ER — Then Triage Nurse Slipped Him A Wristband That Changed Everything",
            "logline": "Dressed in rain-worn work clothes on the night before a $50 million wing dedication, surgeon-founder Dr. Walter Harrison is humiliated by a bonus-chasing Billing VP—until a brave triage nurse risks termination to treat him.",
            "aesthetic": "Cinematic Contemporary Medical & Human Dignity Drama, ARRI Alexa Mini LF 35mm & 85mm prime lenses, warm walnut-and-marble private hospital lobby contrasting with glass triage cubicles, underground parking, and sunlit boardroom, natural skin pores, zero text",
            "cast_specs": [
                {"character_id": "walter_harrison", "name": "Dr. Walter", "age": 66, "gender": "male", "role_title": "undercover cardiothoracic pioneer and Founding Chairman", "wardrobe": "rain-damped olive canvas work jacket over a burgundy plaid flannel shirt and charcoal trousers"},
                {"character_id": "elena_ramirez", "name": "Nurse Elena", "age": 36, "gender": "female", "role_title": "compassionate night triage charge nurse", "wardrobe": "royal-blue V-neck hospital scrub top under a heather-grey zip cardigan with hospital ID badge"},
                {"character_id": "victor_kane", "name": "Director Victor", "age": 51, "gender": "male", "role_title": "bonus-obsessed Vice President of Hospital Admissions", "wardrobe": "tailored charcoal pinstripe three-piece suit with burgundy silk tie and gold lapel pin"},
                {"character_id": "caleb_reed", "name": "Dr. Caleb", "age": 30, "gender": "male", "role_title": "earnest Chief ER Resident torn between ethics and administration", "wardrobe": "open white clinical coat over navy surgical scrubs"},
                {"character_id": "martha_cole", "name": "Patient Martha", "age": 58, "gender": "female", "role_title": "working-class retired teacher turned away at billing", "wardrobe": "modest beige wool raincoat over a knitted sweater"},
                {"character_id": "claire_bennett", "name": "Counsel Claire", "age": 43, "gender": "female", "role_title": "Foundation General Counsel and Board Secretary", "wardrobe": "structured navy executive blazer over an ivory silk blouse"},
            ],
            "locations": [
                ("loc_rainy_ambulance_canopy", "St. Jude Glass Entrance Canopy in Evening Rain (06:30 PM)", "Modern hospital glass entrance canopy with wet slate walkway, warm interior lobby glow, and rain streaks on sliding doors", "Warm 3200K lobby glow meeting cool evening rain reflections", ["sliding glass entrance doors", "leather foundation portfolio", "wet slate walkway"]),
                ("loc_billing_reception_desk", "Walnut-and-Marble Admissions & Billing Counter (06:45 PM)", "Polished dark walnut and cream marble private admissions counter with brass lamp and payment terminal; zero hospital beds", "Warm 3200K architectural downlights over marble and walnut wood", ["marble billing counter", "credit deposit terminal", "basic insurance card"]),
                ("loc_waiting_chairs_alcove", "ER Lobby Waiting Chairs Alcove (07:00 PM)", "Row of upholstered waiting chairs along walnut-paneled hospital lobby wall near frosted triage doors", "Soft warm 3300K cove lighting", ["charity-care voucher slip", "triage pulse oximeter", "upholstered lobby chairs"]),
                ("loc_side_triage_exam", "Quiet Side Triage Screening Cubicle (07:15 PM)", "Compact clinical triage screening room with blood-pressure cuff station, stainless supply cabinet, and desk; zero operating tables", "Crisp 4100K clinical screening light", ["charity-care wristband", "blood pressure cuff", "denied admissions log"]),
                ("loc_director_glass_office", "VP Victor's Mezzanine Billing Office (08:00 PM)", "Executive hospital mezzanine office with walnut desk, bonus spreadsheet monitor, and framed revenue plaque", "Warm brass desk lamp mixing with cool monitor glow", ["quarterly bonus spreadsheet", "endowment plaque mockup", "walnut executive desk"]),
                ("loc_morning_endowment_boardroom", "Sunlit Foundation Boardroom & Dedication Table (09:00 AM Next Morning)", "Spacious sunlit hospital boardroom with long mahogany table, foundation charter binder, and panoramic windows", "Crisp 4800K morning daylight across mahogany table", ["$50M Endowment Charter", "charity-care wristband", "hospital director badge"]),
            ],
            "scenes": [
                ("S01_COLD_OPEN_ADMISSIONS_SNUB", 1, "loc_billing_reception_desk", "walter_harrison", "victor_kane", "payment terminal", [
                    ("walter_harrison", "", "steps slowly through the rain-streaked glass hospital entrance in his damp olive canvas work jacket toward the warm marble billing counter"),
                    ("victor_kane", "Five thousand upfront for out-of-network screening. County General is across town.", "taps the marble payment terminal coldly while adjusting his gold cufflinks"),
                    ("walter_harrison", "Chest tightness started twenty minutes ago. I have basic coverage.", "places a plain insurance card calmly onto the cream marble counter"),
                    ("victor_kane", "St. Jude is a private center, not a shelter. Step aside.", "flicks the plain card back across the marble without looking up"),
                ]),
                ("S02_MARTHA_TURNED_AWAY", 1, "loc_billing_reception_desk", "victor_kane", "martha_cole", "payment terminal", [
                    ("martha_cole", "Please—my dizziness started an hour ago. My husband taught here thirty years.", "steadies herself against the marble counter edge in her damp beige raincoat"),
                    ("victor_kane", "Policy applies to everyone, ma'am. Clear the counter.", "waves dismissively past Martha toward the lobby doors"),
                    ("walter_harrison", "Sit right here, ma'am. Easy.", "helps Martha gently toward the lobby chair while holding Victor's gaze"),
                    ("victor_kane", "", "checks his wristwatch with a thin cold smirk before turning toward the mezzanine stairs"),
                ]),
                ("S03_VICTOR_DOUBLES_DOWN", 2, "loc_waiting_chairs_alcove", "walter_harrison", "victor_kane", "basic insurance card", [
                    ("walter_harrison", "Your wall charter says no patient in distress gets turned away for deposit.", "stands quietly beside Martha's lobby chair pointing once toward the brass wall plaque"),
                    ("victor_kane", "You're lecturing me in a muddy work coat? Margins keep these lights on.", "pauses on the lower step looking down with open contempt"),
                    ("walter_harrison", "Margins.", "repeats the word quietly while tucking his card into his flannel pocket"),
                    ("victor_kane", "Security clears loiterers at seven, old man.", "walks briskly up toward his glass mezzanine office"),
                ]),
                ("S04_ELENA_SECRET_CHARITY_WRISTBAND", 2, "loc_side_triage_exam", "elena_ramirez", "walter_harrison", "charity-care wristband", [
                    ("elena_ramirez", "Both of you, into Triage Two quietly—I logged my emergency charity code.", "ushers Walter and Martha into the side triage room and clicks on a white wristband"),
                    ("walter_harrison", "Won't Director Kane flag your badge for that, Nurse Elena?", "watches Elena check Martha's pulse with steady practiced hands"),
                    ("elena_ramirez", "Losing my badge beats losing a life.", "places a handwritten log of turned-away patients onto the triage tray"),
                    ("walter_harrison", "", "reads the handwritten rejected-patient log in quiet stillness before folding it into his jacket pocket"),
                ]),
                ("S05_RESIDENT_CONFRONTS_BONUS_SCHEME", 3, "loc_director_glass_office", "caleb_reed", "victor_kane", "bonus spreadsheet", [
                    ("caleb_reed", "Victor, you blocked charity beds all month just to hit your bonus tier!", "sets a printed admissions report onto Victor's walnut mezzanine desk"),
                    ("victor_kane", "That spike is why Chairman Harrison signs fifty million to us at nine!", "leans back in his leather chair smiling with total impunity"),
                    ("caleb_reed", "And putting Nurse Elena on termination notice tonight?", "stares across the walnut desk in his white clinical coat"),
                    ("victor_kane", "She hands in her badge before the Chairman walks in.", "closes his laptop smugly under the warm brass desk lamp"),
                ]),
                ("S06_MORNING_BOARDROOM_REVEAL", 5, "loc_morning_endowment_boardroom", "walter_harrison", "victor_kane", "$50M Endowment Charter", [
                    ("walter_harrison", "", "sits calmly at the head of the sunlit mahogany boardroom table in a tailored charcoal suit, turning the white charity wristband between his fingers"),
                    ("victor_kane", "Counsel Bennett—why is last night's walk-in sitting in the Chairman's chair?!", "stops dead inside the boardroom doorway clutching his welcome folder"),
                    ("claire_bennett", "Mr. Kane, this is Dr. Walter Harrison—Founding Chairman of St. Jude.", "sets the embossed fifty-million-dollar charter binder directly beside Walter"),
                    ("walter_harrison", "Margins keep these lights on. Wasn't that your line, Victor?", "lays the white charity-care wristband flat beside the charter"),
                ]),
                ("S07_ELENA_PROMOTION_EPILOGUE", 5, "loc_morning_endowment_boardroom", "walter_harrison", "elena_ramirez", "Director of Patient Advocacy badge", [
                    ("claire_bennett", "Leave your badge and keys with security on your way out, Mr. Kane.", "slides the signed board dismissal notice across the mahogany table"),
                    ("walter_harrison", "Elena, fifty million stays here if you lead Patient Admissions.", "stands and offers Nurse Elena the new Director of Patient Advocacy badge"),
                    ("elena_ramirez", "Dr. Harrison... I only did my job.", "accepts the badge with quiet emotion beside Dr. Caleb and recovered Martha"),
                    ("walter_harrison", "", "clasps Elena's hand warmly as crisp morning sunlight streams across the boardroom"),
                ]),
            ],
        }

    return None


# ==============================================================================
# SCENE EXPANSION & SHOT SYNTHESIS ENGINE (ANY RUNTIME: 60 TO 320 SHOTS)
# ==============================================================================

_ACT_CONTINUATION_EXCHANGES: dict[int, tuple[tuple[str, str, str, str], ...]] = {
    1: (
        (
            "Funny how a damp coat changes the greeting at this door.",
            "brushes rain droplets calmly off his sleeve",
            "Exclusive floor, sir. Take the corner or step back outside.",
            "straightens lapels with a cold dismissive glance",
        ),
        (
            "I'm not asking for favors.",
            "holds steady eye contact without raising his voice",
            "",
            "glances down at the scuffed boots with an unhidden sneer before turning away",
        ),
        (
            "Thirty seconds at reception tells you who runs a building.",
            "glances quietly around the room taking in every detail",
            "Keep talking and security walks you to the curb.",
            "taps fingers impatiently against the counter edge",
        ),
        (
            "Half this room is empty.",
            "rests one hand calmly beside the counter",
            "",
            "glances past the worn coat with a thin arrogant smirk and turns back to the terminal",
        ),
    ),
    2: (
        (
            "If he sees me talking to you, I'm done tonight.",
            "glances nervously toward the service hallway",
            "You won't lose your job over me. My word.",
            "speaks gently with calm reassuring sincerity",
        ),
        (
            "Staying silent makes you part of it.",
            "steadies trembling fingers against the edge of the apron",
            "",
            "looks down at the small folded slip with quiet, unmistakable respect",
        ),
        (
            "He keeps two sets of books—one for corporate.",
            "lowers voice barely above room tone",
            "Give me the vendor name. I'll handle the rest.",
            "tucks the small paper slip carefully into an inside pocket",
        ),
        (
            "Please don't make a scene tonight.",
            "takes half a step back keeping posture composed",
            "",
            "nods once with quiet resolve while resting a steady hand over the coat pocket",
        ),
    ),
    3: (
        (
            "Eight straight months on these timestamps.",
            "points quietly to the highlighted column on the open page",
            "Every single complaint got buried before reaching upstairs.",
            "turns the page slowly with jaw set firm",
        ),
        (
            "Double shifts in silence—never once asked for help.",
            "looks out through the rain-streaked glass with quiet emotion",
            "",
            "closes the leather audit folder slowly and rests a firm hand on its cover",
        ),
        (
            "Freeze the branch account tonight or wait till nine?",
            "checks phone screen briefly awaiting instructions",
            "Wait till nine. Let him tell his own lie.",
            "gazes steadily ahead under the warm lamp glow",
        ),
        (
            "Three signed witness statements from staff he threatened.",
            "slides the clipped pages neatly into the audit portfolio",
            "",
            "nods once under the warm desk lamp while aligning the signed pages beside the ledger",
        ),
    ),
    4: (
        (
            "Once corporate signs off today, regional VP is mine.",
            "checks wristwatch smugly while pacing the sunlit floor",
            "",
            "watches the front entrance in tense silence as morning traffic gleams outside",
        ),
        (
            "Clear yesterday's troublemaker out before the black cars arrive.",
            "adjusts cuffs sharply with commanding arrogance",
            "",
            "freezes beside the front window as black executive sedans pull silently to the curb",
        ),
        (
            "Stand straight—this visit decides our bonuses!",
            "puts on a rehearsed charming smile facing the doorway",
            "Wait... why is Corporate Security holding the door for HIM?",
            "stares toward the entrance as the room drops dead silent",
        ),
    ),
    5: (
        (
            "Read your own signature at the bottom.",
            "taps the open document once with quiet authority",
            "Sir, please—five minutes in private!",
            "visibly pales while gripping the edge of the table",
        ),
        (
            "You had your chance last night when I was nobody.",
            "stands tall and calm at the head of the room",
            "",
            "lowers head in silent collapse as every employee watches across the sunlit floor",
        ),
        (
            "One night showed me who steals and who protects strangers.",
            "turns away from the disgraced manager toward the honest worker",
            "Thank you for listening when nobody else did, sir.",
            "exhales deeply with visible relief and quiet dignity",
        ),
        (
            "From today on, this floor belongs to someone with integrity.",
            "extends hand warmly across the sunlit room",
            "",
            "steps forward with eyes glistening in quiet gratitude and shakes hands firmly in the warm morning light",
        ),
    ),
}


def _clean_human_line(line: str) -> str:
    """Preserves silent beats (`''`) or trims spoken American lines cleanly up to 24 words without mid-clause chops."""
    txt = re.sub(r"\s+", " ", (line or "").strip().strip('"')).strip()
    if not txt:
        return ""
    words = txt.split()
    if len(words) > 24:
        txt = " ".join(words[:24]).rstrip(",;:-") + "."
    return txt


def _drop_leading_name(action: str, name: str) -> str:
    """The shot text already starts with the character's name, so "Claire pulls" becomes "pulls"."""
    words = action.split()
    names = {part.lower() for part in name.split()}
    while len(words) > 1 and words[0].lower() in names:
        words.pop(0)
    return " ".join(words)


def _estimate_brisk_duration(line: str, is_f1_master: bool = False, is_cold_open: bool = False) -> float:
    """Calibrates natural `Seeds of Hope` cinema shot durations (`3.0s` silent reaction cuts, `6.0s`–`8.0s` spoken)."""
    wc = len((line or "").split())
    if wc == 0:
        return 3.0
    if is_cold_open or wc <= 8:
        return 6.0
    if wc <= 15:
        return 7.0
    return 8.0


def _compile_scenes_into_episode_project(
    *,
    project_id: str,
    concept_prompt: str,
    title: str,
    logline: str,
    aesthetic: str,
    characters_dict: dict[str, CharacterBibleEntry],
    locations_dict: dict[str, EnvironmentPlateEntry],
    raw_scenes: list[tuple[str, int, str, str, str, str, list[tuple[str, str, str]]]],
    shot_count: int,
) -> EpisodeProject:
    """
    Expands or condenses the complete 5-Act `raw_scenes` proportionally to match `shot_count`
    WITHOUT ever dropping Acts 1..5, enforcing:
      - `F1`: 35mm Master Action Two-Shot (`len(character_positions) == 2`)
      - `F2`: 85mm Solo Frontal 3/4 MCU (`len(character_positions) == 1`, zero 'Reverse' / 'off-screen')
      - `F3`: 85mm Solo Frontal 3/4 MCU (`len(character_positions) == 1`, alternating speaker)
      - `F4`: 85mm Solo Frontal 3/4 Reaction/Prop MCU (`len(character_positions) == 1`, alternating speaker)
    """
    target_beats = max(1, math.ceil(max(4, shot_count) / 4))
    n_base = len(raw_scenes)

    expanded_scenes: list[tuple[str, int, str, str, str, str, list[tuple[str, str, str]]]] = []
    if target_beats <= n_base:
        # Proportionally sample across all 5 Acts so beginning, middle, twist, and finale ALL remain intact!
        picked_indices: list[int] = []
        for b_i in range(target_beats):
            idx = min(n_base - 1, round(b_i * (n_base - 1) / max(1, target_beats - 1)))
            if idx not in picked_indices:
                picked_indices.append(idx)
            else:
                for cand in range(n_base):
                    if cand not in picked_indices:
                        picked_indices.append(cand)
                        break
        picked_indices.sort()
        expanded_scenes = [raw_scenes[i] for i in picked_indices]
    else:
        # Distribute multi-beat continuations evenly across scenes for full 20-35 minute short films!
        base_repeats = target_beats // n_base
        extra = target_beats % n_base
        act_counters: dict[int, int] = {}
        for s_idx, sc in enumerate(raw_scenes):
            sc_key, act_no, loc_id, ca_id, cb_id, prop_name, turns = sc
            reps = base_repeats + (1 if s_idx < extra else 0)
            act_pool = _ACT_CONTINUATION_EXCHANGES.get(act_no, _ACT_CONTINUATION_EXCHANGES[2])
            cont_blocks: list[tuple[str, int, str, str, str, str, list[tuple[str, str, str]]]] = []
            for r_i in range(1, reps):
                c1 = act_counters.get(act_no, 0)
                l1, a1, l2, a2 = act_pool[c1 % len(act_pool)]
                act_counters[act_no] = c1 + 1
                c2 = act_counters[act_no]
                l3, a3, l4, a4 = act_pool[c2 % len(act_pool)]
                act_counters[act_no] = c2 + 1
                cont_turns = [
                    (ca_id, l1, f"{a1} near the {prop_name}"),
                    (cb_id, l2, f"{a2} beside the {prop_name}"),
                    (ca_id, l3, f"{a3} while keeping eyes steady"),
                    (cb_id, l4, f"{a4} in quiet response"),
                ]
                cont_blocks.append(
                    (f"{sc_key}_PART{r_i + 1}", act_no, loc_id, ca_id, cb_id, prop_name, cont_turns)
                )
            if s_idx == n_base - 1:
                # Keep the bespoke iconic closing beat as the VERY LAST 4 shots of the film!
                expanded_scenes.extend(cont_blocks)
                expanded_scenes.append(sc)
            else:
                expanded_scenes.append(sc)
                expanded_scenes.extend(cont_blocks)

    shots: list[ShotSpec] = []
    seq = 0
    for sc_key, _act_no, loc_id, ca_id, cb_id, prop_name, turns in expanded_scenes:
        if seq >= shot_count:
            break
        ca = characters_dict.get(ca_id) or next(iter(characters_dict.values()))
        cb = characters_dict.get(cb_id) or list(characters_dict.values())[-1]
        ca_id = ca.character_id
        cb_id = cb.character_id
        loc_entry = locations_dict.get(loc_id) or next(iter(locations_dict.values()))
        loc_id = loc_entry.location_id
        loc_short = loc_entry.name.split("(")[0].strip()

        # Guarantee strict speaker alternation across the 4 beats (`A -> B -> A -> B` or `B -> A -> B -> A`)
        padded_turns = list(turns[:4])
        while len(padded_turns) < 4:
            sp_fill = ca_id if len(padded_turns) % 2 == 0 else cb_id
            padded_turns.append((sp_fill, "Every choice in this room leaves a mark.", "stands with composed focus"))

        fixed_turns: list[tuple[str, str, str]] = []
        prev_sp = ""
        for t_i, (sp_id, sp_line, sp_act) in enumerate(padded_turns):
            if str(sp_id).strip().upper() == "MACRO_INSERT" and t_i >= 1:
                fixed_turns.append(("MACRO_INSERT", "", sp_act.strip().rstrip(".")))
                continue
            if sp_id not in characters_dict:
                sp_id = ca_id if t_i % 2 == 0 else cb_id
            if t_i >= 1 and sp_id == prev_sp:
                sp_id = cb_id if prev_sp == ca_id else ca_id
            prev_sp = sp_id
            fixed_turns.append((sp_id, _clean_human_line(sp_line), sp_act.strip().rstrip(".")))

        for local_b, (sp_id, sp_line, sp_act) in enumerate(fixed_turns):
            if sp_id in characters_dict:
                sp_act = _drop_leading_name(sp_act, characters_dict[sp_id].name)
            if seq >= shot_count:
                break
            seq += 1
            if sp_id == "MACRO_INSERT":
                mode = ContinuityMode.INSERT_DETAIL_CUT
                framing = f"90mm Macro Prop Insert, f/2.8 shallow depth of field inside {loc_short}"
                movement = "Locked-off 90mm macro cinema lens with subtle rack focus"
                chars_pos = {}
                eyelines = {}
                props_map = {}
                action_text = f"In {loc_short}, extreme 90mm macro detail of {sp_act}, zero people and zero human faces in frame"
                snap = WorldStateSnapshot(
                    active_location_id=loc_id,
                    time_of_day_and_weather=loc_entry.name,
                    character_positions=chars_pos,
                    character_held_props=props_map,
                    eyeline_vectors=eyelines,
                    active_props=[prop_name],
                    camera_axis_180_line=sc_key,
                )
                pad_w = 3 if shot_count >= 100 else 2
                shots.append(
                    ShotSpec(
                        shot_id=f"shot_{seq:0{pad_w}d}",
                        sequence_index=seq,
                        continuity_mode=mode,
                        duration_target_sec=4.2,
                        camera_framing_and_lens=framing,
                        camera_movement=movement,
                        primary_single_action=action_text,
                        speaking_character_id=None,
                        spoken_dialogue_en=None,
                        dialogue_turns=[],
                        offscreen_narration_en=None,
                        sound_effects_cues=["tactile prop foley", "clean natural room tone"],
                        transition_in="L_CUT",
                        world_state_start=snap,
                        world_state_end=snap.model_copy(deep=True),
                    )
                )
                continue

            sp_obj = characters_dict[sp_id]
            other_id = cb_id if sp_id == ca_id else ca_id
            other_obj = characters_dict[other_id]

            # Viral 3-S Cold Open Law: Shot 01 (`seq == 1`, `0:00`) MUST NEVER be mute!
            # Guarantee immediate spoken dialogue at 0:00 so the film never opens with awkward dead silence.
            is_cold_open = seq == 1
            if is_cold_open and not sp_line:
                sp_line = "Excuse me—is someone available to look at this right now?"
            is_silent_beat = not bool(sp_line)

            if local_b == 0:
                mode = ContinuityMode.PURE_ACTION if is_silent_beat else ContinuityMode.NEW_SCENE_ESTABLISHING
                framing = f"Medium-wide two-shot, 35mm anamorphic f/4 cinema lens inside {loc_short}"
                movement = "Subtle steady dolly push-in"
                chars_pos = {
                    ca_id: f"positioned on the left in {loc_short} ({sp_act if sp_id == ca_id else 'observing attentively with lips closed'})",
                    cb_id: f"positioned on the right in {loc_short} ({sp_act if sp_id == cb_id else 'watching closely with lips closed'})",
                }
                eyelines = {
                    ca_id: "open 30-degree 3/4 stance angled toward camera-right with both eyes clearly visible",
                    cb_id: "open 30-degree 3/4 stance angled toward camera-left with both eyes clearly visible",
                }
                props_map = {sp_id: prop_name, other_id: "grounded natural posture"}
                action_text = (
                    f"In {loc_short}, {sp_obj.name} {sp_act} in silent visual stillness while {other_obj.name} watches across the space"
                    if is_silent_beat
                    else f"In {loc_short}, {sp_obj.name} {sp_act} while {other_obj.name} stands across in shared two-shot focus"
                )
            else:
                mode = ContinuityMode.PURE_ACTION if is_silent_beat else ContinuityMode.SHOT_REVERSE_SHOT
                is_ca = sp_id == ca_id
                look_side = "30 degrees right-of-lens" if is_ca else "30 degrees left-of-lens"
                stage_third = "left-center third" if is_ca else "right-center third"
                framing = (
                    "Chest-to-Head Reverse 3/4 Medium Close-Up (MCU), 85mm f/2.0 cinema portrait lens, "
                    "single solo subject with both eyes clearly visible"
                )
                movement = "Smooth fluid Steadicam slow push-in with natural breathing"
                chars_pos = {
                    sp_id: f"positioned in the {stage_third} in {loc_short}, {sp_act}"
                }
                eyelines = {
                    sp_id: f"off-camera gaze directed {look_side} with both eyes, nose bridge, and both cheekbones clearly visible"
                }
                props_map = {sp_id: prop_name if local_b == 3 else "grounded natural posture"}
                action_text = (
                    f"{sp_obj.name} {sp_act}, lips gently closed in silent emotional reaction"
                    if is_silent_beat
                    else f"{sp_obj.name} {sp_act}"
                )

            snap = WorldStateSnapshot(
                active_location_id=loc_id,
                time_of_day_and_weather=loc_entry.name,
                character_positions=chars_pos,
                character_held_props=props_map,
                eyeline_vectors=eyelines,
                active_props=[prop_name],
                camera_axis_180_line=sc_key,
            )
            pad_w = 3 if shot_count >= 100 else 2
            shots.append(
                ShotSpec(
                    shot_id=f"shot_{seq:0{pad_w}d}",
                    sequence_index=seq,
                    continuity_mode=mode,
                    duration_target_sec=_estimate_brisk_duration(
                        sp_line,
                        is_f1_master=(local_b == 0),
                        is_cold_open=is_cold_open,
                    ),
                    camera_framing_and_lens=framing,
                    camera_movement=movement,
                    primary_single_action=action_text,
                    speaking_character_id=None if is_silent_beat else sp_id,
                    spoken_dialogue_en=None if is_silent_beat else sp_line,
                    dialogue_turns=[] if is_silent_beat else [{"character_id": sp_id, "line": sp_line}],
                    offscreen_narration_en=None,
                    sound_effects_cues=["clean natural room tone", "subtle clothing movement"],
                    transition_in="CUT",
                    world_state_start=snap,
                    world_state_end=snap.model_copy(deep=True),
                )
            )

    project = EpisodeProject(
        project_id=project_id,
        title=title,
        logline=logline,
        visual_aesthetic_directive=aesthetic,
        characters=characters_dict,
        locations=locations_dict,
        shots=shots,
    )
    return enforce_4beat_hollywood_coverage_on_project(project)


# ==============================================================================
# MAIN ENTRYPOINT: HIERARCHICAL ANTIGRAVITY AI SCREENWRITER + CURATED ARCHETYPES
# ==============================================================================

async def _ask_writer(role: str, prompt: str, schema: type[BaseModel], project_dir: Path) -> Any:
    """
    Get one structured answer from the AI writer.

    Uses the Antigravity CLI (the user's own sign-in) and only falls back to the SDK, which
    needs GEMINI_API_KEY, when the CLI is not installed.
    """
    from backend.core.agy_cli import agy_model, ask_agy, find_agy

    if find_agy() is not None:
        return await ask_agy(f"{role}\n\n{prompt}", schema, model=agy_model("writer"), timeout_sec=600.0)

    from google.antigravity import (
        Agent,
        AgentBehavior,
        BuiltinTools,
        CapabilitiesConfig,
        LocalAgentConfig,
        ModelAPIRetryConfig,
        ModelOutputRetryConfig,
        RetryConfig,
        TemplatedSystemInstructions,
        policy,
    )

    config = LocalAgentConfig(
        system_instructions=TemplatedSystemInstructions(identity=role, sections=[]),
        capabilities=CapabilitiesConfig(
            enable_subagents=False,
            agent_behavior=AgentBehavior.AUTONOMOUS,
            enabled_tools=BuiltinTools.read_only(),
        ),
        retry_config=RetryConfig(
            api_retry=ModelAPIRetryConfig(),
            model_output_retry=ModelOutputRetryConfig(max_retries=2),
        ),
        policies=[policy.allow_all()],
        response_schema=schema,
        workspaces=[str(project_dir)],
    )
    async with Agent(config) as agent:
        response = await agent.chat(prompt)
        answer = await response.structured_output()
        if answer is None:
            answer = await response.text()
    return schema.model_validate_json(answer) if isinstance(answer, str) else schema.model_validate(answer)


async def architect_dynamic_shortfilm_episode(
    *,
    project_id: str,
    concept_prompt: str,
    episode_title: str | None,
    shot_count: int,
    project_dir: Path,
    learned_memory_prompt: str = "",
    event_callback: Any = None,
    notify: Any = None,
) -> EpisodeProject:
    """
    Architects a complete, dynamic '3-S' (`SỐC - SẾN - SEXY PG-13`) Viral Melodrama `EpisodeProject`:
      1. Runs the 2-Pass Hierarchical Antigravity SDK Screenwriter FIRST (`Pass 1: ShortFilmBlueprint`
         -> `Pass 2: Batched Scene Dialogue`) so it dynamically invents high-voltage characters (`5–8`),
         vivid locations (`6–12`), an explosive 0–3s spoken Cold Open hook, tear-jerker emotional stakes,
         and Flow-safe PG-13 romantic/scandal tension for ANY runtime (`60–320` shots).
      2. Falls back to curated dramatic archetypes only when `CSTUDIO_FORCE_CURATED_TEMPLATE=1` or offline.
    """
    force_curated = os.getenv("CSTUDIO_FORCE_CURATED_TEMPLATE", "0").strip() == "1"
    matched_curated = _get_curated_dramatic_archetype(concept_prompt, episode_title)
    is_full_bespoke_screenplay = bool(
        matched_curated
        and (matched_curated.get("is_bespoke_cinema_v3") or len(matched_curated.get("scenes") or []) >= 36)
    )
    curated = matched_curated if (force_curated or is_full_bespoke_screenplay) else None

    # Always prioritize the 2-Pass Hierarchical Antigravity 3-S Viral Melodrama AI Screenwriter first
    if curated is None:
        try:
            target_scene_count = max(6, min(28, math.ceil(max(12, shot_count) / 4)))
            writer_role = (
                "You are the Lead Viral Melodrama Showrunner combining ReelShort / DramaBox / ShortMax binge-retention "
                "with 10M+ view US YouTube Drama. You reject dry, polite, textbook workplace scripts and instead architect "
                "addictive '3-S' stories: SỐC (0-3s Scandal/Betrayal/Humiliation Hook + 60s Twists), SẾN (Visceral Tear-Jerker "
                "Sacrifice & Heartbreak), and SEXY (PG-13 High-Heat Romantic Tension, Cheating/Mistress Glamour & Alpha Rescue)."
                "\n\nSTORYTELLING LAWS:\n"
                "1. DYNAMIC CAST & GLAMOUR CONTRAST (5 to 8 characters, 6 to 12 locations): Always include high-voltage relationship chemistry—such as a betrayed spouse/heroine, an arrogant ungrateful ex/director, a seductive gold-digging rival/mistress in glamorous evening wear ('form-fitting crimson off-the-shoulder silk cocktail dress'), and a magnetic secret billionaire/heiress protector.\n"
                "2. EXPLOSIVE 0-3s SPOKEN COLD OPEN (`SỐC`): Scene 1 Beat 1 (Shot 01) MUST open IN MEDIAS RES at peak scandal, caught-in-the-act betrayal, divorce/affair confrontation, or cruel public humiliation with a razor-sharp spoken hook line (NEVER start with a boring silent entrance or polite small talk!).\n"
                "3. VISCERAL TEAR-JERKER STAKES (`SẾN`): Ban dry technical textbook jargon (no watchmaking lectures, corporate bylaws, or accounting trivia). Ground every conflict in bleeding-heart personal sacrifice: a hidden pregnancy, 5 years secretly funding an ungrateful partner, a dying mother's wedding ring, a sick child's surgery, or rain-soaked humiliation rescued under a black umbrella.\n"
                "4. PG-13 SENSUAL & ROMANTIC MAGNETISM (`SEXY` — 100% GOOGLE FLOW SAFE): Build intense romantic/sensual heat using glamorous silhouettes, lingering gazes, catching her firmly by the waist inches from his chest, gently tilting her chin up with two fingers, whispering close to her ear, or exposing a cheating partner emerging from a velvet VIP lounge with a smudged red lipstick collar. NEVER use explicit nudity/NSFW/graphic-violence words ('naked', 'lingerie', 'sex', 'bed', 'slap', 'blood') so Google Flow never rejects a frame.\n"
                "5. 5-ACT DOUBLE-REVERSAL ARC: Act 1 Scandalous Betrayal & Public Humiliation -> Act 2 Tear-Jerker Sacrifice & Intimate Protector Chemistry -> Act 3 Seductive Rival Escalation & Secret Billionaire Investigation -> Act 4 Glamorous VIP Gala/Boardroom Trap -> Act 5 Public Kneeling Regret & Ice-Cold Karma Callback."
                f"\n\nSTUDIO MEMORY:\n{learned_memory_prompt or 'Zero defects.'}"
            )

            bp_prompt = (
                f"Design an ultra-addictive '3-S' (`SỐC - SẾN - SEXY/ROMANTIC BETRAYAL`) `ShortFilmBlueprint` for episode `{project_id}`.\n"
                f"User Concept: {concept_prompt}\n"
                f"Optional Title: {episode_title or 'Invent a viral 10M-view ReelShort/YouTube scandal-and-karma title'}\n"
                f"Create 5 to 7 high-contrast characters (with magnetic/glamorous PG-13 Flow-safe wardrobes), 6 to 10 vivid locations, "
                f"and exactly {target_scene_count} escalating scenes spanning Acts 1 through 5."
            )
            bp = await _ask_writer(writer_role, bp_prompt, ShortFilmBlueprint, project_dir)

            # Pass 2: Write high-heat, emotional, razor-sharp 6-14 word American dialogue in batches of 6 scenes
            scene_lines_map: dict[str, list[tuple[str, str, str]]] = {}
            dialogue_role = (
                "You are the Lead Dialogue & Sensual-Tension Writer for ReelShort / Viral US Melodrama. "
                "Every spoken line must sting with status cruelty, tear-jerker heartbreak, seductive provocation, or ice-cold billionaire dominance."
            )

            for b_start in range(0, len(bp.scenes), 6):
                chunk = bp.scenes[b_start : b_start + 6]
                chunk_desc = "\n".join(
                    f"- {s.scene_key} (Act {s.act_number}, loc={s.location_id}, char_a={s.char_a_id}, char_b={s.char_b_id}, prop={s.causal_prop}): {s.dramatic_goal}"
                    for s in chunk
                )
                batch_prompt = (
                    f"Episode: {bp.title}\n"
                    f"Write 4 alternating beats (`char_a` -> `char_b` -> `char_a` -> `char_b`) for each scene below.\n"
                    f"VIRAL 3-S DIALOGUE & ACTION RULES:\n"
                    f"- Scene 1 Beat 1 (`b_start == 0`, Shot 01) MUST have an explosive 8-to-15-word spoken shock/betrayal/humiliation hook (`spoken_english` MUST NOT be empty!).\n"
                    f"- Ban boring technical/workplace lectures! Make lines cut deep emotionally: shameless affair/gold-digger taunts, trembling heartbreak, protective waist-catch / chin-tilt intimacy, and devastating billionaire reveals.\n"
                    f"- Keep spoken lines punchy (5 to 14 words) and leave at most 1 silent high-tension visual reaction/chemistry beat (`spoken_english=''`) every 2-3 scenes.\n"
                    f"- Keep `physical_action` concrete, sensual/dramatic, and 100% Google Flow PG-13 safe (no 'naked', 'lingerie', 'sex', 'slap', 'blood').\n"
                    f"- Every `physical_action` must visibly CHANGE something (a step, a turn, a prop raised or put down, a hand withdrawn). Never write someone just standing, watching, staring or listening, and never reuse an action.\n"
                    f"Scenes:\n{chunk_desc}"
                )
                parsed_batch = await _ask_writer(dialogue_role, batch_prompt, MultiSceneBatchResponse, project_dir)
                for sc_item in parsed_batch.scenes:
                    scene_lines_map[sc_item.scene_key] = [
                        (ln.speaker_id, ln.spoken_english, ln.physical_action)
                        for ln in sc_item.four_beat_lines[:4]
                    ]

            characters_dict = generate_dynamic_cast_for_episode(
                project_id=project_id,
                concept_prompt=concept_prompt,
                role_specs=[c.model_dump() for c in bp.characters],
            )
            locations_dict = {
                loc.location_id: EnvironmentPlateEntry(
                    location_id=loc.location_id,
                    name=loc.name,
                    architectural_layout=loc.architectural_layout,
                    lighting_key_and_color_temp=loc.lighting_key_and_color_temp,
                    persistent_objects=loc.persistent_objects[:4] or ["natural architectural fixtures"],
                )
                for loc in bp.locations
            }
            raw_scenes = []
            for s in bp.scenes:
                turns = scene_lines_map.get(s.scene_key) or [
                    (s.char_a_id, "Take a closer look before you make that call.", f"reaches quietly toward the {s.causal_prop}"),
                    (s.char_b_id, "You have ten seconds to explain why you're still standing here.", "narrows eyes across the room"),
                    (s.char_a_id, "People show who they really are when they think nobody matters.", f"holds the {s.causal_prop} steady"),
                    (s.char_b_id, "Wait a second... where did you get that file?", "freezes in sudden realization"),
                ]
                raw_scenes.append((s.scene_key, s.act_number, s.location_id, s.char_a_id, s.char_b_id, s.causal_prop, turns))

            return _compile_scenes_into_episode_project(
                project_id=project_id,
                concept_prompt=concept_prompt,
                title=bp.title,
                logline=bp.logline,
                aesthetic=bp.visual_aesthetic,
                characters_dict=characters_dict,
                locations_dict=locations_dict,
                raw_scenes=raw_scenes,
                shot_count=shot_count,
            )
        except Exception as exc:
            # Fall back to a canned script, but say so: silence here made every film a template.
            if notify is not None:
                await notify(
                    "screenwriter_fallback_template",
                    f"AI screenwriter FAILED ({type(exc).__name__}: {str(exc)[:300]}). Using a canned template script instead.",
                )
            curated = (
                _get_curated_dramatic_archetype(concept_prompt, episode_title)
                or _get_curated_dramatic_archetype("steakhouse waitress secret note", episode_title)
            )

    assert curated is not None
    characters_dict = generate_dynamic_cast_for_episode(
        project_id=project_id,
        concept_prompt=concept_prompt,
        role_specs=curated["cast_specs"],
    )
    locations_dict = {
        loc_tuple[0]: EnvironmentPlateEntry(
            location_id=loc_tuple[0],
            name=loc_tuple[1],
            architectural_layout=loc_tuple[2],
            lighting_key_and_color_temp=loc_tuple[3],
            persistent_objects=loc_tuple[4],
            reverse_wall_left=loc_tuple[5] if len(loc_tuple) > 5 else "",
            reverse_wall_right=loc_tuple[6] if len(loc_tuple) > 6 else "",
        )
        for loc_tuple in curated["locations"]
    }
    return _compile_scenes_into_episode_project(
        project_id=project_id,
        concept_prompt=concept_prompt,
        title=curated["title"],
        logline=curated["logline"],
        aesthetic=curated["aesthetic"],
        characters_dict=characters_dict,
        locations_dict=locations_dict,
        raw_scenes=curated["scenes"],
        shot_count=shot_count,
    )
