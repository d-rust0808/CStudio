"""ve.py mau [ids] | ve.py canh [ids or chapter prefixes]: Flow drawing, two lanes sharing one list. Existing files are skipped."""
import asyncio, json, sys, time
from pathlib import Path
from PIL import Image
CMD=sys.argv[1:]
ME=Path(__file__).parent; OLD=Path(r"C:\Users\lehon\AppData\Local\Temp\claude\s\464173099323\scratchpad"); sys.path[:0]=[r"E:\CStudio",str(ME),str(OLD)]; sys.argv=["flow.py","none"]
from flow import Flow, Pool, MINE
import canh3
D=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap"); M=D/"mau_nguoi"; FR=D/"frames"; GLOBE=D.parent/"_mascot/A_globe.png"; S=canh3.S
END=" Crisp clean modern digital cinema photograph, bright true colours, soft natural light, year 2026. Real people with real skin, ordinary fictional people, nobody famous. No writing, signs, logos or numbers. Clean unobstructed 16:9 frame, zero text."
MAU,WHO,PEOPLE,MR=canh3.MAU,canh3.WHO,canh3.PEOPLE,canh3.MAU_REFS
def sheet(ims):
    W=sum(m.width for m in ims); rows=[ims]
    if W>2900 and len(ims)>1:                                                 # a very long strip gets squeezed, and the globe with it
        k=min(range(1,len(ims)),key=lambda k:abs(sum(m.width for m in ims[:k])-W/2)); rows=[ims[:k],ims[k:]]
    o=Image.new("RGB",(max(sum(m.width for m in r) for r in rows),1000*len(rows)),(190,190,190))
    for j,r in enumerate(rows):
        x=0
        for m in r: o.paste(m,(x,1000*j)); x+=m.width
    return o
def panel(r):
    if r[0]=="=": m=Image.open(FR/f"{r[1:]}.png").convert("RGB"); return m.resize((m.width*1000//m.height,1000))
    m=Image.open(GLOBE if r=="g" else M/f"{r}.png").convert("RGB")
    if r in PEOPLE: w=m.width; m=m.crop((int(w*.28),0,int(w*.72),m.height))
    if r=="g": m=m.crop((0,150,m.width,1300))
    return m.resize((m.width*1000//m.height,1000))
def scene(n):
    i,k=n.rsplit("_",1); place,sec,refs,fr,act,*b=S[i][int(k)-1]; refs=refs.replace("jh co","jc").replace("th co","th tc").split(); t=""
    if refs:
        names=[WHO.get(r,"an earlier frame of our film with the same people") for r in refs]
        t="The attached picture is only a reference, in reading order, left to right and top to bottom: "+"; ".join(names)+". " if len(refs)>1 else f"The attached picture is only a reference that shows {names[0]}. "
        t+="Copy them exactly"+(" (people: same face, hair and clothes)" if set(refs)&set(PEOPLE) or any(r[0]=="=" for r in refs) else "")+", but make a new picture with a new camera position as described, one single full scene, never side by side. "
        if "g" in refs: t+="The globe is a round felt puppet about 45 cm tall, knee-high to an adult: copy its face, dark brown eyes, yellow scarf, brown backpack, white mittens and yellow boots exactly; its body is a perfectly round ball; exactly one globe. "
        else: t+="No globe in the picture. "
    t+="New picture: "+fr.replace(" No globe in this picture.","")
    if set(refs)&set(PEOPLE) and not any(w in fr for w in ("Close view","chest up","small in the wide","close view","Three neighbors","from the lawn")): t+=" The people are large in the picture, seen from about the knees up."
    if refs and set(refs)&{"co","jc","tc"}: t+=" Exactly one flag holder at this door, no second holder or bracket."
    if any(w in fr for w in ("obody there","obody near","No people","nobody there")) or (not set(refs)&set(PEOPLE) and "g" in refs): t+=" There are no people anywhere in the picture." if "man" not in fr.lower().split() else ""
    if b: t+=" Clearly visible in the picture: "+b[0]
    return refs,t+(" Small closed mouth on the globe." if "g" in refs else "")
async def lane(i,todo,kind):
    f=Flow(Pool()); p=ME/f"flow_{i}.txt"; bad=0
    if not p.exists(): p.write_text(await f.create_new_flow_project(preferred_profile_id=MINE[i]))
    u=p.read_text().strip(); f.register_profile_project_url(MINE[i],u); f.active_project_url=u
    while todo:
        n=todo.pop(0); refs,text=(MR.get(n,[]),MAU[n]) if kind=="mau" else scene(n); dest=(M if kind=="mau" else FR)/f"{n}.png"; t0=time.monotonic(); pin=None
        try:
            if refs and kind=="mau":
                for _ in range(90):
                    if all((M/f"{r}.png").exists() for r in refs): break
                    await asyncio.sleep(5)
            if refs:
                for _ in range(60):
                    if all((FR/f"{r[1:]}.png").exists() for r in refs if r[0]=="="): break
                    await asyncio.sleep(5)
                pin=ME/"ghep3"/f"{n}.png"; pin.parent.mkdir(exist_ok=True); sheet([panel(r) for r in refs]).save(pin)
            tmp=ME/"tho3"/kind/f"{n}.png"; tmp.parent.mkdir(parents=True,exist_ok=True)
            await f.generate_nano_banana_keyframe(text+END,tmp,prev_frame_path=pin,preferred_profile_id=MINE[i])
            m=Image.open(tmp).convert("RGB"); dest.parent.mkdir(exist_ok=True); m.crop((16,9,m.width-16,m.height-9)).resize((2560,1440),Image.LANCZOS).save(dest); bad=0
            print(i,n,"xong",round(time.monotonic()-t0),"s",flush=True)
        except Exception as e:
            bad+=1; print(i,n,"LOI",type(e).__name__,str(e)[:300],flush=True)
            if "timed out" in str(e) and bad in (1,2):                                # the chat of this project is stuck: go on in a new project of the same profile
                todo.append(n)
                try: u=await f.create_new_flow_project(preferred_profile_id=MINE[i]); (ME/f"flow_{i}.txt").write_text(u); f.register_profile_project_url(MINE[i],u); f.active_project_url=u; print(i,"du an moi",flush=True)
                except Exception as x: print(i,"khong tao duoc du an",str(x)[:200],flush=True)
            if bad==4 or any(w in str(e).lower() for w in ("unusual","credit","hop thoai","captcha","refused","het luot")): print("DUNG",i,flush=True); return
async def main():
    kind=CMD[0]; al=list(MAU) if kind=="mau" else [f"{i}_{k}" for i in S for k in range(1,len(S[i])+1)]
    todo=[n for n in al if (not CMD[1:] or any(n==c or (kind!="mau" and n.startswith(c+"_")) for c in CMD[1:])) and not ((M if kind=="mau" else FR)/f"{n}.png").exists()]
    print(len(todo),"anh",flush=True); await lane(0,todo,kind)   # lane 1: Google reported unusual activity, keep it resting; print("HET",flush=True)
if __name__=="__main__": asyncio.run(main())
