"""Scenes of film 3: (place, seconds, references, first picture, action, what must already be true)."""
W = "the woman, about 38, in her light blue robe over a white T-shirt, dark grey trousers and mustard yellow socks"
WS = "the woman, about 38, with her hair tied back, in a plain dark green T-shirt and blue jeans"
J = "the Japanese man, about 45, in a grey sweatshirt and a plain navy apron"
KB = "The woman's American kitchen exactly as in the reference, untidy"
KS = "The woman's American kitchen exactly as in the reference, perfectly clean, every counter empty except the black coffee machine"
JK = "The very small Japanese apartment kitchen exactly as in the reference"
TK = "A bright, clean, present-day Japanese temple kitchen: pale wooden counter, smooth white plaster wall, big window, morning light"
YD = "A sunny Japanese courtyard paved with smooth pale grey square tiles, white plaster wall far behind, strong midday sun, hard short shadows"
S = {
"c1_01": [
 ("bếp nhà bừa, sáng", 6, "w kb", f"{KB}, soft early morning light. {W} stands inside the one open doorway in the left wall, seen whole body in a wide view, arms hanging down, sleepy face, lips closed, looking towards the counter. The left wall has exactly one doorway, the one she stands in; no second doorway. No globe in this picture.",
  "She walks a few slow steps to the right along the counter and stops beside the black frying pan. Her face and body stay turned to the side, towards the counter; she never turns to the camera. The camera stands still."),
 ("bếp nhà bừa, sáng", 4, "w kb", f"{KB}. The black frying pan with traces of last night's sauce stands on the counter right in front of the black coffee machine and takes the place of the cup. {W} stands behind the counter at the right, one empty white mug in her raised right hand, looking down at the pan. No globe in this picture.",
  "She lowers the raised mug only a little, still close to her own body, stops, and looks at the pan with a small sigh. The mug never touches the counter and never comes near the coffee machine; it stays in her hand in the air. The camera stands still.",
  "the pan already stands on the counter directly in front of the coffee machine; the empty mug is already in her hand."),
 ("bếp nhà bừa, bồn rửa", 4, "w kb", f"{KB}. High close view looking steeply down over the shoulder of the woman into the steel sink, which fills the lower half of the picture: it is full to the rim with dirty plates, bowls and glasses under the tap, not one free spot. At the right edge, out of focus, her shoulder in the light blue robe, her wavy brown hair, and her hands holding the black frying pan by its handle above the counter beside the sink. No globe in this picture.",
  "She lowers the pan a little towards the sink and stops, because there is no free space. The pan stays in her hands.",
  "both of her hands already hold the handle of the pan; the sink is already full."),
],
"c1_02": [
 ("bếp nhà bừa, sáng", 4, "w kb", f"{KB} and softly blurred behind her. {W}, chest up, facing the camera but looking down at the counter, tired eyes, lips closed. No globe in this picture.",
  "She closes her eyes for a moment, breathes out slowly through her nose, and opens them. The camera moves in very slowly."),
 ("bếp nhà sạch, trưa thứ Bảy", 6, "w2 ks", f"{KS}, bright midday sun. {WS} stands at the counter, seen from the waist up from the side, her right hand flat on a folded yellow cloth at the left end of the empty white counter. No globe in this picture.",
  "She wipes the counter one time, in one long smooth stroke forward away from her body along the counter, and stops there with her hand resting on the cloth.",
  "her hand already lies flat on the yellow cloth on the counter."),
 ("bếp nhà sạch, trưa thứ Bảy", 4, "ks", f"{KS}, bright midday sun. Close low view just above the empty white stone counter, looking along it towards the empty shining steel sink, the tap and the window; the sun makes a soft bright reflection on the stone. Nobody there. No globe in this picture.",
  "The soft reflection of the sun on the stone grows slowly a little brighter. The camera moves forward only a very little. The view stays the same."),
 ("bếp nhà bừa, tối thứ Ba", 4, "w2 kb", f"{KB}, evening, dark blue outside the window, the warm ceiling light is on. {WS} stands in the doorway at the left, seen whole body in a wide view, one hand on the door frame, looking at the untidy counter. No globe in this picture.",
  "Her hand slides down from the door frame and her head tilts a little to one side as she looks at the kitchen. She stays where she is."),
],
"c1_03": [
 ("bếp nhà bừa, sáng", 4, "w kb", f"{KB}. {W} leans with her back against the counter, seen from the knees up from the front, holding one white mug in both hands at her chest, looking away to the side, thoughtful. No globe in this picture.",
  "She slowly turns her head and looks over her shoulder at the untidy counter behind her."),
 ("bếp Nhật nhỏ, tối", 6, "j jk", f"{JK}, evening outside the window, bright clean white light under the upper cabinets. {J} stands at the flat glass stove, seen from the side from the knees up. A small steel pot steams on the stove. He holds a pale wooden ladle right above the open pot, his other hand on the pot's handle. No globe in this picture.",
  "He lowers the bowl of the ladle down into the soup in the pot and holds it still there. Soft steam rises.",
  "the ladle is already in his hand, its bowl right above the open pot."),
 ("bếp Nhật nhỏ, sáng", 4, "jk", f"{JK}, early morning, pale golden sunlight falls through the window across the completely empty counter. Nobody there. No globe in this picture.",
  "The golden patch of sunlight on the counter grows slowly a little brighter. The camera stands completely still. Walls, window and counter stay exactly as they are."),
],
"c1_04": [
 ("bếp chùa Nhật nay, vo gạo", 4, "", f"{TK}. Close view of a wide steel bowl with white rice under clear water on the pale wooden counter. The two hands of an old Japanese monk with dark grey cotton sleeves rest in the bowl, fingers in the rice. Only hands and sleeves are visible, no face. No globe in this picture.",
  "The hands turn the rice gently one time in the clear water and come to rest.",
  "both hands are already inside the bowl, in the rice and water."),
 ("bếp chùa Nhật nay, nồi", 4, "", f"{TK}. Close view of one big black iron pot with a thick pale wooden lid on a clean modern stove, a little white steam at the edge of the lid. Nobody there. No globe in this picture.",
  "White steam rises softly from the edge of the lid. The camera moves in very slowly."),
 ("bếp chùa Nhật nay, vá gỗ", 4, "g", f"{TK}. Three pale wooden ladles hang in a neat row from a wooden rail on the white wall. The floor is smooth grey stone, as in a real temple kitchen. Below the ladles the globe character stands on the stone floor, seen from the side, large in the picture, looking up at the ladles, both mittens down.",
  "The globe slowly lifts its face a little higher towards the ladles. The ladles hang still."),
 ("bếp chùa Nhật nay, cuốn sách", 6, "g", f"{TK}. One small thin old Japanese book with a plain dark blue cloth cover, closed, without any writing, lies on a pale wooden table. The globe character stands right behind the table, facing the camera, looking down at the book, both mittens resting on the table; the table hides everything of it below the scarf, no boots visible. Close view.",
  "The globe looks at the book, then raises its eyes and looks at the camera with a small closed smile. The book stays closed and still."),
],
"c1_05": [
 ("bếp nhà bừa, sáng", 6, "g kb", f"{KB}, bright morning light. The globe character stands on the light oak floor in the middle of the kitchen, facing the camera, seen whole body at its own eye level, large in the picture, its right mitten already raised beside its head. The untidy counter is high behind it. Nobody else there.",
  "The globe waves to us one time with its raised mitten, then lowers it to its side and looks at the camera with a small closed smile."),
 ("bếp nhà bừa, sáng", 4, "g w kb", f"{KB}, bright morning light. {W} stands at the counter at the right, seen from the front, holding one white mug in both hands. The globe character stands on the oak floor at the left, knee-high to her, looking up at her. Both whole bodies in a wide view. The oak floor is clean and free, nothing lies on it.",
  "The woman turns her head, looks down at the globe and smiles with closed lips. The globe looks up at her."),
 ("bếp nhà bừa, sáng", 4, "g kb", f"{KB}, bright morning light. The globe character stands on a white wooden stool in front of the untidy counter, seen from behind and slightly from the side, its brown backpack towards us, looking at the pan and the dirty dishes in front of it.",
  "The globe slowly turns its head from the left to the right, looking along the untidy counter, and stops."),
],
"c1_06": [
 ("sân phơi nấm, nắng trưa", 6, "", f"{YD}. Close view, low above the tiles: a flat round bamboo tray with rows of brown shiitake mushrooms. The hand of a very old man, wrinkled, with a wide dark grey cotton sleeve, holds one mushroom just above an empty place in the last row. Only the hand and sleeve are visible, no face. No globe in this picture.",
  "The old hand slowly lowers the mushroom into the empty place, lets go of it, and draws back out of the picture.",
  "the mushroom is already between his fingers, right above the one empty place on the tray."),
 ("sân phơi nấm, nắng trưa", 4, "", f"{YD}. A thin bamboo walking stick leans against the white plaster wall, its sharp shadow beside it. On the hot tiles in front stand three flat round bamboo trays full of brown mushrooms. The air shimmers with heat. Nobody there. No globe in this picture.",
  "The camera glides slowly forward over the trays of mushrooms towards the bamboo stick. Heat shimmers above the tiles."),
 ("sân phơi nấm, nắng trưa", 6, "g", f"{YD}. One flat round bamboo tray full of brown mushrooms lies on the tiles. The globe character stands beside it, seen from the front, whole body, its left mitten raised above its eyes as a shade against the sun, looking up at the sky.",
  "The globe lowers its mitten from its eyes, and looks down at the mushrooms beside it, thoughtful."),
],
}
P = " Character reference photo: the person stands upright and relaxed in the middle, seen from the front from the knees up, both arms down, friendly calm face, lips closed, plain light grey studio background, even light. Exactly one person."
KIT = "A real modern American family kitchen: smooth pale blue-grey cabinets with thin brass handles, a long white stone counter along the back wall with a steel sink under a wide window with a white frame, trees and a garden outside, a black gas stove with a steel hood at the right, one plain black coffee machine on the counter at the left of the sink, white tiles on the wall, light oak floor, one white wooden stool, an open doorway without a door at the far left."
MAU = {
 "w": "An ordinary white American woman about 38 with shoulder-length wavy light brown hair, a few freckles, grey-green eyes, a soft light blue cotton robe tied over a white T-shirt, dark grey trousers." + P,
 "w2": "The attached picture is a character of our film. The same woman, same face, same age, same hair colour, now with her hair tied back in a low ponytail, in a plain dark green T-shirt and blue jeans." + P,
 "j": "An ordinary Japanese man about 45 with short black hair, a little grey at the temples, a kind face, a plain grey sweatshirt and a plain navy blue apron over it, dark trousers. No glasses." + P,
 "ks": KIT + " Perfectly clean, the counters are empty except the coffee machine, the sink is empty. Bright daylight. Nobody there. Wide view of the whole kitchen, straight on.",
 "kb": "The attached picture is a frame of our film. Make exactly the same picture of the same kitchen with the same camera position, furniture and walls, but now it is untidy after last night's dinner: a black frying pan with traces of sauce stands on the counter directly in front of the black coffee machine; the steel sink is full to the rim with dirty plates, bowls and glasses; beside it a cutting board with onion skins, an open oil bottle without a label, two pots, a colander and a crumpled kitchen towel. Early morning light. Nobody there.",
 "jk": "A real very small, newly built Japanese city apartment kitchen of the year 2026: one short straight counter, about two metres long, white stone top, with a small steel sink with a slim matte black tap at the left and a flat black glass stove at the right, handle-free pale ash wood cabinets below, matte white cabinets above with a thin light strip under them, a small window over the sink with a view of a green tree, pale wooden floor, one pale wooden ladle and one small steel pan hanging on a slim black rail. Bright neutral daylight, fresh and new. The counter is completely empty and clean. Nobody there. Wide view of the whole little kitchen from the room.",
}
MAU["sua12"] = "The attached picture is a frame of our film. Make exactly the same picture: same camera position, same woman, same mug in her raised hand, same black coffee machine, same black frying pan in front of it, same dishes and light. Change only this: remove the strange yellow-brown thing lying on the floor beside the cabinets in the background; there is only clean empty oak floor and plain cabinet doors."
MAU_REFS = {"sua12": ["cu12"], "w2": ["w"], "kb": ["ks"]}
WHO = dict(w="the woman in her morning robe", w2="the same woman in day clothes", j="the Japanese man", ks="her kitchen when it is clean", kb="her kitchen when it is untidy", jk="the small Japanese kitchen", g="the globe character")
PEOPLE = "w w2 j".split()

import canh4
S.update(canh4.S); MAU.update(canh4.MAU); MAU_REFS.update(canh4.MAU_REFS); WHO.update(canh4.WHO); PEOPLE += canh4.PEOPLE

