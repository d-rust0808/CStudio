import cv2,numpy as np,subprocess,sys
from sua4 import *
L=subprocess.run([sys.executable,str(H/"cat3.py")],capture_output=True,text=True,encoding="utf-8").stdout.split("can tam cho")[1].split()[1:]
c=[]
for i in L:
    p=D/"clips"/f"{i}.mp4"
    if not p.exists(): c.append(np.zeros((270,480,3),np.uint8)); continue
    v=cv2.VideoCapture(str(p)); n=int(v.get(7)); v.set(1,int(n*.75)); m=cv2.resize(v.read()[1],(480,270))
    for k in range(1,10):
        w=2 if k==5 else 1; cv2.line(m,(48*k,0),(48*k,270),(0,255,255),w if k==5 else 1) if k%2==1 or k==5 else None; cv2.line(m,(0,27*k),(480,27*k),(0,255,255),1) if k%2==1 else None
    cv2.putText(m,i,(4,20),0,.65,(0,0,255),2); c.append(m)
while len(c)%4: c.append(np.zeros((270,480,3),np.uint8))
R=[np.hstack(c[k:k+4]) for k in range(0,len(c),4)]; h=len(R)//2+1
cv2.imwrite(str(H/"tam1.jpg"),np.vstack(R[:h])); cv2.imwrite(str(H/"tam2.jpg"),np.vstack(R[h:]))
