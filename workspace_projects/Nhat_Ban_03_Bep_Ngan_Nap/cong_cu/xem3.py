import cv2,numpy as np
v=cv2.VideoCapture(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\exports\Nhat_Ban_03_Bep_Ngan_Nap_chuong1.mp4"); f=v.get(5); n=int(v.get(7)); R=[]; t=0.5; r=[]
while t*f<n:
    v.set(1,int(t*f)); ok,m=v.read(); m=cv2.resize(m,(384,216)); cv2.putText(m,f"{t:.1f}",(5,20),0,.6,(0,255,255),2); r.append(m); t+=2
r+=[np.zeros_like(r[0])]*(-len(r)%6)
cv2.imwrite(__file__[:-3]+".jpg",np.vstack([np.hstack(r[i:i+6]) for i in range(0,len(r),6)]))
