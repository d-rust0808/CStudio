"""quay.py: films frames named in duyet3.txt on every free Telegram account until the list says HET. A refused order is never sent again."""
import asyncio, sys, time
from pathlib import Path
sys.path.insert(0, r"E:\CStudio")
from backend.config import CONFIG
from backend.core.tip_film import TipFilm, orders, takes
from backend.providers.bot_studio import BotStudios, Refused
S=Path(__file__).parent; ID="Nhat_Ban_03_Bep_Ngan_Nap"; D=CONFIG.workspace_root/ID; tried={}; row=0
log=open(S/"log_quay3.txt","a",encoding="utf-8")
def say(m): print(f"{time.strftime('%H:%M:%S')} {m}",file=log,flush=True)
async def one(studio,i):
    global row
    film=TipFilm(ID,say); tip=next(t for t in [k for p in film.tips for k in takes(p)] if t["id"]==i)
    cast=[CONFIG.workspace_root/n for n in tip.get("cast",film.episode.get("cast",[]))]
    text=orders(film.episode,tip)[1]; key=(i,text)
    if key in tried and tried[key]>=2: return
    try: await studio.make("video",text,film.clip(tip),[D/"frames"/f"{i}.png",*cast],tip["seconds"]); row=0
    except Refused as e:
        tried[key]=9; row+=1; say(f"TUCHOI {i}: {e}"); (S/"tuchoi3.txt").open("a",encoding="utf-8").write(f"{i}\t{hash(text)}\n"); bad.add(i)
    except Exception as e:
        tried[key]=tried.get(key,0)+1; row+=1; say(f"LOI {i}: {str(e) or type(e).__name__}")
        if tried[key]>=2: bad.add(i)
bad=set()
async def main():
    busy={}
    async with BotStudios(say) as studio:
        while True:
            for i in [i for i,t in busy.items() if t.done()]: del busy[i]
            if row>=4: say("DUNG: loi 4 lan lien"); break
            want=(S/"duyet3.txt").read_text(encoding="utf-8-sig").split(); redo=set(w[1:] for w in want if w[0]=="+")   # +id: reworded after a refusal
            for i in redo&bad: bad.discard(i)
            todo=[i for i in want if i[0]!="+" and i!="HET" and i not in busy and i not in bad and not (D/"clips"/f"{i}.mp4").exists() and (D/"frames"/f"{i}.png").exists()]
            for i in todo[:max(0,studio._lanes-len(busy))]: busy[i]=asyncio.create_task(one(studio,i))
            if not busy and not todo and "HET" in want: break
            await asyncio.sleep(3)
        await asyncio.gather(*busy.values())
    say("HET VIEC")
asyncio.run(main())
