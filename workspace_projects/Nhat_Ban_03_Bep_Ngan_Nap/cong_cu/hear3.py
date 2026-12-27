import subprocess,json,numpy as np
from faster_whisper import WhisperModel
m=WhisperModel("base.en",device="cpu",compute_type="int8",cpu_threads=4)
V=r"E:\CStudio\workspace_projects\Nhat_Ban_03_Bep_Ngan_Nap\voice"
for i in range(1,7):
    a=np.frombuffer(subprocess.run(["ffmpeg","-v","error","-i",rf"{V}\c1_0{i}.mp3","-ac","1","-ar","16000","-f","f32le","-"],capture_output=True).stdout,np.float32)
    s,_=m.transcribe(a,beam_size=5)
    print(i," ".join(x.text.strip() for x in s))
print(json.load(open(V+r"\c1_04.json"))[:14])
