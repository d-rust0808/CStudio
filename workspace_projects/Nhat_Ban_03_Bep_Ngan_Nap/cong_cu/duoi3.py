import json,subprocess,numpy as np
from pathlib import Path
V=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\voice")
for i in range(1,7):
    f=V/f"c1_0{i}.mp3"; x=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",str(f),"-ac","1","-ar","16000","-f","f32le","-"],capture_output=True).stdout,np.float32)
    w=json.loads(f.with_suffix(".json").read_text()); loud=[np.abs(x[k:k+160]).max() for k in range(0,len(x),160)]
    end=max(k for k,v in enumerate(loud) if v>.015)/100+.01
    print(i,"file",round(len(x)/16000,2),"chu cuoi",[round(v,2) for v in w[-1]],"tieng het",round(end,2),"LECH" if end-w[-1][1]>.2 else "")
