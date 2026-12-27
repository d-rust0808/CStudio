import cv2,numpy as np,sys
from sua4 import *
def zoom(out,**Z):
    R=[]
    for i,(x,y,z) in Z.items():
        c=cv2.VideoCapture(str(D/"clips"/f"{i}.mp4")); n=int(c.get(7)); r=[]
        for f in (0,.33,.5,.66,.97):
            c.set(1,int(n*f)); m=c.read()[1]; h,w=m.shape[:2]; ww,hh=int(w/z),int(h/z); X=int(max(0,min(w-ww,x*w-ww/2))); Y=int(max(0,min(h-hh,y*h-hh/2))); q=cv2.resize(m[Y:Y+hh,X:X+ww],(512,288)); cv2.putText(q,f"{i} {n*f/c.get(5):.1f}",(5,18),0,.55,(0,0,255),2); r.append(q)
        R.append(np.hstack(r))
    cv2.imwrite(str(H/out),np.vstack(R))
if __name__=="__main__":
    fr=json.loads((D/"tips.json").read_text(encoding="utf-8")); f=[k for t in fr["tips"] if t["id"]=="c2_02" for k in t["takes"]][1]["frame"].replace(" No globe in this picture.","")
    print(f); re("c2_02_2",frame=f+" Her reddish-brown hair is tied back in a low ponytail exactly as in the reference."); reject("c2_02_2")
    approve("c2_01_2","c2_03_1","c2_03_3","c2_03_4","c2_05_1","c2_05_2","c3_01_2")
    zoom("z2.jpg",c8_05_1=(.5,.75,2),c8_01_3=(.38,.42,3),c8_06_1=(.45,.6,2),c8_03_2=(.68,.62,2),c8_06_2=(.7,.4,1.8))
