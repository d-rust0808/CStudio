import re,shutil
from pathlib import Path
H=Path(__file__).parent; D=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_02_La_Co_Vang")
KU="A small seaside village of today in southern Japan, bright morning: neat light-coloured family houses with blue-grey tiled roofs on the left side, a paved footpath along them, on the right a low white sea wall and the calm blue sea"
CH="A quiet housing estate of today in a flat Japanese city, sunny morning: low four-storey cream apartment buildings with pale green steel ground-floor doors, clipped lawns, young trees, a wide paved footpath, no cars"
N={
"c4_06_1":f''' ("trẻ con đi học, làng ven biển", 6, "co", f"{KU}. Beside the house doors hang plain yellow cloth flags on thin sticks. Three Japanese schoolchildren about 9 in simple clothes with firm leather school backpacks in red, black and blue walk on the footpath close to the house walls, far from the road, seen from the front.{{NG}}", "They walk on the footpath along the houses and look at the flags beside the doors."),''',
"c4_06_2":f''' ("bé gái nhìn lá cờ bên biển", 4, "=c4_06_1 co", "Close view: a Japanese schoolgirl about 9 with short black hair, a white polo shirt and a red school backpack, seen from the side on a footpath; behind her, out of focus, a light house wall with one plain yellow flag beside the door and a strip of blue sea.{{NG}}", "She turns her head to the yellow flag and smiles, content."),'''.replace('"Close view: a','f"Close view: a').replace("{{NG}}","{NG}"),
"c4_07_1":f''' ("đi chợ, cờ vẫn treo, làng ven biển", 6, "=c4_06_1 co", f"{KU}. In front a shut house door with one plain yellow flag beside it. An older Japanese woman in a light coat with a cloth shopping bag stands on the footpath close to the houses, seen from behind.{{NG}}", "She walks away from us along the footpath with her bag. The yellow flag stays beside the shut door. The camera stands still."),''',
"c5_02_2":f''' ("gọi trước cửa chung cư", 6, "k", f"{CH}. One shut pale green door on the ground floor, on the wall beside it a small empty white holder. {{K}}, stands before the door, seen from the side, one hand beside his mouth.{{NG}}", "He calls out one short word toward the shut door, then lowers his hand and listens."),''',
"c5_02_3":f''' ("đi báo người phụ trách, sân chung cư", 4, "k =c5_02_2", f"{CH}. {{K}}, walks quickly along the paved footpath between the buildings, seen from the side, serious, looking ahead.{{NG}}", "He walks quickly along the footpath to the right, looking ahead."),''',
"c5_03_1":f''' ("kêu hàng xóm, sân chung cư", 4, "k =c5_02_2", f"{CH}. {{K}}, stands on the footpath before a shut pale green door, seen from the side, his face turned to the other doors, both hands beside his mouth.{{NG}}", "He calls one loud word along the building and lets his hands sink."),''',
"c5_03_2":f''' ("hàng xóm chạy tới, sân chung cư", 6, "=c5_02_2", f"{CH}. Three neighbors stand at their open pale green doors in a row: a Japanese woman about 50 in a white apron, a young man in a red pullover, an older man in a beige vest, all looking to the left.{{NG}}", "All three step out and hurry along the footpath to the left, looking ahead, concerned."),''',
}
A={ # only the action changes
"c2_04_2":"The globe keeps both arms down at its sides. It looks at the button, then slowly looks up at us, sad. Nobody touches the button.",
"c1_01_2":"The phone trembles a little on the counter. Its screen stays softly and evenly lit; no glow and no light falls on the wood around it. The camera stands still.",
"c2_02_3":"The fingers hold the white pen firmly like a pencil the whole time and draw one short line on the empty screen.",
}
REF={"c5_01_1":"=c4_08_2"}
files={f:(H/f).read_text("utf-8-sig") for f in ("canh2a.py","canh2b.py")}
def edit(i,fn):
    b,n=i[:5],int(i[6:])
    for f,t in files.items():
        m=re.search(r'"%s": \[\n(.*?)\n\],'%b,t,re.S)
        if not m: continue
        L=m.group(1).split("\n"); k=[q for q,l in enumerate(L) if l.startswith(" (")]; e=k[n] if n<len(k) else len(L)
        old="\n".join(L[k[n-1]:e]); new=fn(old); assert new!=old,i
        L[k[n-1]:e]=[new]; files[f]=t[:m.start(1)]+"\n".join(L)+t[m.end(1):]; return
    raise SystemExit(i)
for i,v in N.items(): edit(i,lambda o:v)
S=r'"(?:[^"\\]|\\.)*"'
def act(v):
    def g(o):
        q=list(re.finditer(S,o)); k=3 if len(q)>=4 else len(q)-1   # place, refs, frame, action[, before]
        print(o[q[k].start():q[k].end()]); return o[:q[k].start()]+'"'+v+'"'+o[q[k].end():]
    return g
for i,v in A.items(): edit(i,act(v))
for i,v in REF.items():
    def g(o):
        q=list(re.finditer(S,o)); return o[:q[1].end()-1]+" "+v+o[q[1].end()-1:]
    edit(i,g)
for f,t in files.items(): compile(t,f,"exec"); (H/f).write_text(t,encoding="utf-8")
p=H/"duyet.txt"; w=p.read_text("utf-8-sig").split(); gone=set(N)|set(REF)
p.write_text(" ".join(x for x in w if x not in gone)+"\n",encoding="ascii")
for i in gone: shutil.move(D/"frames"/f"{i}.png",H/"bo"/f"{i}_pho.png")
for i in gone|set(A): shutil.move(D/"clips"/f"{i}.mp4",H/"bo"/"clip"/f"{i}_cu.mp4")
