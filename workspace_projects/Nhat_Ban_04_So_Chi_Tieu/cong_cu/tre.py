"""tre.py film [chapter suffix]: where each voice passage really sits in the film's sound, against its subtitle start."""
import subprocess,json,re,sys,numpy as np
from pathlib import Path
from scipy.signal import fftconvolve
D=Path(r"E:\CStudio\workspace_projects")/sys.argv[1]; n=D.name+(sys.argv[2] if len(sys.argv)>2 else "")
g=lambda p:np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",str(p),"-vn","-ac","1","-ar","8000","-f","f32le","-"],capture_output=True).stdout,np.float32)
f=g(D/"exports"/f"{n}.mp4"); S=[]
for a in re.findall(r"(\d+):(\d+):(\d+),(\d+) -->",(D/"exports"/f"{n}.vi.srt").read_text(encoding="utf-8-sig")): S.append(int(a[0])*3600+int(a[1])*60+int(a[2])+int(a[3])/1000)
print("tieng",len(f)/8000)
T=[t["id"] for t in json.loads((D/"tips.json").read_text(encoding="utf-8"))["tips"]]
for i,(s,t) in enumerate(zip(S,T)):
    v=g(D/"voice"/f"{t}.mp3")[:8000*8]; a=max(0,int((s-3)*8000)); x=f[a:a+len(v)+48000]; c=fftconvolve(x,v[::-1],"valid"); k=int(np.abs(c).argmax()); print(t,round(s,2),"lech",round((a+k)/8000-s,3),end=" | " if i%4!=3 else "\n")
