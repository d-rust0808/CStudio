import asyncio, sys, time
sys.path.insert(0, r"E:\CStudio"); sys.stdout.reconfigure(encoding="utf-8")
from backend.core.tip_film import TipFilm
t=time.monotonic()
asyncio.run(TipFilm("Nhat_Ban_03_Bep_Ngan_Nap", lambda m: print(f"+{time.monotonic()-t:.0f}s {m}", flush=True), 1).voices())

