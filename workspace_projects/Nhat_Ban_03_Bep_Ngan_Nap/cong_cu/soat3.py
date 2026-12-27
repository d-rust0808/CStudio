import json
from pathlib import Path
from backend.core import tip_check as c
D=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap"); e=json.loads((D/"tips.json").read_text(encoding="utf-8"))
E,A=c.check(D,e); print("LOI",*[x for x in E],sep="\n "); print("NEN",*A,sep="\n ")
