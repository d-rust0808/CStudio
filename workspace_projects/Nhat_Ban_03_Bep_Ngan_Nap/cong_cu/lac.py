import json,subprocess,sys,numpy as np
from pathlib import Path
V=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\voice")
def load(f,r=16000): return np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",str(f),"-ac","1","-ar",str(r),"-f","f32le","-"],capture_output=True).stdout,np.float32)
def isles(x):
    a=[np.abs(x[k:k+160]).max()>.03 for k in range(0,len(x),160)]; out=[]; s=None; q=0
    for i,v in enumerate(a+[False]*30):
        if v: s=i if s is None else s; e=i; q=0
        elif s is not None:
            q+=1
            if q>=18: out.append((s/100,(e+1)/100)); s=None
    return out
def scan():
    for f in sorted(V.glob("c*.mp3")):
        x=load(f); w=json.loads(f.with_suffix(".json").read_text())
        for a,b in isles(x):
            n=sum(a-.05<=(p+q)/2<=b+.05 for p,q in w)
            if n==0 or (n==1 and b-a>1.1): print(f.stem,round(a,2),round(b,2),"chu",n)
if sys.argv[1:]==["cat"]:
    f=V/"c7_04.mp3"; r=int(subprocess.run(["ffprobe","-v","error","-show_entries","stream=sample_rate","-of","csv=p=0",str(f)],capture_output=True,text=True).stdout); x=load(f,r).copy(); print([i for i in isles(load(f)) if i[0]<5])
    a,b=[i for i in isles(load(f)) if 3<i[0]<4.0][0]; a-=.06; b+=.06; y=np.concatenate([x[:int(a*r)],x[int(b*r):]])
    w=json.loads(f.with_suffix(".json").read_text()); w=[[p-(b-a) if p>b-.3 else p,q-(b-a) if q>b-.3 else q] for p,q in w]
    subprocess.run(["ffmpeg","-y","-v","error","-f","f32le","-ar",str(r),"-ac","1","-i","-","-b:a","192k",str(f)],input=y.astype(np.float32).tobytes(),check=True); f.with_suffix(".json").write_text(json.dumps(w)); print("cat",a,b,w[10:15])
scan()
