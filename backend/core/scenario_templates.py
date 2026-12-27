from __future__ import annotations

from typing import Any

from backend.core.continuity_engine import ContinuityMode


def build_survival_shot_templates(
    scenario_key: str,
    concept_prompt: str,
    shot_count: int,
) -> list[dict[str, Any]]:
    """
    Builds Zero-Glitch, High-Retention Second-Person POV ("You...") Survival Shot Templates.
    Progresses across authentic historical locations and supporting cast members with grounded postures
    so Veo 3.1 / Google Flow Omni achieves >98% QC pass rate on the first render.
    """
    if scenario_key == "alcatraz_1962":
        alcatraz_shots = [
            # SCENE 1 (Shots 01-02): B-Block Cell B-138 & Night Tier Bars (09:30 PM) — Inmate Frank <-> Lieutenant Bergen
            {
                "speaker": "frank_morris",
                "location_id": "loc_cell_b138",
                "scene_key": "S1_CELL_B138",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium close-up 3/4 side-angle cinema lens inside shadowed 1962 Alcatraz Cell B-138",
                "movement": "Slow tense cinema dolly push-in",
                "action": "Standing inside shadowed Cell B-138 in 1962 blue denim prison fatigues, Inmate Frank grips the dark-green vertical iron cell bars with both hands as the cellblock night lamps dim, looking off-frame right down the tier",
                "dialogue": "It is nine-thirty at night on June eleventh, nineteen sixty-two. You are locked inside Cell B-one-thirty-eight on Alcatraz Island, and lights-out just sounded.",
                "cues": ["heavy iron gate clank", "distant bay foghorn"],
                "chars": {"frank_morris": "standing inside shadowed 1962 Alcatraz Cell B-138 gripping the dark-green vertical iron cell bars"},
                "chars_end": {"frank_morris": "leaning close to the green iron cell bars listening down the dimly lit B-Block corridor"},
            },
            {
                "speaker": "guard_bergen",
                "location_id": "loc_cell_b138",
                "scene_key": "S1_CELL_B138",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium close-up 3/4 reverse-angle cinema lens in the dimly lit B-Block cellhouse corridor",
                "movement": "Slow steady lateral tracking shot along the iron bars",
                "action": "Walking slowly along the dimly lit B-Block corridor outside the green iron cell bars in his 1962 charcoal officer coat and peaked cap, Lieutenant Bergen shines a brass flashlight down the concrete walkway while looking off-frame left toward the cells",
                "dialogue": "Every prisoner who tried to saw through these hardened steel front bars was caught within minutes. Tonight, you are not going out the front door.",
                "cues": ["measured leather footsteps on concrete", "low cellblock hum"],
                "chars": {"guard_bergen": "walking night patrol along the dimly lit B-Block corridor outside the green iron cell bars holding a brass flashlight"},
                "chars_end": {"guard_bergen": "pausing beside the green iron cell bars on the B-Block walkway"},
            },
            # SCENE 2 (Shots 03-04): Cell Back Wall & Corroded Sink Vent Grille (09:38 PM) — Inmate Frank <-> Cellmate John
            {
                "speaker": "frank_morris",
                "location_id": "loc_sink_vent",
                "scene_key": "S2_SINK_VENT",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 cinema lens beneath the concrete cell washbasin",
                "movement": "Slow low-angle cinema push-in",
                "action": "Crouching low beneath the porcelain washbasin at the back concrete wall of Cell B-138, Inmate Frank on the left presses a dull metal mess-hall spoon against the salt-crumbled concrete mortar framing the six-by-nine-inch floor vent grille while Cellmate John kneels on the right holding the painted cardboard grille cover",
                "dialogue": "Salt moisture from the bay rotted the concrete around this six-by-nine-inch sink vent. Keep scraping with the metal spoon, Frank—the mortar is giving way!",
                "dialogue_turns": [
                    {
                        "character_id": "frank_morris",
                        "line": "Salt moisture from the bay rotted the concrete around this six-by-nine-inch sink vent.",
                    },
                    {
                        "character_id": "john_anglin",
                        "line": "Keep scraping with the metal spoon, Frank—the mortar is giving way!",
                    },
                ],
                "cues": ["quiet metallic scrape on concrete", "dripping sink faucet"],
                "chars": {
                    "frank_morris": "crouching on the left beneath the concrete cell washbasin holding a metal spoon against the chipped concrete vent edge",
                    "john_anglin": "kneeling on the right beside the concrete sink wall holding the painted cardboard vent cover",
                },
                "chars_end": {
                    "frank_morris": "crouching low on the left by the chipped concrete vent opening under the cell sink",
                    "john_anglin": "steadying the painted cardboard vent cover on the right",
                },
            },
            {
                "speaker": "john_anglin",
                "location_id": "loc_sink_vent",
                "scene_key": "S2_SINK_VENT",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Over-the-shoulder 85mm anamorphic f/2.0 close-up past Inmate Frank's blurred left shoulder beside the concrete cell sink wall",
                "movement": "Subtle lateral tracking shot",
                "action": "Kneeling beside the concrete back wall under the sink past Frank's foreground left shoulder, Cellmate John carefully lifts away the painted grey cardboard fake grille cover on the right to expose the widened dark hole in the wall",
                "dialogue": "Hide the widened vent opening behind this painted cardboard grille until lights-out.",
                "cues": ["cardboard cover sliding", "distant foghorn"],
                "chars": {
                    "frank_morris": "blurred foreground left shoulder silhouette beneath the washbasin",
                    "john_anglin": "kneeling on the right beside the concrete sink wall lifting away the painted cardboard vent cover",
                },
                "chars_end": {
                    "frank_morris": "steady foreground left shoulder silhouette",
                    "john_anglin": "holding the painted cardboard vent cover on the right beside the dark opened hole under the sink",
                },
            },
            # SCENE 3 (Shots 05-06): Cell Iron Cot & Plaster Dummy Decoy (09:45 PM) — Cellmate John <-> Lieutenant Bergen
            {
                "speaker": "john_anglin",
                "location_id": "loc_cot_decoy",
                "scene_key": "S3_COT_DECOY",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium close-up 3/4 side-angle cinema lens beside the narrow steel prison cot",
                "movement": "Slow tense push-in across the shadowed cot",
                "action": "Standing beside the narrow steel cot in the shadowed cell, Cellmate John pulls the dark wool prison blanket smoothly up to the chin of a sculpted plaster dummy head resting on the pillow, looking off-frame right toward the bars",
                "dialogue": "Before you leave your cell, place your sculpted plaster dummy head on the pillow with real human hair swept from the prison barbershop floor.",
                "cues": ["wool blanket rustle", "quiet breathing"],
                "chars": {"john_anglin": "standing beside the narrow steel prison cot adjusting the dark wool blanket over the plaster dummy head on the pillow"},
                "chars_end": {"john_anglin": "stepping back quietly from the steel cot into the cell shadow"},
            },
            {
                "speaker": "guard_bergen",
                "location_id": "loc_cot_decoy",
                "scene_key": "S3_COT_DECOY",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium close-up 3/4 reverse-angle cinema lens outside the green iron cell bars",
                "movement": "Slow lateral dolly past the cell bars",
                "action": "Pausing outside the green iron cell bars in the dim B-Block corridor, Lieutenant Bergen angles his brass flashlight beam briefly toward the shadowed cot and nods slightly before stepping onward, looking off-frame left",
                "dialogue": "At midnight count, that plaster decoy buys you nine hours before the morning siren.",
                "cues": ["slow guard footsteps", "faint key ring clink"],
                "chars": {"guard_bergen": "standing outside the green iron cell bars shining a brass flashlight beam into the shadowed cell"},
                "chars_end": {"guard_bergen": "lowering the brass flashlight and walking onward along the B-Block tier"},
            },
            # SCENE 4 (Shots 07-08): Opened Sink Vent Breach Into Utility Wall (09:52 PM) — Inmate Frank <-> Mechanic Allen
            {
                "speaker": "frank_morris",
                "location_id": "loc_wall_breach",
                "scene_key": "S4_WALL_BREACH",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 cinema lens at the opened concrete crawlspace under the sink",
                "movement": "Slow tense push-in toward the wall breach",
                "action": "Crouching at the opened concrete crawlspace beneath the cell washbasin, Inmate Frank braces one hand on the left on the rough concrete ledge while Mechanic Allen pushes against the concrete vent frame on the right",
                "dialogue": "Exhale completely to flatten your chest and slide shoulders-first through this nine-inch concrete breach. My cement plug hardened too tight, Frank—get into the utility corridor before the guard returns!",
                "dialogue_turns": [
                    {
                        "character_id": "frank_morris",
                        "line": "Exhale completely to flatten your chest and slide shoulders-first through this nine-inch concrete breach.",
                    },
                    {
                        "character_id": "allen_west",
                        "line": "My cement plug hardened too tight, Frank—get into the utility corridor before the guard returns!",
                    },
                ],
                "cues": ["denim fabric against concrete", "deep exhaled breath"],
                "chars": {
                    "frank_morris": "crouching on the left at the opened concrete hole beneath the cell sink bracing his hand on the rough concrete ledge",
                    "allen_west": "kneeling on the right under the cell washbasin bracing both hands against the jammed concrete vent frame",
                },
                "chars_end": {
                    "frank_morris": "leaning shoulders-first on the left into the dark concrete wall breach under the sink",
                    "allen_west": "pushing hard on the right against the stubborn concrete vent frame under the sink",
                },
            },
            {
                "speaker": "allen_west",
                "location_id": "loc_wall_breach",
                "scene_key": "S4_WALL_BREACH",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Over-the-shoulder 85mm anamorphic f/2.0 close-up past Inmate Frank's blurred left shoulder inside the cell under the sink",
                "movement": "Tight tense handheld-style cinema framing",
                "action": "Kneeling under the concrete washbasin past Frank's foreground left shoulder, Mechanic Allen braces both hands on the right against his stubborn cement-wedged vent frame",
                "dialogue": "Do not wait for me—climb the utility shaft now before midnight count!",
                "cues": ["muffled thud on concrete", "tense whispered breathing"],
                "chars": {
                    "frank_morris": "blurred foreground left shoulder silhouette at the wall breach",
                    "allen_west": "kneeling on the right under the cell washbasin bracing both hands against the jammed concrete vent frame",
                },
                "chars_end": {
                    "frank_morris": "steady foreground left shoulder silhouette",
                    "allen_west": "pushing hard on the right against the stubborn concrete vent frame under the sink",
                },
            },
            # SCENE 5 (Shots 09-10): Unlit Utility Pipe Corridor Behind B-Block (10:00 PM) — Inmate Frank <-> Cellmate John
            {
                "speaker": "frank_morris",
                "location_id": "loc_utility_corridor",
                "scene_key": "S5_UTILITY_CORRIDOR",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 cinema lens in the narrow dusty concrete utility corridor",
                "movement": "Slow forward tracking shot between vertical iron pipes",
                "action": "Standing inside the narrow three-foot-wide dusty concrete utility corridor behind the cell walls, Inmate Frank on the left grips a vertical cast-iron water main while Cellmate John on the right hoists the stitched rubber raincoat raft bundle",
                "dialogue": "This unlit three-foot utility corridor behind the cell walls is never patrolled at night. I have the fifty stitched rubber raincoats and the wooden bellows pump—move up the pipe stack!",
                "dialogue_turns": [
                    {
                        "character_id": "frank_morris",
                        "line": "This unlit three-foot utility corridor behind the cell walls is never patrolled at night.",
                    },
                    {
                        "character_id": "john_anglin",
                        "line": "I have the fifty stitched rubber raincoats and the wooden bellows pump—move up the pipe stack!",
                    },
                ],
                "cues": ["water rushing inside iron pipes", "soft boot step on dust"],
                "chars": {
                    "frank_morris": "standing on the left in the narrow dusty concrete utility corridor gripping a vertical cast-iron water pipe",
                    "john_anglin": "standing on the right beside cast-iron plumbing pipes in the utility corridor holding the rolled rubberized raincoat bundle on his shoulder",
                },
                "chars_end": {
                    "frank_morris": "moving forward on the left along the vertical cast-iron water pipes in the dark utility corridor",
                    "john_anglin": "securing the rolled raincoat bundle over his shoulder on the right in the dark utility shaft",
                },
            },
            {
                "speaker": "john_anglin",
                "location_id": "loc_utility_corridor",
                "scene_key": "S5_UTILITY_CORRIDOR",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium close-up 3/4 reverse-angle cinema lens beside the utility plumbing stack",
                "movement": "Subtle lateral pan across the iron pipe stack",
                "action": "Standing beside the vertical stack of cast-iron plumbing pipes in the dusty utility corridor, Cellmate John hoists the heavy rolled rubberized raincoat raft bundle onto his shoulder and steps toward the vertical pipe shaft while looking off-frame left toward Frank",
                "dialogue": "Retrieve the fifty stolen rubber raincoats we sealed together with hot steam pipes, and strap the wooden concertina air pump to your chest.",
                "cues": ["heavy rubberized canvas rustle", "steam pipe hum"],
                "chars": {"john_anglin": "standing beside cast-iron plumbing pipes in the utility corridor holding the rolled rubberized raincoat bundle on his shoulder"},
                "chars_end": {"john_anglin": "stepping to the base of the vertical ventilation pipe shaft with the raincoat bundle secured over his shoulder"},
            },
            # SCENE 6 (Shots 11-12): Thirty-Foot Vertical Ventilation Pipe Shaft (10:08 PM) — Inmate Frank <-> Cellmate John
            {
                "speaker": "frank_morris",
                "location_id": "loc_vent_climb",
                "scene_key": "S6_VENT_CLIMB",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium close-up 3/4 side-angle cinema lens inside the vertical iron pipe shaft",
                "movement": "Slow upward tilt along the vertical cast-iron pipe",
                "action": "Bracing both hands firmly on the horizontal iron pipe clamps inside the tall vertical ventilation shaft, Inmate Frank climbs steadily upward toward the faint moonlight above while looking down off-frame right",
                "dialogue": "Now comes the thirty-foot vertical climb up the main ventilation shaft. Keep three points of contact on the iron pipe couplings so you never slip.",
                "cues": ["hands gripping iron pipe", "cold wind draft in shaft"],
                "chars": {"frank_morris": "bracing both hands on vertical cast-iron pipe rungs climbing inside the tall concrete ventilation shaft"},
                "chars_end": {"frank_morris": "pulling himself higher up the vertical cast-iron pipe in the moonlit ventilation shaft"},
            },
            {
                "speaker": "john_anglin",
                "location_id": "loc_vent_climb",
                "scene_key": "S6_VENT_CLIMB",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium close-up 3/4 reverse-angle cinema lens climbing the lower rungs of the vertical utility shaft",
                "movement": "Slow low-angle upward push-in along the iron pipe rungs",
                "action": "Climbing the lower iron pipe rungs of the vertical concrete utility shaft with the rolled raincoat bundle strapped across his back, Cellmate John grips the horizontal iron pipe clamp firmly and looks upward off-frame left as he whispers up the shaft toward Frank",
                "dialogue": "Watch your boots on the loose electrical conduits halfway up! One falling wrench echoing down this concrete shaft will wake the entire cellhouse.",
                "cues": ["faint metallic resonance", "hollow shaft wind"],
                "chars": {"john_anglin": "climbing the lower iron pipe rungs of the vertical concrete utility shaft with the rolled raincoat bundle strapped across his back"},
                "chars_end": {"john_anglin": "pulling himself steadily up the vertical iron pipe shaft toward the roof ventilator housing"},
            },
            # SCENE 7 (Shots 13-14): Top of Roof Ventilator Hood Shaft (10:15 PM) — Cellmate John <-> Inmate Frank
            {
                "speaker": "john_anglin",
                "location_id": "loc_fan_grille",
                "scene_key": "S7_FAN_GRILLE",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium close-up 3/4 side-angle cinema lens beneath the circular steel roof ventilator hood",
                "movement": "Slow tense upward push-in",
                "action": "Bracing himself on the iron ledge at the top of the ventilation shaft beneath the heavy circular steel roof fan housing, Cellmate John grips the iron rim with both hands while looking off-frame right",
                "dialogue": "At the top of the shaft sits the heavy steel roof ventilator hood. We already cut through the main steel rivets and hid the gap with fake soap bolts.",
                "cues": ["creaking sheet metal", "coastal wind howling outside"],
                "chars": {"john_anglin": "standing on the upper iron shaft ledge gripping the rim of the heavy circular steel roof ventilator hood"},
                "chars_end": {"john_anglin": "bracing his hands against the circular steel ventilator hood at the top of the shaft"},
            },
            {
                "speaker": "frank_morris",
                "location_id": "loc_fan_grille",
                "scene_key": "S7_FAN_GRILLE",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium close-up 3/4 reverse-angle cinema lens as the roof ventilator hood lifts open",
                "movement": "Smooth upward cinema tracking shot into the moonlight",
                "action": "Pressing his shoulder and both hands upward against the heavy iron ventilator hood frame, Inmate Frank lifts the steel housing open a few inches as cold silver San Francisco Bay fog swirls in, looking off-frame left",
                "dialogue": "Lift the iron fan hood together on three, and hold the steel rim with both hands so it does not clang back against the roof.",
                "cues": ["heavy iron hood lifting", "rushing San Francisco Bay wind"],
                "chars": {"frank_morris": "pushing upward with his shoulder and hands against the heavy steel roof ventilator hood as night fog enters"},
                "chars_end": {"frank_morris": "holding the lifted steel ventilator hood open under cold silver bay moonlight"},
            },
            # SCENE 8 (Shots 15-16): Dark Night Cellhouse Roof & Watchtower Searchlight (10:22 PM) — Watchtower Guard <-> Inmate Frank
            {
                "speaker": "officer_miller",
                "location_id": "loc_cellhouse_roof",
                "scene_key": "S8_CELLHOUSE_ROOF",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium close-up 3/4 side-angle cinema lens inside the dark nighttime Alcatraz perimeter watchtower",
                "movement": "Slow panning shot following the searchlight housing at night",
                "action": "Standing inside the dark perimeter guard watchtower at 10:22 PM night in his dark navy wool greatcoat and officer cap, Watchtower Guard grips the brass handle of the mounted searchlight and sweeps its warm amber beam across the dark nighttime cellhouse roof, looking off-frame right",
                "dialogue": "The north watchtower searchlight sweeps across the cellhouse roof every forty seconds, leaving a blind shadow behind the raised skylight ridges.",
                "cues": ["searchlight gear hum", "distant bay foghorn"],
                "chars": {"officer_miller": "standing in the dark nighttime perimeter watchtower gripping the brass handle of the glowing amber searchlight against a pitch-black night sky"},
                "chars_end": {"officer_miller": "rotating the brass searchlight housing steadily across the pitch-black night sky"},
            },
            {
                "speaker": "frank_morris",
                "location_id": "loc_cellhouse_roof",
                "scene_key": "S8_CELLHOUSE_ROOF",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium close-up 3/4 reverse-angle cinema lens crouched behind the concrete rooftop ridge at night",
                "movement": "Low-angle tracking shot along the dark nighttime rooftop",
                "action": "Crouching low in the dark shadow behind the raised concrete skylight ridge on the nighttime cellhouse roof with the rolled raincoat bundle on his back, Inmate Frank waits as the distant amber searchlight beam passes through the night air, looking off-frame left",
                "dialogue": "Stay crouched flat behind the concrete roof ridge until the searchlight beam swings past the water tower, then move fast to the kitchen drainpipe.",
                "cues": ["wind sweeping across concrete roof", "distant foghorn"],
                "chars": {"frank_morris": "crouching low behind the raised concrete rooftop skylight ridge at night"},
                "chars_end": {"frank_morris": "rising slightly from behind the concrete roof ridge after the searchlight beam passes"},
            },
            # SCENE 9 (Shots 17-18): Dark Night Exterior North Stone Wall & Kitchen Exhaust Pipe (10:30 PM) — Cellmate John <-> Watchtower Guard
            {
                "speaker": "john_anglin",
                "location_id": "loc_perimeter_pipe",
                "scene_key": "S9_PERIMETER_PIPE",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium close-up 3/4 side-angle cinema lens beside the vertical exterior cast-iron drainpipe at night",
                "movement": "Slow downward tilt along the dark nighttime exterior stone wall",
                "action": "At 10:30 PM pitch-black night, gripping the thick vertical cast-iron kitchen exhaust pipe mounted against the dark shadowed exterior concrete wall of the cellhouse, Cellmate John braces his boots against the iron pipe brackets under the dark night sky while looking off-frame right",
                "dialogue": "Grip the vertical cast-iron drainpipe with your heavy denim jacket sleeves and climb steadily down toward the lower yard.",
                "cues": ["hands gripping iron pipe", "distant bay waves"],

                "chars": {"john_anglin": "gripping the thick vertical cast-iron exhaust pipe on the dark nighttime exterior concrete prison wall under a pitch-black night sky"},
                "chars_end": {"john_anglin": "sliding steadily down the vertical cast-iron drainpipe on the dark nighttime prison wall"},
            },
            {
                "speaker": "officer_miller",
                "location_id": "loc_perimeter_pipe",
                "scene_key": "S9_PERIMETER_PIPE",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium close-up 3/4 reverse-angle cinema lens on the dark nighttime watchtower catwalk",
                "movement": "Slow steady cinema push-in across the dark nighttime catwalk",
                "action": "Standing on the dark nighttime outer iron catwalk of the dockside guard tower at 10:30 PM under a pitch-black night sky in his dark navy greatcoat, Watchtower Guard grips the iron railing and gazes outward across the dark San Francisco Bay night water, facing screen-left",
                "dialogue": "Because the dockside tower guard faces outward toward the bay fog, you can climb right over the twelve-foot chain-link fence in the blind corner.",
                "cues": ["chain-link fence creak", "foghorn across the water"],
                "chars": {"officer_miller": "standing on the dark nighttime guard tower catwalk gripping the iron railing and looking out across the dark bay at 10:30 PM night"},
                "chars_end": {"officer_miller": "watching the dark bay water from the nighttime guard tower railing"},
            },
            # SCENE 10 (Shots 19-20): Rocky North Shoreline & San Francisco Bay Water (10:40 PM) — Inmate Frank <-> Cellmate John
            {
                "speaker": "frank_morris",
                "location_id": "loc_bay_shoreline",
                "scene_key": "S10_BAY_SHORELINE",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium close-up 3/4 side-angle cinema lens on the wet rocky Alcatraz shoreline at night",
                "movement": "Slow cinema tracking shot at the water's edge",
                "action": "Kneeling on the wet rocky shoreline at the water's edge of Alcatraz Island at night, Inmate Frank presses a wooden concertina bellows pump with both hands to finish inflating the dark stitched raincoat raft beside the waves, looking off-frame right",
                "dialogue": "At the rocky north shoreline, pump your stitched raincoat raft full of air with the concertina bellows, never your lungs, to save body heat.",
                "cues": ["bellows air pump hiss", "cold bay waves slapping rocks"],
                "chars": {"frank_morris": "kneeling on the wet rocky Alcatraz shoreline pressing a wooden bellows pump beside the inflated raincoat raft"},
                "chars_end": {"frank_morris": "steadying the inflated dark rubberized raincoat raft at the edge of the dark bay water"},
            },
            {
                "speaker": "john_anglin",
                "location_id": "loc_bay_shoreline",
                "scene_key": "S10_BAY_SHORELINE",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium close-up 3/4 reverse-angle cinema lens aboard the inflated raincoat raft on San Francisco Bay",
                "movement": "Slow atmospheric cinema pull-back across the dark water",
                "action": "Kneeling upright inside the inflated rubberized raincoat raft floating on the dark choppy San Francisco Bay water at night, Cellmate John grips a wooden paddle with both hands as the foggy silhouette of Alcatraz recedes behind him, looking off-frame left",
                "dialogue": "Launch at ten-forty sharp when the slack tide turns north toward Angel Island, and you vanish into San Francisco Bay as a free man.",
                "cues": ["wooden paddle dipping in water", "distant Golden Gate foghorn"],
                "chars": {"john_anglin": "kneeling upright inside the inflated rubberized raincoat raft on dark San Francisco Bay water gripping a wooden paddle"},
                "chars_end": {"john_anglin": "paddling the inflated raincoat raft steadily through the silver San Francisco Bay fog at night"},
            },
        ]
        return alcatraz_shots[:shot_count] if shot_count <= len(alcatraz_shots) else (alcatraz_shots * 2)[:shot_count]

    if scenario_key == "chernobyl_1986":
        chernobyl_shots = [
            {
                "speaker": "anatoly_sitnikov",
                "location_id": "loc_chernobyl_control",
                "scene_key": "S1_CONTROL_ROOM_4",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 lens in 1986 Unit 4 Control Room",
                "movement": "Urgent 35mm handheld-style push-in",
                "action": "In the flickering 1986 Soviet Unit 4 control room as dust falls from the ceiling, Engineer Anatoly Sitnikov braces both hands on the left against the shaking steel control console while Operator Boris Stolyarchuk monitors the red pressure gauges on the right",
                "dialogue": "One-twenty-three AM inside Chernobyl Unit Four—two massive explosions just shook the reactor floor! The control rods are jammed, Anatoly, and the core pressure gauges are completely off the scale!",
                "dialogue_turns": [
                    {
                        "character_id": "anatoly_sitnikov",
                        "line": "One-twenty-three AM inside Chernobyl Unit Four—two massive explosions just shook the reactor floor!",
                    },
                    {
                        "character_id": "boris_stolyarchuk",
                        "line": "The control rods are jammed, Anatoly, and the core pressure gauges are completely off the scale!",
                    },
                ],
                "cues": ["explosion rumble", "alarm bell"],
                "chars": {
                    "anatoly_sitnikov": "standing on the left bracing against shaking control console in 1986 Chernobyl Unit 4 control room",
                    "boris_stolyarchuk": "standing on the right at the 1986 Unit 4 analog control panel checking warning gauges",
                },
                "chars_end": {
                    "anatoly_sitnikov": "stepping along the flickering Unit 4 control console on the left examining red warning gauges",
                    "boris_stolyarchuk": "reaching for the emergency coolant switch on the right",
                },
            },
            {
                "speaker": "boris_stolyarchuk",
                "location_id": "loc_chernobyl_control",
                "scene_key": "S1_CONTROL_ROOM_4",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Over-the-shoulder 85mm anamorphic f/2.0 close-up past Anatoly Sitnikov's blurred left shoulder at the analog control panel",
                "movement": "Slow lateral tracking shot across analog dials",
                "action": "At the beige Soviet analog control panel in Unit 4 past Sitnikov's foreground shoulder on the left, Operator Stolyarchuk reaches across the console on the right to pull down the emergency coolant switch",
                "dialogue": "Your pocket dosimeter reads three point six roentgen only because that is its maximum.",
                "cues": ["analog switch clack", "geiger clicks"],
                "chars": {
                    "anatoly_sitnikov": "blurred foreground left shoulder silhouette facing the control panel",
                    "boris_stolyarchuk": "standing on the right at 1986 Unit 4 analog control panel looking at dosimeter gauges",
                },
                "chars_end": {
                    "anatoly_sitnikov": "turning from the Unit 4 control console on the left toward the corridor exit door",
                    "boris_stolyarchuk": "pulling emergency coolant lever on 1986 Unit 4 analog control panel on the right",
                },
            },
            {
                "speaker": "anatoly_sitnikov",
                "location_id": "loc_chernobyl_corridor",
                "scene_key": "S2_GOLDEN_CORRIDOR",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 lens in the subterranean deaerator steam corridor",
                "movement": "Tense forward tracking shot through steam",
                "action": "Hurrying from the reactor stairwell into the subterranean concrete corridor filled with venting steam, Engineer Sitnikov moves rapidly on the left along the thick inner concrete shielding wall while Lieutenant Pravik checks the airtight steel hatch on the right",
                "dialogue": "Stay behind these thick concrete shielding walls—never step on the black graphite outside. Lock the respirator straps tight and follow this shielded corridor straight to the bunker!",
                "dialogue_turns": [
                    {
                        "character_id": "anatoly_sitnikov",
                        "line": "Stay behind these thick concrete shielding walls—never step on the black graphite outside.",
                    },
                    {
                        "character_id": "firefighter_pravik",
                        "line": "Lock the respirator straps tight and follow this shielded corridor straight to the bunker!",
                    },
                ],
                "cues": ["steam hiss", "heavy footsteps"],
                "chars": {
                    "anatoly_sitnikov": "standing on the left gripping steel coolant pipe in shielded subterranean Chernobyl steam corridor",
                    "firefighter_pravik": "standing on the right gripping heavy steel wheel of the shielded corridor bunker hatch",
                },
                "chars_end": {
                    "anatoly_sitnikov": "bracing against the concrete shielding wall on the left in the steam-filled Chernobyl corridor",
                    "firefighter_pravik": "turning the steel bunker hatch wheel on the right",
                },
            },
            {
                "speaker": "firefighter_pravik",
                "location_id": "loc_chernobyl_corridor",
                "scene_key": "S2_GOLDEN_CORRIDOR",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Over-the-shoulder 85mm anamorphic f/2.0 close-up past Anatoly Sitnikov's blurred left shoulder at the concrete civil defense bunker door",
                "movement": "Slow push-in toward heavy steel bunker door",
                "action": "At the concrete civil defense bunker door inside the shielded corridor, Lieutenant Pravik grips the heavy airtight steel hatch wheel on the right past Sitnikov's foreground left shoulder",
                "dialogue": "Take potassium iodide immediately, discard your contaminated outer coat at the hatch, and evacuate upwind before dawn.",
                "cues": ["distant siren", "heavy steel door clank"],
                "chars": {
                    "anatoly_sitnikov": "blurred foreground left shoulder silhouette in the shielded corridor",
                    "firefighter_pravik": "standing on the right gripping heavy steel wheel of Chernobyl civil defense bunker door",
                },
                "chars_end": {
                    "anatoly_sitnikov": "steady foreground left shoulder silhouette",
                    "firefighter_pravik": "pulling open the concrete civil defense bunker hatch wheel on the right",
                },
            },
        ]
        return chernobyl_shots[:4] if shot_count < 6 else (chernobyl_shots * 5)[:shot_count]

    if scenario_key == "pompeii_79ad":
        pompeii_shots = [
            {
                "speaker": "marcus_valerius",
                "location_id": "loc_pompeii_atrium",
                "scene_key": "S1_VILLA_ATRIUM",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 lens in ash-darkened Roman stone colonnade",
                "movement": "Slow dramatic 35mm push-in through falling ash",
                "action": "In the ash-darkened Roman villa colonnade as grey pumice stones clatter onto the terracotta roof tiles, Marcus Valerius stands on the left shielding his eyes while Livia Sabina stands on the right beside the stone water basin",
                "dialogue": "One o'clock in Pompeii, seventy-nine AD—Mount Vesuvius just turned midday into pitch-black night! Pumice stones are cracking the roof tiles, Marcus—we cannot stay inside this stone villa!",
                "dialogue_turns": [
                    {
                        "character_id": "marcus_valerius",
                        "line": "One o'clock in Pompeii, seventy-nine AD—Mount Vesuvius just turned midday into pitch-black night!",
                    },
                    {
                        "character_id": "livia_sabina",
                        "line": "Pumice stones are cracking the roof tiles, Marcus—we cannot stay inside this stone villa!",
                    },
                ],
                "cues": ["volcanic rumble", "falling pumice"],
                "chars": {
                    "marcus_valerius": "standing on the left in ash-darkened Pompeii villa colonnade shielding eyes from falling pumice",
                    "livia_sabina": "standing on the right beside flickering bronze oil lamp and stone water basin in darkened Roman atrium",
                },
                "chars_end": {
                    "marcus_valerius": "stepping back under the stone colonnade arch on the left as pumice stones rain into the courtyard",
                    "livia_sabina": "dipping a linen cloth into the stone water basin on the right",
                },
            },
            {
                "speaker": "livia_sabina",
                "location_id": "loc_pompeii_atrium",
                "scene_key": "S1_VILLA_ATRIUM",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Over-the-shoulder 85mm anamorphic f/2.0 close-up past Marcus Valerius's blurred left shoulder beside a flickering bronze oil lamp",
                "movement": "Tense lateral tracking shot across Roman atrium",
                "action": "Beside a flickering bronze oil lamp in the darkened Roman atrium past Marcus's foreground left shoulder, Livia Sabina lifts a folded wet linen cloth from the stone water basin on the right",
                "dialogue": "Within six hours, five feet of falling pumice will collapse every roof in Pompeii.",
                "cues": ["falling pumice", "creaking roof timbers"],
                "chars": {
                    "marcus_valerius": "blurred foreground left shoulder silhouette under the Roman colonnade",
                    "livia_sabina": "standing on the right beside flickering bronze oil lamp and stone water basin in darkened Roman atrium",
                },
                "chars_end": {
                    "marcus_valerius": "turning from the colonnade on the left toward the street gate",
                    "livia_sabina": "lifting a water-soaked linen cloth from the basin on the right and turning toward the villa street exit",
                },
            },
            {
                "speaker": "marcus_valerius",
                "location_id": "loc_sea_gate_street",
                "scene_key": "S2_PORTA_STABIA",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 lens at the arched stone Porta Stabia gate",
                "movement": "Urgent forward tracking shot through swirling ash",
                "action": "Arriving at the arched stone Porta Stabia city gate with ash swirling in the torchlight, Marcus Valerius stands on the left tying the wet linen cloth across his mouth while Livia Sabina holds a bronze oil lamp on the right",
                "dialogue": "Tie a thick wool pillow over your head and bind this water-soaked cloth across your mouth. Stay away from the harbor—keep moving south through the Porta Stabia gate!",
                "dialogue_turns": [
                    {
                        "character_id": "marcus_valerius",
                        "line": "Tie a thick wool pillow over your head and bind this water-soaked cloth across your mouth.",
                    },
                    {
                        "character_id": "livia_sabina",
                        "line": "Stay away from the harbor—keep moving south through the Porta Stabia gate!",
                    },
                ],
                "cues": ["wind and ash", "volcanic thunder"],
                "chars": {
                    "marcus_valerius": "standing on the left at arched stone Porta Stabia gate tying wet linen cloth over his nose and mouth",
                    "livia_sabina": "standing on the right at the stone arch of Porta Stabia holding a bronze oil lamp into the ash storm",
                },
                "chars_end": {
                    "marcus_valerius": "bracing his torch on the left at the stone arch of Porta Stabia",
                    "livia_sabina": "raising the bronze oil lamp on the right toward the southern road",
                },
            },
            {
                "speaker": "livia_sabina",
                "location_id": "loc_sea_gate_street",
                "scene_key": "S2_PORTA_STABIA",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Over-the-shoulder 85mm anamorphic f/2.0 close-up past Marcus Valerius's blurred left shoulder beside a Roman street torch",
                "movement": "Slow cinema tracking shot along the stone road",
                "action": "Beside the stone archway of Porta Stabia past Marcus's foreground left shoulder, Livia Sabina holds her bronze oil lamp steady on the right to guide evacuees away from the harbor",
                "dialogue": "Cross the stone Sarno River bridge before midnight so we outrun the deadly pyroclastic surge.",
                "cues": ["volcanic rumble", "torch crackle"],
                "chars": {
                    "marcus_valerius": "blurred foreground left shoulder silhouette at the Porta Stabia arch",
                    "livia_sabina": "standing on the right at the stone arch of Porta Stabia holding a bronze oil lamp into the ash storm",
                },
                "chars_end": {
                    "marcus_valerius": "steady foreground left shoulder silhouette",
                    "livia_sabina": "looking south down the stone road from Pompeii on the right under glowing volcanic ash clouds",
                },
            },
        ]
        return pompeii_shots[:4] if shot_count < 6 else (pompeii_shots * 5)[:shot_count]

    if scenario_key == "us_er_insurance_denial_drama":
        er_denial_shots = [
            # =========================================================================
            # SCENE 1 (Shots 01-02 = 4 Dialogue Turns): Rain-Streaked Hospital Entrance & Undercover $50M Endowment Hook
            # Calibrated to 27 words/shot (13-14 words/turn) for 100% clean Omni 1.2 Flash delivery inside 12s-14s clips.
            # =========================================================================
            {
                "speaker": "dr_caleb_reed",
                "location_id": "loc_hospital_entrance_rain",
                "scene_key": "S1_HOSPITAL_ENTRANCE_UNDERCOVER_HOOK",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 12.0,
                "framing": "Medium-wide two-shot 35mm anamorphic cinema lens f/4 deep-focus in the ground-floor private hospital marble entrance lobby before rain-streaked glass doors",
                "movement": "Slow warm dolly push-in across the polished cream marble entrance lobby",
                "action": "Standing on the left in the indoor hospital marble entrance lobby before the rain-streaked glass doors in his open white clinical doctor lab coat over navy-blue hospital surgical scrubs holding a leather endowment charter folder, Dr. Caleb speaks earnestly to Chairman Walter standing on the right in his faded olive-brown canvas work jacket over a burgundy plaid flannel shirt",
                "dialogue": "Chairman Harrison, Billing Director Kane expects you upstairs to sign the fifty-million-dollar hospital endowment. Before I give fifty million, Caleb, I test how this ER treats working Americans.",
                "dialogue_turns": [
                    {
                        "character_id": "dr_caleb_reed",
                        "line": "Chairman Harrison, Billing Director Kane expects you upstairs to sign the fifty-million-dollar hospital endowment.",
                    },
                    {
                        "character_id": "walter_harrison",
                        "line": "Before I give fifty million, Caleb, I test how this ER treats working Americans.",
                    },
                ],
                "cues": ["rain pattering against glass doors", "soft footsteps on marble floor"],
                "props": {
                    "walter_harrison": "brass cardiology stethoscope in work coat pocket",
                },
                "chars": {
                    "dr_caleb_reed": "standing on the left in the indoor hospital marble lobby in his open white clinical doctor lab coat over navy-blue surgical scrubs speaking earnestly with deep respect",
                    "walter_harrison": "standing on the right in the indoor hospital marble lobby in his faded olive-brown canvas work jacket over a burgundy plaid flannel shirt replying with calm moral resolve",
                },
                "chars_end": {
                    "dr_caleb_reed": "nodding respectfully on the left in the hospital entrance lobby",
                    "walter_harrison": "looking toward the ER billing reception counter on the right",
                },
            },
            {
                "speaker": "walter_harrison",
                "location_id": "loc_hospital_entrance_rain",
                "scene_key": "S1_HOSPITAL_ENTRANCE_UNDERCOVER_HOOK",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 12.0,
                "framing": "Medium close-up two-shot 50mm cinema lens f/4 deep-focus reframed 20% closer on the same camera axis in the indoor hospital marble entrance lobby",
                "movement": "Smooth lateral tracking shot as both men step toward the ER reception wing",
                "action": "In the same indoor hospital marble lobby before the rain-streaked glass doors, Chairman Walter on the right in his faded olive-brown canvas work jacket over a burgundy plaid flannel shirt holds a basic working-class insurance card and speaks to Dr. Caleb on the left in his white doctor lab coat over navy-blue scrubs as they walk toward triage",
                "dialogue": "In this rain-soaked coat with a basic insurance card, we see their true character. I brought our trauma kit and the endowment charter, Chairman—let's approach triage.",
                "dialogue_turns": [
                    {
                        "character_id": "walter_harrison",
                        "line": "In this rain-soaked coat with a basic insurance card, we see their true character.",
                    },
                    {
                        "character_id": "dr_caleb_reed",
                        "line": "I brought our trauma kit and the endowment charter, Chairman—let's approach triage.",
                    },
                ],
                "cues": ["measured footsteps on polished marble", "distant lobby PA chime"],
                "props": {
                    "walter_harrison": "brass cardiology stethoscope in work coat pocket",
                },
                "chars": {
                    "dr_caleb_reed": "standing on the left in the indoor hospital marble lobby in his open white clinical doctor lab coat over navy-blue surgical scrubs holding the leather endowment folder",
                    "walter_harrison": "standing on the right in the indoor hospital marble lobby in his faded olive-brown canvas work jacket over a burgundy plaid flannel shirt speaking with quiet authority",
                },
                "chars_end": {
                    "dr_caleb_reed": "stepping forward on the left toward the ER billing reception desk",
                    "walter_harrison": "stepping forward on the right toward the ER billing reception desk",
                },
            },
            # =========================================================================
            # SCENE 2 (Shots 03-06 = 8 Dialogue Turns): Sustained 4-Shot ER Billing Desk Confrontation
            # Real US Pain Points:
            # - Beat 1 (Shot 03): Out-of-network ER denial & $15,000 upfront deductible wall.
            # - Beat 2 (Shot 04): $50M Vance Endowment dramatic irony & clinical hypertension warning.
            # - Beat 3 (Shot 05): Federal EMTALA emergency law vs. threatening a single-mom nurse's job & child's health coverage.
            # - Beat 4 (Shot 06): Protecting Nurse Elena's family coverage & prophetic decompression warning.
            # =========================================================================
            {
                "speaker": "victor_kane",
                "location_id": "loc_er_billing_triage_desk",
                "scene_key": "S2_ER_BILLING_DESK_CONFRONTATION",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 9.0,
                "framing": "Medium-wide two-shot 35mm anamorphic cinema lens f/4 deep-focus at the walnut-and-marble ER billing reception counter",
                "movement": "Slow tense push-in toward the walnut-and-marble ER billing reception desk",
                "action": "Standing on the left beside the polished dark walnut and cream marble ER billing counter in his tailored charcoal pinstripe three-piece suit and burgundy silk necktie, Director Victor reviews the basic insurance card and addresses Chairman Walter standing on the right in his faded olive-brown canvas work jacket over a burgundy plaid flannel shirt",
                "dialogue": "Our private department requires formal policy verification before admission, please check with the main desk!",
                "dialogue_turns": [
                    {
                        "character_id": "victor_kane",
                        "line": "Our private department requires formal policy verification before admission, please check with the main desk!",
                    },
                ],
                "cues": ["plastic insurance card tapping marble counter", "tense lobby hush"],
                "props": {
                    "victor_kane": "grounded natural posture",
                    "walter_harrison": "grounded natural posture",
                },
                "chars": {
                    "victor_kane": "standing on the left at the walnut-and-marble ER billing counter in his tailored charcoal pinstripe three-piece suit with burgundy silk necktie speaking sternly to Chairman Walter",
                    "walter_harrison": "standing on the right before the ER billing counter in his faded olive-brown canvas work jacket over a burgundy plaid flannel shirt holding his ground with calm composure",
                },
                "chars_end": {
                    "victor_kane": "standing sternly on the left beside the marble billing counter",
                    "walter_harrison": "observing Director Victor calmly on the right",
                },
            },
            {
                "speaker": "walter_harrison",
                "location_id": "loc_er_billing_triage_desk",
                "scene_key": "S2_ER_BILLING_DESK_CONFRONTATION",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 8.5,
                "framing": "50mm f/2.8 Heroic -8 Degree Low-Angle Single-Speaker Medium Close-Up (MCU) on Chairman Walter at the walnut-and-marble ER billing counter",
                "movement": "Slow sovereign dolly push-in with subtle +3 degree upward pedestal tilt onto Chairman Walter",
                "action": "At the walnut-and-marble ER billing counter, Chairman Walter on the right in his faded olive-brown canvas work jacket over a burgundy plaid flannel shirt responds with calm moral authority and clinical precision",
                "dialogue": "Working families pay premiums for years, Director, yet you question their coverage while awaiting our fifty-million-dollar endowment.",
                "dialogue_turns": [
                    {
                        "character_id": "walter_harrison",
                        "line": "Working families pay premiums for years, Director, yet you question their coverage while awaiting our fifty-million-dollar endowment.",
                    },
                ],
                "cues": ["subtle reception terminal beep", "low tense room tone"],
                "props": {
                    "walter_harrison": "grounded natural posture",
                },
                "chars": {
                    "walter_harrison": "standing on the right at the billing counter in his faded olive-brown canvas work jacket over a burgundy plaid flannel shirt delivering a calm clinical warning",
                },
                "chars_end": {
                    "walter_harrison": "watching Director Victor steadily on the right",
                },
            },
            {
                "speaker": "nurse_elena",
                "location_id": "loc_er_billing_triage_desk",
                "scene_key": "S2_ER_BILLING_DESK_CONFRONTATION",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 13.0,
                "framing": "Medium three-shot 35mm cinema lens f/4 deep-focus across the walnut-and-marble ER billing counter",
                "movement": "Slow dramatic lateral drift as Nurse Elena steps between the two men at the billing desk",
                "action": "At the same walnut-and-marble ER billing reception counter, Nurse Elena steps forward in the center in her royal-blue V-neck hospital ER scrub top under a heather-grey zip-up nurse cardigan holding her silver triage tablet to invoke federal law, while Director Victor on the left in his charcoal pinstripe three-piece suit threatens her job and her child's healthcare as Chairman Walter watches on the right in his olive-brown canvas work jacket",
                "dialogue": "Director Kane, federal law requires we treat every chest emergency regardless of insurance! Open a bay without fifteen thousand cash, Nurse Elena, and you lose your daughter's health coverage!",
                "dialogue_turns": [
                    {
                        "character_id": "nurse_elena",
                        "line": "Director Kane, federal law requires we treat every chest emergency regardless of insurance!",
                    },
                    {
                        "character_id": "victor_kane",
                        "line": "Open a bay without fifteen thousand cash, Nurse Elena, and you lose your daughter's health coverage!",
                    },
                ],
                "cues": ["sharp gasp from waiting lobby families", "clipboard tapping marble counter"],
                "props": {
                    "victor_kane": "gold chronograph watch",
                    "nurse_elena": "silver triage clipboard tablet",
                    "walter_harrison": "brass cardiology stethoscope",
                },
                "chars": {
                    "victor_kane": "standing on the left at the walnut billing counter in his charcoal pinstripe three-piece executive suit intimidating Nurse Elena",
                    "nurse_elena": "standing in the center at the walnut billing counter in her royal-blue V-neck hospital scrub top under a heather-grey zip-up nurse cardigan holding her silver triage tablet in earnest protest",
                    "walter_harrison": "standing on the right at the walnut billing counter in his faded olive-brown canvas work jacket over a burgundy plaid shirt listening with quiet outrage",
                },
                "chars_end": {
                    "victor_kane": "glaring coldly on the left at the billing counter",
                    "nurse_elena": "flinching in distress in the center clutching her silver triage tablet",
                    "walter_harrison": "stepping in gently on the right to shield Nurse Elena",
                },
            },
            {
                "speaker": "walter_harrison",
                "location_id": "loc_er_billing_triage_desk",
                "scene_key": "S2_ER_BILLING_DESK_CONFRONTATION",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 12.5,
                "framing": "Medium close-up three-shot 50mm cinema lens f/4 deep-focus at the walnut-and-marble ER billing counter",
                "movement": "Gentle tracking pan as Chairman Walter reassures Nurse Elena and steps toward the lobby corridor",
                "action": "At the same walnut-and-marble ER billing counter, Chairman Walter on the right places a reassuring hand over his brass stethoscope and advises Nurse Elena in the center while Director Victor smirks on the left",
                "dialogue": "Don't risk your daughter's healthcare, Nurse Elena—unlock the red decompression tray for Mr. Kane. I'm so sorry, sir—his corporate billing rules are destroying everything medicine stands for.",
                "dialogue_turns": [
                    {
                        "character_id": "walter_harrison",
                        "line": "Don't risk your daughter's healthcare, Nurse Elena—unlock the red decompression tray for Mr. Kane.",
                    },
                    {
                        "character_id": "nurse_elena",
                        "line": "I'm so sorry, sir—his corporate billing rules are destroying everything medicine stands for.",
                    },
                ],
                "cues": ["soft sympathetic sigh", "measured footsteps on marble"],
                "props": {
                    "nurse_elena": "silver triage clipboard tablet",
                    "walter_harrison": "brass cardiology stethoscope",
                },
                "chars": {
                    "victor_kane": "standing on the left at the walnut billing counter in his charcoal pinstripe three-piece executive suit smirking with mouth closed",
                    "nurse_elena": "standing in the center at the walnut billing counter in her royal-blue hospital scrub top under a heather-grey zip-up nurse cardigan looking at Chairman Walter with tearful apology and respect",
                    "walter_harrison": "standing on the right in his faded olive-brown canvas work jacket over a burgundy plaid shirt speaking warmly and prophetically to Nurse Elena",
                },
                "chars_end": {
                    "victor_kane": "turning smugly toward the billing terminal on the left",
                    "nurse_elena": "watching Chairman Walter respectfully from the center of the billing counter",
                    "walter_harrison": "turning calmly on the right toward the lobby corridor double doors",
                },
            },
            # =========================================================================
            # SCENE 3 (Shots 07-09 = 6 Dialogue Turns): Corridor Outrage, The Billing Director's Collapse & The Begging Reversal
            # =========================================================================
            {
                "speaker": "dr_caleb_reed",
                "location_id": "loc_er_waiting_corridor_doors",
                "scene_key": "S3_CORRIDOR_COLLAPSE_AND_REVERSAL",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 12.5,
                "framing": "Medium-wide two-shot 35mm anamorphic cinema lens f/4 deep-focus before the frosted-glass lobby corridor double doors",
                "movement": "Slow push-in as emergency alert lights begin glowing amber behind them at the billing counter",
                "action": "Standing on the left before the frosted-glass lobby corridor double doors in his open white clinical doctor lab coat over navy-blue surgical scrubs holding the leather endowment charter folder, Dr. Caleb speaks indignantly to Chairman Walter standing calmly on the right in his faded olive-brown canvas work jacket over a burgundy plaid shirt",
                "dialogue": "He threatened a single mother's healthcare while throwing out the very Chairman funding him! Wait by these doors, Caleb—his untreated hypertension just ruptured a pleural bleb.",
                "dialogue_turns": [
                    {
                        "character_id": "dr_caleb_reed",
                        "line": "He threatened a single mother's healthcare while throwing out the very Chairman funding him!",
                    },
                    {
                        "character_id": "walter_harrison",
                        "line": "Wait by these doors, Caleb—his untreated hypertension just ruptured a pleural bleb.",
                    },
                ],
                "cues": ["sudden crash at the billing counter", "urgent lobby alert chime"],
                "props": {
                    "dr_caleb_reed": "compact cordless fingertip pulse oximeter",
                    "walter_harrison": "brass cardiology stethoscope",
                },
                "chars": {
                    "dr_caleb_reed": "standing on the left before the frosted-glass lobby corridor doors in his open white clinical doctor lab coat over navy-blue surgical scrubs speaking with intense moral outrage",
                    "walter_harrison": "standing on the right in his faded olive-brown canvas work jacket over a burgundy plaid shirt pausing calmly as he hears the commotion behind them",
                },
                "chars_end": {
                    "dr_caleb_reed": "turning his head sharply on the left toward the billing counter",
                    "walter_harrison": "reaching calmly for his brass stethoscope on the right",
                },
            },
            {
                "speaker": "victor_kane",
                "location_id": "loc_er_waiting_corridor_doors",
                "scene_key": "S3_CORRIDOR_COLLAPSE_AND_REVERSAL",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 12.5,
                "framing": "Medium two-shot 50mm cinema lens f/4 deep-focus beside the corner of the walnut-and-marble ER billing counter",
                "movement": "Urgent handheld-style cinema push-in as Director Victor drops to one knee beside his billing counter",
                "action": "Beside the corner of the walnut-and-marble ER billing counter on the polished cream marble floor, Director Victor sinks onto one knee on the left in his charcoal pinstripe three-piece executive suit clutching his loosened burgundy tie in acute respiratory distress as Nurse Elena rushes in on the right in her royal-blue scrub top and heather-grey cardigan with her silver triage tablet",
                "dialogue": "Nurse Elena, help me—my right lung is crushing in and I can't breathe! Tracheal shift and cyanosis—it's tension pneumothorax, and our trauma surgeon is in surgery!",
                "dialogue_turns": [
                    {
                        "character_id": "victor_kane",
                        "line": "Nurse Elena, help me—my right lung is crushing in and I can't breathe!",
                    },
                    {
                        "character_id": "nurse_elena",
                        "line": "Tracheal shift and cyanosis—it's tension pneumothorax, and our trauma surgeon is in surgery!",
                    },
                ],
                "cues": ["gasping wheeze", "urgent footsteps on marble"],
                "props": {
                    "victor_kane": "gold chronograph watch",
                    "nurse_elena": "silver triage clipboard tablet",
                },
                "chars": {
                    "victor_kane": "sinking onto one knee on the left beside the walnut-and-marble billing counter in his charcoal pinstripe three-piece executive suit clutching his chest in panic",
                    "nurse_elena": "kneeling urgently on the right in her royal-blue scrub top under a heather-grey zip-up nurse cardigan examining Director Victor's neck and chest",
                },
                "chars_end": {
                    "victor_kane": "slumping against the base of the walnut billing counter on the left struggling for air",
                    "nurse_elena": "turning urgently on the right toward the lobby corridor doors to call Chairman Walter",
                },
            },
            {
                "speaker": "nurse_elena",
                "location_id": "loc_er_waiting_corridor_doors",
                "scene_key": "S3_CORRIDOR_COLLAPSE_AND_REVERSAL",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 13.0,
                "framing": "Medium three-shot 35mm cinema lens f/4 deep-focus between the walnut billing counter and the frosted-glass corridor doors",
                "movement": "Dynamic tracking shot as Nurse Elena intercepts Chairman Walter and Dr. Caleb",
                "action": "Hurrying across the polished cream marble floor to the frosted-glass corridor doors, Nurse Elena on the left clutches a red emergency decompression tray and pleads with Chairman Walter in the center and Dr. Caleb on the right",
                "dialogue": "Doctor, please come back—Director Kane collapsed at triage and he's begging you to save him! Unlike his billing desk, Nurse Elena, an oath doesn't check a man's bank account.",
                "dialogue_turns": [
                    {
                        "character_id": "nurse_elena",
                        "line": "Doctor, please come back—Director Kane collapsed at triage and he's begging you to save him!",
                    },
                    {
                        "character_id": "walter_harrison",
                        "line": "Unlike his billing desk, Nurse Elena, an oath doesn't check a man's bank account.",
                    },
                ],
                "cues": ["urgent footsteps on marble", "metallic latch of emergency tray clicking open"],
                "props": {
                    "nurse_elena": "silver triage clipboard tablet",
                    "walter_harrison": "brass cardiology stethoscope",
                    "dr_caleb_reed": "compact cordless fingertip pulse oximeter",
                },
                "chars": {
                    "nurse_elena": "standing on the left in her royal-blue scrub top under a heather-grey zip-up nurse cardigan pleading urgently with Chairman Walter",
                    "walter_harrison": "standing in the center in his faded olive-brown canvas work jacket over a burgundy plaid shirt holding his brass stethoscope with immediate decisive authority",
                    "dr_caleb_reed": "standing on the right in his open white clinical doctor lab coat over navy-blue surgical scrubs holding his cordless pulse oximeter ready to assist",
                },
                "chars_end": {
                    "nurse_elena": "turning on the left to lead the doctors back to the billing counter floor",
                    "walter_harrison": "striding forward in the center with his brass stethoscope",
                    "dr_caleb_reed": "striding forward on the right beside Chairman Walter",
                },
            },
            # =========================================================================
            # SCENE 4 (Shots 10-12 = 6 Dialogue Turns): 10-Second Floor Decompression & The $50M Founding Chairman Double Reveal
            # =========================================================================
            {
                "speaker": "dr_caleb_reed",
                "location_id": "loc_er_trauma_bay_floor",
                "scene_key": "S4_LOBBY_FLOOR_RESCUE_AND_REVEAL",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 12.5,
                "framing": "45-degree High-Angle 35mm cinema medium-wide shot f/4 deep-focus angled down toward the polished cream marble lobby floor beside the walnut billing counter",
                "movement": "Slow tense push-in on the emergency chest decompression on the marble reception floor",
                "action": "On the polished cream marble floor beside the dark walnut billing counter, Director Victor reclines in the center fully dressed in his charcoal pinstripe three-piece executive suit as Dr. Caleb kneels on the left in his white clinical doctor lab coat over navy-blue scrubs checking a cordless fingertip pulse oximeter and Chairman Walter kneels on the right in his faded olive-brown canvas work jacket venting the chest pressure with his brass stethoscope",
                "dialogue": "Oxygen falling to seventy-six percent, Chairman Harrison—ten seconds before cardiac arrest! Inserting the second-intercostal needle valve now—listen to that trapped chest pressure release.",
                "dialogue_turns": [
                    {
                        "character_id": "dr_caleb_reed",
                        "line": "Oxygen falling to seventy-six percent, Chairman Harrison—ten seconds before cardiac arrest!",
                    },
                    {
                        "character_id": "walter_harrison",
                        "line": "Inserting the second-intercostal needle valve now—listen to that trapped chest pressure release.",
                    },
                ],
                "cues": ["urgent pulse oximeter beep", "sharp hiss of released pleural air", "deep relieved inhalation"],
                "props": {
                    "dr_caleb_reed": "compact cordless fingertip pulse oximeter",
                    "walter_harrison": "brass cardiology stethoscope",
                },
                "chars": {
                    "dr_caleb_reed": "kneeling on the left on the cream marble floor in his open white clinical doctor lab coat over navy-blue surgical scrubs calling out the oxygen reading on his cordless fingertip pulse oximeter",
                    "victor_kane": "reclined in the center against the base of the walnut billing counter in his charcoal pinstripe three-piece executive suit gasping as his lung re-expands",
                    "walter_harrison": "kneeling on the right on the cream marble floor in his faded olive-brown canvas work jacket over a burgundy plaid shirt auscultating Victor's chest with his brass stethoscope",
                },
                "chars_end": {
                    "dr_caleb_reed": "exhaling with relief on the left as the oximeter steadies",
                    "victor_kane": "breathing deeply and steadily in the center against the walnut billing counter",
                    "walter_harrison": "removing his brass stethoscope calmly on the right",
                },
            },
            {
                "speaker": "victor_kane",
                "location_id": "loc_er_trauma_bay_floor",
                "scene_key": "S4_LOBBY_FLOOR_RESCUE_AND_REVEAL",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 13.0,
                "framing": "Medium three-shot 50mm cinema lens f/4 deep-focus beside the walnut-and-marble ER billing counter as the men rise",
                "movement": "Slow emotional push-in capturing the $50M Endowment Charter Double Reveal",
                "action": "Standing supported beside the walnut-and-marble ER billing counter on the left in his unbuttoned charcoal pinstripe three-piece executive suit with tears of remorse, Director Victor speaks in a shaken voice to Chairman Walter on the right in his faded olive-brown canvas work jacket, while Dr. Caleb in the center in his white doctor lab coat over navy-blue scrubs holds open the leather Harrison Foundation Endowment Charter",
                "dialogue": "You saved my life without asking a cent... after I threw you out. Read this endowment charter, Mr. Kane—he IS Doctor Walter Harrison, our fifty-million-dollar Chairman.",
                "dialogue_turns": [
                    {
                        "character_id": "victor_kane",
                        "line": "You saved my life without asking a cent... after I threw you out.",
                    },
                    {
                        "character_id": "dr_caleb_reed",
                        "line": "Read this endowment charter, Mr. Kane—he IS Doctor Walter Harrison, our fifty-million-dollar Chairman.",
                    },
                ],
                "cues": ["stunned murmur from lobby crowd", "quiet emotional strings"],
                "props": {
                    "victor_kane": "gold chronograph watch",
                    "dr_caleb_reed": "compact cordless fingertip pulse oximeter",
                    "walter_harrison": "brass cardiology stethoscope",
                },
                "chars": {
                    "victor_kane": "standing on the left beside the walnut billing counter in his unbuttoned charcoal pinstripe three-piece executive suit looking at Chairman Walter in tearful remorse",
                    "dr_caleb_reed": "standing in the center in his open white clinical doctor lab coat over navy-blue surgical scrubs revealing the Founding Chairman's name to Director Victor",
                    "walter_harrison": "standing calmly on the right in his faded olive-brown canvas work jacket over a burgundy plaid shirt with quiet dignity",
                },
                "chars_end": {
                    "victor_kane": "freezing in stunned shock and shame on the left as he realizes Arthur's true identity",
                    "dr_caleb_reed": "standing resolutely in the center beside Chairman Walter",
                    "walter_harrison": "looking steadily at Director Victor on the right",
                },
            },
            {
                "speaker": "victor_kane",
                "location_id": "loc_er_trauma_bay_floor",
                "scene_key": "S4_LOBBY_FLOOR_RESCUE_AND_REVEAL",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 13.5,
                "framing": "Medium-wide three-shot 35mm anamorphic cinema lens f/4 deep-focus across the walnut-and-marble ER billing lobby",
                "movement": "Slow dignified pull-back across the warm marble-and-walnut hospital reception lobby",
                "action": "Beside the walnut-and-marble ER billing counter, a humbled Director Victor on the left in his charcoal pinstripe three-piece suit bows his head in deep shame before Chairman Walter on the right in his olive-brown canvas work jacket and Nurse Elena standing proudly in the center in her royal-blue scrub top under a heather-grey cardigan",
                "dialogue": "Chairman Harrison... forgive me, I put hospital profits above desperate working families. Your bonus now funds free ER care for working families, and Nurse Elena leads patient admissions.",
                "dialogue_turns": [
                    {
                        "character_id": "victor_kane",
                        "line": "Chairman Harrison... forgive me, I put hospital profits above desperate working families.",
                    },
                    {
                        "character_id": "walter_harrison",
                        "line": "Your bonus now funds free ER care for working families, and Nurse Elena leads patient admissions.",
                    },
                ],
                "cues": ["warm applause from waiting families in lobby", "resonant cinematic piano resolution"],
                "props": {
                    "nurse_elena": "silver triage clipboard tablet",
                    "walter_harrison": "brass cardiology stethoscope",
                },
                "chars": {
                    "victor_kane": "standing humbled on the left beside the walnut billing counter in his unbuttoned charcoal pinstripe three-piece executive suit bowing his head in remorse",
                    "nurse_elena": "standing in the center in her royal-blue V-neck hospital scrub top under a heather-grey zip-up nurse cardigan holding her silver triage tablet with grateful emotion",
                    "walter_harrison": "standing on the right in his faded olive-brown canvas work jacket over a burgundy plaid shirt delivering the final moral judgment with calm authority",
                },
                "chars_end": {
                    "victor_kane": "bowing his head in silent acceptance on the left",
                    "nurse_elena": "smiling with quiet pride in the center beside Chairman Walter",
                    "walter_harrison": "standing tall in his faded olive-brown canvas work jacket on the right as working-class families applaud in the background",
                },
            },
        ]
        return er_denial_shots[:shot_count]

    if scenario_key == "first_class_surgeon_drama":
        if shot_count == 12:
            return [
                # =========================================================================
                # SCENE 1 (Shots 01-02 = 4 Dialogue Turns): Hospital Lobby Departure & Secret Identity Hook ($100M Global Heart Institute Chairman)
                # Each 2-turn shot is calibrated to 26-28 words (12-15 words/turn) so Omni 1.2 Flash speaks 100% of both turns cleanly inside 12s-13s with zero wall truncation!
                # =========================================================================
                {
                    "speaker": "lucas_grant",
                    "location_id": "loc_hospital_corridor_exit",
                    "scene_key": "S1_HOSPITAL_DEPARTURE",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 12.0,
                    "framing": "Medium-wide two-shot 35mm anamorphic cinema lens f/4 deep-focus in the ground-floor hospital marble entrance lobby before rain-streaked glass doors",
                    "movement": "Slow warm dolly push-in across the hospital marble lobby",
                    "action": "Standing on the left in the indoor hospital marble lobby before the rain-streaked glass entrance doors in his olive-green cardigan holding a medical chart, Resident Lucas speaks earnestly to Surgeon Arthur standing on the right in his weathered brown herringbone tweed jacket over a pale-blue Oxford shirt after a 14-hour child heart transplant",
                    "dialogue": "After fourteen hours saving that child's heart, Chairman Vance, billionaire Richard Sterling awaits in London. A child's life comes first, Lucas—Sterling's hundred-million-dollar heart patent can wait until morning.",
                    "dialogue_turns": [
                        {
                            "character_id": "lucas_grant",
                            "line": "After fourteen hours saving that child's heart, Chairman Vance, billionaire Richard Sterling awaits in London.",
                        },
                        {
                            "character_id": "dr_arthur_vance",
                            "line": "A child's life comes first, Lucas—Sterling's hundred-million-dollar heart patent can wait until morning.",
                        },
                    ],
                    "cues": ["soft hospital lobby footsteps", "distant hospital PA chime"],
                    "props": {
                        "dr_arthur_vance": "brass cardiology stethoscope in jacket pocket",
                    },
                    "chars": {
                        "lucas_grant": "standing on the left in the hospital marble lobby in his olive-green cardigan speaking earnestly with deep respect",
                        "dr_arthur_vance": "standing on the right in the hospital marble lobby in his weathered brown tweed jacket replying with warm humility",
                    },
                    "chars_end": {
                        "lucas_grant": "nodding respectfully on the left in the hospital lobby",
                        "dr_arthur_vance": "buttoning his weathered brown tweed jacket on the right",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_hospital_corridor_exit",
                    "scene_key": "S1_HOSPITAL_DEPARTURE",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 11.5,
                    "framing": "Medium close-up two-shot 50mm cinema lens reframed 30 degrees on the same camera axis in the indoor hospital marble lobby before the rain-streaked glass doors",
                    "movement": "Smooth lateral tracking shot as both men turn toward the glass exit doors",
                    "action": "In the same indoor hospital marble lobby before the rain-streaked glass sliding doors, Surgeon Arthur on the right pats his brass stethoscope in his tweed pocket and warns Resident Lucas on the left as both men walk together toward the airport taxi exit",
                    "dialogue": "No time to change out of this old tweed jacket—did you pack our decompression kit? Packed right beside the pulse oximeter, Chairman Vance—our London flight boards now!",
                    "dialogue_turns": [
                        {
                            "character_id": "dr_arthur_vance",
                            "line": "No time to change out of this old tweed jacket—did you pack our decompression kit?",
                        },
                        {
                            "character_id": "lucas_grant",
                            "line": "Packed right beside the pulse oximeter, Chairman Vance—our London flight boards now!",
                        },
                    ],
                    "cues": ["measured footsteps on marble", "automatic glass door chime"],
                    "props": {
                        "dr_arthur_vance": "brass cardiology stethoscope in jacket pocket",
                    },
                    "chars": {
                        "lucas_grant": "walking on the left in the hospital marble lobby in his olive-green cardigan listening and replying earnestly",
                        "dr_arthur_vance": "walking calmly on the right in his weathered brown tweed jacket speaking with clinical foresight toward the glass exit doors",
                    },
                    "chars_end": {
                        "lucas_grant": "stepping toward the glass lobby exit doors on the left",
                        "dr_arthur_vance": "stepping toward the glass lobby exit doors on the right to head to the airport",
                    },
                },
                # =========================================================================
                # SCENE 2 (Shots 03-06 = 4 Sustained Shots / 8 Dialogue Turns!):
                # First-Class Boarding Confrontation: Insult -> $100M Irony Brag + Jugular Warning -> Threat to Purser Claire -> Noble Sacrifice
                # =========================================================================
                {
                    "speaker": "richard_sterling",
                    "location_id": "loc_first_class_aisle",
                    "scene_key": "S2_FIRST_CLASS_CONFRONTATION",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 12.0,
                    "framing": "Medium-wide two-shot 35mm anamorphic cinema lens f/4 deep-focus in the luxury Boeing 777 First-Class cabin aisle beside Suite 1A",
                    "movement": "Slow tense dolly push-in along the walnut-paneled cabin aisle",
                    "action": "Standing on the left in the Boeing 777 First-Class cabin aisle beside Suite 1A in his charcoal pinstripe suit holding a crystal champagne flute, Investor Richard blocks the aisle and points disdainfully at Surgeon Arthur standing calmly on the right in his weathered brown tweed jacket",
                    "dialogue": "Hold it, old man—look at that worn tweed jacket! Coach is behind the curtain. Good evening, sir. My gold boarding pass is Suite Two-A—I just finished surgery.",
                    "dialogue_turns": [
                        {
                            "character_id": "richard_sterling",
                            "line": "Hold it, old man—look at that worn tweed jacket! Coach is behind the curtain.",
                        },
                        {
                            "character_id": "dr_arthur_vance",
                            "line": "Good evening, sir. My gold boarding pass is Suite Two-A—I just finished surgery.",
                        },
                    ],
                    "cues": ["soft luxury cabin boarding chime", "crystal glass clink"],
                    "props": {
                        "richard_sterling": "crystal champagne flute and gold chronograph watch",
                        "dr_arthur_vance": "gold-trimmed Suite 2A boarding pass",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left beside Suite 1A in his charcoal pinstripe suit holding a crystal champagne flute and pointing disdainfully at Surgeon Arthur",
                        "dr_arthur_vance": "standing calmly on the right in the First-Class aisle in his weathered brown tweed jacket holding his gold Suite 2A boarding pass with quiet composure",
                    },
                    "chars_end": {
                        "richard_sterling": "sneering arrogantly on the left beside Suite 1A with his crystal champagne flute",
                        "dr_arthur_vance": "standing composed on the right in the walnut-paneled First-Class aisle",
                    },
                },
                {
                    "speaker": "richard_sterling",
                    "location_id": "loc_first_class_aisle",
                    "scene_key": "S2_FIRST_CLASS_CONFRONTATION",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 12.5,
                    "framing": "Medium close-up two-shot 50mm cinema lens reframed 30 degrees on the same camera axis in the Boeing 777 First-Class cabin aisle beside Suite 1A",
                    "movement": "Steady tense push-in on Investor Richard and Surgeon Arthur beside Suite 1A",
                    "action": "In the same walnut-paneled First-Class cabin aisle beside Suite 1A, Investor Richard on the left gestures haughtily with his crystal champagne flute bragging about his London healthcare deal while Surgeon Arthur on the right calmly observes the distended jugular vein on Richard's neck",
                    "dialogue": "I am Richard Sterling—hiking heart-valve prices four hundred percent once Chairman Vance signs tonight! Then skip that champagne at altitude, Mr. Sterling—your right neck vein is dangerously swollen.",
                    "dialogue_turns": [
                        {
                            "character_id": "richard_sterling",
                            "line": "I am Richard Sterling—hiking heart-valve prices four hundred percent once Chairman Vance signs tonight!",
                        },
                        {
                            "character_id": "dr_arthur_vance",
                            "line": "Then skip that champagne at altitude, Mr. Sterling—your right neck vein is dangerously swollen.",
                        },
                    ],
                    "cues": ["tense cabin hush", "crystal glass clink"],
                    "props": {
                        "richard_sterling": "crystal champagne flute and gold chronograph watch",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left beside Suite 1A in his charcoal pinstripe suit bragging arrogantly with his crystal champagne flute",
                        "dr_arthur_vance": "standing calmly on the right in his weathered brown tweed jacket observing Richard's distended neck vein with clinical authority",
                    },
                    "chars_end": {
                        "richard_sterling": "scoffing angrily on the left beside Suite 1A",
                        "dr_arthur_vance": "holding a calm diagnostic gaze on the right",
                    },
                },
                {
                    "speaker": "purser_claire",
                    "location_id": "loc_first_class_aisle",
                    "scene_key": "S2_FIRST_CLASS_CONFRONTATION",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 12.0,
                    "framing": "Medium three-character 50mm cinema shot on the same camera axis in the Boeing 777 First-Class cabin aisle beside Suite 1A as Purser Claire steps between them",
                    "movement": "Dramatic push-in as Purser Claire defends Surgeon Arthur and Investor Richard threatens her job",
                    "action": "In the same walnut-paneled First-Class cabin aisle beside Suite 1A, Purser Claire steps into the center holding her silver manifest tablet to defend Surgeon Arthur on the right, but Investor Richard on the left points an aggressive finger at her gold wing lapel pin",
                    "dialogue": "Mr. Sterling, please—Doctor Vance is our confirmed VIP guest in Suite Two-A! I sit on the airline board, Purser—move him to coach or you're fired tonight!",
                    "dialogue_turns": [
                        {
                            "character_id": "purser_claire",
                            "line": "Mr. Sterling, please—Doctor Vance is our confirmed VIP guest in Suite Two-A!",
                        },
                        {
                            "character_id": "richard_sterling",
                            "line": "I sit on the airline board, Purser—move him to coach or you're fired tonight!",
                        },
                    ],
                    "cues": ["gasps from surrounding cabin suites", "sharp finger point"],
                    "props": {
                        "richard_sterling": "crystal champagne flute",
                        "purser_claire": "silver cabin manifest tablet",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left beside Suite 1A in his charcoal pinstripe suit pointing aggressively at Purser Claire's lapel badge",
                        "purser_claire": "standing in the center aisle in her navy purser blazer holding her silver manifest tablet in tense distress",
                        "dr_arthur_vance": "standing on the right in his weathered brown tweed jacket watching Purser Claire with protective concern",
                    },
                    "chars_end": {
                        "richard_sterling": "glaring triumphantly on the left beside Suite 1A",
                        "purser_claire": "trembling slightly in the center aisle clutching her silver manifest tablet",
                        "dr_arthur_vance": "stepping forward calmly on the right to protect Purser Claire",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_first_class_aisle",
                    "scene_key": "S2_FIRST_CLASS_CONFRONTATION",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 12.0,
                    "framing": "Medium close-up three-character 50mm cinema shot on the same camera axis in the Boeing 777 First-Class cabin aisle favoring Surgeon Arthur and Purser Claire",
                    "movement": "Slow dignified push-in on Surgeon Arthur as he yields his suite to save Purser Claire's career",
                    "action": "In the same walnut-paneled First-Class cabin aisle beside Suite 1A, Surgeon Arthur on the right places a reassuring hand on his lapel to protect Purser Claire in the center while Investor Richard smirks on the left, before Arthur turns calmly toward the rear Economy curtain",
                    "dialogue": "Don't risk your job for me, Claire. Keep the suite, sir—and keep the medical kit ready. I am so sorry, Doctor Vance—thank you for saving my career.",
                    "dialogue_turns": [
                        {
                            "character_id": "dr_arthur_vance",
                            "line": "Don't risk your job for me, Claire. Keep the suite, sir—and keep the medical kit ready.",
                        },
                        {
                            "character_id": "purser_claire",
                            "line": "I am so sorry, Doctor Vance—thank you for saving my career.",
                        },
                    ],
                    "cues": ["quiet sympathetic murmur in cabin", "measured footsteps"],
                    "props": {
                        "purser_claire": "silver cabin manifest tablet",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left beside Suite 1A in his charcoal pinstripe suit smirking with mouth closed",
                        "purser_claire": "standing in the center aisle looking at Surgeon Arthur with deep gratitude and apology",
                        "dr_arthur_vance": "standing on the right in his weathered brown tweed jacket speaking with calm moral authority",
                    },
                    "chars_end": {
                        "richard_sterling": "turning smugly toward Suite 1A on the left",
                        "purser_claire": "turning in the center aisle to escort Surgeon Arthur toward the rear curtain",
                        "dr_arthur_vance": "turning calmly on the right to walk back toward the Economy divider curtain",
                    },
                },
                # =========================================================================
                # SCENE 3 (Shots 07-09 = 3 Sustained Shots / 6 Dialogue Turns!):
                # Curtain Irony -> 35,000ft Pneumothorax Collapse -> The Begging Reversal at the Curtain
                # =========================================================================
                {
                    "speaker": "lucas_grant",
                    "location_id": "loc_cabin_curtain",
                    "scene_key": "S3_CURTAIN_TRANSITION",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 11.5,
                    "framing": "Medium two-shot 35mm anamorphic cinema lens f/4 deep-focus at the pleated navy-blue cabin divider curtain between First Class and Economy",
                    "movement": "Intimate tracking push-in at the pleated navy-blue cabin divider curtain as amber turbulence lights flash overhead",
                    "action": "Standing at the pleated navy-blue cabin divider curtain between First Class and Economy, Resident Lucas on the left speaks in stunned disbelief to Surgeon Arthur on the right as the aircraft shudders into 35,000-foot storm turbulence",
                    "dialogue": "Chairman Vance, he just kicked out the very man he's flying to London to beg! Pride blinds people, Lucas—wait, listen to that commotion up in Suite One-A.",
                    "dialogue_turns": [
                        {
                            "character_id": "lucas_grant",
                            "line": "Chairman Vance, he just kicked out the very man he's flying to London to beg!",
                        },
                        {
                            "character_id": "dr_arthur_vance",
                            "line": "Pride blinds people, Lucas—wait, listen to that commotion up in Suite One-A.",
                        },
                    ],
                    "cues": ["velvet curtain fabric rustling", "urgent double cabin seatbelt chime"],
                    "props": {
                        "dr_arthur_vance": "brass cardiology stethoscope",
                    },
                    "chars": {
                        "lucas_grant": "standing on the left at the pleated navy-blue cabin divider curtain in his olive-green cardigan speaking in stunned disbelief",
                        "dr_arthur_vance": "standing calmly on the right at the cabin divider curtain in his weathered brown tweed jacket listening alertly toward the front cabin",
                    },
                    "chars_end": {
                        "lucas_grant": "looking urgently toward the First-Class aisle on the left",
                        "dr_arthur_vance": "reaching for his brass stethoscope on the right as turbulence rocks the cabin",
                    },
                },
                {
                    "speaker": "richard_sterling",
                    "location_id": "loc_turbulence_suite",
                    "scene_key": "S4_TURBULENCE_COLLAPSE",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 11.5,
                    "framing": "Medium-wide two-shot 35mm cinema lens f/4 deep-focus beside Suite 1A under flashing amber seatbelt signs",
                    "movement": "Kinetic jolt camera push-in toward Suite 1A",
                    "action": "As turbulence rocks the Boeing 777 cabin under flashing amber seatbelt signs, the crystal champagne flute tips over on the Suite 1A console and Investor Richard on the left sinks to one knee clutching his collar gasping for breath while Purser Claire on the right rushes to support his shoulder",
                    "dialogue": "Help me, Purser! I cannot breathe—my right chest is crushing in! His lung is collapsing just like Doctor Vance warned—I'm running back to beg him!",
                    "dialogue_turns": [
                        {
                            "character_id": "richard_sterling",
                            "line": "Help me, Purser! I cannot breathe—my right chest is crushing in!",
                        },
                        {
                            "character_id": "purser_claire",
                            "line": "His lung is collapsing just like Doctor Vance warned—I'm running back to beg him!",
                        },
                    ],
                    "cues": ["crystal champagne glass tipping and clinking", "emergency cabin call bell ringing"],
                    "props": {
                        "richard_sterling": "overturned crystal champagne flute and loosened burgundy silk tie",
                        "purser_claire": "silver cabin manifest tablet",
                    },
                    "chars": {
                        "richard_sterling": "sinking onto one knee on the left beside warm cream leather Suite 1A clutching his loosened burgundy silk tie in acute respiratory distress",
                        "purser_claire": "kneeling on the right beside Suite 1A in her navy purser blazer supporting Investor Richard's shoulder in urgent alarm",
                    },
                    "chars_end": {
                        "richard_sterling": "leaning pale against the base of Suite 1A on the left gasping for air",
                        "purser_claire": "rising urgently on the right to sprint back toward the Economy curtain for Doctor Vance",
                    },
                },
                {
                    "speaker": "purser_claire",
                    "location_id": "loc_cabin_curtain",
                    "scene_key": "S4B_CURTAIN_BEGGING_REVERSAL",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 12.0,
                    "framing": "Medium close-up three-character 50mm cinema lens at the pleated navy-blue cabin divider curtain under flashing amber caution lights",
                    "movement": "Urgent emotional push-in as Purser Claire bursts through the divider curtain to beg Surgeon Arthur",
                    "action": "At the pleated navy-blue cabin divider curtain, Purser Claire on the left clutches the red airline emergency medical kit and pleads breathlessly with Surgeon Arthur in the center and Resident Lucas on the right as Arthur immediately steps forward with his brass stethoscope",
                    "dialogue": "Doctor Vance, please—Mr. Sterling collapsed in First Class and he's begging for your help! A doctor never holds a grudge, Claire—Lucas, bring the decompression valve now!",
                    "dialogue_turns": [
                        {
                            "character_id": "purser_claire",
                            "line": "Doctor Vance, please—Mr. Sterling collapsed in First Class and he's begging for your help!",
                        },
                        {
                            "character_id": "dr_arthur_vance",
                            "line": "A doctor never holds a grudge, Claire—Lucas, bring the decompression valve now!",
                        },
                    ],
                    "cues": ["urgent footsteps", "metal medical kit latch snapping open"],
                    "props": {
                        "purser_claire": "red airline emergency medical kit",
                        "dr_arthur_vance": "brass cardiology stethoscope",
                    },
                    "chars": {
                        "purser_claire": "standing breathless on the left at the pleated navy-blue curtain clutching the red emergency medical kit and pleading urgently",
                        "dr_arthur_vance": "standing in the center in his weathered brown tweed jacket holding his brass stethoscope and replying with immediate surgical command",
                        "lucas_grant": "standing on the right in his olive-green cardigan holding the portable pulse oximeter ready to rush forward",
                    },
                    "chars_end": {
                        "purser_claire": "turning on the left to lead the way into the First-Class aisle with the red medical kit",
                        "dr_arthur_vance": "striding forward in the center past the curtain into First Class",
                        "lucas_grant": "following closely on the right into First Class",
                    },
                },
                # =========================================================================
                # SCENE 4 (Shots 10-12 = 3 Sustained Shots / 6 Dialogue Turns!):
                # 10-Second Decompression Countdown -> Tearful Remorse & Chairman Double Reveal -> Iconic Moral Payoff
                # =========================================================================
                {
                    "speaker": "lucas_grant",
                    "location_id": "loc_surgical_floor",
                    "scene_key": "S5_SURGICAL_RESCUE",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 12.5,
                    "framing": "Medium-wide three-character 35mm cinema lens f/4 deep-focus on Surgeon Arthur, Investor Richard, and Resident Lucas on the Boeing 777 cabin floor beside Suite 1A",
                    "movement": "Intense slow push-in on Surgeon Arthur's focused face and steady hands holding his brass stethoscope and sterile decompression valve",
                    "action": "Kneeling on the left in the warm amber-lit Boeing 777 cabin aisle beside Suite 1A, Surgeon Arthur presses his brass cardiology stethoscope and sterile decompression valve against Investor Richard's chest in the center while Resident Lucas on the right checks the fingertip pulse oximeter and calls out the ten-second countdown",
                    "dialogue": "Oxygen is down to seventy-six percent, Doctor—ten seconds before his heart stops! Hold his shoulders steady, Lucas—releasing the trapped chest pressure now... he's breathing again!",
                    "dialogue_turns": [
                        {
                            "character_id": "lucas_grant",
                            "line": "Oxygen is down to seventy-six percent, Doctor—ten seconds before his heart stops!",
                        },
                        {
                            "character_id": "dr_arthur_vance",
                            "line": "Hold his shoulders steady, Lucas—releasing the trapped chest pressure now... he's breathing again!",
                        },
                    ],
                    "cues": ["pulse oximeter rapid warning beep", "sharp hiss of escaping air", "deep relieved inhalation"],
                    "props": {
                        "dr_arthur_vance": "brass cardiology stethoscope",
                        "lucas_grant": "compact cordless fingertip pulse oximeter",
                        "richard_sterling": "charcoal three-piece pinstripe suit",
                    },
                    "chars": {
                        "dr_arthur_vance": "kneeling on the left in his weathered brown tweed jacket holding his brass stethoscope chest-piece with rock-steady surgical precision",
                        "richard_sterling": "reclining in the center against the base of Suite 1A in his charcoal pinstripe suit drawing a deep restored breath",
                        "lucas_grant": "kneeling on the right in his olive-green cardigan holding Investor Richard's shoulder and monitoring the pulse oximeter",
                    },
                    "chars_end": {
                        "dr_arthur_vance": "listening calmly on the left with his brass stethoscope as normal breathing returns",
                        "richard_sterling": "opening his eyes in tearful gratitude in the center beside Suite 1A",
                        "lucas_grant": "exhaling in profound relief on the right",
                    },
                },
                {
                    "speaker": "richard_sterling",
                    "location_id": "loc_arrival_bridge",
                    "scene_key": "S6_ARRIVAL_REMORSE",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 12.5,
                    "framing": "Medium three-character 35mm anamorphic cinema lens f/4 deep-focus beside Suite 1A after landing in London",
                    "movement": "Slow emotional push-in on Investor Richard, Resident Lucas, and Surgeon Arthur",
                    "action": "Standing humbled on the left beside Suite 1A in his unbuttoned pinstripe suit after landing, Investor Richard bows his head in tearful remorse to Surgeon Arthur on the right while Resident Lucas in the center reveals Arthur's true identity as Founding Chairman of the Global Heart Institute",
                    "dialogue": "You saved my life after I insulted you—even the Chairman in London couldn't match you. Mr. Sterling, the man you kicked into coach IS Doctor Arthur Vance—the Founding Chairman!",
                    "dialogue_turns": [
                        {
                            "character_id": "richard_sterling",
                            "line": "You saved my life after I insulted you—even the Chairman in London couldn't match you.",
                        },
                        {
                            "character_id": "lucas_grant",
                            "line": "Mr. Sterling, the man you kicked into coach IS Doctor Arthur Vance—the Founding Chairman!",
                        },
                    ],
                    "cues": ["warm cabin arrival chime", "stunned intake of breath"],
                    "props": {
                        "richard_sterling": "unbuttoned charcoal pinstripe suit collar",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left beside Suite 1A in his unbuttoned charcoal pinstripe suit bowing his head in tearful remorse before freezing in stunned shock",
                        "lucas_grant": "standing in the center aisle in his olive-green cardigan speaking with quiet pride toward Investor Richard",
                        "dr_arthur_vance": "standing calmly on the right in his weathered brown tweed jacket listening with quiet dignity",
                    },
                    "chars_end": {
                        "richard_sterling": "staring in utter disbelief on the left at Surgeon Arthur",
                        "lucas_grant": "nodding earnestly in the center aisle",
                        "dr_arthur_vance": "looking at Investor Richard with calm compassion on the right",
                    },
                },
                {
                    "speaker": "richard_sterling",
                    "location_id": "loc_arrival_bridge",
                    "scene_key": "S6_ARRIVAL_REMORSE",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 13.0,
                    "framing": "Medium close-up three-character 50mm anamorphic cinema lens reframed 30 degrees on the same camera axis beside Suite 1A in the golden arrival cabin light",
                    "movement": "Slow iconic cinema push-in to final frame",
                    "action": "In the warm golden-lit walnut-paneled cabin aisle beside Suite 1A, Investor Richard on the left bows his head in deep shame before Surgeon Arthur on the right and Resident Lucas in the center as Arthur places a reassuring hand on his worn tweed lapel and delivers the final moral truth",
                    "dialogue": "You are Chairman Arthur Vance?! Oh God, please forgive my blind greed, sir. Cut your valve prices for working families and apologize to Claire—money never measures human worth.",
                    "dialogue_turns": [
                        {
                            "character_id": "richard_sterling",
                            "line": "You are Chairman Arthur Vance?! Oh God, please forgive my blind greed, sir.",
                        },
                        {
                            "character_id": "dr_arthur_vance",
                            "line": "Cut your valve prices for working families and apologize to Claire—money never measures human worth.",
                        },
                    ],
                    "cues": ["warm golden terminal breeze", "resonant cinematic cello chord"],
                    "props": {
                        "richard_sterling": "unbuttoned charcoal pinstripe suit collar",
                    },
                    "chars": {
                        "richard_sterling": "standing humbled in place on the left in the warm walnut-paneled cabin aisle bowing his head in stunned remorse and lasting gratitude",
                        "lucas_grant": "standing in the center aisle watching with deep respect",
                        "dr_arthur_vance": "standing calmly in place on the right in the walnut-paneled cabin aisle in his weathered brown tweed jacket speaking with warm timeless dignity",
                    },
                    "chars_end": {
                        "richard_sterling": "watching in place on the left with lasting humility and respect",
                        "lucas_grant": "smiling quietly in the center aisle",
                        "dr_arthur_vance": "nodding with quiet dignity in place on the right in the golden cabin light",
                    },
                },
            ]
        if shot_count == 28 or "act1_3min" in (concept_prompt or "").lower():
            surgeon_act1_28_shots = [
                # =========================================================================
                # SCENE 1A (Shots 01-02): St. Jude Surgeons' Post-Op Scrub & Locker Room (03:45 PM)
                # Surgery is already 100% completed; zero patients or active operations in background.
                # =========================================================================
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_hospital_or_suite",
                    "scene_key": "S1A_HOSPITAL_OR_SUITE",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 6.5,
                    "framing": "Medium-wide 35mm f/4 cinema shot inside the quiet hospital surgeons' post-op scrub and locker room showing stainless-steel scrub sinks, wall mirrors, and slate-grey lockers",
                    "movement": "Slow cinematic dolly push-in toward Surgeon Arthur at the stainless-steel post-op scrub sink",
                    "action": "Inside the quiet post-op surgeons' scrub and locker room after completing a 14-hour heart transplant, Surgeon Arthur in his weathered brown herringbone tweed jacket over a pale-blue Oxford shirt washes and dries his tired hands at the stainless-steel scrub sink and speaks aloud with quiet reflection",
                    "dialogue": "Fourteen straight hours on that child's heart transplant... my hands are aching, and my flight to London boards in two hours.",
                    "narration": None,
                    "cues": ["gentle running water at scrub sink", "soft paper towel rustle"],
                    "env_phase": "Stage 1: Quiet relief in the surgeons' post-op scrub and locker room after a 14-hour transplant",
                    "crowd_reaction": "Quiet post-op surgeons' scrub and locker room with zero patients in frame",
                    "props": {},
                    "chars": {
                        "dr_arthur_vance": "standing at the stainless-steel scrub sink in the quiet post-op locker room in his weathered brown tweed jacket over a pale-blue Oxford shirt drying his tired hands and speaking aloud",
                    },
                    "chars_end": {
                        "dr_arthur_vance": "resting his tired hands at the edge of the stainless-steel scrub sink after speaking",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_hospital_or_suite",
                    "scene_key": "S1A_HOSPITAL_OR_SUITE",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.5,
                    "framing": "Medium 50mm f/3.2 cinema shot inside the same post-op surgeons' scrub and locker room at the stainless-steel sink with all slate-grey lockers closed in the background",
                    "movement": "Slow steady push-in on Surgeon Arthur at the stainless-steel scrub sink",
                    "action": "In the same quiet post-op surgeons' scrub and locker room with all slate-grey lockers completely closed behind him, Surgeon Arthur in his weathered brown herringbone tweed jacket flexes his aching fingers after fourteen hours of microsurgery, adjusts his tweed jacket cuff, and speaks aloud",
                    "dialogue": "Thirty years in cardiac surgery, and I still haven't had time to go home and change out of this old tweed jacket.",
                    "narration": None,
                    "cues": ["soft tweed fabric rustle", "quiet deep exhale"],
                    "env_phase": "Stage 2: Post-op surgeons' locker room as Surgeon Arthur prepares to depart for the airport",
                    "crowd_reaction": "Quiet post-op surgeons' scrub and locker room with zero patients in frame and all lockers closed",
                    "props": {},
                    "chars": {
                        "dr_arthur_vance": "standing at the stainless-steel scrub sink in the same post-op scrub room in his weathered brown tweed jacket flexing his tired fingers and speaking aloud with all slate-grey lockers closed behind him",
                    },
                    "chars_end": {
                        "dr_arthur_vance": "adjusting his brown tweed jacket cuff calmly at the stainless-steel scrub sink in the post-op scrub room",
                    },
                },
                # =========================================================================
                # SCENE 1B (Shots 03-04): Hospital Ground-Floor Lobby & Glass Exit Doors (04:15 PM)
                # Both shots stay inside the exact same ground-floor hospital glass lobby.
                # =========================================================================
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_hospital_corridor_exit",
                    "scene_key": "S1B_HOSPITAL_CORRIDOR_EXIT",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 6.2,
                    "framing": "Medium-wide 35mm f/4 cinema shot in the ground-floor hospital marble entrance lobby before the glass sliding doors overlooking the rainy driveway canopy",
                    "movement": "Gentle push-in on Surgeon Arthur in the hospital entrance lobby",
                    "action": "Standing in the ground-floor hospital marble lobby before the glass exit doors in his weathered brown herringbone tweed jacket over a pale-blue Oxford shirt, Surgeon Arthur speaks warmly and reassuringly to grateful family members",
                    "dialogue": "The valve reconstruction was a complete success. Your little girl will grow up strong and healthy.",
                    "narration": None,
                    "cues": ["soft hospital lobby footsteps", "distant hospital PA chime"],
                    "env_phase": "Stage 3: Ground-floor hospital marble lobby near the glass entrance doors",
                    "crowd_reaction": "Grateful family members and hospital staff walking past the reception desk in the background",
                    "props": {},
                    "chars": {
                        "dr_arthur_vance": "standing in the hospital marble lobby before the glass entrance doors in his weathered brown tweed jacket speaking with gentle reassurance",
                    },
                    "chars_end": {
                        "dr_arthur_vance": "nodding warmly in the hospital marble lobby",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_hospital_corridor_exit",
                    "scene_key": "S1B_HOSPITAL_CORRIDOR_EXIT",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.5,
                    "framing": "Medium 50mm f/3.2 cinema shot in the same indoor hospital marble lobby before the rain-streaked glass entrance doors",
                    "movement": "Slow cinematic tracking shot as Surgeon Arthur buttons his jacket in the hospital lobby",
                    "action": "In the same indoor hospital marble lobby before the rain-streaked glass sliding doors, Surgeon Arthur buttons his weathered brown herringbone tweed jacket and speaks warmly before heading toward the exit threshold",
                    "dialogue": "Get some rest tonight—I have to head straight to JFK Airport to catch the evening flight to London.",
                    "narration": None,
                    "cues": ["soft marble lobby footsteps", "automatic glass door chime"],
                    "env_phase": "Stage 4: Indoor hospital marble lobby before the rain-streaked glass entrance doors",
                    "crowd_reaction": "Hospital staff in white coats and visitors walking past the reception counter in the background",
                    "props": {},
                    "chars": {
                        "dr_arthur_vance": "standing in the indoor hospital marble lobby before the glass entrance doors buttoning his weathered brown tweed jacket and speaking warmly",
                    },
                    "chars_end": {
                        "dr_arthur_vance": "turning calmly toward the glass exit doors in the hospital marble lobby",
                    },
                },
                # =========================================================================
                # SCENE 2A (Shot 05): JFK Terminal 4 Concourse Observation Window (05:30 PM)
                # =========================================================================
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_jfk_concourse_window",
                    "scene_key": "S2A_JFK_CONCOURSE_WINDOW",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 6.6,
                    "framing": "Medium-wide 35mm f/4 cinema shot inside JFK Terminal 4 concourse before the towering floor-to-ceiling glass window overlooking a floodlit Boeing 777 on the wet tarmac in the rain",
                    "movement": "Slow majestic dolly push-in toward the panoramic terminal window and Surgeon Arthur",
                    "action": "Surgeon Arthur stands in his weathered brown tweed jacket before the towering rain-streaked terminal glass wall, gazing at the floodlit Boeing 777 parked on the wet tarmac outside in the evening rain and speaking aloud",
                    "dialogue": "Five-thirty PM and the storm is already lashing the tarmac... I just hope Flight One-Eighteen departs on time.",
                    "narration": None,
                    "cues": ["airport terminal concourse ambience", "distant jet turbine whine in rain"],
                    "env_phase": "Stage 1: JFK Terminal 4 departure concourse overlooking the floodlit Boeing 777 on rain-swept tarmac",
                    "crowd_reaction": "Travelers with rolling luggage and seated passengers gazing out at the rain-lashed tarmac in the background",
                    "props": {},
                    "chars": {
                        "dr_arthur_vance": "standing calmly in his weathered brown tweed jacket before the panoramic JFK terminal glass overlooking the floodlit Boeing 777 and speaking aloud",
                    },
                    "chars_end": {
                        "dr_arthur_vance": "turning calmly from the panoramic terminal window toward the boarding gate",
                    },
                },
                # =========================================================================
                # SCENE 2B (Shots 06-08): JFK Terminal 4 Gate B14 Priority Queue (05:50 PM)
                # Master F1 establishes BOTH Investor Richard (left) and Surgeon Arthur (right) at Gate B14.
                # =========================================================================
                {
                    "speaker": "richard_sterling",
                    "location_id": "loc_jfk_gate_b14_queue",
                    "scene_key": "S2B_JFK_GATE_B14_QUEUE",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 6.5,
                    "framing": "Medium-wide two-shot 35mm f/4 cinema lens at the Gate B14 priority boarding lane with red-carpet stanchions and digital gate display reading BA-118 LONDON",
                    "movement": "Slow tense tracking push-in along the Gate B14 priority boarding lane",
                    "action": "At the Gate B14 priority boarding podium with red-carpet stanchions, Investor Richard on the left in his bespoke charcoal three-piece pinstripe suit checks his gold chronograph watch, looks disdainfully at Surgeon Arthur on the right in his weathered brown tweed jacket, and scoffs aloud",
                    "dialogue": "Unbelievable. Do they just let anyone wander onto the First Class red carpet in a worn-out coat like that?",
                    "narration": None,
                    "cues": ["airport gate boarding chime", "murmur of passenger queue"],
                    "env_phase": "Stage 2: Interior Gate B14 priority boarding podium and queue with red carpet stanchions",
                    "crowd_reaction": "Queued travelers watching quietly from behind boarding stanchions in the background",
                    "props": {
                        "richard_sterling": "gold chronograph watch",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left at the Gate B14 priority lane in his charcoal three-piece pinstripe suit checking his gold watch and speaking disdainfully toward Arthur",
                        "dr_arthur_vance": "standing calmly on the right at the Gate B14 priority lane in his weathered brown tweed jacket listening with quiet composure",
                    },
                    "chars_end": {
                        "richard_sterling": "turning his head arrogantly on the left toward Surgeon Arthur",
                        "dr_arthur_vance": "standing composed on the right",
                    },
                },
                {
                    "speaker": "richard_sterling",
                    "location_id": "loc_jfk_gate_b14_queue",
                    "scene_key": "S2B_JFK_GATE_B14_QUEUE",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.4,
                    "framing": "Medium two-shot 50mm f/3.2 cinema lens at the same Gate B14 priority stanchions with the BA-118 gate podium behind them",
                    "movement": "Tense push-in on Investor Richard confronting Surgeon Arthur at Gate B14",
                    "action": "At the same Gate B14 priority lane, Investor Richard on the left in his charcoal pinstripe suit gestures disdainfully at Surgeon Arthur's weathered brown tweed jacket on the right while Arthur listens with quiet dignity",
                    "dialogue": "Excuse me, old man—this red carpet is for First Class Suites, not economy travelers.",
                    "narration": None,
                    "cues": ["tense hush in boarding line", "gate barcode scanner beep"],
                    "env_phase": "Stage 3: Gate B14 priority checkpoint confrontation",
                    "crowd_reaction": "Queued travelers in the background watching as Investor Richard confronts Surgeon Arthur",
                    "props": {},
                    "chars": {
                        "richard_sterling": "standing on the left at Gate B14 in his charcoal pinstripe suit gesturing dismissively at Surgeon Arthur",
                        "dr_arthur_vance": "standing calmly on the right at Gate B14 in his weathered brown tweed jacket listening with quiet dignity",
                    },
                    "chars_end": {
                        "richard_sterling": "folding his arms haughtily on the left at Gate B14",
                        "dr_arthur_vance": "reaching calmly into his tweed breast pocket on the right",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_jfk_gate_b14_queue",
                    "scene_key": "S2B_JFK_GATE_B14_QUEUE",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.2,
                    "framing": "Reverse-angle medium two-shot 50mm f/3.2 cinema lens at the same Gate B14 priority podium",
                    "movement": "Steady cinema push-in on Surgeon Arthur and Investor Richard at Gate B14",
                    "action": "At the same Gate B14 podium, Surgeon Arthur on the right in his weathered brown tweed jacket holds up his gold-trimmed BA-118 First-Class boarding pass in his right hand and speaks with calm composure to Investor Richard on the left",
                    "dialogue": "I know where I am standing, sir. We are boarding the exact same aircraft tonight.",
                    "narration": None,
                    "cues": ["gate scanner confirmation chime", "measured footsteps"],
                    "env_phase": "Stage 4: Gate B14 priority boarding lane as First-Class boarding opens",
                    "crowd_reaction": "Nearby passengers nodding in quiet respect as Surgeon Arthur displays his gold First-Class pass",
                    "props": {
                        "dr_arthur_vance": "gold-trimmed First-Class boarding pass",
                    },
                    "chars": {
                        "richard_sterling": "standing stiffly on the left at Gate B14 in his charcoal pinstripe suit glaring at the gold boarding pass",
                        "dr_arthur_vance": "standing calmly on the right at Gate B14 in his brown tweed jacket holding up his gold-trimmed boarding pass",
                    },
                    "chars_end": {
                        "richard_sterling": "looking away stiffly on the left",
                        "dr_arthur_vance": "lowering his boarding pass calmly on the right",
                    },
                },
                # =========================================================================
                # SCENE 3 (Shots 09-13): Boeing 777 First-Class Cabin Boarding Aisle (06:15 PM)
                # Master F1 establishes Purser Claire, Investor Richard, and Surgeon Arthur inside the First-Class aisle.
                # =========================================================================
                {
                    "speaker": "purser_claire",
                    "location_id": "loc_first_class_cabin_aisle",
                    "scene_key": "S3A_FIRST_CLASS_BOARDING_CROWD",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 6.5,
                    "framing": "Medium-wide three-character 35mm f/4 cinema shot in the Boeing 777 First-Class cabin aisle with warm 3200K sconces, dark walnut trim, and cream quilted leather suites",
                    "movement": "Slow warm dolly push-in down the walnut-paneled First-Class cabin aisle",
                    "action": "In the luxury Boeing 777 First-Class cabin aisle beside Suite 1A, Investor Richard stands on the left in his charcoal pinstripe suit holding a crystal champagne flute while Purser Claire in the center in her navy blazer holds her silver manifest tablet and speaks warmly to welcome Surgeon Arthur on the right in his brown tweed jacket",
                    "dialogue": "Welcome aboard British Airways First Class, gentlemen. Please allow me to check your suite assignments.",
                    "narration": None,
                    "cues": ["warm luxury cabin boarding music", "crystal champagne glass clink"],
                    "env_phase": "Stage 1: Populated Boeing 777 First-Class cabin under warm 3200K golden sconces during boarding",
                    "crowd_reaction": "Seated First-Class passengers in background suites sipping welcome champagne",
                    "props": {
                        "richard_sterling": "crystal champagne flute",
                        "purser_claire": "silver cabin manifest tablet",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left beside Suite 1A in his charcoal pinstripe suit holding a crystal champagne flute",
                        "purser_claire": "standing in the center of the First-Class aisle in her navy purser blazer holding her silver manifest tablet and speaking with a welcoming smile",
                        "dr_arthur_vance": "standing on the right in the First-Class aisle in his weathered brown tweed jacket listening politely",
                    },
                    "chars_end": {
                        "richard_sterling": "frowning on the left beside Suite 1A as he notices Arthur's tweed jacket",
                        "purser_claire": "gesturing politely toward Suite 2A in the center",
                        "dr_arthur_vance": "nodding politely on the right",
                    },
                },
                {
                    "speaker": "richard_sterling",
                    "location_id": "loc_first_class_cabin_aisle",
                    "scene_key": "S3A_FIRST_CLASS_BOARDING_CROWD",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.0,
                    "framing": "Medium two-shot 35mm f/3.2 cinema lens in the same Boeing 777 First-Class cabin aisle beside Suite 1A",
                    "movement": "Slow tense dolly push-in along the walnut-paneled cabin aisle",
                    "action": "Standing on the left in the First-Class cabin aisle holding his crystal champagne flute, Investor Richard blocks the aisle and points disdainfully at Surgeon Arthur standing composed on the right in his brown tweed jacket",
                    "dialogue": "Hold it right there. Economy is behind the curtain—you are blocking my suite.",
                    "narration": None,
                    "cues": ["soft luxury cabin boarding chime", "crystal glass clink"],
                    "props": {
                        "richard_sterling": "crystal champagne flute",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left of the First-Class aisle in his charcoal pinstripe suit holding a crystal champagne flute and pointing at Surgeon Arthur",
                        "dr_arthur_vance": "standing calmly on the right of the First-Class aisle in his weathered brown tweed jacket",
                    },
                    "chars_end": {
                        "richard_sterling": "standing haughtily on the left beside Suite 1A holding his champagne flute",
                        "dr_arthur_vance": "reaching calmly toward his tweed breast pocket on the right",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_first_class_cabin_aisle",
                    "scene_key": "S3A_FIRST_CLASS_BOARDING_CROWD",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 4.5,
                    "framing": "Medium 50mm f/3.2 cinema shot in the same First-Class cabin aisle focusing on Surgeon Arthur displaying his Seat 2A boarding pass",
                    "movement": "Crisp push-in on Surgeon Arthur in the walnut-paneled First-Class aisle",
                    "action": "Standing in the same walnut-paneled First-Class aisle, Surgeon Arthur holds up his gold-trimmed Suite 2A boarding pass calmly in his right hand and speaks with quiet dignity",
                    "dialogue": "My ticket is Suite Two-A, sir. I just finished a fourteen-hour surgery and need rest.",
                    "narration": None,
                    "cues": ["crisp paper boarding pass rustle", "warm cabin hum"],
                    "props": {
                        "dr_arthur_vance": "gold-trimmed Suite 2A boarding pass",
                    },
                    "chars": {
                        "dr_arthur_vance": "standing in the First-Class cabin aisle in his weathered brown tweed jacket holding up his gold-trimmed Suite 2A boarding pass",
                    },
                    "chars_end": {
                        "dr_arthur_vance": "lowering his Suite 2A boarding pass calmly in the First-Class aisle",
                    },
                },
                {
                    "speaker": "richard_sterling",
                    "location_id": "loc_first_class_cabin_aisle",
                    "scene_key": "S3A_FIRST_CLASS_BOARDING_CROWD",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.5,
                    "framing": "Reverse-angle medium two-shot 35mm f/3.2 cinema lens in the same First-Class cabin aisle showing Investor Richard and Surgeon Arthur with seated passengers behind them",
                    "movement": "Subtle tense lateral drift across the First-Class aisle",
                    "action": "In the same First-Class cabin aisle, Investor Richard stands on the left holding his champagne flute and scoffs aloud at Surgeon Arthur's jacket while seated business passengers in the background suites lower their newspapers and watch",
                    "dialogue": "A fourteen-hour shift? Look at those frayed elbows—there is no way you belong in a luxury suite.",
                    "narration": None,
                    "cues": ["newspaper pages rustling", "awkward hushed cabin silence"],
                    "env_phase": "Stage 2: First-Class boarding atmosphere turning silent and observant around Suite 1A",
                    "crowd_reaction": "Seated First-Class passengers in cream leather suites lowering their newspapers and watching in silence",
                    "props": {
                        "richard_sterling": "crystal champagne flute",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left beside Suite 1A in his charcoal pinstripe suit holding his champagne flute and speaking disdainfully",
                        "dr_arthur_vance": "standing calmly on the right in the First-Class aisle in his weathered brown tweed jacket listening with quiet composure",
                    },
                    "chars_end": {
                        "richard_sterling": "glancing arrogantly around the cabin on the left",
                        "dr_arthur_vance": "standing with quiet composure on the right",
                    },
                },
                {
                    "speaker": "purser_claire",
                    "location_id": "loc_first_class_cabin_aisle",
                    "scene_key": "S3A_FIRST_CLASS_BOARDING_CROWD",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.2,
                    "framing": "Medium three-shot 35mm f/3.2 cinema lens in the same First-Class aisle showing Investor Richard on the left, Purser Claire in the center, and Surgeon Arthur on the right",
                    "movement": "Smooth push-in on Purser Claire addressing Investor Richard",
                    "action": "Stepping politely into the center of the First-Class aisle in her navy-blue purser blazer holding her silver manifest tablet, Purser Claire speaks with poised airline professionalism to Investor Richard on the left while Surgeon Arthur stands composed on the right",
                    "dialogue": "Sir, Doctor Arthur is our confirmed First-Class guest in Suite Two-A.",
                    "narration": None,
                    "cues": ["soft tablet chime", "low cabin air conditioning hum"],
                    "env_phase": "Stage 3: Purser Claire upholding airline protocol in the First-Class aisle",
                    "crowd_reaction": "Seated First-Class passengers watching from their suites as Purser Claire checks the manifest",
                    "props": {
                        "richard_sterling": "crystal champagne flute",
                        "purser_claire": "silver cabin manifest tablet",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left in his charcoal pinstripe suit frowning impatiently",
                        "purser_claire": "standing in the center in her navy purser blazer showing her silver manifest tablet politely",
                        "dr_arthur_vance": "standing calmly on the right in his weathered brown tweed jacket",
                    },
                    "chars_end": {
                        "richard_sterling": "raising his hand on the left to interrupt Purser Claire",
                        "purser_claire": "holding her silver manifest tablet tensely in the center",
                        "dr_arthur_vance": "standing composed on the right",
                    },
                },
                # =========================================================================
                # SCENE 4 (Shots 14-19): Suite 2A Confrontation & Clinical Warning (06:18 PM)
                # Master F1 establishes Investor Richard, Purser Claire, and Surgeon Arthur beside Suite 2A in 35mm f/4 deep focus.
                # =========================================================================
                {
                    "speaker": "richard_sterling",
                    "location_id": "loc_suite_2a_station",
                    "scene_key": "S4_SUITE_2A_CONFRONTATION_AND_WARNING",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 6.0,
                    "framing": "Medium-wide three-character 35mm f/4 cinema shot beside Suite 2A showing Investor Richard on the left, Purser Claire in the center, and Surgeon Arthur on the right in the walnut-and-cream-leather Boeing 777 cabin",
                    "movement": "Tense push-in on Investor Richard beside Suite 2A",
                    "action": "Standing on the left beside Suite 2A in his bespoke charcoal three-piece pinstripe suit, Investor Richard gestures aggressively toward the rear cabin curtain while Purser Claire stands in the center holding her silver manifest tablet and Surgeon Arthur stands calmly on the right",
                    "dialogue": "Purser, look at that jacket! I spend two hundred grand a year on this airline. Move him behind the curtain!",
                    "narration": None,
                    "cues": ["sharp finger snap", "tense cabin hush"],
                    "props": {
                        "purser_claire": "silver cabin manifest tablet",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left beside Suite 2A in his charcoal pinstripe suit gesturing aggressively toward the rear curtain",
                        "purser_claire": "standing in the center beside Suite 2A in her navy purser blazer holding her silver manifest tablet",
                        "dr_arthur_vance": "standing calmly on the right beside Suite 2A in his weathered brown tweed jacket",
                    },
                    "chars_end": {
                        "richard_sterling": "crossing his arms arrogantly on the left beside Suite 2A",
                        "purser_claire": "looking anxiously between the two men in the center",
                        "dr_arthur_vance": "observing Richard's neck closely from the right",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_suite_2a_station",
                    "scene_key": "S4_SUITE_2A_CONFRONTATION_AND_WARNING",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.6,
                    "framing": "Medium 50mm f/3.2 cinema shot beside Suite 2A focusing on Surgeon Arthur observing Investor Richard in the warm walnut cabin",
                    "movement": "Slow clinical push-in on Surgeon Arthur's observant gaze",
                    "action": "Standing beside Suite 2A in his weathered brown tweed jacket, Surgeon Arthur clinically observes the bulging jugular vein pulsing at Richard's neck and speaks with calm medical concern",
                    "dialogue": "Wait a moment, sir—the jugular vein in your neck is severely distended, and your pulse is racing.",
                    "narration": None,
                    "cues": ["subtle shallow inhalation", "silk necktie rustle"],
                    "env_phase": "Stage 2: Clinical observation in the warm-lit Suite 2A aisle",
                    "crowd_reaction": "Seated First-Class onlookers in adjacent suites watching in silence",
                    "props": {},
                    "chars": {
                        "dr_arthur_vance": "standing beside Suite 2A in his weathered brown tweed jacket observing Richard and speaking with calm clinical concern",
                    },
                    "chars_end": {
                        "dr_arthur_vance": "narrowing his eyes with professional medical focus",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_suite_2a_station",
                    "scene_key": "S4_SUITE_2A_CONFRONTATION_AND_WARNING",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.5,
                    "framing": "Reverse-angle medium two-shot 50mm f/3.2 cinema lens beside Suite 2A showing Investor Richard on the left and Surgeon Arthur speaking on the right",
                    "movement": "Steady cinema push-in on Surgeon Arthur delivering his medical warning",
                    "action": "Standing on the right beside Suite 2A, Surgeon Arthur looks directly at Investor Richard on the left and delivers a calm, professional medical warning about cardiovascular strain at altitude",
                    "dialogue": "As a cardiac surgeon, I strongly advise you to sit down and avoid champagne at thirty-five thousand feet tonight.",
                    "narration": None,
                    "cues": ["quiet cabin hum", "soft wool jacket rustle"],
                    "env_phase": "Stage 2: Surgeon Arthur delivering a calm clinical warning beside Suite 2A",
                    "crowd_reaction": "Background First-Class passengers leaning forward slightly in their cream leather seats to listen",
                    "props": {},
                    "chars": {
                        "richard_sterling": "standing on the left beside Suite 2A in his charcoal pinstripe suit listening with a stiff scowl",
                        "dr_arthur_vance": "standing on the right beside Suite 2A in his weathered brown tweed jacket speaking with calm clinical authority",
                    },
                    "chars_end": {
                        "richard_sterling": "scoffing angrily on the left beside Suite 2A",
                        "dr_arthur_vance": "watching Richard with steady compassionate eyes on the right",
                    },
                },
                {
                    "speaker": "richard_sterling",
                    "location_id": "loc_suite_2a_station",
                    "scene_key": "S4_SUITE_2A_CONFRONTATION_AND_WARNING",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.2,
                    "framing": "Medium two-shot 50mm f/3.2 cinema lens beside Suite 2A on Investor Richard on the left and Purser Claire on the right",
                    "movement": "Tense push-in on Investor Richard snapping angrily at Purser Claire",
                    "action": "Standing beside Suite 2A in his charcoal pinstripe suit, Investor Richard on the left sneers with hostile fury, rejecting Arthur's diagnosis and threatening Purser Claire on the right",
                    "dialogue": "Keep your cheap diagnoses to yourself! Purser, get him out behind the curtain, or tomorrow you won't wear those wings.",
                    "narration": None,
                    "cues": ["arrogant scoff", "tense cabin hush"],
                    "env_phase": "Stage 3: Peak confrontation at Suite 2A as Investor Richard threatens the crew's jobs",
                    "crowd_reaction": "Seated passengers in the background exchanging uncomfortable glances",
                    "props": {
                        "purser_claire": "silver cabin manifest tablet",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left beside Suite 2A in his charcoal pinstripe suit snapping with hostile anger",
                        "purser_claire": "standing on the right beside Suite 2A in her navy purser blazer holding her silver manifest tablet tensely",
                    },
                    "chars_end": {
                        "richard_sterling": "glaring coldly on the left beside Suite 2A",
                        "purser_claire": "looking distressed on the right",
                    },
                },
                {
                    "speaker": "purser_claire",
                    "location_id": "loc_suite_2a_station",
                    "scene_key": "S4_SUITE_2A_CONFRONTATION_AND_WARNING",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.5,
                    "framing": "Medium 50mm f/3.2 cinema shot beside Suite 2A on Purser Claire clutching her silver manifest tablet with Surgeon Arthur beside her",
                    "movement": "Intimate empathetic push-in on Purser Claire's conflicted expression",
                    "action": "Beside Suite 2A, Purser Claire stands in distress in her navy blazer and silk neck scarf holding her silver manifest tablet and speaks pleadingly while Surgeon Arthur on the right watches her sympathetically",
                    "dialogue": "Please, Mr. Sterling, both suites are confirmed—I cannot simply force a ticketed First-Class passenger into Economy.",
                    "narration": None,
                    "cues": ["quiet conflicted breath", "soft cabin chime"],
                    "env_phase": "Stage 4: Purser Claire caught between protocol and board-member intimidation",
                    "crowd_reaction": "Background First-Class passengers watching quietly from their suites",
                    "props": {
                        "purser_claire": "silver cabin manifest tablet",
                    },
                    "chars": {
                        "purser_claire": "standing on the left beside Suite 2A in her navy purser blazer clutching her silver manifest tablet and speaking in distress",
                        "dr_arthur_vance": "standing on the right beside Suite 2A in his brown tweed jacket looking sympathetically at Claire",
                    },
                    "chars_end": {
                        "purser_claire": "looking pleadingly toward Surgeon Arthur",
                        "dr_arthur_vance": "nodding gently to reassure her",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_suite_2a_station",
                    "scene_key": "S4_SUITE_2A_CONFRONTATION_AND_WARNING",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.0,
                    "framing": "Medium three-shot 35mm f/3.2 cinema lens beside Suite 2A with Investor Richard on the left, Purser Claire in the center, and Surgeon Arthur on the right",
                    "movement": "Slow steady push-in on Surgeon Arthur as he speaks with quiet dignity",
                    "action": "Beside Suite 2A, Surgeon Arthur on the right in his weathered brown tweed jacket raises a calm hand to reassure Purser Claire in the center and addresses Investor Richard on the left with quiet dignity",
                    "dialogue": "Don't trouble the crew, Claire. Keep the suite, sir—I will gladly take Economy so all three hundred passengers can depart on time.",
                    "narration": None,
                    "cues": ["soft wool jacket rustle", "quiet respectful murmur"],
                    "props": {
                        "purser_claire": "silver cabin manifest tablet",
                    },
                    "chars": {
                        "richard_sterling": "standing on the left beside Suite 2A in his charcoal pinstripe suit smirking smugly",
                        "purser_claire": "standing in the center in her navy purser blazer looking at Arthur with gratitude and relief",
                        "dr_arthur_vance": "standing on the right in his weathered brown tweed jacket speaking with quiet dignity",
                    },
                    "chars_end": {
                        "richard_sterling": "standing on the left beside Suite 2A with a smug expression",
                        "purser_claire": "standing in the center holding her silver manifest tablet with quiet gratitude toward Arthur",
                        "dr_arthur_vance": "nodding calmly with composed dignity on the right",
                    },
                },
                # =========================================================================
                # SCENE 5 (Shots 20-23): Cabin Divider Curtain Threshold (06:22 PM)
                # All 4 shots stay at the pleated navy cabin divider curtain with Purser Claire and Surgeon Arthur.
                # =========================================================================
                {
                    "speaker": "purser_claire",
                    "location_id": "loc_cabin_divider_transition",
                    "scene_key": "S5_CABIN_CURTAIN_TRANSITION",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 4.5,
                    "framing": "Medium-wide two-shot 35mm f/4 cinema lens at the pleated navy cabin divider curtain between First Class and Economy",
                    "movement": "Intimate push-in on Purser Claire and Surgeon Arthur at the curtain threshold",
                    "action": "At the pleated navy cabin divider curtain, Purser Claire on the left holds back the curtain with one hand and looks with deep professional respect and apology at Surgeon Arthur standing on the right in his weathered brown tweed jacket",
                    "dialogue": "I am so sorry, Doctor Vance. He sits on the airline board, and management gave him priority.",
                    "narration": None,
                    "cues": ["pleated curtain fabric rustle", "low turbine spooling hum"],
                    "props": {
                        "purser_claire": "silver cabin manifest tablet",
                    },
                    "chars": {
                        "purser_claire": "standing on the left holding back the pleated navy cabin divider curtain looking apologetically at Arthur",
                        "dr_arthur_vance": "standing calmly on the right at the curtain threshold in his weathered brown tweed jacket",
                    },
                    "chars_end": {
                        "purser_claire": "nodding respectfully beside the pleated curtain on the left",
                        "dr_arthur_vance": "smiling gently with quiet understanding on the right",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_cabin_divider_transition",
                    "scene_key": "S5_CABIN_CURTAIN_TRANSITION",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.5,
                    "framing": "Medium two-shot 35mm f/3.2 cinema lens at the same pleated navy cabin divider curtain looking toward the populated Economy aisle",
                    "movement": "Smooth push-in on Surgeon Arthur and Purser Claire at the pleated cabin divider curtain",
                    "action": "At the same pleated navy cabin divider curtain with Purser Claire on the left, Surgeon Arthur on the right in his weathered brown tweed jacket looks warmly down the populated Economy cabin aisle and speaks with calm warmth",
                    "dialogue": "Walking past this curtain into a cabin of three hundred travelers, I honestly feel far more at home.",
                    "narration": None,
                    "cues": ["seatbelt buckles clicking across rows", "warm murmur of economy passengers"],
                    "env_phase": "Stage 2: Populated Boeing 777 Economy cabin threshold as passengers settle in",
                    "crowd_reaction": "Seated passengers in rows beyond the curtain settling in and reading under warm cabin lights",
                    "props": {},
                    "chars": {
                        "purser_claire": "standing on the left beside the pleated navy cabin divider curtain listening respectfully",
                        "dr_arthur_vance": "standing on the right at the curtain threshold in his weathered brown tweed jacket speaking warmly",
                    },
                    "chars_end": {
                        "purser_claire": "smiling softly on the left",
                        "dr_arthur_vance": "turning his head warmly toward Claire on the right",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_cabin_divider_transition",
                    "scene_key": "S5_CABIN_CURTAIN_TRANSITION",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 5.0,
                    "framing": "Medium two-shot 50mm f/3.2 cinema lens at the same cabin divider curtain on Surgeon Arthur reassuring Purser Claire",
                    "movement": "Gentle push-in on Surgeon Arthur smiling warmly at Purser Claire",
                    "action": "Standing at the same pleated cabin divider curtain in his weathered brown tweed jacket, Surgeon Arthur on the right offers a warm, reassuring smile with gentle humor to Purser Claire on the left",
                    "dialogue": "It is alright, Claire. Every seat on this aircraft arrives in London at the exact same time.",
                    "narration": None,
                    "cues": ["soft cabin chime", "gentle chuckle"],
                    "props": {},
                    "chars": {
                        "purser_claire": "standing on the left beside the pleated curtain smiling in grateful relief",
                        "dr_arthur_vance": "standing on the right in his weathered brown tweed jacket speaking warmly with gentle humor",
                    },
                    "chars_end": {
                        "purser_claire": "nodding warmly on the left",
                        "dr_arthur_vance": "smiling with quiet peace on the right",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_cabin_divider_transition",
                    "scene_key": "S5_CABIN_CURTAIN_TRANSITION",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.5,
                    "framing": "Medium 50mm f/3.2 cinema shot at the same cabin divider threshold on Surgeon Arthur speaking reassuringly before heading to his seat",
                    "movement": "Slow contemplative push-in on Surgeon Arthur at the cabin divider threshold",
                    "action": "At the same cabin divider threshold, Surgeon Arthur in his brown tweed jacket speaks with quiet clinical foresight before heading down the Economy aisle",
                    "dialogue": "Besides, if Mr. Sterling's blood pressure keeps rising at altitude, you may need to call me back up front.",
                    "narration": None,
                    "cues": ["subtle cabin chime", "deep turbine takeoff roll roar"],
                    "env_phase": "Stage 3: Cabin lights softening for departure roll as jet turbines spool up",
                    "crowd_reaction": "Passengers resting against headrests in the background as the aircraft prepares for takeoff",
                    "props": {},
                    "chars": {
                        "dr_arthur_vance": "standing calmly at the cabin divider threshold in his brown tweed jacket speaking with quiet clinical foresight",
                    },
                    "chars_end": {
                        "dr_arthur_vance": "looking calmly toward his Economy row",
                    },
                },
                # =========================================================================
                # SCENE 6 (Shots 24-28): Economy Row 34 Passenger Seats & Climb into Storm (06:30 PM)
                # Master F1 establishes Resident Lucas (left, 34A) and Surgeon Arthur (right, 34C) seated side-by-side facing forward.
                # =========================================================================
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_economy_row34_seats",
                    "scene_key": "S6_ECONOMY_ROW34_AND_CLIMB",
                    "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                    "duration": 6.6,
                    "framing": "Front-3/4 medium two-shot 35mm f/4 cinema lens looking at a single side-by-side forward-facing Row 34 seat pair (34A window, 34C aisle) with warm cream seats and dark walnut trim",
                    "movement": "Slow cinema push-in on Resident Lucas and Surgeon Arthur seated side-by-side in Row 34",
                    "action": "Seated side-by-side in adjacent forward-facing seats in Row 34 with both cream leather headrests directly behind their shoulders, Resident Lucas on the left in window seat 34A in his olive-green cardigan rests his hands calmly in his lap while Surgeon Arthur on the right in aisle seat 34C settles in and speaks warmly",
                    "dialogue": "Excuse me, young man—looks like I have the aisle seat right beside you tonight. Heading to the London medical summit?",
                    "narration": None,
                    "cues": ["deep jet engine climb hum", "soft tweed fabric rustle"],
                    "env_phase": "Stage 1: Climb through night clouds over the Atlantic with warm reading lamps illuminating Row 34",
                    "crowd_reaction": "Seated passengers in rows behind Row 34 resting under overhead reading lamps",
                    "props": {},
                    "chars": {
                        "lucas_grant": "seated side-by-side in window seat 34A facing forward with the cream leather headrest directly behind his shoulders, hands resting calmly in his lap",
                        "dr_arthur_vance": "seated side-by-side in adjacent aisle seat 34C facing forward with the cream leather headrest directly behind his shoulders speaking warmly to Lucas",
                    },
                    "chars_end": {
                        "lucas_grant": "turning his head in sudden recognition toward Arthur",
                        "dr_arthur_vance": "turning his head slightly left toward Lucas",
                    },
                },
                {
                    "speaker": "lucas_grant",
                    "location_id": "loc_economy_row34_seats",
                    "scene_key": "S6_ECONOMY_ROW34_AND_CLIMB",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 5.5,
                    "framing": "Front-3/4 medium two-shot 50mm f/3.2 cinema lens on Resident Lucas and Surgeon Arthur seated side-by-side in Row 34 facing forward",
                    "movement": "Subtle push-in on Resident Lucas turning in admiration toward Surgeon Arthur",
                    "action": "Seated side-by-side in the same forward-facing seats in Row 34 with cream leather headrests behind their shoulders, Resident Lucas on the left in seat 34A turns in amazement toward Surgeon Arthur on the right in seat 34C with his hands resting calmly in his lap",
                    "dialogue": "Doctor Arthur Vance?! I studied your thoracic surgery textbook—why are you sitting back here in Economy?",
                    "narration": None,
                    "cues": ["jet engines climbing at altitude", "soft cabin air vent hum"],
                    "props": {},
                    "chars": {
                        "lucas_grant": "seated side-by-side in window seat 34A facing forward with hands resting calmly in his lap, speaking to Arthur in admiration",
                        "dr_arthur_vance": "seated side-by-side in aisle seat 34C facing forward listening with a calm, gentle smile",
                    },
                    "chars_end": {
                        "lucas_grant": "looking at Arthur with earnest awe in seat 34A",
                        "dr_arthur_vance": "smiling warmly beside him in seat 34C",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_economy_row34_seats",
                    "scene_key": "S6_ECONOMY_ROW34_AND_CLIMB",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 5.0,
                    "framing": "Front-3/4 medium two-shot 50mm f/3.2 cinema lens on Resident Lucas and Surgeon Arthur seated side-by-side in Row 34",
                    "movement": "Gentle push-in on Surgeon Arthur seated calmly in Row 34C",
                    "action": "Seated side-by-side in Row 34 beside Resident Lucas on the left, Surgeon Arthur on the right in seat 34C rests his tired hands calmly on the armrests over his fastened seatbelt and speaks with seasoned medical humility",
                    "dialogue": "Pride never saved a patient, Lucas. Tonight I am just a tired doctor heading to a conference.",
                    "narration": None,
                    "cues": ["soft tweed fabric rustle", "steady cabin hum"],
                    "props": {},
                    "chars": {
                        "lucas_grant": "seated side-by-side in window seat 34A facing forward listening with deep respect",
                        "dr_arthur_vance": "seated side-by-side in aisle seat 34C facing forward resting his hands calmly on the armrests and speaking with gentle humility",
                    },
                    "chars_end": {
                        "lucas_grant": "nodding thoughtfully in seat 34A",
                        "dr_arthur_vance": "smiling warmly toward Lucas in seat 34C",
                    },
                },
                {
                    "speaker": "lucas_grant",
                    "location_id": "loc_economy_row34_seats",
                    "scene_key": "S6_ECONOMY_ROW34_AND_CLIMB",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.4,
                    "framing": "Front-3/4 medium two-shot 50mm f/3.2 cinema lens on Resident Lucas in seat 34A leaning toward Surgeon Arthur in seat 34C",
                    "movement": "Tense push-in on Resident Lucas speaking with clinical concern in Row 34",
                    "action": "Seated side-by-side in forward-facing Row 34, Resident Lucas on the left in his olive-green cardigan leans slightly toward Surgeon Arthur on the right with a furrowed brow, sharing his clinical observation of Richard's condition at the gate",
                    "dialogue": "That man in Suite One-A was coughing hard earlier, Doctor—his breathing was labored at the gate.",
                    "narration": None,
                    "cues": ["subtle airframe vibration", "distant cabin chime"],
                    "env_phase": "Stage 2: Aircraft reaching 35,000 feet as early high-altitude wind shear vibrates the cabin",
                    "crowd_reaction": "Seated passengers in background rows looking around slightly as the cabin begins to vibrate",
                    "props": {},
                    "chars": {
                        "lucas_grant": "seated side-by-side in forward-facing seat 34A in his olive cardigan leaning in and speaking with clinical concern",
                        "dr_arthur_vance": "seated side-by-side in forward-facing seat 34C listening with focused clinical attention",
                    },
                    "chars_end": {
                        "lucas_grant": "looking anxiously toward Arthur in seat 34A",
                        "dr_arthur_vance": "nodding gravely in seat 34C",
                    },
                },
                {
                    "speaker": "dr_arthur_vance",
                    "location_id": "loc_economy_row34_seats",
                    "scene_key": "S6_ECONOMY_ROW34_AND_CLIMB",
                    "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                    "duration": 6.6,
                    "framing": "Wide front-3/4 two-shot 35mm f/4 cinema lens on Row 34 as amber seatbelt signs illuminate overhead",
                    "movement": "Dramatic tense push-in on Resident Lucas and Surgeon Arthur in Row 34 as storm turbulence strikes",
                    "action": "Seated side-by-side in forward-facing Row 34 seats with cream leather headrests behind their shoulders, Resident Lucas on the left in seat 34A and Surgeon Arthur on the right in seat 34C look up as overhead amber seatbelt signs chime and Arthur speaks gravely to Lucas",
                    "dialogue": "You have a sharp clinical eye, Lucas. Fasten your seatbelt—at thirty-five thousand feet, his heart is heading into danger.",
                    "narration": None,
                    "cues": ["urgent double cabin seatbelt chime", "heavy high-altitude airframe shudder"],
                    "env_phase": "Stage 3: Boeing 777 entering severe Atlantic storm turbulence at 35,000 feet under amber fasten-seatbelt alerts",
                    "crowd_reaction": "Seated Economy passengers in background rows gripping armrests and looking up at illuminated amber signs",
                    "props": {},
                    "chars": {
                        "lucas_grant": "seated side-by-side in forward-facing seat 34A with headrest behind shoulders listening tensely to Arthur",
                        "dr_arthur_vance": "seated side-by-side in forward-facing seat 34C with headrest behind shoulders speaking gravely to Lucas",
                    },
                    "chars_end": {
                        "lucas_grant": "gripping his armrest tensely in seat 34A",
                        "dr_arthur_vance": "sitting composed with grave clinical alertness in seat 34C",
                    },
                },
            ]
            return surgeon_act1_28_shots[:shot_count]

        surgeon_24_shots = [
            # SCENE 1 (Shots 01-02): First-Class Aisle Boarding Confrontation (Unified loc_first_class_aisle)
            {
                "speaker": "richard_sterling",
                "location_id": "loc_first_class_aisle",
                "scene_key": "S1_FIRST_CLASS_BOARDING",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 6.0,
                "framing": "Medium-wide two-shot 35mm anamorphic cinema lens f/4 deep-focus in the luxury Boeing 777 cabin aisle beside Suite 1A",
                "movement": "Slow tense dolly push-in along the walnut-paneled cabin aisle",
                "action": "Standing on the left in the Boeing 777 cabin aisle beside Suite 1A holding a crystal champagne flute with his gold chronograph watch gleaming, Investor Richard blocks the aisle and points disdainfully at Surgeon Arthur standing calmly on the right in his weathered brown tweed jacket",
                "dialogue": "Hold it right there—Economy is behind the curtain, and you are blocking my suite. Excuse me, sir, my boarding pass is for Suite Two-A right here.",
                "dialogue_turns": [
                    {
                        "character_id": "richard_sterling",
                        "line": "Hold it right there—Economy is behind the curtain, and you are blocking my suite.",
                    },
                    {
                        "character_id": "dr_arthur_vance",
                        "line": "Excuse me, sir, my boarding pass is for Suite Two-A right here.",
                    },
                ],
                "cues": ["soft luxury cabin boarding chime", "crystal glass clink"],
                "props": {
                    "richard_sterling": "crystal champagne flute and gold chronograph watch",
                },
                "chars": {
                    "richard_sterling": "standing in place on the left of the cabin aisle beside Suite 1A in his charcoal pinstripe suit holding a crystal champagne flute and pointing at Surgeon Arthur",
                    "dr_arthur_vance": "standing calmly in place on the right of the cabin aisle in his weathered brown tweed jacket listening with quiet composure",
                },
                "chars_end": {
                    "richard_sterling": "standing haughtily in place on the left beside Suite 1A holding his champagne flute",
                    "dr_arthur_vance": "standing calmly in place on the right reaching toward his tweed breast pocket",
                },
            },
            {
                "speaker": "dr_arthur_vance",
                "location_id": "loc_first_class_aisle",
                "scene_key": "S1_FIRST_CLASS_BOARDING",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 3.2,
                "framing": "Medium two-shot 35mm cinema lens in the same Boeing 777 cabin aisle beside Suite 1A focusing on Surgeon Arthur on the right",
                "movement": "Crisp push-in on Surgeon Arthur holding up his boarding pass",
                "action": "In the same walnut-paneled cabin aisle beside Suite 1A, Surgeon Arthur on the right holds up his gold-trimmed Seat 2A boarding pass calmly toward Investor Richard standing on the left",
                "dialogue": "My ticket is Suite Two-A, sir. I just finished a fourteen-hour heart surgery.",
                "cues": ["crisp paper boarding pass rustle", "quiet cabin hum"],
                "props": {
                    "dr_arthur_vance": "gold-trimmed Seat 2A boarding pass in right hand",
                },
                "chars": {
                    "richard_sterling": "standing on the left beside Suite 1A looking disdainfully at the boarding pass with mouth closed",
                    "dr_arthur_vance": "standing on the right in his weathered brown tweed jacket holding up his gold-trimmed Seat 2A boarding pass",
                },
                "chars_end": {
                    "richard_sterling": "scoffing on the left beside Suite 1A with mouth closed",
                    "dr_arthur_vance": "lowering his Seat 2A boarding pass calmly on the right",
                },
            },
            # SCENE 2 (Shots 03-04): Suite 2A 3-Character Downgrade Confrontation (Unified loc_suite_2a)
            {
                "speaker": "richard_sterling",
                "location_id": "loc_suite_2a",
                "scene_key": "S2_SUITE_2A",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 6.0,
                "framing": "Medium-wide three-character 35mm anamorphic cinema shot f/4 deep-focus in the Boeing 777 cabin aisle beside Suite 2A",
                "movement": "Slow tense dolly push-in on Investor Richard, Purser Claire, and Surgeon Arthur beside Suite 2A",
                "action": "Standing on the left beside Suite 2A in his charcoal pinstripe suit, Investor Richard snaps his fingers and points arrogantly at Surgeon Arthur on the right while Purser Claire stands between them holding her silver manifest tablet",
                "dialogue": "Purser, look at that jacket! I spend two hundred grand a year—move him to coach!",
                "cues": ["sharp finger snap", "tense cabin hush"],
                "props": {
                    "richard_sterling": "gold chronograph watch on wrist",
                    "purser_claire": "silver cabin manifest tablet",
                },
                "chars": {
                    "richard_sterling": "standing in place on the left beside Suite 2A in his charcoal pinstripe suit gesturing sharply toward Surgeon Arthur",
                    "purser_claire": "standing in place in the center in her navy purser blazer and crimson-gold silk scarf holding her silver manifest tablet",
                    "dr_arthur_vance": "standing calmly in place on the right beside Suite 2A in his weathered brown tweed jacket",
                },
                "chars_end": {
                    "richard_sterling": "crossing his arms arrogantly in place on the left beside Suite 2A",
                    "purser_claire": "looking tensely between the two men in place in the center holding her silver manifest tablet",
                    "dr_arthur_vance": "nodding calmly in place on the right",
                },
            },
            {
                "speaker": "dr_arthur_vance",
                "location_id": "loc_suite_2a",
                "scene_key": "S2_SUITE_2A",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 4.5,
                "framing": "Medium three-character 35mm anamorphic cinema lens beside Suite 2A favoring Surgeon Arthur on the right and Purser Claire in the center",
                "movement": "Smooth push-in on Surgeon Arthur and Purser Claire beside Suite 2A",
                "action": "Beside Suite 2A with Investor Richard standing smugly on the left, Surgeon Arthur on the right tucks his boarding pass into his tweed breast pocket with quiet dignity and nods reassuringly to Purser Claire in the center",
                "dialogue": "Don't trouble the crew, Claire. Keep the suite, sir—I only need a quiet seat to rest.",
                "cues": ["soft wool jacket rustle", "calm cabin ambience"],
                "props": {
                    "purser_claire": "silver cabin manifest tablet",
                },
                "chars": {
                    "richard_sterling": "standing on the left beside Suite 2A with arms crossed and mouth closed",
                    "purser_claire": "standing in the center in her navy-blue purser blazer holding her silver manifest tablet with a conflicted look",
                    "dr_arthur_vance": "standing on the right beside Suite 2A in his brown tweed jacket nodding reassuringly to Purser Claire",
                },
                "chars_end": {
                    "richard_sterling": "turning toward Suite 2A on the left with mouth closed",
                    "purser_claire": "stepping aside respectfully in the center of the cabin aisle",
                    "dr_arthur_vance": "turning calmly on the right toward the rear cabin",
                },
            },
            # SCENE 3 (Shots 05-06): Cabin Divider Curtain Apology (Unified loc_cabin_curtain, standing at curtain in both shots)
            {
                "speaker": "purser_claire",
                "location_id": "loc_cabin_curtain",
                "scene_key": "S3_CABIN_CURTAIN",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 4.2,
                "framing": "Medium two-shot 35mm anamorphic cinema lens f/4 deep-focus at the pleated navy-blue cabin divider curtain",
                "movement": "Intimate push-in on Purser Claire and Surgeon Arthur at the cabin divider curtain",
                "action": "Standing at the open pleated navy-blue cabin divider curtain between First Class and Economy, Purser Claire on the left clutches her silver manifest tablet and speaks softly to Surgeon Arthur standing on the right",
                "dialogue": "I am so sorry, Doctor. He sits on the airline board, and management forces us to comply.",
                "cues": ["velvet curtain fabric rustling", "low turbine spooling hum"],
                "props": {
                    "purser_claire": "silver cabin manifest tablet and pleated divider curtain",
                },
                "chars": {
                    "purser_claire": "standing on the left at the pleated navy-blue cabin divider curtain holding her silver manifest tablet looking apologetically at Surgeon Arthur",
                    "dr_arthur_vance": "standing calmly on the right at the cabin divider curtain in his weathered brown tweed jacket",
                },
                "chars_end": {
                    "purser_claire": "looking apologetically at Surgeon Arthur on the left beside the cabin divider curtain",
                    "dr_arthur_vance": "smiling gently on the right at the cabin divider curtain",
                },
            },
            {
                "speaker": "dr_arthur_vance",
                "location_id": "loc_cabin_curtain",
                "scene_key": "S3_CABIN_CURTAIN",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 5.0,
                "framing": "Medium close two-shot 35mm cinema lens at the same pleated navy-blue cabin divider curtain favoring Surgeon Arthur on the right",
                "movement": "Gentle intimate push-in on Surgeon Arthur speaking to Purser Claire at the curtain",
                "action": "Standing in the same doorway beside the pleated navy-blue cabin divider curtain, Surgeon Arthur on the right speaks warmly to Purser Claire on the left with calm humility",
                "dialogue": "It is alright, Claire. A quiet seat in coach is all I need tonight.",
                "cues": ["soft cabin hum", "gentle fabric rustle"],
                "props": {
                    "purser_claire": "silver cabin manifest tablet",
                },
                "chars": {
                    "purser_claire": "standing on the left beside the pleated cabin divider curtain listening with grateful respect and mouth closed",
                    "dr_arthur_vance": "standing on the right beside the pleated cabin divider curtain in his brown tweed jacket speaking with calm warmth",
                },
                "chars_end": {
                    "purser_claire": "nodding gratefully on the left beside the curtain with mouth closed",
                    "dr_arthur_vance": "nodding reassuringly on the right at the curtain before turning down the Economy aisle toward Row 34",
                },
            },
            # SCENE 4 (Shots 07-08): Row 34 Side-by-Side Same-Direction Two-Shot Recognition (Unified loc_economy_row34)
            {
                "speaker": "lucas_grant",
                "location_id": "loc_economy_row34",
                "scene_key": "S4_ECONOMY_ROW34",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 5.5,
                "framing": "Front-3/4 medium two-shot 35mm cinema lens f/4 deep-focus looking from ahead at a single side-by-side Row 34 seat pair (Seat 34A and Seat 34C) where both seats and headrests face forward in the exact same direction",
                "movement": "Subtle push-in on Resident Lucas and Surgeon Arthur seated side-by-side in Row 34",
                "action": "Seated side-by-side in adjacent forward-facing aircraft seats in Row 34 with both cream leather seat backs directly behind their shoulders facing the exact same direction, Resident Lucas in the window seat on the left holding a hardcover medical textbook turns his head right toward Surgeon Arthur seated right next to him in the aisle seat on the right",
                "dialogue": "Doctor Arthur Vance? I studied your thoracic surgery textbook—why are you sitting back here? Good evening, son. A quiet seat in coach is all I need tonight.",
                "dialogue_turns": [
                    {
                        "character_id": "lucas_grant",
                        "line": "Doctor Arthur Vance? I studied your thoracic surgery textbook—why are you sitting back here?",
                    },
                    {
                        "character_id": "dr_arthur_vance",
                        "line": "Good evening, son. A quiet seat in coach is all I need tonight.",
                    },
                ],
                "cues": ["jet engines climbing at altitude", "hardcover book closing"],
                "props": {
                    "lucas_grant": "hardcover medical textbook",
                },
                "chars": {
                    "lucas_grant": "seated side-by-side in the left window seat 34A facing forward in the same direction as the row with the cream leather headrest directly behind his shoulders, turning his head slightly right toward Surgeon Arthur",
                    "dr_arthur_vance": "seated side-by-side right next to him in the adjacent aisle seat 34C facing forward in the exact same direction with the cream leather headrest directly behind his shoulders",
                },
                "chars_end": {
                    "lucas_grant": "seated side-by-side in Seat 34A facing forward while looking toward Surgeon Arthur with earnest admiration",
                    "dr_arthur_vance": "seated side-by-side in Seat 34C facing forward in the same direction nodding calmly",
                },
            },
            {
                "speaker": "dr_arthur_vance",
                "location_id": "loc_economy_row34",
                "scene_key": "S4_ECONOMY_ROW34",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 5.0,
                "framing": "Front-3/4 medium two-shot 35mm cinema lens on Surgeon Arthur and Resident Lucas seated side-by-side in Row 34",
                "movement": "Gentle push-in on Surgeon Arthur seated in Row 34 fastening his metal seatbelt buckle",
                "action": "Seated side-by-side in forward-facing Row 34 beside Resident Lucas on the left, Surgeon Arthur on the right clicks his brushed-steel aircraft seatbelt buckle shut with a crisp snap and smiles warmly toward Lucas",
                "dialogue": "Pride never saved a patient, Lucas. Tonight I am just a tired passenger.",
                "cues": ["crisp metal seatbelt buckle click", "steady cabin hum"],
                "props": {
                    "dr_arthur_vance": "brushed-steel aircraft seatbelt buckle",
                },
                "chars": {
                    "lucas_grant": "seated side-by-side in forward-facing seat 34A on the left listening with respectful admiration and mouth closed",
                    "dr_arthur_vance": "seated side-by-side in forward-facing seat 34C on the right clicking his metal seatbelt buckle shut over his brown tweed jacket",
                },
                "chars_end": {
                    "lucas_grant": "nodding thoughtfully in seat 34A on the left with mouth closed",
                    "dr_arthur_vance": "remaining seated in place at Row 34 smiling warmly toward Lucas",
                },
            },
            # SCENE 5 (Shots 09-10): Cockpit Turbulence Strike & Intercom Emergency Call (Unified loc_flight_deck)
            {
                "speaker": "captain_miller",
                "location_id": "loc_flight_deck",
                "scene_key": "S5_FLIGHT_DECK",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 7.5,
                "framing": "Medium close-up 35mm cinema lens f/4 deep-focus inside the shaking Boeing 777 glass cockpit at 35,000 feet",
                "movement": "Urgent handheld cockpit vibration shot",
                "action": "As violent clear-air turbulence jolts the Boeing 777 flight deck and red radar warnings flash across the glass displays, Captain Miller grips the control yoke with his left hand and flips the overhead metal Fasten Seatbelt toggle switch with his right",
                "dialogue": "Severe wind shear at thirty-five thousand feet—lock down the cabin now!",
                "cues": ["cockpit master caution alarm", "heavy airframe shudder", "metal toggle switch snap"],
                "props": {
                    "captain_miller": "Boeing 777 control yoke and overhead metal seatbelt toggle switch",
                },
                "chars": {
                    "captain_miller": "seated in the shaking Boeing 777 cockpit in his four-stripe white uniform shirt gripping the control yoke and flipping the overhead toggle switch"
                },
                "chars_end": {
                    "captain_miller": "reaching sharply for the black cockpit intercom handset"
                },
            },
            {
                "speaker": "captain_miller",
                "location_id": "loc_flight_deck",
                "scene_key": "S5_FLIGHT_DECK",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 7.3,
                "framing": "Medium close-up 35mm cinema lens on Captain Miller inside the same illuminated Boeing 777 flight deck with the cockpit PA handset",
                "movement": "Fast tense push-in on the captain",
                "action": "Inside the same Boeing 777 glass cockpit, Captain Miller holds the black coiled cockpit intercom handset to his ear while amber avionics gauges glow and presses the transmit trigger",
                "dialogue": "Claire, we have a passenger down in Suite One-A—get me a status report now!",
                "cues": ["cockpit radio static click", "urgent cabin chime"],
                "props": {
                    "captain_miller": "black coiled cockpit PA intercom handset",
                },
                "chars": {
                    "captain_miller": "holding the black coiled cockpit intercom handset tightly to his ear in the illuminated flight deck"
                },
                "chars_end": {
                    "captain_miller": "pressing the cabin PA broadcast button on the overhead panel"
                },
            },
            # SCENE 6 (Shots 11-12): Suite 1A Turbulence Collapse & Pulse Check (Unified loc_turbulence_suite, 3 characters established in F1)
            {
                "speaker": "richard_sterling",
                "location_id": "loc_turbulence_suite",
                "scene_key": "S6_TURBULENCE_COLLAPSE",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 7.0,
                "framing": "Medium-wide three-character 35mm cinema shot f/4 deep-focus beside Suite 1A under flashing amber seatbelt signs",
                "movement": "Kinetic jolt camera push-in toward Suite 1A",
                "action": "As turbulence rocks the Boeing 777 cabin under flashing amber seatbelt signs, the crystal champagne flute tips over on the Suite 1A console and Investor Richard on the left loosens his burgundy silk tie in sudden chest pain while Purser Claire in the center and Resident Lucas on the right steady themselves in the aisle beside him",
                "dialogue": "Wait... the cabin pressure... somebody call the flight crew!",
                "cues": ["crystal champagne glass tipping and clinking", "urgent cabin chime"],
                "props": {
                    "richard_sterling": "overturned crystal champagne flute and loosened burgundy silk tie",
                    "purser_claire": "silver cabin manifest tablet",
                },
                "chars": {
                    "richard_sterling": "leaning back on the left beside warm cream leather Suite 1A loosening his burgundy silk tie as his crystal champagne flute tips over on the console",
                    "purser_claire": "standing in the center aisle beside Suite 1A in her navy purser blazer reaching out to steady Investor Richard",
                    "lucas_grant": "stepping forward on the right of the aisle in his olive-green cardigan looking urgently at Investor Richard",
                },
                "chars_end": {
                    "richard_sterling": "sinking onto one knee beside Suite 1A holding his collar",
                    "purser_claire": "kneeling beside Investor Richard to support his shoulder",
                    "lucas_grant": "kneeling beside Investor Richard reaching for his pocket penlight",
                },
            },
            {
                "speaker": "lucas_grant",
                "location_id": "loc_turbulence_suite",
                "scene_key": "S6_TURBULENCE_COLLAPSE",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 7.5,
                "framing": "Medium three-character 35mm cinema shot beside Suite 1A on the cabin floor",
                "movement": "Urgent clinical push-in on Resident Lucas, Purser Claire, and Investor Richard beside Suite 1A",
                "action": "Beside Suite 1A, while Purser Claire kneels in the center supporting Investor Richard on the left, Resident Lucas kneels on the right checking Richard's wrist pulse and holding his pocket medical penlight",
                "dialogue": "His right lung is losing pressure from the altitude drop—Claire, run back to Row Thirty-Four and get Doctor Vance now!",
                "cues": ["emergency cabin call bell ringing", "strained breathing"],
                "props": {
                    "richard_sterling": "loosened burgundy silk tie",
                    "purser_claire": "silver cabin manifest tablet",
                    "lucas_grant": "pocket medical penlight",
                },
                "chars": {
                    "richard_sterling": "leaning pale on the left against warm cream leather Suite 1A holding his lapel",
                    "purser_claire": "kneeling in the center in her navy purser blazer supporting Investor Richard's shoulder",
                    "lucas_grant": "kneeling on the right in his olive-green cardigan checking Investor Richard's wrist pulse with his pocket penlight",
                },
                "chars_end": {
                    "richard_sterling": "leaning weakly on the left against Suite 1A",
                    "purser_claire": "rising urgently in the center to hurry for the emergency medical kit",
                    "lucas_grant": "supporting Investor Richard beside Suite 1A",
                },
            },
            # SCENE 7 (Shots 13-14): Galley Bulkhead Medical Station (Unified loc_galley_intercom)
            {
                "speaker": "purser_claire",
                "location_id": "loc_galley_intercom",
                "scene_key": "S7_GALLEY_INTERCOM",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 6.2,
                "framing": "Medium close-up 35mm cinema lens f/4 deep-focus at the forward galley bulkhead medical station",
                "movement": "Tense push-in on Purser Claire and the red emergency medical kit at the galley wall",
                "action": "At the walnut-trimmed forward galley bulkhead medical station, Purser Claire snaps open the metal latches to pull down the red airline emergency medical kit while speaking urgently into the cabin intercom handset",
                "dialogue": "Captain, the passenger in Suite One-A just collapsed—I am grabbing the emergency medical kit now!",
                "cues": ["high-priority cabin PA double chime", "metal medical kit latch snapping open"],
                "props": {
                    "purser_claire": "red airline emergency medical kit and galley intercom handset",
                },
                "chars": {
                    "purser_claire": "standing at the forward galley bulkhead wall in her navy purser blazer unlatching the red emergency medical kit"
                },
                "chars_end": {
                    "purser_claire": "clutching the red emergency medical kit against her navy blazer at the galley bulkhead"
                },
            },
            {
                "speaker": "purser_claire",
                "location_id": "loc_galley_intercom",
                "scene_key": "S7_GALLEY_INTERCOM",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 4.6,
                "framing": "Medium shot 35mm cinema lens at the same forward galley bulkhead medical station as Purser Claire lifts the portable oxygen cylinder",
                "movement": "Dynamic push-in as Purser Claire secures the green portable oxygen cylinder",
                "action": "At the same forward galley bulkhead station, Purser Claire holds the red airline emergency medical kit in her left hand, lifts the green portable aviation oxygen cylinder from the bulkhead bracket with her right hand, and turns urgently toward the cabin",
                "dialogue": "Clear the center aisle, please! Emergency oxygen coming through!",
                "cues": ["metal bracket release click", "oxygen cylinder strap clinking"],
                "props": {
                    "purser_claire": "red emergency medical kit and green portable aviation oxygen cylinder",
                },
                "chars": {
                    "purser_claire": "standing at the forward galley bulkhead station carrying the red emergency medical kit and lifting the green portable oxygen cylinder"
                },
                "chars_end": {
                    "purser_claire": "stepping briskly from the forward galley bulkhead toward the cabin aisle with the medical kit and oxygen cylinder"
                },
            },
            # SCENE 8 (Shots 15-16): Plea at Row 34 & Unobstructed Center Aisle Walk (Unified loc_economy_sprint)
            {
                "speaker": "purser_claire",
                "location_id": "loc_economy_sprint",
                "scene_key": "S8_ECONOMY_SPRINT",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 6.0,
                "framing": "Medium two-shot 35mm anamorphic cinema lens f/4 deep-focus in the Economy cabin aisle beside Row 34",
                "movement": "Emotional push-in on Purser Claire and Surgeon Arthur standing in the aisle at Row 34",
                "action": "Standing breathless on the left in the Economy cabin aisle beside Row 34 holding the red emergency medical kit and green oxygen cylinder, Purser Claire pleads urgently with Surgeon Arthur standing on the right in his brown tweed jacket",
                "dialogue": "Doctor Vance, please help us—the passenger in Suite One-A cannot breathe after that drop!",
                "cues": ["breathless gasping", "urgent cabin ambience"],
                "props": {
                    "purser_claire": "red airline emergency medical kit and green portable oxygen cylinder",
                },
                "chars": {
                    "purser_claire": "standing in place on the left in the cabin aisle at Row 34 holding the red emergency medical kit and pleading urgently with Surgeon Arthur",
                    "dr_arthur_vance": "standing in place on the right in the cabin aisle at Row 34 in his brown tweed jacket listening intently",
                },
                "chars_end": {
                    "purser_claire": "standing in place on the left at Row 34 looking urgently at Surgeon Arthur",
                    "dr_arthur_vance": "standing in place on the right at Row 34 nodding with firm surgical resolve",
                },
            },
            {
                "speaker": "dr_arthur_vance",
                "location_id": "loc_economy_sprint",
                "scene_key": "S8_ECONOMY_SPRINT",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 6.0,
                "framing": "Medium two-shot 35mm tracking lens in the same Economy cabin aisle with Surgeon Arthur and Purser Claire",
                "movement": "Smooth backward dolly tracking shot down the clear center cabin aisle ahead of Surgeon Arthur and Purser Claire",
                "action": "Walking briskly forward down the clear unobstructed center cabin aisle alongside Purser Claire on the left carrying the red medical kit, Surgeon Arthur on the right speaks with calm surgical command",
                "dialogue": "I took an oath to save lives, Claire. Prep the high-flow oxygen mask right now!",
                "cues": ["swift determined footsteps", "stethoscope metal clink"],
                "props": {
                    "purser_claire": "red airline emergency medical kit",
                    "dr_arthur_vance": "brass cardiology stethoscope",
                },
                "chars": {
                    "purser_claire": "walking briskly forward on the left along the clear center cabin aisle carrying the red emergency medical kit",
                    "dr_arthur_vance": "walking briskly forward on the right along the clear center cabin aisle in his brown tweed jacket",
                },
                "chars_end": {
                    "purser_claire": "continuing straight along the clear center cabin aisle on the left",
                    "dr_arthur_vance": "continuing straight along the clear center cabin aisle on the right with focused determination",
                },
            },
            # SCENE 9 (Shots 17-18): 3-Character Triage Auscultation & Pulse Oximeter Check (Unified loc_triage_floor)
            {
                "speaker": "dr_arthur_vance",
                "location_id": "loc_triage_floor",
                "scene_key": "S9_TRIAGE_FLOOR",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 6.15,
                "framing": "Medium-wide three-character 35mm cinema shot f/4 deep-focus on the cabin floor beside Suite 1A",
                "movement": "Tight clinical push-in on Surgeon Arthur, Resident Lucas, and Investor Richard",
                "action": "Kneeling on the left beside Suite 1A, Surgeon Arthur presses the brass chest-piece of his stethoscope against Investor Richard's pinstripe vest in the center while Resident Lucas on the right checks a compact cordless fingertip pulse oximeter on Richard's hand",
                "dialogue": "Listen to me carefully, Lucas. The sudden cabin pressure change trapped air inside his right chest wall.",
                "cues": ["stethoscope chest piece tap", "hiss of aviation oxygen mask", "steady oxygen flow"],
                "props": {
                    "dr_arthur_vance": "brass cardiology stethoscope",
                    "lucas_grant": "compact cordless fingertip pulse oximeter",
                    "richard_sterling": "loosened pinstripe suit collar",
                },
                "chars": {
                    "dr_arthur_vance": "kneeling on the left in his brown tweed jacket pressing his brass stethoscope to the patient's chest beside Suite 1A",
                    "lucas_grant": "kneeling on the right in his olive-green cardigan steadying the patient's shoulder and checking a compact cordless fingertip pulse oximeter",
                    "richard_sterling": "reclining in the center against the base of Suite 1A in his charcoal pinstripe suit",
                },
                "chars_end": {
                    "dr_arthur_vance": "listening intently through his brass stethoscope on the left",
                    "lucas_grant": "monitoring the patient's pulse oximeter on the right",
                    "richard_sterling": "reclined in the center against the base of Suite 1A",
                },
            },
            {
                "speaker": "lucas_grant",
                "location_id": "loc_triage_floor",
                "scene_key": "S9_TRIAGE_FLOOR",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 5.8,
                "framing": "Medium three-character 35mm cinema shot on the Boeing 777 cabin aisle floor beside Suite 1A",
                "movement": "Tense clinical push-in on Resident Lucas, Surgeon Arthur, and Investor Richard on the cabin floor",
                "action": "Kneeling on the Boeing 777 cabin floor beside Suite 1A, Resident Lucas on the right in his olive-green cardigan checks the compact cordless pulse oximeter on Investor Richard's index finger while Investor Richard reclines in the center in his charcoal pinstripe suit and Surgeon Arthur on the left presses his brass stethoscope to Richard's vest",
                "dialogue": "His pulse is fading and oxygen is below eighty, Doctor—we only have ten seconds!",
                "cues": ["pulse oximeter rapid warning beep", "urgent breathing"],
                "props": {
                    "dr_arthur_vance": "brass cardiology stethoscope",
                    "lucas_grant": "compact cordless fingertip pulse oximeter",
                    "richard_sterling": "charcoal three-piece pinstripe suit",
                },
                "chars": {
                    "dr_arthur_vance": "kneeling in place on the left in his brown tweed jacket pressing his brass stethoscope against Investor Richard's pinstripe suit vest",
                    "lucas_grant": "kneeling in place on the right in his olive-green cardigan checking the cordless pulse oximeter on Investor Richard's finger",
                    "richard_sterling": "reclining in the center against the base of Suite 1A fully dressed in his charcoal three-piece pinstripe suit and burgundy tie",
                },
                "chars_end": {
                    "dr_arthur_vance": "listening intently with his brass stethoscope on the left",
                    "lucas_grant": "steadying Investor Richard's shoulder on the right",
                    "richard_sterling": "reclining in the center in his charcoal pinstripe suit beside Suite 1A",
                },
            },
            # SCENE 10 (Shots 19-20): 3-Character Chest-Seal Stabilization & Lung Expansion Relief (Unified loc_surgical_floor)
            {
                "speaker": "dr_arthur_vance",
                "location_id": "loc_surgical_floor",
                "scene_key": "S10_SURGICAL_DECOMPRESSION",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 5.4,
                "framing": "Medium three-character 35mm cinema lens f/4 deep-focus on Surgeon Arthur, Investor Richard, and Resident Lucas on the Boeing 777 cabin floor beside Suite 1A",
                "movement": "Intense slow push-in on Surgeon Arthur's focused face and steady hands holding his brass stethoscope",
                "action": "Kneeling in the warm amber-lit Boeing 777 cabin aisle beside Suite 1A while Resident Lucas on the right holds Investor Richard's shoulders steady in the center, Surgeon Arthur on the left presses the sterile chest decompression valve and holds his brass cardiology stethoscope chest-piece steady with calm surgical command",
                "dialogue": "Hold his shoulders steady against the turbulence—releasing the trapped chest pressure now!",
                "cues": ["soft clinical seal click", "sharp hiss of escaping air"],
                "props": {
                    "dr_arthur_vance": "brass cardiology stethoscope",
                    "lucas_grant": "compact cordless fingertip pulse oximeter",
                    "richard_sterling": "charcoal three-piece pinstripe suit",
                },
                "chars": {
                    "dr_arthur_vance": "kneeling on the left in the Boeing 777 cabin aisle holding his brass stethoscope chest-piece with rock-steady surgical precision",
                    "richard_sterling": "reclining in the center against the base of Suite 1A in his charcoal pinstripe suit",
                    "lucas_grant": "kneeling on the right in his olive-green cardigan holding Investor Richard's shoulders steady",
                },
                "chars_end": {
                    "dr_arthur_vance": "holding his brass stethoscope steady on the left as the trapped pressure vents",
                    "richard_sterling": "drawing a deep breath in the center beside Suite 1A",
                    "lucas_grant": "watching the pulse oximeter in relief on the right",
                },
            },
            {
                "speaker": "lucas_grant",
                "location_id": "loc_surgical_floor",
                "scene_key": "S10_SURGICAL_DECOMPRESSION",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 6.2,
                "framing": "Medium three-character 35mm cinema shot on the Boeing 777 cabin aisle floor beside Suite 1A",
                "movement": "Slow dramatic pullback as Investor Richard breathes deeply",
                "action": "On the Boeing 777 cabin floor beside Suite 1A, Surgeon Arthur on the left listens to Investor Richard's restored lung sounds with his brass stethoscope over Richard's pinstripe suit vest in the center while Resident Lucas on the right in his olive-green cardigan smiles in relief",
                "dialogue": "His right lung is expanding again and oxygen is past ninety-seven percent—you saved him, Doctor!",
                "cues": ["deep relieved inhalation", "steady normal heart monitor beep"],
                "props": {
                    "dr_arthur_vance": "brass cardiology stethoscope",
                    "lucas_grant": "compact cordless fingertip pulse oximeter",
                    "richard_sterling": "charcoal three-piece pinstripe suit",
                },
                "chars": {
                    "dr_arthur_vance": "kneeling on the left in his brown tweed jacket listening to the restored lung sounds with his brass stethoscope",
                    "richard_sterling": "reclining in the center beside Suite 1A fully dressed in his charcoal pinstripe suit breathing calmly and deeply",
                    "lucas_grant": "kneeling on the right in his olive-green merino wool cardigan smiling in profound relief with his hand on Investor Richard's shoulder",
                },
                "chars_end": {
                    "dr_arthur_vance": "listening calmly on the left with his brass stethoscope",
                    "richard_sterling": "opening his eyes in quiet gratitude in the center",
                    "lucas_grant": "patting Investor Richard's shoulder reassuringly on the right",
                },
            },
            # SCENE 11 (Shots 21-22): 3-Character Captain Handshake & Reply (Unified loc_stabilized_cabin)
            {
                "speaker": "captain_miller",
                "location_id": "loc_stabilized_cabin",
                "scene_key": "S11_STABILIZED_CABIN",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 5.8,
                "framing": "Medium-wide three-character 35mm cinema shot f/4 deep-focus in the calm Boeing 777 cabin aisle",
                "movement": "Warm respectful dolly push-in on Captain Miller, Purser Claire, and Surgeon Arthur",
                "action": "Standing in the calm Boeing 777 cabin aisle in his four-stripe white uniform shirt, Captain Miller on the left shakes Surgeon Arthur's right hand firmly while Purser Claire stands in the center holding her silver manifest tablet with proud respect",
                "dialogue": "Doctor Vance, MedLink said fewer than ten surgeons alive could make that save at altitude.",
                "cues": ["warm cabin cruise hum", "firm handshake clasp"],
                "props": {
                    "captain_miller": "gold pilot wings badge",
                    "purser_claire": "silver cabin manifest tablet",
                },
                "chars": {
                    "captain_miller": "standing in place on the left in his four-stripe white captain uniform shirt shaking Surgeon Arthur's right hand firmly",
                    "purser_claire": "standing in place between them in her navy purser blazer holding her silver manifest tablet with warm admiration",
                    "dr_arthur_vance": "standing in place on the right in his weathered brown tweed jacket shaking the Captain's hand",
                },
                "chars_end": {
                    "captain_miller": "nodding with deep respect in place on the left",
                    "purser_claire": "smiling respectfully in place in the center aisle",
                    "dr_arthur_vance": "nodding humbly in place on the right",
                },
            },
            {
                "speaker": "dr_arthur_vance",
                "location_id": "loc_stabilized_cabin",
                "scene_key": "S11_STABILIZED_CABIN",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 5.5,
                "framing": "Medium three-character 35mm anamorphic cinema lens in the same calm Boeing 777 cabin aisle favoring Surgeon Arthur and Captain Miller",
                "movement": "Slow emotional push-in on Surgeon Arthur and Captain Miller",
                "action": "Standing on the right in the calm walnut-paneled cabin aisle beside Purser Claire in the center and Captain Miller on the left, Surgeon Arthur speaks warmly to the Captain with quiet humility",
                "dialogue": "Every passenger breathes the same air up here, Captain—in First Class or coach.",
                "cues": ["warm cabin ambience", "soft suit fabric rustle"],
                "props": {
                    "captain_miller": "four-stripe captain uniform",
                    "purser_claire": "silver cabin manifest tablet",
                },
                "chars": {
                    "captain_miller": "standing in place on the left in his four-stripe white uniform shirt listening with deep respect",
                    "purser_claire": "standing in place in the center in her navy purser blazer smiling warmly with mouth closed",
                    "dr_arthur_vance": "standing in place on the right in his weathered brown tweed jacket speaking with calm warmth",
                },
                "chars_end": {
                    "captain_miller": "nodding respectfully in place on the left",
                    "purser_claire": "nodding respectfully in place in the center",
                    "dr_arthur_vance": "looking calmly at the Captain in place on the right",
                },
            },
            # SCENE 12 (Shots 23-24): Landing Two-Shot Remorse & Final Moral Payoff (Unified loc_arrival_bridge)
            {
                "speaker": "richard_sterling",
                "location_id": "loc_arrival_bridge",
                "scene_key": "S12_ARRIVAL_BRIDGE",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "duration": 7.9,
                "framing": "Medium two-shot 35mm anamorphic cinema lens f/4 deep-focus beside Suite 1A after landing",
                "movement": "Slow emotional push-in on Investor Richard and Surgeon Arthur",
                "action": "Standing humbled on the left beside Suite 1A in his unbuttoned pinstripe suit, Investor Richard bows his head deeply in remorse to Surgeon Arthur standing on the right",
                "dialogue": "Doctor Vance, I judged you by a worn jacket and collapsed in a twenty-thousand-dollar seat. Please forgive me. Think nothing of it, Mr. Sterling—you are alive and breathing, and that is all that matters.",
                "dialogue_turns": [
                    {
                        "character_id": "richard_sterling",
                        "line": "Doctor Vance, I judged you by a worn jacket and collapsed in a twenty-thousand-dollar seat. Please forgive me.",
                    },
                    {
                        "character_id": "dr_arthur_vance",
                        "line": "Think nothing of it, Mr. Sterling—you are alive and breathing, and that is all that matters.",
                    },
                ],
                "cues": ["warm cabin arrival chime", "quiet emotional breath"],
                "props": {
                    "richard_sterling": "unbuttoned charcoal pinstripe suit collar",
                },
                "chars": {
                    "richard_sterling": "standing on the left beside Suite 1A in his unbuttoned charcoal pinstripe suit bowing his head in tearful remorse",
                    "dr_arthur_vance": "standing calmly on the right in his weathered brown tweed jacket",
                },
                "chars_end": {
                    "richard_sterling": "looking up humbly on the left at Surgeon Arthur",
                    "dr_arthur_vance": "looking at Investor Richard with quiet forgiveness on the right",
                },
            },
            {
                "speaker": "dr_arthur_vance",
                "location_id": "loc_arrival_bridge",
                "scene_key": "S12_ARRIVAL_BRIDGE",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "duration": 6.5,
                "framing": "Medium two-shot 35mm anamorphic cinema lens beside Suite 1A in the golden arrival cabin light",
                "movement": "Slow iconic cinema push-in to final frame",
                "action": "Standing on the right in the warm golden-lit walnut-paneled cabin aisle in his weathered brown tweed jacket, Surgeon Arthur looks at Investor Richard on the left and speaks with timeless calm",
                "dialogue": "Take care of yourself, Mr. Sterling—a ticket only shows what you paid, never your worth.",
                "cues": ["warm golden terminal breeze", "resonant cinematic cello chord"],
                "props": {
                    "richard_sterling": "unbuttoned charcoal pinstripe suit collar",
                },
                "chars": {
                    "richard_sterling": "standing humbled in place on the left in the warm walnut-paneled cabin aisle bowing his head in gratitude",
                    "dr_arthur_vance": "standing calmly in place on the right in the walnut-paneled cabin aisle in his weathered brown tweed jacket",
                },
                "chars_end": {
                    "richard_sterling": "watching in place on the left with lasting respect",
                    "dr_arthur_vance": "nodding with quiet dignity in place on the right in the golden cabin light",
                },
            },
        ]
        return surgeon_24_shots[:shot_count]


    if scenario_key == "desert_island_survival":
        island_24_shots = [
            # SCENE 1 (Shots 01-02): Coral Beach & Shipwreck Driftwood Wrack Line (Day 1, 08:00 AM) — Captain Cole <-> Navigator Elena
            {
                "speaker": "captain_cole",
                "location_id": "loc_shipwreck_shore",
                "scene_key": "S1_SHIPWRECK_SHORE",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens on the sunlit South Pacific coral beach with a weathered wooden cargo crate, coiled hemp rope, and folded olive canvas tarp resting on the sand between them",
                "movement": "Gentle steady tripod pan right across the high-tide driftwood wrack line",
                "action": "On the sunlit white-sand South Pacific beach beside a weathered wooden cargo crate resting on the sand between them, Captain Cole kneels on the left in his weathered khaki canvas sea jacket resting both hands on a coiled hemp rope atop the left side of the wooden crate while Navigator Elena crouches on the right bracing a folded olive canvas tarp on the right side of the same wooden crate",
                "dialogue": "Our cargo ship sank at dawn—drag every crate above the tide line! Copy that, Captain, I have the medical kit!",
                "dialogue_turns": [
                    {
                        "character_id": "captain_cole",
                        "line": "Our cargo ship sank at dawn—never rest beneath coconut palms, drag every crate above the tide line!",
                    },
                    {
                        "character_id": "navigator_elena",
                        "line": "Copy that, Captain! I have the brass compass and emergency tarp secured!",
                    },
                ],
                "cues": ["crashing Pacific ocean surf", "creaking driftwood timber"],
                "chars": {
                    "captain_cole": "kneeling on the left of the sunlit white-sand South Pacific beach with both hands resting on the coiled hemp rope atop the weathered wooden cargo crate between them",
                    "navigator_elena": "crouching on the right beside the same weathered wooden cargo crate bracing the folded olive canvas tarp and strap on the crate lid",
                },
                "chars_end": {
                    "captain_cole": "kneeling on the left steadying the coiled hemp rope on the wooden cargo crate lid",
                    "navigator_elena": "crouching on the right with hands resting on the folded olive canvas tarp atop the wooden cargo crate, looking toward Captain Cole",
                },
            },
            {
                "speaker": "navigator_elena",
                "location_id": "loc_shipwreck_shore",
                "scene_key": "S1_SHIPWRECK_SHORE",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Captain Cole on the left, Navigator Elena on the right, and the wooden cargo crate with coiled hemp rope and folded olive canvas tarp in crisp focus",
                "movement": "Subtle 15 percent push-in along the same camera axis keeping both characters and the wooden cargo crate in frame",
                "action": "In the same sunlit beach two-shot with the weathered wooden cargo crate between them, Captain Cole kneels on the left resting his hands on the coiled hemp rope while Navigator Elena crouches on the right in her olive-drab linen expedition shirt tightening the canvas tarp strap across the wooden crate lid",
                "dialogue": "A falling coconut hits with a ton of force. Let's haul this canvas tarp into the banyan shade now.",
                "cues": ["canvas tarp rustling in sea breeze", "waves lapping on coral sand"],
                "chars": {
                    "captain_cole": "kneeling on the left with both hands resting on the coiled hemp rope atop the weathered wooden cargo crate, watching Navigator Elena intently",
                    "navigator_elena": "crouching on the right in sharp 50mm f/4 focus tightening the strap over the folded olive canvas tarp on the same wooden cargo crate",
                },
                "chars_end": {
                    "captain_cole": "kneeling on the left gripping the left handle of the wooden cargo crate to haul it inland",
                    "navigator_elena": "crouching on the right gripping the right handle of the wooden cargo crate before heading toward the banyan shade",
                },
            },
            # SCENE 2 (Shots 03-04): Coastal Banyan Canopy Shade & Triage Camp (Day 1, 10:30 AM) — Medic Jonah <-> Deckhand Lucas
            {
                "speaker": "medic_jonah",
                "location_id": "loc_banyan_shade",
                "scene_key": "S2_BANYAN_CAMP",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens under dappled coastal banyan shade with two weathered wooden cargo crates and a folded canvas tarp resting between them",
                "movement": "Slow steady cinema push-in across the shaded banyan camp",
                "action": "In the cool dappled shade beneath the massive coastal banyan tree beside two weathered wooden cargo crates resting side by side on the roots, Medic Jonah kneels on the left in his sand-beige canvas bush jacket resting both hands on the folded olive canvas tarp atop the left wooden crate while Deckhand Lucas crouches on the right bracing his hands on the right wooden crate lid",
                "dialogue": "This tropical sun drains two liters of water an hour. Stay under this green banyan canopy until late afternoon.",
                "cues": ["rustling banyan leaves in trade wind", "distant ocean breakers"],
                "chars": {
                    "medic_jonah": "kneeling on the left in the dappled shade beneath the massive coastal banyan tree resting both hands on the folded olive canvas tarp atop the left wooden cargo crate",
                    "lookout_lucas": "crouching on the right beside the right wooden cargo crate under the banyan canopy with both hands resting on the crate lid",
                },
                "chars_end": {
                    "medic_jonah": "kneeling steady on the left with hands resting on the folded canvas tarp atop the left wooden crate",
                    "lookout_lucas": "nodding on the right with hands braced on the right wooden crate lid",
                },
            },
            {
                "speaker": "lookout_lucas",
                "location_id": "loc_banyan_shade",
                "scene_key": "S2_BANYAN_CAMP",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Medic Jonah on the left, Deckhand Lucas on the right, and both weathered wooden cargo crates in crisp focus",
                "movement": "Subtle 15 percent push-in across the shaded banyan camp keeping both characters and the two wooden crates locked in frame",
                "action": "In the same dappled banyan shade two-shot beside the two wooden cargo crates, Medic Jonah kneels on the left steadying the folded canvas tarp on the left crate while Deckhand Lucas crouches on the right in his rust-brown linen shirt resting his forearms on the right wooden crate lid and speaking calmly",
                "dialogue": "We keep the canvas tarp stretched overhead and pace our work in the cool shade to save every drop of water.",
                "cues": ["linen cloth rustle", "tropical bird call in canopy"],
                "chars": {
                    "medic_jonah": "kneeling on the left under the banyan shade with hands resting on the folded olive canvas tarp atop the left wooden crate",
                    "lookout_lucas": "crouching on the right in crisp 50mm f/4 focus with forearms braced on the right wooden crate lid speaking to Medic Jonah",
                },
                "chars_end": {
                    "medic_jonah": "kneeling on the left beside the left wooden crate preparing to check the solar basin site",
                    "lookout_lucas": "bracing the right wooden crate lid in the cool banyan shade before looking toward the inland ravine",
                },
            },
            # SCENE 3 (Shots 05-06): Inland Volcanic Basalt Ravine & Green Bamboo Grove (Day 1, 03:30 PM) — Navigator Elena <-> Engineer Marcus
            {
                "speaker": "navigator_elena",
                "location_id": "loc_bamboo_ravine",
                "scene_key": "S3_BAMBOO_SPRING",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens in the inland volcanic basalt ravine with a horizontal split-bamboo water spout wedged between mossy boulders dripping into a salvaged tin catch can on the flat stone ledge between them",
                "movement": "Locked steady tripod two-shot keeping the horizontal bamboo water spout and tin catch can centered in frame",
                "action": "Beside dark mossy volcanic basalt boulders in the sunlit inland ravine where a green split-bamboo water spout is wedged horizontally between two rocks dripping spring water into a salvaged tin catch can on the stone ledge, Navigator Elena kneels on the left in her olive-drab shirt resting both hands on the hemp-lashed bamboo spout brace while Engineer Marcus kneels on the right steadying the salvaged tin catch can",
                "dialogue": "Skip the brackish beach puddles and follow the honeybees up this ravine. Good call, Elena—fresh water is trickling right here.",
                "dialogue_turns": [
                    {
                        "character_id": "navigator_elena",
                        "line": "Skip the brackish beach puddles and follow the honeybees up this basalt ravine.",
                    },
                    {
                        "character_id": "engineer_marcus",
                        "line": "Good call, Elena—fresh spring water is trickling right through this bamboo spout.",
                    },
                ],
                "cues": ["bamboo spout dripping water", "water trickling over basalt stone"],
                "chars": {
                    "navigator_elena": "kneeling on the left beside mossy volcanic basalt boulders with both hands resting on the hemp-lashed rock brace holding the horizontal green split-bamboo water spout",
                    "engineer_marcus": "kneeling on the right in his charcoal work vest with both hands steadying the salvaged tin catch can on the flat stone ledge beneath the dripping horizontal bamboo spout",
                },
                "chars_end": {
                    "navigator_elena": "steadying the hemp-lashed horizontal bamboo spout on the left",
                    "engineer_marcus": "holding the salvaged tin catch can steady under the dripping bamboo spout on the right",
                },
            },
            {
                "speaker": "engineer_marcus",
                "location_id": "loc_bamboo_ravine",
                "scene_key": "S3_BAMBOO_SPRING",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Navigator Elena on the left, Engineer Marcus on the right, the horizontal green bamboo water spout, and the salvaged tin catch can in crisp focus",
                "movement": "Subtle 15 percent push-in along the same camera axis keeping the horizontal bamboo spout and tin catch can locked in frame",
                "action": "In the same mossy basalt ravine two-shot, Navigator Elena kneels on the left bracing the hemp lashing on the horizontal green bamboo water spout while Engineer Marcus kneels on the right in his charcoal-grey work vest gripping the salvaged tin catch can on the stone ledge and speaking with focused grit",
                "dialogue": "Lash this bent bamboo tip over the tin—pure water drips clean by dawn.",
                "cues": ["hemp cord tightening on bamboo", "clear water drops into tin can"],
                "chars": {
                    "navigator_elena": "kneeling on the left with hands resting on the hemp-lashed horizontal green bamboo water spout",
                    "engineer_marcus": "kneeling on the right in sharp 50mm f/4 focus gripping the salvaged tin catch can on the stone ledge beneath the horizontal bamboo spout",
                },
                "chars_end": {
                    "navigator_elena": "bracing the horizontal bamboo spout on the left before turning toward the ridge trail",
                    "engineer_marcus": "watching clear water drops gather in the tin catch can on the stone ledge",
                },
            },
            # SCENE 4 (Shots 07-08): Sunlit Coastal Clearing & Sand Solar Still Pit (Day 2, 11:00 AM) — Medic Jonah <-> Captain Cole
            {
                "speaker": "medic_jonah",
                "location_id": "loc_solar_pit",
                "scene_key": "S4_SOLAR_STILL",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens beside the circular sand solar basin lined with green palm fronds, a centered tin catch cup, and a clear condensation sheet weighted by a smooth volcanic stone",
                "movement": "Slow steady tripod tracking shot keeping the entire circular sand solar basin centered between them",
                "action": "Beside the three-foot circular sand solar basin lined with green palm fronds and a centered tin cup covered by a clear condensation sheet in the sunlit coastal clearing, Medic Jonah kneels on the left in his sand-beige bush jacket pressing damp sand over the left rim of the clear sheet while Captain Cole crouches on the right pressing damp sand over the right rim beside the center volcanic stone",
                "dialogue": "We shape this three-foot solar basin in damp sand, pack crushed green fronds inside, and set the tin cup right in the middle.",
                "cues": ["damp sand shifting", "crushed palm fronds rustling"],
                "chars": {
                    "medic_jonah": "kneeling on the left at the rim of the circular sand solar basin in his sand-beige bush jacket pressing damp sand over the left edge of the clear condensation sheet",
                    "captain_cole": "crouching on the right in his khaki sea jacket pressing damp sand over the right edge of the clear condensation sheet weighted by a smooth volcanic stone over the tin cup",
                },
                "chars_end": {
                    "medic_jonah": "resting both hands on the left sand berm rim of the circular solar basin",
                    "captain_cole": "resting his hands on the right sand berm rim beside the taut clear condensation sheet",
                },
            },
            {
                "speaker": "captain_cole",
                "location_id": "loc_solar_pit",
                "scene_key": "S4_SOLAR_STILL",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Medic Jonah on the left, Captain Cole on the right, and the circular sand solar basin with clear sheet, green palm fronds, tin cup, and volcanic stone in crisp focus",
                "movement": "Subtle 15 percent push-in along the same camera axis keeping the circular sand solar basin and both characters locked in frame",
                "action": "In the same sunlit coastal clearing two-shot beside the circular sand solar basin, Medic Jonah kneels on the left bracing the left sand berm rim while Captain Cole crouches on the right in his khaki canvas sea jacket steadying the smooth dark volcanic stone at the center of the taut clear condensation sheet",
                "dialogue": "Center a smooth stone on the tarp so condensation drips straight into our tin.",
                "cues": ["taut tarp stretching", "sand banking around stones"],
                "chars": {
                    "medic_jonah": "kneeling on the left with both hands resting on the left sand berm rim of the circular solar basin",
                    "captain_cole": "crouching on the right in crisp 50mm f/4 focus steadying the smooth volcanic stone at the center of the taut clear condensation sheet over the tin cup",
                },
                "chars_end": {
                    "medic_jonah": "bracing the left sand berm rim before preparing to head toward the camp hearth",
                    "captain_cole": "nodding firmly beside the solar basin before turning toward the ridge trail",
                },
            },
            # SCENE 5 (Shots 09-10): Elevated Ridge Driftwood A-Frame Shelter (Day 3, 02:00 PM) — Navigator Elena <-> Deckhand Lucas
            {
                "speaker": "navigator_elena",
                "location_id": "loc_aframe_ridge",
                "scene_key": "S5_AFRAME_SHELTER",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens beside the driftwood A-frame shelter with a raised bamboo slat platform and layered green palm-frond thatch resting on the roof ribs",
                "movement": "Smooth steady tracking shot along the raised bamboo bed frame and palm-frond roof",
                "action": "Beside the lashed driftwood A-frame shelter with its raised bamboo slat platform and layered green palm-frond roof ribs on the dry elevated ridge, Navigator Elena stands on the left in her olive-drab shirt tightening hemp rope around the front ridgepole crossbeam while Deckhand Lucas stands on the right pressing layered green palm fronds onto the angled wooden roof beam",
                "dialogue": "Never sleep on damp sand where nocturnal crabs crawl. Lash this bamboo platform eighteen inches off the ground.",
                "cues": ["hemp rope tightening on driftwood", "bamboo poles clacking"],
                "chars": {
                    "navigator_elena": "standing on the left beside the driftwood A-frame shelter in her olive-drab expedition shirt with both hands tightening hemp rope on the raised bamboo crossbeam",
                    "lookout_lucas": "standing on the right in his rust-brown linen shirt with both hands pressing overlapping green coconut palm fronds onto the angled wooden roof ribs",
                },
                "chars_end": {
                    "navigator_elena": "bracing the hemp-lashed bamboo crossbeam on the left",
                    "lookout_lucas": "holding the layered green palm fronds firmly on the roof ribs on the right",
                },
            },
            {
                "speaker": "lookout_lucas",
                "location_id": "loc_aframe_ridge",
                "scene_key": "S5_AFRAME_SHELTER",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Navigator Elena on the left, Deckhand Lucas on the right, and the driftwood A-frame shelter with bamboo platform and palm-frond roof in crisp focus",
                "movement": "Subtle 15 percent push-in along the same camera axis keeping both characters and the A-frame shelter locked in frame",
                "action": "In the same elevated ridge two-shot beside the driftwood A-frame shelter, Navigator Elena stands on the left steadying the hemp-lashed bamboo crossbeam while Deckhand Lucas stands on the right in his rust-brown linen shirt securing the overlapping green palm fronds onto the wooden roof ribs",
                "dialogue": "Layer these broad palm fronds from the bottom up like shingles so monsoon rain sheds right off our roof.",
                "cues": ["heavy palm fronds rustling", "coastal trade wind"],
                "chars": {
                    "navigator_elena": "standing on the left with hands bracing the hemp-lashed driftwood A-frame crossbeam",
                    "lookout_lucas": "standing on the right in sharp 50mm f/4 focus pressing the green palm-frond roof shingles onto the wooden ribs",
                },
                "chars_end": {
                    "navigator_elena": "bracing the A-frame ridgepole before turning toward the water filter station",
                    "lookout_lucas": "locking the green palm-frond thatch into place before looking toward the tidal lagoon",
                },
            },
            # SCENE 6 (Shots 11-12): Dry Driftwood Hearth & Bow-Drill Fire Pit (Day 4, 04:30 PM Golden Hour) — Engineer Marcus <-> Medic Jonah
            {
                "speaker": "engineer_marcus",
                "location_id": "loc_fire_hearth",
                "scene_key": "S6_BOW_DRILL_FIRE",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens at the volcanic stone hearth in golden-hour light with a cedar fireboard, wooden bow-drill, and smoking coconut-husk tinder bundle resting inside the stone ring",
                "movement": "Slow steady cinema push-in as white friction smoke rises from the stone hearth ring",
                "action": "Kneeling beside the volcanic stone hearth ring in warm golden-hour sunlight where a cedar fireboard, wooden bow-drill, and smoking dry coconut-husk tinder bundle rest inside the stones, Engineer Marcus kneels on the left bracing the cedar fireboard and bow-drill on the ground while Medic Jonah crouches on the right cupping his hands around the glowing coconut-husk tinder bundle inside the hearth",
                "dialogue": "Carve a V-notch in dry hibiscus wood and saw the bow-drill steady. Keep spinning, Marcus—a glowing ember is forming!",
                "dialogue_turns": [
                    {
                        "character_id": "engineer_marcus",
                        "line": "Carve a V-notch in dry hibiscus wood and brace the fireboard steady on the stone.",
                    },
                    {
                        "character_id": "medic_jonah",
                        "line": "Look there, Marcus—a glowing ember is catching right inside the coconut husk!",
                    },
                ],
                "cues": ["rhythmic wooden bow-drill friction", "crackling dry kindling"],
                "chars": {
                    "engineer_marcus": "kneeling on the left at the volcanic stone hearth with both hands bracing the wooden bow-drill and cedar fireboard on the ground",
                    "medic_jonah": "crouching on the right in his sand-beige bush jacket with both hands cupping the smoking brown coconut-husk tinder bundle inside the stone hearth ring",
                },
                "chars_end": {
                    "engineer_marcus": "holding the cedar fireboard and bow-drill steady on the left of the stone hearth",
                    "medic_jonah": "cupping the glowing coconut-husk tinder bundle inside the stone hearth on the right",
                },
            },
            {
                "speaker": "medic_jonah",
                "location_id": "loc_fire_hearth",
                "scene_key": "S6_BOW_DRILL_FIRE",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Engineer Marcus on the left, Medic Jonah on the right, and the volcanic stone hearth ring with fireboard and glowing tinder bundle in crisp focus",
                "movement": "Subtle 15 percent push-in along the same camera axis as warm golden-hour flame illuminates both faces",
                "action": "In the same golden-hour stone hearth two-shot, Engineer Marcus kneels on the left steadying the cedar fireboard and bow-drill while Medic Jonah crouches on the right in his sand-beige bush jacket sheltering the glowing coconut-husk tinder bundle inside the basalt stone ring as warm orange flame catches",
                "dialogue": "Fold that black ember inside dry coconut husk fiber and blow gently until bright orange flame catches.",
                "cues": ["soft breath fanning ember", "crisp campfire flame ignition"],
                "chars": {
                    "engineer_marcus": "kneeling on the left beside the volcanic stone hearth with hands resting on the cedar fireboard and bow-drill",
                    "medic_jonah": "crouching on the right in crisp 50mm f/4 focus cupping the glowing coconut-husk tinder inside the stone hearth ring as orange flame lights his face",
                },
                "chars_end": {
                    "engineer_marcus": "banking basalt stones around the hearth on the left before heading toward the coral lagoon",
                    "medic_jonah": "steadying the heated volcanic stones on the right for the water filter station",
                },
            },
            # SCENE 7 (Shots 13-14): Hollowed Bamboo Charcoal Filter & Stone-Boiling Hearth (Day 5, 09:30 AM) — Captain Cole <-> Navigator Elena
            {
                "speaker": "captain_cole",
                "location_id": "loc_water_filter",
                "scene_key": "S7_CHARCOAL_FILTER",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens at the lashed three-pole bamboo water filter tripod suspended over a steaming tin boiling pot on glowing hearth stones",
                "movement": "Slow steady tracking shot keeping the bamboo filter tripod and steaming tin pot centered between them",
                "action": "Beside the lashed three-pole bamboo charcoal filter tripod suspended directly over a steaming tin boiling pot on hearth stones in morning sunlight, Captain Cole kneels on the left in his khaki sea jacket steadying the upper bamboo charcoal filter column while Navigator Elena kneels on the right bracing wooden tongs against the rim of the steaming tin boiling pot",
                "dialogue": "Clear stream water still needs purifying. Filter it through crushed charcoal, fine sand, and clean river gravel first.",
                "cues": ["water pouring through gravel filter", "steady clean water dripping"],
                "chars": {
                    "captain_cole": "kneeling on the left beside the lashed bamboo tripod in his khaki canvas sea jacket with both hands steadying the hollowed bamboo charcoal filter column",
                    "navigator_elena": "kneeling on the right in her olive-drab shirt with both hands bracing green wooden tongs against the rim of the steaming tin water pot on the hearth stones",
                },
                "chars_end": {
                    "captain_cole": "holding the bamboo charcoal filter column steady on the left",
                    "navigator_elena": "bracing the wooden tongs on the rim of the steaming tin pot on the right",
                },
            },
            {
                "speaker": "navigator_elena",
                "location_id": "loc_water_filter",
                "scene_key": "S7_CHARCOAL_FILTER",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Captain Cole on the left, Navigator Elena on the right, the bamboo filter tripod, and the steaming tin pot in crisp focus",
                "movement": "Subtle 15 percent push-in along the same camera axis through rising white steam keeping the bamboo tripod and tin pot locked in frame",
                "action": "In the same morning water-filter two-shot, Captain Cole kneels on the left steadying the bamboo charcoal filter tripod while Navigator Elena kneels on the right in her olive-drab shirt resting the wooden tongs on the rim of the steaming tin boiling pot as white vapor rises",
                "dialogue": "Drop fire-heated volcanic basalt stones into the tin pot until a rolling boil purifies every drop of water.",
                "cues": ["hot basalt stone sizzling in water", "bubbling boiling water"],
                "chars": {
                    "captain_cole": "kneeling on the left with hands bracing the bamboo charcoal filter tripod above the steaming tin pot",
                    "navigator_elena": "kneeling on the right in sharp 50mm f/4 focus resting the wooden tongs on the steaming tin boiling pot rim",
                },
                "chars_end": {
                    "captain_cole": "steadying the bamboo tripod on the left before checking the camp perimeter",
                    "navigator_elena": "nodding beside the steaming tin pot on the right before heading toward the coconut grove",
                },
            },
            # SCENE 8 (Shots 15-16): Shallow Turquoise Coral Lagoon & V-Shaped Stone Weir (Day 7, 01:30 PM) — Deckhand Lucas <-> Engineer Marcus
            {
                "speaker": "lookout_lucas",
                "location_id": "loc_tidal_weir",
                "scene_key": "S8_TIDAL_FISH_TRAP",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens in the shallow turquoise coral lagoon with the V-shaped coral-stone weir wall and wedged woven palm-frond funnel basket in the foreground",
                "movement": "Smooth steady tripod shot keeping the V-shaped coral-stone weir wall and woven funnel basket centered",
                "action": "Crouching in ankle-deep turquoise lagoon water beside the V-shaped coral-stone weir wall with a woven palm-frond funnel basket wedged firmly into the stone apex, Deckhand Lucas crouches on the left resting both hands on a heavy coral boulder on the left weir wall while Engineer Marcus crouches on the right gripping the rim of the wedged woven palm-frond basket",
                "dialogue": "Chasing reef fish by hand wastes energy, so stack coral stones into a weir. Seal that wall tight, Lucas—the tide is turning.",
                "dialogue_turns": [
                    {
                        "character_id": "lookout_lucas",
                        "line": "Chasing reef fish by hand wastes energy, so stack coral boulders into a weir.",
                    },
                    {
                        "character_id": "engineer_marcus",
                        "line": "Seal that stone wall tight, Lucas—the high tide is already turning.",
                    },
                ],
                "cues": ["coral stone splashing in shallow water", "gentle lagoon waves"],
                "chars": {
                    "lookout_lucas": "crouching on the left in shallow turquoise lagoon water with both hands bracing a coral boulder on the V-shaped tidal stone weir wall",
                    "engineer_marcus": "crouching on the right at the narrow stone apex in his charcoal work vest with both hands gripping the wedged woven palm-frond funnel basket",
                },
                "chars_end": {
                    "lookout_lucas": "bracing the coral boulder on the left stone weir wing",
                    "engineer_marcus": "holding the wedged woven palm-frond basket steady at the stone funnel apex on the right",
                },
            },
            {
                "speaker": "engineer_marcus",
                "location_id": "loc_tidal_weir",
                "scene_key": "S8_TIDAL_FISH_TRAP",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Deckhand Lucas on the left, Engineer Marcus on the right, the coral-stone weir wall, and the woven palm-frond basket in crisp focus",
                "movement": "Subtle 15 percent push-in along the same camera axis across the sparkling turquoise lagoon water",
                "action": "In the same turquoise lagoon two-shot beside the V-shaped coral-stone weir wall, Deckhand Lucas crouches on the left bracing the coral boulder while Engineer Marcus crouches on the right in his charcoal work vest steadying the woven palm-frond funnel basket wedged in the stone apex",
                "dialogue": "As the tide recedes through this funnel, reef parrotfish are trapped right inside.",
                "cues": ["rippling tidal current", "water draining through coral stones"],
                "chars": {
                    "lookout_lucas": "crouching on the left with hands resting on the coral-stone weir wall in the turquoise lagoon",
                    "engineer_marcus": "crouching on the right in crisp 50mm f/4 focus gripping the rim of the woven palm-frond basket wedged in the stone weir apex",
                },
                "chars_end": {
                    "lookout_lucas": "bracing the coral weir wall on the left before preparing to climb toward the headland",
                    "engineer_marcus": "steadying the woven basket at the stone weir on the right before returning toward the beach campfire",
                },
            },
            # SCENE 9 (Shots 17-18): Coastal Coconut Grove & Pandanus Clearing (Day 9, 04:00 PM) — Navigator Elena <-> Medic Jonah
            {
                "speaker": "navigator_elena",
                "location_id": "loc_coconut_grove",
                "scene_key": "S9_BOTANICAL_FORAGING",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens in the sunlit coastal coconut grove with a flat basalt ration stone, three halved coconut shell bowls, and an angled hardwood husking stake between them",
                "movement": "Slow steady tracking shot beneath the golden-hour palm canopy",
                "action": "Kneeling in the sunlit coastal coconut grove beside a flat basalt ration stone holding halved coconut shell bowls and an angled hardwood husking stake driven into the ground, Navigator Elena kneels on the left in her olive-drab linen shirt resting both hands on a green coconut wedged on the husking stake while Medic Jonah kneels on the right holding a halved coconut shell bowl on the flat basalt stone",
                "dialogue": "Skip unknown jungle berries. Stick to fresh green coconuts for clean electrolytes and roast fibrous pandanus fruit.",
                "cues": ["palm fronds swaying in warm breeze", "firm tap on coconut husk"],
                "chars": {
                    "navigator_elena": "kneeling on the left in the sunlit coastal coconut grove with both hands bracing a green coconut on the angled hardwood husking stake",
                    "medic_jonah": "kneeling on the right beside the flat basalt ration stone with both hands steadying halved coconut shell bowls on the stone surface",
                },
                "chars_end": {
                    "navigator_elena": "steadying the green coconut on the hardwood husking stake on the left",
                    "medic_jonah": "holding the halved coconut shell bowls on the flat basalt stone on the right",
                },
            },
            {
                "speaker": "medic_jonah",
                "location_id": "loc_coconut_grove",
                "scene_key": "S9_BOTANICAL_FORAGING",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Navigator Elena on the left, Medic Jonah on the right, the hardwood husking stake, and the flat basalt stone with coconut shell bowls in crisp focus",
                "movement": "Subtle 15 percent push-in along the same camera axis through warm golden-hour sunlight",
                "action": "In the same golden-hour coconut grove two-shot, Navigator Elena kneels on the left bracing the green coconut on the angled hardwood husking stake while Medic Jonah kneels on the right in his sand-beige bush jacket resting both hands on the halved coconut shell bowls atop the flat basalt stone and speaking",
                "dialogue": "Wedge the green husk onto the angled hardwood post, and save every dry shell half as a boiling bowl.",
                "cues": ["fibrous coconut husk tearing", "coastal breeze in palms"],
                "chars": {
                    "navigator_elena": "kneeling on the left with hands bracing the green coconut on the angled hardwood husking stake",
                    "medic_jonah": "kneeling on the right in crisp 50mm f/4 focus steadying the halved coconut shell bowls on the flat basalt ration stone",
                },
                "chars_end": {
                    "navigator_elena": "steadying the coconut on the left before preparing to hike toward the headland watch",
                    "medic_jonah": "securing the halved coconut shell bowls on the flat stone on the right before ascending the cliff trail",
                },
            },
            # SCENE 10 (Shots 19-20): Dark Nighttime Beach Campfire & Star-Pattern Logs (Day 11, 10:00 PM Night) — Captain Cole <-> Engineer Marcus
            {
                "speaker": "captain_cole",
                "location_id": "loc_night_campfire",
                "scene_key": "S10_NIGHT_CAMPFIRE",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens beside the nighttime beach campfire with five thick ironwood logs arranged in a star pattern inside the basalt stone ring",
                "movement": "Slow atmospheric tracking shot across the glowing amber star-pattern campfire at night",
                "action": "Kneeling beside the glowing star-pattern campfire inside the basalt stone ring on the pitch-black 10:00 PM night beach, Captain Cole crouches on the left resting both hands on the outer end of the left ironwood star-fire log while Engineer Marcus kneels on the right resting both hands on the outer end of the right ironwood star-fire log",
                "dialogue": "At night, offshore reef winds drop the temperature fast. Bank our fire with thick ironwood logs in a star pattern.",
                "cues": ["crackling hardwood campfire", "nighttime ocean waves on reef"],
                "chars": {
                    "captain_cole": "crouching on the left beside the glowing star-pattern campfire at 10:00 PM pitch-black night with both hands bracing the left radial ironwood log",
                    "engineer_marcus": "kneeling on the right across the basalt campfire ring in his charcoal work vest with both hands bracing the right radial ironwood log in warm amber firelight",
                },
                "chars_end": {
                    "captain_cole": "steadying the left ironwood log in the glowing amber embers",
                    "engineer_marcus": "steadying the right ironwood log across the basalt stone ring",
                },
            },
            {
                "speaker": "engineer_marcus",
                "location_id": "loc_night_campfire",
                "scene_key": "S10_NIGHT_CAMPFIRE",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Captain Cole on the left, Engineer Marcus on the right, and the basalt stone campfire ring with five star-pattern ironwood logs in crisp focus",
                "movement": "Subtle 15 percent push-in along the same camera axis through warm amber firelight",
                "action": "In the same nighttime beach campfire two-shot, Captain Cole crouches on the left bracing the left radial ironwood log while Engineer Marcus kneels on the right in his charcoal work vest pushing the right radial ironwood log slightly inward toward the glowing coal bed",
                "dialogue": "Feed the log tips inward as they burn so hot embers last till dawn and smoke keeps mosquitoes away.",
                "cues": ["glowing embers shifting", "night wind across beach"],
                "chars": {
                    "captain_cole": "crouching on the left rim-lit by amber campfire glow with hands bracing the left star-pattern ironwood log",
                    "engineer_marcus": "kneeling on the right in crisp 50mm f/4 focus illuminated by warm amber firelight bracing the right star-pattern ironwood log",
                },
                "chars_end": {
                    "captain_cole": "steadying the left ironwood log before preparing a torch for the morning cliff watch",
                    "engineer_marcus": "watching the glowing amber embers inside the basalt stone ring",
                },
            },
            # SCENE 11 (Shots 21-22): High Volcanic Headland Cliff & Three-Point Signal Pyre (Day 13, 09:00 AM) — Medic Jonah <-> Deckhand Lucas
            {
                "speaker": "medic_jonah",
                "location_id": "loc_signal_headland",
                "scene_key": "S11_SIGNAL_PYRE",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens on the high volcanic headland cliff with a stacked triangular driftwood signal pyre topped with green palm fronds in the foreground",
                "movement": "Slow dramatic tracking shot beside the stacked driftwood signal pyre and green palm-frond top tier",
                "action": "Standing on the high windswept volcanic basalt cliff overlooking the blue Pacific ocean beside a stacked triangular driftwood signal pyre topped with fresh green palm fronds, Medic Jonah stands on the left in his sand-beige bush jacket bracing the left driftwood timber beam of the pyre while Deckhand Lucas stands on the right pressing the bundle of green palm fronds atop the right side of the pyre",
                "dialogue": "On this high headland, we stack three timber pyres in a triangle. Every ship in the Pacific knows the rule of three.",
                "dialogue_turns": [
                    {
                        "character_id": "medic_jonah",
                        "line": "On this high basalt headland, we stack three timber pyres in a distress triangle.",
                    },
                    {
                        "character_id": "lookout_lucas",
                        "line": "Every ship and plane in the Pacific knows the international rule of three.",
                    },
                ],
                "cues": ["heavy driftwood timber stacking", "high cliff ocean wind"],
                "chars": {
                    "medic_jonah": "standing on the left on the high sunlit volcanic headland cliff in his sand-beige bush jacket with both hands bracing the left driftwood timber beam of the triangular signal pyre",
                    "lookout_lucas": "standing on the right in his rust-brown linen shirt with both hands pressing the bundle of fresh green palm fronds atop the right side of the same signal pyre",
                },
                "chars_end": {
                    "medic_jonah": "holding the left driftwood beam of the triangular pyre steady",
                    "lookout_lucas": "bracing the green palm-frond bundle atop the pyre on the right",
                },
            },
            {
                "speaker": "lookout_lucas",
                "location_id": "loc_signal_headland",
                "scene_key": "S11_SIGNAL_PYRE",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Medic Jonah on the left, Deckhand Lucas on the right, and the stacked driftwood signal pyre with green palm fronds in crisp focus",
                "movement": "Subtle 15 percent push-in along the same camera axis across the cliffside signal pyre",
                "action": "In the same high headland cliff two-shot beside the triangular driftwood signal pyre, Medic Jonah stands on the left bracing the timber beam while Deckhand Lucas stands on the right in his rust-brown linen shirt securing the thick layer of green palm fronds atop the pyre",
                "dialogue": "Pile green palm fronds atop each pyre to send up thick white smoke.",
                "cues": ["green palm fronds rustling in cliff wind", "distant seabirds crying"],
                "chars": {
                    "medic_jonah": "standing on the left on the windswept cliff with hands bracing the left driftwood timber beam of the signal pyre",
                    "lookout_lucas": "standing on the right in sharp 50mm f/4 focus pressing the green palm fronds atop the triangular signal pyre",
                },
                "chars_end": {
                    "medic_jonah": "bracing the pyre base on the left as the kindling is readied",
                    "lookout_lucas": "scanning the blue Pacific horizon from the cliff edge on the right",
                },
            },
            # SCENE 12 (Shots 23-24): Sunlit Headland Cliff With Towering White Smoke & Rescue Ship (Day 14, 07:30 AM) — Navigator Elena <-> Captain Cole
            {
                "speaker": "navigator_elena",
                "location_id": "loc_rescue_horizon",
                "scene_key": "S12_RESCUE_HORIZON",
                "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
                "framing": "Medium-wide two-shot 35mm anamorphic f/4 deep-focus cinema lens on the sunlit cliff with a flat basalt ledge in the foreground, a polished tin signaling mirror braced on the stone, and billowing white signal smoke rising behind them",
                "movement": "Slow majestic cinema push-in as sunlight glints off the tin signaling mirror on the basalt ledge",
                "action": "Standing behind the flat basalt cliff ledge as thick white smoke billows upward from the signal pyre behind them, Navigator Elena stands on the left angling a polished tin signaling mirror braced against the basalt stone ledge toward the horizon while Captain Cole stands on the right resting both hands on the basalt stone ledge beside her",
                "dialogue": "Day fourteen at dawn, a rescue cutter on the horizon! Hold that mirror steady, Elena—they see our smoke!",
                "dialogue_turns": [
                    {
                        "character_id": "navigator_elena",
                        "line": "Day fourteen at dawn—look at the horizon! A coast guard rescue cutter is turning straight toward our cliff!",
                    },
                    {
                        "character_id": "captain_cole",
                        "line": "Hold that signaling mirror steady on the stone ledge, Elena—they see our three smoke columns!",
                    },
                ],
                "cues": ["roaring signal pyre fire", "distant ship horn across the ocean"],
                "chars": {
                    "navigator_elena": "standing on the left behind the flat basalt cliff ledge with both hands angling a polished tin signaling mirror braced on the basalt stone as white smoke billows behind her",
                    "captain_cole": "standing on the right in his weathered khaki sea jacket with both hands resting on the flat basalt cliff ledge looking toward the horizon",
                },
                "chars_end": {
                    "navigator_elena": "holding the polished tin signaling mirror steady on the flat basalt ledge on the left",
                    "captain_cole": "bracing both hands on the flat basalt ledge on the right beside the billowing white smoke",
                },
            },
            {
                "speaker": "captain_cole",
                "location_id": "loc_rescue_horizon",
                "scene_key": "S12_RESCUE_HORIZON",
                "mode": ContinuityMode.SHOT_REVERSE_SHOT,
                "framing": "Medium two-shot 50mm anamorphic f/4 deep-focus cinema lens along the exact same camera axis keeping Navigator Elena with the tin mirror on the left, Captain Cole on the right, the flat basalt ledge in the foreground, and billowing white smoke behind them in crisp focus",
                "movement": "Subtle 15 percent triumphant push-in along the same camera axis keeping both characters and the basalt ledge in frame",
                "action": "In the same sunlit volcanic cliff two-shot behind the flat basalt ledge with billowing white signal smoke rising behind them, Navigator Elena stands on the left steadying the polished tin signaling mirror on the stone ledge while Captain Cole stands on the right in his weathered khaki sea jacket bracing the basalt ledge and speaking with quiet triumph",
                "dialogue": "Three white smoke columns in the sky, and the rescue launch is turning in. Everyone goes home alive.",
                "cues": ["deep rescue cutter horn echoing", "ocean waves breaking below cliff"],
                "chars": {
                    "navigator_elena": "standing on the left with both hands steadying the polished tin signaling mirror on the flat basalt cliff ledge beside the billowing white smoke",
                    "captain_cole": "standing on the right in crisp 50mm f/4 focus with hands resting on the flat basalt cliff ledge looking out toward the rescue ship",
                },
                "chars_end": {
                    "navigator_elena": "holding the tin signaling mirror steady on the basalt ledge on the left",
                    "captain_cole": "nodding with quiet pride on the right as the rescue ship approaches across the Pacific",
                },
            },
        ]
        return island_24_shots[:shot_count] if shot_count <= len(island_24_shots) else (island_24_shots * 2)[:shot_count]

    # TITANIC 1912: Period-Accurate 6-Location Progression with Per-Scene 3-Stage Start->Mid->End Frame Chaining
    # Within each 2-shot scene S_m, Shot 1's `chars_end` is identical to Shot 2's `chars`!
    titanic_12_shots = [
        # SCENE 1 (0:00 - 0:20): G-DECK 3RD CLASS CABIN CORRIDOR (11:40 PM) — Sailor Liam & Steward Hart
        {
            "speaker": "liam_connor",
            "location_id": "loc_gdeck_cabin",
            "scene_key": "S1_GDECK_FLOOD",
            "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
            "framing": "Medium-wide two-shot 35mm anamorphic f/4 tracking shot in flooded 1912 G-Deck corridor",
            "movement": "Slow urgent cinema tracking shot along the flooded G-Deck corridor",
            "action": "Stepping out from the open wooden cabin doorway on the left wall into the flooded G-Deck corridor, Sailor Liam wades through ankle-deep dark seawater while Steward Hart gestures toward the forward stairwell on the right",
            "dialogue": "Eleven-forty PM on the Titanic—freezing Atlantic water is already seeping under the third-class cabin doors! Leave your trunks behind and head straight for the forward stairwell before this lower deck floods!",
            "dialogue_turns": [
                {
                    "character_id": "liam_connor",
                    "line": "Eleven-forty PM on the Titanic—freezing Atlantic water is already seeping under the third-class cabin doors!",
                },
                {
                    "character_id": "steward_hart",
                    "line": "Leave your trunks behind and head straight for the forward stairwell before this lower deck floods!",
                },
            ],
            "cues": ["rushing water", "creaking ship hull"],
            "chars": {
                "liam_connor": "standing on the left in the flooded 1912 G-Deck corridor outside an open wooden cabin doorway with ankle-deep dark seawater around his boots",
                "steward_hart": "standing on the right in the flooded G-Deck corridor gesturing urgently toward the forward stairwell",
            },
            "chars_end": {
                "liam_connor": "wading forward on the left through the flooded 1912 G-Deck corridor toward the stairwell",
                "steward_hart": "bracing the stairwell handrail on the right in the flooded corridor",
            },
        },
        {
            "speaker": "liam_connor",
            "location_id": "loc_gdeck_cabin",
            "scene_key": "S1_GDECK_FLOOD",
            "mode": ContinuityMode.CONTINUOUS_ACTION_BRIDGE,
            "framing": "Dynamic 3/4 side-angle medium shot at the bottom of the flooded 1912 G-Deck stairwell",
            "movement": "Slow tense cinema push-in at the bottom of the flooded G-Deck steel stairwell",
            "action": "Standing at the bottom of the flooded 1912 G-Deck steel stairs with ankle-deep dark seawater swirling around his leather boots, Sailor Liam grips the black iron stairwell handrail firmly with his left hand while speaking urgently",
            "dialogue": "If you wait fifteen minutes in your bunk, G-Deck floods completely—move now!",
            "cues": ["splashing boots in water", "creaking steel bulkhead"],
            "chars": {
                "liam_connor": "standing in the foreground of the flooded 1912 G-Deck corridor at the bottom of the steel stairs with his left hand gripping the black iron stairwell handrail and ankle-deep dark seawater swirling around his boots"
            },
            "chars_end": {
                "liam_connor": "standing at the bottom of the flooded 1912 G-Deck steel stairs gripping the black iron stairwell handrail firmly with his left hand and placing his boot on the first steel step"
            },
        },
        # SCENE 2 (0:20 - 0:40): E-DECK IRON BARRIER GATE (12:00 AM) — White Star Line Steward John Hart
        {
            "speaker": "steward_hart",
            "location_id": "loc_edeck_gate",
            "scene_key": "S2_EDECK_GATE",
            "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
            "framing": "Cinematic 3/4 side-angle medium shot at the E-Deck wrought-iron barrier gate",
            "movement": "Smooth lateral tracking shot beside the black wrought-iron barrier gate",
            "action": "Standing in 3/4 profile at the E-Deck stairwell landing, Steward John Hart grips the waist-high black wrought-iron barrier gate and pulls it smoothly open against the right bulkhead wall",
            "dialogue": "At the main stairwell, a waist-high iron gate blocks the third-class gangway. Because of quarantine rules, these barriers are kept shut while passengers wait below for orders.",
            "cues": ["heavy iron gate sliding open", "echoing ship hull creak"],
            "chars": {
                "steward_hart": "standing in 3/4 side profile at the E-Deck stairwell landing with both hands gripping the vertical iron bars of the closed waist-high black wrought-iron barrier gate in front of the steel staircase"
            },
            "chars_end": {
                "steward_hart": "standing in 3/4 side profile at the E-Deck stairwell landing pulling the waist-high black wrought-iron barrier gate smoothly open toward the right bulkhead wall with his right hand"
            },
        },
        {
            "speaker": "steward_hart",
            "location_id": "loc_edeck_gate",
            "scene_key": "S2_EDECK_GATE",
            "mode": ContinuityMode.CONTINUOUS_ACTION_BRIDGE,
            "framing": "Cinematic 3/4 side-angle medium shot at the open E-Deck wrought-iron gate and stairwell",
            "movement": "Slow push-in as subject steps onto the steel staircase behind the open iron gate",
            "action": "With the black wrought-iron barrier gate pulled open against the wall, Steward John Hart steps forward onto the bottom steel staircase step and grips the iron stair handrail with his left hand",
            "dialogue": "Staying behind a closed barrier is a death sentence. Five forward compartments are torn open to the Atlantic, and by twelve-twenty AM, every stairwell below E-Deck will be underwater.",
            "cues": ["leather boots stepping on steel stairs", "distant hull groaning"],
            "chars": {
                "steward_hart": "standing in 3/4 side profile at the E-Deck stairwell landing pulling the waist-high black wrought-iron barrier gate smoothly open toward the right bulkhead wall with his right hand"
            },
            "chars_end": {
                "steward_hart": "stepping forward in 3/4 side profile past the opened black wrought-iron barrier gate onto the bottom step of the E-Deck steel staircase with his left hand gripping the iron stair handrail"
            },
        },
        # SCENE 3 (0:40 - 1:00): SCOTLAND ROAD CREW PASSAGEWAY (12:25 AM) — Boiler Room Stoker Frederick Barrett & Sailor Liam
        {
            "speaker": "stoker_barrett",
            "location_id": "loc_scotland_road",
            "scene_key": "S3_SCOTLAND_ROAD",
            "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
            "framing": "Medium-wide two-shot 35mm anamorphic f/4 tracking shot in the white steel Scotland Road crew corridor",
            "movement": "Urgent forward tracking shot along the right steel bulkhead wall of Scotland Road",
            "action": "Walking briskly forward along the steel bulkhead wall of the Scotland Road crew passage, Stoker Frederick Barrett on the left carries a glowing brass oil lantern while Sailor Liam moves alongside him on the right through drifting white steam",
            "dialogue": "Boiler Room Six just gave way and the heavy steel watertight doors are dropping fast! Lead the way down Scotland Road, Barrett—we have to reach the upper deck stairs!",
            "dialogue_turns": [
                {
                    "character_id": "stoker_barrett",
                    "line": "Boiler Room Six just gave way and the heavy steel watertight doors are dropping fast!",
                },
                {
                    "character_id": "liam_connor",
                    "line": "Lead the way down Scotland Road, Barrett—we have to reach the upper deck stairs!",
                },
            ],
            "cues": ["hissing steam pipe", "heavy boots on steel floor"],
            "chars": {
                "stoker_barrett": "walking forward on the left along the riveted steel bulkhead wall of the Scotland Road corridor holding a glowing brass oil lantern",
                "liam_connor": "striding forward on the right beside Barrett in the white steel Scotland Road crew corridor",
            },
            "chars_end": {
                "stoker_barrett": "striding closer on the left through the middle of the white steel Scotland Road corridor holding the glowing brass oil lantern",
                "liam_connor": "reaching the open bulkhead frame on the right in the Scotland Road corridor",
            },
        },
        {
            "speaker": "stoker_barrett",
            "location_id": "loc_scotland_road",
            "scene_key": "S3_SCOTLAND_ROAD",
            "mode": ContinuityMode.CONTINUOUS_ACTION_BRIDGE,
            "framing": "Dynamic 3/4 side-angle medium shot at the open watertight doorway in Scotland Road",
            "movement": "Continuous tracking shot as subject reaches the open steel watertight doorway in the foreground",
            "action": "Continuing forward through the middle of the Scotland Road corridor with the glowing brass lantern in his right hand, Stoker Frederick Barrett reaches the open steel watertight doorway and braces his left hand against the steel frame",
            "dialogue": "Follow this crew highway straight through the open steel bulkhead before it seals.",
            "cues": ["heavy footsteps on steel deck", "creaking steel hull"],
            "chars": {
                "stoker_barrett": "striding two paces closer in 3/4 side profile through the middle of the white steel Scotland Road corridor still holding the glowing brass oil lantern steady in his right hand as wisps of steam drift overhead"
            },
            "chars_end": {
                "stoker_barrett": "reaching the open steel watertight doorway in the foreground of the Scotland Road corridor with his left hand bracing the heavy steel doorframe and his right hand holding the glowing brass oil lantern forward"
            },
        },
        # SCENE 4 (1:00 - 1:20): OPEN STARBOARD BOAT DECK AT NIGHT (01:15 AM) — First Officer William Murdoch & Sailor Liam
        {
            "speaker": "officer_murdoch",
            "location_id": "loc_boat_deck",
            "scene_key": "S4_BOAT_DECK",
            "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
            "framing": "Medium-wide two-shot 35mm anamorphic f/4 tracking shot on the Starboard Boat Deck beside the upright wooden lifeboat",
            "movement": "Slow tracking shot along the polished wooden deck handrail beside the lifeboat",
            "action": "Standing along the wooden Starboard Boat Deck under the silver glow of a distress flare, First Officer William Murdoch on the left braces the wooden handrail beside the upright wooden lifeboat while Sailor Liam steps up on the right",
            "dialogue": "Do not run to the port side—cross here to starboard where men may board when no women are waiting. The wooden davit ropes are already creaking, sir—we are stepping aboard right now!",
            "dialogue_turns": [
                {
                    "character_id": "officer_murdoch",
                    "line": "Do not run to the port side—cross here to starboard where men may board when no women are waiting.",
                },
                {
                    "character_id": "liam_connor",
                    "line": "The wooden davit ropes are already creaking, sir—we are stepping aboard right now!",
                },
            ],
            "cues": ["whistling distress flare", "creaking wooden lifeboat blocks"],
            "chars": {
                "officer_murdoch": "standing on the left along the wooden Starboard Boat Deck beside the suspended upright wooden lifeboat with his leather-gloved hand on the wooden handrail",
                "liam_connor": "standing on the right beside the wooden lifeboat gunwale on the Starboard Boat Deck",
            },
            "chars_end": {
                "officer_murdoch": "gesturing toward the open wooden lifeboat on the left along the Starboard Boat Deck",
                "liam_connor": "gripping the wooden lifeboat gunwale on the right preparing to board",
            },
        },
        {
            "speaker": "officer_murdoch",
            "location_id": "loc_boat_deck",
            "scene_key": "S4_BOAT_DECK",
            "mode": ContinuityMode.CONTINUOUS_ACTION_BRIDGE,
            "framing": "Cinematic 3/4 side-angle medium shot on the Starboard Boat Deck beside the upright wooden lifeboat bow",
            "movement": "Subtle push-in as subject pauses at the wooden deck rail beside the lifeboat",
            "action": "Stepping into the foreground along the Starboard Boat Deck rail beside the upright wooden lifeboat, First Officer William Murdoch rests both leather-gloved hands firmly on the wooden handrail and looks out across the dark ocean",
            "dialogue": "Cross immediately to the starboard side and step calmly into the open wooden lifeboat before it lowers away.",
            "cues": ["creaking hemp davit ropes", "cold Atlantic waves"],
            "chars": {
                "officer_murdoch": "striding two paces closer in 3/4 side profile along the wooden Starboard Boat Deck with his right leather-gloved hand sliding along the wooden handrail beside the upright wooden lifeboat"
            },
            "chars_end": {
                "officer_murdoch": "standing in the foreground of the wooden Starboard Boat Deck beside the bow of the upright wooden lifeboat with both leather-gloved hands resting firmly on the wooden deck handrail as he looks out toward the dark sea"
            },
        },
        # SCENE 5 (1:20 - 1:40): SEATED INSIDE THE UPRIGHT WOODEN LIFEBOAT ROWING ON THE NIGHT SEA (02:05 AM) — Sailor Liam
        {
            "speaker": "liam_connor",
            "location_id": "loc_officers_roof",
            "scene_key": "S5_OFFICERS_ROOF",
            "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
            "framing": "Dynamic 3/4 side-angle medium shot seated inside an upright open wooden lifeboat on the night sea",
            "movement": "Smooth cinema tracking shot moving with the upright open wooden lifeboat on the dark waves",
            "action": "Sitting on the wooden rowing bench inside the upright open clinker-built wooden lifeboat on the dark night sea, Sailor Liam leans forward and pulls both wooden oars smoothly mid-stroke through the swirling Atlantic water",
            "dialogue": "At two-oh-five AM, the forward deck plunges under the black Atlantic and our wooden lifeboat floats clear of the rail. Never jump into the twenty-eight-degree sea.",
            "cues": ["wooden oars splashing in ocean water", "creaking wooden boat hull"],
            "chars": {
                "liam_connor": "sitting upright in 3/4 side profile on the horizontal wooden rowing bench inside the upright open clinker-built wooden lifeboat floating on the dark night sea, leaning slightly forward with both hands gripping the wooden oars"
            },
            "chars_end": {
                "liam_connor": "sitting on the wooden rowing bench inside the upright open clinker-built wooden lifeboat on the dark night sea, pulling both wooden oars smoothly mid-stroke through the swirling dark Atlantic water"
            },
        },
        {
            "speaker": "liam_connor",
            "location_id": "loc_officers_roof",
            "scene_key": "S5_OFFICERS_ROOF",
            "mode": ContinuityMode.CONTINUOUS_ACTION_BRIDGE,
            "framing": "Dynamic 3/4 side-angle medium shot seated inside the upright open wooden lifeboat on the dark night sea",
            "movement": "Smooth lateral tracking shot with the upright wooden lifeboat as the oar stroke finishes",
            "action": "Continuing his rowing stroke on the wooden bench inside the upright open wooden lifeboat, Sailor Liam leans slightly back as he pulls both wooden oars strongly through the foaming dark water away from the sinking liner",
            "dialogue": "Boarding directly from the deck keeps your wool coat dry and stops fatal cold shock in the Atlantic.",
            "cues": ["heavy oar stroke in seawater", "creaking iron oarlocks"],
            "chars": {
                "liam_connor": "sitting on the wooden rowing bench inside the upright open clinker-built wooden lifeboat on the dark night sea, pulling both wooden oars smoothly mid-stroke through the swirling dark Atlantic water"
            },
            "chars_end": {
                "liam_connor": "sitting on the wooden rowing bench inside the upright open clinker-built wooden lifeboat on the dark night sea, leaning slightly back as he finishes the rowing stroke with both hands gripping the wooden oars"
            },
        },
        # SCENE 6 (1:40 - 2:00): SEATED IN UPRIGHT WOODEN LIFEBOAT AT DAWN SIGNALING CARPATHIA (04:10 AM) — Sailor Liam
        {
            "speaker": "liam_connor",
            "location_id": "loc_carpathia_dawn",
            "scene_key": "S6_CARPATHIA_DAWN",
            "mode": ContinuityMode.NEW_SCENE_ESTABLISHING,
            "framing": "Cinematic 3/4 side-angle medium shot seated inside the upright open wooden lifeboat at North Atlantic dawn",
            "movement": "Slow majestic cinema push-in across the upright wooden lifeboat toward the dawn horizon",
            "action": "Sitting on the wooden bench inside the upright open wooden lifeboat on the calm ocean at dawn with pale icebergs and the rescue ship Carpathia on the horizon, Sailor Liam lifts a glowing brass oil lantern in his right hand to chest height",
            "dialogue": "You row through the freezing dark for two hours until four-ten AM, when the rescue steamship Carpathia steams through the North Atlantic ice field at dawn.",
            "cues": ["gentle ocean swell against wooden boat", "distant steamship horn"],
            "chars": {
                "liam_connor": "sitting upright in 3/4 side profile on the wooden bench inside the upright open wooden lifeboat floating on the calm dark-blue ocean at dawn with icebergs and the steamship RMS Carpathia on the horizon, holding a glowing brass oil lantern at waist height in his right hand"
            },
            "chars_end": {
                "liam_connor": "sitting upright in 3/4 side profile on the wooden bench inside the upright open wooden lifeboat at dawn, leaning slightly forward and lifting the glowing brass oil lantern in his right hand up to chest height while his left hand grips the wooden boat gunwale"
            },
        },
        {
            "speaker": "liam_connor",
            "location_id": "loc_carpathia_dawn",
            "scene_key": "S6_CARPATHIA_DAWN",
            "mode": ContinuityMode.CONTINUOUS_ACTION_BRIDGE,
            "framing": "Cinematic 3/4 side-angle medium shot seated inside the horizontal open wooden lifeboat at golden Arctic dawn",
            "movement": "Slow steady cinema tracking shot across the horizontal wooden lifeboat with the dawn ocean horizon behind",
            "action": "Sitting upright on the horizontal wooden bench inside the low-sided open wooden lifeboat on the calm ocean at golden Arctic dawn with pale icebergs and the rescue steamship Carpathia clearly visible on the horizon behind him, Sailor Liam holds the glowing brass oil lantern steady at shoulder height in his left hand while resting his right hand on the low wooden boat gunwale",
            "dialogue": "Out of five hundred third-class men on board, only fifty-eight survived that night. Would you have made it through E-Deck before midnight? Drop your answer below.",
            "cues": ["deep rescue steamship whistle", "lapping dawn ocean water"],
            "chars": {
                "liam_connor": "sitting upright in 3/4 side profile on the horizontal wooden bench inside the low-sided open wooden lifeboat at dawn with the rescue ship Carpathia on the horizon, holding the glowing brass oil lantern in his left hand while resting his right hand on the wooden boat gunwale"
            },
            "chars_end": {
                "liam_connor": "sitting upright in 3/4 side profile on the horizontal wooden bench inside the low-sided open wooden lifeboat at golden Arctic dawn, holding the glowing brass oil lantern steady at shoulder height in his left hand while his right hand grips the low wooden gunwale rail"
            },
        },
    ]

    if shot_count <= 4:
        return [titanic_12_shots[0], titanic_12_shots[2], titanic_12_shots[6], titanic_12_shots[10]][:shot_count]
    if shot_count <= 12:
        return titanic_12_shots[:shot_count]
    return (titanic_12_shots + titanic_12_shots[:6])[:shot_count]




