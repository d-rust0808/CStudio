"""to.py out.jpg ids: large pictures, 2 across, 1000 px"""
import sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
D=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap"); out,*ids=sys.argv[1:]; ids=[i for i in ids if (D/"frames"/f"{i}.png").exists()]; f=ImageFont.truetype("arial.ttf",26)
o=Image.new("RGB",(2000,563*((len(ids)+1)//2))); d=ImageDraw.Draw(o)
for n,i in enumerate(ids): x,y=n%2*1000,n//2*563; o.paste(Image.open(D/"frames"/f"{i}.png").convert("RGB").resize((998,561)),(x,y)); d.text((x+8,y+5),i,fill="yellow",font=f,stroke_width=2,stroke_fill="black")
o.save(Path(__file__).parent/out,quality=88)
