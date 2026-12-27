"""cat.py: shots of the film. Every take once, in order; a long one is cut in two, wide then close."""
import json,sys
from pathlib import Path
F=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\tips.json"); V=F.parent/"voice"; H=Path(__file__).parent
C={k:tuple(v) for k,v in json.loads((H/"tam3.json").read_text()).items()} if (H/"tam3.json").exists() else {}
# good parts of a take: list of (from, to)
USE={"c1_02_2":[(0,2.6)],"c3_05_3":[(0,4.5)],"c4_08_2":[(0,2.2)],"c7_01_2":[(0,2.6)]}
WHOLE={}
ONE={"c7_07_3","c2_07_3"}   # long takes that must stay whole
def look(x,y,z): return [z]+[round(min(1,max(0,(v*z-.5)/(z-1))),3) for v in (x,y)]
d=json.loads(F.read_text(encoding="utf-8")); long=[]; bad=0
for t in [t for t in d["tips"] if t.get("takes")]:
    need=json.loads((V/f"{t['id']}.json").read_text(encoding="utf-8"))[-1][1]+.12+t.get("pause",.25)
    P=[[f"{t['id']}_{n}",a,b] for n,k in enumerate(t["takes"],1) for a,b in USE.get(f"{t['id']}_{n}",[(0,k["seconds"])])]
    spare=sum(b-a for _,a,b in P)-need
    while spare>.03:
        p=max(P,key=lambda p:p[2]-p[1]); cut=min(spare,.1); p[2]=round(p[2]-cut,2); spare-=cut
    s=[]
    for i,a,b in P:
        if i in ONE: s.append([i,a,b])
        elif b-a>4.3:
            if i not in C: long.append(i)
            m=round(a+(b-a)*.52,2); s+=[[i,a,m],[i,m,b]+look(*C.get(i,(.5,.48,1.25)))]
        else: s.append([i,a,b]+(look(*WHOLE[i]) if i in WHOLE else []))
    t["shots"]=s; t["pace"]=1.0
    if spare<-.05: bad+=1; print("ngan",t["id"],round(spare,2),"cham",round(need/(need+spare),2))
F.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding="utf-8")
print("canh cat:",sum(len(t["shots"]) for t in d["tips"] if t.get("shots")),"| can tam cho",len(long),*long)



