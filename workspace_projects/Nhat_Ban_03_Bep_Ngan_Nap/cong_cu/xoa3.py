import cv2,numpy as np
f=r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\frames\c1_05_3.png"; m=cv2.imread(f)
k=np.zeros(m.shape[:2],np.uint8); cv2.fillPoly(k,[np.array([[2084,214],[2146,200],[2146,222],[2084,238]])],255)
m=cv2.inpaint(m,k,5,cv2.INPAINT_TELEA); cv2.imwrite(f,m); cv2.imwrite(__file__[:-3]+".jpg",m[100:350,1900:2350])
