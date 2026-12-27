import json,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
import canh3
F=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\tips.json")
S=canh3.S
LOOK=" The year is 2026. Shot on a new digital cinema camera: crisp clean image, bright fresh true colours, soft natural light; homes, machines, phones and clothes of today, clean and well kept. Real people with real skin."
FG=LOOK+" Only the globe is a felt puppet, about 45 cm tall, lit by the same light, with a contact shadow; dark brown eyes, small closed mouth. Exactly one globe. No writing, signs, logos or numbers. 16:9."
FN=LOOK+" No writing, signs, logos or numbers. 16:9."
PT=" ONE single continuous shot: no cut, no dissolve, no change of place. The action happens one time, from start to end, at a natural pace; then everyone rests in the new pose. Nothing new appears that is not in picture 1. Smooth stabilised camera, bright clean image, real physics. People have five fingers; the globe has plain round white mittens without fingers. Nobody speaks, mouths closed. No music, no text, no writing."
PG=" Picture 1 is the first frame, picture 2 the globe character: keep faces, clothes, the globe's design and size identical."+PT
PN=" Picture 1 is the first frame: keep faces, clothes identical."+PT.replace("People have five fingers; the globe has plain round white mittens without fingers.","Five fingers.")
PB=" Picture 1 is the first frame: keep faces, clothes, the globe's design and size identical."+PT
NOREF=set((Path(__file__).parent/"noref.txt").read_text().split())
TALK=("calls out","calls one","says something","says one","talks happily","laughs")
if __name__=="__main__":
    d=json.loads(F.read_text(encoding="utf-8")); d.update(frame_end=FG,prompt_end=PG); tot=0
    ids=[t["id"] for t in d["tips"]]; assert set(S)<=set(ids)
    for t in [t for t in d["tips"] if t["id"] in S]:
        t["pause"]=.25; t["pace"]=1.0; t["takes"]=[]
        for n,(place,sec,refs,fr,act,*b) in enumerate(S[t["id"]],1):
            if "camera glides" in act: act+=" The camera moves only a little; every object stays what it is."
            if any(w in fr for w in ("obody there","obody near","No people","empty","nobody visible")): act+=" No person appears."
            k={"place":place,"seconds":sec,"frame":fr,"prompt":act}; globe="g" in refs.split()
            if not globe: k.update(cast=[],frame_end=FN,prompt_end=PN)
            elif "only its back" in act or "never its face" in act: k.update(cast=[],prompt_end=PB)
            if globe and "cast" not in k and (not any(w in act for w in ("the camera","to us","at us")) or "facing the camera" in fr or "into the camera" in fr or f"{t['id']}_{n}" in NOREF): k.update(cast=[],prompt_end=PB)
            if b: k["before"]=b[0]
            if any(w in fr for w in ("obody there","obody near")) and not globe:
                k["prompt"]=act.replace(" No person appears.",""); k["prompt_end"]=" An empty still scene from picture 1: no person, no hand and no arm ever comes into the picture. Every object stays exactly where it is and nothing new appears. ONE single continuous shot: no cut, no dissolve, no change of place. Smooth stabilised camera, bright clean image, real physics. No music, no text, no writing."
            if False: k["prompt_end"]=k.get("prompt_end",PG).replace("Nobody speaks, mouths closed. ","")
            L=(len(fr+k.get("frame_end",FG)),len(act+k.get("prompt_end",PG)))
            if max(L)>1024: print("DAI",t["id"],n,L)
            if globe!=("globe" in fr and "No globe" not in fr): print("GLOBE?",t["id"],n)
            t["takes"].append(k); tot+=sec
    F.write_text(json.dumps(d,ensure_ascii=False,indent=1),encoding="utf-8"); print(sum(len(v) for v in S.values()),"clip",tot,"giay")
