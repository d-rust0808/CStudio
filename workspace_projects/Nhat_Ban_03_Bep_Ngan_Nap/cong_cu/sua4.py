"""sua4.py: helper. re(id, refs=None, frame=None, act=None, before=None, sec=None) stores replacements in sua4.json, read by canh4 at the end; reject(ids) moves pictures and clips to loai3."""
import json,shutil,time
from pathlib import Path
H=Path(__file__).parent; J=H/"sua4.json"; D=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap")
def re(i,**k):
    d=json.loads(J.read_text(encoding="utf-8")) if J.exists() else {}; d[i]={**d.get(i,{}),**k}; J.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding="utf-8")
def reject(*ids,frames=True):
    (H/"loai3").mkdir(exist_ok=True)
    for i in ids:
        for p in ([D/"frames"/f"{i}.png"] if frames else [])+[D/"clips"/f"{i}.mp4"]:
            if p.exists(): shutil.move(p,H/"loai3"/f"{i}_{int(time.time())}{p.suffix}")
def approve(*ids):
    p=H/"duyet3.txt"; w=[x for x in p.read_text(encoding="utf-8-sig").split() if x!="HET"]; p.write_text(" ".join(w+[i for i in ids if i not in w]),encoding="utf-8")
