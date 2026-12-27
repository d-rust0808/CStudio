"""Chapter 1's pictures and clips, written into tips.json and tham_chieu.json. Run it after every change to a description."""
import json
from pathlib import Path

FILM = Path(__file__).parents[1]
DAD = "the father, a Black American man about 45 with short hair and a trimmed beard"
COAT = f"{DAD}, wearing a thick olive winter coat over his grey sweater"
GIRL = "his daughter, a Black American girl about 15 with shoulder-length natural curls, lavender sweatshirt, dark leggings, thick white socks"
OLD = "the grandfather, a stout Black American man about 78, bald, round face, short full white beard, round black glasses"
OLDCOAT = f"{OLD}, wearing his long navy wool coat, buttoned"
LIVING = "The family's modern living room in the evening: long light-grey sofa, one tall brass floor lamp glowing warm, pale walls, dark window with falling snow"
HALL = "The family's long narrow hallway in the evening: pale walls, light wood floor, one closed white door at the far end, dim bluish cold light"
METER = "a small round white thermometer whose dial is only a red half and a blue half with one black needle, no numbers"

LOOK = (
    " The year is 2026. Shot on a new digital cinema camera: crisp clean image, bright fresh true colours, soft natural light; homes, machines, phones and clothes of today, "
    "clean and well kept. Real people with real skin. {}No writing, signs, logos or numbers. 16:9."
)
PUPPET = "Only the globe is a felt puppet, about 45 cm tall, lit by the same light, with a contact shadow; dark brown eyes, small closed mouth. Exactly one globe. "
ONE = (
    " ONE single continuous shot: no cut, no dissolve, no change of place. The action happens one time, from start to end, at a natural pace; then everyone rests in the new pose. "
    "Nothing new appears that is not in picture 1. Smooth stabilised camera, bright clean image, real physics. {} Nobody speaks, mouths closed. No music, no text, no writing."
)
WITH = " Picture 1 is the first frame, picture 2 the globe character: keep faces, clothes, the globe's design and size identical." + ONE.format("People have five fingers; the globe has plain round white mittens without fingers.")
WITHOUT = " Picture 1 is the first frame: keep faces, clothes identical." + ONE.format("Five fingers.")

# (on, seconds, references, place, shows, frame, before, prompt)
SCENES = {
    "c1_01": [
        ("The thermostat says seventy", 4, "gt", "bộ chỉnh sưởi trên tường", "Máy sưởi trong nhà đang bật ấm",
         "Evening, warm lamp light, dark night outside the window. Close view of a pale wall in a modern home: a modern round thermostat with a dark glass face showing only one small glowing orange flame icon. The globe stands on a wooden bench under it, large in the picture, seen from the side, looking up at the thermostat, one mitten low at its side.",
         "", "The globe raises one mitten and points up at the glowing flame on the thermostat."),
        ("The furnace has been running", 4, "gt", "miệng gió sưởi dưới sàn", "Hơi ấm thật sự đang thổi ra",
         "Evening, warm lamp light, all windows dark with night. Low close view at floor level in a modern home: a clean white metal floor vent in light wood flooring, thin woollen fringe of the globe's yellow scarf hanging above it. The globe stands right behind the vent, large in the picture, both mittens low, eyes on the vent.",
         "The globe stands directly at the floor vent.", "The globe stretches both mittens out over the floor grille and holds them there, content. An invisible soft breeze gently lifts the woollen scarf fringe. The air stays perfectly clear: nothing glows, nothing rises from the grille."),
        ("and last month's bill", 4, "bo", "quầy bếp", "Tiền sưởi tháng trước làm người bố nhức đầu",
         f"A modern bright kitchen in the evening. {COAT}, stands at the counter and looks down at one sheet of paper lying on it: on the paper only a drawing of a small orange flame and a row of drawn bars, the last bar very tall and red. His face is worried, lips closed.",
         "", "He slowly rubs his forehead with one hand, his worried eyes on the paper."),
        ("So why are you sitting", 6, "gt bo", "phòng khách, ghế sofa", "Đang sưởi mà vẫn phải mặc áo khoác ngồi run",
         f"{LIVING}. {COAT}, sits on the sofa hunched, arms crossed tight, unhappy. The globe sits on the sofa close beside him, small, up to his elbow, looking up at him.",
         "", "The globe shivers with its whole round body and presses close against his arm. He looks down at it, unhappy, arms crossed."),
        ("with your feet tucked", 4, "gt =c1_01_4", "cuối ghế sofa", "Chân lạnh phải co lên, đắp chăn mới chịu nổi",
         "Close view of the end of the light-grey sofa: a man's two feet in thick grey wool socks tucked up on the seat. The globe stands on the seat right behind the feet, large in the picture, holding the edge of a knitted cream blanket in both mittens just above the feet.",
         "The blanket edge is already in both mittens, just above the two feet.", "The globe lays the blanket down over the two feet, and lets it rest there."),
    ],
    "c1_02": [
        ("You know the places", 4, "gt =c1_01_4", "cửa phòng khách mở ra hành lang", "Lạnh nằm ở phía sau cánh cửa này",
         "The edge of the warm lit living room, an open doorway behind leading into a long dim bluish hallway. The globe stands in the doorway, large, about half of the picture height, facing the camera, looking straight at us, both mittens at its sides.",
         "", "The globe looks into the camera, then points one mitten back into the dim hallway."),
        ("The hallway you cross", 4, "gt gai", "hành lang", "Hành lang lạnh tới mức phải chạy cho nhanh",
         f"{HALL}. {GIRL}, is in the middle of the hallway on tiptoe, arms wrapped around herself, shoulders high, seen from the front, coming toward us. The globe is close behind her heels, small, up to her knee.",
         "", "She hurries toward us on tiptoe, hugging herself, and the globe trots after her with quick little steps."),
        ("The bathroom where you turn", 6, "gt bo", "phòng tắm", "Đứng đợi nước nóng trong phòng tắm lạnh",
         f"A modern white family bathroom in the morning, water running from a chrome tap into the white bathtub, no steam at all. {DAD}, in a thick closed navy bathrobe, stands beside the tub, looking at the water. The globe stands on the bath mat next to him, up to his knee, looking at the water too.",
         "The tap is already running.", "He folds his arms tight around himself and waits, and the globe wraps its short arms around its own round body in the same way."),
        ("The bedroom at the end", 6, "gt ong", "phòng ngủ cuối nhà", "Ông vẫn lạnh, phải xin thêm chăn nữa",
         f"A small tidy modern bedroom at night, bedside lamp, bluish cold light at the window. {OLD}, in striped pyjamas, sits up in bed under two blankets, both hands reaching down toward the globe. The globe stands on the floor beside the bed, holding up a thick folded green blanket on both mittens.",
         "The folded green blanket already lies on the globe's raised mittens, his fingers touching it.", "The globe pushes the folded blanket up to him, and he takes it and holds it against his chest."),
    ],
    "c1_03": [
        ("So the family gathers", 6, "gt bo gai ong =c1_01_4", "phòng khách, cả nhà", "Cả nhà dồn vào chỗ ấm duy nhất",
         "The same living room in the evening, seen wide, one warm lamp. On the light-grey sofa close together: the grandfather in his navy wool coat in the middle, the father in a grey sweater on the left, the girl in the lavender sweatshirt on the right, one wide knitted cream blanket over all their knees. The globe stands on the rug before the empty place beside the girl.",
         "The girl already holds the corner of the blanket in her hand.", "The three people lean their shoulders close together under the blanket. The globe stays standing on the rug at the end of the sofa, takes one step to the girl's knees and pats the blanket snug over them. Nobody stands up, the blanket stays over their knees."),
        ("One lamp, one blanket", 4, "gt =c1_03_1", "phòng khách nhìn từ hành lang tối", "Chỉ một góc sáng, còn cả căn nhà tối và lạnh",
         "Seen from far back in a dark cold bluish hallway, through an open doorway: far away the small warm bright living room with one lamp and three people and the small globe together under one cream blanket on the sofa. All the rest of the house around the doorway is dark.",
         "", "Only the camera moves: it glides slowly backward down the dark hallway, and the bright doorway grows smaller. The three people and the globe stay seated close together on the sofa under the blanket the whole time, calm and still; nobody gets up, nobody leaves the sofa."),
        ("It feels cozy there", 6, "gt gai =c1_03_1", "góc sofa, cận", "Ấm quá nên quên hết mọi chuyện",
         f"Close view on the sofa under warm lamp light: {GIRL}, holds a plain white mug and smiles softly with closed lips; the globe leans beside her under the cream blanket, large in the picture, its eyes open.",
         "", "The globe slowly closes its eyes and lets its round body sink against her arm, content."),
        ("We simply stop going", 6, "gt bo", "cửa hành lang", "Đóng cửa lại, không ai bước vào chỗ lạnh nữa",
         f"From inside the warm living room: a white door to the dark bluish hallway stands half open. {DAD}, in a grey sweater, stands beside it, his hand on the door handle. The globe stands on the floor near his feet, leaning to look through the gap into the dark hallway.",
         "His hand is already on the handle of the half-open door.", "He slowly pushes the door shut. The globe steps back from the closing door and looks at it."),
    ],
    "c1_04": [
        ("In Japan, somebody", 4, "g", "phố nhỏ ở Nhật, đêm đông", "Pip sang một phố Nhật vào đêm lạnh",
         "A quiet lane of today in a small Japanese town on a clear winter night: neat two-storey houses with light walls and dark tiled roofs, warm windows, frost on the garden walls, no cars, no people. The globe stands at the left edge of the lane, large, seen from behind, brown backpack visible, face not visible.",
         "", "The globe walks away from us along the lane with small steps toward the lit houses. We see only its back and the brown backpack, never its face. The camera follows slowly."),
        ("Every day, from autumn", 4, "nu", "bếp nhà Nhật, chiều đông", "Một người ở Nhật xem điện thoại như xem thời tiết",
         "A bright modern Japanese kitchen on a winter afternoon, a rice cooker on the counter, a window with a persimmon tree without leaves outside. A Japanese woman about 48 with a short dark ponytail and a moss-green cardigan stands at the counter, holding her phone up in one hand, the back of the phone toward us, her eyes on it.",
         "", "She looks from the phone to the window, checks the sky with a serious face, and rests her eyes there."),
        ("a weather site there", 6, "gt =c1_04_2", "bàn bếp nhà Nhật, màn hình điện thoại", "Bản dự báo vẽ cái lạnh nằm bên trong ngôi nhà",
         "Close view of a light-wood kitchen table in the same Japanese kitchen: a phone leans upright against a white cup, its screen shows only one simple drawing, a white house shape with a big blue snowflake inside the house, on a dark blue background. The globe stands on a chair behind the table edge, large, its face right beside the phone, looking at us.",
         "The drawing of the house with the snowflake inside is large and clear on the screen.", "The globe turns its eyes to the phone and leans its round body close to look at the snowflake in the house."),
        ("It is a forecast", 6, "gt", "hành lang gỗ trong nhà Nhật", "Lạnh tới mức thở ra khói ngay trong nhà",
         "Inside a clean modern Japanese house at night: a long wooden corridor with white paper sliding doors, cold bluish light from a window. The globe stands indoors in the corridor, very large in the picture, seen from the side, in cream knitted socks, looking ahead.",
         "", "The globe breathes out one small white cloud of breath that hangs in the cold indoor air, then it pulls its shoulders up and shivers."),
    ],
    "c1_05": [
        ("Welcome", 6, "g", "con phố tuyết buổi tối", "Pip chào người xem",
         "A quiet modern American residential street on a snowy blue evening: neat houses with warm windows, snow on the lawns, no cars, a few soft snowflakes. The globe stands on a low snow-dusted stone wall in the foreground, big, about half of the picture height, looking straight into the camera at eye level, one mitten raised in greeting.",
         "", "The globe lowers its raised mitten and opens both arms wide to welcome us, looking into the camera."),
        ("Together, we travel", 8, "g =c1_05_1", "lối đi tuyết vào nhà", "Pip đeo ba lô mang điều hay về một ngôi nhà",
         "A cleared garden path between snowbanks leads to the front porch of a modern American two-storey house with light-blue wooden walls and a white door, warm light in the windows, blue evening. The globe stands at the beginning of the path, large, seen from behind, brown backpack visible, face not visible.",
         "", "The globe walks away from us up the cleared path toward the lit porch with small steps. We see only its back and the brown backpack, never its face. The camera follows slowly."),
        ("Tonight, we go looking", 6, "gt nk =c1_02_1", "đầu hành lang tối", "Pip cầm nhiệt kế đi tìm chỗ lạnh nhất nhà",
         f"The beginning of a long dim bluish hallway in a modern home. The globe stands in front, very large, facing the camera, holding {METER} in both mittens in front of its chest, dial toward us, the needle in the red half.",
         "The thermometer is already in both mittens, dial toward us.", "The globe holds the thermometer up toward the camera and gives us one determined nod."),
    ],
    "c1_06": [
        ("Imagine a house", 6, "g =c1_05_2", "trước nhà ở Michigan", "Một căn nhà bình thường giữa mùa đông tuyết dày",
         "The same modern American two-storey house with light-blue wooden walls and a white door on a snowy evening, seen wide from the garden, deep clean snow, bare trees, warm windows, soft snowfall. The globe stands in the snow in the foreground on the right, large, seen from the side, face visible, looking at the house.",
         "", "The globe points one mitten at the lit house, looking at it."),
        ("A father, his teenage", 4, "bo gai", "bàn ăn, hai bố con", "Trong nhà có hai bố con",
         f"The family's modern dining room in the evening, light-oak table with four plates of food, one warm pendant lamp. {DAD}, in a grey sweater, and {GIRL}, sit side by side at the table, facing us, forks resting on the plates.",
         "", "The girl leans her head against his shoulder with a small smile, and he tilts his head to hers."),
        ("and her grandfather, who came", 6, "ong gai =c1_05_2", "hiên nhà mùa thu", "Ông dọn về ở cùng từ mùa thu",
         f"The front porch of the light-blue house on a golden autumn afternoon, orange maple leaves on the steps, the white door open. {OLD}, in a beige cardigan, stands on the porch beside one brown suitcase. {GIRL}, in white sneakers, stands on the porch boards right in front of him, one step away, arms open.",
         "", "She steps forward and hugs him, and he puts his free arm around her back with a gentle smile, the suitcase still in his other hand."),
        ("He wears his coat", 4, "gt ong gai =c1_06_2", "bàn ăn, cạnh ông", "Ai cũng mặc áo mỏng, riêng ông mặc áo khoác",
         f"The same dining room in the evening, seen from across the table. {OLDCOAT}, sits in the middle behind a plate of food. The girl in her thin lavender sweatshirt sits on his left. The globe sits on a high stool right at his other side, shoulder to shoulder with him, its whole face above the table, looking at his coat, one mitten just next to his sleeve.",
         "The globe's mitten is right next to his navy sleeve.", "The globe touches his thick coat sleeve with its mitten and looks up at his face, worried."),
        ("he says he", 4, "ong =c1_06_4", "bàn ăn, cận mặt ông", "Ông cười hiền, xua tay bảo không sao",
         f"The same modern dining room at night, same light-oak table, pendant lamp and white open shelves behind, dark windows. Close front view across the table, nobody else in the picture, his face turned to us: {OLDCOAT}, kind face, lips closed, one hand raised open beside his face, warm lamp light.",
         "", "He smiles kindly with closed lips and gives one small wave of his open hand to say it is nothing, then lowers the hand."),
    ],
    "c1_07": [
        ("The father turns", 4, "bo =c1_01_1", "bộ chỉnh sưởi, tay vặn", "Bố vặn sưởi cao lên nữa",
         f"Evening, warm lamp light, no daylight. Close view of the same pale wall: a modern round thermostat with a dark glass face showing only one small orange flame icon. {DAD}, in a grey sweater, stands at it, seen from the side, his thumb and finger already on its metal ring.",
         "His thumb and finger already hold the metal ring of the thermostat.", "He turns the metal ring a little to the right, and the orange flame on the glass grows bigger and brighter."),
        ("The living room grows", 6, "gt gai =c1_03_3", "phòng khách ngột ngạt", "Phòng khách giờ nóng tới mức hất chăn ra",
         f"{LIVING}, very warm golden light. {GIRL}, sits on the sofa with flushed cheeks, both hands on the cream blanket over her knees. The globe sits beside her on the sofa, large, facing us, one mitten raised beside its face.",
         "Both her hands already hold the edge of the blanket.", "She pushes the blanket off her knees, too warm, and the globe waves its mitten like a fan before its face."),
        ("But at the end", 6, "gt nk =c1_07_4", "cuối hành lang", "Cùng căn nhà đó, cuối hành lang vẫn tối lạnh",
         f"{HALL}, seen from the living-room end, completely empty, no person anywhere. The globe stands in the hallway close to us, large, seen from behind and slightly from the side, brown backpack visible, holding the small round white thermometer at its side.",
         "", "The globe walks slowly away from us down the cold hallway toward the closed white door, and stops before it."),
        ("the air is as cold", 4, "gt nk =c1_07_3", "trước cửa phòng ông", "Kim nhiệt kế nằm hẳn bên lạnh",
         f"Close view in front of a closed white door in cold bluish light. The globe stands facing us, very large, holding {METER} in both mittens before its chest, dial toward us. Left half of the dial blue, right half red; the single short black needle starts at the centre and points straight left, deep into the blue half.",
         "The dial faces us; its one needle points straight left into the middle of the blue half.", "The globe looks down at the dial, then pulls its shoulders up and shivers from the cold. The thermometer stays still in its mittens and the needle stays fixed on the blue half."),
    ],
}  # fmt: skip

episode = json.loads((FILM / "tips.json").read_text(encoding="utf-8"))
before = json.loads((FILM.parent / "Nhat_Ban_04_So_Chi_Tieu" / "tips.json").read_text(encoding="utf-8"))
episode.update(cast=["_mascot/A_globe.png"], host="", frame_end=LOOK.format(PUPPET), prompt_end=WITH, globe_share=0.5, globe_gap=20)
episode["spelling"] = {"kotatsu": "koh-taht-soo", "Hakuba": "Hah-koo-bah", "Kagawa": "Kah-gah-wah", "Hokkaido": "Hoh-kigh-doh", "Nagano": "Nah-gah-noh"}
note = FILM / "tham_chieu.json"
refs = json.loads(note.read_text(encoding="utf-8")) if note.exists() else {}
for tip in episode["tips"]:
    if tip["id"] not in SCENES:
        continue
    tip["pace"] = before["tips"][0]["pace"]
    tip["takes"] = []
    for n, (on, seconds, who, place, shows, frame, ready, prompt) in enumerate(SCENES[tip["id"]], 1):
        take = {"on": on, "seconds": seconds, "place": place, "shows": shows, "frame": frame, "before": ready, "prompt": prompt}
        names = who.split()
        if "gt" in names:
            take["cast"] = ["_mascot/A_globe_tat.png"]
        if "g" not in names and "gt" not in names:
            take.update(cast=[], frame=frame + " No globe in this picture.", frame_end=LOOK.format(""), prompt_end=WITHOUT)
        elif "never its face" in prompt:
            take.update(cast=[], prompt_end=WITHOUT)
        tip["takes"].append(take)
        refs[f"{tip['id']}_{n}"] = who
(FILM / "tips.json").write_text(json.dumps(episode, ensure_ascii=False, indent=1), encoding="utf-8")
note.write_text(json.dumps(refs, ensure_ascii=False, indent=1), encoding="utf-8")
print(sum(map(len, SCENES.values())), "clip")
