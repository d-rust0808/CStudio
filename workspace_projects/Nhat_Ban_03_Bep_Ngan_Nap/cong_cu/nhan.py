"""nhan.py [ids]: finds small dark marks on a bright strip in the upper part of a picture (fake brand on the hood), shows them on nhan.jpg. nhan.py xoa id:k ... removes them."""
import sys,json,cv2,numpy as np
from pathlib import Path
H=Path(__file__).parent; F=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\frames"); J=H/"nhan.json"
def find(i):
    m=cv2.imread(str(F/f"{i}.png")); g=cv2.cvtColor(m,cv2.COLOR_BGR2GRAY); top=g[:900]
    base=cv2.medianBlur(top,41); d=((base.astype(int)-top>55)&(base>125)).astype(np.uint8)
    d=cv2.morphologyEx(d,cv2.MORPH_CLOSE,np.ones((5,9),np.uint8)); n,_,st,_=cv2.connectedComponentsWithStats(d); out=[]
    for x,y,w,h,a in st[1:]:
        if x>1400 and y<560 and 22<=w<=110 and 7<=h<=60 and w>1.1*h and a>90:
            r=base[max(0,y-3):y+h+3,max(0,x-10):x+w+10]
            if r.min()>120: out.append([int(v) for v in (x,y,w,h)])
    return m,out
if sys.argv[1:2]==["xoa"]:
    D=json.loads(J.read_text())
    for q in sys.argv[2:]:
        i,k=q.split(":"); x,y,w,h=D[i][int(k)]; p=F/f"{i}.png"; m=cv2.imread(str(p)); x0,y0,x1,y1=max(0,x-8),max(0,y-8),x+w+8,y+h+8
        c=m[y0:y1,x0:x1]; g=cv2.cvtColor(c,cv2.COLOR_BGR2GRAY); b=cv2.medianBlur(cv2.cvtColor(m,cv2.COLOR_BGR2GRAY),41)[y0:y1,x0:x1]
        k2=cv2.dilate(((b.astype(int)-g)>14).astype(np.uint8),np.ones((5,5),np.uint8)); z=np.zeros(m.shape[:2],np.uint8); z[y0:y1,x0:x1]=k2; cv2.imwrite(str(p),cv2.inpaint(m,z,5,cv2.INPAINT_TELEA)); print("xoa",q)
else:
    import canh3; ids=sys.argv[1:] or [f"{a}_{n}" for a,v in canh3.S.items() for n,q in enumerate(v,1) if a[1]!="1" and set(q[2].split())&{"ks","kb","kv","kd","kn","km"} and (F/f"{a}_{n}.png").exists()]; D={}; T=[]
    for i in ids:
        m,o=find(i); D[i]=o
        for k,(x,y,w,h) in enumerate(o[:6]):
            cx,cy=x+w//2,y+h//2; m2=cv2.copyMakeBorder(m,100,100,150,150,cv2.BORDER_REPLICATE); t=cv2.resize(m2[cy+100-70:cy+170,cx+150-105:cx+255],(315,210)); cv2.putText(t,f"{i}:{k}",(4,18),0,.55,(0,0,255),2); T.append(t)
    J.write_text(json.dumps(D)); print(len(T)); 
    while len(T)%7: T.append(np.zeros((210,315,3),np.uint8))
    if T: cv2.imwrite(str(H/"nhan.jpg"),np.vstack([np.hstack(T[a:a+7]) for a in range(0,len(T),7)][:12]))
