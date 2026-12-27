"""cuoi.py anh|do|nghe : checks of the finished film."""
import sys,json,re,subprocess,difflib,cv2,numpy as np
from pathlib import Path
D=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_04_So_Chi_Tieu"); F=D/"exports"/(D.name+"_chuong1.mp4"); H=Path(__file__).parent; K=sys.argv[1]
if K=="anh":
    v=cv2.VideoCapture(str(F)); f=v.get(5); n=int(v.get(7)); r=[]; k=0; st=int(1*f); nx=int(.5*f)
    while v.grab():
        if k==nx:
            m=cv2.resize(v.retrieve()[1],(384,216)); s=k/f; cv2.putText(m,f"{int(s//60)}:{s%60:04.1f}",(5,20),0,.6,(0,255,255),2); r.append(m); nx+=st
        k+=1
    per=72
    for p in range(0,len(r),per):
        q=r[p:p+per]; q+=[np.zeros_like(r[0])]*(-len(q)%6); cv2.imwrite(str(H/f"cuoi4_{p//per+1}.jpg"),np.vstack([np.hstack(q[i:i+6]) for i in range(0,len(q),6)]))
    print("anh",len(r),"trang",-(-len(r)//per))
if K=="do":
    print(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration,size:stream=codec_name,width,height,r_frame_rate","-of","default=nw=1",str(F)],capture_output=True,text=True).stdout)
    e=subprocess.run(["ffmpeg","-hide_banner","-i",str(F),"-vf","scale=480:-2,blackdetect=d=0.08:pix_th=0.05,freezedetect=n=0.0005:d=2.5","-af","ebur128=peak=true,silencedetect=n=-45dB:d=2","-f","null","-"],capture_output=True,text=True,encoding="utf-8",errors="ignore").stderr
    print("\n".join(l for l in e.split("\n") if re.search("black_start|freeze_start|freeze_end|silence_",l))); print(e[e.rfind("Summary"):][:700])
if K=="nghe":
    from faster_whisper import WhisperModel
    m=WhisperModel("base.en",device="cpu",compute_type="int8",cpu_threads=5); x=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",str(F),"-vn","-ac","1","-ar","16000","-f","f32le","-"],capture_output=True).stdout,np.float32)
    N=lambda s:re.sub(r"[^a-z0-9' ]"," ",s.lower().replace("-"," ")).split(); a=N(" ".join(t["narration"] for t in json.loads((D/"tips.json").read_text(encoding="utf-8"))["tips"] if t["id"][:2]=="c1")); b=N(" ".join(g.text for g in m.transcribe(x,beam_size=2)[0]))
    print(len(a),len(b),"tu/phut",round(len(a)/(len(x)/16000/60)))
    for o,i,j,k,l in difflib.SequenceMatcher(None,a,b,False).get_opcodes():
        if o!="equal": print(" ".join(a[max(0,i-2):i]),"[",*a[i:j],"->",*b[k:l],"]")

