import json
from pathlib import Path
from backend.core.tip_film import rest_after_sentences
D=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap"); f=D/"tips.json"; e=json.loads(f.read_text(encoding="utf-8")); e["rest"]=.95
f.write_text(json.dumps(e,ensure_ascii=False,indent=1),encoding="utf-8")
for t in e["tips"][:6]: rest_after_sentences(D/"voice"/f"{t['id']}.mp3",t["narration"],.95)
