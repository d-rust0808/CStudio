import re
from pathlib import Path
H=Path(__file__).parent; N="Nhat_Ban_03_Bep_Ngan_Nap"
v=(H/"ve.py").read_text(encoding="utf-8")
v=v.replace("import canh2a, canh2b","import canh3").replace("Nhat_Ban_02_La_Co_Vang",N).replace("S={**canh2a.S,**canh2b.S}","S=canh3.S")
a=v.index('P=" Character'); b=v.index("def sheet(ims)")
v=v[:a]+"MAU,WHO,PEOPLE,MR=canh3.MAU,canh3.WHO,canh3.PEOPLE,canh3.MAU_REFS\n"+v[b:]
v=v.replace('{"jc":["jh"],"co":["jc"]}','MR').replace('"tho"','"tho3"').replace('"ghep"','"ghep3"')
v=v.replace('if refs:\n                for _','if refs and kind=="mau":\n                for _ in range(90):\n                    if all((M/f"{r}.png").exists() for r in refs): break\n                    await asyncio.sleep(5)\n            if refs:\n                for _')
v=v.replace('u=(p if p.exists() else OLD/f"flow_{i}.txt").read_text().strip(); f.register_profile_project_url(MINE[i],u); f.active_project_url=u; bad=0',
 'bad=0\n    if not p.exists(): p.write_text(await f.create_new_flow_project(preferred_profile_id=MINE[i]))\n    u=p.read_text().strip(); f.register_profile_project_url(MINE[i],u); f.active_project_url=u')
(H/"ve3.py").write_text(v,encoding="utf-8")
for n in ("quay","soi","cat"):
    t=(H/f"{n}.py").read_text(encoding="utf-8").replace("Nhat_Ban_02_La_Co_Vang",N).replace("log_quay","log_quay3").replace("duyet.txt","duyet3.txt").replace("tuchoi","tuchoi3").replace("tam.json","tam3.json")
    if n=="cat":
        t=re.sub(r'C\["c7_04_2"\].*\n',"",t); t=re.sub(r"USE=\{.*\}","USE={}",t); t=re.sub(r"WHOLE=\{.*\}","WHOLE={}",t); t=t.replace('for t in d["tips"]:\n    need','for t in [t for t in d["tips"] if t.get("takes")]:\n    need').replace('for t in d["tips"])','for t in d["tips"] if t.get("shots"))')
    (H/f"{n}3.py").write_text(t,encoding="utf-8")
g=(H/"gop.py").read_text(encoding="utf-8").replace("import canh2a,canh2b","import canh3").replace("Nhat_Ban_02_La_Co_Vang",N).replace("S={**canh2a.S,**canh2b.S}","S=canh3.S").replace('for t in d["tips"]:\n','for t in [t for t in d["tips"] if t["id"] in S]:\n').replace('print("thieu",set(ids)-set(S),"thua",set(S)-set(ids))','assert set(S)<=set(ids)')
(H/"gop3.py").write_text(g,encoding="utf-8")
