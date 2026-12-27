import re,sys
from pathlib import Path
p=Path(__file__).parent/"sua_ve.py"; t=p.read_text(encoding="utf-8-sig")
a=t.index('"c5_02_3": ('); b=t.index("\n",a)
t=t[:a]+'"c5_02_3": (0, lambda: [im("c5_02_3")], EDIT + "both red balls now lie side by side at the bottom of the glass bowl. The mitten is empty and rests relaxed on the rim of the bowl. The globe looks down at the bowl. Exactly two red balls, both in the bowl, none in the mitten, none in the tray."),'+t[b:]
p.write_text(t,encoding="utf-8")
