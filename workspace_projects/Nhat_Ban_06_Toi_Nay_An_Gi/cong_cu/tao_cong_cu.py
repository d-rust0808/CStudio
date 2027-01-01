"""Makes this film's tools out of film 5's (run once). Film 5's files are only read."""
import re
from pathlib import Path

HERE = Path(__file__).parent
OLD = HERE.parents[1] / "Nhat_Ban_05_Du_Bao_Trong_Nha" / "cong_cu"
OLD_ID, ID = "Nhat_Ban_05_Du_Bao_Trong_Nha", "Nhat_Ban_06_Toi_Nay_An_Gi"
for name in ("ve", "quay", "xem", "hien", "nghe", "cho"):
    text = (OLD / f"{name}5.py").read_text(encoding="utf-8").replace(OLD_ID, ID)
    text = re.sub(r"(duyet|log_quay|tuchoi|xem|ghep|tho|flow|ve|quay|hien|nghe|cho)5", r"\g<1>6", text).replace("episode 5", "episode 6").replace("flow5_2", "flow6_2")
    if name == "cho":
        text = text.replace("c[2-8]_*", "c[1-8]_*")
    if name == "ve":
        people = '''MODELS = {
    "me": SHEET.format("a white American woman about 41 with shoulder-length auburn hair tied in a loose low ponytail, a rust-red wool coat worn open over a navy and white striped shirt, dark jeans, brown ankle boots, ordinary kind tired face"),
    "be": SHEET.format("an American boy about 9 with wavy dark brown hair, light olive skin, green hooded sweatshirt, blue jeans, white sneakers, ordinary cheerful face"),
    "bo": SHEET.format("a Latino American man about 43 with short wavy black hair and light stubble, denim shirt over a white T-shirt, tan trousers, brown shoes, ordinary kind face"),
}
WHO = {
    "me": "the mother of our film",
    "be": "her nine-year-old son",
    "bo": "her husband",
    "g": "our host, a felt globe puppet",
    "gt": "our host, a felt globe puppet, in its cream indoor socks",
}
'''
        text, count = re.subn(r"MODELS = \{.*?\n\}\nWHO = \{.*?\n\}\n", lambda _: people, text, flags=re.S)
        assert count == 1
    (HERE / f"{name}6.py").write_text(text, encoding="utf-8")
    print(name, "con so 5:", re.findall(r"\w*5\.(?:txt|py)|\w+5_2\S*", text))
