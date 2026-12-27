"""cho.py f|c N: wait until N new frames/clips (chapters 2-8) exist, or the drawing/filming process is gone. At most 55 minutes."""
import sys,time,subprocess
from pathlib import Path
D=Path(r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap"); k,N=sys.argv[1],int(sys.argv[2]); g=("frames","*.png","ve3.py") if k=="f" else ("clips","*.mp4","quay3.py")
def have(): return sorted(p.stem for p in (D/g[0]).glob(g[1]) if not p.stem.startswith("c1") and p.stem.count("_")==2)
for n in range(330):
    if len(have())>=N: break
    if n%6==5 and g[2] not in subprocess.run(["powershell","-NoProfile","-c","(Get-CimInstance Win32_Process -Filter \"name='python.exe'\").CommandLine"],capture_output=True,text=True).stdout: print("TIEN TRINH DA HET"); break
    time.sleep(10)
time.sleep(3); print(len(have()))
