import json, re, sys
from pathlib import Path
from collections import Counter
sys.path.insert(0, r"E:\CStudio")
from backend.core import tip_check as tc
W = Path(r"E:\CStudio\workspace_projects"); D = W / "Nhat_Ban_03_Bep_Ngan_Nap"
old = json.loads((W / "Nhat_Ban_02_La_Co_Vang/tips.json").read_text(encoding="utf-8"))
tips, ch, n, head = [], 0, 0, None
L = [l.strip() for l in Path(__file__).with_name("bep.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
i = 0
while i < len(L):
    if L[i].startswith("# "):
        head = [x.strip() for x in L[i][2:].split("|")]; ch += 1; n = 0; i += 1; continue
    kind, gain = [x.strip() for x in L[i].split("|", 1)]; n += 1
    t = {"id": f"c{ch}_{n:02d}"}
    if head: t |= {"chapter": head[0], "keeps": head[1]}; head = None
    tips.append(t | {"kind": kind, "gain": gain, "narration": L[i+1], "narration_vi": L[i+2], "pause": 0.25})
    i += 3
ep = {
 "title": "Never Wake Up to a Messy Kitchen Again", "country": "Nhật Bản", "topic": "mẹo giữ bếp ngăn nắp",
 "shape": "một ngày: ở trong một căn bếp từ sáu giờ rưỡi sáng bừa bộn tới sáu giờ rưỡi sáng hôm sau",
 "era": "năm 2026, đời sống hiện đại",
 "offer": "Sáng nào thức dậy bếp cũng trống và sẵn sàng, không phải mua thêm gì",
 "habit": "Cho mỗi món đồ một chỗ dễ cất, trả về chỗ sau khi dùng, và mỗi tối đưa bếp về trạng thái ban đầu",
 "wish": "Thôi cảnh cuối tuần dọn sạch, giữa tuần lại bừa",
 "rivals": "Tìm YouTube 25/12/2026: rất đông, đều là danh sách (8 Ways Kitchens in Japan Stay Minimal and Tidy; How the Japanese Keep a Small Kitchen Perfectly Organized; 10 Genius Japanese Cabinet Organizers). Mới đọc tên và mô tả, chưa xem trọn phim",
 "fresh": "Câu dặn người nấu ăn gần 800 năm tuổi đem vào bếp hôm nay, câu trả lời của ông đầu bếp già, và một căn bếp đổi dần trong một ngày mà không mua gì",
 "try_this": "Tối nay dọn một ngăn kéo gần bếp nhất, chỉ cất lại đồ dùng mỗi ngày, rồi đặt sẵn một cái cốc cho sáng mai",
 "angles": ["Câu dặn người nấu ăn của Đạo Nguyên: chọn, có câu dễ nhớ, có bí ẩn, làm được tối nay", "Danh sách mẹo và đồ tiệm 100 yên: bỏ, quá đông người làm, người Mỹ khó mua đúng món", "Miho Hamaguchi thiết kế bếp chung cư: để dành, nghiêng về lịch sử, tư liệu chưa đủ"],
 **{k: old[k] for k in ("greeting", "voice", "emotion", "follow", "tempo", "rest", "pace", "clip_sound", "cast", "frame_end", "prompt_end")},
 "spelling": {"Dogen": "Doh-ghen", "Schütte-Lihotzky": "Shoo-tuh Lee-hot-skee", "Margarete": "Mar-gah-ray-tuh", "mise en place": "meez ahn plahss"},
 "sources": ["https://terebess.hu/zen/dogen/Tenzo1.html", "https://wwzc.org/tenzo-kyokun-instructions-tenzo/", "https://higan.net/shojin/2006/03/column/", "https://yomuno.jp/posts/54985", "https://yomuno.jp/posts/56551", "https://gendai.media/articles/-/121472", "https://gendai.media/articles/-/95807", "https://tokubai.co.jp/news/articles/3916", "https://allabout.co.jp/gm/gc/1573", "https://macaro-ni.jp/52756", "https://www.lifehacker.jp/article/clean-while-you-cook/", "https://www.reading.gov.uk/adult-care/help-living-at-home/falls-prevention/home-safety/indoor-safety/kitchen/", "https://www.fdma.go.jp/publication/database/kagu/post8.html", "https://en.wikipedia.org/wiki/Frankfurt_kitchen", "https://en.wikipedia.org/wiki/Mise_en_place"],
 "tips": tips}
(D / "tips.json").write_text(json.dumps(ep, ensure_ascii=False, indent=1), encoding="utf-8")
words = sum(len(t["narration"].split()) for t in tips); m = words / 172
out = [f"# {ep['title']}", "", f"Kịch bản chờ chủ kênh duyệt. {ch} chương, {len(tips)} đoạn, {words} từ, khoảng {m:.0f} phút.", ""]
keep = ""; c = 0
for t in tips:
    if t.get("chapter"):
        if keep: out += [f"*Kéo sang chương sau: {keep}*", ""]
        c += 1; keep = t["keeps"]; out += [f"## {c}. {t['chapter']}", ""]
    out += [t["narration_vi"], "", f"> {t['narration']}", ""]
out += [f"*{keep}*", ""]
(D / "kich_ban.md").write_text("\n".join(out), encoding="utf-8")
e, a = tc.check(D, ep)
print(words, len(tips), round(m, 1), Counter(t["kind"] for t in tips))
print("LOI", [x for x in e if "không có hình" not in x]); print("NEN", a)
print("DAI", [(t["id"], len(t["narration"].split())) for t in tips if len(t["narration"].split()) > 45])
