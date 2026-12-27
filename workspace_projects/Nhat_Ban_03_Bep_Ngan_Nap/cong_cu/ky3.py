import cv2,numpy as np
from pathlib import Path
C=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\clips"); R=[]
def row(n,ts):
    v=cv2.VideoCapture(str(C/f"{n}.mp4")); f=v.get(5); r=[]
    for t in ts:
        v.set(1,int(t*f)); ok,m=v.read(); m=cv2.resize(m,(330,186)) if ok else np.zeros((186,330,3),np.uint8); cv2.putText(m,f"{n} {t}",(5,18),0,.5,(0,255,255),1); r.append(m)
    R.append(np.hstack(r))
row("c1_02_2",[0,.8,1.6,2.4,3,3.6]); row("c1_01_3",[0,.7,1.4,2.1,2.8,3.6]); row("c1_06_1",[0,1.2,2.4,3.6,4.8,5.8]); row("c1_04_3",[0,.7,1.4,2.1,2.8,3.6]); row("c1_05_3",[0,.7,1.4,2.1,2.8,3.6]); row("c1_05_1",[0,1.2,2.4,3.6,4.8,5.8])
cv2.imwrite(__file__[:-3]+".jpg",np.vstack(R))
