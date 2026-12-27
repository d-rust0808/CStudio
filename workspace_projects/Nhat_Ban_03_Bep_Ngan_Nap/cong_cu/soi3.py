"""soi.py f|c out.jpg ids...: sheet of frames (3 across) or clips (5 moments a row)"""
import sys
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
D=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap"); k,out,*ids=sys.argv[1:]; f=ImageFont.truetype("arial.ttf",20)
if k=="f":
    ids=[i for i in ids if (D/"frames"/f"{i}.png").exists()]; w,h=640,360; o=Image.new("RGB",(w*3,(h+24)*((len(ids)+2)//3)),"white"); d=ImageDraw.Draw(o)
    for n,i in enumerate(ids): x,y=n%3*w,n//3*(h+24); o.paste(Image.open(D/"frames"/f"{i}.png").convert("RGB").resize((w,h)),(x,y+24)); d.text((x+5,y+1),i,fill="black",font=f)
else:
    import cv2
    ids=[i for i in ids if (D/"clips"/f"{i}.mp4").exists()]; w,h=400,225; o=Image.new("RGB",(w*5,(h+3)*len(ids))); d=ImageDraw.Draw(o)
    for r,i in enumerate(ids):
        v=cv2.VideoCapture(str(D/"clips"/f"{i}.mp4")); n=int(v.get(7))
        for q in range(5):
            v.set(1,min(n-2,int(q*(n-2)/4))); ok,m=v.read()
            if ok: o.paste(Image.fromarray(cv2.cvtColor(m,cv2.COLOR_BGR2RGB)).resize((w,h)),(q*w,r*(h+3)))
        d.text((6,r*(h+3)+4),i,fill="yellow",font=f,stroke_width=2,stroke_fill="black")
o.save(S:=Path(__file__).parent/out,quality=86); print(ids)
